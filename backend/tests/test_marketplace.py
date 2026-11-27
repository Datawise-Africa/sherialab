from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.authentication.models import AccountType
from apps.marketplace.models import (
    County,
    FirmMember,
    FirmMemberRole,
    FirmOffice,
    FirmProfile,
    FirmRosterMember,
    Language,
    LawyerProfile,
    PracticeArea,
    ProfessionalPosition,
    ProfileStatus,
    Specialization,
)
from apps.marketplace.permissions import is_firm_admin, is_marketplace_admin
from apps.marketplace.storage import PrivateMediaStorage

User = get_user_model()


class TaxonomySeedTests(TestCase):
    """The taxonomy must be database-driven and safe to re-seed (spec Rule 7/8)."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def test_seed_populates_every_vocabulary(self):
        self.assertEqual(PracticeArea.objects.count(), 19)
        self.assertEqual(County.objects.count(), 47)
        self.assertEqual(Language.objects.count(), 10)
        self.assertTrue(Specialization.objects.exists())
        self.assertTrue(ProfessionalPosition.objects.exists())

    def test_seed_is_idempotent(self):
        before = (
            PracticeArea.objects.count(),
            Specialization.objects.count(),
            County.objects.count(),
        )
        call_command('seed_marketplace_taxonomy', verbosity=0)
        after = (
            PracticeArea.objects.count(),
            Specialization.objects.count(),
            County.objects.count(),
        )
        self.assertEqual(before, after)

    def test_specialization_slugs_are_scoped_to_their_practice_area(self):
        """
        'Succession' exists both as a practice area and as a Family Law
        specialization, so specialization slugs must not collide with it.
        """
        family = PracticeArea.objects.get(slug='family-law')
        succession = family.specializations.get(name='Succession')
        self.assertEqual(succession.slug, 'family-law-succession')
        self.assertTrue(PracticeArea.objects.filter(slug='succession').exists())

    def test_reseed_does_not_reactivate_a_retired_term(self):
        """An admin who retires a term should not have it silently switched back on."""
        area = PracticeArea.objects.get(slug='tax-law')
        area.is_active = False
        area.save()

        call_command('seed_marketplace_taxonomy', verbosity=0)
        area.refresh_from_db()
        self.assertFalse(area.is_active)

        call_command('seed_marketplace_taxonomy', '--reactivate', verbosity=0)
        area.refresh_from_db()
        self.assertTrue(area.is_active)


class TaxonomyApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.client = APIClient()

    def test_taxonomy_endpoints_are_public_and_unpaginated(self):
        """A signed-out visitor must be able to populate the filter panel."""
        for path, expected in [
            ('/api/marketplace/practice-areas/', 19),
            ('/api/marketplace/counties/', 47),
            ('/api/marketplace/languages/', 10),
        ]:
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                # A bare list, not a {count, results} page.
                self.assertIsInstance(response.data, list)
                self.assertEqual(len(response.data), expected)

    def test_practice_areas_can_inline_specializations(self):
        response = self.client.get('/api/marketplace/practice-areas/?include=specializations')
        self.assertEqual(response.status_code, 200)

        criminal = next(a for a in response.data if a['slug'] == 'criminal-law')
        names = {s['name'] for s in criminal['specializations']}
        self.assertEqual(names, {'Criminal Defence', 'Bail & Bond', 'Traffic Offences'})

    def test_practice_areas_omit_specializations_by_default(self):
        response = self.client.get('/api/marketplace/practice-areas/')
        self.assertNotIn('specializations', response.data[0])

    def test_specializations_filter_by_practice_area(self):
        response = self.client.get('/api/marketplace/specializations/?practice_area=family-law')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data)
        self.assertTrue(all(s['practice_area'] == 'family-law' for s in response.data))

    def test_inactive_terms_are_hidden(self):
        PracticeArea.objects.filter(slug='tax-law').update(is_active=False)
        response = self.client.get('/api/marketplace/practice-areas/')
        self.assertNotIn('tax-law', [a['slug'] for a in response.data])


class MarketplaceViewSecurityTests(TestCase):
    """
    This project sets no DEFAULT_PERMISSION_CLASSES, so DRF falls back to
    AllowAny. A marketplace view that forgets `permission_classes` is therefore
    published to the world — which for legal requests and private conversations
    would be a serious leak. This test is the backstop.
    """

    def test_every_marketplace_view_declares_permissions_explicitly(self):
        from apps.marketplace import urls as marketplace_urls

        patterns = marketplace_urls.urlpatterns
        self.assertTrue(patterns, "No marketplace routes were found to check.")

        undeclared = []
        for pattern in patterns:
            view_class = getattr(pattern.callback, 'view_class', None)
            self.assertIsNotNone(
                view_class,
                f"{pattern.name} is not a class-based view; check it another way.",
            )
            if not self._declares_permissions(view_class):
                undeclared.append(pattern.name)

        self.assertEqual(
            undeclared, [], f"Views inheriting DRF's AllowAny default: {undeclared}"
        )

    def _declares_permissions(self, view_class):
        """True if `permission_classes` is set anywhere below DRF's APIView."""
        from rest_framework.views import APIView

        for klass in view_class.__mro__:
            if klass in (APIView, object):
                return False
            if 'permission_classes' in vars(klass):
                return True
        return False


