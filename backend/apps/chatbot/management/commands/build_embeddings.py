"""
Django management command to build embeddings for legal cases and store in ChromaDB

This command reads all cases from PostgreSQL and generates embeddings for ChromaDB.
ChromaDB will only store: embeddings, case IDs, and minimal metadata.

Chunking logic and the rationale for chunked embeddings live in
``apps.chatbot.ingest.embeddings``; this command owns model loading,
batching, ChromaDB writes, and console output.

Usage:
    python manage.py build_embeddings
    python manage.py build_embeddings --rebuild  # Clear and rebuild all embeddings
    python manage.py build_embeddings --batch-size 50
"""

from django.core.management.base import BaseCommand, CommandError
from apps.chatbot.models import Case, ConstitutionProvision, LegalProvision
from apps.chatbot.ingest.embeddings import (
    CASE_COLLECTION, CONSTITUTION_COLLECTION, LEGISLATION_COLLECTION,
    CHUNK_CHAR_LIMIT, case_chunks, legal_provision_chunks, pack_sentences,
)
import chromadb
from sentence_transformers import SentenceTransformer
import torch
from tqdm import tqdm


class Command(BaseCommand):
    help = 'Build embeddings for cases and store in ChromaDB (vector database for chatbot)'

    def add_arguments(self, parser):
        parser.add_argument(
            '--rebuild',
            action='store_true',
            help='Clear existing ChromaDB collection and rebuild from scratch',
        )
        parser.add_argument(
            '--batch-size',
            type=int,
            default=100,
            help='Number of cases to process in each batch (default: 100)',
        )
        parser.add_argument(
            '--encode-batch-size',
            type=int,
            default=16,
            help='Maximum texts per model forward pass (default 16, to reduce peak RAM)',
        )
        parser.add_argument(
            '--strict-errors',
            action='store_true',
            help='Return nonzero on missing corpus or failed case batches',
        )
        parser.add_argument(
            '--chroma-path',
            type=str,
            default='./chroma_db',
            help='Path to ChromaDB database (default: ./chroma_db)',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be done without actually doing it',
        )
        parser.add_argument(
            '--constitution-only',
            action='store_true',
            help='Build only the Constitution collection (use with --rebuild after repairing provisions)',
        )
        parser.add_argument(
            '--legislation-only',
            action='store_true',
            help='Build only the legislation collection',
        )

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('\n🧠 Starting Embedding Generation...'))
        self.stdout.write('=' * 80)

        if options['batch_size'] < 1 or options['encode_batch_size'] < 1:
            raise CommandError('--batch-size and --encode-batch-size must both be positive')
        if options['constitution_only'] and options['legislation_only']:
            raise CommandError('--constitution-only and --legislation-only are mutually exclusive')
        self._encode_batch_size = options['encode_batch_size']

        # Inspect PostgreSQL before downloading/loading a model, creating Chroma,
        # or deleting any existing collection with --rebuild.
        total_cases = Case.objects.count()
        total_constitution = ConstitutionProvision.objects.count()
        total_legislation = LegalProvision.objects.filter(instrument__is_current=True).count()
        if options['constitution_only']:
            source_count = total_constitution
        elif options['legislation_only']:
            source_count = total_legislation
        else:
            source_count = total_cases + total_constitution + total_legislation

        if options['dry_run']:
            self.stdout.write(self.style.WARNING('\n[DRY RUN MODE] - No index changes or model downloads'))
            self.stdout.write(f'  Cases: {total_cases}; Constitution: {total_constitution}; current legislation: {total_legislation}')
            return
        if not source_count:
            message = 'No matching PostgreSQL sources found; run ingest_cases first. Existing indexes were not modified.'
            if options['strict_errors'] or options['rebuild']:
                raise CommandError(message)
            self.stdout.write(self.style.WARNING(message))
            return

        self.stdout.write('\n📥 Loading embedding model...')
        device = 'cuda' if torch.cuda.is_available() else 'cpu'
        self.stdout.write(f'   Using device: {device}; encode batch: {self._encode_batch_size}')
        embedding_model = SentenceTransformer('all-MiniLM-L6-v2', device=device)
        self.stdout.write(self.style.SUCCESS('   ✓ Model loaded'))

        self.stdout.write('\n💾 Connecting to ChromaDB...')
        chroma_client = chromadb.PersistentClient(path=options['chroma_path'])

        if options['constitution_only']:
            if options['rebuild']:
                try:
                    chroma_client.delete_collection(name=CONSTITUTION_COLLECTION)
                    self.stdout.write(self.style.SUCCESS(
                        f'   ✓ Deleted collection "{CONSTITUTION_COLLECTION}"'
                    ))
                except Exception as exc:
                    self.stdout.write(self.style.WARNING(
                        f'   ℹ️  No "{CONSTITUTION_COLLECTION}" collection to delete: {exc}'
                    ))
            const_processed = self._embed_constitution(chroma_client, embedding_model)
            self.stdout.write(self.style.SUCCESS(
                f'\n✅ Constitution embeddings complete: {const_processed} chunks'
            ))
            return

        if options['legislation_only']:
            if options['rebuild']:
                try:
                    chroma_client.delete_collection(name=LEGISLATION_COLLECTION)
                    self.stdout.write(self.style.SUCCESS(
                        f'   ✓ Deleted collection "{LEGISLATION_COLLECTION}"'
                    ))
                except Exception as exc:
                    self.stdout.write(self.style.WARNING(
                        f'   ℹ️  No "{LEGISLATION_COLLECTION}" collection to delete: {exc}'
                    ))
            count = self._embed_legislation(chroma_client, embedding_model)
            self.stdout.write(self.style.SUCCESS(
                f'\n✅ Legislation embeddings complete: {count} chunks'
            ))
            return
        
        # Handle rebuild flag
        if options['rebuild']:
            self.stdout.write(self.style.WARNING('   ⚠️  Rebuild flag set - deleting existing collections...'))
            for name in (CASE_COLLECTION, CONSTITUTION_COLLECTION, LEGISLATION_COLLECTION):
                try:
                    chroma_client.delete_collection(name=name)
                    self.stdout.write(self.style.SUCCESS(f'   ✓ Deleted collection "{name}"'))
                except Exception as e:
                    self.stdout.write(self.style.WARNING(f'   ℹ️  No "{name}" collection to delete: {e}'))

        # Get or create collection
        try:
            collection = chroma_client.get_or_create_collection(
                name=CASE_COLLECTION,
                metadata={"hnsw:space": "cosine"}
            )
            existing_count = collection.count()
            self.stdout.write(self.style.SUCCESS(f'   ✓ Connected to collection'))
            self.stdout.write(f'   ℹ️  Existing documents in ChromaDB: {existing_count}')
        except Exception as e:
            raise CommandError(f'Failed to connect to ChromaDB: {e}') from e
        
        # Get all cases from PostgreSQL
        self.stdout.write('\n📊 Fetching cases from PostgreSQL...')
        cases = Case.objects.all().order_by('id')
        # Count was already obtained during preflight, before loading the model.

        if total_cases == 0:
            self.stdout.write(self.style.WARNING('\n⚠️  No cases found in database!'))
            self.stdout.write('   Run "python manage.py ingest_cases" first to import cases.')
        else:
            self.stdout.write(self.style.SUCCESS(f'   ✓ Found {total_cases} cases to process'))

        # Process cases in batches
        batch_size = options['batch_size']
        processed = 0
        errors = 0
        if total_cases:
            self.stdout.write(f'\n🔄 Processing cases in batches of {batch_size}...\n')

        # Create progress bar
        with tqdm(total=total_cases, desc="Generating embeddings", unit="case") as pbar:
            for i in range(0, total_cases, batch_size):
                batch_cases = cases[i:i + batch_size]
                
                batch_ids = []
                batch_documents = []
                batch_metadatas = []

                for case in batch_cases:
                    try:
                        chunks = case_chunks(case)
                        if len(chunks) <= 1 and not (case.summary_text or case.outcome):
                            # Header-only case with no curated content at all.
                            errors += 1
                            pbar.update(1)
                            continue

                        # IMPORTANT: ChromaDB only stores chunk text and minimal
                        # metadata. Full case data lives in PostgreSQL.
                        for j, (section, text) in enumerate(chunks):
                            batch_ids.append(f"{case.id}::{section}::{j}")
                            batch_documents.append(text)
                            batch_metadatas.append({
                                'source_family': 'case_law',
                                'jurisdiction': 'KE',
                                'authority_type': 'judicial_decision',
                                'case_id': str(case.id),  # Primary link to PostgreSQL
                                'section': section,
                                'case_name': case.case_name[:200] if case.case_name else '',
                                'year': case.year if case.year else 0,
                                'court_level': case.court_level[:100] if case.court_level else '',
                                'legal_domain': case.legal_domain[:100] if case.legal_domain else '',
                                'category': case.category[:100] if case.category else '',
                                'judges': case.judges[:500] if case.judges else '',
                            })

                        processed += 1

                    except Exception as e:
                        errors += 1
                        self.stdout.write(self.style.ERROR(f'\n   ✗ Error processing case {case.id}: {str(e)}'))

                    pbar.update(1)

                # Encode the whole batch of chunks in one call, then upsert.
                if batch_ids:
                    try:
                        self._upsert_chunks(
                            collection, embedding_model,
                            batch_ids, batch_documents, batch_metadatas,
                        )
                    except Exception as e:
                        self.stdout.write(self.style.ERROR(f'\n   ✗ Error adding batch to ChromaDB: {str(e)}'))
                        errors += len(batch_ids)
        
        # Embed the Constitution into its own collection (same command).
        const_processed = self._embed_constitution(chroma_client, embedding_model)
        legislation_processed = self._embed_legislation(chroma_client, embedding_model)

        # Final summary
        final_count = collection.count()
        self.stdout.write('\n' + '=' * 80)
        self.stdout.write(self.style.SUCCESS('\n✅ Embedding Generation Complete!\n'))
        self.stdout.write(f'   📊 Cases processed: {processed}')
        if const_processed:
            self.stdout.write(f'   📜 Constitution articles processed: {const_processed}')
        if legislation_processed:
            self.stdout.write(f'   📚 Legislation chunks processed: {legislation_processed}')
        if errors > 0:
            self.stdout.write(self.style.ERROR(f'   ❌ Errors: {errors}'))
        self.stdout.write(f'   💾 Case documents in ChromaDB: {final_count}')

        if errors and options['strict_errors']:
            raise CommandError(f'{errors} embedding errors; index may be incomplete. Review logs and rebuild before use.')

        self.stdout.write('\n' + '=' * 80)
        self.stdout.write(self.style.SUCCESS('🎉 System Ready!'))
        self.stdout.write('\n   ✓ PostgreSQL: Source of truth for case + Constitution data')
        self.stdout.write('   ✓ ChromaDB: Vector embeddings for chatbot semantic search')

    def _upsert_chunks(self, collection, model, ids, documents, metadatas):
        """Bound each encode/upsert to a small amount of memory."""
        if not ids:
            return
        # The Chroma batch is small even for long legislation/Constitution files.
        for start in range(0, len(ids), 64):
            stop = start + 64
            batch_docs = documents[start:stop]
            embeddings = model.encode(
                batch_docs,
                batch_size=self._encode_batch_size,
                show_progress_bar=False,
            )
            collection.upsert(
                ids=ids[start:stop],
                embeddings=[item.tolist() for item in embeddings],
                documents=batch_docs,
                metadatas=metadatas[start:stop],
            )

    def _embed_constitution(self, chroma_client, embedding_model) -> int:
        """Incrementally embed Constitution articles without collecting all chunks."""
        provisions = ConstitutionProvision.objects.all().order_by('article_number')
        total = provisions.count()
        if not total:
            return 0
        self.stdout.write(f'\n📜 Embedding {total} Constitution articles...')
        collection = chroma_client.get_or_create_collection(
            name=CONSTITUTION_COLLECTION,
            metadata={'hnsw:space': 'cosine'},
        )
        ids, documents, metadatas = [], [], []
        processed = 0
        for prov in tqdm(provisions.iterator(chunk_size=100), total=total, desc='Embedding Constitution', unit='article'):
            full_text = prov.get_full_text()
            if not full_text.strip():
                continue
            header = f'Article {prov.article_number}'
            if prov.title:
                header += f' — {prov.title}'
            pieces = pack_sentences(full_text, CHUNK_CHAR_LIMIT - len(header) - 20)
            for j, piece in enumerate(pieces):
                ids.append(f'const::{prov.id}::{j}')
                documents.append(piece if j == 0 else f'{header} (continued)\n{piece}')
                metadatas.append({
                    'source_family': 'constitution',
                    'jurisdiction': 'KE',
                    'authority_type': 'supreme_law',
                    'provision_id': str(prov.id),
                    'article_number': prov.article_number,
                    'title': (prov.title or '')[:200],
                    'chapter': (prov.chapter or '')[:200],
                    'citation': prov.citation,
                })
                if len(ids) >= 64:
                    self._upsert_chunks(collection, embedding_model, ids, documents, metadatas)
                    processed += len(ids)
                    ids, documents, metadatas = [], [], []
        self._upsert_chunks(collection, embedding_model, ids, documents, metadatas)
        return processed + len(ids)

    def _embed_legislation(self, chroma_client, embedding_model) -> int:
        provisions = (
            LegalProvision.objects.filter(instrument__is_current=True)
            .select_related('instrument')
            .order_by('instrument__title', 'ordinal')
        )
        total = provisions.count()
        if not total:
            return 0
        self.stdout.write(f'\n📚 Embedding {total} legislation provisions...')
        collection = chroma_client.get_or_create_collection(
            name=LEGISLATION_COLLECTION,
            metadata={'hnsw:space': 'cosine'},
        )
        ids, documents, metadatas = [], [], []
        processed = 0
        for provision in tqdm(provisions.iterator(chunk_size=100), total=total, desc='Embedding legislation', unit='provision'):
            instrument = provision.instrument
            for j, (_, text) in enumerate(legal_provision_chunks(provision)):
                ids.append(f'leg::{provision.id}::{j}')
                documents.append(text)
                metadatas.append({
                    'source_family': 'legislation',
                    'jurisdiction': 'KE',
                    'authority_type': 'enacted_law',
                    'instrument_id': str(instrument.id),
                    'provision_id': str(provision.id),
                    'instrument_title': instrument.title[:300],
                    'instrument_citation': instrument.citation[:400],
                    'instrument_type': instrument.instrument_type,
                    'work_uri': instrument.work_uri[:500],
                    'expression_date': instrument.expression_date.isoformat(),
                    'provision_type': provision.provision_type,
                    'path': provision.path,
                    'number': provision.number,
                    'parent_path': provision.parent_path,
                })
                if len(ids) >= 64:
                    self._upsert_chunks(collection, embedding_model, ids, documents, metadatas)
                    processed += len(ids)
                    ids, documents, metadatas = [], [], []
        self._upsert_chunks(collection, embedding_model, ids, documents, metadatas)
        return processed + len(ids)
