"""
Individual lawyer / advocate profiles (spec §10–§22).

Account credentials are NOT duplicated here (spec §11) — email, password and
email-verification all stay on `authentication.User`. This model holds only what
is specific to practising as a lawyer on the marketplace.
"""

from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.db import models
from shortuuid.django_fields import ShortUUIDField

from apps.marketplace.validators import PUBLIC_IMAGE_VALIDATORS

from .common import ModeratedProfile, ProfessionalStanding
from .enums import ProfessionalKind
from .taxonomy import County, Language, PracticeArea, ProfessionalPosition, Specialization


class LawyerProfile(ModeratedProfile, ProfessionalStanding):
    """
    A single advocate's public professional identity.

    One per user. A lawyer may additionally belong to a firm through
    `FirmMember`, but the profile itself is theirs, not the firm's — so leaving
    a firm never destroys their marketplace presence.
    """

    # Short ids keep public profile URLs tidy and match the User convention.
    id = ShortUUIDField(primary_key=True, length=12, editable=False)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='lawyer_profile',
    )

    # --- Personal information (spec §12) ---
    first_name = models.CharField(max_length=100)
    middle_name = models.CharField(max_length=100, blank=True)
    last_name = models.CharField(max_length=100)
    display_name = models.CharField(
        max_length=200,
        blank=True,
        help_text="Name shown publicly. Falls back to the full name when empty.",
    )
    profile_photo = models.ImageField(
        upload_to='marketplace/lawyers/photos/',
        validators=PUBLIC_IMAGE_VALIDATORS,
        null=True,
        blank=True,
        help_text="Public image — served from MEDIA_ROOT.",
    )
    phone_number = models.CharField(
        max_length=32,
        blank=True,
        help_text="Contact phone. Not published unless the lawyer opts in.",
    )

    # --- Credential ---
    # Since verification documents were dropped from onboarding, this number is
    # the only thing an administrator can actually check an advocate against.
    # It is therefore unique and never self-editable (see the serializer):
    # an advocate who could change it after approval would be unverified again
    # without anyone being told.
    practising_number = models.CharField(
        max_length=64,
        null=True,
        blank=True,
        unique=True,
        help_text="Law Society of Kenya practising number. Set at approval; admin-only thereafter.",
    )
    professional_kind = models.CharField(
        max_length=24,
        choices=ProfessionalKind.choices,
        default=ProfessionalKind.ADVOCATE,
        db_index=True,
    )
    admission_number = models.CharField(max_length=64, blank=True)
    practising_year = models.PositiveSmallIntegerField(null=True, blank=True)
    # For legal professionals who are not advocates: what they are qualified
    # in and where they work, verified instead of a practising number.
    qualification_summary = models.CharField(max_length=255, blank=True)
    employer_or_institution = models.CharField(max_length=200, blank=True)

    # --- Professional information (spec §13) ---
    professional_title = models.CharField(max_length=150, blank=True)
    tagline = models.CharField(
        max_length=160,
        blank=True,
        help_text=(
            "One-line headline shown under the name on the profile and in "
            "search results, e.g. 'Employment lawyer helping Kenyan workers "
            "enforce their rights'. Distinct from professional_title, which is "
            "the formal designation."
        ),
    )
    position = models.ForeignKey(
        ProfessionalPosition,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='lawyers',
    )
    years_of_experience = models.PositiveSmallIntegerField(default=0)
    biography = models.TextField(blank=True)

    # --- Taxonomy (spec §14, §15, §18) ---
    # Plain M2M with explicit table names: the join carries no extra data, and
    # naming the tables matches the schema laid out in spec §80.
    practice_areas = models.ManyToManyField(
        PracticeArea,
        related_name='lawyers',
        blank=True,
        db_table='marketplace_lawyer_practice_areas',
    )
    specializations = models.ManyToManyField(
        Specialization,
        related_name='lawyers',
        blank=True,
        db_table='marketplace_lawyer_specializations',
    )
    languages = models.ManyToManyField(
        Language,
        related_name='lawyers',
        blank=True,
        db_table='marketplace_lawyer_languages',
    )

    # --- Location (spec §16) ---
    country = models.CharField(max_length=64, default='Kenya')
    county = models.ForeignKey(
        County,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='lawyers',
    )
    city = models.CharField(max_length=120, blank=True)
    office_area = models.CharField(max_length=150, blank=True)
    physical_address = models.CharField(max_length=255, blank=True)

    # --- Availability (spec §17) ---
    remote_consultation_available = models.BooleanField(
        default=False,
        db_index=True,
        help_text="Central to remote legal access, so it is a first-class search filter.",
    )
    service_modes = models.JSONField(default=list, blank=True)

    class Meta:
        db_table = 'marketplace_lawyer_profiles'
        ordering = ['-average_rating', '-review_count']
        indexes = [
            # Public listings always filter on status and usually on location.
            models.Index(fields=['status', 'county'], name='mp_lawyer_status_county_idx'),
            # Fuzzy name search (pg_trgm).
            GinIndex(fields=['display_name'], name='mp_lawyer_name_trgm', opclasses=['gin_trgm_ops']),
        ]

    def __str__(self):
        return self.public_name

    @property
    def full_name(self):
        parts = [self.first_name, self.middle_name, self.last_name]
        return ' '.join(part for part in parts if part).strip()

    @property
    def public_name(self):
        return self.display_name or self.full_name or self.user.email

    def submission_errors(self):
        """
        What still blocks this profile from going to an administrator.

        Kept to what a reviewer genuinely cannot work without. Experience and
        education are not required — a newly admitted advocate has little of
        either, and demanding it would push them to invent some.
        """
        errors = []
        if not self.first_name or not self.last_name:
            errors.append("Add your first and last name.")
        if not self.biography:
            errors.append("Add a professional biography.")
        if not self.practice_areas.exists():
            errors.append("Select at least one practice area.")
        if not self.languages.exists():
            errors.append("Select at least one language you practise in.")
        if not self.county and not self.remote_consultation_available:
            errors.append("Select a county, or mark yourself available for remote consultation.")
        return errors


