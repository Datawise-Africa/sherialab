"""
Notification dispatch (spec §52, §97).

Every caller in this module goes through `notify()`, and `notify()` guarantees
two things:

**It never raises.** Callers sit inside `LegalRequest.accept()`, message
creation and moderation decisions — operations whose correctness has nothing to
do with whether an email left the building. A dead SMTP host must not roll back
an acceptance, so every failure here is logged and swallowed. This is a
deliberate inversion of `apps/authentication/emails.py`, where the email *is*
the operation and failing loudly is right.

**It fires after commit.** Delivery is deferred with `transaction.on_commit`,
so nobody is emailed about a state change that then rolled back. Note that this
makes email invisible to a plain `TestCase`, which never commits — tests that
assert on `mail.outbox` need `captureOnCommitCallbacks(execute=True)`.

Email is best-effort by design: there is no queue and no retry in this repo. A
notification that fails to send still exists in the feed, which is why the feed
is the primary channel and email the courtesy copy — not the other way round.
"""

from __future__ import annotations

import logging

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction

from .models import ApplicationStatus, Notification, NotificationKind

logger = logging.getLogger(__name__)

#: Kinds worth interrupting someone's inbox for. A new message is deliberately
#: absent: a busy thread would generate an email per line, which trains people
#: to filter the sender — and then they miss the acceptance too.
EMAILED_KINDS = frozenset({
    NotificationKind.REQUEST_RECEIVED,
    NotificationKind.REQUEST_ACCEPTED,
    NotificationKind.REQUEST_DECLINED,
    NotificationKind.PROFILE_APPROVED,
    NotificationKind.PROFILE_REJECTED,
    NotificationKind.PROFILE_INFO_REQUESTED,
    NotificationKind.PROFILE_SUSPENDED,
    # A firm asked for something and waited on a human; not hearing back in
    # the inbox is what makes a review queue feel like a void.
    NotificationKind.ROSTER_ADVOCATE_APPROVED,
    NotificationKind.ROSTER_ADVOCATE_REJECTED,
})


def _frontend_url(link: str) -> str:
    """Absolute link for an email. Falls back to the path if unconfigured."""
    base = (getattr(settings, 'FRONTEND_URL', '') or '').rstrip('/')
    return f"{base}{link}" if base and link else link


def _send_email(notification: Notification) -> None:
    """
    Best-effort delivery. Logs and returns on any failure.

    Marked `email_sent` only on success, so the row records what actually
    happened rather than what was intended.
    """
    recipient = notification.recipient
    to_email = getattr(recipient, 'email', '')
    if not to_email:
        return

    lines = [notification.body or notification.title]
    if notification.link:
        lines.append(f"\n{_frontend_url(notification.link)}")
    lines.append('\n— The Sheria Africa team')

    try:
        send_mail(
            subject=notification.title,
            message='\n'.join(lines),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[to_email],
            fail_silently=False,
        )
    except Exception:
        # Swallowed on purpose. See the module docstring: the triggering
        # operation has already succeeded and must not be undone by this.
        logger.exception(
            'Notification email failed (kind=%s, notification=%s)',
            notification.kind,
            notification.pk,
        )
        return

    Notification.objects.filter(pk=notification.pk).update(email_sent=True)


def notify(recipient, *, kind, title, body='', link='', email=None) -> Notification | None:
    """
    Record a notification and, when the kind warrants it, email a copy.

    `email=None` defers to `EMAILED_KINDS`; pass True or False to override for
    a specific call. Returns the row, or None if there was nobody to tell.
    """
    if recipient is None:
        return None

    notification = Notification.objects.create(
        recipient=recipient,
        kind=kind,
        title=title,
        body=body,
        link=link,
    )

    should_email = kind in EMAILED_KINDS if email is None else email
    if should_email:
        # After commit, so a rolled-back transaction sends nothing.
        transaction.on_commit(lambda: _send_email(notification))

    return notification


