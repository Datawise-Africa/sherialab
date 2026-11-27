"""
Issuing a signed-in session, in one place.

Three flows ended by telling someone to go and log in: verify-email,
password reset, and marketplace activation. In every one of them the user has
*just* proved who they are — with an emailed code or a single-use link — and,
in two of them, has just chosen the password we then ask them to type again.
Each of those screens can hand back a session instead, and they should all hand
back the same shape the login endpoint does, or the client has to learn a
second one.
"""

from django.utils import timezone
from rest_framework_simplejwt.tokens import RefreshToken


def user_payload(user):
    """The `user` block every auth response carries."""
    profile = getattr(user, 'profile', None)
    return {
        'id': str(user.id),
        'email': user.email,
        # The client routes on this before it has fetched the profile.
        'account_type': user.account_type,
        'is_verified': user.is_verified,
        'is_active': user.is_active,
        'is_superuser': user.is_superuser,
        # Names come from the profile row, and the client had no other source
        # for them at this point: every avatar fell back to the first letter of
        # the email address, so "Forinda Tester" read as "F" (C5).
        'first_name': (profile.first_name if profile else '') or '',
        'last_name': (profile.last_name if profile else '') or '',
    }


def issue_session(user):
    """
    Tokens plus the user block — the same shape `POST /auth/login/` returns.

    Only call this where the request has already established identity. Every
    caller here has: an OTP that matched and had not expired, or a signed
    single-use activation link.
    """
    refresh = RefreshToken.for_user(user)

    user.last_login = timezone.now()
    user.save(update_fields=['last_login'])

    return {
        'refresh': str(refresh),
        'access': str(refresh.access_token),
        'user': user_payload(user),
    }
