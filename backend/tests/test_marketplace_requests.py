"""
Client legal requests: submission, targeting rules, the professional's inbox,
accept / decline / cancel, and the privacy boundary between the two parties
(spec §40–§47, §84, §94; Phase 8).
"""

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.marketplace.models import (
    County,
    FirmMember,
    FirmMemberRole,
    FirmProfile,
    LawyerProfile,
    LegalRequest,
    PracticeArea,
    ProfileStatus,
    RequestStatus,
)

User = get_user_model()

REQUESTS = '/api/marketplace/requests/'
INBOX = '/api/marketplace/requests/inbox/'


def make_user(email, **kwargs):
    return User.objects.create_user(email=email, password='pass12345', **kwargs)


def auth(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def make_lawyer(email='advocate@example.com', *, status=ProfileStatus.APPROVED):
    user = make_user(email)
    profile = LawyerProfile.objects.create(
        user=user, first_name='Asha', last_name='Njeri', status=status,
    )
    return user, profile


def make_firm(name='Njoroge & Co', *, admin_email='admin@firm.example', status=ProfileStatus.APPROVED):
    firm = FirmProfile.objects.create(name=name, status=status)
    admin = make_user(admin_email)
    FirmMember.objects.create(
        firm=firm, user=admin, role=FirmMemberRole.FIRM_ADMIN,
    )
    return admin, firm


def payload(**overrides):
    body = {
        'practice_area': 'criminal-law',
        'title': 'Arrested at a roadblock',
        'description': 'I was arrested yesterday evening and held overnight without charge.',
        'city': 'Nairobi',
        'county': 'nairobi',
        'contact_name': 'Peter Otieno',
        'contact_phone': '+254700000000',
    }
    body.update(overrides)
    return body


class RequestSubmissionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.client_user = make_user('client@example.com')
        self.client = auth(self.client_user)
        self.lawyer_user, self.lawyer = make_lawyer()

    def test_anonymous_users_cannot_send_a_request(self):
        """Spec §8 — browsing is open, but Contact is where sign-in is required."""
        response = APIClient().post(REQUESTS, payload(lawyer=self.lawyer.pk), format='json')
        self.assertEqual(response.status_code, 401)

    def test_client_can_send_a_request_to_a_lawyer(self):
        response = self.client.post(REQUESTS, payload(lawyer=self.lawyer.pk), format='json')

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['status'], RequestStatus.PENDING)
        self.assertEqual(response.data['target']['id'], self.lawyer.pk)
        self.assertEqual(response.data['target']['type'], 'lawyer')

        instance = LegalRequest.objects.get()
        self.assertEqual(instance.client, self.client_user)
        self.assertEqual(instance.lawyer, self.lawyer)
        self.assertIsNone(instance.firm)

    def test_the_mvp_request_is_free(self):
        """Spec §41 — no payment wall between the client and the professional."""
        self.client.post(REQUESTS, payload(lawyer=self.lawyer.pk), format='json')

        instance = LegalRequest.objects.get()
        self.assertFalse(instance.payment_required)
        self.assertEqual(instance.payment_status, 'not_required')

    def test_client_can_send_a_request_to_a_firm(self):
        _, firm = make_firm()
        response = self.client.post(REQUESTS, payload(firm=firm.pk), format='json')

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['target']['type'], 'firm')

    def test_a_request_must_name_a_target(self):
        response = self.client.post(REQUESTS, payload(), format='json')
        self.assertEqual(response.status_code, 400)

    def test_a_request_cannot_target_both_a_lawyer_and_a_firm(self):
        """Spec §43 — lawyer_id OR firm_id, never both."""
        _, firm = make_firm()
        response = self.client.post(
            REQUESTS, payload(lawyer=self.lawyer.pk, firm=firm.pk), format='json'
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(LegalRequest.objects.count(), 0)

    def test_unapproved_professionals_cannot_be_contacted(self):
        for profile_status in (ProfileStatus.DRAFT, ProfileStatus.SUBMITTED, ProfileStatus.SUSPENDED):
            with self.subTest(status=profile_status):
                _, hidden = make_lawyer(f'{profile_status}@example.com', status=profile_status)
                response = self.client.post(
                    REQUESTS, payload(lawyer=hidden.pk), format='json'
                )
                self.assertEqual(response.status_code, 400)

    def test_an_advocate_cannot_send_a_request_at_all(self):
        """An advocate answers requests; they do not send them.

        Not merely "cannot brief themselves": an account verified as an
        advocate is an advocate on every screen, so the client side of the
        marketplace is closed to it — including briefing a different advocate.
        """
        other, _ = make_lawyer('another.advocate@example.com')

        for target in (self.lawyer.pk, make_lawyer('third@example.com')[1].pk):
            with self.subTest(target=target):
                response = auth(self.lawyer_user).post(
                    REQUESTS, payload(lawyer=target), format='json'
                )
                self.assertEqual(response.status_code, 403)

    def test_a_firm_cannot_send_a_request_at_all(self):
        """A firm does not ask other advocates for help on the platform."""
        admin, firm = make_firm()
        outsider, _ = make_lawyer('outside.counsel@example.com')

        own_firm = auth(admin).post(REQUESTS, payload(firm=firm.pk), format='json')
        another_advocate = auth(admin).post(
            REQUESTS, payload(lawyer=outsider.lawyer_profile.pk), format='json'
        )

        self.assertEqual(own_firm.status_code, 403)
        self.assertEqual(another_advocate.status_code, 403)

    def test_an_administrator_cannot_send_a_request(self):
        """Oversight is not participation."""
        admin = User.objects.create_superuser(
            email='super@sheria.test', password='pass12345'
        )
        response = auth(admin).post(
            REQUESTS, payload(lawyer=self.lawyer.pk), format='json'
        )
        self.assertEqual(response.status_code, 403)

    def test_an_empty_description_is_refused(self):
        response = self.client.post(
            REQUESTS, payload(lawyer=self.lawyer.pk, description='help'), format='json'
        )
        self.assertEqual(response.status_code, 400)

    def test_specialization_must_belong_to_the_chosen_practice_area(self):
        response = self.client.post(
            REQUESTS,
            payload(
                lawyer=self.lawyer.pk,
                practice_area='family-law',
                specialization='criminal-law-bail-bond',
            ),
            format='json',
        )
        self.assertEqual(response.status_code, 400)

    def test_a_client_cannot_stack_pending_requests_on_one_professional(self):
        first = self.client.post(REQUESTS, payload(lawyer=self.lawyer.pk), format='json')
        second = self.client.post(REQUESTS, payload(lawyer=self.lawyer.pk), format='json')

        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 409)
        self.assertEqual(LegalRequest.objects.count(), 1)

    def test_a_client_may_write_again_once_the_first_request_is_closed(self):
        self.client.post(REQUESTS, payload(lawyer=self.lawyer.pk), format='json')
        LegalRequest.objects.update(status=RequestStatus.DECLINED)

        again = self.client.post(REQUESTS, payload(lawyer=self.lawyer.pk), format='json')
        self.assertEqual(again.status_code, 201)

    def test_a_client_can_contact_two_different_professionals(self):
        """Spec §1 — comparing professionals is the point of the marketplace."""
        _, other = make_lawyer('other@example.com')
        first = self.client.post(REQUESTS, payload(lawyer=self.lawyer.pk), format='json')
        second = self.client.post(REQUESTS, payload(lawyer=other.pk), format='json')

        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 201)

    def test_a_client_cannot_post_a_pre_accepted_request(self):
        response = self.client.post(
            REQUESTS,
            payload(lawyer=self.lawyer.pk, status=RequestStatus.ACCEPTED, payment_status='paid'),
            format='json',
        )
        self.assertEqual(response.status_code, 201)
        instance = LegalRequest.objects.get()
        self.assertEqual(instance.status, RequestStatus.PENDING)
        self.assertEqual(instance.payment_status, 'not_required')


