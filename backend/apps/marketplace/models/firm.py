"""
Law firm profiles and membership (spec §23–§32).

A firm is a first-class marketplace entity, not a group of lawyers (spec Rule
18): it is discovered, contacted, reviewed and verified in its own right.
"""

from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.db import models
from shortuuid.django_fields import ShortUUIDField

from apps.marketplace.validators import PUBLIC_IMAGE_VALIDATORS

from .common import ModeratedProfile, ProfessionalStanding
from .enums import FirmMemberRole
from .lawyer import LawyerProfile
from .taxonomy import County, Language, PracticeArea, Specialization

#: How many advocates a firm must have to be a firm.
#:
#: One advocate practising alone is an advocate, and the marketplace already
#: lists advocates in their own right — with their own profile, reviews and
#: verification. Letting a sole practitioner register as a firm would put the
#: same person on the platform twice under two different kinds of listing, and
#: give a client the impression of a practice with people behind it.
MINIMUM_FIRM_ADVOCATES = 2


class FirmProfile(ModeratedProfile, ProfessionalStanding):
    """
    A registered legal practice.

    `created_by` is only the account that opened the firm — day-to-day authority
    comes from `FirmMember.role`, so administration survives that user leaving.
    """

    id = ShortUUIDField(primary_key=True, length=12, editable=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_firms',
        help_text="Account that registered the firm. Not an authority grant on its own.",
    )

    # --- Basic information (spec §24) ---
    name = models.CharField(max_length=200)
    trading_name = models.CharField(max_length=200, blank=True)
    # The firm's counterpart to an advocate's practising number — the one
    # identifier an administrator can check the registration against now that
    # documents are no longer collected. Admin-only after approval.
    kra_pin = models.CharField(
        max_length=32,
        null=True,
        blank=True,
        unique=True,
        help_text="Firm KRA PIN. Set at approval; admin-only thereafter.",
    )
    registration_number = models.CharField(max_length=80, blank=True)
    professional_indemnity_expires_at = models.DateField(null=True, blank=True)
    remote_consultation_available = models.BooleanField(default=False, db_index=True)
    logo = models.ImageField(
        upload_to='marketplace/firms/logos/',
        validators=PUBLIC_IMAGE_VALIDATORS,
        null=True,
        blank=True,
        help_text="Public image — served from MEDIA_ROOT.",
    )
    email = models.EmailField(blank=True)
    phone_number = models.CharField(max_length=32, blank=True)
    website = models.URLField(blank=True)

    # --- Description (spec §25) ---
    tagline = models.CharField(
        max_length=160,
        blank=True,
        help_text=(
            "One-line headline shown under the firm name on the profile and in "
            "search results, e.g. 'Commercial and corporate counsel to East "
            "African business since 1998'."
        ),
    )
    about = models.TextField(blank=True)
    biography = models.TextField(blank=True)
    year_established = models.PositiveSmallIntegerField(null=True, blank=True)
    number_of_advocates = models.PositiveSmallIntegerField(
        default=0,
        help_text="Firm-stated headcount. Independent of how many members hold platform accounts.",
    )

    # --- Taxonomy, shared with lawyers (spec §27, §28, §29) ---
    # A firm has no practice areas of its own — see the `practice_areas`
    # property below. What a firm practises is what its advocates practise.
    specializations = models.ManyToManyField(
        Specialization,
        related_name='firms',
        blank=True,
        db_table='marketplace_firm_specializations',
    )
    languages = models.ManyToManyField(
        Language,
        related_name='firms',
        blank=True,
        db_table='marketplace_firm_languages',
    )

    class Meta:
        db_table = 'marketplace_firm_profiles'
        ordering = ['-average_rating', '-review_count']
        indexes = [
            models.Index(fields=['status'], name='mp_firm_status_idx'),
            # Fuzzy name search (pg_trgm).
            GinIndex(fields=['name'], name='mp_firm_name_trgm', opclasses=['gin_trgm_ops']),
            GinIndex(fields=['trading_name'], name='mp_firm_trade_trgm', opclasses=['gin_trgm_ops']),
        ]

    def __str__(self):
        return self.name

    @property
    def public_name(self):
        return self.trading_name or self.name

    @property
    def primary_office(self):
        # Directory/profile queries prefetch offices and counties. Filtering
        # the related manager would bypass that cache and issue a query per
        # firm card; inspect the prefetched list without touching the DB.
        offices = getattr(self, '_prefetched_objects_cache', {}).get('offices')
        if offices is not None:
            return next((office for office in offices if office.is_primary), None) or (offices[0] if offices else None)
        return self.offices.filter(is_primary=True).first() or self.offices.first()

    @property
    def practice_areas(self):
        """
        What this firm practises — derived from its advocates, never stored.

        A firm used to pick its own practice areas *and* record them again for
        every advocate it listed, which meant the two could disagree and a
        firm's list could outlive the advocate it came from. There is only one
        honest answer to "what does this firm do": whatever the advocates
        attached to it do.

        Both kinds of attachment count — the roster the firm listed on its
        application (people with no accounts) and members who hold their own
        advocate profile — because a client cannot tell the two apart and
        should not have to.

        This is a fresh query per access, so a search page costs one query per
        firm. That is deliberate at MVP scale; the answer when it stops being
        cheap is the denormalised listings table described in
        `search.combined_results`, not a second copy of the truth on the firm.
        """
        return PracticeArea.objects.filter(
            models.Q(firm_roster_members__firm=self)
            | models.Q(
                lawyers__firm_memberships__firm=self,
                lawyers__firm_memberships__is_active=True,
            )
        ).distinct()

    @property
    def advocate_count(self):
        """
        How many advocates the firm actually has.

        Counted by practising number across both kinds of attachment, so an
        advocate who appears on the roster *and* holds a member account counts
        once — otherwise a sole practitioner who signed up would satisfy a
        two-advocate rule on their own.
        """
        numbers = {
            (number or '').strip().lower()
            for number in self.roster.values_list('practising_number', flat=True)
        }
        numbers.discard('')

        # A member whose profile carries no practising number cannot be matched
        # against the roster, so they are counted separately rather than
        # collapsed into one anonymous entry.
        unnumbered = 0
        member_numbers = (
            self.members
            .filter(is_active=True, lawyer_profile__isnull=False)
            .values_list('lawyer_profile__practising_number', flat=True)
        )
        for number in member_numbers:
            cleaned = (number or '').strip().lower()
            if cleaned:
                numbers.add(cleaned)
            else:
                unnumbered += 1

        return len(numbers) + unnumbered

    def submission_errors(self):
        """What still blocks this firm from going to an administrator."""
        errors = []
        if not self.name:
            errors.append("Add the firm's registered name.")
        if not self.about:
            errors.append("Add a description of the firm.")
        if not self.email and not self.phone_number:
            errors.append("Add a firm email address or phone number.")
        if self.advocate_count < MINIMUM_FIRM_ADVOCATES:
            errors.append(
                f"A firm needs at least {MINIMUM_FIRM_ADVOCATES} advocates. "
                f"An advocate practising alone should be listed as an advocate."
            )
        elif not self.practice_areas.exists():
            errors.append(
                "Add practice areas to the firm's advocates — the firm's own "
                "practice areas are taken from them."
            )
        if not self.languages.exists():
            errors.append("Select at least one language the firm works in.")
        if not self.offices.exists():
            errors.append("Add at least one office location.")
        if not self.members.filter(role=FirmMemberRole.FIRM_ADMIN, is_active=True).exists():
            errors.append("The firm must have at least one active administrator.")
        return errors


