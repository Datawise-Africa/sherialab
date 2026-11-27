"""
Django admin for the marketplace.

This is the platform administrator's working surface for taxonomy management and
profile moderation (spec §88–§92). Approval actions are deliberately explicit
admin actions rather than a freely editable status dropdown, so that approving a
profile always records who did it and when.
"""

from django.contrib import admin, messages
from django.utils import timezone

from .onboarding import (
    ApplicationError,
    approve_application,
    approve_roster_request,
    reject_application,
    reject_roster_request,
)

from .models import (
    ApplicantType,
    ApplicationRosterEntry,
    ApplicationStatus,
    Conversation,
    County,
    FirmMember,
    FirmOffice,
    FirmProfile,
    Language,
    LawyerEducation,
    LawyerExperience,
    LawyerProfile,
    FirmRosterMember,
    FirmRosterRequest,
    LegalRequest,
    MarketplaceApplication,
    MarketplaceAuditLog,
    PracticeArea,
    ProfessionalPosition,
    ProfileStatus,
    Review,
    ReviewInvitation,
    ReviewReport,
    ReviewStatus,
    Specialization,
    VerificationDocument,
    VerificationDocumentType,
)


# ---------------------------------------------------------------------------
# Taxonomy
# ---------------------------------------------------------------------------

class SpecializationInline(admin.TabularInline):
    model = Specialization
    extra = 0
    prepopulated_fields = {'slug': ('name',)}


@admin.register(PracticeArea)
class PracticeAreaAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'specialization_count', 'is_active', 'sort_order')
    list_filter = ('is_active',)
    list_editable = ('is_active', 'sort_order')
    search_fields = ('name', 'slug')
    prepopulated_fields = {'slug': ('name',)}
    inlines = [SpecializationInline]

    @admin.display(description='Specializations')
    def specialization_count(self, obj):
        return obj.specializations.count()


@admin.register(Specialization)
class SpecializationAdmin(admin.ModelAdmin):
    list_display = ('name', 'practice_area', 'slug', 'is_active', 'sort_order')
    list_filter = ('is_active', 'practice_area')
    list_editable = ('is_active', 'sort_order')
    search_fields = ('name', 'slug', 'practice_area__name')
    list_select_related = ('practice_area',)


@admin.register(Language)
class LanguageAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'is_active', 'sort_order')
    list_filter = ('is_active',)
    list_editable = ('is_active', 'sort_order')
    search_fields = ('name',)
    prepopulated_fields = {'slug': ('name',)}


@admin.register(County)
class CountyAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'country', 'is_active')
    list_filter = ('is_active', 'country')
    list_editable = ('is_active',)
    search_fields = ('name', 'code')
    prepopulated_fields = {'slug': ('name',)}


@admin.register(ProfessionalPosition)
class ProfessionalPositionAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'is_active', 'sort_order')
    list_filter = ('is_active',)
    list_editable = ('is_active', 'sort_order')
    # Required so LawyerProfileAdmin can autocomplete this field.
    search_fields = ('name', 'slug')
    prepopulated_fields = {'slug': ('name',)}


# ---------------------------------------------------------------------------
# Moderation
# ---------------------------------------------------------------------------

class ModerationAdminMixin:
    """
    Approve / reject / suspend actions shared by lawyer and firm profiles.

    Each action stamps `reviewed_by` and `reviewed_at`, so the moderation trail
    spec §91 asks for is a by-product of using the admin rather than something a
    reviewer has to remember to fill in.
    """

    actions = ['approve_profiles', 'reject_profiles', 'suspend_profiles', 'mark_under_review']

    def _transition(self, request, queryset, status, label):
        updated = queryset.update(
            status=status,
            reviewed_by=request.user,
            reviewed_at=timezone.now(),
        )
        self.message_user(request, f"{updated} profile(s) {label}.")

    @admin.action(description='Approve — publish to the marketplace')
    def approve_profiles(self, request, queryset):
        self._transition(request, queryset, ProfileStatus.APPROVED, 'approved')

    @admin.action(description='Reject')
    def reject_profiles(self, request, queryset):
        self._transition(request, queryset, ProfileStatus.REJECTED, 'rejected')

    @admin.action(description='Suspend — remove from public search')
    def suspend_profiles(self, request, queryset):
        self._transition(request, queryset, ProfileStatus.SUSPENDED, 'suspended')

    @admin.action(description='Move to under review')
    def mark_under_review(self, request, queryset):
        self._transition(request, queryset, ProfileStatus.UNDER_REVIEW, 'moved to under review')


class LawyerExperienceInline(admin.TabularInline):
    model = LawyerExperience
    extra = 0


