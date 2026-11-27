"""
Marketplace URLs, mounted at /api/marketplace/ (spec §83).

Grouped by audience: public reference data, public discovery, lawyer
self-service, firm self-service, client legal requests, private files, then
administrator moderation. Conversations and reviews arrive in the following
phases.

The frontend contract for these routes is documented in
my_docs/MARKETPLACE_API.md.
"""

from django.urls import path

from . import views

app_name = 'marketplace'

urlpatterns = [
    # --- Public reference data (spec §14–§18, §27–§29) ---
    path('practice-areas/', views.PracticeAreaListView.as_view(), name='practice_area_list'),
    path('specializations/', views.SpecializationListView.as_view(), name='specialization_list'),
    path('languages/', views.LanguageListView.as_view(), name='language_list'),
    path('counties/', views.CountyListView.as_view(), name='county_list'),
    path('positions/', views.ProfessionalPositionListView.as_view(), name='position_list'),

    # --- Join applications (advocates and firms, no account required) ---
    # `applications/activate/` must precede `applications/<application_id>/`,
    # or "activate" resolves as an application id.
    path('applications/', views.ApplicationCreateView.as_view(), name='application_create'),
    path('applications/activate/', views.ApplicationActivateView.as_view(), name='application_activate'),
    path('applications/<str:application_id>/', views.ApplicationStatusView.as_view(), name='application_status'),

    # --- Public discovery (spec §33–§39) ---
    # Unauthenticated: browsing is open, sign-in is prompted at Contact.
    path('search/', views.MarketplaceSearchView.as_view(), name='search'),

    # --- Lawyer onboarding (spec §10–§22) ---
    # NOTE: every literal `lawyers/me/...` route must precede the
    # `lawyers/<profile_id>/` catch-all below, or "me" resolves as an id.
    path('lawyers/me/', views.LawyerProfileMeView.as_view(), name='lawyer_me'),

    # Public lawyer directory and profiles — after all `lawyers/me/` routes.
    path('lawyers/', views.LawyerDirectoryView.as_view(), name='lawyer_directory'),
    path('lawyers/<str:profile_id>/reviews/', views.LawyerReviewListView.as_view(), name='lawyer_reviews'),
    path('lawyers/<str:profile_id>/', views.PublicLawyerProfileView.as_view(), name='lawyer_public_profile'),

    # --- Firm onboarding and membership (spec §23–§32) ---
    # `firms/mine/` and the `firms/<firm_id>/…` management routes come first;
    # `firms/<profile_id>/` at the end would otherwise swallow "mine".
    path('firms/mine/', views.MyFirmsView.as_view(), name='firm_mine'),
    path('firms/<str:firm_id>/manage/', views.FirmManageView.as_view(), name='firm_manage'),
    path('firms/<str:firm_id>/offices/', views.FirmOfficeListCreateView.as_view(), name='firm_office_list'),
    path('firms/<str:firm_id>/offices/<int:entry_id>/', views.FirmOfficeDetailView.as_view(), name='firm_office_detail'),
    path('firms/<str:firm_id>/members/', views.FirmMemberListCreateView.as_view(), name='firm_member_list'),
    # Adding an advocate after approval is a request, not an edit — the
    # roster is verified, and the firm's practice areas are read off it.
    path('firms/<str:firm_id>/roster-requests/', views.FirmRosterRequestListCreateView.as_view(), name='firm_roster_request_list'),
    path('firms/<str:firm_id>/members/<int:entry_id>/', views.FirmMemberDetailView.as_view(), name='firm_member_detail'),

    # Public firm directory. Registering a firm is now an application
    # (`applications/`), not a self-service POST here.
    path('firms/', views.FirmCollectionView.as_view(), name='firm_collection'),
    path('firms/<str:profile_id>/reviews/', views.FirmReviewListView.as_view(), name='firm_reviews'),
    path('firms/<str:profile_id>/', views.PublicFirmProfileView.as_view(), name='firm_public_profile'),

    # --- Client legal requests (spec §40–§47) ---
    # `requests/inbox/` must precede `requests/<request_id>/`, same reason as
    # `lawyers/me/` above: otherwise "inbox" resolves as a request id.
    path('requests/inbox/', views.RequestInboxView.as_view(), name='request_inbox'),
    path('requests/', views.LegalRequestListCreateView.as_view(), name='request_list'),
    path('requests/<str:request_id>/', views.LegalRequestDetailView.as_view(), name='request_detail'),
    path('requests/<str:request_id>/cancel/', views.LegalRequestCancelView.as_view(), name='request_cancel'),
    path('requests/<str:request_id>/accept/', views.RequestAcceptView.as_view(), name='request_accept'),
    path('requests/<str:request_id>/decline/', views.RequestDeclineView.as_view(), name='request_decline'),

    # --- Conversations and messaging (spec §48–§51) ---
    path('conversations/', views.ConversationListView.as_view(), name='conversation_list'),
    path('conversations/<str:conversation_id>/', views.ConversationDetailView.as_view(), name='conversation_detail'),
    path('conversations/<str:conversation_id>/read/', views.ConversationReadView.as_view(), name='conversation_read'),
    path('conversations/<str:conversation_id>/messages/', views.MessageListCreateView.as_view(), name='message_list'),
    path(
        'conversations/<str:conversation_id>/messages/<str:message_id>/attachment/',
        views.MessageAttachmentDownloadView.as_view(),
        name='message_attachment',
    ),

    # --- Reviews and ratings (spec §53–§60) ---
    # `reviews/eligible/` before `reviews/<review_id>/`, or "eligible" resolves
    # as a review id.
    path('reviews/eligible/', views.EligibleEngagementListView.as_view(), name='review_eligible'),
    path('reviews/', views.ReviewListCreateView.as_view(), name='review_list'),
    path('reviews/<str:review_id>/', views.ReviewDetailView.as_view(), name='review_detail'),
    path('reviews/<str:review_id>/report/', views.ReviewReportView.as_view(), name='review_report'),

    # --- Notifications (spec §52) ---
    # `read/` before `<id>/read/` is not needed — they differ in depth — but
    # the collection route stays first for readability.
    path('notifications/', views.NotificationListView.as_view(), name='notification_list'),
    path('notifications/read/', views.NotificationReadView.as_view(), name='notification_read_all'),
    path('notifications/<str:notification_id>/read/', views.NotificationReadView.as_view(), name='notification_read'),

    # --- Past-client review invitations (spec §61–§65) ---
    # The professional's own routes come first; `<str:token>` below would
    # otherwise swallow a bare `invitations/` collection call.
    path('invitations/', views.InvitationListCreateView.as_view(), name='invitation_list'),
    path('invitations/<str:invitation_id>/revoke/', views.InvitationDetailView.as_view(), name='invitation_revoke'),

    # Public, token-addressed. Anonymous — the token is the credential.
    path('invitations/<str:token>/', views.PublicInvitationView.as_view(), name='invitation_public'),
    path('invitations/<str:token>/review/', views.InvitedReviewCreateView.as_view(), name='invitation_review'),

    # --- Private files (spec §96) ---
    path('documents/<int:document_id>/', views.VerificationDocumentDetailView.as_view(), name='document_detail'),
    path('documents/<int:document_id>/download/', views.VerificationDocumentDownloadView.as_view(), name='document_download'),

    # --- Administrator moderation (spec §88–§92) ---
    path('admin/applications/', views.ApplicationQueueView.as_view(), name='admin_application_queue'),
    path('admin/applications/<str:application_id>/', views.ApplicationDetailView.as_view(), name='admin_application_detail'),
    path('admin/roster-requests/', views.RosterRequestQueueView.as_view(), name='admin_roster_request_queue'),
    path('admin/roster-requests/<int:pk>/', views.RosterRequestDetailView.as_view(), name='admin_roster_request_detail'),
    path('admin/stats/', views.MarketplaceAdminStatsView.as_view(), name='admin_stats'),
    path('admin/lawyers/', views.LawyerQueueView.as_view(), name='admin_lawyer_queue'),
    path('admin/lawyers/<str:profile_id>/', views.LawyerModerationDetailView.as_view(), name='admin_lawyer_detail'),
    path('admin/firms/', views.FirmQueueView.as_view(), name='admin_firm_queue'),
    path('admin/firms/<str:profile_id>/', views.FirmModerationDetailView.as_view(), name='admin_firm_detail'),
    path('admin/reviews/', views.AdminReviewQueueView.as_view(), name='admin_review_queue'),
    path('admin/reviews/<str:review_id>/', views.AdminReviewDetailView.as_view(), name='admin_review_detail'),
]