class FirmOffice(models.Model):
    """
    A firm location (spec §26).

    Separate from FirmProfile so multiple offices are possible without a schema
    change, as the spec requires. The MVP UI collects one and flags it primary.
    """

    firm = models.ForeignKey(
        FirmProfile,
        on_delete=models.CASCADE,
        related_name='offices',
    )
    label = models.CharField(
        max_length=120,
        blank=True,
        help_text="e.g. Head Office, Mombasa Branch.",
    )
    country = models.CharField(max_length=64, default='Kenya')
    county = models.ForeignKey(
        County,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='firm_offices',
    )
    city = models.CharField(max_length=120, blank=True)
    building = models.CharField(max_length=150, blank=True)
    office_area = models.CharField(max_length=150, blank=True)
    physical_address = models.CharField(max_length=255, blank=True)
    is_primary = models.BooleanField(
        default=False,
        help_text="The address shown on search cards and the profile header.",
    )

    class Meta:
        db_table = 'marketplace_firm_offices'
        ordering = ['-is_primary', 'label']
        constraints = [
            # One primary office per firm, enforced in the database so a race
            # between two edits cannot produce two primaries.
            models.UniqueConstraint(
                fields=['firm'],
                condition=models.Q(is_primary=True),
                name='mp_firm_single_primary_office',
            ),
        ]

    def __str__(self):
        return f"{self.firm.name} — {self.label or self.city or 'Office'}"


