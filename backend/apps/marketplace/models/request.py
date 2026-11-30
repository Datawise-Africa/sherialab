"""
Client legal requests (spec §40–§47, Phase 8).

This is the first point where a client and a professional meet. Everything here
is private by construction: a request holds someone's legal problem in their own
words ("I was arrested yesterday…"), so spec §94 keeps it out of every public
surface. It is readable by exactly two parties — the client who wrote it and the
professional it was addressed to — and by nobody else, including other members of
the target firm who are not administrators.

Targeting follows the same shape as VerificationDocument: two nullable foreign
keys with a database constraint that exactly one is set (spec §43). A request
goes to one lawyer *or* one firm, never both and never neither.
"""

from django.conf import settings
from django.db import models, transaction
from django.utils import timezone
from shortuuid.django_fields import ShortUUIDField

from .enums import (
    EngagementStage,
    FirmMemberRole,
    PaymentStatus,
    ProfileStatus,
    RequestStatus,
    RequestUrgency,
)
from .firm import FirmMember, FirmProfile
from .lawyer import LawyerProfile
from .taxonomy import County, PracticeArea, Specialization


def administered_firm_ids(user):
    """Firms the user may act for. Firm authority is administration, not membership."""
    return FirmMember.objects.filter(
        user=user,
        is_active=True,
        role__in=FirmMemberRole.admin_values(),
    ).values_list('firm_id', flat=True)


class LegalRequestQuerySet(models.QuerySet):
    def for_client(self, user):
        """Requests this user sent."""
        return self.filter(client=user)

    def for_professional(self, user):
        """
        Requests addressed to this user — as an individual lawyer, or as an
        administrator of a firm.

        A lawyer who is also a firm admin sees both streams in one inbox, which
        is what they actually want: two half-inboxes would just hide work.
        """
        return self.filter(
            models.Q(lawyer__user=user) | models.Q(firm_id__in=administered_firm_ids(user))
        )

    def visible_to(self, user):
        """
        Every request this user is a party to, from either side.

        Views start from here rather than filtering ad hoc, so a missing clause
        cannot expose one client's legal problem to an unrelated professional.
        """
        if not (user and user.is_authenticated):
            return self.none()
        return self.filter(
            models.Q(client=user)
            | models.Q(lawyer__user=user)
            | models.Q(firm_id__in=administered_firm_ids(user))
        ).distinct()

    def pending(self):
        return self.filter(status=RequestStatus.PENDING)


