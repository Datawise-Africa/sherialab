"""
Public marketplace serializers (spec §36, §38, §39).

These are written as an explicit **allowlist**, not as the owner serializers with
fields excluded. That is deliberate: with an exclude-list, every field added to a
model later becomes public by default, and the mistake is invisible until someone
notices their phone number on a search page. Here, a new field appears publicly
only when somebody types its name into `fields`.

What is public, per spec §95:

    Public   name, professional title, practice areas, location (area level),
             languages, experience, education, reviews, verification badge
    Private  verification documents, internal admin notes, personal contact
             details, anything about a client or a legal request

One asymmetry worth knowing: a **firm's** email, phone, website and street
address are published, a **lawyer's** are not. A firm is a business advertising
for instruction and its address is already public information; an individual
advocate's mobile number is personal data. Lawyers are contacted through the
platform's request flow instead.
"""

from rest_framework import serializers

from apps.marketplace.models import FirmProfile, LawyerProfile

# How many reviews ride along on a profile response. The full list is paginated
# at `<profile>/reviews/`; this is the "recent reviews underneath" of spec §60.
RECENT_REVIEW_COUNT = 5


class RecentReviewsMixin:
    """Shared "latest published reviews" block for both profile kinds."""

    def get_recent_reviews(self, obj):
        from .review import PublicReviewSerializer

        reviews = obj.reviews.published().select_related('legal_request')[:RECENT_REVIEW_COUNT]
        return PublicReviewSerializer(reviews, many=True, context=self.context).data


class TermSerializer(serializers.Serializer):
    """Minimal taxonomy shape for display and click-through filtering."""

    name = serializers.CharField()
    slug = serializers.CharField()


class PublicLawyerCardSerializer(serializers.ModelSerializer):
    """A lawyer's search-result card (spec §36)."""

    name = serializers.CharField(source='public_name', read_only=True)
    practice_areas = TermSerializer(many=True, read_only=True)
    specializations = TermSerializer(many=True, read_only=True)
    location = serializers.SerializerMethodField()
    is_verified = serializers.BooleanField(source='verified_badge_active', read_only=True)
    type = serializers.SerializerMethodField()

    class Meta:
        model = LawyerProfile
        fields = [
            'id', 'type', 'name', 'professional_title', 'tagline',
            'profile_photo',
            'practice_areas', 'specializations', 'location',
            'years_of_experience', 'remote_consultation_available',
            'is_verified', 'average_rating', 'review_count',
        ]

    def get_type(self, obj):
        """Lets a combined result list distinguish the two entity kinds."""
        return 'lawyer'

    def get_location(self, obj):
        """Area-level only — never the street address of an individual."""
        parts = [obj.city, obj.county.name if obj.county else None, obj.country]
        return ', '.join(part for part in parts if part)


class PublicLawyerProfileSerializer(RecentReviewsMixin, PublicLawyerCardSerializer):
    """A lawyer's full public profile (spec §38)."""

    languages = TermSerializer(many=True, read_only=True)
    position = serializers.CharField(source='position.name', read_only=True, default=None)
    experiences = serializers.SerializerMethodField()
    education = serializers.SerializerMethodField()
    firms = serializers.SerializerMethodField()
    recent_reviews = serializers.SerializerMethodField()

    class Meta(PublicLawyerCardSerializer.Meta):
        fields = PublicLawyerCardSerializer.Meta.fields + [
            'biography', 'position', 'languages', 'office_area',
            'experiences', 'education', 'firms', 'recent_reviews',
        ]

    def get_experiences(self, obj):
        return [
            {
                'organization': e.organization,
                'position': e.position,
                'start_date': e.start_date,
                'end_date': e.end_date,
                'is_current': e.is_current,
                'description': e.description,
            }
            for e in obj.experiences.all()
        ]

    def get_education(self, obj):
        return [
            {
                'institution': e.institution,
                'qualification': e.qualification,
                'field_of_study': e.field_of_study,
                'start_year': e.start_year,
                'end_year': e.end_year,
                'description': e.description,
            }
            for e in obj.education.all()
        ]

    def get_firms(self, obj):
        """
        Firms this lawyer belongs to — but only firms that are themselves
        public. Listing a draft or suspended firm here would leak it.
        """
        return [
            {'id': m.firm.id, 'name': m.firm.public_name, 'role': m.get_role_display()}
            for m in obj.firm_memberships.select_related('firm')
            if m.is_active and m.firm.is_public
        ]