class FirmRosterMember(models.Model):
    """
    An advocate a firm lists, who has no platform account.

    Distinct from `FirmMember`, which requires a `user` and grants real
    authority over the firm. A roster member is only a published claim — "this
    advocate practises here" — carried over from the firm's application so the
    firm page can show its people without every one of them signing up.

    Promoting one to a real member is a deliberate admin act, not something
    that happens by editing this row.
    """

    firm = models.ForeignKey(
        FirmProfile,
        on_delete=models.CASCADE,
        related_name='roster',
    )
    full_name = models.CharField(max_length=200)
    practising_number = models.CharField(max_length=64)
    practice_areas = models.ManyToManyField(
        PracticeArea,
        related_name='firm_roster_members',
        blank=True,
        db_table='marketplace_firm_roster_practice_areas',
    )
    focus = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'marketplace_firm_roster'
        ordering = ['full_name']
        constraints = [
            models.UniqueConstraint(
                fields=['firm', 'practising_number'],
                name='mp_firm_roster_unique_number',
            ),
        ]

    def __str__(self):
        return f"{self.full_name} ({self.practising_number}) @ {self.firm.name}"


class FirmMember(models.Model):
    """
    A user's membership of a firm (spec §30, §31).

    Membership is what grants firm authority, and only the FIRM_ADMIN role
    carries administration rights — an ordinary advocate at a firm must never
    inherit them (spec §31).
    """

    firm = models.ForeignKey(
        FirmProfile,
        on_delete=models.CASCADE,
        related_name='members',
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='firm_memberships',
    )
    lawyer_profile = models.ForeignKey(
        LawyerProfile,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='firm_memberships',
        help_text="Linked when the member also has an individual lawyer profile.",
    )
    role = models.CharField(
        max_length=20,
        choices=FirmMemberRole.choices,
        default=FirmMemberRole.ADVOCATE,
        db_index=True,
    )
    title = models.CharField(
        max_length=150,
        blank=True,
        help_text="Free-text job title shown on the firm page, e.g. Head of Litigation.",
    )
    is_active = models.BooleanField(default=True, db_index=True)
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='+',
    )
    joined_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'marketplace_firm_members'
        ordering = ['role', 'joined_at']
        constraints = [
            models.UniqueConstraint(
                fields=['firm', 'user'],
                name='mp_firm_member_unique',
            ),
        ]

    def __str__(self):
        return f"{self.user.email} @ {self.firm.name} ({self.get_role_display()})"

    @property
    def is_firm_admin(self):
        return self.is_active and self.role in FirmMemberRole.admin_values()
