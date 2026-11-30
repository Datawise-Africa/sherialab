from django.contrib.auth import authenticate, get_user_model
from django.core import mail
from django.test import TestCase
from rest_framework.test import APIClient

from apps.authentication.models import AccountType, UserProfile


User = get_user_model()


class AuthenticationApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_register_creates_user_and_sends_verification_email(self):
        mail.outbox = []
        response = self.client.post(
            "/auth/register/",
            {
                "email": "newuser@example.com",
                "password": "strongpass123",
                "profile": {
                    "first_name": "New",
                    "last_name": "User",
                },
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.data.get("requires_verification"))
        user = User.objects.get(email="newuser@example.com")
        self.assertFalse(user.is_verified)
        self.assertIsNotNone(user.otp_code)
        profile = UserProfile.objects.get(user=user)
        self.assertEqual(profile.first_name, "New")
        self.assertEqual(profile.last_name, "User")
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(user.otp_code, mail.outbox[0].body)

    def test_login_blocks_unverified_user(self):
        User.objects.create_user(email="unverified@example.com", password="strongpass123")

        response = self.client.post(
            "/auth/login/",
            {"email": "unverified@example.com", "password": "strongpass123"},
            format="json",
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data.get("code"), "email_not_verified")

    def test_login_returns_tokens_for_verified_user(self):
        user = User.objects.create_user(email="login@example.com", password="strongpass123")
        user.is_verified = True
        user.save(update_fields=["is_verified"])

        response = self.client.post(
            "/auth/login/",
            {"email": user.email, "password": "strongpass123"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)
        self.assertEqual(response.data["user"]["email"], user.email)

    def test_login_returns_account_type(self):
        """The client routes to a dashboard on this value before it fetches
        the profile, so login has to carry it."""
        user = User.objects.create_user(email="advocate@example.com", password="strongpass123")
        user.is_verified = True
        user.account_type = AccountType.LAWYER
        user.save(update_fields=["is_verified", "account_type"])

        response = self.client.post(
            "/auth/login/",
            {"email": user.email, "password": "strongpass123"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["user"]["account_type"], AccountType.LAWYER)

    def test_verify_email_marks_user_verified(self):
        user = User.objects.create_user(email="verify@example.com", password="strongpass123")
        from apps.authentication.emails import issue_otp
        code = issue_otp(user)

        response = self.client.post(
            "/auth/verify-email/",
            {"email": user.email, "otp_code": code},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        user.refresh_from_db()
        self.assertTrue(user.is_verified)
        self.assertIsNone(user.otp_code)

    def test_verify_email_returns_a_session(self):
        """
        The OTP proved the mailbox, so verification signs them in rather than
        handing them to a login form to retype the password they just chose.
        """
        user = User.objects.create_user(email="verify-session@example.com", password="strongpass123")
        from apps.authentication.emails import issue_otp
        code = issue_otp(user)

        response = self.client.post(
            "/auth/verify-email/",
            {"email": user.email, "otp_code": code},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)
        self.assertEqual(response.data["user"]["email"], user.email)
        self.assertTrue(response.data["user"]["is_verified"])

    def test_verify_email_session_token_is_usable(self):
        user = User.objects.create_user(email="verify-usable@example.com", password="strongpass123")
        from apps.authentication.emails import issue_otp
        code = issue_otp(user)

        tokens = self.client.post(
            "/auth/verify-email/",
            {"email": user.email, "otp_code": code},
            format="json",
        ).data

        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        self.assertEqual(client.get("/auth/profile/").status_code, 200)

    def test_reset_password_returns_a_session(self):
        user = User.objects.create_user(email="reset-session@example.com", password="oldpass123456")
        from apps.authentication.emails import issue_otp
        code = issue_otp(user)

        response = self.client.post(
            "/auth/reset-password/",
            {
                "email": user.email,
                "otp_code": code,
                "new_password": "brandnewpass123",
                "confirm_password": "brandnewpass123",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertIn("access", response.data)
        self.assertEqual(response.data["user"]["email"], user.email)

    def test_forgot_password_does_not_leak_otp_in_response(self):
        User.objects.create_user(email="reset@example.com", password="strongpass123")
        mail.outbox = []

        response = self.client.post(
            "/auth/forgot-password/",
            {"email": "reset@example.com"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("otp_code", response.data)
        self.assertEqual(len(mail.outbox), 1)

    def test_forgot_password_returns_generic_message_for_unknown_email(self):
        response = self.client.post(
            "/auth/forgot-password/",
            {"email": "nobody@example.com"},
            format="json",
        )

        # Same shape as the success case — prevents email enumeration.
        self.assertEqual(response.status_code, 200)
        self.assertIn("detail", response.data)

    def test_profile_patch_updates_names(self):
        user = User.objects.create_user(email="profile@example.com", password="strongpass123")
        self.client.force_authenticate(user=user)

        response = self.client.patch(
            "/auth/profile/",
            {"profile": {"first_name": "Ada", "last_name": "Lovelace"}},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        profile = UserProfile.objects.get(user=user)
        self.assertEqual(profile.first_name, "Ada")
        self.assertEqual(profile.last_name, "Lovelace")

    def test_profile_returns_account_type(self):
        user = User.objects.create_user(email="firm@example.com", password="strongpass123")
        user.account_type = AccountType.FIRM_ADMIN
        user.save(update_fields=["account_type"])
        self.client.force_authenticate(user=user)

        response = self.client.get("/auth/profile/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["account_type"], AccountType.FIRM_ADMIN)

    def test_profile_patch_cannot_change_account_type(self):
        """Promotion is the marketplace's call, made when a professional
        profile is created — never something an account grants itself."""
        user = User.objects.create_user(email="climber@example.com", password="strongpass123")
        self.client.force_authenticate(user=user)

        response = self.client.patch(
            "/auth/profile/",
            {"account_type": AccountType.LAWYER},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        user.refresh_from_db()
        self.assertEqual(user.account_type, AccountType.CLIENT)

    def test_change_email_requires_correct_password(self):
        user = User.objects.create_user(email="before@example.com", password="strongpass123")
        self.client.force_authenticate(user=user)

        response = self.client.post(
            "/auth/change-email/",
            {"new_email": "after@example.com", "password": "wrong-pass"},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        user.refresh_from_db()
        self.assertEqual(user.email, "before@example.com")


class AuthenticationModelTests(TestCase):
    def test_user_get_full_name_prefers_profile_name(self):
        user = User.objects.create_user(email="name@example.com", password="strongpass123")
        UserProfile.objects.create(user=user, first_name="Grace", last_name="Hopper")

        self.assertEqual(user.get_full_name, "Grace Hopper")


class EmailNormalizationTests(TestCase):
    def test_whitespace_and_domain_case_stripped_on_save(self):
        user = User.objects.create_user(email="  Admin@Sheria.LOCAL  ", password="strongpass123")
        user.refresh_from_db()
        self.assertEqual(user.email, "Admin@sheria.local")

    def test_manually_dirtied_email_is_cleaned_and_auth_still_works(self):
        user = User.objects.create_user(email="dirty@example.com", password="strongpass123")
        User.objects.filter(pk=user.pk).update(email=" dirty@example.com ")
        user.refresh_from_db()
        self.assertIsNone(authenticate(username="dirty@example.com", password="strongpass123"))

        user.save()
        self.assertIsNotNone(authenticate(username="dirty@example.com", password="strongpass123"))


class LoginUserBlockTests(TestCase):
    """The `user` block carries the profile names (C5)."""

    def setUp(self):
        self.user = User.objects.create_user(
            email='named@example.com', password='StrongPassw0rd!'
        )
        self.user.is_verified = True
        self.user.save(update_fields=['is_verified'])
        UserProfile.objects.create(
            user=self.user, first_name='Forinda', last_name='Tester'
        )

    def test_login_returns_the_profile_names(self):
        response = self.client.post(
            '/auth/login/',
            {'email': 'named@example.com', 'password': 'StrongPassw0rd!'},
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        block = response.json()['user']
        # Without these the client has nothing but the email to build an
        # avatar from, so every signed-in user rendered as one letter.
        self.assertEqual(block['first_name'], 'Forinda')
        self.assertEqual(block['last_name'], 'Tester')


class RefreshTokenContractTests(TestCase):
    """The frontend BFF posts `{refresh}` and reads `access` from the reply."""

    def setUp(self):
        self.client = APIClient()
        user = User.objects.create_user(email='refresh@example.com', password='StrongPassw0rd!')
        user.is_verified = True
        user.save(update_fields=['is_verified'])
        login = self.client.post(
            '/auth/login/',
            {'email': 'refresh@example.com', 'password': 'StrongPassw0rd!'},
            format='json',
        )
        self.refresh = login.data['refresh']

    def test_bff_payload_returns_a_usable_access_token(self):
        response = self.client.post('/auth/refresh-token/', {'refresh': self.refresh}, format='json')
        self.assertEqual(response.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
        self.assertEqual(self.client.get('/auth/profile/').status_code, 200)

    def test_legacy_payload_and_keys_still_work(self):
        response = self.client.post('/auth/refresh-token/', {'refresh_token': self.refresh}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertIn('access_token', response.data)
        self.assertEqual(response.data['refresh_token'], self.refresh)

    def test_invalid_or_missing_token_is_rejected(self):
        self.assertEqual(
            self.client.post('/auth/refresh-token/', {'refresh': 'nope'}, format='json').status_code, 400
        )
        self.assertEqual(self.client.post('/auth/refresh-token/', {}, format='json').status_code, 400)
