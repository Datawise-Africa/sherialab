"""
Public taxonomy endpoints.

These are the only marketplace endpoints that are intentionally unauthenticated:
they return the platform's own configured vocabularies, contain no user data,
and the marketplace landing page needs them before a visitor signs in.

Pagination is disabled throughout. These lists are small and bounded (47
counties, ~19 practice areas), and the frontend needs the whole set at once to
populate filter dropdowns — paging them would just force the client to loop.
"""

from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny

from apps.marketplace.models import (
    County,
    Language,
    PracticeArea,
    ProfessionalPosition,
    Specialization,
)
from apps.marketplace.serializers import (
    CountySerializer,
    LanguageSerializer,
    PracticeAreaSerializer,
    PracticeAreaWithSpecializationsSerializer,
    ProfessionalPositionSerializer,
    SpecializationSerializer,
)


class TaxonomyListView(ListAPIView):
    """Shared base: public, unpaginated, active terms only."""

    permission_classes = [AllowAny]
    pagination_class = None


class PracticeAreaListView(TaxonomyListView):
    """
    GET /api/marketplace/practice-areas/

    Pass `?include=specializations` to inline each area's specializations, which
    is what the onboarding form and filter panel use.
    """

    def get_serializer_class(self):
        if self._include_specializations():
            return PracticeAreaWithSpecializationsSerializer
        return PracticeAreaSerializer

    def get_queryset(self):
        queryset = PracticeArea.objects.filter(is_active=True)
        if self._include_specializations():
            queryset = queryset.prefetch_related('specializations')
        return queryset

    def _include_specializations(self):
        return self.request.query_params.get('include') == 'specializations'


class SpecializationListView(TaxonomyListView):
    """
    GET /api/marketplace/specializations/

    Filter to one area with `?practice_area=<slug>`.
    """

    serializer_class = SpecializationSerializer

    def get_queryset(self):
        queryset = Specialization.objects.filter(
            is_active=True,
            practice_area__is_active=True,
        ).select_related('practice_area')

        practice_area = self.request.query_params.get('practice_area')
        if practice_area:
            queryset = queryset.filter(practice_area__slug=practice_area)
        return queryset


class LanguageListView(TaxonomyListView):
    """GET /api/marketplace/languages/"""

    serializer_class = LanguageSerializer
    queryset = Language.objects.filter(is_active=True)


class CountyListView(TaxonomyListView):
    """GET /api/marketplace/counties/"""

    serializer_class = CountySerializer
    queryset = County.objects.filter(is_active=True)


class ProfessionalPositionListView(TaxonomyListView):
    """GET /api/marketplace/positions/"""

    serializer_class = ProfessionalPositionSerializer
    queryset = ProfessionalPosition.objects.filter(is_active=True)
