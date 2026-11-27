"""
Backfill the two text normalisations the models now apply on save:

* citations, which carried the scraper's "Copy" label and non-breaking spaces;
* constitution chapter labels, where the numeral arrived shouting ("Chapter ONE").

Run with `--dry-run` first.
"""

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.chatbot.models import (
    Case,
    ConstitutionProvision,
    clean_chapter,
    clean_citation,
)


class Command(BaseCommand):
    help = "Normalise stored citations and constitution chapter labels."

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help="Print what would change without writing anything.",
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']

        dirty = []
        for pk, citation in Case.objects.values_list('id', 'media_neutral_citation'):
            cleaned = clean_citation(citation)
            if cleaned != citation:
                dirty.append((pk, citation, cleaned))

        if not dirty:
            self.stdout.write(self.style.SUCCESS("Every citation is already clean."))
            self._chapters(dry_run)
            return

        self.stdout.write(f"{len(dirty)} of {Case.objects.count()} rows need cleaning. Sample:")
        for _, before, after in dirty[:5]:
            self.stdout.write(f"  {before!r}\n    -> {after!r}")

        if dry_run:
            self.stdout.write(self.style.WARNING("Dry run — nothing written."))
            self._chapters(dry_run)
            return

        # bulk_update, not save(), so 4k rows are a handful of queries rather
        # than 4k round trips. The cleaning already happened in Python above.
        with transaction.atomic():
            for start in range(0, len(dirty), 1000):
                chunk = dirty[start:start + 1000]
                Case.objects.bulk_update(
                    [Case(id=pk, media_neutral_citation=after) for pk, _, after in chunk],
                    ['media_neutral_citation'],
                )
        self.stdout.write(self.style.SUCCESS(f"Cleaned {len(dirty)} citations."))
        self._chapters(dry_run)

    def _chapters(self, dry_run):
        rows = [
            (pk, chapter, clean_chapter(chapter))
            for pk, chapter in ConstitutionProvision.objects.values_list('id', 'chapter')
        ]
        dirty = [row for row in rows if row[1] != row[2]]
        if not dirty:
            self.stdout.write(self.style.SUCCESS("Every chapter label is already clean."))
            return

        self.stdout.write(f"{len(dirty)} provisions need a chapter fix. Sample:")
        for _, before, after in dirty[:5]:
            self.stdout.write(f"  {before!r}\n    -> {after!r}")
        if dry_run:
            self.stdout.write(self.style.WARNING("Dry run — nothing written."))
            return

        with transaction.atomic():
            ConstitutionProvision.objects.bulk_update(
                [ConstitutionProvision(id=pk, chapter=after) for pk, _, after in dirty],
                ['chapter'],
                batch_size=1000,
            )
        self.stdout.write(self.style.SUCCESS(f"Cleaned {len(dirty)} chapter labels."))
