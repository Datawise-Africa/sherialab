"""Contract and regression tests for the high-impact performance changes."""
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from apps.chatbot.models import Case, Conversation, Message, SavedCase
from apps.marketplace.models import (
    FirmOffice, FirmProfile, FirmRosterMember, LawyerProfile, PracticeArea, ProfileStatus,
)


class SearchHotpathTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            email='speed-test@example.com', password='localtestpass1234'
        )
        cls.cases = [
            Case.objects.create(case_name=f'Example {i} v Republic',
                                case_number=f'A-{i}', year=2024, summary_text='Summary')
            for i in range(5)
        ]
        SavedCase.objects.create(user=cls.user, case_id=str(cls.cases[0].id))

    def setUp(self):
        self.client = APIClient()
        cache.clear()

    def test_saved_flags_are_batched(self):
        self.client.force_authenticate(user=self.user)
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get('/api/chatbot/search/cases/', {
                'page_size': 10, 'include_facets': 0,
            })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['pagination']['total'], 5)
        self.assertEqual(response.data['facets'], {})
        flags = {row['id']: row['saved'] for row in response.data['results']}
        self.assertTrue(flags[self.cases[0].id])
        self.assertEqual(sum(flags.values()), 1)
        saved_sql = [q for q in queries if 'chatbot_savedcase' in q['sql'].lower()]
        self.assertEqual(len(saved_sql), 1, 'Saving status must be batched across the page')

    def test_conversation_list_message_count(self):
        conversations = [Conversation.objects.create(user=self.user, title=f'Topic {i}') for i in range(3)]
        for conversation in conversations:
            Message.objects.create(conversation=conversation, role='user', content='Question')
        self.client.force_authenticate(user=self.user)
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get('/api/chatbot/conversations/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual([r['message_count'] for r in response.data], [1, 1, 1])
        # The `Count` annotation avoids fetching COUNT(*) separately per item.
        count_sql = [q for q in queries if 'count(' in q['sql'].lower()]
        self.assertLessEqual(len(count_sql), 1)

    def test_health_endpoints(self):
        self.assertEqual(self.client.get('/health/live/').status_code, 200)
        self.assertEqual(self.client.get('/health/ready/').status_code, 200)


class MarketplaceHotpathTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.area = PracticeArea.objects.create(name='Test Area', slug='test-area')
        for i in range(4):
            firm = FirmProfile.objects.create(name=f'Firm {i}', status=ProfileStatus.APPROVED,
                                              average_rating=4.0 + i / 10, review_count=i)
            FirmOffice.objects.create(firm=firm, city='Nairobi', is_primary=True)
            roster = FirmRosterMember.objects.create(
                firm=firm, full_name=f'Advocate {i}', practising_number=f'LSK/TEST/{i}'
            )
            roster.practice_areas.add(cls.area)
        for i in range(4):
            user = get_user_model().objects.create_user(
                email=f'speed-lawyer-{i}@example.com', password='localtestpass1234'
            )
            LawyerProfile.objects.create(user=user, first_name='Lawyer', last_name=str(i),
                                         status=ProfileStatus.APPROVED,
                                         average_rating=4.5 + i / 10, review_count=i)

    def setUp(self):
        self.client = APIClient()

    def test_combined_marketplace_pages_and_count(self):
        first = self.client.get('/api/marketplace/search/?page=1&page_size=3')
        second = self.client.get('/api/marketplace/search/?page=2&page_size=3')
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(first.data['count'], 8)
        self.assertEqual(second.data['count'], 8)
        ids_a = {(row['type'], row['id']) for row in first.data['results']}
        ids_b = {(row['type'], row['id']) for row in second.data['results']}
        self.assertEqual(len(ids_a), 3)
        self.assertTrue(ids_a.isdisjoint(ids_b))
        firms = [item for item in first.data['results'] + second.data['results'] if item['type'] == 'firm']
        for firm in firms:
            self.assertEqual(firm['location'], 'Nairobi, Kenya')
            self.assertEqual([area['slug'] for area in firm['practice_areas']], ['test-area'])