def send_invitation_email(invitation) -> bool:
    """
    Email a past client their review link (spec §61–§63).

    The one notification with no in-app counterpart: the recipient has no
    account, so there is no feed to write to. Returns whether it was sent, so
    the API can tell the professional whether they still need to share the link
    themselves.
    """
    if not invitation.email:
        return False

    link = _frontend_url(f"/review-invitation/{invitation.token}")
    body = (
        f"Hi {invitation.client_name},\n\n"
        f"{invitation.professional_name} has asked if you would leave a short "
        f"review of the work they did for you. It takes a minute, and it helps "
        f"the next person choose a lawyer.\n\n"
        f"{link}\n\n"
        f"The link works once and expires in 30 days. If you would rather not, "
        f"you can ignore this email — nobody is told either way.\n\n"
        f"— The Sheria Africa team"
    )

    try:
        send_mail(
            subject=f"{invitation.professional_name} would like your review",
            message=body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[invitation.email],
            fail_silently=False,
        )
    except Exception:
        logger.exception(
            'Invitation email failed (invitation=%s)', invitation.pk
        )
        return False

    return True


# ---------------------------------------------------------------------------
# Trigger helpers — one per event in spec §52.
#
# They live here rather than inline at the call sites so the wording of every
# notification is in one file. Copy that reaches a client about their legal
# matter should be reviewable in one place, not scattered across views.
# ---------------------------------------------------------------------------

def notify_request_received(legal_request) -> None:
    """A client has sent a request. Tell the professional who can answer it."""
    for recipient in _request_responders(legal_request):
        notify(
            recipient,
            kind=NotificationKind.REQUEST_RECEIVED,
            title='New client request',
            body=(
                f"{_client_display_name(legal_request)} sent you a request: "
                f"“{legal_request.title}”."
            ),
            link='/marketplace/inbox',
        )


def notify_request_accepted(legal_request) -> None:
    notify(
        legal_request.client,
        kind=NotificationKind.REQUEST_ACCEPTED,
        title=f"{legal_request.target_name} accepted your request",
        body=(
            legal_request.response_note
            or f"You can now message {legal_request.target_name} directly."
        ),
        link=f"/marketplace/requests/{legal_request.pk}",
    )


def notify_request_declined(legal_request) -> None:
    notify(
        legal_request.client,
        kind=NotificationKind.REQUEST_DECLINED,
        title=f"{legal_request.target_name} passed on your request",
        body=(
            legal_request.response_note
            or "You can send the same matter to another advocate or firm — "
               "there is no limit and no charge."
        ),
        link=f"/marketplace/requests/{legal_request.pk}",
    )


def notify_message_received(message) -> None:
    """
    Tell the other side. In-app only — a busy thread would otherwise send an
    email per line and train the recipient to ignore the sender entirely.
    """
    conversation = message.conversation
    # `subject` is a serializer alias for the originating request's title;
    # the model itself only has the relation.
    subject = getattr(conversation.legal_request, 'title', 'your matter')
    for recipient in _conversation_recipients(conversation, exclude_user=message.sender):
        notify(
            recipient,
            kind=NotificationKind.MESSAGE_RECEIVED,
            title=f"New message about “{subject}”",
            body=(message.content or 'Sent an attachment.')[:200],
            link=f"/marketplace/conversations/{conversation.pk}",
        )


def notify_review_received(review) -> None:
    """
    A professional has been reviewed. In-app only, and deliberately neutral in
    tone — this fires for one-star reviews too, and a cheerful subject line on
    a bad one reads as mockery.
    """
    for recipient in _professional_recipients(review.professional):
        notify(
            recipient,
            kind=NotificationKind.REVIEW_RECEIVED,
            title=f"You received a {review.rating}-star review",
            body=(review.comment or '')[:200],
            link=_professional_link(review.professional),
        )


def notify_moderation_decision(profile, *, action, notes='') -> None:
    """
    A moderator decided. This is the notification the product most needed:
    the notes explaining a rejection previously reached the applicant through
    nothing at all.
    """
    kind, title, fallback = _moderation_copy(action, profile)
    if kind is None:
        return

    for recipient in _professional_recipients(profile):
        notify(
            recipient,
            kind=kind,
            title=title,
            body=notes or fallback,
            link=_dashboard_link(profile),
        )


def notify_badge_activated(profile) -> None:
    for recipient in _professional_recipients(profile):
        notify(
            recipient,
            kind=NotificationKind.BADGE_ACTIVATED,
            title='Your verified badge is active',
            body=(
                'Clients now see the verified badge on your profile. It '
                'confirms we checked your credentials.'
            ),
            link=_dashboard_link(profile),
        )


