"""The anonymous free allowance: three chats a day, then an account."""

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import RequestFactory, TestCase, override_settings

from apps.chatbot.throttling import enforce_free_quota

User = get_user_model()


@override_settings(
    FREE_DAILY_QUOTA={
        'chat': {'device': 3, 'ip': 60},
        'search': {'device': 5, 'ip': 200},
    }
)
class FreeChatQuotaTests(TestCase):
    def setUp(self):
        cache.clear()
        self.factory = RequestFactory()

    def _request(self, anon_id='device-under-test', ip='198.51.100.7'):
        request = self.factory.post('/api/chatbot/conversations/x/messages/')
        request.META['HTTP_X_ANON_ID'] = anon_id
        request.META['REMOTE_ADDR'] = ip
        request.user = None
        return request

    def test_three_are_free_and_the_fourth_is_refused(self):
        for attempt in range(3):
            self.assertIsNone(
                enforce_free_quota(self._request(), 'chat'),
                f'chat {attempt + 1} should be free',
            )

        blocked = enforce_free_quota(self._request(), 'chat')
        self.assertIsNotNone(blocked)
        self.assertEqual(blocked.status_code, 403)
        # The client keys the auth wall off this exact shape.
        self.assertEqual(blocked.data['reason'], 'free_limit_reached')
        self.assertEqual(blocked.data['feature'], 'chat')
        self.assertEqual(blocked.data['limit'], 3)

    def test_a_refused_request_is_not_also_counted(self):
        for _ in range(4):
            enforce_free_quota(self._request(), 'chat')

        # A second device on the same IP still has its own three, which it
        # would not if rejections kept charging the shared IP counter.
        other = self._request(anon_id='a-different-device')
        self.assertIsNone(enforce_free_quota(other, 'chat'))

    def test_devices_are_counted_separately(self):
        for _ in range(3):
            enforce_free_quota(self._request(anon_id='device-a'), 'chat')

        self.assertIsNone(
            enforce_free_quota(self._request(anon_id='device-b'), 'chat')
        )

    def test_a_missing_header_does_not_buy_extra_turns(self):
        request = self.factory.post('/api/chatbot/conversations/x/messages/')
        request.META['REMOTE_ADDR'] = '198.51.100.8'
        request.user = None

        for _ in range(3):
            self.assertIsNone(enforce_free_quota(request, 'chat'))
        self.assertIsNotNone(enforce_free_quota(request, 'chat'))

    def test_signing_in_lifts_the_limit(self):
        user = User.objects.create_user(
            email='member@example.com', password='StrongPassw0rd!'
        )
        for _ in range(4):
            enforce_free_quota(self._request(), 'chat')

        request = self._request()
        request.user = user
        self.assertIsNone(enforce_free_quota(request, 'chat'))
