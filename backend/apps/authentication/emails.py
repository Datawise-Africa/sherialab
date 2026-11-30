"""OTP email delivery for authentication flows.

Plain-text only for v1; swap `send_mail` for `send_mail` + HTML template later
without touching callers.
"""
from __future__ import annotations

import logging
import secrets
import string
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

logger = logging.getLogger(__name__)


def generate_otp(length: int = 6) -> str:
    return ''.join(secrets.choice(string.digits) for _ in range(length))


def issue_otp(user) -> str:
    """Generate a fresh OTP, persist it on `user`, return the code."""
    code = generate_otp()
    user.otp_code = code
    user.otp_expiry = timezone.now() + timedelta(
        minutes=settings.OTP_EXPIRY_MINUTES
    )
    user.save(update_fields=['otp_code', 'otp_expiry'])
    return code


def _send(subject: str, body: str, to_email: str) -> None:
    """Send a transactional email. fail_silently=False so callers see errors
    in dev; production logs will surface SMTP failures via the audit log."""
    try:
        send_mail(
            subject=subject,
            message=body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[to_email],
            fail_silently=False,
        )
    except Exception:
        logger.exception('Failed to send email to %s (subject=%s)', to_email, subject)
        raise


def send_password_reset_otp(user) -> None:
    code = issue_otp(user)
    minutes = settings.OTP_EXPIRY_MINUTES
    body = (
        f"Hi,\n\n"
        f"You (or someone using your email) asked to reset your Sheria Lab password.\n\n"
        f"Your reset code is: {code}\n\n"
        f"It expires in {minutes} minutes. If you didn't request this, you can ignore this email — "
        f"your password will stay the same.\n\n"
        f"— The Sheria Lab team"
    )
    _send('Reset your Sheria Lab password', body, user.email)


def send_verification_otp(user) -> None:
    code = issue_otp(user)
    minutes = settings.OTP_EXPIRY_MINUTES
    body = (
        f"Welcome to Sheria Lab!\n\n"
        f"Please confirm this is your email address by entering the code below "
        f"on the verification screen.\n\n"
        f"Your verification code is: {code}\n\n"
        f"It expires in {minutes} minutes.\n\n"
        f"— The Sheria Lab team"
    )
    _send('Verify your Sheria Lab account', body, user.email)