class ProfileLifecycleTests(TestCase):
    """Registration alone must never publish a profile (spec §22, §92)."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)
        cls.user = User.objects.create_user(email='lawyer@example.com', password='pass12345')

    def _lawyer(self, **overrides):
        return LawyerProfile.objects.create(
            user=overrides.pop('user', self.user),
            first_name='John',
            last_name='Mwangi',
            **overrides,
        )

    def test_new_profile_starts_as_draft_and_is_not_public(self):
        lawyer = self._lawyer()
        self.assertEqual(lawyer.status, ProfileStatus.DRAFT)
        self.assertFalse(lawyer.is_public)

    def test_submitting_moves_to_the_queue_without_publishing(self):
        lawyer = self._lawyer()
        lawyer.mark_submitted()
        lawyer.refresh_from_db()

        self.assertEqual(lawyer.status, ProfileStatus.SUBMITTED)
        self.assertIsNotNone(lawyer.submitted_at)
        self.assertFalse(lawyer.is_public)

    def test_only_approved_profiles_appear_in_the_public_queryset(self):
        for index, status in enumerate(ProfileStatus.values):
            user = User.objects.create_user(email=f'l{index}@example.com', password='pass12345')
            self._lawyer(user=user, status=status)

        public = LawyerProfile.objects.public()
        self.assertEqual(public.count(), 1)
        self.assertEqual(public.first().status, ProfileStatus.APPROVED)

    def test_suspended_profile_drops_out_of_public_listings(self):
        lawyer = self._lawyer(status=ProfileStatus.APPROVED)
        self.assertIn(lawyer, LawyerProfile.objects.public())

        lawyer.status = ProfileStatus.SUSPENDED
        lawyer.save()
        self.assertNotIn(lawyer, LawyerProfile.objects.public())

    def test_public_name_prefers_display_name(self):
        lawyer = self._lawyer(middle_name='Kamau', display_name='Adv. John Mwangi')
        self.assertEqual(lawyer.public_name, 'Adv. John Mwangi')
        self.assertEqual(lawyer.full_name, 'John Kamau Mwangi')

    def test_firm_profiles_share_the_same_lifecycle(self):
        firm = FirmProfile.objects.create(name='ABC Advocates')
        self.assertEqual(firm.status, ProfileStatus.DRAFT)
        self.assertFalse(firm.is_public)
        self.assertEqual(FirmProfile.objects.public().count(), 0)


class FirmMembershipTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.firm = FirmProfile.objects.create(name='ABC Advocates')
        cls.other_firm = FirmProfile.objects.create(name='XYZ & Co')
        cls.admin_user = User.objects.create_user(email='admin@abc.com', password='pass12345')
        cls.associate = User.objects.create_user(email='associate@abc.com', password='pass12345')
        cls.outsider = User.objects.create_user(email='outsider@example.com', password='pass12345')

        FirmMember.objects.create(
            firm=cls.firm, user=cls.admin_user, role=FirmMemberRole.FIRM_ADMIN
        )
        FirmMember.objects.create(
            firm=cls.firm, user=cls.associate, role=FirmMemberRole.ASSOCIATE
        )

    def test_only_the_firm_admin_role_grants_administration(self):
        """An ordinary advocate at a firm must not inherit admin rights (spec §31)."""
        self.assertTrue(is_firm_admin(self.admin_user, self.firm))
        self.assertFalse(is_firm_admin(self.associate, self.firm))
        self.assertFalse(is_firm_admin(self.outsider, self.firm))

    def test_admin_rights_do_not_leak_across_firms(self):
        self.assertFalse(is_firm_admin(self.admin_user, self.other_firm))

    def test_deactivated_membership_loses_administration(self):
        membership = FirmMember.objects.get(firm=self.firm, user=self.admin_user)
        membership.is_active = False
        membership.save()
        self.assertFalse(is_firm_admin(self.admin_user, self.firm))

    def test_a_user_cannot_join_the_same_firm_twice(self):
        from django.db import IntegrityError, transaction

        with self.assertRaises(IntegrityError), transaction.atomic():
            FirmMember.objects.create(
                firm=self.firm, user=self.associate, role=FirmMemberRole.PARTNER
            )

    def test_platform_admin_is_superuser_only(self):
        superuser = User.objects.create_superuser(email='root@example.com', password='pass12345')
        self.assertTrue(is_marketplace_admin(superuser))
        self.assertFalse(is_marketplace_admin(self.admin_user))


class FirmAdvocateCountTests(TestCase):
    """
    A firm is at least two advocates (`MINIMUM_FIRM_ADVOCATES`).

    The count is what the submission check reads, so it has to be honest about
    the same person appearing twice — once on the roster the firm listed, once
    as a member who later signed up.
    """

    @classmethod
    def setUpTestData(cls):
        cls.firm = FirmProfile.objects.create(name='Two Advocates LLP')

    def _roster(self, name, number):
        return FirmRosterMember.objects.create(
            firm=self.firm, full_name=name, practising_number=number
        )

    def _member(self, email, number):
        user = User.objects.create_user(email=email, password='pass12345')
        profile = LawyerProfile.objects.create(
            user=user, first_name='A', last_name='Advocate',
            practising_number=number,
        )
        FirmMember.objects.create(
            firm=self.firm, user=user, lawyer_profile=profile, is_active=True
        )
        return profile

    def test_the_roster_and_the_members_are_counted_together(self):
        self._roster('Peter Mwangi', 'LSK/2005/00121')
        self._member('grace@example.com', 'LSK/2014/03310')
        self.assertEqual(self.firm.advocate_count, 2)

    def test_the_same_advocate_on_both_sides_counts_once(self):
        """A sole practitioner who signed up must not count as two people."""
        self._roster('Peter Mwangi', 'LSK/2005/00121')
        self._member('peter@example.com', 'lsk/2005/00121')
        self.assertEqual(self.firm.advocate_count, 1)

    def test_an_inactive_member_is_not_an_advocate_at_the_firm(self):
        self._roster('Peter Mwangi', 'LSK/2005/00121')
        profile = self._member('grace@example.com', 'LSK/2014/03310')
        membership = FirmMember.objects.get(firm=self.firm, lawyer_profile=profile)
        membership.is_active = False
        membership.save(update_fields=['is_active'])
        self.assertEqual(self.firm.advocate_count, 1)

    def test_a_one_advocate_firm_cannot_be_submitted(self):
        self._roster('Peter Mwangi', 'LSK/2005/00121')
        self.assertIn(
            'A firm needs at least 2 advocates. An advocate practising alone '
            'should be listed as an advocate.',
            self.firm.submission_errors(),
        )


class FirmOfficeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.firm = FirmProfile.objects.create(name='ABC Advocates')

    def test_a_firm_may_have_several_offices(self):
        """Spec §26 — the schema must not preclude multiple locations."""
        FirmOffice.objects.create(firm=self.firm, label='Head Office', city='Nairobi', is_primary=True)
        FirmOffice.objects.create(firm=self.firm, label='Coast Branch', city='Mombasa')
        self.assertEqual(self.firm.offices.count(), 2)
        self.assertEqual(self.firm.primary_office.city, 'Nairobi')

    def test_a_firm_cannot_have_two_primary_offices(self):
        from django.db import IntegrityError, transaction

        FirmOffice.objects.create(firm=self.firm, label='Head Office', is_primary=True)
        with self.assertRaises(IntegrityError), transaction.atomic():
            FirmOffice.objects.create(firm=self.firm, label='Second', is_primary=True)


class AccountTypeTests(TestCase):
    def test_new_users_default_to_client(self):
        """Clients need no professional profile at all (spec §6)."""
        user = User.objects.create_user(email='client@example.com', password='pass12345')
        self.assertEqual(user.account_type, AccountType.CLIENT)
        self.assertFalse(hasattr(user, 'lawyer_profile'))

    def test_account_type_is_independent_of_email_verification(self):
        """`is_verified` means email confirmed, never marketplace verification."""
        user = User.objects.create_user(
            email='lawyer@example.com', password='pass12345', account_type=AccountType.LAWYER
        )
        self.assertEqual(user.account_type, AccountType.LAWYER)
        self.assertFalse(user.is_verified)


class PrivateStorageTests(TestCase):
    """
    Verification documents must not be reachable through the public /media/
    route, which serves MEDIA_ROOT with no authentication (spec §96).
    """

    def test_private_storage_is_rooted_outside_public_media(self):
        from django.conf import settings

        storage = PrivateMediaStorage()
        self.assertNotIn(str(settings.MEDIA_ROOT), str(storage.location))

    def test_private_files_have_no_public_url(self):
        storage = PrivateMediaStorage()
        with self.assertRaises(ValueError):
            storage.url('verification/certificate.pdf')
