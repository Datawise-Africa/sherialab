from rest_framework import serializers
from .models import (
    Case,
    Conversation,
    Message,
    ResearchIssue,
    ResearchItem,
    ResearchNote,
    ResearchProject,
    SavedSearch,
)
from .search_filters import matched_in


class MessageSerializer(serializers.ModelSerializer):
    """Serializer for individual messages"""
    
    class Meta:
        model = Message
        fields = [
            'id',
            'conversation',
            'role',
            'content',
            'sources',
            'metadata',
            'created_at'
        ]
        read_only_fields = ['id', 'created_at']


class ConversationSerializer(serializers.ModelSerializer):
    """Serializer for conversations with nested messages"""
    messages = MessageSerializer(many=True, read_only=True)
    
    class Meta:
        model = Conversation
        fields = [
            'id',
            'user',
            'title',
            'messages',
            'created_at',
            'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class ConversationListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing conversations (without messages)"""
    message_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Conversation
        fields = [
            'id',
            'user',
            'title',
            'message_count',
            'created_at',
            'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def get_message_count(self, obj):
        """Return the count of messages in the conversation"""
        return getattr(obj, '_message_count', None) if hasattr(obj, '_message_count') else obj.messages.count()


class CaseSerializer(serializers.ModelSerializer):
    """Serializer for legal cases"""
    summary = serializers.SerializerMethodField()
    saved = serializers.SerializerMethodField(required=False)
    highlight = serializers.SerializerMethodField()
    name_highlight = serializers.SerializerMethodField()
    matched_in = serializers.SerializerMethodField()

    class Meta:
        model = Case
        fields = [
            'highlight',
            'name_highlight',
            'matched_in',
            'id',
            'case_number',
            'case_name',
            'media_neutral_citation',
            'court_name',
            'court_level',
            'judges',
            'decision_date',
            'year',
            'filing_county',
            'parties',
            'summary',
            'category',
            'legal_domain',
            'source_url',
            'created_at',
            'updated_at',
            'saved',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def get_summary(self, obj):
        """Return a short summary of the case"""
        return obj.get_summary(max_length=200)

    def get_highlight(self, obj):
        """
        The excerpt that shows why this case matched, with the query terms
        wrapped in `<mark>`.

        Without it the card shows the first 200 characters of the summary, which
        for a match deep in the judgment contains none of the searched words —
        the result looks wrong even when it is not. Prefers the summary excerpt,
        falls back to the judgment body, and returns None when neither contains
        a highlight so the UI can just show the ordinary summary.
        """
        for field in ('summary_snippet', 'intro_snippet', 'snippet', 'parties_snippet'):
            value = getattr(obj, field, None)
            if value and '<mark>' in value:
                return value
        return None

    def get_name_highlight(self, obj):
        """
        The case title with the matched words marked.

        Separate from `highlight` because the title is always displayed — the
        card shows it whether or not the match was there, so it wants marking in
        place rather than an excerpt beneath.
        """
        value = getattr(obj, 'name_snippet', None)
        return value if value and '<mark>' in value else None

    def get_matched_in(self, obj):
        """Which field matched, for the 'matched in' chip on the card."""
        terms = self.context.get('search_terms')
        if not terms:
            return None
        return matched_in(obj, terms)
    
    def get_saved(self, obj):
        """Check if case is saved by the current user"""
        request = self.context.get('request')
        if 'saved_case_ids' in self.context:
            return str(obj.id) in self.context['saved_case_ids']
        if request and request.user and request.user.is_authenticated:
            from .models import SavedCase
            return SavedCase.objects.filter(
                user=request.user,
                case_id=str(obj.id)
            ).exists()
        return False


class CaseDetailSerializer(serializers.ModelSerializer):
    """Detailed serializer for legal cases including full content"""
    saved = serializers.SerializerMethodField(required=False)
    
    class Meta:
        model = Case
        fields = [
            'id',
            'case_number',
            'case_name',
            'media_neutral_citation',
            'court_name',
            'court_level',
            'judges',
            'decision_date',
            'year',
            'filing_county',
            'parties',
            'summary_text',
            'introduction_and_background',
            'analysis_and_determination',
            'outcome',
            'category',
            'legal_domain',
            'source_url',
            'created_at',
            'updated_at',
            'saved',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def get_saved(self, obj):
        """Check if case is saved by the current user"""
        request = self.context.get('request')
        if request and request.user and request.user.is_authenticated:
            from .models import SavedCase
            return SavedCase.objects.filter(
                user=request.user,
                case_id=str(obj.id)
            ).exists()
        return False


class ResearchIssueSerializer(serializers.ModelSerializer):
    class Meta:
        model = ResearchIssue
        fields = ["id", "title", "question", "position", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]


class ResearchItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = ResearchItem
        fields = [
            "id", "project", "issue", "source_type", "source_id", "title",
            "citation", "locator", "source_url", "stance", "note", "metadata",
            "saved_at", "updated_at",
        ]
        read_only_fields = [
            "id", "project", "title", "citation", "locator", "source_url",
            "metadata", "saved_at", "updated_at",
        ]


class ResearchNoteSerializer(serializers.ModelSerializer):
    class Meta:
        model = ResearchNote
        fields = ["id", "project", "issue", "item", "body", "created_at", "updated_at"]
        read_only_fields = ["id", "project", "created_at", "updated_at"]


class SavedSearchSerializer(serializers.ModelSerializer):
    class Meta:
        model = SavedSearch
        fields = ["id", "project", "name", "query", "source_types", "filters", "created_at"]
        read_only_fields = ["id", "created_at"]


class ResearchProjectSerializer(serializers.ModelSerializer):
    issues = ResearchIssueSerializer(many=True, read_only=True)
    items = ResearchItemSerializer(many=True, read_only=True)
    notes = ResearchNoteSerializer(many=True, read_only=True)
    saved_searches = SavedSearchSerializer(many=True, read_only=True)
    item_count = serializers.IntegerField(read_only=True, required=False)

    class Meta:
        model = ResearchProject
        fields = [
            "id", "title", "description", "research_question", "status",
            "item_count", "issues", "items", "notes", "saved_searches",
            "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "item_count", "issues", "items", "notes", "saved_searches",
            "created_at", "updated_at",
        ]