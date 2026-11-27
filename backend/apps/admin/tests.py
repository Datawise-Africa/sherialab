"""Tests for the admin dashboard app."""

import uuid
from datetime import date, timedelta

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.authentication.models import User

from .models import ChatInteraction, InteractionFeedback
from .services import coerce_session_id, record_anonymous_interaction


def _login(client, user):
    """Authenticate an APITestCase client as ``user`` via JWT."""
    from rest_framework_simplejwt.tokens import RefreshToken

    refresh = RefreshToken.for_user(user)
    client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')


class ChatInteractionModelTests(APITestCase):
    def test_str_preview(self):
        interaction = ChatInteraction.objects.create(
            query='What is contract law?' * 10,
            response='Long answer',
        )
        text = str(interaction)
        self.assertTrue(text.endswith('...'))
        self.assertLessEqual(len(text), 65)

    def test_feedback_is_one_to_one(self):
        interaction = ChatInteraction.objects.create(query='q', response='r')
        InteractionFeedback.objects.create(interaction=interaction, liked=True)

        from django.db import IntegrityError, transaction
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                InteractionFeedback.objects.create(interaction=interaction, liked=False)


class ServicesTests(APITestCase):
    def test_coerce_session_id_accepts_uuid_string(self):
        value = str(uuid.uuid4())
        self.assertEqual(str(coerce_session_id(value)), value)

    def test_coerce_session_id_rejects_garbage(self):
        self.assertIsNone(coerce_session_id('not-a-uuid'))
        self.assertIsNone(coerce_session_id(None))
        self.assertIsNone(coerce_session_id(''))

    def test_record_anonymous_interaction_persists_row(self):
        session_id = uuid.uuid4()
        interaction = record_anonymous_interaction(
            query='hi',
            response='hello',
            session_id=session_id,
        )
        self.assertIsNotNone(interaction)
        self.assertEqual(interaction.query, 'hi')
        self.assertEqual(interaction.session_id, session_id)


class PermissionTests(APITestCase):
    """All /api/admin/ analytics endpoints require is_superuser."""

    def setUp(self):
        self.normal = User.objects.create_user(email='user@example.com', password='pw12345678')
        self.admin = User.objects.create_superuser(email='admin@example.com', password='pw12345678')

    def _assert_forbidden_without_admin(self, url, method='get'):
        # Anonymous -> 401
        self.client.credentials()
        resp = getattr(self.client, method)(url)
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED, url)

        # Normal user -> 403
        _login(self.client, self.normal)
        resp = getattr(self.client, method)(url)
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN, url)

    def test_stats_requires_superuser(self):
        self._assert_forbidden_without_admin(reverse('admin_analytics:dashboard_stats'))

    def test_users_overview_requires_superuser(self):
        self._assert_forbidden_without_admin(reverse('admin_analytics:users_overview'))

    def test_chat_logs_list_requires_superuser(self):
        self._assert_forbidden_without_admin(reverse('admin_analytics:chat_logs_list'))

    def test_chat_log_detail_requires_superuser(self):
        interaction = ChatInteraction.objects.create(query='q', response='r')
        url = reverse('admin_analytics:chat_log_detail', kwargs={'interaction_id': interaction.id})
        self._assert_forbidden_without_admin(url)


class DashboardStatsTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(email='admin@example.com', password='pw12345678')
        _login(self.client, self.admin)

        self.i1 = ChatInteraction.objects.create(query='a', response='A')
        self.i2 = ChatInteraction.objects.create(query='b', response='B')
        self.i3 = ChatInteraction.objects.create(query='c', response='C')

        InteractionFeedback.objects.create(interaction=self.i1, liked=True)
        InteractionFeedback.objects.create(interaction=self.i2, liked=False)

    def test_totals(self):
        resp = self.client.get(reverse('admin_analytics:dashboard_stats'))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        data = resp.json()
        self.assertEqual(data['total_queries'], 3)
        self.assertEqual(data['total_feedback'], 2)
        self.assertEqual(data['total_likes'], 1)
        self.assertEqual(data['total_dislikes'], 1)
        self.assertEqual(data['feedback_ratio'], 0.5)
        self.assertIn('queries_per_day', data)
        self.assertIn('feedback_trends', data)

    def test_window_defaults_to_a_week(self):
        data = self.client.get(reverse('admin_analytics:dashboard_stats')).json()
        self.assertEqual(data['days'], 7)
        self.assertEqual(
            date.fromisoformat(data['end_date']) - date.fromisoformat(data['start_date']),
            timedelta(days=6),
        )

    def test_window_honours_an_offered_range(self):
        data = self.client.get(
            reverse('admin_analytics:dashboard_stats'), {'days': 30}
        ).json()
        self.assertEqual(data['days'], 30)
        self.assertEqual(
            date.fromisoformat(data['end_date']) - date.fromisoformat(data['start_date']),
            timedelta(days=29),
        )

    def test_window_falls_back_when_the_range_is_not_offered(self):
        # Arbitrary windows would let a caller ask for a year of daily rows.
        for value in ('365', 'all', '', '-1'):
            data = self.client.get(
                reverse('admin_analytics:dashboard_stats'), {'days': value}
            ).json()
            self.assertEqual(data['days'], 7, value)

    def test_ratio_is_null_without_feedback(self):
        InteractionFeedback.objects.all().delete()
        resp = self.client.get(reverse('admin_analytics:dashboard_stats'))
        self.assertIsNone(resp.json()['feedback_ratio'])


