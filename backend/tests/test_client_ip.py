"""
Who a request counts as, now that every browser arrives via the `/bff/*` proxy.

The free-usage backstop and the application throttle both bucket anonymous
callers by IP. Since the frontend moved to a cookie session the browser talks
to the React Router server, never to Django — so without the header contract
covered here, `REMOTE_ADDR` names that one machine and every visitor on the
site shares a single bucket: 60 chats a day for everyone, five applications an
hour for everyone.
"""

from unittest.mock import patch

from django.core.cache import cache
from django.test import RequestFactory, TestCase, override_settings

from apps.chatbot.throttling import (
    ClientIPScopedRateThrottle,
    enforce_free_quota,
    get_client_ip,
)

PROXY_SECRET = 'test-proxy-secret'
VISITOR = '203.0.113.44'
PROXY_MACHINE = '10.0.0.9'


class ClientIPTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()

    def _request(self, remote_addr=PROXY_MACHINE, **headers):
        request = self.factory.get('/api/chatbot/')
        request.META['REMOTE_ADDR'] = remote_addr
        request.META.update(headers)
        return request

    # --- The direct path: Nginx in front of Django, no proxy in between ---

    def test_falls_back_to_remote_addr_without_any_forwarded_header(self):
        self.assertEqual(get_client_ip(self._request(remote_addr=VISITOR)), VISITOR)

    def test_trusts_the_rightmost_forwarded_entry(self):
        # `$proxy_add_x_forwarded_for` appends what Nginx saw, so the last
        # entry is the real client and everything before it is client-supplied.
        request = self._request(
            HTTP_X_FORWARDED_FOR=f'198.51.100.1, {VISITOR}'
        )
        self.assertEqual(get_client_ip(request), VISITOR)

    def test_a_spoofed_leading_entry_does_not_change_the_bucket(self):
        first = self._request(HTTP_X_FORWARDED_FOR=f'1.1.1.1, {VISITOR}')
        second = self._request(HTTP_X_FORWARDED_FOR=f'2.2.2.2, {VISITOR}')
        self.assertEqual(get_client_ip(first), get_client_ip(second))

    # --- The proxied path: our own frontend naming the visitor ---

    @override_settings(BFF_PROXY_SECRET=PROXY_SECRET)
    def test_the_proxy_may_name_the_visitor_with_the_shared_secret(self):
        request = self._request(
            HTTP_X_PROXY_AUTH=PROXY_SECRET,
            HTTP_X_CLIENT_IP=VISITOR,
        )
        self.assertEqual(get_client_ip(request), VISITOR)

    @override_settings(BFF_PROXY_SECRET=PROXY_SECRET)
    def test_the_claim_is_ignored_without_the_secret(self):
        # Otherwise anyone reaching Django directly could rotate buckets by
        # inventing an IP, which is exactly what this backstop exists to stop.
        request = self._request(HTTP_X_CLIENT_IP=VISITOR)
        self.assertEqual(get_client_ip(request), PROXY_MACHINE)

    @override_settings(BFF_PROXY_SECRET=PROXY_SECRET)
    def test_the_claim_is_ignored_with_the_wrong_secret(self):
        request = self._request(
            HTTP_X_PROXY_AUTH='not-the-secret',
            HTTP_X_CLIENT_IP=VISITOR,
        )
        self.assertEqual(get_client_ip(request), PROXY_MACHINE)

    @override_settings(BFF_PROXY_SECRET='')
    def test_an_unconfigured_deployment_ignores_the_header_entirely(self):
        request = self._request(
            HTTP_X_PROXY_AUTH='anything',
            HTTP_X_CLIENT_IP=VISITOR,
        )
        self.assertEqual(get_client_ip(request), PROXY_MACHINE)

    @override_settings(BFF_PROXY_SECRET=PROXY_SECRET)
    def test_a_blank_claim_falls_through_rather_than_bucketing_on_empty(self):
        request = self._request(
            HTTP_X_PROXY_AUTH=PROXY_SECRET,
            HTTP_X_CLIENT_IP='   ',
        )
        self.assertEqual(get_client_ip(request), PROXY_MACHINE)


