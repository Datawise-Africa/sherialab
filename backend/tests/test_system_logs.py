"""
The admin log viewer: reading the server's own log without a shell.

Two properties matter more than the rest. A traceback must arrive as one entry,
because an exception split across twenty rows is an exception nobody reads. And
a 73 MB file must not become a 73 MB response — the reader takes a bounded tail
and says so.
"""

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.admin import logs
from apps.authentication.models import User

VERBOSE = (
    "[2026-08-30 09:15:01,001] INFO audit (views:88) — Application approved\n"
    "[2026-08-30 09:15:02,002] WARNING django.request (log:248) — Bad Request: /auth/login/\n"
    "[2026-08-30 09:15:03,003] ERROR django.request (log:241) — Internal Server Error: /api/chatbot/\n"
    "Traceback (most recent call last):\n"
    '  File "views.py", line 12, in post\n'
    "    raise ValueError('no')\n"
    "ValueError: no\n"
)


def write_log(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text)
    return path


class LogParsingTests(TestCase):
    def test_reads_the_formatter_the_project_writes(self):
        first = logs.parse(VERBOSE)[0]

        self.assertEqual(first['timestamp'], '2026-08-30 09:15:01,001')
        self.assertEqual(first['level'], 'INFO')
        self.assertEqual(first['logger'], 'audit')
        self.assertEqual(first['origin'], 'views:88')
        self.assertEqual(first['message'], 'Application approved')

    def test_a_traceback_stays_with_the_error_that_raised_it(self):
        entries = logs.parse(VERBOSE)

        self.assertEqual(len(entries), 3, 'the traceback is not its own entry')
        self.assertIn('ValueError: no', entries[-1]['message'])
        self.assertIn('line 12, in post', entries[-1]['message'])

    def test_severity_is_three_colours_not_five_levels(self):
        self.assertEqual(logs.severity_of('CRITICAL'), 'error')
        self.assertEqual(logs.severity_of('ERROR'), 'error')
        self.assertEqual(logs.severity_of('WARNING'), 'warning')
        self.assertEqual(logs.severity_of('INFO'), 'ok')
        self.assertEqual(logs.severity_of('DEBUG'), 'ok')

    def test_an_unrecognised_level_is_not_treated_as_fine(self):
        # Better to draw an eye to something unclassified than to paint it
        # green and have it scrolled past.
        self.assertEqual(logs.severity_of('SOMETHING_NEW'), 'warning')

    def test_text_before_the_first_header_is_dropped(self):
        # A tail routinely starts mid-entry; a fragment is not a record.
        entries = logs.parse('inside a message\n' + VERBOSE)
        self.assertEqual(len(entries), 3)
        self.assertEqual(entries[0]['message'], 'Application approved')


class LogTailTests(TestCase):
    def test_a_short_file_is_read_whole(self):
        path = write_log(self.tmp, 'audit.log', VERBOSE)
        text, truncated = logs.tail(path)

        self.assertFalse(truncated)
        self.assertIn('Application approved', text)

    def test_a_long_file_is_read_from_the_end(self):
        noise = ''.join(
            f"[2026-08-30 09:00:00,000] INFO audit (x:1) — line {n}\n"
            for n in range(5000)
        )
        path = write_log(self.tmp, 'big.log', noise + VERBOSE)

        text, truncated = logs.tail(path, max_bytes=2000)

        self.assertTrue(truncated)
        self.assertLess(len(text), 2100)
        # The end of the file is what an administrator came for.
        self.assertIn('Internal Server Error', text)
        self.assertNotIn('line 0\n', text)

    def test_a_missing_file_is_empty_rather_than_an_error(self):
        text, truncated = logs.tail(self.tmp / 'not-here.log')
        self.assertEqual(text, '')
        self.assertFalse(truncated)

    def setUp(self):
        import tempfile
        from pathlib import Path

        self._dir = tempfile.TemporaryDirectory()
        self.tmp = Path(self._dir.name)
        self.addCleanup(self._dir.cleanup)


class SystemLogsEndpointTests(TestCase):
    def setUp(self):
        import tempfile
        from pathlib import Path

        cache.clear()
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.tmp = Path(self._dir.name)
        self.audit = write_log(self.tmp, 'audit.log', VERBOSE)

        self.admin = User.objects.create_superuser(
            email='admin@sheria.test', password='AdminPass123!'
        )
        self.client = APIClient()
        self.client.force_authenticate(self.admin)

    def get(self, **params):
        with override_settings(AUDIT_LOG_PATH=self.audit):
            return self.client.get(reverse('admin_analytics:system_logs'), params)

    def test_newest_first(self):
        results = self.get().json()['results']
        self.assertEqual(results[0]['level'], 'ERROR')
        self.assertEqual(results[-1]['level'], 'INFO')

    def test_every_entry_carries_a_colour(self):
        results = self.get().json()['results']
        self.assertEqual(
            [entry['severity'] for entry in results], ['error', 'warning', 'ok']
        )

    def test_the_summary_counts_what_needs_attention(self):
        body = self.get().json()
        self.assertEqual(body['severity_counts'], {'error': 1, 'warning': 1, 'ok': 1})

    def test_filtering_by_level(self):
        results = self.get(level='ERROR').json()['results']
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]['level'], 'ERROR')

    def test_filtering_by_two_levels(self):
        with override_settings(AUDIT_LOG_PATH=self.audit):
            response = self.client.get(
                reverse('admin_analytics:system_logs') + '?level=ERROR&level=WARNING'
            )
        self.assertEqual(len(response.json()['results']), 2)

    def test_searching_the_message(self):
        results = self.get(q='bad request').json()['results']
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]['level'], 'WARNING')

    def test_paging(self):
        body = self.get(page_size=2).json()
        self.assertEqual(body['count'], 3)
        self.assertEqual(len(body['results']), 2)
        self.assertEqual(len(self.get(page_size=2, page=2).json()['results']), 1)

    def test_a_page_size_is_capped(self):
        # Otherwise `?page_size=100000` is a way to ask for the whole window.
        self.assertEqual(self.get(page_size=100000).json()['page_size'], 200)

    def test_an_unknown_source_is_refused_by_name(self):
        response = self.get(source='/etc/passwd')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('audit', response.json()['sources'])

    def test_an_ordinary_user_cannot_read_the_server_log(self):
        client = APIClient()
        client.force_authenticate(
            User.objects.create_user(email='member@example.com', password='pw12345678')
        )
        response = client.get(reverse('admin_analytics:system_logs'))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_an_anonymous_visitor_cannot_read_the_server_log(self):
        response = APIClient().get(reverse('admin_analytics:system_logs'))
        self.assertIn(
            response.status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )
