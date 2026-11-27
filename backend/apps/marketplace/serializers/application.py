"""
Serializers for marketplace join applications.

The public create serializer is the one place the two application shapes are
enforced. It is strict about the credential fields — practising number for an
advocate, KRA PIN for a firm — because they are now the only thing verification
rests on, and lenient about everything else: an application that rejects
someone over a missing city is an application that loses a real advocate.
"""

from django.db.models import Q
from django.utils import timezone
from rest_framework import serializers

from apps.authentication.models import User

from ..models import (
    MINIMUM_FIRM_ADVOCATES,
    ApplicantType,
    ApplicationRosterEntry,
    ApplicationStatus,
    County,
    FirmMember,
    FirmMemberRole,
    LawyerProfile,
    MarketplaceApplication,
    PracticeArea,
)


class RosterEntryWriteSerializer(serializers.ModelSerializer):
    """
    One advocate on a firm's application.

    This is the only place practice areas are collected for a firm: the firm
    itself has none of its own, and its listing shows the union of what these
    advocates practise. An entry with no areas would therefore be an advocate
    who contributes nothing to the firm's discoverability, so one is required.
    """

    practice_areas = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=PracticeArea.objects.filter(is_active=True),
        required=False,
    )

    class Meta:
        model = ApplicationRosterEntry
        fields = ['full_name', 'practising_number', 'practice_areas', 'focus']

    def validate_practising_number(self, value):
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError(
                "Every advocate on the roster needs a practising number."
            )
        return cleaned

    def validate(self, attrs):
        # Missing key and empty list are the same mistake to the applicant, so
        # they get one message rather than two different ones.
        if not attrs.get('practice_areas'):
            raise serializers.ValidationError({
                'practice_areas': (
                    "Select at least one practice area for this advocate — the "
                    "firm's practice areas are taken from its advocates."
                )
            })
        return attrs


class RosterEntrySerializer(serializers.ModelSerializer):
    practice_areas = serializers.StringRelatedField(many=True)

    class Meta:
        model = ApplicationRosterEntry
        fields = ['id', 'full_name', 'practising_number', 'practice_areas', 'focus']


class ApplicationCreateSerializer(serializers.ModelSerializer):
    """
    POST /api/marketplace/applications/ — unauthenticated.

    Anyone may apply; nothing is published until an administrator approves, so
    the endpoint is open by design. What it must not allow is a second live
    application for an email or a credential that already has one, which is
    what the duplicate checks below are for.
    """

    roster = RosterEntryWriteSerializer(many=True, required=False)
    practice_areas = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=PracticeArea.objects.filter(is_active=True),
        required=False,
    )
    county = serializers.PrimaryKeyRelatedField(
        queryset=County.objects.filter(is_active=True),
        required=False,
        allow_null=True,
    )

    # A field no human sees and no human fills. Bots submit every input they
    # find, so anything here means the submission was automated.
    website = serializers.CharField(required=False, allow_blank=True, write_only=True)

    accept_privacy = serializers.BooleanField(write_only=True)

    class Meta:
        model = MarketplaceApplication
        fields = [
            'id', 'applicant_type',
            'contact_email', 'contact_phone',
            'first_name', 'middle_name', 'last_name', 'practising_number',
            'firm_name', 'kra_pin',
            'practice_areas', 'county', 'city',
            'roster',
            'website', 'accept_privacy',
        ]
        read_only_fields = ['id']

    def validate_accept_privacy(self, value):
        if not value:
            raise serializers.ValidationError(
                "Confirm you have read the privacy policy to apply."
            )
        return value

    def validate_website(self, value):
        # Deliberately the same generic message a real validation error gets:
        # telling a bot which field caught it just teaches it to skip that one.
        if value:
            raise serializers.ValidationError("This application could not be submitted.")
        return value

    # --- Field-level normalisation ---

    def validate_contact_email(self, value):
        """
        Normalise only.

        A client applying to practise is the normal case — that is a promotion,
        not a collision, and it is how every advocate and firm on the platform
        gets here.

        What must be refused is a *second professional role* on one account: an
        advocate is an advocate every time they sign in, and a firm is a firm.
        That is checked per-type in `_validate_advocate` / `_validate_firm`, so
        the message can name the role the applicant already holds.
        """
        return value.lower().strip()

    def _open_application_exists(self, email, applicant_type):
        """A live application of this type from this address."""
        return MarketplaceApplication.objects.filter(
            contact_email__iexact=email,
            applicant_type=applicant_type,
            status__in=ApplicationStatus.open_values(),
        ).exists()

    def _account_for(self, email):
        return User.objects.filter(email__iexact=email).first()

    def _administers_a_firm(self, account):
        """Whether this account already runs a firm on the marketplace."""
        return FirmMember.objects.filter(
            user=account,
            is_active=True,
            role__in=FirmMemberRole.admin_values(),
        ).exists()

    # --- Shape enforcement ---

    def validate(self, attrs):
        applicant_type = attrs.get('applicant_type')
        if applicant_type == ApplicantType.ADVOCATE:
            self._validate_advocate(attrs)
        elif applicant_type == ApplicantType.FIRM:
            self._validate_firm(attrs)
        return attrs

    def _validate_advocate(self, attrs):
        errors = {}
        email = attrs.get('contact_email') or ''

        # A second professional role is what is refused — not merely holding an
        # account. An existing client applying to practise is expected.
        account = self._account_for(email)
        if account and LawyerProfile.objects.filter(user=account).exists():
            errors['contact_email'] = (
                "An advocate profile already exists for this email. Sign in to "
                "manage it, or apply using a different address."
            )
        elif account and self._administers_a_firm(account):
            # One account, one professional identity. A firm administrator who
            # also practises applies from their own address, so the firm and
            # the advocate remain separate accounts with separate inboxes.
            errors['contact_email'] = (
                "This email administers a firm on the marketplace. A firm "
                "account cannot also hold an advocate profile — apply using "
                "the advocate's own email address."
            )
        elif self._open_application_exists(email, ApplicantType.ADVOCATE):
            errors['contact_email'] = (
                "We already have an advocate application from this email under "
                "review."
            )

        if not (attrs.get('first_name') or '').strip():
            errors['first_name'] = "Enter your first name as registered."
        if not (attrs.get('last_name') or '').strip():
            errors['last_name'] = "Enter your last name as registered."

        number = (attrs.get('practising_number') or '').strip()
        if not number:
            errors['practising_number'] = "Enter your practising number."
        elif self._credential_taken(practising_number__iexact=number):
            errors['practising_number'] = (
                "This practising number is already registered on the marketplace."
            )
        else:
            attrs['practising_number'] = number

        # A firm's fields on an advocate application are a client bug, not a
        # user error — drop them rather than persisting a confused row.
        attrs['firm_name'] = ''
        attrs['kra_pin'] = ''
        attrs.pop('roster', None)

        if errors:
            raise serializers.ValidationError(errors)

    def _validate_firm(self, attrs):
        errors = {}
        email = attrs.get('contact_email') or ''

        # Administering a firm is the role being claimed, so that — not the
        # bare existence of an account — is what blocks a second application.
        account = self._account_for(email)
        if account and self._administers_a_firm(account):
            errors['contact_email'] = (
                "A firm is already registered to this email. Sign in to manage "
                "it, or apply using a different address."
            )
        elif account and LawyerProfile.objects.filter(user=account).exists():
            # The mirror of the advocate rule: a practising advocate's login
            # answers requests addressed to them personally, and a firm's login
            # answers requests addressed to the firm. One account cannot be
            # both without the inbox meaning two different things at once.
            errors['contact_email'] = (
                "This email holds an advocate profile. An advocate account "
                "cannot also administer a firm — register the firm from the "
                "firm's own email address."
            )
        elif self._open_application_exists(email, ApplicantType.FIRM):
            errors['contact_email'] = (
                "We already have a firm application from this email under review."
            )

        if not (attrs.get('firm_name') or '').strip():
            errors['firm_name'] = "Enter the firm's registered name."

        pin = (attrs.get('kra_pin') or '').strip().upper()
        if not pin:
            errors['kra_pin'] = "Enter the firm's KRA PIN."
        elif self._credential_taken(kra_pin__iexact=pin):
            errors['kra_pin'] = "This KRA PIN is already registered on the marketplace."
        else:
            attrs['kra_pin'] = pin

        roster = self.initial_data.get('roster') or []
        if len(roster) < MINIMUM_FIRM_ADVOCATES:
            # A sole practitioner is an advocate, not a firm, and the platform
            # already lists them properly as one. Saying so here — rather than
            # leaving a reviewer to reject it later — points them at the form
            # they actually want.
            errors['roster'] = (
                f"A firm needs at least {MINIMUM_FIRM_ADVOCATES} advocates. "
                f"If you practise on your own, apply as an advocate instead."
            )
        else:
            numbers = [
                (entry.get('practising_number') or '').strip().lower()
                for entry in roster
                if isinstance(entry, dict)
            ]
            if len(set(numbers)) != len(numbers):
                errors['roster'] = "The same practising number appears twice on the roster."

        attrs['first_name'] = attrs['middle_name'] = attrs['last_name'] = ''
        attrs['practising_number'] = ''
        # A firm has no practice areas of its own — they are the union of what
        # its advocates practise, collected per roster entry above. A client
        # still sending the old top-level list is out of date, not wrong, so
        # the value is dropped rather than rejected.
        attrs['practice_areas'] = []

        if errors:
            raise serializers.ValidationError(errors)

    def _credential_taken(self, **lookup):
        """
        True when a live application already claims this credential.

        Only open applications block: a rejected one must not lock an advocate
        out of ever applying again, and an approved one is caught by the unique
        constraint on the profile itself.
        """
        return MarketplaceApplication.objects.filter(
            Q(status__in=ApplicationStatus.open_values()), **lookup
        ).exists()

    def create(self, validated_data):
        roster = validated_data.pop('roster', [])
        practice_areas = validated_data.pop('practice_areas', [])
        validated_data.pop('website', None)
        # The tick is not a column; the moment it happened is.
        validated_data.pop('accept_privacy', None)
        validated_data['privacy_accepted_at'] = timezone.now()

        application = MarketplaceApplication.objects.create(**validated_data)
        application.practice_areas.set(practice_areas)

        for entry in roster:
            areas = entry.pop('practice_areas', [])
            member = ApplicationRosterEntry.objects.create(application=application, **entry)
            member.practice_areas.set(areas)

        return application


