"""
A firm asking to add an advocate to its roster (post-approval).

Why this is a request and not an edit
-------------------------------------
The roster is the list of people a firm says practise there, and it is the
only thing on a firm's page that names individuals. Every name on it was
checked against the Law Society of Kenya roll before the firm went live, which
is what makes the list worth anything to a client reading it.

If a firm could append to that list itself, the checked names and the
unchecked ones would sit side by side with nothing to tell them apart — and
the roster is also what the firm's practice areas are derived from, so an
unchecked entry would silently change what the firm is found under in search.

So a firm asks, an administrator verifies the number the same way they did at
application time, and approval is what puts the advocate on the roster. The
request is kept afterwards as the record of who asked and who agreed.
"""

from django.conf import settings
from django.db import models

from .application import ApplicationStatus
from .firm import FirmProfile, FirmRosterMember
from .taxonomy import PracticeArea


class FirmRosterRequest(models.Model):
    """One advocate a firm wants added to its roster."""

    firm = models.ForeignKey(
        FirmProfile,
        on_delete=models.CASCADE,
        related_name='roster_requests',
    )
    # Who asked, so a disputed roster entry is attributable to a person and
    # not merely to the firm.
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='+',
    )

    full_name = models.CharField(max_length=200)
    practising_number = models.CharField(max_length=64, db_index=True)
    practice_areas = models.ManyToManyField(
        PracticeArea,
        related_name='firm_roster_requests',
        blank=True,
        db_table='marketplace_firm_roster_request_practice_areas',
    )
    focus = models.CharField(max_length=255, blank=True)

    # Same vocabulary as a join application, because it is the same decision:
    # a credential is checked, then someone is listed or they are not.
    status = models.CharField(
        max_length=20,
        choices=ApplicationStatus.choices,
        default=ApplicationStatus.SUBMITTED,
        db_index=True,
    )
    requested_at = models.DateTimeField(auto_now_add=True)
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
        help_text="Reason shown to the firm on rejection. Also the internal note.",
    )

    # What approval produced. The link back is what makes an approval auditable
    # once the advocate is on the roster and the request has scrolled away.
    created_member = models.OneToOneField(
        FirmRosterMember,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='request',
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'marketplace_firm_roster_requests'
        # Oldest first: the same fairness rule as the application queue.
        ordering = ['requested_at']
        constraints = [
            # One live request per advocate per firm. A firm that clicks twice
            # should not put the same person in the queue twice, and a settled
            # request must not block asking again after a rejection.
            models.UniqueConstraint(
                fields=['firm', 'practising_number'],
                condition=models.Q(status__in=['submitted', 'under_review']),
                name='mp_firm_roster_request_one_open',
            ),
        ]
        indexes = [
            models.Index(fields=['status'], name='mp_roster_req_status_idx'),
        ]

    def __str__(self):
        return f"{self.full_name} ({self.practising_number}) → {self.firm.name}"

    @property
    def is_open(self):
        return self.status in ApplicationStatus.open_values()

    def credential_conflicts(self):
        """
        Where this practising number already appears on the platform.

        Reported to the reviewer, never enforced: an advocate may legitimately
        hold their own listing and practise at a firm. What must not happen is
        an administrator approving a duplicate they did not notice — most of
        all a number already on *another* firm's roster, which is the case
        this queue exists to catch.
        """
        from .lawyer import LawyerProfile

        number = self.practising_number
        conflicts = []

        if self.firm.roster.filter(practising_number__iexact=number).exists():
            conflicts.append(
                f"{number} is already on this firm's roster."
            )

        other = (
            FirmRosterMember.objects
            .filter(practising_number__iexact=number)
            .exclude(firm=self.firm)
            .select_related('firm')
            .first()
        )
        if other:
            conflicts.append(
                f"{number} is already on the roster of {other.firm.name}."
            )

        if LawyerProfile.objects.filter(practising_number__iexact=number).exists():
            conflicts.append(
                f"{number} is registered to an advocate with their own listing."
            )

        return conflicts