# --- Recipient resolution ---------------------------------------------------

def _request_responders(legal_request):
    """
    Who may answer this request.

    A firm's requests are answerable by its administrators only (spec §84), so
    an associate is not told about work they cannot take.
    """
    if legal_request.lawyer_id:
        return _professional_recipients(legal_request.lawyer)
    if legal_request.firm_id:
        return _professional_recipients(legal_request.firm)
    return []


def _professional_recipients(profile):
    """The user(s) behind a profile: one advocate, or a firm's administrators."""
    if profile is None:
        return []

    user = getattr(profile, 'user', None)
    if user is not None:
        return [user]

    # A firm — notify every active administrator.
    from .models import FirmMember, FirmMemberRole

    return [
        membership.user
        for membership in FirmMember.objects.filter(
            firm=profile,
            is_active=True,
            role=FirmMemberRole.FIRM_ADMIN,
        ).select_related('user')
    ]


def _conversation_recipients(conversation, *, exclude_user):
    """Everyone in the thread except whoever just spoke."""
    recipients = [conversation.client] + _professional_recipients(
        conversation.lawyer or conversation.firm
    )
    seen = set()
    unique = []
    for recipient in recipients:
        if recipient is None or recipient == exclude_user or recipient.pk in seen:
            continue
        seen.add(recipient.pk)
        unique.append(recipient)
    return unique


def _client_display_name(legal_request):
    """
    What to call the client in a notification to the professional.

    Their stated contact name if they gave one, otherwise the account email —
    which the professional can see on the request anyway, so this discloses
    nothing new.
    """
    stated = (legal_request.contact_name or '').strip()
    return stated or getattr(legal_request.client, 'email', 'A client')


def _professional_link(profile):
    kind = 'lawyers' if hasattr(profile, 'user') else 'firms'
    return f"/{kind}/{profile.pk}"


def notify_roster_request_decided(roster_request) -> None:
    """
    Tell the firm what an administrator decided about an advocate they asked
    to add.

    Addressed to the person who asked rather than broadcast to every firm
    administrator: they are the one waiting on the answer, and a rejection
    carries a reason that is theirs to act on.
    """
    approved = roster_request.status == ApplicationStatus.APPROVED
    name = roster_request.full_name

    if approved:
        kind = NotificationKind.ROSTER_ADVOCATE_APPROVED
        title = f"{name} has been added to your firm"
        body = (
            f"We verified {roster_request.practising_number} and {name} now "
            f"appears on your firm's page. The areas they practise are part "
            f"of what your firm is listed under."
        )
    else:
        kind = NotificationKind.ROSTER_ADVOCATE_REJECTED
        title = f"{name} was not added to your firm"
        body = roster_request.review_notes or (
            "We were not able to verify the practising number provided."
        )

    notify(
        roster_request.requested_by,
        kind=kind,
        title=title,
        body=body,
        link='/dashboard/firm',
    )


def _dashboard_link(profile):
    return '/dashboard/lawyer' if hasattr(profile, 'user') else '/dashboard/firm'


def _moderation_copy(action, profile):
    """Map a moderation action to the words the professional will read."""
    label = 'profile' if hasattr(profile, 'user') else 'firm'

    mapping = {
        'approved': (
            NotificationKind.PROFILE_APPROVED,
            f"Your {label} has been approved",
            f"Your {label} is now live on the marketplace and clients can "
            f"contact you.",
        ),
        'rejected': (
            NotificationKind.PROFILE_REJECTED,
            f"Your {label} was not approved",
            "Please review the details and submit again.",
        ),
        'info_requested': (
            NotificationKind.PROFILE_INFO_REQUESTED,
            'We need a bit more information',
            f"Your {label} has been reopened for editing so you can add it.",
        ),
        'suspended': (
            NotificationKind.PROFILE_SUSPENDED,
            f"Your {label} has been suspended",
            "It is no longer visible on the marketplace. Please contact "
            "support if you think this is a mistake.",
        ),
        'reactivated': (
            NotificationKind.PROFILE_APPROVED,
            f"Your {label} is live again",
            "It is visible on the marketplace once more.",
        ),
    }
    return mapping.get(action, (None, '', ''))
