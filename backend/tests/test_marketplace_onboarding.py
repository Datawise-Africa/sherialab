"""
Profile dashboards, firm membership, verification documents and moderation
(spec §120: profiles, permissions, verification).

Profiles and firms are built through the ORM here rather than through the API.
They used to be created by the six-step wizard, which no longer exists: a
lawyer profile or a firm now comes into being only when an administrator
approves a join application. That flow has its own end-to-end coverage in
`test_marketplace_applications.py`; these tests are about what happens
afterwards, so they start from the objects that flow produces.
"""

import shutil

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.authentication.models import AccountType, UserProfile
from apps.marketplace.models import (
    FirmMember,
    FirmMemberRole,
    FirmProfile,
    LawyerProfile,
    MarketplaceAuditLog,
    ProfileStatus,
    VerificationDocument,
    VerificationDocumentType,
)

User = get_user_model()

LAWYER_ME = '/api/marketplace/lawyers/me/'


def make_user(email, **kwargs):
    return User.objects.create_user(email=email, password='pass12345', **kwargs)


def auth(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def make_lawyer(user, *, status=ProfileStatus.APPROVED, **extra):
    """A lawyer profile as approval would have produced it."""
    fields = {
        'first_name': 'John',
        'last_name': 'Mwangi',
        'practising_number': f'LSK/TEST/{user.pk}',
        'biography': 'Commercial litigator.',
        'status': status,
    }
    fields.update(extra)
    return LawyerProfile.objects.create(user=user, **fields)


def make_firm(admin_user, *, name='ABC Advocates', status=ProfileStatus.APPROVED, **extra):
    """A firm plus its administrator membership, as approval would build it."""
    firm = FirmProfile.objects.create(
        name=name, created_by=admin_user, status=status, **extra
    )
    FirmMember.objects.create(
        firm=firm, user=admin_user, role=FirmMemberRole.FIRM_ADMIN, is_active=True
    )
    return firm


class LawyerDashboardTests(TestCase):
    """What an approved advocate can see and change about themselves."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.user = make_user('lawyer@example.com')
        self.profile = make_lawyer(self.user)
        self.client = auth(self.user)

    def test_anonymous_users_cannot_reach_the_dashboard(self):
        self.assertEqual(APIClient().get(LAWYER_ME).status_code, 401)

    def test_get_returns_404_when_the_user_has_no_profile(self):
        stranger = auth(make_user('nobody@example.com'))
        self.assertEqual(stranger.get(LAWYER_ME).status_code, 404)

    def test_a_profile_written_outside_the_api_still_promotes_the_account(self):
        """
        `marketplace.signals` owns the account_type promotion, so it must hold
        for a profile created by approval — which writes through the ORM, not
        the API.
        """
        self.user.refresh_from_db()
        self.assertEqual(self.user.account_type, AccountType.LAWYER)

    def test_the_headline_round_trips(self):
        response = self.client.patch(
            LAWYER_ME, {'tagline': 'Employment law for Kenyan workers'}, format='json'
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['tagline'], 'Employment law for Kenyan workers')

        self.profile.refresh_from_db()
        self.assertEqual(self.profile.tagline, 'Employment law for Kenyan workers')

    def test_writable_taxonomy_is_addressed_by_slug_and_rejects_unknown_values(self):
        ok = self.client.patch(LAWYER_ME, {'languages': ['english']}, format='json')
        self.assertEqual(ok.status_code, 200, ok.data)
        self.assertEqual(ok.data['languages'], ['english'])

        bad = self.client.patch(LAWYER_ME, {'languages': ['klingon']}, format='json')
        self.assertEqual(bad.status_code, 400)

    def test_specialization_must_sit_under_a_selected_practice_area(self):
        """
        Practice areas are administrator-maintained now, so the check runs
        against what is stored rather than what was posted alongside.
        """
        self.profile.practice_areas.set(
            [self.profile.practice_areas.model.objects.get(slug='criminal-law')]
        )
        response = self.client.patch(
            LAWYER_ME, {'specializations': ['commercial-law-mergers-acquisitions']},
            format='json',
        )
        self.assertEqual(response.status_code, 400)

    def test_owner_response_never_exposes_internal_review_notes(self):
        self.profile.review_notes = 'Internal: check the roll.'
        self.profile.save(update_fields=['review_notes'])

        response = self.client.get(LAWYER_ME)
        self.assertNotIn('review_notes', response.data)
        self.assertNotIn('reviewed_by', response.data)

    def test_a_profile_cannot_be_created_through_the_api(self):
        """A profile exists only because an application was approved."""
        stranger = auth(make_user('hopeful@example.com'))
        response = stranger.post(
            LAWYER_ME, {'first_name': 'Self', 'last_name': 'Made'}, format='json'
        )
        self.assertEqual(response.status_code, 405)
        self.assertFalse(LawyerProfile.objects.filter(first_name='Self').exists())

    def test_editing_is_blocked_while_under_review(self):
        self.profile.status = ProfileStatus.SUBMITTED
        self.profile.save(update_fields=['status'])

        response = self.client.patch(LAWYER_ME, {'tagline': 'Sneaky'}, format='json')
        self.assertEqual(response.status_code, 403)


class FirmManagementTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.user = make_user('founder@abc.com')
        self.firm = make_firm(self.user)
        self.client = auth(self.user)

    def test_the_creator_is_the_firm_administrator(self):
        membership = FirmMember.objects.get(firm=self.firm, user=self.user)
        self.assertEqual(membership.role, FirmMemberRole.FIRM_ADMIN)
        self.assertTrue(membership.is_firm_admin)

        self.user.refresh_from_db()
        self.assertEqual(self.user.account_type, AccountType.FIRM_ADMIN)

    def test_mine_lists_firms_with_the_role_held(self):
        response = self.client.get('/api/marketplace/firms/mine/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertTrue(response.data[0]['is_firm_admin'])

    def test_an_outsider_cannot_see_or_manage_a_firm(self):
        outsider = auth(make_user('outsider@example.com'))
        manage = f'/api/marketplace/firms/{self.firm.pk}/manage/'

        self.assertEqual(outsider.get(manage).status_code, 404)
        self.assertEqual(
            outsider.patch(manage, {'tagline': 'Hijacked'}, format='json').status_code, 404
        )
        self.firm.refresh_from_db()
        self.assertEqual(self.firm.name, 'ABC Advocates')

    def test_a_non_admin_member_is_told_they_lack_the_role(self):
        """
        A member gets 403 (they know the firm exists); an outsider gets 404
        (they should not learn that it does).
        """
        associate = make_user('associate@abc.com')
        FirmMember.objects.create(
            firm=self.firm, user=associate, role=FirmMemberRole.ASSOCIATE
        )

        response = auth(associate).get(f'/api/marketplace/firms/{self.firm.pk}/manage/')
        self.assertEqual(response.status_code, 403)

    def test_the_registered_name_and_pin_cannot_be_self_edited(self):
        self.firm.kra_pin = 'P051234567X'
        self.firm.save(update_fields=['kra_pin'])

        response = self.client.patch(
            f'/api/marketplace/firms/{self.firm.pk}/manage/',
            {'name': 'Renamed & Co', 'kra_pin': 'P099999999Z',
             'tagline': 'Commercial counsel'},
            format='json',
        )
        self.assertEqual(response.status_code, 200, response.data)

        self.firm.refresh_from_db()
        self.assertEqual(self.firm.name, 'ABC Advocates')
        self.assertEqual(self.firm.kra_pin, 'P051234567X')
        self.assertEqual(self.firm.tagline, 'Commercial counsel')

    def test_the_first_office_becomes_primary_automatically(self):
        offices = f'/api/marketplace/firms/{self.firm.pk}/offices/'

        first = self.client.post(
            offices, {'label': 'Head Office', 'city': 'Nairobi', 'county': 'nairobi'},
            format='json',
        )
        self.assertEqual(first.status_code, 201, first.data)
        self.assertTrue(first.data['is_primary'])

        second = self.client.post(
            offices, {'label': 'Coast Branch', 'city': 'Mombasa'}, format='json'
        )
        self.assertFalse(second.data['is_primary'])

    def test_promoting_a_new_primary_office_demotes_the_old_one(self):
        offices = f'/api/marketplace/firms/{self.firm.pk}/offices/'
        self.client.post(offices, {'label': 'Head'}, format='json')
        second = self.client.post(offices, {'label': 'Coast'}, format='json')

        response = self.client.patch(
            f'{offices}{second.data["id"]}/', {'is_primary': True}, format='json'
        )
        self.assertEqual(response.status_code, 200)

        self.firm.refresh_from_db()
        self.assertEqual(self.firm.offices.filter(is_primary=True).count(), 1)
        self.assertEqual(self.firm.primary_office.label, 'Coast')


class FirmMembershipApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.admin_user = make_user('admin@abc.com')
        self.firm = make_firm(self.admin_user)
        self.client = auth(self.admin_user)
        self.members_url = f'/api/marketplace/firms/{self.firm.pk}/members/'

    def test_a_colleague_with_an_account_can_be_added(self):
        make_user('colleague@abc.com')
        response = self.client.post(
            self.members_url,
            {'email': 'colleague@abc.com', 'role': FirmMemberRole.ASSOCIATE},
            format='json',
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertTrue(
            FirmMember.objects.filter(
                firm=self.firm, user__email='colleague@abc.com'
            ).exists()
        )

    def test_members_must_already_have_an_account(self):
        response = self.client.post(
            self.members_url,
            {'email': 'stranger@nowhere.com', 'role': FirmMemberRole.ASSOCIATE},
            format='json',
        )
        self.assertEqual(response.status_code, 400)

    def test_the_same_person_cannot_be_added_twice(self):
        make_user('colleague@abc.com')
        payload = {'email': 'colleague@abc.com', 'role': FirmMemberRole.ASSOCIATE}
        self.client.post(self.members_url, payload, format='json')

        second = self.client.post(self.members_url, payload, format='json')
        self.assertEqual(second.status_code, 400)

    def test_the_last_administrator_cannot_be_removed(self):
        membership = FirmMember.objects.get(firm=self.firm, user=self.admin_user)
        response = self.client.delete(f'{self.members_url}{membership.pk}/')

        self.assertEqual(response.status_code, 403)
        membership.refresh_from_db()
        self.assertTrue(membership.is_active)

    def test_the_last_administrator_cannot_demote_themselves(self):
        membership = FirmMember.objects.get(firm=self.firm, user=self.admin_user)
        response = self.client.patch(
            f'{self.members_url}{membership.pk}/',
            {'role': FirmMemberRole.ASSOCIATE},
            format='json',
        )
        self.assertEqual(response.status_code, 400)

    def test_removal_deactivates_rather_than_deletes(self):
        colleague = make_user('colleague@abc.com')
        membership = FirmMember.objects.create(
            firm=self.firm, user=colleague, role=FirmMemberRole.ASSOCIATE
        )

        response = self.client.delete(f'{self.members_url}{membership.pk}/')
        self.assertEqual(response.status_code, 204)

        membership.refresh_from_db()
        self.assertFalse(membership.is_active)


class VerificationDocumentAccessTests(TestCase):
    """
    Spec §96 — documents must never be reachable without authorisation.

    Uploading is gone with the wizard, but documents filed before that change
    still exist and must stay locked down, so these build them through the ORM
    and exercise the download and delete paths that remain.
    """

    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    @classmethod
    def tearDownClass(cls):
        from django.conf import settings

        shutil.rmtree(settings.PRIVATE_MEDIA_ROOT, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.user = make_user('lawyer@example.com')
        self.profile = make_lawyer(self.user)
        self.client = auth(self.user)

        self.document = VerificationDocument.objects.create(
            lawyer=self.profile,
            document_type=VerificationDocumentType.objects.filter(
                applies_to__in=['lawyer', 'both']
            ).first(),
            file=SimpleUploadedFile(
                'certificate.pdf', b'%PDF-1.4 fake', content_type='application/pdf'
            ),
            uploaded_by=self.user,
        )
        self.download_url = f'/api/marketplace/documents/{self.document.pk}/download/'
        self.detail_url = f'/api/marketplace/documents/{self.document.pk}/'

    def test_documents_land_under_the_configured_private_root(self):
        """
        Guards the storage wiring: PrivateMediaStorage resolves its location
        lazily, so files must actually land outside MEDIA_ROOT. When this
        regressed, private files were served publicly.
        """
        from django.conf import settings

        self.assertTrue(
            self.document.file.path.startswith(str(settings.PRIVATE_MEDIA_ROOT))
        )

    def test_the_owner_can_download_their_own_document(self):
        response = self.client.get(self.download_url)
        self.assertEqual(response.status_code, 200)

    def test_another_user_gets_404_not_403(self):
        outsider = auth(make_user('outsider@example.com'))
        self.assertEqual(outsider.get(self.download_url).status_code, 404)

    def test_anonymous_download_is_rejected(self):
        self.assertIn(APIClient().get(self.download_url).status_code, (401, 403))

    def test_a_platform_admin_can_download_any_document(self):
        root = auth(User.objects.create_superuser(
            email='root@example.com', password='pass12345'
        ))
        self.assertEqual(root.get(self.download_url).status_code, 200)

    def test_another_user_cannot_delete_a_document(self):
        outsider = auth(make_user('outsider@example.com'))
        self.assertEqual(outsider.delete(self.detail_url).status_code, 404)
        self.assertTrue(VerificationDocument.objects.filter(pk=self.document.pk).exists())

    def test_the_profile_lists_documents_without_leaking_a_file_path(self):
        """
        The nested document representation must expose a download URL and
        never a filesystem path — the file lives outside MEDIA_ROOT precisely
        so it can only be reached through the authorisation-checked view.
        """
        response = self.client.get(LAWYER_ME)
        self.assertEqual(response.status_code, 200)

        documents = response.data['verification_documents']
        self.assertEqual(len(documents), 1)
        self.assertNotIn('file', documents[0])
        self.assertIn('download_url', documents[0])


class ModerationTests(TestCase):
    """
    Profile moderation — suspending and reinstating an already-listed
    professional. Approving a *new* professional is now an application
    decision, covered in `test_marketplace_applications.py`.
    """

    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)
        cls.superuser = User.objects.create_superuser(
            email='root@example.com', password='pass12345'
        )
        cls.lawyer_user = make_user('lawyer@example.com')

    def setUp(self):
        self.admin = auth(self.superuser)
        self.lawyer_client = auth(self.lawyer_user)
        self.profile = make_lawyer(self.lawyer_user, status=ProfileStatus.SUBMITTED)
        self.detail_url = f'/api/marketplace/admin/lawyers/{self.profile.pk}/'

    def test_only_platform_admins_reach_the_queue(self):
        queue = '/api/marketplace/admin/lawyers/'
        self.assertEqual(self.lawyer_client.get(queue).status_code, 403)
        self.assertEqual(APIClient().get(queue).status_code, 401)
        self.assertEqual(self.admin.get(queue).status_code, 200)

    def test_queue_shows_pending_profiles_by_default(self):
        response = self.admin.get('/api/marketplace/admin/lawyers/')
        ids = [row['id'] for row in response.data['results']]
        self.assertIn(self.profile.pk, ids)

    def test_queue_excludes_drafts(self):
        self.profile.status = ProfileStatus.DRAFT
        self.profile.save(update_fields=['status'])

        response = self.admin.get('/api/marketplace/admin/lawyers/')
        ids = [row['id'] for row in response.data['results']]
        self.assertNotIn(self.profile.pk, ids)

    def test_admin_detail_exposes_internal_notes_the_owner_cannot_see(self):
        self.profile.review_notes = 'Internal: verified against the roll.'
        self.profile.save(update_fields=['review_notes'])

        response = self.admin.get(self.detail_url)
        self.assertEqual(response.status_code, 200)
        self.assertIn('review_notes', response.data)

    def test_approval_publishes_and_writes_an_audit_entry(self):
        response = self.admin.post(
            self.detail_url, {'action': 'approved', 'notes': 'Checked.'}, format='json'
        )
        self.assertEqual(response.status_code, 200, response.data)

        self.profile.refresh_from_db()
        self.assertEqual(self.profile.status, ProfileStatus.APPROVED)
        self.assertEqual(self.profile.reviewed_by, self.superuser)
        self.assertTrue(
            MarketplaceAuditLog.objects.filter(
                lawyer=self.profile, action='approved'
            ).exists()
        )

    def test_rejection_must_state_a_reason(self):
        response = self.admin.post(self.detail_url, {'action': 'rejected'}, format='json')
        self.assertEqual(response.status_code, 400)

    def test_the_audit_trail_keeps_the_whole_history(self):
        for action, notes in [
            ('approved', 'Checked.'),
            ('suspended', 'Complaint received.'),
            ('reactivated', 'Resolved.'),
        ]:
            self.admin.post(
                self.detail_url, {'action': action, 'notes': notes}, format='json'
            )

        history = list(
            MarketplaceAuditLog.objects
            .filter(lawyer=self.profile)
            .order_by('created_at')
            .values_list('action', flat=True)
        )
        self.assertEqual(history, ['approved', 'suspended', 'reactivated'])
