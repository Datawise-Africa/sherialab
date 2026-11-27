"""Check that persistent Chroma references the same PostgreSQL legal corpus.

Checks all Chroma chunk metadata (not just approximate row counts), reports
stale/missing links and identity mismatches. This is not a cryptographic content
fingerprint; use a paired PostgreSQL backup for reliable promotion.
"""

from django.core.management.base import BaseCommand, CommandError

from apps.chatbot.ingest.embeddings import (
    CASE_COLLECTION, CONSTITUTION_COLLECTION, LEGISLATION_COLLECTION,
)
from apps.chatbot.models import Case, ConstitutionProvision, LegalProvision


class Command(BaseCommand):
    help = 'Validate Chroma chunk references against PostgreSQL, especially after importing an index'

    def add_arguments(self, parser):
        parser.add_argument('--chroma-path', default='./chroma_db')
        parser.add_argument('--page-size', type=int, default=500)

    def handle(self, *args, **options):
        if options['page_size'] <= 0:
            raise CommandError('--page-size must be positive')

        import chromadb

        client = chromadb.PersistentClient(path=options['chroma_path'])
        datasets = (
            (CASE_COLLECTION, Case.objects, 'case_id'),
            (CONSTITUTION_COLLECTION, ConstitutionProvision.objects, 'provision_id'),
            (LEGISLATION_COLLECTION, LegalProvision.objects.filter(instrument__is_current=True), 'provision_id'),
        )
        total_errors = 0
        examined = 0
        for collection_name, queryset, field in datasets:
            source_count = queryset.count()
            try:
                collection = client.get_collection(collection_name)
                chunk_count = collection.count()
            except Exception as exc:
                chunk_count = 0
                if source_count:
                    self.stdout.write(self.style.ERROR(
                        f'{collection_name}: missing collection with {source_count} PostgreSQL rows: {exc}'
                    ))
                    total_errors += 1
                else:
                    self.stdout.write(f'{collection_name}: no source records (collection absent is fine)')
                continue

            covered = set()
            issue_count = 0
            for offset in range(0, chunk_count, options['page_size']):
                result = collection.get(limit=options['page_size'], offset=offset, include=['metadatas'])
                metadatas = result.get('metadatas') or []
                # PostgreSQL stores case/Constitution IDs as integers, legislation as UUIDs.
                ids = []
                for meta in metadatas:
                    meta = meta or {}
                    raw = meta.get(field)
                    if raw is None:
                        continue
                    try:
                        ids.append(int(raw) if collection_name != LEGISLATION_COLLECTION else str(raw))
                    except (TypeError, ValueError):
                        continue
                if collection_name == CASE_COLLECTION:
                    records = {str(pk): (title or '')[:200] for pk, title in
                               queryset.filter(pk__in=ids).values_list('pk', 'case_name')}
                elif collection_name == CONSTITUTION_COLLECTION:
                    records = {str(pk): number for pk, number in
                               queryset.filter(pk__in=ids).values_list('pk', 'article_number')}
                else:
                    records = {str(pk): (str(instrument_id), title[:300]) for pk, instrument_id, title in
                               queryset.filter(pk__in=ids).values_list('pk', 'instrument_id', 'instrument__title')}

                for meta in metadatas:
                    meta = meta or {}
                    raw = meta.get(field)
                    key = str(raw) if raw is not None else None
                    match = records.get(key)
                    problem = None
                    if match is None:
                        problem = f'nonexistent or invalid {field}={raw}'
                    elif collection_name == CASE_COLLECTION and meta.get('case_name', '') != match:
                        problem = f'case title mismatch for id={key}'
                    elif collection_name == CONSTITUTION_COLLECTION and str(meta.get('article_number')) != str(match):
                        problem = f'article number mismatch for id={key}'
                    elif collection_name == LEGISLATION_COLLECTION and (
                        str(meta.get('instrument_id')) != match[0]
                        or meta.get('instrument_title') != match[1]
                    ):
                        problem = f'legislation instrument mismatch for provision={key}'
                    if problem:
                        issue_count += 1
                        if issue_count <= 10:
                            self.stdout.write(self.style.ERROR(f'  {collection_name}: {problem}'))
                    else:
                        covered.add(key)
                examined += len(metadatas)

            # Some incomplete case-law sources intentionally have no usable chunks;
            # report coverage rather than pretending chunk counts equal record counts.
            self.stdout.write(
                f'{collection_name}: PostgreSQL rows={source_count}; '
                f'Chroma chunks={chunk_count}; linked rows={len(covered)}; invalid chunks={issue_count}'
            )
            if source_count and not covered:
                issue_count += 1
                self.stdout.write(self.style.ERROR(f'  {collection_name}: no usable indexed rows'))
            if source_count > len(covered):
                self.stdout.write(self.style.WARNING(
                    f'  {collection_name}: {source_count - len(covered)} source rows are not indexed'
                ))
            total_errors += issue_count

        self.stdout.write(f'Examined {examined} Chroma chunks; invalid references: {total_errors}')
        if total_errors:
            raise CommandError('Vector index does not match PostgreSQL. Do not publish this corpus.')
        self.stdout.write(self.style.SUCCESS('All examined vector references match existing PostgreSQL records.'))
