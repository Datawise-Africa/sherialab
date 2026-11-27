"""
Turning an approved application into a working account.

This is the only place an application becomes a real professional. Approval
does four things that must either all happen or none of them:

    1. create the login account,
    2. create the profile (already APPROVED — it was reviewed as an
       application, so making it a draft would ask for the same review twice),
    3. copy the firm's roster across,
    4. stamp the application with what it produced.

All four run inside the caller's transaction. The emails do not: they are sent
on commit, so a rolled-back approval cannot tell someone they were approved.

Passwords are never generated or emailed. The approval email carries a
single-use set-password link built from Django's own token generator, which is
invalidated by the first successful password change (the user's `password`
hash is part of the token's input). An emailed password, by contrast, stays
valid and readable in an inbox forever.
"""

import logging

from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from apps.authentication.models import AccountType, User, UserProfile

from .models import (
    ApplicationStatus,
    FirmMember,
    FirmMemberRole,
    FirmProfile,
    FirmRosterMember,
    LawyerProfile,
    ProfileStatus,
)
from .notifications import notify_roster_request_decided

logger = logging.getLogger(__name__)


class ApplicationError(Exception):
    """Approval cannot proceed. Carries a message fit to show an administrator."""


# --- Links and email ---------------------------------------------------------

def _frontend_url(path: str) -> str:
    base = (getattr(settings, 'FRONTEND_URL', '') or '').rstrip('/')
    return f"{base}{path}" if base else path


def set_password_link(user) -> str:
    """
    The single-use link that lets an approved professional choose a password.

    Django's token generator hashes the user's current password and
    `last_login` into the token, so it stops working the moment the password
    is set — no extra state to store or expire ourselves.
    """
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    return _frontend_url(f"/marketplace/activate/{uid}/{token}")


def _send(subject: str, body: str, to_email: str) -> None:
    """Best-effort delivery — a failed email must not undo an approval."""
    try:
        send_mail(
            subject=subject,
            message=body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[to_email],
            fail_silently=False,
        )
    except Exception:
        logger.exception('Marketplace onboarding email failed for %s (subject=%s)',
                         to_email, subject)


def send_application_received(application) -> None:
    """Acknowledge a submission, so nobody is left wondering if it arrived."""
    body = (
        f"Hi {application.display_name},\n\n"
        f"We have received your application to join the Sheria Africa marketplace "
        f"as {application.get_applicant_type_display().lower()}.\n\n"
        f"Our team will check the details you provided and email you at this "
        f"address once your application has been reviewed. You do not need to do "
        f"anything else for now.\n\n"
        f"Reference: {application.id}\n\n"
        f"— The Sheria Africa team"
    )
    transaction.on_commit(
        lambda: _send('We received your application', body, application.contact_email)
    )


def _reviewer_emails():
    """Platform administrators, who are the reviewers."""
    return list(
        User.objects
        .filter(is_superuser=True, is_active=True)
        .exclude(email='')
        .values_list('email', flat=True)
    )


def _verification_sheet(application) -> str:
    """
    Everything a reviewer must check, laid out to be worked through on LSK.

    A firm is not one credential but several — the firm's KRA PIN plus a
    practising number for every advocate it listed — and each one is checked
    the same way an individual advocate's is. Listing them as a numbered
    checklist is the difference between a reviewer verifying all of them and
    a reviewer verifying the first one.
    """
    lines = [
        f"Applicant type : {application.get_applicant_type_display()}",
        f"Name           : {application.display_name}",
        f"Email          : {application.contact_email}",
        f"Phone          : {application.contact_phone or '—'}",
        f"Reference      : {application.id}",
        "",
        "TO VERIFY:",
    ]

    if application.is_firm:
        lines.append(f"  1. Firm KRA PIN — {application.kra_pin}")
        lines.append(f"     Firm name as registered: {application.firm_name}")
        roster = list(application.roster.all())
        lines.append("")
        lines.append(f"  Advocates listed by the firm ({len(roster)}) — check each on LSK:")
        for index, entry in enumerate(roster, start=2):
            focus = f" — {entry.focus}" if entry.focus else ""
            lines.append(f"  {index}. {entry.full_name} — {entry.practising_number}{focus}")
            # The firm's public practice areas are the union of these, so they
            # are part of what is being approved, not incidental detail.
            areas = ', '.join(area.name for area in entry.practice_areas.all())
            lines.append(f"     Practises: {areas or '—'}")
    else:
        lines.append(f"  1. Practising number — {application.practising_number}")
        lines.append(f"     Name as registered: {application.full_name}")

    conflicts = application.credential_conflicts()
    if conflicts:
        lines.append("")
        lines.append("ALREADY ON THE PLATFORM — check before approving:")
        lines.extend(f"  ! {conflict}" for conflict in conflicts)

    return "\n".join(lines)


