"""
Public marketplace discovery (spec §33–§39, Phase 7).

Unauthenticated on purpose. Someone comparing advocates should not hit a login
wall while browsing — spec §8 puts the sign-in prompt at *Contact*, not at
search. Everything served here comes from `.objects.public()`, so only APPROVED
profiles are reachable.
"""

from rest_framework.exceptions import NotFound
from rest_framework.generics import ListAPIView
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.marketplace.models import FirmProfile, LawyerProfile
from apps.marketplace.search import (
    combined_results,
    parse_filters,
    search_firms,
    search_lawyers,
)
from apps.marketplace.serializers.public import (
    PublicFirmCardSerializer,
    PublicFirmProfileSerializer,
    PublicLawyerCardSerializer,
    PublicLawyerProfileSerializer,
)

# Same response envelope the rest of the API uses, with a cap so a hand-edited
# `page_size` cannot ask for the entire table in one request.
class MarketplacePagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 50


class LawyerDirectoryView(ListAPIView):
    """GET /api/marketplace/lawyers/ — approved lawyers only."""

    permission_classes = [AllowAny]
    pagination_class = MarketplacePagination
    serializer_class = PublicLawyerCardSerializer

    def get_queryset(self):
        return search_lawyers(parse_filters(self.request.query_params))


class FirmCollectionView(ListAPIView):
    """
    GET /api/marketplace/firms/ — public directory of approved firms.

    Read-only since firms joined through applications: a firm is created by an
    administrator approving `POST /applications/`, never by an authenticated
    user posting here. Self-registration would bypass review entirely.
    """

    permission_classes = [AllowAny]
    pagination_class = MarketplacePagination
    serializer_class = PublicFirmCardSerializer

    def get_queryset(self):
        return search_firms(parse_filters(self.request.query_params))


class MarketplaceSearchView(APIView):
    """
    GET /api/marketplace/search/

    The "Find Legal Help" endpoint. `type=all|lawyers|firms` (spec §33).
    Combined results carry a `type` discriminator on every row so one list can
    render both card kinds.
    """

    permission_classes = [AllowAny]

    def get(self, request):
        filters = parse_filters(request.query_params)
        requested = request.query_params.get('type', 'all')

        if requested == 'lawyers':
            items = search_lawyers(filters)
        elif requested == 'firms':
            items = search_firms(filters)
        else:
            requested = 'all'
            items = combined_results(filters)

        paginator = MarketplacePagination()
        page = paginator.paginate_queryset(items, request, view=self)

        context = {'request': request}
        results = [
            (
                PublicLawyerCardSerializer(item, context=context)
                if isinstance(item, LawyerProfile)
                else PublicFirmCardSerializer(item, context=context)
            ).data
            for item in page
        ]

        response = paginator.get_paginated_response(results)
        response.data['type'] = requested
        response.data['filters_applied'] = {
            key: value for key, value in filters.items() if value not in (None, '', [])
        }
        return response


class PublicProfileView(APIView):
    """Shared detail behaviour: public profiles only, 404 for anything else."""

    permission_classes = [AllowAny]
    model = None
    serializer_class = None

    def get_queryset(self):
        return self.model.objects.public()

    def get(self, request, profile_id):
        instance = self.get_queryset().filter(pk=profile_id).first()
        if instance is None:
            # A draft, rejected or suspended profile is indistinguishable from
            # one that never existed — a distinct response would let anyone
            # confirm that a given advocate had applied and been turned down.
            raise NotFound("Profile not found.")
        return Response(self.serializer_class(instance, context={'request': request}).data)


class PublicLawyerProfileView(PublicProfileView):
    """GET /api/marketplace/lawyers/<profile_id>/"""

    model = LawyerProfile
    serializer_class = PublicLawyerProfileSerializer

    def get_queryset(self):
        return (
            super().get_queryset()
            .select_related('county', 'position')
            .prefetch_related(
                'practice_areas', 'specializations', 'languages',
                'experiences', 'education', 'firm_memberships__firm',
            )
        )


class PublicFirmProfileView(PublicProfileView):
    """GET /api/marketplace/firms/<profile_id>/"""

    model = FirmProfile
    serializer_class = PublicFirmProfileSerializer

    def get_queryset(self):
        return (
            super().get_queryset()
            .prefetch_related(
                # No 'practice_areas': a firm's are derived from its advocates
                # (FirmProfile.practice_areas), so there is no relation to
                # prefetch.
                'specializations', 'languages',
                'offices__county', 'members__user', 'members__lawyer_profile',
            )
        )
