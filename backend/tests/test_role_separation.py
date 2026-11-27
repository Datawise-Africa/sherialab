"""
Who is who on this platform, as one table.

An account is a single identity here, not a set of hats. A client uses the
client side; an advocate answers the requests addressed to them; a firm answers
the requests addressed to the firm; an administrator oversees all of it and
participates in none of it. The surfaces below are the whole of that rule
written down, so a permission that drifts fails here rather than in production.

`403` is the interesting assertion in every row: not "this account sees an empty
list", but "this account has no such surface".
"""

from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from apps.authentication.models import AccountType, User
from apps.marketplace.models import (
    FirmMember,
    FirmMemberRole,
    FirmProfile,
    LawyerProfile,
    PracticeArea,
    ProfileStatus,
)
from apps.marketplace.permissions import is_client

REQUESTS = '/api/marketplace/requests/'
INBOX = '/api/marketplace/requests/inbox/'
REVIEWS = '/api/marketplace/reviews/'
ELIGIBLE = '/api/marketplace/reviews/eligible/'


def auth(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


class RoleSurfaceTests(TestCase):
    """Every account kind against every surface that has an owner."""

    @classmethod
    def setUpTestData(cls):
        cls.area = PracticeArea.objects.create(
            name='Criminal law', slug='criminal-law', is_active=True
        )

        cls.client_user = User.objects.create_user(
            email='client@example.com', password='pw12345678'
        )

        cls.advocate = User.objects.create_user(
            email='advocate@example.com', password='pw12345678'
        )
        cls.advocate_profile = LawyerProfile.objects.create(
            user=cls.advocate,
            first_name='Asha',
            last_name='Njeri',
            status=ProfileStatus.APPROVED,
        )

        cls.firm_admin = User.objects.create_user(
            email='firm@example.com', password='pw12345678'
        )
        cls.firm = FirmProfile.objects.create(
            name='Njoroge & Co', status=ProfileStatus.APPROVED
        )
        FirmMember.objects.create(
            firm=cls.firm, user=cls.firm_admin, role=FirmMemberRole.FIRM_ADMIN
        )

        cls.admin = User.objects.create_superuser(
            email='admin@sheria.test', password='pw12345678'
        )

    def request_payload(self):
        return {
            'practice_area': 'criminal-law',
            'lawyer': self.advocate_profile.pk,
            'title': 'Arrested at a roadblock',
            'description': 'I need representation for a hearing next week.',
        }

    # --- the client side belongs to clients ---------------------------------

    def test_only_a_client_may_send_a_request(self):
        expected = {
            'client': 201,
            'advocate': 403,
            'firm': 403,
            'admin': 403,
        }
        actors = {
            'client': self.client_user,
            'advocate': self.advocate,
            'firm': self.firm_admin,
            'admin': self.admin,
        }

        for name, user in actors.items():
            with self.subTest(account=name):
                response = auth(user).post(
                    REQUESTS, self.request_payload(), format='json'
                )
                self.assertEqual(response.status_code, expected[name])

    def test_only_a_client_has_requests_they_sent(self):
        self.assertEqual(auth(self.client_user).get(REQUESTS).status_code, 200)
        for user in (self.advocate, self.firm_admin, self.admin):
            with self.subTest(account=user.email):
                self.assertEqual(auth(user).get(REQUESTS).status_code, 403)

    def test_only_a_client_may_write_or_list_reviews(self):
        self.assertEqual(auth(self.client_user).get(REVIEWS).status_code, 200)
        for user in (self.advocate, self.firm_admin, self.admin):
            with self.subTest(account=user.email):
                self.assertEqual(auth(user).get(REVIEWS).status_code, 403)

    def test_only_a_client_is_offered_something_to_review(self):
        self.assertEqual(auth(self.client_user).get(ELIGIBLE).status_code, 200)
        for user in (self.advocate, self.firm_admin, self.admin):
            with self.subTest(account=user.email):
                self.assertEqual(auth(user).get(ELIGIBLE).status_code, 403)

    # --- the professional side belongs to professionals ---------------------

    def test_only_a_professional_has_an_inbox(self):
        for user in (self.advocate, self.firm_admin):
            with self.subTest(account=user.email):
                self.assertEqual(auth(user).get(INBOX).status_code, 200)

        for user in (self.client_user, self.admin):
            with self.subTest(account=user.email):
                self.assertEqual(auth(user).get(INBOX).status_code, 403)

    # --- oversight is not participation -------------------------------------

    def test_only_an_administrator_reads_the_system_log(self):
        url = reverse('admin_analytics:system_logs')
        self.assertEqual(auth(self.admin).get(url).status_code, 200)

        for user in (self.client_user, self.advocate, self.firm_admin):
            with self.subTest(account=user.email):
                self.assertEqual(auth(user).get(url).status_code, 403)

    def test_only_an_administrator_reads_the_dashboard(self):
        url = reverse('admin_analytics:dashboard_stats')
        self.assertEqual(auth(self.admin).get(url).status_code, 200)

        for user in (self.client_user, self.advocate, self.firm_admin):
            with self.subTest(account=user.email):
                self.assertEqual(auth(user).get(url).status_code, 403)


class IsClientTests(TestCase):
    """The predicate the client-side surfaces are built on."""

    def test_a_plain_account_is_a_client(self):
        user = User.objects.create_user(email='c@example.com', password='pw12345678')
        self.assertTrue(is_client(user))

    def test_a_promoted_account_is_not(self):
        user = User.objects.create_user(email='l@example.com', password='pw12345678')
        LawyerProfile.objects.create(
            user=user, first_name='A', last_name='B', status=ProfileStatus.APPROVED
        )
        user.refresh_from_db()

        self.assertEqual(user.account_type, AccountType.LAWYER)
        self.assertFalse(is_client(user))

    def test_an_administrator_is_not_a_client(self):
        # `account_type` still says client — an administrator was never
        # promoted through a profile — so this is the check that has to catch
        # them, not the column.
        admin = User.objects.create_superuser(
            email='super@example.com', password='pw12345678'
        )
        self.assertEqual(admin.account_type, AccountType.CLIENT)
        self.assertFalse(is_client(admin))

    def test_an_anonymous_visitor_is_not_a_client(self):
        from django.contrib.auth.models import AnonymousUser

        self.assertFalse(is_client(AnonymousUser()))
        self.assertFalse(is_client(None))