class ApplicationStatusSerializer(serializers.ModelSerializer):
    """What the applicant sees back after submitting. No internal notes."""

    applicant_type_display = serializers.CharField(
        source='get_applicant_type_display', read_only=True
    )

    class Meta:
        model = MarketplaceApplication
        fields = [
            'id', 'applicant_type', 'applicant_type_display',
            'display_name', 'contact_email', 'status', 'submitted_at',
        ]
        read_only_fields = fields


class ApplicationQueueSerializer(serializers.ModelSerializer):
    """Admin list row — enough to triage without opening each one."""

    display_name = serializers.CharField(read_only=True)
    credential = serializers.CharField(read_only=True)
    roster_size = serializers.IntegerField(source='roster.count', read_only=True)

    class Meta:
        model = MarketplaceApplication
        fields = [
            'id', 'applicant_type', 'display_name', 'credential',
            'contact_email', 'contact_phone', 'status', 'submitted_at',
            'roster_size',
        ]
        read_only_fields = fields


class ApplicationDetailSerializer(serializers.ModelSerializer):
    """
    Admin detail — everything submitted, plus what approval produced.

    `credential_conflicts` is the reviewer's safety net: the practising numbers
    and KRA PIN on this application that already exist elsewhere on the
    platform. Reported, never enforced — an advocate legitimately may hold
    their own listing and appear on their firm's roster.
    """

    roster = RosterEntrySerializer(many=True, read_only=True)
    credential_conflicts = serializers.SerializerMethodField()
    practice_areas = serializers.StringRelatedField(many=True)
    county = serializers.StringRelatedField()
    reviewed_by_email = serializers.EmailField(source='reviewed_by.email', read_only=True)
    full_name = serializers.CharField(read_only=True)

    class Meta:
        model = MarketplaceApplication
        fields = [
            'id', 'applicant_type', 'status',
            'contact_email', 'contact_phone',
            'first_name', 'middle_name', 'last_name', 'full_name',
            'practising_number', 'firm_name', 'kra_pin',
            'practice_areas', 'county', 'city', 'roster',
            'credential_conflicts',
            'submitted_at', 'reviewed_at', 'reviewed_by_email', 'review_notes',
            'created_user', 'lawyer_profile', 'firm_profile',
        ]
        read_only_fields = fields

    def get_credential_conflicts(self, obj):
        return obj.credential_conflicts()


class ApplicationDecisionSerializer(serializers.Serializer):
    """
    Approve or reject. Mirrors ModerationDecisionSerializer deliberately —
    an administrator should not have to learn two decision payloads.
    """

    action = serializers.ChoiceField(choices=['approve', 'reject'])
    notes = serializers.CharField(required=False, allow_blank=True, default='')

    def validate(self, attrs):
        if attrs['action'] == 'reject' and not attrs.get('notes', '').strip():
            raise serializers.ValidationError({
                'notes': "Explain the decision — the applicant is emailed this text."
            })
        return attrs
