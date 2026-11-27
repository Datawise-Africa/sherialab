"""Download a reviewed Kenya Law source manifest safely and resumably."""

from datetime import datetime, timezone
import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.chatbot.ingest.kenya_law import (
    DiscoveredSource, KenyaLawClient, read_manifest, slugify,
)
from apps.chatbot.ingest.source_catalog import legislation_sources


def _builtins() -> list[DiscoveredSource]:
    return [DiscoveredSource(
        source_id=spec.source_id, title=spec.title, work_uri=spec.work_uri,
        expression_uri=spec.expression_uri,
        expression_date=spec.expression_date.isoformat(),
        instrument_type=spec.instrument_type, web_url=spec.source_url,
        html_url=f"https://new.kenyalaw.org{spec.expression_uri}",
        pdf_url=spec.download_url,
    ) for spec in legislation_sources()]


class Command(BaseCommand):
    help = "Download reviewed Kenya Law sources with retries, pacing and checksums"

    def add_arguments(self, parser):
        parser.add_argument('--manifest')
        parser.add_argument('--source-id', action='append', default=[])
        parser.add_argument('--title-contains', default='')
        parser.add_argument('--output-dir', default='data')
        parser.add_argument('--format', choices=('pdf', 'html', 'both'), default='pdf')
        parser.add_argument('--overwrite', action='store_true')
        parser.add_argument('--continue-on-error', action='store_true')
        parser.add_argument('--limit', type=int, default=0)
        parser.add_argument('--rate-limit', type=float, default=1.0)
        parser.add_argument('--timeout', type=int, default=120)
        parser.add_argument('--retries', type=int, default=4)
        parser.add_argument('--user-agent', default=None)

    def handle(self, *args, **options):
        try:
            sources = (read_manifest(Path(options['manifest']))
                       if options['manifest'] else _builtins())
        except Exception as exc:
            raise CommandError(f"Could not read source manifest: {exc}") from exc
        selected = set(options['source_id'])
        if selected:
            known = {item.source_id for item in sources}
            missing = sorted(selected - known)
            if missing:
                raise CommandError(f"Unknown source id(s): {', '.join(missing)}")
            sources = [item for item in sources if item.source_id in selected]
        needle = options['title_contains'].casefold().strip()
        if needle:
            sources = [item for item in sources if needle in item.title.casefold()]
        if options['limit'] > 0:
            sources = sources[:options['limit']]
        if not sources:
            raise CommandError("No legal sources matched the requested filters")

        kwargs = {'min_interval': options['rate_limit'], 'timeout': options['timeout'],
                  'retries': options['retries']}
        if options['user_agent']:
            kwargs['user_agent'] = options['user_agent']
        client = KenyaLawClient(**kwargs)
        output_dir = Path(options['output_dir'])
        builtin_filenames = {spec.source_id: spec.filenames[0] for spec in legislation_sources()}
        formats = ('html', 'pdf') if options['format'] == 'both' else (options['format'],)
        results, failures = [], 0
        for index, source in enumerate(sources, start=1):
            self.stdout.write(f"[{index}/{len(sources)}] {source.title}")
            for source_format in formats:
                suffix = '.pdf' if source_format == 'pdf' else '.html'
                filename = (
                    builtin_filenames[source.source_id]
                    if not options['manifest'] and source_format == 'pdf'
                    else f"{slugify(source.title)}--{source.source_id}{suffix}"
                )
                destination = output_dir / filename
                url = source.pdf_url if source_format == 'pdf' else source.html_url
                try:
                    result = client.download(url, destination,
                        expected_format=source_format, overwrite=options['overwrite'])
                    result.update({
                        'source_id': source.source_id, 'title': source.title,
                        'work_uri': source.work_uri,
                        'expression_uri': source.expression_uri,
                        'expression_date': source.expression_date,
                        'instrument_type': source.instrument_type,
                        'format': source_format, 'source_url': source.web_url,
                    })
                    results.append(result)
                    self.stdout.write(self.style.SUCCESS(
                        f"  {result['status']}: {destination} ({result['bytes']:,} bytes)"))
                except Exception as exc:
                    failures += 1
                    results.append({'status': 'failed', 'source_id': source.source_id,
                        'format': source_format, 'url': url, 'error': str(exc)})
                    self.stderr.write(self.style.ERROR(f"  failed: {exc}"))
                    if not options['continue_on_error']:
                        self._write_report(output_dir, results)
                        raise CommandError(
                            f"Could not download {source.source_id}; partial report saved") from exc
        report = self._write_report(output_dir, results)
        message = (f"Completed {len(results) - failures:,} files; "
                   f"{failures:,} failed. Report: {report}")
        if failures:
            raise CommandError(message)
        self.stdout.write(self.style.SUCCESS(message))

    @staticmethod
    def _write_report(output_dir: Path, results: list[dict]) -> Path:
        output_dir.mkdir(parents=True, exist_ok=True)
        report = output_dir / 'legal_sources_download_report.json'
        payload = {'schema_version': 1,
                   'generated_at': datetime.now(timezone.utc).isoformat(),
                   'results': results}
        temporary = report.with_suffix('.json.part')
        temporary.write_text(json.dumps(payload, indent=2) + '\n', encoding='utf-8')
        temporary.replace(report)
        return report