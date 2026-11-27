"""
Adding an advocate to a firm's roster after the firm is live.

The roster is verified, and a firm's practice areas are derived from it, so a
firm asks and an administrator decides. These cover both ends of that queue and
the one thing that must never happen in between: an unverified name appearing
on a firm's public page.
"""

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.marketplace.models import (
    ApplicationStatus,
    FirmMember,
    FirmMemberRole,
    FirmProfile,
    FirmRosterMember,
    FirmRosterRequest,
    LawyerProfile,
    Notification,
    NotificationKind,
    PracticeArea,
    ProfileStatus,
)

User = get_user_model()

QUEUE = '/api/marketplace/admin/roster-requests/'


def detail_url(pk):
    return f'/api/marketplace/admin/roster-requests/{pk}/'


class RosterRequestTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)
        cls.area = PracticeArea.objects.filter(is_active=True).first()
        cls.other_area = (
            PracticeArea.objects.filter(is_active=True).exclude(pk=cls.area.pk).first()
        )
        cls.admin = User.objects.create_superuser(
            email='admin@sheria.test', password='AdminPass123!'
        )

    def setUp(self):
        self.owner = User.objects.create_user(
            email='founder@abc.com', password='pass12345'
        )
        self.firm = FirmProfile.objects.create(
            name='ABC Advocates', status=ProfileStatus.APPROVED
        )
        FirmMember.objects.create(
            firm=self.firm,
            user=self.owner,
            role=FirmMemberRole.FIRM_ADMIN,
            is_active=True,
        )
        # The two advocates the firm was approved with.
        for index, name in enumerate(('Peter Mwangi', 'Grace Otieno'), start=1):
            member = FirmRosterMember.objects.create(
                firm=self.firm,
                full_name=name,
                practising_number=f'LSK/2010/0000{index}',
            )
            member.practice_areas.add(self.area)

        self.client = APIClient()
        self.client.force_authenticate(self.owner)
        mail.outbox = []

    @property
    def url(self):
        return f'/api/marketplace/firms/{self.firm.pk}/roster-requests/'

    def payload(self, **overrides):
        data = {
            'full_name': 'Amina Salim',
            'practising_number': 'LSK/2018/07711',
            'practice_areas': [self.other_area.slug],
            'focus': 'Conveyancing',
        }
        data.update(overrides)
        return data

    def admin_client(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        return client

    def ask(self, **overrides):
        response = self.client.post(self.url, self.payload(**overrides), format='json')
        self.assertEqual(response.status_code, 201, response.data)
        return FirmRosterRequest.objects.get(pk=response.data['id'])


class FirmAsksTests(RosterRequestTestCase):
    def test_a_firm_admin_can_ask_for_an_advocate_to_be_added(self):
        roster_request = self.ask()

        self.assertEqual(roster_request.firm, self.firm)
        self.assertEqual(roster_request.requested_by, self.owner)
        self.assertEqual(roster_request.status, ApplicationStatus.SUBMITTED)
        self.assertEqual(
            list(roster_request.practice_areas.all()), [self.other_area]
        )

    def test_asking_adds_nobody_to_the_firm_until_a_human_agrees(self):
        self.ask()

        self.assertEqual(self.firm.roster.count(), 2)
        self.assertNotIn(
            self.other_area, list(self.firm.practice_areas)
        )

    def test_the_reviewers_are_emailed_the_number_to_check(self):
        # The email is sent on commit, so a plain TestCase would never see it.
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(self.url, self.payload(), format='json')

        self.assertEqual(len(mail.outbox), 1)
        body = mail.outbox[0].body
        self.assertIn('LSK/2018/07711', body)
        self.assertIn('ABC Advocates', body)

    def test_a_practice_area_is_required(self):
        response = self.client.post(
            self.url, self.payload(practice_areas=[]), format='json'
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn('practice_areas', str(response.data['detail']))

    def test_an_advocate_already_on_the_roster_is_refused(self):
        response = self.client.post(
            self.url,
            self.payload(practising_number='LSK/2010/00001'),
            format='json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn('already on your roster', str(response.data['detail']))

    def test_the_same_advocate_cannot_be_queued_twice(self):
        self.ask()
        response = self.client.post(self.url, self.payload(), format='json')

        self.assertEqual(response.status_code, 400)
        self.assertIn('waiting for review', str(response.data['detail']))

    def test_a_firm_sees_its_own_requests_and_their_status(self):
        self.ask()
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['status'], ApplicationStatus.SUBMITTED)

    def test_an_ordinary_member_cannot_ask(self):
        """A member knows the firm exists, so 403 — not 404."""
        associate = User.objects.create_user(
            email='associate@abc.com', password='pass12345'
        )
        FirmMember.objects.create(
            firm=self.firm, user=associate, role=FirmMemberRole.ASSOCIATE
        )
        client = APIClient()
        client.force_authenticate(associate)

        self.assertEqual(client.post(self.url, self.payload(), format='json').status_code, 403)

    def test_an_outsider_is_not_told_the_firm_exists(self):
        outsider = User.objects.create_user(
            email='outsider@example.com', password='pass12345'
        )
        client = APIClient()
        client.force_authenticate(outsider)

        self.assertEqual(client.get(self.url).status_code, 404)


class AdminDecidesTests(RosterRequestTestCase):
    def test_the_queue_names_the_firm_that_asked(self):
        self.ask()
        response = self.admin_client().get(QUEUE)

        self.assertEqual(response.status_code, 200)
        row = response.data['results'][0] if 'results' in response.data else response.data[0]
        self.assertEqual(row['firm_id'], self.firm.pk)
        self.assertEqual(row['firm_name'], 'ABC Advocates')
        self.assertEqual(row['requested_by_email'], 'founder@abc.com')

    def test_the_queue_is_admin_only(self):
        self.ask()
        self.assertEqual(self.client.get(QUEUE).status_code, 403)

    def test_approval_puts_the_advocate_on_that_firms_roster(self):
        roster_request = self.ask()

        response = self.admin_client().post(
            detail_url(roster_request.pk), {'action': 'approve'}, format='json'
        )
        self.assertEqual(response.status_code, 200, response.data)

        member = FirmRosterMember.objects.get(practising_number='LSK/2018/07711')
        self.assertEqual(member.firm, self.firm)
        self.assertEqual(member.full_name, 'Amina Salim')
        self.assertEqual(member.focus, 'Conveyancing')
        self.assertEqual(list(member.practice_areas.all()), [self.other_area])

        roster_request.refresh_from_db()
        self.assertEqual(roster_request.status, ApplicationStatus.APPROVED)
        self.assertEqual(roster_request.created_member, member)
        self.assertEqual(roster_request.reviewed_by, self.admin)

    def test_approval_widens_what_the_firm_is_listed_under(self):
        roster_request = self.ask()
        self.admin_client().post(
            detail_url(roster_request.pk), {'action': 'approve'}, format='json'
        )

        self.assertIn(self.other_area, list(self.firm.practice_areas))

    def test_the_firm_is_told_the_outcome(self):
        roster_request = self.ask()
        self.admin_client().post(
            detail_url(roster_request.pk), {'action': 'approve'}, format='json'
        )

        notification = Notification.objects.get(recipient=self.owner)
        self.assertEqual(
            notification.kind, NotificationKind.ROSTER_ADVOCATE_APPROVED
        )
        self.assertIn('Amina Salim', notification.title)

    def test_rejection_adds_nobody_and_states_a_reason(self):
        roster_request = self.ask()

        response = self.admin_client().post(
            detail_url(roster_request.pk),
            {'action': 'reject', 'notes': 'That number is not on the LSK roll.'},
            format='json',
        )
        self.assertEqual(response.status_code, 200)

        self.assertFalse(
            FirmRosterMember.objects.filter(
                practising_number='LSK/2018/07711'
            ).exists()
        )
        roster_request.refresh_from_db()
        self.assertEqual(roster_request.status, ApplicationStatus.REJECTED)

        notification = Notification.objects.get(recipient=self.owner)
        self.assertEqual(
            notification.kind, NotificationKind.ROSTER_ADVOCATE_REJECTED
        )
        self.assertIn('not on the LSK roll', notification.body)

    def test_a_rejection_must_explain_itself(self):
        roster_request = self.ask()

        response = self.admin_client().post(
            detail_url(roster_request.pk), {'action': 'reject'}, format='json'
        )
        self.assertEqual(response.status_code, 400)

    def test_a_settled_request_cannot_be_decided_again(self):
        roster_request = self.ask()
        client = self.admin_client()
        client.post(detail_url(roster_request.pk), {'action': 'approve'}, format='json')

        again = client.post(
            detail_url(roster_request.pk), {'action': 'approve'}, format='json'
        )
        self.assertEqual(again.status_code, 400)
        self.assertIn('already', str(again.data['detail']).lower())

    def test_a_number_on_another_firms_roster_is_flagged_not_blocked(self):
        """
        An overlap is a judgement call, so the reviewer is told and left to
        decide — the same rule join applications follow.
        """
        other_firm = FirmProfile.objects.create(name='XYZ & Co')
        FirmRosterMember.objects.create(
            firm=other_firm,
            full_name='Amina Salim',
            practising_number='LSK/2018/07711',
        )
        LawyerProfile.objects.create(
            user=User.objects.create_user(email='amina@example.com', password='pass12345'),
            first_name='Amina',
            last_name='Salim',
            practising_number='LSK/2018/07711',
        )

        roster_request = self.ask()
        response = self.admin_client().get(detail_url(roster_request.pk))

        conflicts = ' '.join(response.data['credential_conflicts'])
        self.assertIn('XYZ & Co', conflicts)
        self.assertIn('own listing', conflicts)
