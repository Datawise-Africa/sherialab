"""
Shared choice sets for the marketplace.

Kept in one module so the same lifecycle vocabulary is used by lawyer profiles,
firm profiles and (later) verification records, rather than each model growing
its own near-identical list of strings.
"""

from django.db import models


class ProfileStatus(models.TextChoices):
    """
    Moderation lifecycle for a professional profile (spec §22, §32, §92).

    A profile is only publicly discoverable at APPROVED. Everything else is
    invisible to the public marketplace, which is why `is_public` is derived
    from this single field rather than a separate boolean that could drift.
    """

    DRAFT = 'draft', 'Draft'
    SUBMITTED = 'submitted', 'Submitted'
    UNDER_REVIEW = 'under_review', 'Under Review'
    APPROVED = 'approved', 'Approved'
    REJECTED = 'rejected', 'Rejected'
    SUSPENDED = 'suspended', 'Suspended'

    @classmethod
    def public_values(cls):
        """Statuses that may appear in public search results."""
        return [cls.APPROVED]

    @classmethod
    def editable_values(cls):
        """
        Statuses in which the owner may still edit their profile.

        Locked while SUBMITTED or UNDER_REVIEW so a reviewer is not assessing a
        profile that changes under them, and while SUSPENDED so a suspended
        professional cannot quietly rewrite what was suspended.
        """
        return [cls.DRAFT, cls.REJECTED, cls.APPROVED]

    @classmethod
    def submittable_values(cls):
        """Statuses from which the owner may submit for review."""
        return [cls.DRAFT, cls.REJECTED]


class FirmMemberRole(models.TextChoices):
    """
    A user's role inside a law firm (spec §31).

    Only FIRM_ADMIN carries firm-administration rights; every other role can
    manage its own professional profile and handle assigned work but cannot
    edit the firm or its membership.
    """

    FIRM_ADMIN = 'firm_admin', 'Firm Administrator'
    PARTNER = 'partner', 'Partner'
    SENIOR_ASSOCIATE = 'senior_associate', 'Senior Associate'
    ASSOCIATE = 'associate', 'Associate'
    ADVOCATE = 'advocate', 'Advocate'
    STAFF = 'staff', 'Staff'

    @classmethod
    def admin_values(cls):
        """Roles allowed to administer the firm."""
        return [cls.FIRM_ADMIN]


class RequestStatus(models.TextChoices):
    """
    Lifecycle of a client's legal request (spec §44).

    PENDING is the only state either party can move out of. ACCEPTED is terminal
    for this phase: it is what opens a conversation in Phase 9, and COMPLETED is
    driven later by the reviews phase, which needs a finished engagement to make
    a review eligible.
    """

    PENDING = 'pending', 'Pending'
    ACCEPTED = 'accepted', 'Accepted'
    DECLINED = 'declined', 'Declined'
    CANCELLED = 'cancelled', 'Cancelled'
    COMPLETED = 'completed', 'Completed'
    EXPIRED = 'expired', 'Expired'

    @classmethod
    def open_values(cls):
        """Statuses in which the request is still live for both parties."""
        return [cls.PENDING, cls.ACCEPTED]

    @classmethod
    def actionable_values(cls):
        """Statuses a professional may still accept or decline from."""
        return [cls.PENDING]


class ConversationStatus(models.TextChoices):
    """
    Whether a conversation still accepts messages (spec §49).

    Nothing closes a conversation in this phase — there is no endpoint for it and
    no rule that ends one automatically. CLOSED exists because the send path
    checks it, so the day a "close this matter" action or an archival job arrives
    it has a state to move into rather than needing a migration.
    """

    ACTIVE = 'active', 'Active'
    CLOSED = 'closed', 'Closed'


class ReviewStatus(models.TextChoices):
    """
    Moderation state of a review (spec §58).

    Reviews are created PUBLISHED, not PENDING: pre-moderating every star rating
    needs a human between the client and the profile, which at MVP staffing means
    profiles sit empty for days. The platform moderates afterwards instead —
    professionals report, administrators hide or remove.

    PENDING is kept in the vocabulary so switching to pre-moderation is a change
    to one default rather than a migration and a backfill.
    """

    PENDING = 'pending', 'Awaiting moderation'
    PUBLISHED = 'published', 'Published'
    HIDDEN = 'hidden', 'Hidden'
    REPORTED = 'reported', 'Reported'
    REMOVED = 'removed', 'Removed'

    @classmethod
    def public_values(cls):
        """
        Statuses that appear publicly and count towards a rating.

        REPORTED is included deliberately: a professional must not be able to
        suppress a review simply by objecting to it. It stays up, flagged for an
        administrator, until someone decides otherwise (spec §59).
        """
        return [cls.PUBLISHED, cls.REPORTED]


class ReviewReportReason(models.TextChoices):
    """Why a professional is asking for a review to be looked at (spec §59)."""

    NOT_A_CLIENT = 'not_a_client', 'This person was never a client'
    ABUSIVE = 'abusive', 'Abusive or offensive'
    FALSE_CLAIM = 'false_claim', 'Factually false claim'
    CONFIDENTIAL = 'confidential', 'Discloses confidential information'
    SPAM = 'spam', 'Spam or irrelevant'
    OTHER = 'other', 'Other'