def send_application_to_reviewers(application) -> None:
    """
    Put the application in front of the people who decide on it.

    Without this the queue only tells an administrator something is waiting if
    they happen to open it, which for an applicant is indistinguishable from
    being ignored.
    """
    recipients = _reviewer_emails()
    if not recipients:
        logger.warning(
            'Application %s has no reviewer to notify — no active superuser has '
            'an email address.', application.id
        )
        return

    body = (
        f"A new marketplace application is waiting for review.\n\n"
        f"{_verification_sheet(application)}\n\n"
        f"Review it here:\n{_frontend_url('/admin/marketplace/applications')}\n\n"
        f"— Sheria Africa"
    )
    subject = (
        f"New {application.get_applicant_type_display().lower()} application — "
        f"{application.display_name}"
    )
    transaction.on_commit(
        lambda: [_send(subject, body, address) for address in recipients]
    )


def send_application_approved(application, user, *, account_created=True) -> None:
    """
    Tell them they're in.

    A brand-new account gets the single-use set-password link. An account that
    already existed does not: it has a working password, and sending an
    activation link would either confuse them or — worse — invalidate the
    password they already use, since the token hashes it.
    """
    opening = (
        f"Hi {application.display_name},\n\n"
        f"Your application to join the Sheria Africa marketplace has been "
        f"approved. Your profile is now listed and clients can contact you.\n\n"
    )

    if account_created:
        body = (
            f"{opening}"
            f"Set your password to open your dashboard:\n\n"
            f"{set_password_link(user)}\n\n"
            f"This link can only be used once. Your sign-in email is "
            f"{user.email} — you can change your password any time from the "
            f"dashboard.\n\n"
            f"— The Sheria Africa team"
        )
    else:
        body = (
            f"{opening}"
            f"Sign in with your existing Sheria Africa account "
            f"({user.email}) — the new dashboard is already there. Your "
            f"password has not changed.\n\n"
            f"{_frontend_url('/login')}\n\n"
            f"— The Sheria Africa team"
        )

    transaction.on_commit(
        lambda: _send('Your marketplace application was approved', body,
                      application.contact_email)
    )


def send_application_rejected(application) -> None:
    reason = application.review_notes or (
        "We were not able to verify the details provided."
    )
    body = (
        f"Hi {application.display_name},\n\n"
        f"We reviewed your application to join the Sheria Africa marketplace and "
        f"are not able to approve it at this time.\n\n"
        f"{reason}\n\n"
        f"If you believe this is a mistake, reply to this email with the "
        f"correction and we will look again.\n\n"
        f"Reference: {application.id}\n\n"
        f"— The Sheria Africa team"
    )
    transaction.on_commit(
        lambda: _send('About your marketplace application', body,
                      application.contact_email)
    )


# --- Approval ----------------------------------------------------------------

def _resolve_account(application, account_type) -> tuple[User, bool]:
    """
    The login this approval attaches to. Returns (user, created).

    An existing account is reused, not refused. The platform is one login with
    several roles — `account_type` is a denormalised copy of what the profile
    tables already say, and `marketplace.signals` promotes a client the moment
    a profile points at them. Someone who signed up as a client and later
    applies to practise is the normal path, so approval adds the role to the
    account they already have rather than demanding a second address they do
    not want.

    A NEW account is created with an unusable password on purpose: the only way
    in is the set-password link, so no interim credential exists to leak. It is
    marked verified because a human just verified them — sending them through
    email-OTP as well would be asking twice.

    An EXISTING account keeps its password. It already has a way in, so the
    approval email says "sign in" instead of carrying an activation link.
    """
    email = application.contact_email.lower().strip()

    existing = User.objects.filter(email__iexact=email).first()
    if existing is not None:
        # Never demote: an advocate who takes on a firm keeps `lawyer`, which
        # is the tier that governs their own listing (see signals._promote).
        return existing, False

    user = User.objects.create_user(
        email=email,
        password=None,
        account_type=account_type,
        is_verified=True,
    )
    user.set_unusable_password()
    user.save(update_fields=['password'])
    return user, True


