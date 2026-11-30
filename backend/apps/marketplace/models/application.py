"""
Marketplace join applications — the front door for advocates and firms.

Why this is its own model rather than a draft profile
-----------------------------------------------------
A professional applies *before* they have an account. `LawyerProfile.user` is a
required FK and `FirmMember.user` likewise, so neither can exist until someone
has signed up — which is exactly the step this flow removes. The application
therefore holds the raw submission on its own, and an administrator's approval
is what mints the account and the profile, in one transaction.

Legal professionals who are not advocates may also apply.  Their qualification
and role are verified without implying that they hold a practising certificate
or may provide reserved representation services.

The application is kept after approval. It is the record of what was claimed at
the time, which is what a dispute about a listing is ultimately argued from.
"""

from django.conf import settings
from django.db import models
from shortuuid.django_fields import ShortUUIDField

from .taxonomy import County, PracticeArea


class ApplicantType(models.TextChoices):
    ADVOCATE = 'advocate', 'Advocate'
    LEGAL_PROFESSIONAL = 'legal_professional', 'Legal professional (not an advocate)'
    FIRM = 'firm', 'Law Firm'


class ApplicationStatus(models.TextChoices):
    """
    Lifecycle of a join application.

    Mirrors ProfileStatus deliberately but stays separate: an application is
    settled once and never returns to the queue, whereas a profile can be
    suspended and reinstated for years afterwards. Sharing one vocabulary
    would mean carrying states neither side can reach.
    """

    SUBMITTED = 'submitted', 'Submitted'
    UNDER_REVIEW = 'under_review', 'Under review'
    APPROVED = 'approved', 'Approved'
    REJECTED = 'rejected', 'Rejected'

    @classmethod
    def open_values(cls):
        """Statuses still awaiting an administrator."""
        return [cls.SUBMITTED, cls.UNDER_REVIEW]

    @classmethod
    def decided_values(cls):
        return [cls.APPROVED, cls.REJECTED]


