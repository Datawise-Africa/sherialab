"""
Verification documents and the moderation audit trail (spec §21, §72, §91, §96).

Two deliberate choices here:

* Document *requirements* are a database table, not a hard-coded list. Spec §21
  requires the platform to change what it asks for without a frontend release.
* Documents attach through two nullable FKs (lawyer / firm) with a database
  constraint that exactly one is set. This mirrors the pattern the spec itself
  uses for LegalRequest and Review, and keeps queries plain — no contenttypes
  indirection for what is only ever one of two things.
"""

from django.conf import settings
from django.db import models
from django.utils import timezone

from ..storage import get_private_storage
from ..validators import VERIFICATION_DOCUMENT_VALIDATORS
from .enums import VerificationStatus, VerificationSubject
from .firm import FirmProfile
from .lawyer import LawyerProfile
from .taxonomy import TaxonomyTerm


class VerificationDocumentType(TaxonomyTerm):
    """
    A document the platform asks professionals to supply, e.g. a practising
    certificate. Administrators add, retire and re-scope these at runtime.
    """

    class AppliesTo(models.TextChoices):
        LAWYER = 'lawyer', 'Individual Lawyers'
        FIRM = 'firm', 'Law Firms'
        BOTH = 'both', 'Both'

    applies_to = models.CharField(
        max_length=10,
        choices=AppliesTo.choices,
        default=AppliesTo.BOTH,
        db_index=True,
    )
    is_required = models.BooleanField(
        default=False,
        help_text="Required documents must be present before a profile can be submitted for review.",
    )
    description = models.TextField(blank=True)

    class Meta(TaxonomyTerm.Meta):
        abstract = False
        db_table = 'marketplace_verification_document_types'
        verbose_name = 'Verification document type'

    def applies_to_lawyers(self):
        return self.applies_to in (self.AppliesTo.LAWYER, self.AppliesTo.BOTH)

    def applies_to_firms(self):
        return self.applies_to in (self.AppliesTo.FIRM, self.AppliesTo.BOTH)


class VerificationDocument(models.Model):
    """
    A file submitted to prove a professional's credentials.

    Confidential by construction: the file lives outside MEDIA_ROOT on private
    storage whose `url()` raises, so it can only ever be served by the
    authorisation-checked download view. It must never appear in a public
    profile or search response (spec §95, §96).
    """

    lawyer = models.ForeignKey(
        LawyerProfile,
        on_delete=models.CASCADE,
        related_name='verification_documents',
        null=True,
        blank=True,
    )
    firm = models.ForeignKey(
        FirmProfile,
        on_delete=models.CASCADE,
        related_name='verification_documents',
        null=True,
        blank=True,
    )
    document_type = models.ForeignKey(
        VerificationDocumentType,
        on_delete=models.PROTECT,
        related_name='documents',
    )
    file = models.FileField(
        upload_to='verification/%Y/%m/',
        storage=get_private_storage,
        validators=VERIFICATION_DOCUMENT_VALIDATORS,
        help_text="Stored on private media. Has no public URL by design.",
    )
    original_filename = models.CharField(max_length=255, blank=True)
    notes = models.TextField(blank=True, help_text="Optional note from the professional.")
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='+',
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'marketplace_verification_documents'
        ordering = ['-uploaded_at']
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(lawyer__isnull=False, firm__isnull=True)
                    | models.Q(lawyer__isnull=True, firm__isnull=False)
                ),
                name='mp_document_targets_exactly_one_profile',
            ),
        ]

    def __str__(self):
        return f"{self.document_type.name} — {self.owner_label}"

    @property
    def profile(self):
        return self.lawyer or self.firm

    @property
    def owner_label(self):
        profile = self.profile
        return profile.public_name if profile else 'unattached'

    def is_accessible_by(self, user):
        """
        Who may download this file.

        Deliberately restrictive: the owning lawyer, an administrator of the
        owning firm, or a platform administrator. Nobody else, ever — not other
        firm members, not clients who contacted the professional.
        """
        if not (user and user.is_authenticated):
            return False
        if user.is_superuser:
            return True
        if self.lawyer_id:
            return self.lawyer.user_id == user.id
        if self.firm_id:
            from .firm import FirmMember
            from .enums import FirmMemberRole

            return FirmMember.objects.filter(
                firm_id=self.firm_id,
                user=user,
                is_active=True,
                role__in=FirmMemberRole.admin_values(),
            ).exists()
        return False