class ChatLogOrderingTests(APITestCase):
    def setUp(self):
        admin = User.objects.create_superuser(email='admin@example.com', password='pw12345678')
        _login(self.client, admin)

        self.old = ChatInteraction.objects.create(query='old', response='O')
        self.new = ChatInteraction.objects.create(query='new', response='N')
        ChatInteraction.objects.filter(pk=self.old.pk).update(
            created_at=timezone.now() - timedelta(days=2)
        )
        InteractionFeedback.objects.create(interaction=self.old, liked=True)
        InteractionFeedback.objects.create(interaction=self.new, liked=False)

    def _queries(self, **params):
        resp = self.client.get(reverse('admin_analytics:chat_logs_list'), params)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        return [row['query_preview'] for row in resp.json()['results']]

    def test_defaults_to_newest_first(self):
        self.assertEqual(self._queries(), ['new', 'old'])

    def test_oldest_first(self):
        self.assertEqual(self._queries(ordering='oldest'), ['old', 'new'])

    def test_liked_first(self):
        self.assertEqual(self._queries(ordering='liked'), ['old', 'new'])

    def test_disliked_first(self):
        self.assertEqual(self._queries(ordering='disliked'), ['new', 'old'])

    def test_unknown_ordering_falls_back_to_newest(self):
        # An open ordering param would let a caller sort by any column.
        self.assertEqual(self._queries(ordering='response'), ['new', 'old'])


class UsersOverviewTests(APITestCase):
    def test_aggregate_only_no_pii(self):
        User.objects.create_user(email='a@example.com', password='pw12345678')
        User.objects.create_user(email='b@example.com', password='pw12345678', is_active=False)
        admin = User.objects.create_superuser(email='admin@example.com', password='pw12345678')
        _login(self.client, admin)

        resp = self.client.get(reverse('admin_analytics:users_overview'))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        data = resp.json()
        self.assertEqual(data['total_users'], 3)
        self.assertEqual(data['active_users'], 2)
        self.assertEqual(data['superusers'], 1)
        # Critical: no per-user fields, no emails
        body = resp.content.decode()
        self.assertNotIn('a@example.com', body)
        self.assertNotIn('admin@example.com', body)


class ChatLogsListTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(email='admin@example.com', password='pw12345678')
        _login(self.client, self.admin)

        self.session = uuid.uuid4()
        self.liked = ChatInteraction.objects.create(
            query='contract law basics', response='Contracts are agreements.',
            session_id=self.session,
        )
        self.disliked = ChatInteraction.objects.create(
            query='criminal procedure', response='Criminal procedure governs prosecution.',
        )
        self.none = ChatInteraction.objects.create(
            query='property rights', response='Ownership of tangible things.',
        )
        InteractionFeedback.objects.create(interaction=self.liked, liked=True)
        InteractionFeedback.objects.create(interaction=self.disliked, liked=False)

    def test_returns_paginated_list(self):
        resp = self.client.get(reverse('admin_analytics:chat_logs_list'))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        data = resp.json()
        self.assertIn('results', data)
        self.assertIn('count', data)
        self.assertEqual(data['count'], 3)

    def test_search_matches_query_and_response(self):
        resp = self.client.get(reverse('admin_analytics:chat_logs_list'), {'q': 'contract'})
        self.assertEqual(resp.json()['count'], 1)

        resp = self.client.get(reverse('admin_analytics:chat_logs_list'), {'q': 'prosecution'})
        self.assertEqual(resp.json()['count'], 1)

    def test_filter_by_feedback_liked(self):
        resp = self.client.get(reverse('admin_analytics:chat_logs_list'), {'feedback': 'liked'})
        ids = {r['id'] for r in resp.json()['results']}
        self.assertEqual(ids, {str(self.liked.id)})

    def test_filter_by_feedback_disliked(self):
        resp = self.client.get(reverse('admin_analytics:chat_logs_list'), {'feedback': 'disliked'})
        ids = {r['id'] for r in resp.json()['results']}
        self.assertEqual(ids, {str(self.disliked.id)})

    def test_filter_by_no_feedback(self):
        resp = self.client.get(reverse('admin_analytics:chat_logs_list'), {'feedback': 'none'})
        ids = {r['id'] for r in resp.json()['results']}
        self.assertEqual(ids, {str(self.none.id)})

    def test_filter_by_session_id(self):
        resp = self.client.get(
            reverse('admin_analytics:chat_logs_list'),
            {'session_id': str(self.session)},
        )
        self.assertEqual(resp.json()['count'], 1)

    def test_filter_by_date_range(self):
        old = ChatInteraction.objects.create(query='old', response='old')
        ChatInteraction.objects.filter(id=old.id).update(
            created_at=timezone.now() - timedelta(days=30),
        )
        today = timezone.localdate().isoformat()
        resp = self.client.get(
            reverse('admin_analytics:chat_logs_list'),
            {'date_from': today, 'date_to': today},
        )
        ids = {r['id'] for r in resp.json()['results']}
        self.assertNotIn(str(old.id), ids)

    def test_list_uses_previews_not_full_content(self):
        long_text = 'x' * 500
        ChatInteraction.objects.create(query=long_text, response=long_text)
        resp = self.client.get(reverse('admin_analytics:chat_logs_list'))
        for row in resp.json()['results']:
            self.assertLessEqual(len(row['query_preview']), 203)  # 200 + '...'
            self.assertLessEqual(len(row['response_preview']), 203)

    def test_pagination_respects_page_size(self):
        for i in range(30):
            ChatInteraction.objects.create(query=f'q{i}', response=f'r{i}')
        resp = self.client.get(reverse('admin_analytics:chat_logs_list'), {'page_size': 5})
        self.assertEqual(len(resp.json()['results']), 5)


