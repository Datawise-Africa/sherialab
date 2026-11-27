"""
Notifications: the triggers in spec §52, the feed, and the guarantee that
delivery never breaks the thing that caused it (spec §97).

The property under test throughout is resilience rather than delivery. A
notification is a courtesy; the acceptance, the message and the moderation
decision are the operations. If SMTP is down, all three must still happen.
"""

from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.marketplace.models import (
    Conversation,
    FirmMember,
    FirmMemberRole,
    FirmProfile,
    LawyerProfile,
    LegalRequest,
    Notification,
    NotificationKind,
    PracticeArea,
    ProfileStatus,
    Review,
)

User = get_user_model()

NOTIFICATIONS = '/api/marketplace/notifications/'
REQUESTS = '/api/marketplace/requests/'


def make_user(email, **kwargs):
    return User.objects.create_user(email=email, password='pass12345', **kwargs)


def auth(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def make_lawyer(email='advocate@example.com'):
    user = make_user(email)
    profile = LawyerProfile.objects.create(
        user=user, first_name='Asha', last_name='Njeri',
        display_name='Asha Njeri', status=ProfileStatus.APPROVED,
    )
    return user, profile


def make_request(client_user, lawyer, *, accepted_by=None):
    request = LegalRequest.objects.create(
        client=client_user,
        lawyer=lawyer,
        practice_area=PracticeArea.objects.get(slug='criminal-law'),
        title='Arrested at a roadblock',
        description='I was arrested yesterday evening and held overnight.',
        contact_name='Peter Otieno',
    )
    if accepted_by:
        request.accept(actor=accepted_by)
    return request


class RequestNotificationTests(TestCase):
    """Spec §52 — new request, accepted, declined."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.client_user = make_user('client@example.com')
        self.lawyer_user, self.lawyer = make_lawyer()
        mail.outbox = []

    def send_request(self):
        return auth(self.client_user).post(
            REQUESTS,
            {
                'lawyer': self.lawyer.pk,
                'practice_area': 'criminal-law',
                'title': 'Arrested at a roadblock',
                'description': 'I was arrested yesterday evening and held overnight.',
            },
            format='json',
        )

    def test_the_professional_is_notified_of_a_new_request(self):
        self.send_request()

        notification = Notification.objects.get(recipient=self.lawyer_user)
        self.assertEqual(notification.kind, NotificationKind.REQUEST_RECEIVED)
        self.assertEqual(notification.link, '/marketplace/inbox')

    def test_the_client_is_not_notified_of_their_own_request(self):
        self.send_request()

        self.assertFalse(
            Notification.objects.filter(recipient=self.client_user).exists()
        )

    def test_the_client_is_notified_when_accepted_with_the_note(self):
        request = self.send_request()
        request_id = request.data['id']

        auth(self.lawyer_user).post(
            f'{REQUESTS}{request_id}/accept/',
            {'note': 'Happy to help — Thursday at 10.'},
            format='json',
        )

        notification = Notification.objects.get(
            recipient=self.client_user, kind=NotificationKind.REQUEST_ACCEPTED
        )
        self.assertIn('Thursday', notification.body)

    def test_the_client_is_notified_when_declined(self):
        request = self.send_request()

        auth(self.lawyer_user).post(
            f'{REQUESTS}{request.data["id"]}/decline/',
            {'note': 'Outside my practice area.'},
            format='json',
        )

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.client_user,
                kind=NotificationKind.REQUEST_DECLINED,
            ).exists()
        )

    def test_an_accepted_request_emails_the_client(self):
        request = self.send_request()
        mail.outbox = []

        # Delivery is deferred to `transaction.on_commit`, which a TestCase
        # never reaches on its own — that deferral is the point, so the test
        # runs the callbacks rather than working around it.
        with self.captureOnCommitCallbacks(execute=True):
            auth(self.lawyer_user).post(
                f'{REQUESTS}{request.data["id"]}/accept/', {}, format='json'
            )

        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('client@example.com', mail.outbox[0].to)


class FirmNotificationTests(TestCase):
    """A firm's requests reach its administrators, and nobody else."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.firm = FirmProfile.objects.create(
            name='Njoroge & Co', status=ProfileStatus.APPROVED
        )
        self.admin = make_user('firmadmin@firm.example')
        self.associate = make_user('associate@firm.example')
        FirmMember.objects.create(
            firm=self.firm, user=self.admin, role=FirmMemberRole.FIRM_ADMIN
        )
        FirmMember.objects.create(
            firm=self.firm, user=self.associate, role=FirmMemberRole.ASSOCIATE
        )
        self.client_user = make_user('client@example.com')

    def test_only_firm_administrators_are_notified(self):
        auth(self.client_user).post(
            REQUESTS,
            {
                'firm': self.firm.pk,
                'practice_area': 'criminal-law',
                'title': 'Company dispute',
                'description': 'We have a contract dispute with a supplier.',
            },
            format='json',
        )

        self.assertTrue(Notification.objects.filter(recipient=self.admin).exists())
        # An associate cannot answer firm requests (spec §84), so telling them
        # about work they cannot take is noise.
        self.assertFalse(
            Notification.objects.filter(recipient=self.associate).exists()
        )


class MessageNotificationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.client_user = make_user('client@example.com')
        self.lawyer_user, self.lawyer = make_lawyer()
        self.request = make_request(
            self.client_user, self.lawyer, accepted_by=self.lawyer_user
        )
        self.conversation = Conversation.objects.get()
        Notification.objects.all().delete()
        mail.outbox = []

    def send(self, user, content):
        return auth(user).post(
            f'/api/marketplace/conversations/{self.conversation.pk}/messages/',
            {'content': content},
            format='json',
        )

    def test_the_other_side_is_notified(self):
        self.send(self.lawyer_user, 'I can take this on.')

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.client_user,
                kind=NotificationKind.MESSAGE_RECEIVED,
            ).exists()
        )

    def test_the_sender_is_not_notified(self):
        self.send(self.lawyer_user, 'I can take this on.')

        self.assertFalse(
            Notification.objects.filter(recipient=self.lawyer_user).exists()
        )

    def test_messages_do_not_send_email(self):
        """
        A busy thread would otherwise generate an email per line, which trains
        people to filter the sender — and then they miss the acceptance too.
        """
        self.send(self.lawyer_user, 'One')
        self.send(self.client_user, 'Two')

        self.assertEqual(len(mail.outbox), 0)


class ModerationNotificationTests(TestCase):
    """The gap this feature existed to close: rejection notes reaching someone."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.admin = make_user('admin@example.com', is_staff=True, is_superuser=True)
        self.lawyer_user, self.lawyer = make_lawyer()
        self.lawyer.status = ProfileStatus.SUBMITTED
        self.lawyer.save(update_fields=['status'])
        mail.outbox = []

    def decide(self, action, notes=''):
        return auth(self.admin).post(
            f'/api/marketplace/admin/lawyers/{self.lawyer.pk}/',
            {'action': action, 'notes': notes},
            format='json',
        )

    def test_approval_notifies_the_advocate(self):
        self.decide('approved')

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.lawyer_user,
                kind=NotificationKind.PROFILE_APPROVED,
            ).exists()
        )

    def test_rejection_carries_the_moderators_notes(self):
        self.decide('rejected', 'Your practising certificate has expired.')

        notification = Notification.objects.get(
            recipient=self.lawyer_user, kind=NotificationKind.PROFILE_REJECTED
        )
        self.assertIn('practising certificate', notification.body)

    def test_a_moderation_decision_is_emailed(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.decide('rejected', 'Your practising certificate has expired.')

        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('advocate@example.com', mail.outbox[0].to)
        self.assertIn('practising certificate', mail.outbox[0].body)

    def test_info_requested_notifies_separately_from_rejection(self):
        self.decide('info_requested', 'Please add your county.')

        self.assertTrue(
            Notification.objects.filter(
                kind=NotificationKind.PROFILE_INFO_REQUESTED
            ).exists()
        )


class ReviewNotificationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.client_user = make_user('client@example.com')
        self.lawyer_user, self.lawyer = make_lawyer()
        self.request = make_request(
            self.client_user, self.lawyer, accepted_by=self.lawyer_user
        )
        Notification.objects.all().delete()

    def test_the_professional_is_notified_of_a_new_review(self):
        auth(self.client_user).post(
            '/api/marketplace/reviews/',
            {'legal_request': self.request.pk, 'rating': 5, 'comment': 'Excellent.'},
            format='json',
        )

        notification = Notification.objects.get(recipient=self.lawyer_user)
        self.assertEqual(notification.kind, NotificationKind.REVIEW_RECEIVED)

    def test_a_one_star_review_is_announced_neutrally(self):
        """This fires for bad reviews too; a cheerful subject would mock them."""
        auth(self.client_user).post(
            '/api/marketplace/reviews/',
            {'legal_request': self.request.pk, 'rating': 1, 'comment': 'Unresponsive.'},
            format='json',
        )

        notification = Notification.objects.get(recipient=self.lawyer_user)
        self.assertIn('1-star', notification.title)


class DeliveryResilienceTests(TestCase):
    """
    The guarantee that matters: a broken mail server must not break the
    marketplace.
    """

    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.client_user = make_user('client@example.com')
        self.lawyer_user, self.lawyer = make_lawyer()

    def test_a_failing_mail_server_does_not_break_acceptance(self):
        request = make_request(self.client_user, self.lawyer)

        with patch(
            'apps.marketplace.notifications.send_mail',
            side_effect=OSError('SMTP unreachable'),
        ):
            response = auth(self.lawyer_user).post(
                f'{REQUESTS}{request.pk}/accept/', {}, format='json'
            )

        self.assertEqual(response.status_code, 200)
        request.refresh_from_db()
        self.assertEqual(request.status, 'accepted')

    def test_the_notification_survives_a_failed_email(self):
        """The feed is the primary channel; email is the courtesy copy."""
        request = make_request(self.client_user, self.lawyer)

        with patch(
            'apps.marketplace.notifications.send_mail',
            side_effect=OSError('SMTP unreachable'),
        ), self.captureOnCommitCallbacks(execute=True):
            auth(self.lawyer_user).post(
                f'{REQUESTS}{request.pk}/accept/', {}, format='json'
            )

        notification = Notification.objects.get(
            recipient=self.client_user, kind=NotificationKind.REQUEST_ACCEPTED
        )
        # Recorded as unsent, so "were they told?" stays answerable.
        self.assertFalse(notification.email_sent)

    def test_a_successful_email_is_recorded(self):
        request = make_request(self.client_user, self.lawyer)

        with self.captureOnCommitCallbacks(execute=True):
            auth(self.lawyer_user).post(
                f'{REQUESTS}{request.pk}/accept/', {}, format='json'
            )

        notification = Notification.objects.get(
            recipient=self.client_user, kind=NotificationKind.REQUEST_ACCEPTED
        )
        self.assertTrue(notification.email_sent)


class NotificationFeedTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.user = make_user('reader@example.com')
        self.other = make_user('other@example.com')
        for index in range(3):
            Notification.objects.create(
                recipient=self.user,
                kind=NotificationKind.MESSAGE_RECEIVED,
                title=f'Message {index}',
            )
        Notification.objects.create(
            recipient=self.other,
            kind=NotificationKind.MESSAGE_RECEIVED,
            title='Not yours',
        )

    def test_the_feed_shows_only_your_own(self):
        response = auth(self.user).get(NOTIFICATIONS)

        self.assertEqual(response.data['count'], 3)
        self.assertEqual(response.data['unread_count'], 3)

    def test_anonymous_users_get_nothing(self):
        response = APIClient().get(NOTIFICATIONS)

        self.assertEqual(response.status_code, 401)

    def test_marking_one_read_leaves_the_others(self):
        target = Notification.objects.filter(recipient=self.user).first()

        response = auth(self.user).post(f'{NOTIFICATIONS}{target.pk}/read/')

        self.assertEqual(response.data['unread_count'], 2)

    def test_marking_all_read_clears_the_badge(self):
        response = auth(self.user).post(f'{NOTIFICATIONS}read/')

        self.assertEqual(response.data['unread_count'], 0)

    def test_another_users_notification_is_404(self):
        theirs = Notification.objects.get(recipient=self.other)

        response = auth(self.user).post(f'{NOTIFICATIONS}{theirs.pk}/read/')

        self.assertEqual(response.status_code, 404)

    def test_marking_read_is_idempotent(self):
        target = Notification.objects.filter(recipient=self.user).first()
        auth(self.user).post(f'{NOTIFICATIONS}{target.pk}/read/')
        target.refresh_from_db()
        first_read_at = target.read_at

        auth(self.user).post(f'{NOTIFICATIONS}{target.pk}/read/')
        target.refresh_from_db()

        self.assertEqual(target.read_at, first_read_at)

    def test_the_unread_filter_narrows_the_list_but_not_the_count(self):
        target = Notification.objects.filter(recipient=self.user).first()
        target.mark_read()

        response = auth(self.user).get(f'{NOTIFICATIONS}?unread=true')

        self.assertEqual(response.data['count'], 2)
        self.assertEqual(response.data['unread_count'], 2)


class InvitationEmailTests(TestCase):
    """The invitation link now reaches the client without the professional."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.lawyer_user, self.lawyer = make_lawyer()
        mail.outbox = []

    def test_creating_an_invitation_emails_the_client_the_link(self):
        response = auth(self.lawyer_user).post(
            '/api/marketplace/invitations/',
            {'client_name': 'James Mwangi', 'email': 'james@example.com'},
            format='json',
        )

        self.assertTrue(response.data['email_sent'])
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('review-invitation/', mail.outbox[0].body)

    def test_a_phone_only_invitation_sends_nothing(self):
        response = auth(self.lawyer_user).post(
            '/api/marketplace/invitations/',
            {'client_name': 'James Mwangi', 'phone': '+254700000000'},
            format='json',
        )

        self.assertFalse(response.data['email_sent'])
        self.assertEqual(len(mail.outbox), 0)

    def test_the_link_is_still_returned_when_email_fails(self):
        """The professional must always be able to fall back to sharing it."""
        with patch(
            'apps.marketplace.notifications.send_mail',
            side_effect=OSError('SMTP unreachable'),
        ):
            response = auth(self.lawyer_user).post(
                '/api/marketplace/invitations/',
                {'client_name': 'James Mwangi', 'email': 'james@example.com'},
                format='json',
            )

        self.assertEqual(response.status_code, 201)
        self.assertFalse(response.data['email_sent'])
        self.assertIsNotNone(response.data['invite_url'])
