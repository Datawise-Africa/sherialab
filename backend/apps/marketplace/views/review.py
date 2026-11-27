"""
Review endpoints (spec §53–§60, §91, Phase 10).

Three audiences, and the split between them is the security model:

    public      published reviews on a profile — no auth, no author identity
    client      their own reviews, and what they are eligible to write
    admin       everything, plus hide / remove / restore

The rule doing the most work is that a review's **target is never taken from the
request body**. A client submits the engagement id; the lawyer or firm is read
off that row. There is no payload that points a rating at a professional the
client never dealt with.
"""

from django.db import IntegrityError, transaction
from rest_framework import status
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.marketplace.notifications import notify_review_received
from apps.marketplace.models import (
    FirmProfile,
    LawyerProfile,
    MarketplaceAuditLog,
    Review,
    ReviewReport,
    ReviewStatus,
)
from apps.marketplace.permissions import IsClient, IsMarketplaceAdmin, IsProfessional
from apps.marketplace.serializers import (
    AdminReviewSerializer,
    EligibleEngagementSerializer,
    OwnReviewSerializer,
    PublicReviewSerializer,
    ReviewCreateSerializer,
    ReviewModerationSerializer,
    ReviewReportSerializer,
    ReviewUpdateSerializer,
)

from .public import MarketplacePagination

REVIEW_NOT_FOUND = "Review not found."


class ProfileReviewListView(ListAPIView):
    """
    Published reviews for one professional. Public, and paginated because a
    busy profile's review list is not something to send in one response.
    """

    permission_classes = [AllowAny]
    pagination_class = MarketplacePagination
    serializer_class = PublicReviewSerializer
    model = None
    target_field = None

    def get_profile(self):
        profile = self.model.objects.public().filter(pk=self.kwargs['profile_id']).first()
        if profile is None:
            # Matches the public profile views: a non-public profile is
            # indistinguishable from one that never existed.
            raise NotFound("Profile not found.")
        return profile

    def get_queryset(self):
        return (
            Review.objects
            .filter(**{self.target_field: self.get_profile()})
            .published()
            .select_related('legal_request')
        )

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        profile = self.get_profile()
        # The header of spec §60: "4.8 ★ / 24 Reviews". Sent with the list so a
        # profile page renders the summary without a second call.
        # Stringified to match how DRF renders the same field on cards and
        # profiles. Handing back a raw Decimal here would make `average_rating`
        # a number on one endpoint and a string on every other one.
        response.data['average_rating'] = f"{profile.average_rating:.2f}"
        response.data['review_count'] = profile.review_count
        return response


class LawyerReviewListView(ProfileReviewListView):
    """GET /api/marketplace/lawyers/<profile_id>/reviews/"""

    model = LawyerProfile
    target_field = 'lawyer'


class FirmReviewListView(ProfileReviewListView):
    """GET /api/marketplace/firms/<profile_id>/reviews/"""

    model = FirmProfile
    target_field = 'firm'


class EligibleEngagementListView(ListAPIView):
    """
    GET /api/marketplace/reviews/eligible/

    What this client can review right now (spec §55, §56). Drives the "Review
    available" prompt, and is the same rule submission enforces — so the UI never
    offers a review that POST would then refuse.
    """

    permission_classes = [IsClient]
    pagination_class = None
    serializer_class = EligibleEngagementSerializer

    def get_queryset(self):
        return Review.eligible_requests(self.request.user)


class ReviewListCreateView(ListAPIView):
    """
    GET  /api/marketplace/reviews/  — the client's own reviews
    POST /api/marketplace/reviews/  — leave one

    Clients only, both ways. A review is a client's account of being
    represented: an advocate has none to write, a firm has none to write, and an
    administrator writing one would be the platform reviewing itself.
    """

    permission_classes = [IsClient]
    pagination_class = MarketplacePagination
    serializer_class = OwnReviewSerializer

    def get_queryset(self):
        return (
            Review.objects
            .filter(client=self.request.user)
            .select_related('lawyer', 'firm', 'legal_request')
        )

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        serializer = ReviewCreateSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)

        try:
            review = serializer.save()
        except IntegrityError:
            # The one-review-per-engagement constraint, reached when two
            # submissions race the eligibility check.
            return Response(
                {'detail': "You have already reviewed this engagement."},
                status=status.HTTP_409_CONFLICT,
            )

        notify_review_received(review)

        return Response(
            OwnReviewSerializer(review, context={'request': request}).data,
            status=status.HTTP_201_CREATED,
        )


