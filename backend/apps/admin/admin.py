from django.contrib import admin as django_admin

from .models import ChatInteraction, InteractionFeedback


class InteractionFeedbackInline(django_admin.StackedInline):
    model = InteractionFeedback
    readonly_fields = ('id', 'liked', 'created_at')
    extra = 0
    can_delete = True


@django_admin.register(ChatInteraction)
class ChatInteractionAdmin(django_admin.ModelAdmin):
    list_display = ('id', 'query_preview', 'session_id', 'feedback_state', 'created_at')
    list_filter = ('created_at', 'feedback__liked')
    search_fields = ('query', 'response', 'session_id')
    readonly_fields = ('id', 'created_at')
    date_hierarchy = 'created_at'
    ordering = ('-created_at',)
    inlines = [InteractionFeedbackInline]
    list_select_related = ('feedback',)

    fieldsets = (
        ('Identifiers', {
            'fields': ('id', 'session_id')
        }),
        ('Interaction', {
            'fields': ('query', 'response')
        }),
        ('Timestamps', {
            'fields': ('created_at',)
        }),
    )

    def query_preview(self, obj):
        text = obj.query or ''
        return text[:80] + ('...' if len(text) > 80 else '')

    query_preview.short_description = 'Query'

    def feedback_state(self, obj):
        feedback = getattr(obj, 'feedback', None)
        if feedback is None:
            return '—'
        return 'Liked' if feedback.liked else 'Disliked'

    feedback_state.short_description = 'Feedback'


@django_admin.register(InteractionFeedback)
class InteractionFeedbackAdmin(django_admin.ModelAdmin):
    list_display = ('id', 'interaction', 'liked', 'created_at')
    list_filter = ('liked', 'created_at')
    search_fields = ('interaction__query', 'interaction__response')
    readonly_fields = ('id', 'created_at')
    date_hierarchy = 'created_at'
    ordering = ('-created_at',)
