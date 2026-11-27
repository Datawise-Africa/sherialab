"""
URL configuration for chatbot app
"""

from django.urls import path
from . import views

urlpatterns = [
    # Conversation endpoints
    path("conversations/", views.ConversationListView.as_view(), name="conversation_list"),
    path("conversations/<uuid:conversation_id>/", views.ConversationDetailView.as_view(), name="conversation_detail"),
    
    # Chat messages endpoint
    path("conversations/<uuid:conversation_id>/messages/", views.ChatQueryView.as_view(), name="chat_query"),
    
    # Legacy endpoint for backward compatibility
    path("query/", views.LegacyChatbotQueryView.as_view(), name="legacy_chat_query"),

    # Search endpoints
    path("search/cases/", views.CaseSearchView.as_view(), name="case_search"),
    path("search/legal/", views.LegalSearchView.as_view(), name="legal_search"),
    path("search/constitution/", views.ConstitutionSearchView.as_view(), name="constitution_search"),
    path(
        "sources/<str:source_type>/<str:source_id>/",
        views.LegalSourceDetailView.as_view(),
        name="legal_source_detail",
    ),
    path("stats/", views.PlatformStatsView.as_view(), name="platform_stats"),
    path("search/filters/", views.CaseFiltersView.as_view(), name="case_filters"),
    path("cases/<str:case_id>/", views.CaseDetailView.as_view(), name="case_detail"),
    path("cases/<str:case_id>/save/", views.CaseSaveView.as_view(), name="case_save"),

    # Private researcher workspace
    path("research/projects/", views.ResearchProjectListView.as_view(), name="research_projects"),
    path("research/projects/<uuid:project_id>/", views.ResearchProjectDetailView.as_view(), name="research_project"),
    path("research/projects/<uuid:project_id>/issues/", views.ResearchIssueListView.as_view(), name="research_issues"),
    path("research/issues/<uuid:issue_id>/", views.ResearchIssueDetailView.as_view(), name="research_issue"),
    path("research/projects/<uuid:project_id>/items/", views.ResearchItemListView.as_view(), name="research_items"),
    path("research/items/<uuid:item_id>/", views.ResearchItemDetailView.as_view(), name="research_item"),
    path("research/projects/<uuid:project_id>/notes/", views.ResearchNoteListView.as_view(), name="research_notes"),
    path("research/projects/<uuid:project_id>/saved-searches/", views.SavedSearchListView.as_view(), name="research_saved_searches"),
    path("research/saved-searches/<uuid:search_id>/", views.SavedSearchDetailView.as_view(), name="research_saved_search"),
    path("research/projects/<uuid:project_id>/export/", views.ResearchProjectExportView.as_view(), name="research_export"),
    path("research/assistant/", views.ResearchAssistantView.as_view(), name="research_assistant"),
]