class RequestVisibilityTests(TestCase):
    """A legal request is readable by its two parties and nobody else (spec §94)."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.client_user = make_user('client@example.com')
        self.lawyer_user, self.lawyer = make_lawyer()
        self.request = LegalRequest.objects.create(
            client=self.client_user,
            lawyer=self.lawyer,
            practice_area=PracticeArea.objects.get(slug='criminal-law'),
            county=County.objects.get(slug='nairobi'),
            title='Arrested at a roadblock',
            description='I was arrested yesterday evening.',
            contact_name='Peter Otieno',
            contact_phone='+254700000000',
        )
        self.url = f'{REQUESTS}{self.request.pk}/'

    def test_the_client_sees_their_own_request(self):
        response = auth(self.client_user).get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['title'], 'Arrested at a roadblock')

    def test_the_target_professional_sees_the_request(self):
        response = auth(self.lawyer_user).get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['client_email'], 'client@example.com')

    def test_an_unrelated_lawyer_gets_404_not_403(self):
        """Distinguishing the two would confirm the id names a real matter."""
        other_user, _ = make_lawyer('other@example.com')
        response = auth(other_user).get(self.url)
        self.assertEqual(response.status_code, 404)

    def test_an_unrelated_client_cannot_read_it(self):
        response = auth(make_user('nosy@example.com')).get(self.url)
        self.assertEqual(response.status_code, 404)

    def test_anonymous_access_is_refused(self):
        self.assertEqual(APIClient().get(self.url).status_code, 401)

    def test_the_request_never_appears_in_public_search(self):
        response = APIClient().get('/api/marketplace/search/?q=arrested')
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('Arrested at a roadblock', str(response.data))

    def test_the_phone_number_is_withheld_until_the_professional_accepts(self):
        pending = auth(self.lawyer_user).get(self.url)
        self.assertEqual(pending.data['contact_phone'], '')

        self.request.accept(actor=self.lawyer_user)

        accepted = auth(self.lawyer_user).get(self.url)
        self.assertEqual(accepted.data['contact_phone'], '+254700000000')

    def test_the_client_always_sees_their_own_contact_details(self):
        response = auth(self.client_user).get(self.url)
        self.assertEqual(response.data['contact_phone'], '+254700000000')

    def test_the_client_is_not_told_which_administrator_answered(self):
        self.request.accept(actor=self.lawyer_user)
        response = auth(self.client_user).get(self.url)
        self.assertNotIn('responded_by', response.data)


class RequestInboxTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.client_user = make_user('client@example.com')
        self.lawyer_user, self.lawyer = make_lawyer()
        self.firm_admin, self.firm = make_firm()
        self.area = PracticeArea.objects.get(slug='criminal-law')

    def _send(self, **target):
        return LegalRequest.objects.create(
            client=self.client_user,
            practice_area=self.area,
            title='Arrested at a roadblock',
            description='I was arrested yesterday evening.',
            **target,
        )

    def test_a_lawyer_sees_requests_addressed_to_them(self):
        self._send(lawyer=self.lawyer)
        response = auth(self.lawyer_user).get(INBOX)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['pending_count'], 1)
        self.assertEqual(response.data['results'][0]['target_type'], 'lawyer')

    def test_a_lawyer_never_sees_another_lawyers_requests(self):
        other_user, other = make_lawyer('other@example.com')
        self._send(lawyer=other)

        response = auth(self.lawyer_user).get(INBOX)
        self.assertEqual(response.data['count'], 0)

    def test_a_firm_administrator_sees_the_firms_requests(self):
        self._send(firm=self.firm)
        response = auth(self.firm_admin).get(INBOX)

        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['target_type'], 'firm')

    def test_an_ordinary_firm_member_does_not_see_them(self):
        """Spec §84 gives firm request handling to administrators only.

        The associate here practises — they have their own advocate profile and
        their own inbox — so the check that matters is that the *firm's*
        requests are not in it.
        """
        associate, _ = make_lawyer('associate@firm.example')
        FirmMember.objects.create(
            firm=self.firm, user=associate, role=FirmMemberRole.ASSOCIATE,
        )
        self._send(firm=self.firm)

        response = auth(associate).get(INBOX)
        self.assertEqual(response.data['count'], 0)

    def test_a_client_has_no_professional_inbox(self):
        # Refused outright rather than answered with an empty list: a client
        # account has no inbox to be empty.
        self._send(firm=self.firm)
        response = auth(make_user('shopper@example.com')).get(INBOX)
        self.assertEqual(response.status_code, 403)

    def test_a_deactivated_administrator_loses_access(self):
        self._send(firm=self.firm)
        FirmMember.objects.filter(firm=self.firm, user=self.firm_admin).update(is_active=False)

        response = auth(self.firm_admin).get(INBOX)
        self.assertEqual(response.data['count'], 0)

    def test_one_inbox_covers_both_hats(self):
        """A lawyer who also administers a firm should not need two inboxes."""
        FirmMember.objects.create(
            firm=self.firm, user=self.lawyer_user, role=FirmMemberRole.FIRM_ADMIN,
        )
        self._send(lawyer=self.lawyer)
        self._send(firm=self.firm)

        response = auth(self.lawyer_user).get(INBOX)
        self.assertEqual(response.data['count'], 2)

    def test_the_inbox_can_be_filtered_by_status(self):
        accepted = self._send(lawyer=self.lawyer)
        accepted.accept(actor=self.lawyer_user)

        response = auth(self.lawyer_user).get(f'{INBOX}?status=pending')
        self.assertEqual(response.data['count'], 0)
        self.assertEqual(response.data['pending_count'], 0)

    def test_the_client_outbox_lists_only_their_own_requests(self):
        self._send(lawyer=self.lawyer)
        LegalRequest.objects.create(
            client=make_user('someone@example.com'),
            lawyer=self.lawyer,
            practice_area=self.area,
            title='Other matter',
            description='Something else entirely.',
        )

        response = auth(self.client_user).get(REQUESTS)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['title'], 'Arrested at a roadblock')


class RequestDecisionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.client_user = make_user('client@example.com')
        self.lawyer_user, self.lawyer = make_lawyer()
        self.request = LegalRequest.objects.create(
            client=self.client_user,
            lawyer=self.lawyer,
            practice_area=PracticeArea.objects.get(slug='criminal-law'),
            title='Arrested at a roadblock',
            description='I was arrested yesterday evening.',
        )
        self.accept_url = f'{REQUESTS}{self.request.pk}/accept/'
        self.decline_url = f'{REQUESTS}{self.request.pk}/decline/'
        self.cancel_url = f'{REQUESTS}{self.request.pk}/cancel/'

    def test_the_professional_can_accept(self):
        response = auth(self.lawyer_user).post(
            self.accept_url, {'note': 'Happy to help — call me today.'}, format='json'
        )

        self.assertEqual(response.status_code, 200)
        self.request.refresh_from_db()
        self.assertEqual(self.request.status, RequestStatus.ACCEPTED)
        self.assertEqual(self.request.responded_by, self.lawyer_user)
        self.assertIsNotNone(self.request.responded_at)

    def test_the_professional_can_decline(self):
        response = auth(self.lawyer_user).post(
            self.decline_url, {'note': 'Outside my practice area.'}, format='json'
        )

        self.assertEqual(response.status_code, 200)
        self.request.refresh_from_db()
        self.assertEqual(self.request.status, RequestStatus.DECLINED)
        self.assertEqual(self.request.response_note, 'Outside my practice area.')

    def test_the_client_sees_the_decision_and_its_note(self):
        auth(self.lawyer_user).post(self.decline_url, {'note': 'Not my area.'}, format='json')

        response = auth(self.client_user).get(f'{REQUESTS}{self.request.pk}/')
        self.assertEqual(response.data['status'], RequestStatus.DECLINED)
        self.assertEqual(response.data['response_note'], 'Not my area.')

    def test_the_client_cannot_accept_on_the_professionals_behalf(self):
        response = auth(self.client_user).post(self.accept_url)

        self.assertEqual(response.status_code, 403)
        self.request.refresh_from_db()
        self.assertEqual(self.request.status, RequestStatus.PENDING)

    def test_an_unrelated_professional_cannot_respond(self):
        other_user, _ = make_lawyer('other@example.com')
        response = auth(other_user).post(self.accept_url)
        self.assertEqual(response.status_code, 404)

    def test_a_decision_cannot_be_overwritten(self):
        auth(self.lawyer_user).post(self.accept_url)
        second = auth(self.lawyer_user).post(self.decline_url)

        self.assertEqual(second.status_code, 409)
        self.request.refresh_from_db()
        self.assertEqual(self.request.status, RequestStatus.ACCEPTED)

    def test_a_firm_administrator_answers_for_the_firm(self):
        admin, firm = make_firm()
        firm_request = LegalRequest.objects.create(
            client=self.client_user,
            firm=firm,
            practice_area=PracticeArea.objects.get(slug='criminal-law'),
            title='Contract dispute',
            description='A supplier has stopped delivering under our contract.',
        )

        response = auth(admin).post(f'{REQUESTS}{firm_request.pk}/accept/')
        self.assertEqual(response.status_code, 200)

        firm_request.refresh_from_db()
        self.assertEqual(firm_request.status, RequestStatus.ACCEPTED)
        self.assertEqual(firm_request.responded_by, admin)

    def test_an_ordinary_firm_member_cannot_answer_for_the_firm(self):
        admin, firm = make_firm()
        # A practising associate: they have an inbox of their own, which is
        # exactly why the firm's requests must not be answerable from it.
        associate, _ = make_lawyer('associate@firm.example')
        FirmMember.objects.create(
            firm=firm, user=associate, role=FirmMemberRole.ASSOCIATE,
        )
        firm_request = LegalRequest.objects.create(
            client=self.client_user,
            firm=firm,
            practice_area=PracticeArea.objects.get(slug='criminal-law'),
            title='Contract dispute',
            description='A supplier has stopped delivering under our contract.',
        )

        # 404, not 403: they hold a professional account, so the refusal is
        # that this request is not theirs — and saying which would confirm the
        # firm has a request waiting.
        response = auth(associate).post(f'{REQUESTS}{firm_request.pk}/accept/')
        self.assertEqual(response.status_code, 404)

    def test_the_client_can_cancel_while_pending(self):
        response = auth(self.client_user).post(self.cancel_url)

        self.assertEqual(response.status_code, 200)
        self.request.refresh_from_db()
        self.assertEqual(self.request.status, RequestStatus.CANCELLED)
        self.assertIsNone(self.request.responded_by)

    def test_the_client_cannot_cancel_after_acceptance(self):
        auth(self.lawyer_user).post(self.accept_url)
        response = auth(self.client_user).post(self.cancel_url)

        self.assertEqual(response.status_code, 409)
        self.request.refresh_from_db()
        self.assertEqual(self.request.status, RequestStatus.ACCEPTED)

    def test_the_professional_cannot_cancel_the_clients_request(self):
        response = auth(self.lawyer_user).post(self.cancel_url)

        self.assertEqual(response.status_code, 403)
        self.request.refresh_from_db()
        self.assertEqual(self.request.status, RequestStatus.PENDING)

    def test_a_cancelled_request_can_no_longer_be_accepted(self):
        auth(self.client_user).post(self.cancel_url)
        response = auth(self.lawyer_user).post(self.accept_url)

        self.assertEqual(response.status_code, 409)
