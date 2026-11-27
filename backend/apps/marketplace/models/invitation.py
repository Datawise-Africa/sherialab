"""
Past-client review invitations (spec §61–§65, Phase 11).

A professional invites someone they acted for before Sheria Africa existed. That
person has no account, no request row and no conversation — so none of Phase
10's eligibility proof applies, and the invitation itself becomes the proof.

That substitution is the whole security problem here. A platform review is
earned by an interaction the backend witnessed; an invited review is vouched for
by the person being reviewed, which is a conflict of interest by construction.
Four things keep it honest:

1. **The token is the only way in**, it is single-use, and it expires.
2. **Invited reviews are created PENDING**, not PUBLISHED — an administrator
   sees them before the public does. Platform reviews publish immediately
   because an engagement backs them; these have nothing but the invitation.
3. **Rate limits and duplicate prevention** stop a professional minting
   invitations in bulk or re-inviting the same address until someone bites.
4. **Every invitation records who created it** (spec §65), so a pattern of
   fabricated invitations is attributable rather than anonymous.

None of that makes an invited review as trustworthy as an earned one. It makes
it auditable, which is the most a system can offer when the reviewer's identity
rests on a claim.
"""

import secrets

from django.conf import settings
from django.db import models
from django.utils import timezone
from shortuuid.django_fields import ShortUUIDField

from .enums import InvitationStatus
from .firm import FirmProfile
from .lawyer import LawyerProfile

#: How long a link stays usable. Long enough to survive an unchecked inbox,
#: short enough that a leaked token is not a permanent liability.
INVITATION_TTL_DAYS = 30

#: Ceiling on invitations one professional may create in a rolling day.
#: Generous for genuine use — nobody has fifty past clients to contact at once —
#: and low enough that bulk fabrication is slow and visible.
INVITATION_DAILY_LIMIT = 20


def generate_invitation_token():
    """
    A URL-safe token with 256 bits of entropy.

    Deliberately not a ShortUUID like the model ids: those are short enough to
    be worth guessing, and this one is a bearer credential — anyone holding it
    can publish a review under the invitee's name.
    """
    return secrets.token_urlsafe(32)


class ReviewInvitationQuerySet(models.QuerySet):
    def pending(self):
        """Invitations that could still be redeemed, ignoring expiry."""
        return self.filter(status=InvitationStatus.PENDING)

    def redeemable(self):
        """Pending *and* unexpired — what a token lookup should consider."""
        return self.pending().filter(expires_at__gt=timezone.now())

    def for_professional(self, profile):
        field = 'lawyer' if isinstance(profile, LawyerProfile) else 'firm'
        return self.filter(**{field: profile})


class ReviewInvitation(models.Model):
    """
    One invitation for one past client to review one professional (spec §62).

    `email` and `phone` are both optional but at least one is required — the
    MVP does not send anything (there is no notification infrastructure in this
    repo), so the professional shares the link themselves. The contact details
    are recorded anyway: they are what duplicate prevention keys on, and what
    makes an invitation auditable after the fact.
    """

    id = ShortUUIDField(primary_key=True, length=12, editable=False)

    # --- Target: exactly one, mirroring Review, LegalRequest and Conversation ---
    lawyer = models.ForeignKey(
        LawyerProfile,
        on_delete=models.CASCADE,
        related_name='review_invitations',
        null=True,
        blank=True,
    )
    firm = models.ForeignKey(
        FirmProfile,
        on_delete=models.CASCADE,
        related_name='review_invitations',
        null=True,
        blank=True,
    )

    # --- Who sent it (spec §65: "record who created the invitation") ---
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='review_invitations_created',
        help_text="The account that issued this invitation. Never null — an "
                  "unattributable invitation cannot be investigated.",
    )

    # --- Who it is for (spec §61) ---
    client_name = models.CharField(max_length=150)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=32, blank=True)

    token = models.CharField(
        max_length=64,
        unique=True,
        default=generate_invitation_token,
        editable=False,
        help_text="Bearer credential. Anyone holding it can submit one review.",
    )

    status = models.CharField(
        max_length=20,
        choices=InvitationStatus.choices,
        default=InvitationStatus.PENDING,
        db_index=True,
    )

    expires_at = models.DateTimeField(db_index=True)
    accepted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    objects = ReviewInvitationQuerySet.as_manager()

    class Meta:
        db_table = 'marketplace_review_invitations'
        ordering = ['-created_at']
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(lawyer__isnull=False, firm__isnull=True)
                    | models.Q(lawyer__isnull=True, firm__isnull=False)
                ),
                name='mp_invitation_targets_exactly_one_professional',
            ),
            models.CheckConstraint(
                condition=~models.Q(email='') | ~models.Q(phone=''),
                name='mp_invitation_requires_a_contact_detail',
            ),
            # Duplicate prevention (spec §65). Scoped to PENDING so a client who
            # genuinely instructs the same advocate again can be invited again
            # once the first invitation is spent.
            models.UniqueConstraint(
                fields=['lawyer', 'email'],
                condition=models.Q(status='pending') & ~models.Q(email=''),
                name='mp_invitation_one_pending_per_lawyer_email',
            ),
            models.UniqueConstraint(
                fields=['firm', 'email'],
                condition=models.Q(status='pending') & ~models.Q(email=''),
                name='mp_invitation_one_pending_per_firm_email',
            ),
        ]
        indexes = [
            models.Index(fields=['lawyer', 'status', '-created_at'], name='mp_inv_lawyer_idx'),
            models.Index(fields=['firm', 'status', '-created_at'], name='mp_inv_firm_idx'),
        ]

    def __str__(self):
        return f"Invitation for {self.client_name} → {self.professional_name}"

    def save(self, *args, **kwargs):
        if not self.expires_at:
            self.expires_at = timezone.now() + timezone.timedelta(
                days=INVITATION_TTL_DAYS
            )
        super().save(*args, **kwargs)

    # --- Target helpers, mirroring Review ----------------------------------

    @property
    def professional(self):
        return self.lawyer or self.firm

    @property
    def professional_type(self):
        return 'lawyer' if self.lawyer_id else 'firm'

    @property
    def professional_name(self):
        professional = self.professional
        return professional.public_name if professional else 'unknown'

    # --- State --------------------------------------------------------------

    @property
    def is_expired(self):
        return timezone.now() >= self.expires_at

    @property
    def is_redeemable(self):
        """Whether this token should still open a review form."""
        return self.status == InvitationStatus.PENDING and not self.is_expired

    @property
    def display_status(self):
        """
        Status as a reader should see it.

        Expiry is derived rather than stored, so a pending-but-lapsed
        invitation must not report itself as still waiting on the client.
        """
        if self.status == InvitationStatus.PENDING and self.is_expired:
            return InvitationStatus.EXPIRED
        return self.status

    def mark_accepted(self, *, commit=True):
        """Spend the token. Single-use is what stops one link becoming many."""
        self.status = InvitationStatus.ACCEPTED
        self.accepted_at = timezone.now()
        if commit:
            self.save(update_fields=['status', 'accepted_at'])

    def revoke(self, *, commit=True):
        self.status = InvitationStatus.REVOKED
        if commit:
            self.save(update_fields=['status'])
