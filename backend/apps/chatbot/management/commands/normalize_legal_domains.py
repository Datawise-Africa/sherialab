"""
Fold the existing `Case.legal_domain` variants onto their canonical form.

`Case.save()` handles everything written from now on; this is the backfill for
the 5,565 rows that predate it. Run with `--dry-run` first — it prints exactly
which values move and how many rows each one carries.
"""

from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Count

from apps.chatbot.legal_domains import CANONICAL_DOMAINS, canonical_legal_domain
from apps.chatbot.models import Case


class Command(BaseCommand):
    help = "Canonicalise Case.legal_domain values (typos, casing, blanks)."

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help="Print what would change without writing anything.",
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']

        counts = (
            Case.objects
            .values('legal_domain')
            .annotate(n=Count('id'))
            .order_by('-n')
        )

        moves = []
        blanks = 0
        unrecognised = []

        for row in counts:
            raw = row['legal_domain']
            n = row['n']

            if raw is None:
                continue

            folded = canonical_legal_domain(raw)

            if folded == '':
                blanks += n
                continue

            if folded != raw:
                moves.append((raw, folded, n))
            elif folded not in CANONICAL_DOMAINS:
                # Left alone on purpose: a value we do not recognise is either a
                # real domain missing from the list or a taxonomy decision, and
                # neither is something a normaliser should make.
                unrecognised.append((folded, n))

        for raw, folded, n in moves:
            self.stdout.write(f"  {raw!r} → {folded!r}  ({n} rows)")
        if blanks:
            self.stdout.write(f"  '' → NULL  ({blanks} rows)")

        if unrecognised:
            self.stdout.write(
                self.style.WARNING(
                    "\nLeft as-is — not in the canonical list, and merging them "
                    "would be a taxonomy call, not a spelling fix:"
                )
            )
            for value, n in unrecognised:
                self.stdout.write(f"  {value!r}  ({n} rows)")

        if not moves and not blanks:
            self.stdout.write(self.style.SUCCESS("\nNothing to change."))
            return

        if dry_run:
            self.stdout.write(self.style.WARNING("\nDry run — nothing written."))
            return

        with transaction.atomic():
            changed = 0
            for raw, folded, n in moves:
                changed += Case.objects.filter(legal_domain=raw).update(
                    legal_domain=folded
                )
            emptied = Case.objects.filter(legal_domain='').update(legal_domain=None)

        self.stdout.write(
            self.style.SUCCESS(
                f"\nCanonicalised {changed} rows; {emptied} blanks set to NULL."
            )
        )