class MarketplaceApplication(models.Model):
    """
    One request to join the marketplace, from someone with no account yet.

    Advocate and firm fields share a table rather than splitting into two
    models: the two forms differ by about four fields, and the admin queue,
    the decision endpoint and the approval email are identical for both. Two
    tables would duplicate all of that to save a handful of nullable columns.
    """

    id = ShortUUIDField(primary_key=True, length=12, editable=False)
    applicant_type = models.CharField(
        max_length=20,
        choices=ApplicantType.choices,
        db_index=True,
    )

    # --- Contact, both types ---
    # This is where the acknowledgement and the decision are sent, and on
    # approval it becomes the account's login email — so it is unique among
    # applications still in the queue (enforced in the serializer, which can
    # tell the applicant why, rather than by a partial index that cannot).
    contact_email = models.EmailField(
        help_text="Where we reply, and the login email created on approval.",
    )
    contact_phone = models.CharField(max_length=32, blank=True)

    # --- Advocate fields (spec: full names + practising number) ---
    first_name = models.CharField(max_length=100, blank=True)
    middle_name = models.CharField(max_length=100, blank=True)
    last_name = models.CharField(max_length=100, blank=True)
    practising_number = models.CharField(
        max_length=64,
        blank=True,
        db_index=True,
        help_text="Law Society of Kenya practising number. The advocate's only checkable credential.",
    )
    qualification_summary = models.CharField(max_length=255, blank=True)
    professional_role = models.CharField(max_length=150, blank=True)
    employer_or_institution = models.CharField(max_length=200, blank=True)

    # --- Firm fields ---
    firm_name = models.CharField(max_length=200, blank=True)
    kra_pin = models.CharField(
        max_length=32,
        blank=True,
        db_index=True,
        help_text="Firm KRA PIN. The firm's equivalent of a practising number.",
    )

    # --- Shared optional detail ---
    practice_areas = models.ManyToManyField(
        PracticeArea,
        related_name='applications',
        blank=True,
        db_table='marketplace_application_practice_areas',
    )
    county = models.ForeignKey(
        County,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='applications',
    )
    city = models.CharField(max_length=120, blank=True)

    # --- Review trail ---
    status = models.CharField(
        max_length=20,
        choices=ApplicationStatus.choices,
        default=ApplicationStatus.SUBMITTED,
        db_index=True,
    )
    # The applicant ticks a box saying they have read the privacy policy. A
    # tick that is not stored proves nothing later, so the moment is recorded
    # with the row it belongs to.
    privacy_accepted_at = models.DateTimeField(null=True, blank=True)
    marketplace_terms_accepted_at = models.DateTimeField(null=True, blank=True)

    submitted_at = models.DateTimeField(auto_now_add=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='+',
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_notes = models.TextField(
        blank=True,
        help_text="Reason shown to the applicant on rejection. Also the internal note.",
    )

    # --- What approval produced. Null until then; the link back to the ---
    # --- created objects is what makes an approval auditable after the fact. ---
    created_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='marketplace_applications',
    )
    lawyer_profile = models.OneToOneField(
        'marketplace.LawyerProfile',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='application',
    )
    firm_profile = models.OneToOneField(
        'marketplace.FirmProfile',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='application',
    )

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'marketplace_applications'
        # Oldest first, same reason as the moderation queue: newest-first lets
        # the earliest applicant wait forever.
        ordering = ['submitted_at']
        indexes = [
            models.Index(fields=['status', 'applicant_type'], name='mp_app_status_type_idx'),
        ]

    def __str__(self):
        return f"{self.get_applicant_type_display()} — {self.display_name}"

    @property
    def is_advocate(self):
        return self.applicant_type == ApplicantType.ADVOCATE

    @property
    def is_legal_professional(self):
        return self.applicant_type == ApplicantType.LEGAL_PROFESSIONAL

    @property
    def is_firm(self):
        return self.applicant_type == ApplicantType.FIRM

    @property
    def full_name(self):
        parts = [self.first_name, self.middle_name, self.last_name]
        return ' '.join(part for part in parts if part).strip()

    @property
    def display_name(self):
        return self.firm_name if self.is_firm else (self.full_name or self.contact_email)

    @property
    def credential(self):
        """The number this application is verified against, whichever type it is."""
        return self.kra_pin if self.is_firm else self.practising_number

    @property
    def is_open(self):
        return self.status in ApplicationStatus.open_values()

    def credential_conflicts(self):
        """
        Credentials on this application that already exist on the platform.

        Surfaced to the reviewer rather than blocking the application, because
        a genuine overlap exists: an advocate may hold their own listing *and*
        appear on their firm's roster. What the reviewer must not do is approve
        a number they have not noticed is a duplicate, so it is reported here
        and left to their judgement.

        Returns a list of human-readable strings, empty when everything is new.
        """
        from .firm import FirmProfile, FirmRosterMember
        from .lawyer import LawyerProfile

        conflicts = []

        if self.is_firm:
            if self.kra_pin and FirmProfile.objects.filter(
                kra_pin__iexact=self.kra_pin
            ).exists():
                conflicts.append(
                    f"KRA PIN {self.kra_pin} is already registered to a firm."
                )
        elif self.practising_number and LawyerProfile.objects.filter(
            practising_number__iexact=self.practising_number
        ).exists():
            conflicts.append(
                f"Practising number {self.practising_number} is already "
                f"registered to an advocate."
            )

        for entry in self.roster.all():
            number = entry.practising_number
            if LawyerProfile.objects.filter(practising_number__iexact=number).exists():
                conflicts.append(
                    f"{entry.full_name} ({number}) is already listed as an "
                    f"individual advocate."
                )
            other_firm = (
                FirmRosterMember.objects
                .filter(practising_number__iexact=number)
                .select_related('firm')
                .first()
            )
            if other_firm:
                conflicts.append(
                    f"{entry.full_name} ({number}) is already on the roster of "
                    f"{other_firm.firm.name}."
                )

        return conflicts


class ApplicationRosterEntry(models.Model):
    """
    One lawyer a firm listed on its application.

    These people have no accounts and may never get one — the firm is vouching
    for them. That is why this is a plain row and not a `FirmMember`, which
    requires a user. On approval each entry is copied to a `FirmRosterMember`
    hanging off the created firm.
    """

    application = models.ForeignKey(
        MarketplaceApplication,
        on_delete=models.CASCADE,
        related_name='roster',
    )
    full_name = models.CharField(max_length=200)
    practising_number = models.CharField(max_length=64)
    practice_areas = models.ManyToManyField(
        PracticeArea,
        related_name='application_roster_entries',
        blank=True,
        db_table='marketplace_application_roster_practice_areas',
    )
    focus = models.CharField(
        max_length=255,
        blank=True,
        help_text="Free-text speciality, for anything the practice-area list does not cover.",
    )

    class Meta:
        db_table = 'marketplace_application_roster'
        ordering = ['full_name']
        verbose_name_plural = 'Application roster entries'
        constraints = [
            # The same advocate twice on one application is a form mistake, not
            # a real roster, and it would produce duplicate firm members.
            models.UniqueConstraint(
                fields=['application', 'practising_number'],
                name='mp_app_roster_unique_number',
            ),
        ]

    def __str__(self):
        return f"{self.full_name} ({self.practising_number})"
