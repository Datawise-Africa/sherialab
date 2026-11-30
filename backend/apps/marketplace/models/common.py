"""
Shared model behaviour for the two first-class marketplace entities —
individual lawyers and law firms (spec Rule 17/18).

Both go through the same moderation lifecycle and both accumulate ratings, so
that behaviour lives here instead of being written twice and drifting apart.
"""

from django.conf import settings
from django.db import models
from django.utils import timezone

from .enums import ProfileStatus, VerificationStatus


def missing_required_documents(profile, *, applies):
    """
    Required verification documents this profile has not supplied (spec §21).

    Which documents are required is a runtime setting, so this reads the
    document-type table rather than a hard-coded list. The import is deferred
    because verification.py imports the profile models, not the other way round.
    """
    from .verification import VerificationDocumentType

    scope = [applies, VerificationDocumentType.AppliesTo.BOTH]
    required = VerificationDocumentType.objects.filter(
        is_active=True,
        is_required=True,
        applies_to__in=scope,
    )
    supplied = set(
        profile.verification_documents.values_list('document_type_id', flat=True)
    )
    return [
        f"Upload your {document_type.name}."
        for document_type in required
        if document_type.id not in supplied
    ]


class ModeratedProfileQuerySet(models.QuerySet):
    def public(self):
        """
        The only queryset that may ever back a public listing or profile page.

        Public views must start from here rather than filtering ad hoc, so a
        forgotten `.filter(status=...)` cannot leak a draft or suspended profile.
        """
        return self.filter(status__in=ProfileStatus.public_values())


class ModeratedProfile(models.Model):
    """
    Moderation lifecycle plus rating aggregates (spec §22, §32, §92).

    A profile is created as DRAFT and becomes publicly discoverable only when an
    administrator moves it to APPROVED — registration alone never publishes.
    """

    status = models.CharField(
        max_length=20,
        choices=ProfileStatus.choices,
        default=ProfileStatus.DRAFT,
        db_index=True,
    )
    submitted_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="When the owner submitted the profile for review.",
    )

    # --- Admin-only review trail. Never expose these through a public API. ---
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='+',
        help_text="Administrator who last actioned this profile.",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_notes = models.TextField(
        blank=True,
        help_text="Internal moderation notes. Admin-only — never returned by public endpoints.",
    )

    # --- Verification badge (spec §70, §71) ---
    # Distinct from `status`: APPROVED means the platform let them list, the
    # badge means they satisfied the verification product's requirements.
    # Admin-settable now so Sheria can grant badges before payments exist;
    # the Verification/payment module will drive it later.
    #
    # It must NEVER influence ranking (spec §37, Rule 16) — a paid badge that
    # bought position would make the marketplace's ordering dishonest.
    verified_badge_active = models.BooleanField(
        default=False,
        db_index=True,
        help_text="Shows the 'Verified by Sheria Lab' badge. Filterable, but never a ranking boost.",
    )

    # --- Denormalised review aggregates (spec §36, §60). ---
    # Carried from the start so adding reviews later does not mean an ALTER on a
    # populated table. Maintained by the reviews phase; zero until then.
    average_rating = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        default=0,
        help_text="Mean of published reviews. Maintained by the reviews module.",
    )
    review_count = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = ModeratedProfileQuerySet.as_manager()

    class Meta:
        abstract = True

    @property
    def is_public(self):
        return self.status in ProfileStatus.public_values()

    @property
    def is_editable(self):
        return self.status in ProfileStatus.editable_values()

    @property
    def is_submittable(self):
        return self.status in ProfileStatus.submittable_values()

    def submission_errors(self):
        """
        Human-readable reasons this profile is not ready for review.

        Subclasses override to state their own completeness rules. Returning a
        list rather than raising lets the API show every missing item at once,
        so a professional is not sent round the form one field at a time.
        """
        return []

    def mark_submitted(self, *, save=True):
        """Move a draft into the moderation queue."""
        self.status = ProfileStatus.SUBMITTED
        self.submitted_at = timezone.now()
        if save:
            self.save(update_fields=['status', 'submitted_at', 'updated_at'])

    def apply_moderation(self, *, status, actor, notes='', save=True):
        """
        Record an administrator's decision.

        Always stamps the reviewer and timestamp, so the review trail cannot be
        forgotten at a call site.
        """
        self.status = status
        self.reviewed_by = actor
        self.reviewed_at = timezone.now()
        if notes:
            self.review_notes = notes
        if save:
            self.save(update_fields=['status', 'reviewed_by', 'reviewed_at', 'review_notes', 'updated_at'])


class ProfessionalStanding(models.Model):
    """
    Credential verification, availability and staged public edits.

    Shared by advocate and firm profiles (marketplace migration 0016). Kept
    apart from `ModeratedProfile` because it answers different questions:
    moderation decides whether a listing is published, while these fields
    record whether its credentials were confirmed, until when, and whether the
    professional is currently taking on work.
    """

    verification_status = models.CharField(
        max_length=20,
        choices=VerificationStatus.choices,
        default=VerificationStatus.UNVERIFIED,
        db_index=True,
    )
    verification_checked_at = models.DateTimeField(null=True, blank=True)
    verification_expires_at = models.DateTimeField(null=True, blank=True, db_index=True)

    accepting_new_clients = models.BooleanField(default=True, db_index=True)
    typical_response_hours = models.PositiveSmallIntegerField(null=True, blank=True)
    offers_pro_bono = models.BooleanField(default=False, db_index=True)

    # Edits to an already-published profile wait here for review instead of
    # going live straight away.
    pending_public_changes = models.JSONField(default=dict, blank=True)
    pending_changes_submitted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        abstract = True

    @property
    def has_current_verification(self):
        return (
            self.verification_status == VerificationStatus.VERIFIED
            and (
                self.verification_expires_at is None
                or self.verification_expires_at > timezone.now()
            )
        )
