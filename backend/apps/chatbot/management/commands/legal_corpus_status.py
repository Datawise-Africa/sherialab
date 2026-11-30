"""Report source-of-truth and vector coverage for every chatbot corpus."""

from django.core.management.base import BaseCommand

from apps.chatbot.ingest.embeddings import (
    CASE_COLLECTION, CONSTITUTION_COLLECTION, LEGISLATION_COLLECTION,
)
from apps.chatbot.models import Case, ConstitutionProvision, LegalInstrument, LegalProvision


class Command(BaseCommand):
    help = "Validate and report Sheria Lab legal corpus coverage"

    def add_arguments(self, parser):
        parser.add_argument('--chroma-path', default='./chroma_db')

    def handle(self, *args, **options):
        self.stdout.write('POSTGRESQL SOURCE OF TRUTH')
        self.stdout.write(f'  Case law: {Case.objects.count()} cases')
        self.stdout.write(f'  Constitution: {ConstitutionProvision.objects.count()} articles')
        for instrument in LegalInstrument.objects.filter(is_current=True).order_by('title'):
            count = instrument.provisions.count()
            self.stdout.write(
                f'  {instrument.citation}: {count} provisions; '
                f'as at {instrument.expression_date}; status={instrument.status}'
            )
        historical = LegalInstrument.objects.filter(is_current=False).count()
        self.stdout.write(f'  Historical legislation expressions retained: {historical}')

        try:
            import chromadb
            client = chromadb.PersistentClient(path=options['chroma_path'])
            self.stdout.write('\nCHROMA VECTOR INDEX')
            for name in (CASE_COLLECTION, CONSTITUTION_COLLECTION, LEGISLATION_COLLECTION):
                try:
                    count = client.get_collection(name).count()
                    self.stdout.write(f'  {name}: {count} chunks')
                except Exception:
                    self.stdout.write(self.style.ERROR(f'  {name}: MISSING'))
        except Exception as exc:
            self.stdout.write(self.style.ERROR(f'Could not inspect Chroma: {exc}'))