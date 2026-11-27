from django.contrib import admin
from .models import (
    Conversation, Message, ConversationMemory, ConversationContext,
    LegalInstrument, LegalProvision,
    ResearchProject, ResearchIssue, ResearchItem, ResearchNote, SavedSearch,
)


@admin.register(LegalInstrument)
class LegalInstrumentAdmin(admin.ModelAdmin):
    list_display = (
        'title', 'citation', 'instrument_type', 'expression_date', 'status', 'is_current'
    )
    list_filter = ('instrument_type', 'status', 'is_current', 'expression_date')
    search_fields = ('title', 'citation', 'work_uri', 'aliases')
    readonly_fields = ('id', 'source_sha256', 'created_at', 'updated_at')


@admin.register(LegalProvision)
class LegalProvisionAdmin(admin.ModelAdmin):
    list_display = ('citation_display', 'instrument', 'provision_type', 'number', 'ordinal')
    list_filter = ('provision_type', 'instrument__title', 'instrument__is_current')
    search_fields = ('heading', 'text', 'number', 'path', 'instrument__title')
    readonly_fields = ('id', 'created_at', 'updated_at')

    @admin.display(description='Provision')
    def citation_display(self, obj):
        return obj.locator


@admin.register(ResearchProject)
class ResearchProjectAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "status", "updated_at")
    list_filter = ("status", "updated_at")
    search_fields = ("title", "research_question", "user__email")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(ResearchIssue)
class ResearchIssueAdmin(admin.ModelAdmin):
    list_display = ("title", "project", "position", "updated_at")
    search_fields = ("title", "question", "project__title")


@admin.register(ResearchItem)
class ResearchItemAdmin(admin.ModelAdmin):
    list_display = ("title", "project", "source_type", "stance", "saved_at")
    list_filter = ("source_type", "stance", "saved_at")
    search_fields = ("title", "citation", "note", "project__title")
    readonly_fields = ("id", "title", "citation", "locator", "source_url", "metadata", "saved_at", "updated_at")


admin.site.register(ResearchNote)
admin.site.register(SavedSearch)


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ('title', 'user', 'created_at', 'updated_at')
    list_filter = ('created_at', 'updated_at')
    search_fields = ('title',)
    readonly_fields = ('id', 'created_at', 'updated_at')
    
    fieldsets = (
        ('Basic Info', {
            'fields': ('id', 'title')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at')
        }),
    )


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ('id', 'conversation', 'role', 'conversation_turn', 'created_at', 'content_preview')
    list_filter = ('role', 'created_at', 'conversation__user__id')
    search_fields = ('content', 'conversation__title', 'conversation__user__id')
    readonly_fields = ('id', 'created_at')
    
    fieldsets = (
        ('Message Info', {
            'fields': ('id', 'conversation', 'role', 'conversation_turn', 'content')
        }),
        ('Metadata', {
            'fields': ('sources', 'metadata'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at',)
        }),
    )
    
    def content_preview(self, obj):
        """Display preview of message content"""
        return obj.content[:50] + '...' if len(obj.content) > 50 else obj.content
    
    content_preview.short_description = 'Content Preview'


@admin.register(ConversationMemory)
class ConversationMemoryAdmin(admin.ModelAdmin):
    list_display = ('conversation', 'message_count', 'conversation_theme', 'updated_at')
    list_filter = ('updated_at', 'message_count')
    search_fields = ('conversation__title', 'conversation_theme', 'summary')
    readonly_fields = ('id', 'created_at', 'updated_at')
    
    fieldsets = (
        ('Conversation', {
            'fields': ('id', 'conversation')
        }),
        ('Memory Data', {
            'fields': ('summary', 'conversation_theme', 'key_entities')
        }),
        ('State', {
            'fields': ('message_count', 'last_summary_at')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at')
        }),
    )


@admin.register(ConversationContext)
class ConversationContextAdmin(admin.ModelAdmin):
    list_display = ('conversation', 'entity_count', 'updated_at')
    list_filter = ('updated_at',)
    search_fields = ('conversation__title', 'mentioned_cases', 'mentioned_laws')
    readonly_fields = ('id', 'created_at', 'updated_at')
    
    fieldsets = (
        ('Conversation', {
            'fields': ('id', 'conversation')
        }),
        ('Entities', {
            'fields': ('mentioned_cases', 'mentioned_laws', 'mentioned_concepts')
        }),
        ('Tracking', {
            'fields': ('explained_concepts', 'asked_questions'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at')
        }),
    )
    
    def entity_count(self, obj):
        """Display total entity count"""
        count = len(obj.mentioned_cases) + len(obj.mentioned_laws) + len(obj.mentioned_concepts)
        return count
    
    entity_count.short_description = 'Entity Count'