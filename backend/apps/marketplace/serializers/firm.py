"""
Law firm onboarding serializers (spec §23–§32).
"""

from django.contrib.auth import get_user_model
from rest_framework import serializers

from apps.marketplace.models import (
    County,
    FirmMember,
    FirmMemberRole,
    FirmOffice,
    FirmProfile,
    Language,
    LawyerProfile,
    Specialization,
)

from .verification import VerificationDocumentSerializer

User = get_user_model()


class FirmOfficeSerializer(serializers.ModelSerializer):
    county = serializers.SlugRelatedField(
        slug_field='slug', required=False, allow_null=True,
        queryset=County.objects.filter(is_active=True),
    )

    class Meta:
        model = FirmOffice
        fields = [
            'id', 'label', 'country', 'county', 'city',
            'building', 'office_area', 'physical_address', 'is_primary',
        ]


class FirmMemberSerializer(serializers.ModelSerializer):
    """
    A firm's team member.

    `email` is write-only on create: administrators add colleagues by email
    address, which is the only identifier they reliably know. It is not echoed
    back in listings, so a firm page cannot be used to harvest member addresses.
    """

    email = serializers.EmailField(write_only=True, required=False)
    user_email = serializers.EmailField(source='user.email', read_only=True)
    name = serializers.SerializerMethodField()
    lawyer_profile_id = serializers.CharField(source='lawyer_profile.id', read_only=True, default=None)

    class Meta:
        model = FirmMember
        fields = [
            'id', 'email', 'user_email', 'name', 'role', 'title',
            'is_active', 'lawyer_profile_id', 'joined_at',
        ]
        read_only_fields = ['id', 'joined_at']

    def get_name(self, obj):
        if obj.lawyer_profile:
            return obj.lawyer_profile.public_name
        return obj.user.get_full_name

    def validate_email(self, value):
        """
        Members must already hold a Sheria Africa account.

        Creating accounts on someone's behalf would mean a firm could generate
        logins for people who never agreed to join the platform.
        """
        user = User.objects.filter(email__iexact=value).first()
        if user is None:
            raise serializers.ValidationError(
                "No Sheria Africa account uses that email. Ask them to register first."
            )
        self.context['resolved_user'] = user
        return value

    def validate_role(self, value):
        """
        Removing the last administrator would strand the firm with nobody able
        to manage it, so a demotion that would do so is refused.
        """
        if self.instance is None or value in FirmMemberRole.admin_values():
            return value
        if self.instance.role not in FirmMemberRole.admin_values():
            return value

        remaining = FirmMember.objects.filter(
            firm=self.instance.firm,
            role__in=FirmMemberRole.admin_values(),
            is_active=True,
        ).exclude(pk=self.instance.pk).exists()
        if not remaining:
            raise serializers.ValidationError(
                "This is the firm's only administrator. Promote someone else first."
            )
        return value

    def create(self, validated_data):
        validated_data.pop('email', None)
        user = self.context['resolved_user']
        firm = self.context['firm']

        if FirmMember.objects.filter(firm=firm, user=user).exists():
            raise serializers.ValidationError({'email': "That person is already a member of this firm."})

        return FirmMember.objects.create(
            firm=firm,
            user=user,
            invited_by=self.context['request'].user,
            # Link their individual profile if they have one, so the firm page
            # can show their credentials without duplicating them.
            lawyer_profile=LawyerProfile.objects.filter(user=user).first(),
            **validated_data,
        )


class FirmProfileSerializer(serializers.ModelSerializer):
    """
    The firm administrator's dashboard view of their own firm.

    The registered name and the KRA PIN were checked at approval and are
    administrator-maintained thereafter — a firm that could rewrite its own
    registered name or PIN would no longer be the firm that was verified.
    Descriptive fields stay self-service.

    `practice_areas` is read-only for a different reason: it is not the firm's
    to set at all. It is derived from the advocates attached to the firm, so a
    firm changes what it practises by changing who practises there.
    """

    # Locked at approval — see the class docstring.
    name = serializers.CharField(read_only=True)
    kra_pin = serializers.CharField(read_only=True)
    # Derived from the firm's advocates (FirmProfile.practice_areas).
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

    offices = FirmOfficeSerializer(many=True, read_only=True)
    members = serializers.SerializerMethodField()
    roster = serializers.SerializerMethodField()
    verification_documents = VerificationDocumentSerializer(many=True, read_only=True)

    public_name = serializers.CharField(read_only=True)
    is_editable = serializers.BooleanField(read_only=True)
    is_submittable = serializers.BooleanField(read_only=True)
    is_public = serializers.BooleanField(read_only=True)
    submission_errors = serializers.SerializerMethodField()

    class Meta:
        model = FirmProfile
        fields = [
            'id', 'status',
            # Identity
            'name', 'trading_name', 'public_name', 'logo', 'kra_pin',
            # Contact
            'email', 'phone_number', 'website',
            # About
            'tagline', 'about', 'biography', 'year_established',
            'number_of_advocates',
            # Taxonomy
            'practice_areas', 'specializations', 'languages',
            # Collections
            'offices', 'members', 'roster', 'verification_documents',
            # Reputation
            'average_rating', 'review_count',
            # Progress
            'is_editable', 'is_submittable', 'is_public', 'submission_errors',
            'submitted_at', 'reviewed_at', 'created_at', 'updated_at',
        ]
        read_only_fields = [
            'id', 'status', 'average_rating', 'review_count',
            'submitted_at', 'reviewed_at', 'created_at', 'updated_at',
            # Declared here as well as on the field objects above so a future
            # `fields` edit cannot quietly unlock them.
            'name', 'kra_pin', 'practice_areas',
        ]

    def get_roster(self, obj):
        """The advocates the firm listed on its application (no accounts)."""
        return [
            {
                'id': member.id,
                'full_name': member.full_name,
                'practising_number': member.practising_number,
                'practice_areas': [area.name for area in member.practice_areas.all()],
                'focus': member.focus,
            }
            for member in obj.roster.prefetch_related('practice_areas')
        ]

    def get_members(self, obj):
        active = obj.members.filter(is_active=True).select_related('user', 'lawyer_profile')
        return FirmMemberSerializer(active, many=True, context=self.context).data

    def get_submission_errors(self, obj):
        if obj.pk is None:
            return []
        return obj.submission_errors()

    def validate(self, attrs):
        """
        A specialization must sit under something the firm actually practises.

        The firm no longer chooses its practice areas, so the check is against
        the derived set: a firm may only claim a narrow focus if one of its
        advocates works in the broad area it belongs to. The remedy is to add
        the advocate, not to tick another box on the firm.
        """
        specializations = attrs.get('specializations')
        if specializations is None:
            return attrs

        areas = list(self.instance.practice_areas) if self.instance else []
        area_ids = {area.id for area in areas}
        stray = [s.name for s in specializations if s.practice_area_id not in area_ids]
        if stray:
            raise serializers.ValidationError({
                'specializations': (
                    f"No advocate at the firm practises the parent area for: "
                    f"{', '.join(sorted(stray))}. Add an advocate who does first."
                )
            })
        return attrs
