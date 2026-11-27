"""
Lawyer onboarding serializers (spec §10–§22).

Taxonomy relations are addressed by slug rather than numeric id: the frontend
already holds slugs from the taxonomy endpoints, slugs are what search filters
use, and a payload of `["criminal-law"]` is far easier to debug than `[7]`.
"""

from rest_framework import serializers

from apps.marketplace.models import (
    County,
    Language,
    LawyerEducation,
    LawyerExperience,
    LawyerProfile,
    ProfessionalPosition,
    Specialization,
)

from .verification import VerificationDocumentSerializer


class LawyerExperienceSerializer(serializers.ModelSerializer):
    is_current = serializers.BooleanField(read_only=True)

    class Meta:
        model = LawyerExperience
        fields = [
            'id', 'organization', 'position', 'start_date',
            'end_date', 'description', 'is_current',
        ]

    def validate(self, attrs):
        start = attrs.get('start_date', getattr(self.instance, 'start_date', None))
        end = attrs.get('end_date', getattr(self.instance, 'end_date', None))
        if start and end and end < start:
            raise serializers.ValidationError({'end_date': "End date cannot be before the start date."})
        return attrs


class LawyerEducationSerializer(serializers.ModelSerializer):
    class Meta:
        model = LawyerEducation
        fields = [
            'id', 'institution', 'qualification', 'field_of_study',
            'start_year', 'end_year', 'description',
        ]

    def validate(self, attrs):
        start = attrs.get('start_year', getattr(self.instance, 'start_year', None))
        end = attrs.get('end_year', getattr(self.instance, 'end_year', None))
        if start and end and end < start:
            raise serializers.ValidationError({'end_year': "End year cannot be before the start year."})
        return attrs


class LawyerProfileSerializer(serializers.ModelSerializer):
    """
    The advocate's own dashboard view of their profile.

    Read-mostly by design. Identity and credential — the names and the
    practising number — are what an administrator checked at approval, so the
    advocate cannot alter them afterwards; changing them would silently
    invalidate the verification the listing rests on. Practice areas are locked
    for the same reason at a lower stakes: they are what clients search on, and
    the platform vouches for them.

    Everything descriptive (biography, tagline, photo, phone, location,
    availability) stays self-service, so a profile does not go stale waiting on
    an administrator.
    """

    # Locked at approval. Present in the payload so the dashboard can display
    # them, never writable — see the class docstring.
    first_name = serializers.CharField(read_only=True)
    last_name = serializers.CharField(read_only=True)
    middle_name = serializers.CharField(read_only=True)
    practising_number = serializers.CharField(read_only=True)

    practice_areas = serializers.SlugRelatedField(
        slug_field='slug', many=True, read_only=True,
    )
    specializations = serializers.SlugRelatedField(
        slug_field='slug', many=True, required=False,
        queryset=Specialization.objects.filter(is_active=True),
    )
    languages = serializers.SlugRelatedField(
        slug_field='slug', many=True, required=False,
        queryset=Language.objects.filter(is_active=True),
    )
    county = serializers.SlugRelatedField(
        slug_field='slug', required=False, allow_null=True,
        queryset=County.objects.filter(is_active=True),
    )
    position = serializers.SlugRelatedField(
        slug_field='slug', required=False, allow_null=True,
        queryset=ProfessionalPosition.objects.filter(is_active=True),
    )

    experiences = LawyerExperienceSerializer(many=True, read_only=True)
    education = LawyerEducationSerializer(many=True, read_only=True)
    verification_documents = VerificationDocumentSerializer(many=True, read_only=True)

    email = serializers.EmailField(source='user.email', read_only=True)
    full_name = serializers.CharField(read_only=True)
    public_name = serializers.CharField(read_only=True)

    # Progress signals so the wizard can render its own state without guessing.
    is_editable = serializers.BooleanField(read_only=True)
    is_submittable = serializers.BooleanField(read_only=True)
    is_public = serializers.BooleanField(read_only=True)
    submission_errors = serializers.SerializerMethodField()

    class Meta:
        model = LawyerProfile
        fields = [
            'id', 'email', 'status',
            # Personal
            'first_name', 'middle_name', 'last_name', 'display_name',
            'full_name', 'public_name', 'profile_photo', 'phone_number',
            # Credential (admin-set)
            'practising_number',
            # Professional
            'professional_title', 'tagline', 'position', 'years_of_experience',
            'biography',
            # Taxonomy
            'practice_areas', 'specializations', 'languages',
            # Location
            'country', 'county', 'city', 'office_area', 'physical_address',
            'remote_consultation_available',
            # Collections
            'experiences', 'education', 'verification_documents',
            # Reputation
            'average_rating', 'review_count',
            # Progress
            'is_editable', 'is_submittable', 'is_public', 'submission_errors',
            'submitted_at', 'reviewed_at', 'created_at', 'updated_at',
        ]
        read_only_fields = [
            'id', 'status', 'average_rating', 'review_count',
            'submitted_at', 'reviewed_at', 'created_at', 'updated_at',
            # Identity and credential are set by approval and changed only by
            # an administrator. Declared here as well as on the field objects
            # above so a future `fields` edit cannot quietly unlock them.
            'first_name', 'middle_name', 'last_name', 'practising_number',
            'practice_areas',
        ]
        # `review_notes` and `reviewed_by` are absent by design: internal
        # moderation notes are admin-only (spec §95).

    def get_submission_errors(self, obj):
        if obj.pk is None:
            return []
        return obj.submission_errors()

    def validate(self, attrs):
        """
        Specializations must sit under one of the advocate's practice areas.

        Practice areas are no longer writable here, so the comparison is always
        against what is stored — set by the application and maintained by an
        administrator.
        """
        specializations = attrs.get('specializations')
        if specializations is None:
            return attrs

        areas = list(self.instance.practice_areas.all()) if self.instance else []

        area_ids = {area.id for area in areas}
        stray = [s.name for s in specializations if s.practice_area_id not in area_ids]
        if stray:
            raise serializers.ValidationError({
                'specializations': (
                    f"Select the parent practice area first for: {', '.join(sorted(stray))}."
                )
            })
        return attrs