def _approve_advocate(application, user) -> LawyerProfile:
    profile = LawyerProfile.objects.create(
        user=user,
        first_name=application.first_name,
        middle_name=application.middle_name,
        last_name=application.last_name,
        practising_number=application.practising_number or None,
        phone_number=application.contact_phone,
        county=application.county,
        city=application.city,
        # Reviewed as an application; publishing it now is the point of approving.
        status=ProfileStatus.APPROVED,
    )
    profile.practice_areas.set(application.practice_areas.all())

    UserProfile.objects.get_or_create(
        user=user,
        defaults={
            'first_name': application.first_name,
            'last_name': application.last_name,
        },
    )
    return profile


def _approve_firm(application, user) -> FirmProfile:
    firm = FirmProfile.objects.create(
        created_by=user,
        name=application.firm_name,
        kra_pin=application.kra_pin or None,
        email=application.contact_email,
        phone_number=application.contact_phone,
        status=ProfileStatus.APPROVED,
    )
    # No practice areas are copied onto the firm: it has none of its own. What
    # the firm practises is derived from the roster created below and from any
    # member who holds an advocate profile (FirmProfile.practice_areas).

    # The applicant administers the firm they registered.
    FirmMember.objects.create(
        firm=firm,
        user=user,
        role=FirmMemberRole.FIRM_ADMIN,
        is_active=True,
    )

    # The advocates the firm vouched for. They have no accounts — see
    # FirmRosterMember for why that is a separate model from FirmMember.
    for entry in application.roster.prefetch_related('practice_areas'):
        member = FirmRosterMember.objects.create(
            firm=firm,
            full_name=entry.full_name,
            practising_number=entry.practising_number,
            focus=entry.focus,
        )
        member.practice_areas.set(entry.practice_areas.all())

    return firm


def _refuse_a_second_role(user, application):
    """Guard the one-account-one-identity rule at the point of approval.

    An advocate answers requests addressed to them; a firm answers requests
    addressed to the firm. An account that held both would have an inbox that
    means two things at once, a dashboard that has to ask which one you are
    today, and a directory listing the same person twice.
    """
    has_advocate_profile = LawyerProfile.objects.filter(user=user).exists()
    administers_a_firm = FirmMember.objects.filter(
        user=user,
        is_active=True,
        role__in=FirmMemberRole.admin_values(),
    ).exists()

    if application.is_firm:
        if administers_a_firm:
            raise ApplicationError(
                f"{user.email} already administers a firm. Edit that firm "
                f"instead of approving a second application."
            )
        if has_advocate_profile:
            raise ApplicationError(
                f"{user.email} holds an advocate profile, so it cannot also "
                f"administer a firm. Register the firm from its own email "
                f"address."
            )
        return

    if has_advocate_profile:
        raise ApplicationError(
            f"{user.email} already has an advocate profile. Edit that "
            f"profile instead of approving a second application."
        )
    if administers_a_firm:
        raise ApplicationError(
            f"{user.email} administers a firm, so it cannot also hold an "
            f"advocate profile. Apply from the advocate's own email address."
        )


def approve_application(application, *, actor, notes=''):
    """
    Approve an application: create the account, the profile and the roster.

    Returns the created user. Raises ApplicationError when the application is
    not in a state that can be approved, or when the email is already taken.
    """
    if not application.is_open:
        raise ApplicationError(
            f"This application was already {application.get_status_display().lower()}."
        )

    account_type = (
        AccountType.FIRM_ADMIN if application.is_firm else AccountType.LAWYER
    )
    user, created = _resolve_account(application, account_type)

    # The serializer refuses a second professional role at application time, but
    # approval is also reachable from the Django admin and from a queue that
    # went stale while the applicant became something else, where nothing has
    # re-checked. An account is one identity here, so both directions are
    # refused as something a reviewer can act on rather than left to surface as
    # an IntegrityError on a OneToOne field.
    if not created:
        _refuse_a_second_role(user, application)

    if application.is_firm:
        application.firm_profile = _approve_firm(application, user)
    else:
        application.lawyer_profile = _approve_advocate(application, user)

    application.created_user = user
    application.status = ApplicationStatus.APPROVED
    application.reviewed_by = actor
    application.reviewed_at = timezone.now()
    if notes:
        application.review_notes = notes
    application.save()

    send_application_approved(application, user, account_created=created)
    return user


# --- Roster additions after approval ------------------------------------------

