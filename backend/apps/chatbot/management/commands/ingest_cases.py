"""
Django management command to ingest legal sources from the data/ folder.

It ingests every registered source in data/ with one command:
  * Excel files (.xlsx/.xls) -> Case rows (case law)
  * Constitution PDF        -> ConstitutionProvision rows
  * Registered Act/rule PDF -> LegalInstrument + LegalProvision rows

Usage:
    python manage.py ingest_cases
    python manage.py ingest_cases --file data/specific_file.xlsx
    python manage.py ingest_cases --file "data/Constitution of Kenya.pdf"
    python manage.py ingest_cases --skip-processed
"""

import pandas as pd
from itertools import islice
from pathlib import Path
from time import perf_counter
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from apps.chatbot.models import (
    Case, ConstitutionProvision, LegalInstrument, LegalProvision, clean_citation,
)
from apps.chatbot.ingest.cases import extract_case_data
from apps.chatbot.legal_domains import canonical_legal_domain
from apps.chatbot.ingest.constitution import (
    parse_constitution,
    validate_constitution_shape,
)
import shutil
import hashlib

from apps.chatbot.ingest.legislation import (
    extract_pdf_pages,
    identify_source,
    instrument_defaults,
    parse_legislation,
)


class Command(BaseCommand):
    help = 'Ingest registered Kenyan legal sources into PostgreSQL'

    def add_arguments(self, parser):
        parser.add_argument(
            '--file',
            type=str,
            help='Specific Excel file to process (default: process all files in data/)',
        )
        parser.add_argument(
            '--skip-processed',
            action='store_true',
            help='Skip moving files to processed/ folder after ingestion',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be imported without actually importing',
        )
        parser.add_argument(
            '--strict-errors',
            action='store_true',
            help='Return a nonzero exit code for missing input or ingestion errors (Docker job)',
        )
        parser.add_argument(
            '--preflight',
            action='store_true',
            help='Check source file readability inside the container; do not write to PostgreSQL',
        )
        parser.add_argument(
            '--bulk-cases',
            action='store_true',
            help='Opt-in batched Excel upserts; validate on a test corpus before using in production',
        )
        parser.add_argument(
            '--case-batch-size',
            type=int, default=100,
            help='Excel case rows to upsert per batch with --bulk-cases (default: 100)',
        )
        parser.add_argument(
            '--wipe',
            action='store_true',
            help='DESTRUCTIVE: delete all existing Case rows before ingesting (clean rebuild)',
        )

    def handle(self, *args, **options):
        started_at = perf_counter()
        if options['case_batch_size'] < 1 or options['case_batch_size'] > 500:
            raise CommandError('--case-batch-size must be between 1 and 500')

        data_folder = Path('data')
        processed_folder = Path('processed')
        
        # Ensure folders exist
        data_folder.mkdir(exist_ok=True)
        processed_folder.mkdir(exist_ok=True)
        
        # Get list of files to process. Excel -> cases, PDF -> Constitution.
        if options['file']:
            chosen = Path(options['file'])
            excel_files = [chosen] if chosen.suffix.lower() in ('.xlsx', '.xls') else []
            pdf_files = [chosen] if chosen.suffix.lower() == '.pdf' else []
        else:
            excel_files = list(data_folder.glob('*.xlsx')) + list(data_folder.glob('*.xls'))
            pdf_files = list(data_folder.glob('*.pdf'))
            # Filter out hidden files and temp files
            def _visible(files):
                return [f for f in files if not f.name.startswith('.') and not f.name.startswith('~')]
            excel_files, pdf_files = _visible(excel_files), _visible(pdf_files)

        if not excel_files and not pdf_files:
            message = 'No Excel or PDF files found in data/ folder'
            if options['strict_errors']:
                raise CommandError(message)
            self.stdout.write(self.style.WARNING(message))
            return

        # Validate the actual container UID's access before any database writes.
        # A read-only bind mount does not grant permission to host-owned 0600 files.
        unreadable = []
        for source in excel_files + pdf_files:
            try:
                with source.open('rb') as handle:
                    handle.read(1)
            except (OSError, IsADirectoryError) as exc:
                unreadable.append((source, exc))
        if unreadable:
            for source, exc in unreadable:
                self.stderr.write(self.style.ERROR(f'   ✗ Unreadable source: {source}: {exc}'))
            raise CommandError(
                f'{len(unreadable)} source file(s) are unreadable by the container user; '
                'fix host permissions or move approved files to a readable staging directory.'
            )
        if options['preflight']:
            self.stdout.write(self.style.SUCCESS(
                f'✓ Preflight passed: {len(excel_files)} Excel and {len(pdf_files)} PDF files readable. '
                'No database changes made.'
            ))
            return

        if options['wipe'] and not options['dry_run']:
            existing = Case.objects.count()
            if existing:
                self.stdout.write(self.style.WARNING(
                    f'⚠️  --wipe set: deleting {existing} existing cases before ingest...'
                ))
                Case.objects.all().delete()
                self.stdout.write(self.style.SUCCESS(f'   ✓ Deleted {existing} cases'))
            existing_provisions = ConstitutionProvision.objects.count()
            if existing_provisions:
                self.stdout.write(self.style.WARNING(
                    f'⚠️  --wipe set: deleting {existing_provisions} Constitution provisions...'
                ))
                ConstitutionProvision.objects.all().delete()
                self.stdout.write(self.style.SUCCESS(f'   ✓ Deleted {existing_provisions} provisions'))
            existing_instruments = LegalInstrument.objects.count()
            if existing_instruments:
                LegalInstrument.objects.all().delete()
                self.stdout.write(self.style.SUCCESS(
                    f'   ✓ Deleted {existing_instruments} legal instruments and their provisions'
                ))

        self.stdout.write(self.style.SUCCESS('\n🔄 Starting ingestion...'))
        self.stdout.write(
            f'Found {len(excel_files)} Excel file(s) and {len(pdf_files)} PDF file(s) to process\n'
        )
        
        total_imported = 0
        total_updated = 0
        total_errors = 0
        
        for excel_file in excel_files:
            self.stdout.write(f'\n📊 Processing: {excel_file.name}')
            self.stdout.write('-' * 80)
            file_started = perf_counter()

            try:
                # Read Excel file
                df = pd.read_excel(excel_file)
                self.stdout.write(f'   ✓ Loaded {len(df)} rows')
                self.stdout.write(f'   ✓ Columns: {", ".join(df.columns.tolist())}')
                
                # The bulk mode is opt-in while database-backed performance tests are validated.
                if options['bulk_cases'] and not options['dry_run']:
                    imported_count, updated_count, error_count, skipped_count = (
                        self._bulk_ingest_cases(df, options['case_batch_size'])
                    )
                    self.stdout.write(f'   ✓ Unchanged rows skipped: {skipped_count}')
                else:
                    imported_count = updated_count = error_count = 0
                    for idx, row in df.iterrows():
                        try:
                            case_data = extract_case_data(row)
                            if options['dry_run']:
                                self.stdout.write(
                                    f'   [DRY RUN] Would import: {case_data["case_name"][:60]}...'
                                )
                                imported_count += 1
                                continue
                            with transaction.atomic():
                                existing_case = None
                                if case_data.get('case_name') and case_data.get('decision_date'):
                                    existing_case = Case.objects.filter(
                                        case_name=case_data['case_name'],
                                        decision_date=case_data['decision_date'],
                                    ).first()
                                if existing_case:
                                    for key, value in case_data.items():
                                        setattr(existing_case, key, value)
                                    existing_case.save()
                                    updated_count += 1
                                else:
                                    Case.objects.create(**case_data)
                                    imported_count += 1
                        except Exception as exc:
                            error_count += 1
                            self.stdout.write(self.style.ERROR(
                                f'   ✗ Error at row {idx + 1}: {exc}'
                            ))

                # Summary for this file
                self.stdout.write(self.style.SUCCESS(f'   ✓ Imported: {imported_count} new cases'))
                if updated_count > 0:
                    self.stdout.write(self.style.SUCCESS(f'   ✓ Updated: {updated_count} existing cases'))
                if error_count > 0:
                    self.stdout.write(self.style.ERROR(f'   ✗ Errors: {error_count} rows'))
                
                total_imported += imported_count
                total_updated += updated_count
                total_errors += error_count
                
                # Move file to processed folder (if not dry-run and not skip-processed)
                if not options['dry_run'] and not options['skip_processed']:
                    self._move_to_processed(excel_file, processed_folder)
            
            except Exception as e:
                self.stdout.write(self.style.ERROR(f'   ✗ Failed to process file: {str(e)}'))
                total_errors += 1
                continue
            finally:
                self.stdout.write(f'   ⏱ Excel elapsed: {perf_counter() - file_started:.1f}s')

        # --- Registered PDFs -> Constitution or legislation provisions ---
        total_provisions = 0
        for pdf_file in pdf_files:
            file_started = perf_counter()
            self.stdout.write(f'\n📜 Processing PDF: {pdf_file.name}')
            self.stdout.write('-' * 80)
            try:
                created, updated, label = self._ingest_pdf(pdf_file, options)
                total_provisions += created + updated
                self.stdout.write(self.style.SUCCESS(
                    f'   ✓ {label} imported: {created}, updated: {updated}'
                ))

                if not options['dry_run'] and not options['skip_processed']:
                    self._move_to_processed(pdf_file, processed_folder)
            except Exception as e:
                self.stdout.write(self.style.ERROR(f'   ✗ Failed to process PDF: {str(e)}'))
                total_errors += 1
                continue
            finally:
                self.stdout.write(f'   ⏱ PDF elapsed: {perf_counter() - file_started:.1f}s')

        # Final summary
        self.stdout.write('\n' + '=' * 80)
        self.stdout.write(self.style.SUCCESS(
            '\n✅ Ingestion completed without errors!\n' if total_errors == 0
            else '\n⚠️  Ingestion partially completed (errors present).\n'
        ))
        self.stdout.write(f'   ⏱ Total elapsed: {perf_counter() - started_at:.1f}s')
        self.stdout.write(f'   📊 Total new cases imported: {total_imported}')
        if total_updated > 0:
            self.stdout.write(f'   🔄 Total cases updated: {total_updated}')
        if total_provisions > 0:
            self.stdout.write(f'   📜 Legal provisions ingested: {total_provisions}')
        if total_errors > 0:
            self.stdout.write(self.style.ERROR(f'   ❌ Total errors: {total_errors}'))
        
        if total_errors and options['strict_errors']:
            raise CommandError(f'Ingestion completed with {total_errors} errors; review logs before embedding.')

        # Show current database stats
        total_cases = Case.objects.count()
        self.stdout.write(f'\n   📈 Total cases in database: {total_cases}')
        
        if not options['dry_run']:
            self.stdout.write(self.style.SUCCESS('\n💡 Next step: Run "python manage.py build_embeddings" to generate ChromaDB embeddings'))

    def _bulk_ingest_cases(self, frame, batch_size: int) -> tuple[int, int, int, int]:
        """Opt-in batched case upserts, preserving existing PostgreSQL primary keys.

        Use the same (case_name, decision_date) match as the legacy importer.
        Rows without both fields are *not* deduplicated, matching prior behavior.
        Bulk methods skip Case.save(), so its two normalizations are applied
        explicitly. PostgreSQL search-vector triggers still execute on writes.
        """
        imported = matched = errors = unchanged = 0
        source_rows = iter(frame.iterrows())
        data_fields = [
            field.name for field in Case._meta.concrete_fields
            if field.name not in ('id', 'created_at', 'updated_at', 'search_vector')
        ]
        while True:
            batch = list(islice(source_rows, batch_size))
            if not batch:
                break
            rows = []
            for idx, source_row in batch:
                try:
                    values = extract_case_data(source_row)
                    values['legal_domain'] = canonical_legal_domain(values.get('legal_domain')) or None
                    values['media_neutral_citation'] = clean_citation(values.get('media_neutral_citation'))
                    rows.append((idx, values))
                except Exception as exc:
                    errors += 1
                    self.stdout.write(self.style.ERROR(f'   ✗ Error at row {idx + 1}: {exc}'))
            keys = {
                (v['case_name'], v['decision_date']) for _, v in rows
                if v.get('case_name') and v.get('decision_date')
            }
            existing_by_key = {}
            if keys:
                # Query once per batch rather than once per case. The final
                # Python key check avoids false matches from crossed IN lists.
                candidates = Case.objects.filter(
                    case_name__in={name for name, _ in keys},
                    decision_date__in={date for _, date in keys},
                ).order_by('-year', '-decision_date', '-created_at')
                for candidate in candidates.iterator(chunk_size=batch_size):
                    key = (candidate.case_name, candidate.decision_date)
                    if key in keys:
                        existing_by_key.setdefault(key, candidate)
            new_by_key = {}
            new_objects = []
            updated_by_pk = {}
            for _idx, values in rows:
                key = (values['case_name'], values['decision_date']) if (
                    values.get('case_name') and values.get('decision_date')
                ) else None
                # Duplicate keys within a batch update the pending insert.
                if key is not None and key in new_by_key:
                    item = new_by_key[key]
                    for name, value in values.items():
                        setattr(item, name, value)
                    matched += 1
                    continue
                if key is not None and key in existing_by_key:
                    item = existing_by_key[key]
                    matched += 1
                    if all(getattr(item, name) == value for name, value in values.items()):
                        unchanged += 1
                        continue
                    for name, value in values.items():
                        setattr(item, name, value)
                    item.updated_at = timezone.now()
                    updated_by_pk[item.pk] = item
                    continue
                item = Case(**values)
                new_objects.append(item)
                if key is not None:
                    new_by_key[key] = item
                imported += 1
            # One transaction and at most two bulk writes per batch, rather
            # than one transaction, SELECT, and INSERT/UPDATE for every row.
            with transaction.atomic():
                if new_objects:
                    Case.objects.bulk_create(new_objects, batch_size=batch_size)
                if updated_by_pk:
                    Case.objects.bulk_update(
                        list(updated_by_pk.values()),
                        fields=data_fields + ['updated_at'],
                        batch_size=batch_size,
                    )
        return imported, matched, errors, unchanged

    def _move_to_processed(self, src: Path, processed_folder: Path):
        """Move an ingested source file into processed/, timestamping on clash."""
        destination = processed_folder / src.name
        if destination.exists():
            from datetime import datetime
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            destination = processed_folder / f'{destination.stem}_{timestamp}{destination.suffix}'
        shutil.move(str(src), str(destination))
        self.stdout.write(self.style.SUCCESS(f'   ✓ Moved to: {destination}'))

    def _ingest_pdf(self, pdf_file: Path, options) -> tuple[int, int, str]:
        pages = extract_pdf_pages(pdf_file)
        spec = identify_source(pdf_file, "\n".join(pages[:3]))
        if spec is None:
            raise ValueError(
                f"Unknown PDF source {pdf_file.name!r}. Register its official title, "
                "FRBR URI, version and parser in apps/chatbot/ingest/source_catalog.py."
            )
        if spec.source_family == "constitution":
            created, updated = self._ingest_constitution_pdf(pdf_file, options, pages)
            return created, updated, "Constitution articles"
        created, updated = self._ingest_legislation_pdf(pdf_file, spec, options, pages)
        return created, updated, f"{spec.title} provisions"

    def _ingest_constitution_pdf(self, pdf_file: Path, options, pages=None) -> tuple[int, int]:
        """Parse a Constitution PDF into ConstitutionProvision rows.

        Idempotent: upserts on the unique ``article_number`` so re-running (or
        re-ingesting on the server) updates in place instead of duplicating.
        Returns ``(created, updated)``.
        """
        provisions = parse_constitution(str(pdf_file), pages=pages)
        validate_constitution_shape(provisions)
        self.stdout.write(f'   ✓ Parsed {len(provisions)} articles')

        if options['dry_run']:
            self.stdout.write(self.style.WARNING(
                f'   [DRY RUN] Would upsert {len(provisions)} Constitution articles'
            ))
            return len(provisions), 0

        created = updated = 0
        for prov in provisions:
            with transaction.atomic():
                _, was_created = ConstitutionProvision.objects.update_or_create(
                    article_number=prov['article_number'],
                    defaults={
                        'title': prov.get('title', '')[:500],
                        'chapter': prov.get('chapter', '')[:255],
                        'text': prov.get('text', ''),
                    },
                )
            created += int(was_created)
            updated += int(not was_created)
        return created, updated

    def _ingest_legislation_pdf(self, pdf_file: Path, spec, options, pages=None) -> tuple[int, int]:
        """Version-aware, idempotent upsert of one official instrument."""
        spec, provisions = parse_legislation(pdf_file, spec, pages=pages)
        digest = hashlib.sha256(pdf_file.read_bytes()).hexdigest()
        self.stdout.write(
            f"   ✓ Identified {spec.citation}; legislation as at {spec.expression_date}"
        )
        self.stdout.write(f"   ✓ Parsed {len(provisions)} addressable provisions")
        if options["dry_run"]:
            return len(provisions), 0

        with transaction.atomic():
            instrument, _ = LegalInstrument.objects.update_or_create(
                expression_uri=spec.expression_uri,
                defaults=instrument_defaults(spec, source_sha256=digest),
            )
            # Preserve historical expressions and deterministically mark the
            # newest ingested expression current, regardless of filesystem
            # processing order.
            versions = LegalInstrument.objects.filter(work_uri=spec.work_uri)
            latest_date = versions.order_by('-expression_date').values_list(
                'expression_date', flat=True
            ).first()
            versions.update(is_current=False)
            versions.filter(expression_date=latest_date).update(is_current=True)
            created = updated = 0
            current_paths = []
            for item in provisions:
                path = item["path"]
                current_paths.append(path)
                defaults = dict(item)
                defaults.pop("path")
                _, was_created = LegalProvision.objects.update_or_create(
                    instrument=instrument,
                    path=path,
                    defaults=defaults,
                )
                created += int(was_created)
                updated += int(not was_created)
            # If an amended expression removed a provision, stale rows for
            # that exact expression must not remain searchable.
            instrument.provisions.exclude(path__in=current_paths).delete()
        return created, updated