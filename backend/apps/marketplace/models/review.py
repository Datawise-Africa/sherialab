"""
Reviews and ratings (spec §53–§60, Phase 10).

The trust layer. Two rules shape everything here:

**A review must be earned.** Spec §54 forbids someone searching up a lawyer and
rating them. Eligibility is an accepted request with a conversation — proof that
an interaction happened *through the platform* — and it is enforced against those
rows, never against a claim in the request body.

**A professional cannot bury a bad review.** Spec §59 gives them exactly one
recourse: report it for moderation. Reporting flags a review, it does not hide
it; REPORTED still counts and still shows. Anything else would make the rating a
negotiation between the platform and the person being rated.

Aggregates on the profile (`average_rating`, `review_count`) are maintained here
rather than computed on read. They have existed since Phase 1 for exactly this
moment, and every search query already sorts and filters on them — recomputing a
mean across a professional's whole review history on every search result row is
not something to discover under load.
"""

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone
from shortuuid.django_fields import ShortUUIDField

from .conversation import Conversation
from .enums import ReviewReportReason, ReviewStatus
from .firm import FirmProfile
from .lawyer import LawyerProfile
from .request import LegalRequest, RequestStatus


class ReviewQuerySet(models.QuerySet):
    def published(self):
        """
        The only queryset that may back a public listing or a rating.

        Public views start here rather than filtering ad hoc, so a forgotten
        clause cannot put a removed review back on a professional's profile.
        """
        return self.filter(status__in=ReviewStatus.public_values())

    def for_professional(self, profile):
        """Reviews of one lawyer or one firm, whichever was passed."""
        field = 'lawyer' if isinstance(profile, LawyerProfile) else 'firm'
        return self.filter(**{field: profile})

    def visible_to(self, user):
        """
        Published reviews, plus the caller's own whatever its state.

        An author who had a review hidden should still see it — silently
        vanishing their own words would look like a bug and hide the fact that
        moderation happened at all.
        """
        queryset = self.published()
        if user and user.is_authenticated:
            return (queryset | self.filter(client=user)).distinct()
        return queryset