class NotificationKind(models.TextChoices):
    """
    What happened (spec §52).

    The value is stable and is what the frontend keys its icon and grouping
    off, so renaming one is a migration, not a cosmetic change.
    """

    REQUEST_RECEIVED = 'request_received', 'New client request'
    REQUEST_ACCEPTED = 'request_accepted', 'Request accepted'
    REQUEST_DECLINED = 'request_declined', 'Request declined'
    MESSAGE_RECEIVED = 'message_received', 'New message'
    REVIEW_RECEIVED = 'review_received', 'New review'
    PROFILE_APPROVED = 'profile_approved', 'Profile approved'
    PROFILE_REJECTED = 'profile_rejected', 'Profile not approved'
    PROFILE_INFO_REQUESTED = 'profile_info_requested', 'More information needed'
    PROFILE_SUSPENDED = 'profile_suspended', 'Profile suspended'
    BADGE_ACTIVATED = 'badge_activated', 'Verified badge activated'
    ROSTER_ADVOCATE_APPROVED = 'roster_advocate_approved', 'Advocate added to your firm'
    ROSTER_ADVOCATE_REJECTED = 'roster_advocate_rejected', 'Advocate not added'
    CONSULTATION_PROPOSED = 'consultation_proposed', 'Consultation proposed'
    ENGAGEMENT_CONFIRMED = 'engagement_confirmed', 'Engagement confirmed'
    MATTER_COMPLETED = 'matter_completed', 'Matter completed'
    VERIFICATION_EXPIRING = 'verification_expiring', 'Verification expiring'


class ProfessionalKind(models.TextChoices):
    """
    Whether a listed individual is an advocate or another legal professional.

    Only an advocate holds a practising certificate and may offer reserved
    representation services, so the distinction is stored, not inferred.
    """

    ADVOCATE = 'advocate', 'Advocate of the High Court of Kenya'
    LEGAL_PROFESSIONAL = 'legal_professional', 'Legal professional (not an advocate)'


class VerificationStatus(models.TextChoices):
    """
    Outcome of the most recent professional-standing check.

    Separate from `ProfileStatus`: moderation decides whether a listing is
    published, verification records whether its credentials were confirmed and
    for how long that confirmation holds.
    """

    UNVERIFIED = 'unverified', 'Not verified'
    PENDING = 'pending', 'Verification pending'
    VERIFIED = 'verified', 'Verified'
    EXPIRED = 'expired', 'Verification expired'
    FAILED = 'failed', 'Verification unsuccessful'
    SUSPENDED = 'suspended', 'Verification suspended'


class VerificationSubject(models.TextChoices):
    """What a `ProfessionalVerificationCheck` confirmed."""

    ADVOCATE_STATUS = 'advocate_status', 'Advocate practising status'
    LEGAL_QUALIFICATION = 'legal_qualification', 'Legal qualification and role'
    FIRM_STATUS = 'firm_status', 'Law firm status'


class RequestUrgency(models.TextChoices):
    """How soon the client needs help with a legal request."""

    ROUTINE = 'routine', 'No immediate deadline'
    SOON = 'soon', 'Within two weeks'
    URGENT = 'urgent', 'Within 72 hours'
    EMERGENCY = 'emergency', 'Immediate risk or deadline'


class EngagementStage(models.TextChoices):
    """Where an accepted request stands on the way to an engagement."""

    REQUESTED = 'requested', 'Request sent'
    CONFLICT_CHECK = 'conflict_check', 'Conflict check'
    CONSULTATION_PROPOSED = 'consultation_proposed', 'Consultation proposed'
    CONSULTATION_SCHEDULED = 'consultation_scheduled', 'Consultation scheduled'
    CONSULTATION_COMPLETE = 'consultation_complete', 'Consultation completed'
    ENGAGED = 'engaged', 'Engagement confirmed'
    NOT_ENGAGED = 'not_engaged', 'No engagement'
    COMPLETED = 'completed', 'Matter completed'


class InvitationStatus(models.TextChoices):
    """
    Lifecycle of a past-client review invitation (spec §62, §65).

    PENDING is the only state in which a token opens a review form. ACCEPTED is
    terminal and is what makes a token single-use — the alternative, letting one
    link be reused, hands a professional an unlimited supply of reviews from a
    single invitation.

    EXPIRED is derived on read from `expires_at` rather than written by a
    scheduled job; there is no scheduler in this repo, and a status that only
    becomes true when some cron happens to run is worse than one computed when
    it matters.
    """

    PENDING = 'pending', 'Awaiting the client'
    ACCEPTED = 'accepted', 'Review submitted'
    REVOKED = 'revoked', 'Withdrawn by the professional'
    EXPIRED = 'expired', 'Expired'


class PaymentStatus(models.TextChoices):
    """
    Payment state carried by a request (spec §42, §74).

    The MVP is free, so every request is created NOT_REQUIRED and nothing reads
    this yet. It exists from the start because bolting payment columns onto a
    populated requests table later is exactly the rebuild spec §2 forbids.
    """

    NOT_REQUIRED = 'not_required', 'Not required'
    PENDING = 'pending', 'Awaiting payment'
    PAID = 'paid', 'Paid'
    FAILED = 'failed', 'Failed'
    REFUNDED = 'refunded', 'Refunded'