class LawyerEducationInline(admin.TabularInline):
    model = LawyerEducation
    extra = 0


@admin.register(LawyerProfile)
class LawyerProfileAdmin(ModerationAdminMixin, admin.ModelAdmin):
    list_display = ('public_name', 'user', 'status', 'verified_badge_active', 'county', 'years_of_experience', 'average_rating', 'review_count')
    list_filter = ('status', 'verified_badge_active', 'remote_consultation_available', 'county', 'practice_areas')
    search_fields = ('first_name', 'last_name', 'display_name', 'user__email')
    list_select_related = ('user', 'county')
    autocomplete_fields = ('county', 'position')
    filter_horizontal = ('practice_areas', 'specializations', 'languages')
    readonly_fields = ('id', 'created_at', 'updated_at', 'submitted_at', 'reviewed_at', 'average_rating', 'review_count')
    inlines = [LawyerExperienceInline, LawyerEducationInline]

    fieldsets = (
        ('Account', {'fields': ('id', 'user', 'phone_number')}),
        ('Personal', {'fields': ('first_name', 'middle_name', 'last_name', 'display_name', 'profile_photo')}),
        ('Professional', {'fields': ('professional_title', 'position', 'years_of_experience', 'biography')}),
        ('Practice', {'fields': ('practice_areas', 'specializations', 'languages')}),
        ('Location', {'fields': ('country', 'county', 'city', 'office_area', 'physical_address', 'remote_consultation_available')}),
        ('Moderation', {'fields': ('status', 'verified_badge_active', 'submitted_at', 'reviewed_by', 'reviewed_at', 'review_notes')}),
        ('Reputation', {'fields': ('average_rating', 'review_count')}),
        ('Timestamps', {'fields': ('created_at', 'updated_at')}),
    )


class FirmOfficeInline(admin.TabularInline):
    model = FirmOffice
    extra = 0


class FirmMemberInline(admin.TabularInline):
    model = FirmMember
    extra = 0
    autocomplete_fields = ('user', 'lawyer_profile')
    fk_name = 'firm'


@admin.register(FirmProfile)
class FirmProfileAdmin(ModerationAdminMixin, admin.ModelAdmin):
    list_display = ('name', 'status', 'verified_badge_active', 'number_of_advocates', 'year_established', 'average_rating', 'review_count')
    # No practice-area filter: a firm's areas are derived from its advocates
    # (FirmProfile.practice_areas), so there is no column here to filter on.
    list_filter = ('status', 'verified_badge_active')
    search_fields = ('name', 'trading_name', 'email')
    filter_horizontal = ('specializations', 'languages')
    readonly_fields = (
        'id', 'created_at', 'updated_at', 'submitted_at', 'reviewed_at',
        'average_rating', 'review_count', 'derived_practice_areas',
    )
    inlines = [FirmOfficeInline, FirmMemberInline]

    fieldsets = (
        ('Identity', {'fields': ('id', 'created_by', 'name', 'trading_name', 'logo')}),
        ('Contact', {'fields': ('email', 'phone_number', 'website')}),
        ('About', {'fields': ('about', 'biography', 'year_established', 'number_of_advocates')}),
        ('Practice', {
            'fields': ('derived_practice_areas', 'specializations', 'languages'),
            'description': (
                "Practice areas are read-only here: they are the union of what "
                "the firm's roster and member advocates practise. Edit them on "
                "the advocate."
            ),
        }),
        ('Moderation', {'fields': ('status', 'verified_badge_active', 'submitted_at', 'reviewed_by', 'reviewed_at', 'review_notes')}),
        ('Reputation', {'fields': ('average_rating', 'review_count')}),
        ('Timestamps', {'fields': ('created_at', 'updated_at')}),
    )

    @admin.display(description='Practice areas (from advocates)')
    def derived_practice_areas(self, obj):
        if obj.pk is None:
            return '—'
        return ', '.join(area.name for area in obj.practice_areas) or '—'


@admin.register(FirmMember)
class FirmMemberAdmin(admin.ModelAdmin):
    list_display = ('user', 'firm', 'role', 'is_active', 'joined_at')
    list_filter = ('role', 'is_active')
    search_fields = ('user__email', 'firm__name')
    list_select_related = ('user', 'firm')
    autocomplete_fields = ('firm', 'user', 'lawyer_profile')


# ---------------------------------------------------------------------------
# Legal requests
# ---------------------------------------------------------------------------