class Review(models.Model):
    """
    One client's rating of one professional, tied to the engagement that earned
    it (spec §57).

    `legal_request` is unique: one review per interaction, which is spec §59's
    "no unlimited reviews for one interaction" expressed where it cannot be
    bypassed. A client with two separate matters may review twice, because those
    are two engagements.
    """

    id = ShortUUIDField(primary_key=True, length=12, editable=False)

    # Null for an invited past client, who may have no Sheria account at all
    # (spec §61). Every code path that reads `client` must tolerate that —
    # `author_name` and `is_authored_by` below are where it is handled.
    client = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='marketplace_reviews',
        null=True,
        blank=True,
    )

    # --- Target: exactly one, mirroring LegalRequest and Conversation ---
    lawyer = models.ForeignKey(
        LawyerProfile,
        on_delete=models.CASCADE,
        related_name='reviews',
        null=True,
        blank=True,
    )
    firm = models.ForeignKey(
        FirmProfile,
        on_delete=models.CASCADE,
        related_name='reviews',
        null=True,
        blank=True,
    )

    # --- What earned it (spec §54), or what vouched for it (spec §62) ---
    #
    # Exactly one of these is set, enforced by a constraint below. A review is
    # either earned by an engagement the platform witnessed, or vouched for by
    # an invitation the professional issued — and the two are held apart so a
    # reader can always tell which kind they are looking at.
    legal_request = models.OneToOneField(
        LegalRequest,
        on_delete=models.CASCADE,
        related_name='review',
        null=True,
        blank=True,
        help_text="The accepted request this review is for. One review per interaction.",
    )
    invitation = models.OneToOneField(
        'marketplace.ReviewInvitation',
        on_delete=models.SET_NULL,
        related_name='review',
        null=True,
        blank=True,
        help_text="Set when a past client reviewed through an invitation link "
                  "instead of a platform engagement.",
    )
    invited_author_name = models.CharField(
        max_length=150,
        blank=True,
        help_text="Display name for an invited reviewer, who has no account to "
                  "read a name from. Copied from the invitation at submission.",
    )
    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.SET_NULL,
        related_name='reviews',
        null=True,
        blank=True,
        help_text="Recorded for the moderation trail. Null only if the thread was later removed.",
    )

    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        help_text="1–5 stars (spec §53).",
    )
    comment = models.TextField(blank=True, help_text="Optional written review.")

    status = models.CharField(
        max_length=20,
        choices=ReviewStatus.choices,
        default=ReviewStatus.PUBLISHED,
        db_index=True,
    )

    # --- Moderation trail ---
    moderated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='+',
    )
    moderated_at = models.DateTimeField(null=True, blank=True)
    moderation_notes = models.TextField(
        blank=True,
        help_text="Internal. Never returned by any public endpoint.",
    )

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = ReviewQuerySet.as_manager()

    class Meta:
        db_table = 'marketplace_reviews'
        ordering = ['-created_at']
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(lawyer__isnull=False, firm__isnull=True)
                    | models.Q(lawyer__isnull=True, firm__isnull=False)
                ),
                name='mp_review_targets_exactly_one_professional',
            ),
            models.CheckConstraint(
                condition=models.Q(rating__gte=1, rating__lte=5),
                name='mp_review_rating_in_range',
            ),
            # A review has exactly one provenance. Without this, a row with
            # neither would be a rating nothing accounts for, and a row with
            # both would let an invitation launder itself into an engagement.
            models.CheckConstraint(
                condition=(
                    models.Q(legal_request__isnull=False, invitation__isnull=True)
                    | models.Q(legal_request__isnull=True, invitation__isnull=False)
                ),
                name='mp_review_has_exactly_one_provenance',
            ),
        ]
        indexes = [
            # Both public review lists: one professional, newest first, published.
            models.Index(fields=['lawyer', 'status', '-created_at'], name='mp_review_lawyer_idx'),
            models.Index(fields=['firm', 'status', '-created_at'], name='mp_review_firm_idx'),
        ]

    def __str__(self):
        return (
            f"{self.rating}★ {self.professional_name} "
            f"by {self.client or self.invited_author_name or 'past client'}"
        )

    # --- Target helpers -----------------------------------------------------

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

    @property
    def is_public(self):
        return self.status in ReviewStatus.public_values()

    @property
    def is_invited(self):
        """
        True when this came from a past-client invitation rather than an
        engagement the platform witnessed.

        Public serializers expose this. A reader deciding whether to trust a
        rating is entitled to know which kind it is — an invited review was
        solicited by the person being rated.
        """
        return self.invitation_id is not None

    @property
    def author_display(self):
        """
        How the reviewer is credited, for either provenance.

        Reduced to a first name and last initial: enough to read as a real
        person, not enough to identify someone by their legal problem
        (spec §94).
        """
        if self.is_invited:
            stated = (self.invited_author_name or '').strip()
            # Not "Verified client" — nothing verified this one. The label has
            # to stay honest about where the review came from.
            fallback = 'Past client'
        else:
            stated = (
                (self.legal_request.contact_name or '').strip()
                if self.legal_request_id
                else ''
            )
            fallback = 'Verified client'

        if not stated:
            return fallback
        parts = stated.split()
        if len(parts) == 1:
            return parts[0]
        return f"{parts[0]} {parts[-1][0]}."

    def is_authored_by(self, user):
        """
        Authorship is only meaningful for a review with an account behind it.

        The `client_id is None` guard matters: an invited review has no client,
        and an anonymous request has no user id, so a naive comparison would
        make every invited review appear to belong to every logged-out visitor.
        """
        if self.client_id is None:
            return False
        return self.client_id == getattr(user, 'id', None)

    def can_be_reported_by(self, user):
        """
        The professional being reviewed, and only while the review is public.

        Not the client — reporting your own review is just deleting it slowly —
        and not bystanders, who have no stake in a private engagement.
        """
        if not (user and user.is_authenticated) or not self.is_public:
            return False
        if self.lawyer_id:
            return self.lawyer.user_id == user.id
        if self.firm_id:
            from .enums import FirmMemberRole
            from .firm import FirmMember

            return FirmMember.objects.filter(
                firm_id=self.firm_id,
                user=user,
                is_active=True,
                role__in=FirmMemberRole.admin_values(),
            ).exists()
        return False

    # --- Aggregates ---------------------------------------------------------

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        recalculate_rating(self.professional)

    def delete(self, *args, **kwargs):
        # Captured before the row goes: afterwards `self.professional` would
        # still resolve, but relying on a deleted instance's FK cache to update
        # a rating is the kind of thing that breaks quietly on a queryset delete.
        professional = self.professional
        result = super().delete(*args, **kwargs)
        recalculate_rating(professional)
        return result

    def apply_moderation(self, *, status, actor, notes=''):
        """Record an administrator's decision and re-derive the rating."""
        self.status = status
        self.moderated_by = actor
        self.moderated_at = timezone.now()
        if notes:
            self.moderation_notes = notes
        self.save(update_fields=[
            'status', 'moderated_by', 'moderated_at', 'moderation_notes', 'updated_at',
        ])

    # --- Eligibility (spec §54) ---------------------------------------------

    @staticmethod
    def eligibility_errors(*, client, legal_request):
        """
        Why this client may not review this engagement, if they may not.

        Checked against the request and conversation rows rather than anything
        the caller sends, because "I interacted with them" is precisely the claim
        a fake reviewer would make.
        """
        errors = []

        if legal_request is None:
            errors.append("Choose the engagement you are reviewing.")
            return errors
        if legal_request.client_id != client.id:
            # Same wording as a missing request: confirming that someone else's
            # engagement exists would leak that a given client used a given firm.
            errors.append("Choose the engagement you are reviewing.")
            return errors
        if legal_request.status != RequestStatus.ACCEPTED:
            errors.append("You can review a professional once they have accepted your request.")
        if not Conversation.objects.filter(legal_request=legal_request).exists():
            errors.append("You can review a professional once a conversation has opened.")
        if Review.objects.filter(legal_request=legal_request).exists():
            errors.append("You have already reviewed this engagement.")

        return errors

    @staticmethod
    def eligible_requests(client):
        """
        Engagements this client may review right now.

        Backs the "Review available" prompt of spec §55 and §56, so the dashboard
        never offers a review that submission would then refuse.
        """
        return (
            LegalRequest.objects
            .filter(client=client, status=RequestStatus.ACCEPTED)
            .filter(conversation__isnull=False, review__isnull=True)
            .select_related('lawyer', 'firm', 'practice_area')
        )