@override_settings(
    BFF_PROXY_SECRET=PROXY_SECRET,
    FREE_DAILY_QUOTA={
        'chat': {'device': 3, 'ip': 6},
        'search': {'device': 5, 'ip': 200},
    },
)
class ProxiedQuotaTests(TestCase):
    """The regression this whole contract exists for."""

    def setUp(self):
        cache.clear()
        self.factory = RequestFactory()

    def _visitor(self, ip, anon_id):
        request = self.factory.post('/api/chatbot/conversations/x/messages/')
        # Every browser now arrives from the proxy machine, whoever they are.
        request.META['REMOTE_ADDR'] = PROXY_MACHINE
        request.META['HTTP_X_PROXY_AUTH'] = PROXY_SECRET
        request.META['HTTP_X_CLIENT_IP'] = ip
        request.META['HTTP_X_ANON_ID'] = anon_id
        request.user = None
        return request

    def test_one_visitor_exhausting_the_backstop_does_not_block_the_next(self):
        # Six chats from one address, which is that address's whole IP cap.
        for turn in range(6):
            enforce_free_quota(
                self._visitor('203.0.113.1', f'device-{turn}'), 'chat'
            )

        blocked = enforce_free_quota(
            self._visitor('203.0.113.1', 'device-7'), 'chat'
        )
        self.assertIsNotNone(blocked, 'the exhausted address should be refused')

        # A different visitor, same proxy. Before the header contract this was
        # the same bucket, and the site went dark for everyone once one
        # visitor — or one office — used the day's allowance up.
        self.assertIsNone(
            enforce_free_quota(self._visitor('203.0.113.2', 'device-8'), 'chat'),
            'a different address must have its own allowance',
        )


class ApplicationThrottleTests(TestCase):
    """The throttle itself, with the rate switched back on for this module."""

    def setUp(self):
        cache.clear()
        self.factory = RequestFactory()
        self.throttle = ClientIPScopedRateThrottle()
        self.throttle.scope = 'application_submit'

    def _request(self, client_ip):
        request = self.factory.post('/api/marketplace/applications/')
        request.META['REMOTE_ADDR'] = PROXY_MACHINE
        request.META['HTTP_X_PROXY_AUTH'] = PROXY_SECRET
        request.META['HTTP_X_CLIENT_IP'] = client_ip
        request.user = None
        return request

    @override_settings(BFF_PROXY_SECRET=PROXY_SECRET)
    def test_two_visitors_behind_the_proxy_get_separate_buckets(self):
        first = self.throttle.get_ident(self._request('203.0.113.10'))
        second = self.throttle.get_ident(self._request('203.0.113.11'))
        self.assertNotEqual(first, second)
        self.assertEqual(first, '203.0.113.10')

    @override_settings(BFF_PROXY_SECRET=PROXY_SECRET)
    def test_the_rate_still_applies_per_visitor(self):
        # The rates dict is bound at import, so the settings override that
        # disables throttling for the suite cannot be undone through settings.
        with patch.dict(
            ClientIPScopedRateThrottle.THROTTLE_RATES,
            {'application_submit': '5/hour'},
        ):
            allowed = [
                ClientIPScopedRateThrottle().allow_request(
                    self._request('203.0.113.20'), _ApplyView()
                )
                for _ in range(6)
            ]
        self.assertEqual(allowed, [True, True, True, True, True, False])

    @override_settings(BFF_PROXY_SECRET=PROXY_SECRET)
    def test_one_visitor_hitting_the_rate_does_not_lock_out_the_site(self):
        with patch.dict(
            ClientIPScopedRateThrottle.THROTTLE_RATES,
            {'application_submit': '5/hour'},
        ):
            for _ in range(6):
                ClientIPScopedRateThrottle().allow_request(
                    self._request('203.0.113.30'), _ApplyView()
                )

            self.assertTrue(
                ClientIPScopedRateThrottle().allow_request(
                    self._request('203.0.113.31'), _ApplyView()
                ),
                'a second applicant must still be able to apply',
            )


class _ApplyView:
    """The one attribute `ScopedRateThrottle` reads off the view."""

    throttle_scope = 'application_submit'