class ModerationAction(models.TextChoices):
    SUBMITTED = 'submitted', 'Submitted for review'
    APPROVED = 'approved', 'Approved'
    REJECTED = 'rejected', 'Rejected'
    INFO_REQUESTED = 'info_requested', 'More information requested'
    SUSPENDED = 'suspended', 'Suspended'
    REACTIVATED = 'reactivated', 'Reactivated'


class MarketplaceAuditLog(models.Model):
    """
    Append-only record of moderation decisions (spec §91, §93).

    Kept as its own table rather than only stamping `reviewed_by` on the profile
    so that the *history* survives: a profile approved, later suspended, then
    reinstated should show all three, not just the last one.
    """

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='+',
        help_text="Administrator who performed the action. Null if the account was later deleted.",
    )
    action = models.CharField(max_length=20, choices=ModerationAction.choices, db_index=True)
    lawyer = models.ForeignKey(
        LawyerProfile,
        on_delete=models.SET_NULL,
        related_name='audit_entries',
        null=True,
        blank=True,
    )
    firm = models.ForeignKey(
        FirmProfile,
        on_delete=models.SET_NULL,
        related_name='audit_entries',
        null=True,
        blank=True,
    )
    previous_status = models.CharField(max_length=20, blank=True)
    new_status = models.CharField(max_length=20, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = 'marketplace_audit_log'
        ordering = ['-created_at']
        verbose_name = 'Marketplace audit entry'
        verbose_name_plural = 'Marketplace audit log'

    def __str__(self):
        target = self.lawyer or self.firm
        return f"{self.get_action_display()} — {target} by {self.actor}"


class ProfessionalVerificationCheck(models.Model):
    """
    One dated check of an advocate's or firm's professional standing.

    Kept as history rather than overwritten: the profile's
    `verification_status` / `verification_expires_at` are the current summary,
    and these rows are the evidence for it — which source was consulted, by
    whom, and until when the result holds. Exactly one of lawyer / firm is set,
    the same pattern `VerificationDocument` uses.
    """

    lawyer = models.ForeignKey(
        LawyerProfile,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='verification_checks',
    )
    firm = models.ForeignKey(
        FirmProfile,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='verification_checks',
    )
    subject = models.CharField(max_length=32, choices=VerificationSubject.choices)
    status = models.CharField(max_length=20, choices=VerificationStatus.choices)
    source_name = models.CharField(max_length=160)
    source_url = models.URLField(blank=True)
    source_reference = models.CharField(max_length=160, blank=True)
    practising_year = models.PositiveSmallIntegerField(null=True, blank=True)
    checked_at = models.DateTimeField(default=timezone.now, db_index=True)
    expires_at = models.DateTimeField(null=True, blank=True, db_index=True)
    checked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='+',
    )
    notes = models.TextField(blank=True)

    class Meta:
        db_table = 'marketplace_professional_verification_checks'
        ordering = ['-checked_at', '-id']
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(firm__isnull=True, lawyer__isnull=False)
                    | models.Q(firm__isnull=False, lawyer__isnull=True)
                ),
                name='mp_verification_targets_one_profile',
            ),
        ]
        indexes = [
            models.Index(fields=['lawyer', '-checked_at'], name='mp_verify_lawyer_date_idx'),
            models.Index(fields=['firm', '-checked_at'], name='mp_verify_firm_date_idx'),
        ]

    def __str__(self):
        target = self.lawyer or self.firm
        return f"{self.get_subject_display()} — {self.get_status_display()} ({target})"