class ReviewReport(models.Model):
    """
    A professional asking for a review to be looked at (spec §59).

    Filing one does **not** hide the review. It marks it REPORTED — which is
    still a public status — and puts it in front of an administrator. A control
    that let the reviewed party suppress the rating would make the whole system
    worthless.
    """

    review = models.ForeignKey(
        Review,
        on_delete=models.CASCADE,
        related_name='reports',
    )
    reported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='+',
    )
    reason = models.CharField(max_length=20, choices=ReviewReportReason.choices)
    details = models.TextField(blank=True)
    resolved = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = 'marketplace_review_reports'
        ordering = ['-created_at']
        constraints = [
            # One open report per person per review: a professional cannot push
            # a review up the moderation queue by filing repeatedly.
            models.UniqueConstraint(
                fields=['review', 'reported_by'],
                condition=models.Q(resolved=False),
                name='mp_review_one_open_report_per_reporter',
            ),
        ]

    def __str__(self):
        return f"{self.get_reason_display()} — {self.review_id}"


def recalculate_rating(profile):
    """
    Re-derive a professional's rating from their published reviews.

    Called on every write that could change the set. Uses `update()` rather than
    `save()` so it cannot trip the profile's own save-side effects, and so a
    review write never re-serialises an entire profile row.

    Only published reviews count, which is what makes hiding one take effect
    immediately rather than at some later recompute.
    """
    if profile is None:
        return

    aggregate = (
        Review.objects
        .for_professional(profile)
        .published()
        .aggregate(mean=models.Avg('rating'), total=models.Count('pk'))
    )
    average = round(aggregate['mean'], 2) if aggregate['mean'] is not None else 0
    total = aggregate['total'] or 0

    type(profile).objects.filter(pk=profile.pk).update(
        average_rating=average,
        review_count=total,
    )
    # Keep the in-memory instance honest; callers routinely serialize it next.
    profile.average_rating = average
    profile.review_count = total
