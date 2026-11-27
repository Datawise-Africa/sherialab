"""URL configuration for the admin dashboard app."""

from django.urls import path

from . import views

app_name = 'admin_analytics'

urlpatterns = [
    path('dashboard/stats/', views.DashboardStatsView.as_view(), name='dashboard_stats'),
    path('users/overview/', views.UsersOverviewView.as_view(), name='users_overview'),
    path('chat-logs/', views.ChatLogsListView.as_view(), name='chat_logs_list'),
    path('system-logs/', views.SystemLogsView.as_view(), name='system_logs'),
    path('chat-logs/<uuid:interaction_id>/', views.ChatLogDetailView.as_view(), name='chat_log_detail'),
    path(
        'interactions/<uuid:interaction_id>/feedback/',
        views.InteractionFeedbackView.as_view(),
        name='interaction_feedback',
    ),
]