class ReviewDetailView(APIView):
    """
    GET    /api/marketplace/reviews/<review_id>/
    PATCH  — the author edits their rating or words
    DELETE — the author withdraws it

    Editing is the author's alone. Spec §59 is explicit that a professional may
    never edit or delete a review about them; their recourse is `report/`.
    """

    permission_classes = [IsAuthenticated]

    def get_object(self, request, review_id, *, for_write=False):
        review = (
            Review.objects
            .visible_to(request.user)
            .select_related('lawyer', 'firm', 'legal_request')
            .filter(pk=review_id)
            .first()
        )
        if review is None:
            raise NotFound(REVIEW_NOT_FOUND)
        if for_write and not review.is_authored_by(request.user):
            raise PermissionDenied("Only the client who wrote this review can change it.")
        return review

    def get(self, request, review_id):
        review = self.get_object(request, review_id)
        serializer = (
            OwnReviewSerializer if review.is_authored_by(request.user) else PublicReviewSerializer
        )
        return Response(serializer(review, context={'request': request}).data)

    def patch(self, request, review_id):
        review = self.get_object(request, review_id, for_write=True)

        serializer = ReviewUpdateSerializer(review, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(OwnReviewSerializer(review, context={'request': request}).data)

    def delete(self, request, review_id):
        review = self.get_object(request, review_id, for_write=True)
        review.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ReviewReportView(APIView):
    """
    POST /api/marketplace/reviews/<review_id>/report/

    The professional's only lever (spec §59). It flags the review for an
    administrator — it does **not** take it down. REPORTED is still a public
    status and still counts towards the rating, because a control that let the
    reviewed party mute a rating by objecting to it would be worthless.
    """

    permission_classes = [IsProfessional]

    @transaction.atomic
    def post(self, request, review_id):
        review = Review.objects.filter(pk=review_id).first()
        if review is None or not review.can_be_reported_by(request.user):
            # Also covers "you are not the professional being reviewed": saying
            # so would confirm which reviews exist for which profile.
            raise NotFound(REVIEW_NOT_FOUND)

        serializer = ReviewReportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            serializer.save(review=review, reported_by=request.user)
        except IntegrityError:
            return Response(
                {'detail': "You have already reported this review. It is with our team."},
                status=status.HTTP_409_CONFLICT,
            )

        if review.status == ReviewStatus.PUBLISHED:
            Review.objects.filter(pk=review.pk).update(status=ReviewStatus.REPORTED)

        return Response(
            {'detail': "Thank you. Our team will review this."},
            status=status.HTTP_201_CREATED,
        )


class AdminReviewQueueView(ListAPIView):
    """
    GET /api/marketplace/admin/reviews/

    Spec §91: view, filter, and see what has been reported. Defaults to the
    reported ones, since that is what needs a human.
    """

    permission_classes = [IsAuthenticated, IsMarketplaceAdmin]
    pagination_class = MarketplacePagination
    serializer_class = AdminReviewSerializer

    def get_queryset(self):
        queryset = (
            Review.objects
            .select_related('client', 'lawyer', 'firm')
            .prefetch_related('reports__reported_by')
        )

        requested = self.request.query_params.getlist('status')
        valid = [s for s in requested if s in ReviewStatus.values]
        if valid:
            queryset = queryset.filter(status__in=valid)
        elif self.request.query_params.get('all') != 'true':
            queryset = queryset.filter(status=ReviewStatus.REPORTED)

        rating = self.request.query_params.get('rating')
        if rating and rating.isdigit():
            queryset = queryset.filter(rating=int(rating))

        # Oldest reported first: a complaint that has waited longest is the one
        # most owed an answer.
        return queryset.order_by('created_at')


class AdminReviewDetailView(APIView):
    """
    GET  /api/marketplace/admin/reviews/<review_id>/
    POST — publish / hide / remove (spec §91)

    Every decision writes an audit entry in the same transaction as the status
    change, matching how profile moderation works: an audit trail written at the
    call site is one that eventually gets forgotten at some call site.
    """

    permission_classes = [IsAuthenticated, IsMarketplaceAdmin]

    def get_object(self, review_id):
        review = (
            Review.objects
            .select_related('client', 'lawyer', 'firm')
            .prefetch_related('reports__reported_by')
            .filter(pk=review_id)
            .first()
        )
        if review is None:
            raise NotFound(REVIEW_NOT_FOUND)
        return review

    def get(self, request, review_id):
        review = self.get_object(review_id)
        return Response(AdminReviewSerializer(review, context={'request': request}).data)

    @transaction.atomic
    def post(self, request, review_id):
        review = self.get_object(review_id)

        decision = ReviewModerationSerializer(data=request.data)
        decision.is_valid(raise_exception=True)

        previous = review.status
        review.apply_moderation(
            status=decision.target_status,
            actor=request.user,
            notes=decision.validated_data['notes'],
        )

        if decision.validated_data['resolve_reports']:
            review.reports.filter(resolved=False).update(resolved=True)

        MarketplaceAuditLog.objects.create(
            actor=request.user,
            action=MODERATION_ACTIONS[decision.validated_data['action']],
            previous_status=previous,
            new_status=review.status,
            notes=decision.validated_data['notes'],
            **{review.professional_type: review.professional},
        )

        return Response(AdminReviewSerializer(review, context={'request': request}).data)


# Review decisions reuse the existing moderation vocabulary rather than adding a
# parallel one, so the audit log stays a single readable history per professional.
MODERATION_ACTIONS = {
    'publish': 'reactivated',
    'hide': 'suspended',
    'remove': 'rejected',
}


__all__ = [
    'AdminReviewDetailView',
    'AdminReviewQueueView',
    'EligibleEngagementListView',
    'FirmReviewListView',
    'LawyerReviewListView',
    'ReviewDetailView',
    'ReviewListCreateView',
    'ReviewReportView',
]
