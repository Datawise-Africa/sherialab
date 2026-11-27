"""
Read-only serializers for the marketplace taxonomy.

The frontend renders every practice-area, specialization, language and county
control from these endpoints — nothing in this list may be duplicated as a
hard-coded array in a component (spec Rule 7/8).
"""

from rest_framework import serializers

from apps.marketplace.models import (
    County,
    Language,
    PracticeArea,
    ProfessionalPosition,
    Specialization,
)


class SpecializationSerializer(serializers.ModelSerializer):
    practice_area = serializers.SlugRelatedField(slug_field='slug', read_only=True)

    class Meta:
        model = Specialization
        fields = ['id', 'name', 'slug', 'description', 'practice_area']


class NestedSpecializationSerializer(serializers.ModelSerializer):
    """Used inside a practice area, where the parent slug would be redundant."""

    class Meta:
        model = Specialization
        fields = ['id', 'name', 'slug', 'description']


class PracticeAreaSerializer(serializers.ModelSerializer):
    class Meta:
        model = PracticeArea
        fields = ['id', 'name', 'slug', 'description']


class PracticeAreaWithSpecializationsSerializer(PracticeAreaSerializer):
    """
    A practice area with its specializations inlined.

    Lets the onboarding form and the search filter panel populate two dependent
    dropdowns from a single request instead of one call per area.
    """

    specializations = serializers.SerializerMethodField()

    class Meta(PracticeAreaSerializer.Meta):
        fields = PracticeAreaSerializer.Meta.fields + ['specializations']

    def get_specializations(self, obj):
        # Active-only, and read off the prefetched cache the view sets up.
        active = [s for s in obj.specializations.all() if s.is_active]
        return NestedSpecializationSerializer(active, many=True).data


class LanguageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Language
        fields = ['id', 'name', 'slug']


class CountySerializer(serializers.ModelSerializer):
    class Meta:
        model = County
        fields = ['id', 'name', 'slug', 'code', 'country']


class ProfessionalPositionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProfessionalPosition
        fields = ['id', 'name', 'slug']
