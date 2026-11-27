"""
Join applications: apply without an account, admin approves, account appears.

The flow these cover is the one the sprint replaced the six-step wizard with,
so the assertions are deliberately end-to-end — an application that validates
but produces no working login would pass a narrower test and fail the product.
"""

from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from rest_framework.test import APIClient

from apps.authentication.models import AccountType
from apps.chatbot.throttling import ClientIPScopedRateThrottle
from apps.marketplace.onboarding import ApplicationError, approve_application
from apps.marketplace.models import (
    ApplicantType,
    ApplicationStatus,
    FirmMember,
    FirmMemberRole,
    FirmProfile,
    FirmRosterMember,
    LawyerProfile,
    MarketplaceApplication,
    PracticeArea,
    ProfileStatus,
)

User = get_user_model()

APPLY = '/api/marketplace/applications/'
ACTIVATE = '/api/marketplace/applications/activate/'
QUEUE = '/api/marketplace/admin/applications/'


def detail_url(application_id):
    return f'/api/marketplace/admin/applications/{application_id}/'


class ApplicationTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)
        cls.area = PracticeArea.objects.filter(is_active=True).first()
        cls.other_area = PracticeArea.objects.filter(is_active=True).exclude(pk=cls.area.pk).first()
        cls.admin = User.objects.create_superuser(
            email='admin@sheria.test', password='AdminPass123!'
        )

    def setUp(self):
        self.client = APIClient()
        mail.outbox = []

    def admin_client(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        return client

    def advocate_payload(self, **overrides):
        payload = {
            'applicant_type': ApplicantType.ADVOCATE,
            'contact_email': 'wanjiru@example.com',
            'contact_phone': '+254700000001',
            'first_name': 'Aisha',
            'last_name': 'Wanjiru',
            'practising_number': 'LSK/2019/04412',
            'practice_areas': [self.area.pk],
            'accept_privacy': True,
        }
        payload.update(overrides)
        return payload

    def firm_payload(self, **overrides):
        payload = {
            'applicant_type': ApplicantType.FIRM,
            'contact_email': 'admin@mwangico.example',
            'contact_phone': '+254700000002',
            'firm_name': 'Mwangi & Company Advocates',
            'kra_pin': 'p051234567x',
            # No top-level practice areas: a firm's are its advocates'.
            'accept_privacy': True,
            'roster': [
                {
                    'full_name': 'Peter Mwangi',
                    'practising_number': 'LSK/2005/00121',
                    'practice_areas': [self.area.pk],
                    'focus': 'Commercial litigation',
                },
                {
                    'full_name': 'Grace Otieno',
                    'practising_number': 'LSK/2014/03310',
                    'practice_areas': [self.other_area.pk],
                    'focus': '',
                },
            ],
        }
        payload.update(overrides)
        return payload


class AdvocateApplicationTests(ApplicationTestCase):
    def test_consent_is_required_and_recorded(self):
        """A tick nobody stores proves nothing, so the moment is on the row."""
        payload = self.advocate_payload()
        payload.pop('accept_privacy')
        resp = self.client.post(APPLY, payload, format='json')
        self.assertEqual(resp.status_code, 400)
        # The project's exception handler flattens field errors into `detail`.
        self.assertIn('accept_privacy', resp.json()['detail'])

        refused = self.client.post(
            APPLY, self.advocate_payload(accept_privacy=False), format='json'
        )
        self.assertEqual(refused.status_code, 400)

        ok = self.client.post(APPLY, self.advocate_payload(), format='json')
        self.assertEqual(ok.status_code, 201, ok.data)
        application = MarketplaceApplication.objects.get(pk=ok.json()['id'])
        self.assertIsNotNone(application.privacy_accepted_at)

    def test_honeypot_field_rejects_the_submission(self):
        # No human sees `website`; anything in it means a bot filled every input.
        resp = self.client.post(
            APPLY,
            self.advocate_payload(website='https://spam.example'),
            format='json',
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(MarketplaceApplication.objects.count(), 0)

    def test_an_empty_honeypot_is_fine(self):
        resp = self.client.post(
            APPLY, self.advocate_payload(website=''), format='json'
        )
        self.assertEqual(resp.status_code, 201, resp.data)

    def test_anyone_can_apply_without_an_account(self):
        response = self.client.post(APPLY, self.advocate_payload(), format='json')

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['status'], ApplicationStatus.SUBMITTED)
        # No account exists yet — that is the whole point of the flow.
        self.assertFalse(User.objects.filter(email='wanjiru@example.com').exists())

    def test_applicant_is_emailed_an_acknowledgement(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(APPLY, self.advocate_payload(), format='json')

        # Two go out — this one to the applicant, and one to the reviewer
        # (covered in ReviewerNotificationTests).
        to_applicant = [m for m in mail.outbox if m.to == ['wanjiru@example.com']]
        self.assertEqual(len(to_applicant), 1)
        self.assertIn('received your application', to_applicant[0].body)

    def test_practising_number_is_required(self):
        response = self.client.post(
            APPLY, self.advocate_payload(practising_number=''), format='json'
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn('practising_number', response.data['detail'])

    def test_names_are_required(self):
        """
        Both names are validated, but only one error surfaces per response:
        `utils.general.error_handler` flattens DRF's error dict to the first
        entry, platform-wide. Asserted as-is rather than worked around — the
        serializer does collect both, and changing the envelope is a
        project-wide decision, not this sprint's.
        """
        missing_first = self.client.post(
            APPLY, self.advocate_payload(first_name=''), format='json'
        )
        self.assertEqual(missing_first.status_code, 400)
        self.assertIn('first_name', missing_first.data['detail'])

        missing_last = self.client.post(
            APPLY, self.advocate_payload(last_name=''), format='json'
        )
        self.assertEqual(missing_last.status_code, 400)
        self.assertIn('last_name', missing_last.data['detail'])

    def test_duplicate_practising_number_is_rejected_while_under_review(self):
        self.client.post(APPLY, self.advocate_payload(), format='json')
        response = self.client.post(
            APPLY,
            self.advocate_payload(contact_email='someone.else@example.com'),
            format='json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn('practising_number', response.data['detail'])

    def test_duplicate_email_is_rejected_while_under_review(self):
        self.client.post(APPLY, self.advocate_payload(), format='json')
        response = self.client.post(
            APPLY,
            self.advocate_payload(practising_number='LSK/2020/09999'),
            format='json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn('contact_email', response.data['detail'])

    def test_an_existing_account_may_still_apply(self):
        """
        Holding an account is not a collision — it is the normal path. One
        login carries several roles, so a client applying to practise is
        approved onto the account they already have. Refusing the same *role*
        twice is covered in ExistingAccountTests.
        """
        User.objects.create_user(email='taken@example.com', password='Whatever123!')
        response = self.client.post(
            APPLY, self.advocate_payload(contact_email='taken@example.com'), format='json'
        )
        self.assertEqual(response.status_code, 201, response.data)


class FirmApplicationTests(ApplicationTestCase):
    def test_firm_applies_with_a_roster(self):
        response = self.client.post(APPLY, self.firm_payload(), format='json')

        self.assertEqual(response.status_code, 201, response.data)
        application = MarketplaceApplication.objects.get(pk=response.data['id'])
        self.assertEqual(application.roster.count(), 2)
        # KRA PINs are normalised so two spellings of one PIN cannot both apply.
        self.assertEqual(application.kra_pin, 'P051234567X')

    def test_kra_pin_is_required(self):
        response = self.client.post(APPLY, self.firm_payload(kra_pin=''), format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('kra_pin', response.data['detail'])

    def test_a_single_advocate_cannot_register_as_a_firm(self):
        """
        A sole practitioner is an advocate, and the marketplace lists them as
        one. Two people are what makes a firm a firm.
        """
        payload = self.firm_payload()
        payload['roster'] = payload['roster'][:1]

        response = self.client.post(APPLY, payload, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('roster', str(response.data['detail']))
        self.assertIn('at least 2 advocates', str(response.data['detail']))

    def test_two_advocates_are_enough(self):
        response = self.client.post(APPLY, self.firm_payload(), format='json')
        self.assertEqual(response.status_code, 201)

    def test_roster_is_required(self):
        response = self.client.post(APPLY, self.firm_payload(roster=[]), format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('roster', response.data['detail'])

    def test_roster_rejects_a_repeated_practising_number(self):
        payload = self.firm_payload()
        payload['roster'][1]['practising_number'] = payload['roster'][0]['practising_number']
        response = self.client.post(APPLY, payload, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('roster', response.data['detail'])

    def test_a_roster_entry_needs_at_least_one_practice_area(self):
        """
        The roster is the only place a firm's practice areas come from, so an
        advocate listed without any would leave the firm unfindable.
        """
        payload = self.firm_payload()
        payload['roster'][0]['practice_areas'] = []

        response = self.client.post(APPLY, payload, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('roster', response.data['detail'])

    def test_practice_areas_sent_by_a_firm_are_dropped(self):
        """An out-of-date client is not an error, but its value is ignored."""
        payload = self.firm_payload(practice_areas=[self.area.pk])

        response = self.client.post(APPLY, payload, format='json')
        self.assertEqual(response.status_code, 201)

        application = MarketplaceApplication.objects.get(pk=response.data['id'])
        self.assertEqual(application.practice_areas.count(), 0)

    def test_roster_entry_needs_a_practising_number(self):
        payload = self.firm_payload()
        payload['roster'][0]['practising_number'] = ''
        response = self.client.post(APPLY, payload, format='json')
        self.assertEqual(response.status_code, 400)


class ApprovalTests(ApplicationTestCase):
    def apply_and_approve(self, payload):
        created = self.client.post(APPLY, payload, format='json')
        self.assertEqual(created.status_code, 201, created.data)
        mail.outbox = []

        with self.captureOnCommitCallbacks(execute=True):
            response = self.admin_client().post(
                detail_url(created.data['id']), {'action': 'approve'}, format='json'
            )
        self.assertEqual(response.status_code, 200, response.data)
        return MarketplaceApplication.objects.get(pk=created.data['id'])

    def test_approving_an_advocate_creates_account_and_public_profile(self):
        application = self.apply_and_approve(self.advocate_payload())

        user = User.objects.get(email='wanjiru@example.com')
        self.assertEqual(user.account_type, AccountType.LAWYER)
        self.assertTrue(user.is_verified)
        # The only way in is the emailed link — no interim password exists.
        self.assertFalse(user.has_usable_password())

        profile = LawyerProfile.objects.get(user=user)
        self.assertEqual(profile.status, ProfileStatus.APPROVED)
        self.assertEqual(profile.practising_number, 'LSK/2019/04412')
        self.assertEqual(profile.first_name, 'Aisha')
        self.assertEqual(list(profile.practice_areas.all()), [self.area])

        self.assertEqual(application.status, ApplicationStatus.APPROVED)
        self.assertEqual(application.created_user, user)
        self.assertEqual(application.lawyer_profile, profile)

    def test_approving_a_firm_creates_firm_admin_and_copies_the_roster(self):
        application = self.apply_and_approve(self.firm_payload())

        user = User.objects.get(email='admin@mwangico.example')
        self.assertEqual(user.account_type, AccountType.FIRM_ADMIN)

        firm = FirmProfile.objects.get(pk=application.firm_profile_id)
        self.assertEqual(firm.status, ProfileStatus.APPROVED)
        self.assertEqual(firm.kra_pin, 'P051234567X')

        membership = FirmMember.objects.get(firm=firm, user=user)
        self.assertEqual(membership.role, FirmMemberRole.FIRM_ADMIN)

        roster = FirmRosterMember.objects.filter(firm=firm)
        self.assertEqual(roster.count(), 2)
        entry = roster.get(practising_number='LSK/2005/00121')
        self.assertEqual(entry.full_name, 'Peter Mwangi')
        self.assertEqual(entry.focus, 'Commercial litigation')
        self.assertEqual(list(entry.practice_areas.all()), [self.area])

    def test_an_approved_firms_practice_areas_come_from_its_advocates(self):
        """
        Nothing is copied onto the firm — its areas are the union of what the
        roster it was approved with practises.
        """
        application = self.apply_and_approve(self.firm_payload())
        firm = FirmProfile.objects.get(pk=application.firm_profile_id)

        self.assertEqual(
            {area.pk for area in firm.practice_areas},
            {self.area.pk, self.other_area.pk},
        )

    def test_approval_emails_a_set_password_link_and_never_a_password(self):
        self.apply_and_approve(self.advocate_payload())

        self.assertEqual(len(mail.outbox), 1)
        body = mail.outbox[0].body
        self.assertIn('/marketplace/activate/', body)
        self.assertNotIn('password is', body.lower())

    def test_approved_profile_is_publicly_listed(self):
        self.apply_and_approve(self.advocate_payload())

        response = self.client.get('/api/marketplace/lawyers/')
        names = [row['name'] for row in response.data['results']]
        self.assertIn('Aisha Wanjiru', names)

    def test_an_application_cannot_be_approved_twice(self):
        created = self.client.post(APPLY, self.advocate_payload(), format='json')
        admin = self.admin_client()
        admin.post(detail_url(created.data['id']), {'action': 'approve'}, format='json')

        second = admin.post(
            detail_url(created.data['id']), {'action': 'approve'}, format='json'
        )
        self.assertEqual(second.status_code, 400)
        self.assertEqual(User.objects.filter(email='wanjiru@example.com').count(), 1)

    def test_rejection_requires_a_reason_and_creates_nothing(self):
        created = self.client.post(APPLY, self.advocate_payload(), format='json')
        admin = self.admin_client()

        blank = admin.post(detail_url(created.data['id']), {'action': 'reject'}, format='json')
        self.assertEqual(blank.status_code, 400)

        mail.outbox = []
        with self.captureOnCommitCallbacks(execute=True):
            given = admin.post(
                detail_url(created.data['id']),
                {'action': 'reject', 'notes': 'We could not verify that practising number.'},
                format='json',
            )
        self.assertEqual(given.status_code, 200)
        self.assertFalse(User.objects.filter(email='wanjiru@example.com').exists())
        self.assertFalse(LawyerProfile.objects.filter(first_name='Aisha').exists())
        self.assertIn('could not verify', mail.outbox[0].body)


class ActivationTests(ApplicationTestCase):
    def approved_user(self):
        created = self.client.post(APPLY, self.advocate_payload(), format='json')
        self.admin_client().post(
            detail_url(created.data['id']), {'action': 'approve'}, format='json'
        )
        return User.objects.get(email='wanjiru@example.com')

    def credentials(self, user):
        return {
            'uid': urlsafe_base64_encode(force_bytes(user.pk)),
            'token': default_token_generator.make_token(user),
        }

    def test_link_lets_the_professional_set_a_password_and_sign_in(self):
        user = self.approved_user()

        response = self.client.post(
            ACTIVATE, {**self.credentials(user), 'password': 'FreshPass123!'}, format='json'
        )
        self.assertEqual(response.status_code, 200, response.data)

        login = self.client.post(
            '/auth/login/',
            {'email': 'wanjiru@example.com', 'password': 'FreshPass123!'},
            format='json',
        )
        self.assertEqual(login.status_code, 200, login.data)

    def test_link_is_single_use(self):
        user = self.approved_user()
        credentials = self.credentials(user)

        first = self.client.post(
            ACTIVATE, {**credentials, 'password': 'FreshPass123!'}, format='json'
        )
        self.assertEqual(first.status_code, 200)

        # The token hashes the password, so setting one invalidates the link.
        second = self.client.post(
            ACTIVATE, {**credentials, 'password': 'AnotherPass123!'}, format='json'
        )
        self.assertEqual(second.status_code, 400)

    def test_a_forged_token_is_refused(self):
        user = self.approved_user()
        response = self.client.post(
            ACTIVATE,
            {'uid': urlsafe_base64_encode(force_bytes(user.pk)),
             'token': 'not-a-real-token', 'password': 'FreshPass123!'},
            format='json',
        )
        self.assertEqual(response.status_code, 400)

    def test_a_weak_password_is_refused(self):
        user = self.approved_user()
        response = self.client.post(
            ACTIVATE, {**self.credentials(user), 'password': '123'}, format='json'
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn('password', response.data['detail'])


class QueuePermissionTests(ApplicationTestCase):
    def test_the_queue_is_admin_only(self):
        self.client.post(APPLY, self.advocate_payload(), format='json')

        self.assertEqual(self.client.get(QUEUE).status_code, 401)

        ordinary = APIClient()
        ordinary.force_authenticate(
            User.objects.create_user(email='client@example.com', password='Pass123!')
        )
        self.assertEqual(ordinary.get(QUEUE).status_code, 403)

        self.assertEqual(self.admin_client().get(QUEUE).status_code, 200)

    def test_queue_shows_open_applications_oldest_first(self):
        self.client.post(APPLY, self.advocate_payload(), format='json')
        self.client.post(APPLY, self.firm_payload(), format='json')

        response = self.admin_client().get(QUEUE)
        results = response.data['results'] if 'results' in response.data else response.data
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]['contact_email'], 'wanjiru@example.com')

    def test_applicant_can_check_status_with_their_reference(self):
        created = self.client.post(APPLY, self.advocate_payload(), format='json')

        response = self.client.get(f'{APPLY}{created.data["id"]}/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], ApplicationStatus.SUBMITTED)
        # Internal notes must never reach the applicant.
        self.assertNotIn('review_notes', response.data)


class LockedFieldTests(ApplicationTestCase):
    """What an approved professional may and may not change about themselves."""

    def approved_advocate(self):
        created = self.client.post(APPLY, self.advocate_payload(), format='json')
        self.admin_client().post(
            detail_url(created.data['id']), {'action': 'approve'}, format='json'
        )
        user = User.objects.get(email='wanjiru@example.com')
        client = APIClient()
        client.force_authenticate(user)
        return client, LawyerProfile.objects.get(user=user)

    def test_identity_and_credential_cannot_be_self_edited(self):
        client, profile = self.approved_advocate()

        response = client.patch(
            '/api/marketplace/lawyers/me/',
            {'first_name': 'Renamed',
             'last_name': 'Person',
             'practising_number': 'LSK/9999/99999'},
            format='json',
        )
        self.assertEqual(response.status_code, 200, response.data)

        profile.refresh_from_db()
        self.assertEqual(profile.first_name, 'Aisha')
        self.assertEqual(profile.last_name, 'Wanjiru')
        self.assertEqual(profile.practising_number, 'LSK/2019/04412')

    def test_practice_areas_cannot_be_self_edited(self):
        client, profile = self.approved_advocate()

        client.patch(
            '/api/marketplace/lawyers/me/',
            {'practice_areas': [self.other_area.slug]},
            format='json',
        )

        profile.refresh_from_db()
        self.assertEqual(list(profile.practice_areas.all()), [self.area])

    def test_descriptive_fields_remain_editable(self):
        client, profile = self.approved_advocate()

        response = client.patch(
            '/api/marketplace/lawyers/me/',
            {'biography': 'Fifteen years in employment law.',
             'tagline': 'Employment law for Kenyan workers',
             'phone_number': '+254711111111'},
            format='json',
        )
        self.assertEqual(response.status_code, 200, response.data)

        profile.refresh_from_db()
        self.assertEqual(profile.biography, 'Fifteen years in employment law.')
        self.assertEqual(profile.tagline, 'Employment law for Kenyan workers')


class RemovedWizardTests(ApplicationTestCase):
    """The six-step wizard and its uploads are gone, not merely hidden."""

    def test_wizard_and_upload_routes_no_longer_exist(self):
        user = User.objects.create_user(email='someone@example.com', password='Pass123!')
        client = APIClient()
        client.force_authenticate(user)

        for path in [
            '/api/marketplace/lawyers/me/submit/',
            '/api/marketplace/lawyers/me/documents/',
            '/api/marketplace/lawyers/me/experience/',
            '/api/marketplace/lawyers/me/education/',
            '/api/marketplace/verification-document-types/',
        ]:
            self.assertEqual(client.get(path).status_code, 404, path)

    def test_firms_can_no_longer_self_register(self):
        user = User.objects.create_user(email='founder@example.com', password='Pass123!')
        client = APIClient()
        client.force_authenticate(user)

        response = client.post(
            '/api/marketplace/firms/', {'name': 'Backdoor Advocates'}, format='json'
        )
        self.assertEqual(response.status_code, 405)
        self.assertFalse(FirmProfile.objects.filter(name='Backdoor Advocates').exists())


class ReviewerNotificationTests(ApplicationTestCase):
    """
    The reviewer must be handed every number to check, not just told that
    something arrived — a firm carries a KRA PIN plus one practising number
    per advocate it listed, and each is verified on LSK the same way.
    """

    def test_reviewers_are_emailed_when_an_application_lands(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(APPLY, self.advocate_payload(), format='json')

        # One to the applicant, one to the reviewer.
        recipients = {address for message in mail.outbox for address in message.to}
        self.assertIn('wanjiru@example.com', recipients)
        self.assertIn('admin@sheria.test', recipients)

    def test_the_reviewer_email_lists_every_firm_number_to_check(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(APPLY, self.firm_payload(), format='json')

        to_reviewer = next(m for m in mail.outbox if 'admin@sheria.test' in m.to)

        self.assertIn('P051234567X', to_reviewer.body)          # the firm's PIN
        self.assertIn('LSK/2005/00121', to_reviewer.body)       # roster advocate 1
        self.assertIn('LSK/2014/03310', to_reviewer.body)       # roster advocate 2
        self.assertIn('Peter Mwangi', to_reviewer.body)
        self.assertIn('Grace Otieno', to_reviewer.body)

    def test_the_reviewer_email_lists_an_advocate_number_to_check(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(APPLY, self.advocate_payload(), format='json')

        to_reviewer = next(m for m in mail.outbox if 'admin@sheria.test' in m.to)
        self.assertIn('LSK/2019/04412', to_reviewer.body)
        self.assertIn('Aisha Wanjiru', to_reviewer.body)

    def test_an_application_with_no_reviewer_does_not_break_submission(self):
        """An unreviewable application must still be recorded, not 500."""
        User.objects.filter(is_superuser=True).update(is_active=False)

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(APPLY, self.advocate_payload(), format='json')

        self.assertEqual(response.status_code, 201)
        self.assertTrue(
            MarketplaceApplication.objects.filter(
                contact_email='wanjiru@example.com'
            ).exists()
        )


class CredentialConflictTests(ApplicationTestCase):
    """
    Numbers already on the platform are reported to the reviewer, never
    enforced: an advocate may legitimately hold their own listing and also
    appear on their firm's roster.
    """

    def approve(self, payload):
        created = self.client.post(APPLY, payload, format='json')
        self.admin_client().post(
            detail_url(created.data['id']), {'action': 'approve'}, format='json'
        )
        return created.data['id']

    def test_a_roster_number_matching_an_approved_advocate_is_flagged(self):
        self.approve(self.advocate_payload())

        firm = self.firm_payload()
        firm['roster'][0]['practising_number'] = 'LSK/2019/04412'  # the advocate's
        created = self.client.post(APPLY, firm, format='json')
        self.assertEqual(created.status_code, 201, created.data)

        detail = self.admin_client().get(detail_url(created.data['id']))
        conflicts = detail.data['credential_conflicts']
        self.assertTrue(any('already listed as an individual advocate' in c
                            for c in conflicts), conflicts)

    def test_a_roster_number_already_on_another_firm_is_flagged(self):
        self.approve(self.firm_payload())

        second = self.firm_payload(
            contact_email='admin@otherfirm.example',
            firm_name='Other & Partners',
            kra_pin='P099999999Z',
        )
        created = self.client.post(APPLY, second, format='json')
        self.assertEqual(created.status_code, 201, created.data)

        detail = self.admin_client().get(detail_url(created.data['id']))
        conflicts = detail.data['credential_conflicts']
        self.assertTrue(any('already on the roster of' in c for c in conflicts), conflicts)

    def test_a_clean_application_reports_no_conflicts(self):
        created = self.client.post(APPLY, self.advocate_payload(), format='json')

        detail = self.admin_client().get(detail_url(created.data['id']))
        self.assertEqual(detail.data['credential_conflicts'], [])

    def test_conflicts_are_reported_not_enforced(self):
        """A flagged application can still be approved — it is the admin's call."""
        self.approve(self.advocate_payload())

        firm = self.firm_payload()
        firm['roster'][0]['practising_number'] = 'LSK/2019/04412'
        created = self.client.post(APPLY, firm, format='json')

        decision = self.admin_client().post(
            detail_url(created.data['id']), {'action': 'approve'}, format='json'
        )
        self.assertEqual(decision.status_code, 200, decision.data)


class ExistingAccountTests(ApplicationTestCase):
    """
    Holding an account must not block applying to practise.

    The platform is one login with several roles — `account_type` is a
    denormalised copy of what the profile tables say, and `marketplace.signals`
    promotes a client as soon as a profile points at them. Someone who signed
    up as a client and later applies as an advocate is the normal path, not a
    collision. What is refused is the same *role* twice.
    """

    def setUp(self):
        super().setUp()
        self.client_user = User.objects.create_user(
            email='wanjiru@example.com', password='ExistingPass123!'
        )

    def approve(self, payload):
        created = self.client.post(APPLY, payload, format='json')
        self.assertEqual(created.status_code, 201, created.data)
        with self.captureOnCommitCallbacks(execute=True):
            decision = self.admin_client().post(
                detail_url(created.data['id']), {'action': 'approve'}, format='json'
            )
        self.assertEqual(decision.status_code, 200, decision.data)
        return created.data['id']

    # --- applying ---------------------------------------------------------

    def test_an_existing_client_may_apply_as_an_advocate(self):
        response = self.client.post(APPLY, self.advocate_payload(), format='json')
        self.assertEqual(response.status_code, 201, response.data)

    def test_an_existing_client_may_apply_as_a_firm(self):
        response = self.client.post(
            APPLY,
            self.firm_payload(contact_email='wanjiru@example.com'),
            format='json',
        )
        self.assertEqual(response.status_code, 201, response.data)

    def test_an_advocate_account_cannot_also_register_a_firm(self):
        """
        One account, one professional identity.

        The person may well be both — an advocate who runs their own firm is
        ordinary — but the *account* cannot be, or their inbox means two things
        at once and the directory lists them twice. The firm registers from its
        own address.
        """
        self.approve(self.advocate_payload())

        response = self.client.post(
            APPLY,
            self.firm_payload(contact_email='wanjiru@example.com'),
            format='json',
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('holds an advocate profile', response.data['detail'])

    def test_a_firm_account_cannot_also_register_as_an_advocate(self):
        """The mirror, and the one an approved firm admin would hit."""
        self.approve(self.firm_payload())

        response = self.client.post(
            APPLY,
            self.advocate_payload(contact_email='admin@mwangico.example'),
            format='json',
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('administers a firm', response.data['detail'])

    def test_approval_refuses_a_second_role_even_from_the_admin_queue(self):
        """
        The serializer is not the only door.

        An application submitted while the applicant was still a client can sit
        in the queue until after they are approved as something else, and the
        Django admin can approve one directly — so the rule is enforced again
        at the point it creates the profile.
        """
        pending = MarketplaceApplication.objects.create(
            applicant_type=ApplicantType.FIRM,
            contact_email='wanjiru@example.com',
            contact_phone='+254700000009',
            first_name='Aisha',
            last_name='Wanjiru',
            firm_name='Wanjiru & Partners',
            kra_pin='P051111111X',
        )
        self.approve(self.advocate_payload())

        with self.assertRaises(ApplicationError) as refused:
            approve_application(pending, actor=self.admin)

        self.assertIn('cannot also administer a firm', str(refused.exception))

    # --- what is still refused -------------------------------------------

    def test_a_second_advocate_application_names_the_role(self):
        self.approve(self.advocate_payload())

        response = self.client.post(
            APPLY,
            self.advocate_payload(practising_number='LSK/2021/07777'),
            format='json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn('advocate profile already exists', response.data['detail'])

    def test_a_second_firm_application_names_the_role(self):
        self.approve(self.firm_payload(contact_email='wanjiru@example.com'))

        response = self.client.post(
            APPLY,
            self.firm_payload(
                contact_email='wanjiru@example.com',
                firm_name='Second Firm Advocates',
                kra_pin='P088888888Q',
            ),
            format='json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn('firm is already registered', response.data['detail'])

    def test_two_open_applications_of_the_same_type_are_refused(self):
        self.client.post(APPLY, self.advocate_payload(), format='json')
        response = self.client.post(
            APPLY,
            self.advocate_payload(practising_number='LSK/2021/07777'),
            format='json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn('under review', response.data['detail'])

    def test_an_open_application_of_one_type_does_not_block_the_other(self):
        self.client.post(APPLY, self.advocate_payload(), format='json')
        response = self.client.post(
            APPLY,
            self.firm_payload(contact_email='wanjiru@example.com'),
            format='json',
        )
        self.assertEqual(response.status_code, 201, response.data)

    # --- approval linking -------------------------------------------------

    def test_approval_links_the_existing_account_and_creates_no_second_one(self):
        self.approve(self.advocate_payload())

        self.assertEqual(User.objects.filter(email='wanjiru@example.com').count(), 1)
        profile = LawyerProfile.objects.get(user=self.client_user)
        self.assertEqual(profile.practising_number, 'LSK/2019/04412')

        self.client_user.refresh_from_db()
        self.assertEqual(self.client_user.account_type, AccountType.LAWYER)

    def test_an_existing_password_survives_approval(self):
        self.approve(self.advocate_payload())

        self.client_user.refresh_from_db()
        self.assertTrue(self.client_user.has_usable_password())
        self.assertTrue(self.client_user.check_password('ExistingPass123!'))

    def test_an_existing_account_is_told_to_sign_in_not_sent_a_reset_link(self):
        """
        The activation token hashes the current password, so sending one to an
        account that already has a password is at best confusing and at worst
        a way to invalidate the credential they use.
        """
        mail.outbox = []
        self.approve(self.advocate_payload())

        body = next(m for m in mail.outbox if 'wanjiru@example.com' in m.to).body
        self.assertNotIn('/marketplace/activate/', body)
        self.assertIn('Sign in with your existing', body)

    def test_a_brand_new_applicant_still_gets_the_activation_link(self):
        mail.outbox = []
        self.approve(self.advocate_payload(contact_email='newcomer@example.com'))

        body = next(m for m in mail.outbox if 'newcomer@example.com' in m.to).body
        self.assertIn('/marketplace/activate/', body)
        user = User.objects.get(email='newcomer@example.com')
        self.assertFalse(user.has_usable_password())


@override_settings(BFF_PROXY_SECRET='test-proxy-secret')
class SubmitThrottleTests(ApplicationTestCase):
    """
    The public submit endpoint is rate limited, per applicant.

    "Per applicant" is the whole point: every browser now reaches Django
    through the frontend's `/bff/*` proxy, so a throttle keyed on the address
    Django sees would be five applications an hour for the entire site.
    """

    def setUp(self):
        super().setUp()
        cache.clear()

    def _post(self, client_ip, **overrides):
        return self.client.post(
            APPLY,
            self.advocate_payload(**overrides),
            format='json',
            HTTP_X_PROXY_AUTH='test-proxy-secret',
            HTTP_X_CLIENT_IP=client_ip,
        )

    def test_a_sixth_submission_from_one_applicant_is_refused(self):
        # Rates are read from a dict bound at import time, so the suite-wide
        # "throttling off" setting has to be undone here rather than overridden.
        with patch.dict(
            ClientIPScopedRateThrottle.THROTTLE_RATES,
            {'application_submit': '5/hour'},
        ):
            codes = [self._post('203.0.113.60').status_code for _ in range(6)]

        self.assertNotIn(429, codes[:5])
        self.assertEqual(codes[5], 429)

    def test_one_applicant_hitting_the_limit_does_not_close_the_form(self):
        with patch.dict(
            ClientIPScopedRateThrottle.THROTTLE_RATES,
            {'application_submit': '5/hour'},
        ):
            for _ in range(6):
                self._post('203.0.113.61')

            other = self._post(
                '203.0.113.62', contact_email='someone.else@example.com'
            )

        self.assertNotEqual(
            other.status_code, 429, 'a different applicant must still apply'
        )