def _roster_request_sheet(roster_request) -> str:
    """What a reviewer checks before putting an advocate on a firm's roster."""
    areas = ', '.join(
        area.name for area in roster_request.practice_areas.all()
    )
    lines = [
        f"Firm      : {roster_request.firm.public_name} ({roster_request.firm.id})",
        f"Asked by  : {roster_request.requested_by.email if roster_request.requested_by else '—'}",
        "",
        "TO VERIFY:",
        f"  1. Practising number — {roster_request.practising_number}",
        f"     Name as registered: {roster_request.full_name}",
        f"     Practises: {areas or '—'}",
    ]

    conflicts = roster_request.credential_conflicts()
    if conflicts:
        lines.append("")
        lines.append("ALREADY ON THE PLATFORM — check before approving:")
        lines.extend(f"  ! {conflict}" for conflict in conflicts)

    return "\n".join(lines)


def send_roster_request_to_reviewers(roster_request) -> None:
    """
    Tell the administrators a firm wants someone added.

    Same reason as a join application: a queue nobody is told about is a queue
    that answers a firm's request with silence.
    """
    recipients = _reviewer_emails()
    if not recipients:
        logger.warning(
            'Roster request %s has no reviewer to notify — no active superuser '
            'has an email address.', roster_request.pk
        )
        return

    body = (
        f"{roster_request.firm.public_name} has asked to add an advocate to "
        f"its roster.\n\n"
        f"{_roster_request_sheet(roster_request)}\n\n"
        f"Review it here:\n{_frontend_url('/admin/marketplace/roster-requests')}\n\n"
        f"— Sheria Africa"
    )
    subject = (
        f"Advocate to verify — {roster_request.full_name} at "
        f"{roster_request.firm.public_name}"
    )
    transaction.on_commit(
        lambda: [_send(subject, body, address) for address in recipients]
    )


def approve_roster_request(roster_request, *, actor, notes=''):
    """
    Put the advocate on the firm's roster.

    Returns the created `FirmRosterMember`. Raises `ApplicationError` when the
    request has already been decided, or when the advocate reached the roster
    by another route while this sat in the queue — both are things the
    administrator can act on, not server errors.
    """
    if not roster_request.is_open:
        raise ApplicationError(
            f"This request was already "
            f"{roster_request.get_status_display().lower()}."
        )

    firm = roster_request.firm
    if firm.roster.filter(
        practising_number__iexact=roster_request.practising_number
    ).exists():
        raise ApplicationError(
            f"{roster_request.practising_number} is already on "
            f"{firm.public_name}'s roster."
        )

    member = FirmRosterMember.objects.create(
        firm=firm,
        full_name=roster_request.full_name,
        practising_number=roster_request.practising_number,
        focus=roster_request.focus,
    )
    # The areas the firm claimed for this advocate. They are also what the
    # firm's own practice areas are derived from, so approving this can widen
    # what the firm is found under — which is exactly why it is reviewed.
    member.practice_areas.set(roster_request.practice_areas.all())

    roster_request.created_member = member
    roster_request.status = ApplicationStatus.APPROVED
    roster_request.reviewed_by = actor
    roster_request.reviewed_at = timezone.now()
    if notes:
        roster_request.review_notes = notes
    roster_request.save()

    notify_roster_request_decided(roster_request)
    return member


def reject_roster_request(roster_request, *, actor, notes=''):
    """Decline the addition. Nobody is added; the reason reaches the firm."""
    if not roster_request.is_open:
        raise ApplicationError(
            f"This request was already "
            f"{roster_request.get_status_display().lower()}."
        )

    roster_request.status = ApplicationStatus.REJECTED
    roster_request.reviewed_by = actor
    roster_request.reviewed_at = timezone.now()
    roster_request.review_notes = notes
    roster_request.save(update_fields=[
        'status', 'reviewed_by', 'reviewed_at', 'review_notes', 'updated_at',
    ])

    notify_roster_request_decided(roster_request)
    return roster_request


def reject_application(application, *, actor, notes=''):
    """Decline an application. Nothing is created; the reason is emailed."""
    if not application.is_open:
        raise ApplicationError(
            f"This application was already {application.get_status_display().lower()}."
        )

    application.status = ApplicationStatus.REJECTED
    application.reviewed_by = actor
    application.reviewed_at = timezone.now()
    application.review_notes = notes
    application.save(update_fields=[
        'status', 'reviewed_by', 'reviewed_at', 'review_notes', 'updated_at',
    ])

    send_application_rejected(application)
    return application
