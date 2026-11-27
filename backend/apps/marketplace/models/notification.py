"""
In-app notifications (spec §52, §97).

Until now every badge in the product was polled and every state change was
silent: a client learned their request was accepted by going and looking, and an
advocate learned their profile was rejected the same way — moderation notes
included. This is the record that makes those events reach someone.

Two properties matter more than the schema:

**A notification must never break what triggered it.** Delivery happens after
the surrounding transaction commits, and an email failure is logged rather than
raised. Notifying someone that their request was accepted is strictly less
important than the acceptance itself, and a bounced address must not roll one
back. This is the opposite of `apps/authentication/emails.py`, where the email
*is* the operation and failing loudly is correct.

**`link` is a frontend path, not an API one.** A notification exists to take
someone to a screen. Storing `/marketplace/requests/abc` rather than an
endpoint means the feed is a list of destinations, and the frontend never has
to translate.

Scoped to the marketplace app because every trigger in spec §52 is a
marketplace event. The model is domain-agnostic on purpose — recipient, kind,
words, destination — so lifting it into its own app when a second domain needs
it is a move rather than a rewrite.
"""

from django.conf import settings
from django.db import models
from django.utils import timezone
from shortuuid.django_fields import ShortUUIDField

from .enums import NotificationKind


class NotificationQuerySet(models.QuerySet):
    def unread(self):
        return self.filter(is_read=False)

    def for_user(self, user):
        return self.filter(recipient=user)

    def mark_all_read(self):
        """Idempotent — re-marking a read notification must not move its date."""
        return self.unread().update(is_read=True, read_at=timezone.now())


class Notification(models.Model):
    """One thing that happened, addressed to one person."""

    id = ShortUUIDField(primary_key=True, length=12, editable=False)

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='marketplace_notifications',
    )

    kind = models.CharField(
        max_length=32,
        choices=NotificationKind.choices,
        db_index=True,
    )

    title = models.CharField(max_length=150)
    body = models.TextField(blank=True)

    link = models.CharField(
        max_length=255,
        blank=True,
        help_text="Frontend path to open, e.g. /marketplace/requests/abc123.",
    )

    is_read = models.BooleanField(default=False, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True)

    # Whether the email side of this notification went out. Recorded so a
    # missing email is distinguishable from one that was never attempted —
    # otherwise "did they get told?" is unanswerable after the fact.
    email_sent = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    objects = NotificationQuerySet.as_manager()

    class Meta:
        db_table = 'marketplace_notifications'
        ordering = ['-created_at']
        indexes = [
            # The feed query and the badge count, which run on nearly every
            # authenticated page load.
            models.Index(
                fields=['recipient', 'is_read', '-created_at'],
                name='mp_notif_recipient_idx',
            ),
        ]

    def __str__(self):
        return f"{self.get_kind_display()} → {self.recipient}"

    def mark_read(self, *, commit=True):
        if self.is_read:
            return
        self.is_read = True
        self.read_at = timezone.now()
        if commit:
            self.save(update_fields=['is_read', 'read_at'])