class LawyerExperience(models.Model):
    """One role in a lawyer's employment history (spec §19)."""

    lawyer = models.ForeignKey(
        LawyerProfile,
        on_delete=models.CASCADE,
        related_name='experiences',
    )
    organization = models.CharField(max_length=200)
    position = models.CharField(max_length=150)
    start_date = models.DateField()
    end_date = models.DateField(
        null=True,
        blank=True,
        help_text="Empty means this is the lawyer's current role.",
    )
    description = models.TextField(blank=True)

    class Meta:
        db_table = 'marketplace_lawyer_experience'
        verbose_name_plural = 'Lawyer experience'
        # Current roles (no end date) first, then most recent.
        ordering = [models.F('end_date').desc(nulls_first=True), '-start_date']

    def __str__(self):
        return f"{self.position} at {self.organization}"

    @property
    def is_current(self):
        return self.end_date is None


class LawyerEducation(models.Model):
    """One qualification in a lawyer's education history (spec §20)."""

    lawyer = models.ForeignKey(
        LawyerProfile,
        on_delete=models.CASCADE,
        related_name='education',
    )
    institution = models.CharField(max_length=200)
    qualification = models.CharField(max_length=150)
    field_of_study = models.CharField(max_length=150, blank=True)
    start_year = models.PositiveSmallIntegerField(null=True, blank=True)
    end_year = models.PositiveSmallIntegerField(null=True, blank=True)
    description = models.TextField(blank=True)

    class Meta:
        db_table = 'marketplace_lawyer_education'
        verbose_name_plural = 'Lawyer education'
        ordering = [models.F('end_year').desc(nulls_first=True), '-start_year']

    def __str__(self):
        return f"{self.qualification}, {self.institution}"