class PublicFirmCardSerializer(serializers.ModelSerializer):
    """A firm's search-result card (spec §36)."""

    name = serializers.CharField(source='public_name', read_only=True)
    practice_areas = serializers.SerializerMethodField()
    specializations = TermSerializer(many=True, read_only=True)
    location = serializers.SerializerMethodField()
    is_verified = serializers.BooleanField(source='verified_badge_active', read_only=True)
    type = serializers.SerializerMethodField()

    class Meta:
        model = FirmProfile
        fields = [
            'id', 'type', 'name', 'tagline', 'logo',
            'practice_areas', 'specializations', 'location',
            'number_of_advocates', 'year_established',
            'is_verified', 'average_rating', 'review_count',
        ]

    def get_type(self, obj):
        return 'firm'

    def get_practice_areas(self, obj):
        # Use batched prefetches from `search_firms`, retaining an ORM fallback
        # for direct profile endpoints or callers without prefetches.
        prefetch = getattr(obj, '_prefetched_objects_cache', {})
        if 'roster' not in prefetch or not hasattr(obj, '_public_active_members'):
            return TermSerializer(obj.practice_areas, many=True).data

        terms = {}
        for entry in prefetch['roster']:
            for area in entry.practice_areas.all():
                terms[area.pk] = area
        for member in obj._public_active_members:
            lawyer = member.lawyer_profile
            if lawyer is not None:
                for area in lawyer.practice_areas.all():
                    terms[area.pk] = area
        return TermSerializer(sorted(terms.values(), key=lambda a: a.name), many=True).data

    def get_location(self, obj):
        office = obj.primary_office
        if office is None:
            return ''
        parts = [office.city, office.county.name if office.county else None, office.country]
        return ', '.join(part for part in parts if part)


class PublicFirmProfileSerializer(RecentReviewsMixin, PublicFirmCardSerializer):
    """A firm's full public profile (spec §39)."""

    languages = TermSerializer(many=True, read_only=True)
    offices = serializers.SerializerMethodField()
    team = serializers.SerializerMethodField()
    recent_reviews = serializers.SerializerMethodField()

    class Meta(PublicFirmCardSerializer.Meta):
        fields = PublicFirmCardSerializer.Meta.fields + [
            'about', 'biography', 'email', 'phone_number', 'website',
            'languages', 'offices', 'team', 'recent_reviews',
        ]

    def get_offices(self, obj):
        """Business addresses — public for a firm, unlike an individual's."""
        return [
            {
                'label': o.label,
                'building': o.building,
                'office_area': o.office_area,
                'physical_address': o.physical_address,
                'city': o.city,
                'county': o.county.name if o.county else None,
                'country': o.country,
                'is_primary': o.is_primary,
            }
            for o in obj.offices.select_related('county')
        ]

    def get_team(self, obj):
        """
        Team members (spec §30, §39).

        Names and roles only. A member's email is never published, and a member
        is linked through to their own profile only if that profile is public.
        """
        team = []
        for member in obj.members.filter(is_active=True).select_related('user', 'lawyer_profile'):
            profile = member.lawyer_profile
            is_public = bool(profile and profile.is_public)
            team.append({
                'name': profile.public_name if profile else member.user.get_full_name,
                'role': member.get_role_display(),
                'title': member.title,
                'lawyer_id': profile.id if is_public else None,
                'profile_photo': profile.profile_photo.url if is_public and profile.profile_photo else None,
            })
        return team