class LegalRequest(models.Model):
    """
    A client asking one professional for help with a specific legal matter.

    Free in the MVP (spec §41): `payment_required` is False and no code gates
    submission on payment. The columns exist so that turning payments on later
    is a behaviour change, not a migration of a live table.
    """

    # Short opaque id, like the profile models. Sequential integers in a URL
    # would let anyone count the platform's request volume, and worse, probe for
    # neighbouring ids.
    id = ShortUUIDField(primary_key=True, length=12, editable=False)

    client = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='legal_requests',
    )

    # --- Target: exactly one of these (spec §43) ---
    lawyer = models.ForeignKey(
        LawyerProfile,
        on_delete=models.CASCADE,
        related_name='legal_requests',
        null=True,
        blank=True,
    )
    firm = models.ForeignKey(
        FirmProfile,
        on_delete=models.CASCADE,
        related_name='legal_requests',
        null=True,
        blank=True,
    )

    # --- The matter (spec §40) ---
    practice_area = models.ForeignKey(
        PracticeArea,
        on_delete=models.PROTECT,
        related_name='legal_requests',
        help_text="Client's own classification. Spec §40 expects AI-assisted classification later.",
    )
    specialization = models.ForeignKey(
        Specialization,
        on_delete=models.SET_NULL,
        related_name='legal_requests',
        null=True,
        blank=True,
    )
    title = models.CharField(max_length=200)
    description = models.TextField(
        help_text="The client's account of their problem. Private to the two parties (spec §94).",
    )

    # --- Where and how (spec §40, §43) ---
    county = models.ForeignKey(
        County,
        on_delete=models.SET_NULL,
        related_name='legal_requests',
        null=True,
        blank=True,
    )
    city = models.CharField(max_length=120, blank=True)
    remote_requested = models.BooleanField(
        default=False,
        help_text="Backs the form's 'preferred communication' choice — online rather than in person.",
    )

    # The User model carries only an email, so without these a professional
    # receives a legal matter from an address with no way to address the person.
    # Optional: a client who would rather stay behind the platform can leave them
    # blank and talk in the conversation instead.
    contact_name = models.CharField(max_length=150, blank=True)
    contact_phone = models.CharField(
        max_length=32,
        blank=True,
        help_text="Released to the professional only once they accept — see LegalRequest.contact_visible_to.",
    )

    # --- Lifecycle (spec §44) ---
    status = models.CharField(
        max_length=20,
        choices=RequestStatus.choices,
        default=RequestStatus.PENDING,
        db_index=True,
    )
    responded_at = models.DateTimeField(null=True, blank=True)
    responded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='+',
        help_text="Who accepted or declined. For a firm this is the administrator who acted.",
    )
    response_note = models.TextField(
        blank=True,
        help_text="Optional message from the professional, shown to the client with the decision.",
    )

    # --- Matter intake detail (marketplace migration 0016) ---
    urgency = models.CharField(
        max_length=16,
        choices=RequestUrgency.choices,
        default=RequestUrgency.ROUTINE,
        db_index=True,
    )
    deadline_at = models.DateTimeField(null=True, blank=True)
    matter_stage = models.CharField(max_length=120, blank=True)
    court_or_tribunal = models.CharField(max_length=180, blank=True)
    opposing_parties = models.TextField(blank=True)
    budget_range = models.CharField(max_length=80, blank=True)
    pro_bono_requested = models.BooleanField(default=False)
    preferred_contact_method = models.CharField(max_length=20, blank=True)
    accessibility_needs = models.TextField(blank=True)
    ai_summary = models.TextField(blank=True)
    ai_summary_consent = models.BooleanField(default=False)
    conflict_check_consent = models.BooleanField(default=False)

    # --- Engagement after acceptance ---
    engagement_stage = models.CharField(
        max_length=32,
        choices=EngagementStage.choices,
        default=EngagementStage.REQUESTED,
        db_index=True,
    )
    consultation_at = models.DateTimeField(null=True, blank=True)
    consultation_mode = models.CharField(max_length=20, blank=True)
    engagement_confirmed_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True, db_index=True)

    # --- Payment, dormant in the MVP (spec §42, §74) ---
    payment_required = models.BooleanField(default=False)
    payment_status = models.CharField(
        max_length=20,
        choices=PaymentStatus.choices,
        default=PaymentStatus.NOT_REQUIRED,
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    currency = models.CharField(max_length=3, default='KES')

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = LegalRequestQuerySet.as_manager()

    class Meta:
        db_table = 'marketplace_legal_requests'
        ordering = ['-created_at']
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(lawyer__isnull=False, firm__isnull=True)
                    | models.Q(lawyer__isnull=True, firm__isnull=False)
                ),
                name='mp_request_targets_exactly_one_professional',
            ),
            # One live request per client per professional. Without this a client
            # can fill a single advocate's inbox with the same matter; NULLs
            # compare as distinct in Postgres, so the lawyer constraint never
            # collides with firm-targeted rows or vice versa.
            models.UniqueConstraint(
                fields=['client', 'lawyer'],
                condition=models.Q(status=RequestStatus.PENDING),
                name='mp_request_one_pending_per_lawyer',
            ),
            models.UniqueConstraint(
                fields=['client', 'firm'],
                condition=models.Q(status=RequestStatus.PENDING),
                name='mp_request_one_pending_per_firm',
            ),
        ]
        indexes = [
            # The two inbox queries: "my requests to this lawyer" and the
            # professional's own queue, both filtered by status.
            models.Index(fields=['lawyer', 'status'], name='mp_request_lawyer_status_idx'),
            models.Index(fields=['firm', 'status'], name='mp_request_firm_status_idx'),
            models.Index(fields=['client', 'status'], name='mp_request_client_status_idx'),
        ]

    def __str__(self):
        return f"{self.title} → {self.target_name}"

    # --- Target helpers -----------------------------------------------------

    @property
    def target(self):
        return self.lawyer or self.firm

    @property
    def target_type(self):
        return 'lawyer' if self.lawyer_id else 'firm'

    @property
    def target_name(self):
        target = self.target
        return target.public_name if target else 'unknown'

    # --- State --------------------------------------------------------------

    @property
    def is_pending(self):
        return self.status == RequestStatus.PENDING

    @property
    def is_open(self):
        return self.status in RequestStatus.open_values()

    @property
    def can_be_actioned(self):
        return self.status in RequestStatus.actionable_values()

    def is_visible_to(self, user):
        """The client who wrote it, or the professional it was sent to."""
        if not (user and user.is_authenticated):
            return False
        if user.is_superuser or self.client_id == user.id:
            return True
        return self.is_actionable_by(user)

    def is_actionable_by(self, user):
        """
        Whether this user may accept or decline on the target's behalf.

        Firm requests are answerable by firm administrators only (spec §84) — an
        associate at the firm must not be able to commit it to a matter.
        """
        if not (user and user.is_authenticated):
            return False
        if self.lawyer_id:
            return self.lawyer.user_id == user.id
        if self.firm_id:
            return FirmMember.objects.filter(
                firm_id=self.firm_id,
                user=user,
                is_active=True,
                role__in=FirmMemberRole.admin_values(),
            ).exists()
        return False

    def contact_visible_to(self, user):
        """
        Whether the client's phone number may be shown.

        Withheld until acceptance. A professional who could read it on arrival
        could harvest phone numbers by simply never responding, and would have no
        reason to keep the engagement on the platform at all.
        """
        if self.client_id == getattr(user, 'id', None):
            return True
        return self.status == RequestStatus.ACCEPTED and self.is_actionable_by(user)

    # --- Transitions --------------------------------------------------------

    def _respond(self, *, status, actor, note='', save=True):
        self.status = status
        self.responded_at = timezone.now()
        self.responded_by = actor
        if note:
            self.response_note = note
        if save:
            self.save(update_fields=[
                'status', 'responded_at', 'responded_by', 'response_note', 'updated_at',
            ])

    @transaction.atomic
    def accept(self, *, actor, note='', save=True):
        """
        Professional takes the matter on, and the conversation opens (spec §47).

        Both happen here, in one transaction, because "accepted" and "there is a
        channel to talk in" are the same event: an acceptance that left no
        conversation behind would show the client a thread that does not exist.

        The import is deferred because conversation.py imports this module.
        """
        from .conversation import Conversation

        self._respond(status=RequestStatus.ACCEPTED, actor=actor, note=note, save=save)
        Conversation.open_for(self)

    def decline(self, *, actor, note='', save=True):
        self._respond(status=RequestStatus.DECLINED, actor=actor, note=note, save=save)

    def cancel(self, *, save=True):
        """Client withdraws. No responder is stamped — nobody on the other side acted."""
        self.status = RequestStatus.CANCELLED
        if save:
            self.save(update_fields=['status', 'updated_at'])

    # --- Creation-time rules ------------------------------------------------

    @staticmethod
    def target_errors(*, client, lawyer=None, firm=None):
        """
        Why this client may not send to this target, if they may not.

        Returns a list so the API can answer in one round trip, matching the
        submission-errors convention used across onboarding.
        """
        errors = []
        target = lawyer or firm

        if lawyer and firm:
            errors.append("Send this request to a lawyer or a firm, not both.")
        if target is None:
            errors.append("Choose the lawyer or firm you want to contact.")
            return errors

        # Only approved profiles are contactable: a draft or suspended profile is
        # not in search, so reaching it means someone guessed or kept a stale id.
        if target.status not in ProfileStatus.public_values():
            errors.append("This professional is not currently accepting requests.")

        if lawyer and lawyer.user_id == client.id:
            errors.append("You cannot send a legal request to yourself.")
        if firm and firm.pk in administered_firm_ids(client):
            errors.append("You cannot send a legal request to a firm you administer.")

        return errors