class ChatLogDetailTests(APITestCase):
    def test_returns_full_interaction(self):
        admin = User.objects.create_superuser(email='admin@example.com', password='pw12345678')
        _login(self.client, admin)

        interaction = ChatInteraction.objects.create(query='deep q', response='deep r')
        InteractionFeedback.objects.create(interaction=interaction, liked=True)

        resp = self.client.get(
            reverse('admin_analytics:chat_log_detail', kwargs={'interaction_id': interaction.id})
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        data = resp.json()
        self.assertEqual(data['query'], 'deep q')
        self.assertEqual(data['response'], 'deep r')
        self.assertEqual(data['feedback']['liked'], True)

    def test_404_on_missing(self):
        admin = User.objects.create_superuser(email='admin@example.com', password='pw12345678')
        _login(self.client, admin)
        resp = self.client.get(
            reverse('admin_analytics:chat_log_detail', kwargs={'interaction_id': uuid.uuid4()})
        )
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)


class FeedbackSubmissionTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(email='user@example.com', password='pw12345678')
        self.interaction = ChatInteraction.objects.create(query='q', response='r')
        self.url = reverse(
            'admin_analytics:interaction_feedback',
            kwargs={'interaction_id': self.interaction.id},
        )

    def test_authentication_required(self):
        resp = self.client.post(self.url, {'liked': True}, format='json')
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_creates_feedback(self):
        _login(self.client, self.user)
        resp = self.client.post(self.url, {'liked': True}, format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertTrue(
            InteractionFeedback.objects.filter(interaction=self.interaction, liked=True).exists()
        )

    def test_rejects_duplicate_feedback(self):
        _login(self.client, self.user)
        self.client.post(self.url, {'liked': True}, format='json')
        resp = self.client.post(self.url, {'liked': False}, format='json')
        self.assertEqual(resp.status_code, status.HTTP_409_CONFLICT)

    def test_feedback_does_not_store_user_reference(self):
        _login(self.client, self.user)
        self.client.post(self.url, {'liked': True}, format='json')
        feedback = InteractionFeedback.objects.get(interaction=self.interaction)
        # No user-linking fields exist on the model at all
        self.assertFalse(hasattr(feedback, 'user'))
        self.assertFalse(hasattr(feedback, 'user_id'))

    def test_requires_liked_in_body(self):
        _login(self.client, self.user)
        resp = self.client.post(self.url, {}, format='json')
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_404_on_missing_interaction(self):
        _login(self.client, self.user)
        url = reverse(
            'admin_analytics:interaction_feedback',
            kwargs={'interaction_id': uuid.uuid4()},
        )
        resp = self.client.post(url, {'liked': True}, format='json')
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)


class LoginResponseTests(APITestCase):
    def test_login_response_includes_is_superuser(self):
        admin = User.objects.create_superuser(email='admin@example.com', password='pw12345678')
        resp = self.client.post(
            reverse('login'),
            {'email': admin.email, 'password': 'pw12345678'},
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn('user', resp.json())
        self.assertTrue(resp.json()['user']['is_superuser'])

    def test_login_response_is_superuser_false_for_normal(self):
        # `create_user` leaves the account unverified, which login refuses —
        # the test was asserting 200 against a 403 the product intends.
        normal = User.objects.create_user(email='user@example.com', password='pw12345678')
        normal.is_verified = True
        normal.save(update_fields=['is_verified'])
        resp = self.client.post(
            reverse('login'),
            {'email': normal.email, 'password': 'pw12345678'},
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertFalse(resp.json()['user']['is_superuser'])

    def test_login_is_refused_until_the_email_is_verified(self):
        User.objects.create_user(email='unverified@example.com', password='pw12345678')
        resp = self.client.post(
            reverse('login'),
            {'email': 'unverified@example.com', 'password': 'pw12345678'},
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(resp.json()['code'], 'email_not_verified')
