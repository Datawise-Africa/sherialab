"""Discover current Kenya Law instruments and write a reviewable manifest."""

from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from apps.chatbot.ingest.kenya_law import KenyaLawClient, LEGISLATION_INDEX, write_manifest


class Command(BaseCommand):
    help = "Discover current public Kenya Law legislation into a JSON manifest"

    def add_arguments(self, parser):
        parser.add_argument('--output', default='data/legal_sources_manifest.json')
        parser.add_argument('--title-contains', default='')
        parser.add_argument('--limit', type=int, default=0)
        parser.add_argument('--max-pages', type=int, default=100)
        parser.add_argument('--rate-limit', type=float, default=1.0)
        parser.add_argument('--user-agent', default=None)

    def handle(self, *args, **options):
        kwargs = {"min_interval": options['rate_limit']}
        if options['user_agent']:
            kwargs['user_agent'] = options['user_agent']
        client = KenyaLawClient(**kwargs)
        try:
            sources = client.discover(title_contains=options['title_contains'],
                                      limit=max(0, options['limit']),
                                      max_pages=max(1, options['max_pages']))
        except Exception as exc:
            raise CommandError(f"Could not discover Kenya Law legislation: {exc}") from exc
        if not sources:
            raise CommandError("Discovery returned no matching instruments")
        output = Path(options['output'])
        write_manifest(output, sources, discovery_url=LEGISLATION_INDEX)
        self.stdout.write(self.style.SUCCESS(
            f"Wrote {len(sources):,} current instruments to {output}"))