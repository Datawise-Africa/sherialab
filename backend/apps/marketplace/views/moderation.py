"""
Administrator verification queue (spec §88–§92, Phase 6).

Every decision goes through `_decide`, which writes the audit entry in the same
transaction as the status change. That coupling is the point: spec §91 requires
moderation to be auditable, and an audit trail written at the call site is one
that eventually gets forgotten at some call site.
"""

from django.db import transaction
from django.db.models import Count, Q
from rest_framework.exceptions import NotFound
from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.marketplace.notifications import notify_moderation_decision
from apps.marketplace.models import (
    FirmProfile,
    LawyerProfile,
    MarketplaceAuditLog,
    ProfileStatus,
)
from apps.marketplace.permissions import IsMarketplaceAdmin
from apps.marketplace.serializers import (
    FirmModerationSerializer,
    LawyerModerationSerializer,
    ModerationDecisionSerializer,
    QueueEntrySerializer,
)

# What the queue shows when no status filter is supplied: everything awaiting a
# human, and nothing already settled.
PENDING_STATUSES = [ProfileStatus.SUBMITTED, ProfileStatus.UNDER_REVIEW]


class ModerationQueueView(ListAPIView):
    """Shared queue listing for both profile kinds."""

    permission_classes = [IsAuthenticated, IsMarketplaceAdmin]
    serializer_class = QueueEntrySerializer
    model = None

    def get_queryset(self):
        queryset = self.model.objects.prefetch_related('verification_documents')

        requested = self.request.query_params.getlist('status')
        valid = [s for s in requested if s in ProfileStatus.values]
        queryset = queryset.filter(status__in=valid or PENDING_STATUSES)

        search = self.request.query_params.get('search')
        if search:
            queryset = queryset.filter(self.search_filter(search))

        # Oldest submission first — a queue that showed newest first would let
        # the earliest applicants wait indefinitely.
        return queryset.order_by('submitted_at', 'created_at')

    def search_filter(self, term):
        raise NotImplementedError


class LawyerQueueView(ModerationQueueView):
    """GET /api/marketplace/admin/lawyers/"""

    model = LawyerProfile

    def search_filter(self, term):
        return (
            Q(first_name__icontains=term)
            | Q(last_name__icontains=term)
            | Q(display_name__icontains=term)
            | Q(user__email__icontains=term)
        )


class FirmQueueView(ModerationQueueView):
    """GET /api/marketplace/admin/firms/"""

    model = FirmProfile

    def search_filter(self, term):
        return Q(name__icontains=term) | Q(trading_name__icontains=term) | Q(email__icontains=term)


class ModerationDetailView(APIView):
    """
    GET  — the full profile, including everything the owner-facing serializer
           hides (internal notes, reviewer, audit history).
    POST — record a decision.
    """

    permission_classes = [IsAuthenticated, IsMarketplaceAdmin]
    model = None
    serializer_class = None
    audit_field = None

    def get_object(self, profile_id):
        instance = self.model.objects.filter(pk=profile_id).first()
        if instance is None:
            raise NotFound("Profile not found.")
        return instance

    def get(self, request, profile_id):
        instance = self.get_object(profile_id)
        return Response(self.serializer_class(instance, context={'request': request}).data)

    @transaction.atomic
    def post(self, request, profile_id):
        instance = self.get_object(profile_id)

        decision = ModerationDecisionSerializer(data=request.data)
        decision.is_valid(raise_exception=True)

        previous = instance.status
        instance.apply_moderation(
            status=decision.target_status,
            actor=request.user,
            notes=decision.validated_data['notes'],
        )

        MarketplaceAuditLog.objects.create(
            actor=request.user,
            action=decision.validated_data['action'],
            previous_status=previous,
            new_status=instance.status,
            notes=decision.validated_data['notes'],
            **{self.audit_field: instance},
        )

        # The notification this product most needed: until now a rejection and
        # its explanation reached the applicant through nothing at all.
        notify_moderation_decision(
            instance,
            action=decision.validated_data['action'],
            notes=decision.validated_data['notes'],
        )

        return Response(self.serializer_class(instance, context={'request': request}).data)


class LawyerModerationDetailView(ModerationDetailView):
    """GET / POST /api/marketplace/admin/lawyers/<profile_id>/"""

    model = LawyerProfile
    serializer_class = LawyerModerationSerializer
    audit_field = 'lawyer'


class FirmModerationDetailView(ModerationDetailView):
    """GET / POST /api/marketplace/admin/firms/<profile_id>/"""

    model = FirmProfile
    serializer_class = FirmModerationSerializer
    audit_field = 'firm'


class MarketplaceAdminStatsView(APIView):
    """
    GET /api/marketplace/admin/stats/

    The counters behind the admin dashboard (spec §88). Two aggregate queries
    rather than a dozen counts.
    """

    permission_classes = [IsAuthenticated, IsMarketplaceAdmin]

    def get(self, request):
        return Response({
            'lawyers': self._counts(LawyerProfile),
            'firms': self._counts(FirmProfile),
        })

    def _counts(self, model):
        return model.objects.aggregate(
            total=Count('pk'),
            pending=Count('pk', filter=Q(status__in=PENDING_STATUSES)),
            approved=Count('pk', filter=Q(status=ProfileStatus.APPROVED)),
            rejected=Count('pk', filter=Q(status=ProfileStatus.REJECTED)),
            suspended=Count('pk', filter=Q(status=ProfileStatus.SUSPENDED)),
            draft=Count('pk', filter=Q(status=ProfileStatus.DRAFT)),
        )