@admin.register(LegalRequest)
class LegalRequestAdmin(admin.ModelAdmin):
    """
    Read-only. A request is private correspondence between a client and one
    professional (spec §94); administrators may need to see one to handle a
    report or a dispute, but nothing here should let them edit somebody's
    account of their legal problem, or answer on a professional's behalf.
    """

    list_display = ('title', 'client', 'target_name', 'target_type', 'status', 'practice_area', 'created_at')
    list_filter = ('status', 'practice_area', 'remote_requested', 'created_at')
    search_fields = ('title', 'client__email', 'lawyer__last_name', 'firm__name')
    list_select_related = ('client', 'lawyer', 'firm', 'practice_area')
    date_hierarchy = 'created_at'
    readonly_fields = (
        'id', 'client', 'lawyer', 'firm', 'practice_area', 'specialization',
        'title', 'description', 'county', 'city', 'remote_requested',
        'contact_name', 'contact_phone', 'status', 'responded_at', 'responded_by',
        'response_note', 'payment_required', 'payment_status', 'amount', 'currency',
        'created_at', 'updated_at',
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


# ---------------------------------------------------------------------------
# Reviews
# ---------------------------------------------------------------------------

class ReviewReportInline(admin.TabularInline):
    model = ReviewReport
    extra = 0
    readonly_fields = ('reported_by', 'reason', 'details', 'created_at')


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    """
    Moderation surface for reviews (spec §91).

    The rating and the comment are read-only: an administrator decides whether a
    review stands, never what it says. Taking one down goes through the actions
    below, which stamp the moderator — the same reasoning as profile moderation.
    """

    list_display = ('rating', 'professional_name', 'professional_type', 'client', 'status', 'open_reports', 'created_at')
    list_filter = ('status', 'rating', 'created_at')
    search_fields = ('comment', 'client__email', 'lawyer__last_name', 'firm__name')
    list_select_related = ('client', 'lawyer', 'firm')
    date_hierarchy = 'created_at'
    inlines = [ReviewReportInline]
    actions = ['publish_reviews', 'hide_reviews', 'remove_reviews']
    readonly_fields = (
        'id', 'client', 'lawyer', 'firm', 'legal_request', 'invitation',
        'invited_author_name', 'conversation',
        'rating', 'comment', 'moderated_by', 'moderated_at', 'created_at', 'updated_at',
    )

    @admin.display(description='Open reports')
    def open_reports(self, obj):
        return obj.reports.filter(resolved=False).count()

    def has_add_permission(self, request):
        """Reviews are earned through an engagement, never typed in here."""
        return False

    def _transition(self, request, queryset, status, label):
        # Iterated rather than `.update()`: each save re-derives the professional's
        # rating, which a bulk update would silently skip.
        for review in queryset:
            review.apply_moderation(status=status, actor=request.user)
        self.message_user(request, f"{queryset.count()} review(s) {label}.")

    @admin.action(description='Publish — show on the profile')
    def publish_reviews(self, request, queryset):
        self._transition(request, queryset, ReviewStatus.PUBLISHED, 'published')

    @admin.action(description='Hide — remove from the profile, keep the record')
    def hide_reviews(self, request, queryset):
        self._transition(request, queryset, ReviewStatus.HIDDEN, 'hidden')

    @admin.action(description='Remove — takedown')
    def remove_reviews(self, request, queryset):
        self._transition(request, queryset, ReviewStatus.REMOVED, 'removed')


# ---------------------------------------------------------------------------
# Conversations
# ---------------------------------------------------------------------------

@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    """
    Metadata only — no message inline, and no way to read a thread here.

    Spec §51 restricts conversation contents to participants. An administrator
    may legitimately need to know a conversation exists, when it started and
    whether it is active, in order to handle a dispute or a report; that is not
    the same as a standing licence to read privileged legal correspondence out
    of the admin. Message bodies are reachable only through an explicit database
    query, which is a deliberate act rather than an idle click.
    """

    list_display = ('id', 'client', 'professional_name', 'professional_type', 'status', 'message_count', 'last_message_at')
    list_filter = ('status', 'created_at')
    search_fields = ('client__email', 'lawyer__last_name', 'firm__name', 'legal_request__title')
    list_select_related = ('client', 'lawyer', 'firm', 'legal_request')
    readonly_fields = (
        'id', 'client', 'lawyer', 'firm', 'legal_request',
        'status', 'last_message_at', 'created_at', 'updated_at',
    )

    @admin.display(description='Messages')
    def message_count(self, obj):
        return obj.messages.count()

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


# `Message` is deliberately NOT registered here, and is not even imported.
# Registering it would put the full text of every client's privileged
# correspondence behind an admin search box.


# ---------------------------------------------------------------------------
# Verification
# ---------------------------------------------------------------------------

@admin.register(VerificationDocumentType)
class VerificationDocumentTypeAdmin(admin.ModelAdmin):
    list_display = ('name', 'applies_to', 'is_required', 'is_active', 'sort_order')
    list_filter = ('applies_to', 'is_required', 'is_active')
    list_editable = ('is_required', 'is_active', 'sort_order')
    search_fields = ('name', 'slug')
    prepopulated_fields = {'slug': ('name',)}


@admin.register(VerificationDocument)
class VerificationDocumentAdmin(admin.ModelAdmin):
    """
    Read-mostly: documents arrive through the API, and an administrator who
    could swap the file would undermine the record they are meant to be judging.
    """

    list_display = ('document_type', 'owner_label', 'uploaded_by', 'uploaded_at')
    list_filter = ('document_type', 'uploaded_at')
    search_fields = ('lawyer__last_name', 'firm__name', 'original_filename')
    list_select_related = ('document_type', 'lawyer', 'firm', 'uploaded_by')
    readonly_fields = ('file', 'original_filename', 'uploaded_by', 'uploaded_at')

    def has_add_permission(self, request):
        return False


@admin.register(MarketplaceAuditLog)
class MarketplaceAuditLogAdmin(admin.ModelAdmin):
    """Append-only: the trail is worthless if it can be edited after the fact."""

    list_display = ('created_at', 'action', 'actor', 'lawyer', 'firm', 'previous_status', 'new_status')
    list_filter = ('action', 'created_at')
    search_fields = ('actor__email', 'lawyer__last_name', 'firm__name', 'notes')
    list_select_related = ('actor', 'lawyer', 'firm')
    readonly_fields = (
        'actor', 'action', 'lawyer', 'firm',
        'previous_status', 'new_status', 'notes', 'created_at',
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ReviewInvitation)
class ReviewInvitationAdmin(admin.ModelAdmin):
    """
    Oversight for past-client invitations (spec §65).

    Everything is read-only. An invitation is evidence of who solicited which
    review — editing one after the fact would defeat the reason it is recorded.
    The token is deliberately absent from the list display: it is a bearer
    credential, and an admin list is not the place to leak one.
    """

    list_display = (
        'client_name', 'professional_name', 'professional_type',
        'created_by', 'status', 'expires_at', 'created_at',
    )
    list_filter = ('status', 'created_at')
    search_fields = (
        'client_name', 'email', 'phone',
        'created_by__email', 'lawyer__last_name', 'firm__name',
    )
    list_select_related = ('created_by', 'lawyer', 'firm')
    date_hierarchy = 'created_at'
    readonly_fields = (
        'id', 'lawyer', 'firm', 'created_by', 'client_name', 'email', 'phone',
        'token', 'status', 'expires_at', 'accepted_at', 'created_at',
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


# ---------------------------------------------------------------------------
# Join applications
# ---------------------------------------------------------------------------

class ApplicationRosterInline(admin.TabularInline):
    """The advocates a firm listed. Read-only — this is what was claimed."""

    model = ApplicationRosterEntry
    extra = 0
    can_delete = False
    fields = ['full_name', 'practising_number', 'focus']
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(MarketplaceApplication)
class MarketplaceApplicationAdmin(admin.ModelAdmin):
    """
    The review queue for advocates and firms joining the marketplace.

    Approving is an explicit action, never a status dropdown: approval creates
    a login account, a published profile and the firm's roster, and emails a
    set-password link. A status field the reviewer could simply retype would
    let all of that be skipped silently.
    """

    list_display = [
        'display_name', 'applicant_type', 'credential',
        'contact_email', 'status', 'submitted_at',
    ]
    list_filter = ['status', 'applicant_type', 'submitted_at']
    search_fields = [
        'first_name', 'last_name', 'firm_name',
        'contact_email', 'practising_number', 'kra_pin',
    ]
    date_hierarchy = 'submitted_at'
    inlines = [ApplicationRosterInline]
    actions = ['approve_selected', 'reject_selected']
    filter_horizontal = ['practice_areas']

    # Everything the applicant submitted is a record of what was claimed, so
    # none of it is editable here. Only `review_notes` is the reviewer's own.
    readonly_fields = [
        'id', 'applicant_type', 'contact_email', 'contact_phone',
        'first_name', 'middle_name', 'last_name', 'practising_number',
        'firm_name', 'kra_pin', 'county', 'city',
        'verification_checklist',
        'status', 'submitted_at', 'reviewed_by', 'reviewed_at',
        'created_user', 'lawyer_profile', 'firm_profile',
    ]

    @admin.display(description='To verify on LSK')
    def verification_checklist(self, obj):
        """Every number on this application, plus any that already exist."""
        from django.utils.html import format_html

        from .onboarding import _verification_sheet

        return format_html(
            '<pre style="white-space:pre-wrap;margin:0">{}</pre>',
            _verification_sheet(obj),
        )

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related('roster')

    @admin.display(description='Applicant')
    def display_name(self, obj):
        return obj.display_name

    @admin.display(description='Practising no. / KRA PIN')
    def credential(self, obj):
        return obj.credential or '—'

    @admin.action(description='Approve — create the account and publish the profile')
    def approve_selected(self, request, queryset):
        approved = 0
        for application in queryset:
            try:
                approve_application(application, actor=request.user)
            except ApplicationError as exc:
                self.message_user(
                    request, f"{application.display_name}: {exc}", messages.ERROR
                )
            else:
                approved += 1
        if approved:
            self.message_user(
                request,
                f"Approved {approved} application(s). Each applicant has been "
                f"emailed a link to set their password.",
                messages.SUCCESS,
            )

    @admin.action(description='Reject — requires a reason in Review notes')
    def reject_selected(self, request, queryset):
        rejected = 0
        for application in queryset:
            if not (application.review_notes or '').strip():
                self.message_user(
                    request,
                    f"{application.display_name}: add a reason to 'Review notes' "
                    f"first — the applicant is emailed it.",
                    messages.ERROR,
                )
                continue
            try:
                reject_application(
                    application, actor=request.user, notes=application.review_notes
                )
            except ApplicationError as exc:
                self.message_user(
                    request, f"{application.display_name}: {exc}", messages.ERROR
                )
            else:
                rejected += 1
        if rejected:
            self.message_user(request, f"Rejected {rejected} application(s).",
                              messages.SUCCESS)


@admin.register(FirmRosterMember)
class FirmRosterMemberAdmin(admin.ModelAdmin):
    """
    Advocates a firm vouches for who hold no account.

    Editable here on purpose: this is the "admin adds it for them" path — a
    firm cannot change its own roster after approval.
    """

    list_display = ['full_name', 'practising_number', 'firm', 'focus']
    list_filter = ['firm']
    search_fields = ['full_name', 'practising_number', 'firm__name']
    filter_horizontal = ['practice_areas']
    autocomplete_fields = ['firm']


@admin.register(FirmRosterRequest)
class FirmRosterRequestAdmin(admin.ModelAdmin):
    """
    Firms asking to add an advocate after approval.

    The submitted fields are read-only: this is a record of what a firm
    claimed, and a reviewer who could edit it before approving would be
    approving their own text. The decision is taken with the actions, which go
    through the same service the API uses — so an approval here creates the
    roster member and notifies the firm exactly as it would there.
    """

    list_display = [
        'full_name', 'practising_number', 'firm', 'status', 'requested_at',
    ]
    list_filter = ['status', 'firm']
    search_fields = ['full_name', 'practising_number', 'firm__name']
    date_hierarchy = 'requested_at'
    autocomplete_fields = ['firm']
    actions = ['approve_selected', 'reject_selected']

    readonly_fields = [
        'firm', 'requested_by', 'full_name', 'practising_number', 'focus',
        'status', 'requested_at', 'reviewed_by', 'reviewed_at',
        'created_member', 'conflicts',
    ]
    fields = [
        'firm', 'requested_by', 'full_name', 'practising_number',
        'practice_areas', 'focus', 'conflicts',
        'status', 'review_notes', 'requested_at', 'reviewed_by',
        'reviewed_at', 'created_member',
    ]

    @admin.display(description='Already on the platform')
    def conflicts(self, obj):
        if obj.pk is None:
            return '—'
        return '\n'.join(obj.credential_conflicts()) or 'Nothing found.'

    def has_add_permission(self, request):
        # A request is something a firm makes. An administrator adding an
        # advocate directly does it on the roster itself.
        return False

    @admin.action(description='Approve — add the advocate to the firm')
    def approve_selected(self, request, queryset):
        self._decide(request, queryset, approve_roster_request, 'Approved')

    @admin.action(description='Reject — do not add the advocate')
    def reject_selected(self, request, queryset):
        self._decide(request, queryset, reject_roster_request, 'Rejected')

    def _decide(self, request, queryset, action, verb):
        done = 0
        for roster_request in queryset:
            try:
                action(roster_request, actor=request.user)
            except ApplicationError as exc:
                self.message_user(request, str(exc), level=messages.ERROR)
            else:
                done += 1
        if done:
            self.message_user(request, f"{verb} {done} request(s).")
