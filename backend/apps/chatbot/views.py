"""
Django views for Kenyan Law Chatbot with per-user chat history
"""

import json
import hashlib
import os
import secrets
import logging
import queue
import threading
import time

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from django.http import StreamingHttpResponse
from django.shortcuts import get_object_or_404
from django.db import close_old_connections
from django.db.models import Q, Count, Min, Max
from django.db.models.functions import Lower, Trim
from django.core.paginator import Paginator


def _sse(event: dict) -> str:
    """Serialize one event as a Server-Sent Events frame."""
    return f"data: {json.dumps(event)}\n\n"


# The turn stays silent through triage + research (potentially many seconds of
# Groq calls) before the first real frame. A reverse proxy (nginx defaults to
# 60s proxy_read_timeout) will drop an idle upstream connection in that window,
# which the client surfaces as "something went wrong" with no answer. Emitting a
# comment frame on each gap keeps the connection alive. Comment lines (":" ...)
# are ignored by the SSE client, so this is invisible to the UI.
_HEARTBEAT_SECONDS = 15
_SSE_KEEPALIVE = ": keepalive\n\n"

# Hard ceiling on one turn. The keepalive above is load-bearing and dangerous
# in equal measure: every 15s it resets the proxy's idle timer, so a wedged
# turn is never cut off by nginx (proxy_read_timeout 300s) or gunicorn — the
# connection just stays open emitting keepalives. The browser has no timeout
# either, so the bubble sat on "Still writing…" for hours. Fail the turn here
# instead, below the proxy's own limit, so the client gets a real error frame
# and can clear its streaming state.
_DEFAULT_MAX_TURN_SECONDS = "240"


def _max_turn_seconds() -> float:
    """Resolved per turn, not at import.

    `.env` is loaded by `agents.runtime`, which this module only imports
    inside the view — so a module-level `os.getenv` here would read the
    environment before dotenv has populated it and silently ignore
    SHERIA_TURN_TIMEOUT.
    """
    return float(os.getenv("SHERIA_TURN_TIMEOUT", _DEFAULT_MAX_TURN_SECONDS))

from .models import (
    Case,
    ConstitutionProvision,
    Conversation,
    Message,
    ResearchIssue,
    ResearchItem,
    ResearchNote,
    ResearchProject,
    SavedCase,
    SavedSearch,
)
from .serializers import (
    ConversationSerializer,
    ConversationListSerializer,
    MessageSerializer,
    CaseSerializer,
    CaseDetailSerializer,
    ResearchIssueSerializer,
    ResearchItemSerializer,
    ResearchNoteSerializer,
    ResearchProjectSerializer,
    SavedSearchSerializer,
)

from apps.admin.services import record_anonymous_interaction
from .throttling import enforce_free_quota, get_anon_id
from .search_filters import (
    annotate_snippets,
    apply_judge_filter,
    apply_text_search,
    apply_year_filter,
    build_case_facets,
    filter_by_taxonomy,
    matched_in,
    query_terms,
)
from .agents.planner import normalise_preferences
from .documents import DocumentValidationError, extract_uploaded_documents
from .memory.documents import documents_for_turn, save_uploaded_documents
from .legal_search import SearchRequest, search as search_legal_sources, source_detail
from .research_context import resolve_source_reference, resolve_source_references

logger = logging.getLogger(__name__)
_MAX_CHAT_QUERY_CHARS = 4000


def _parse_int(value, default=None):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _parse_list_param(request, key):
    values = request.query_params.getlist(key)
    if len(values) == 1 and "," in values[0]:
        values = [v.strip() for v in values[0].split(",")]
    return [v.strip() for v in values if v and v.strip()]


def _anonymous_id_hash(request):
    anon_id = get_anon_id(request)
    if anon_id == 'noheader':
        return ''
    return hashlib.sha256(anon_id.encode('utf-8')).hexdigest()


def _anonymous_conversation_matches(request, conversation):
    presented = _anonymous_id_hash(request)
    return bool(
        presented
        and conversation.anonymous_id_hash
        and secrets.compare_digest(presented, conversation.anonymous_id_hash)
    )


class ConversationListView(APIView):
    """Get all conversations for the authenticated user, or create temporary conversations for anonymous users"""
    permission_classes = []

    def get(self, request):
        # Only authenticated users can list their conversations
        if not request.user or not request.user.is_authenticated:
            return Response({"detail": "Authentication required to list conversations."}, status=status.HTTP_401_UNAUTHORIZED)
        
        # Filter conversations by authenticated user
        conversations = Conversation.objects.filter(
            user=request.user
        ).annotate(_message_count=Count('messages'))
        serializer = ConversationListSerializer(conversations, many=True)
        return Response(serializer.data)

    def post(self, request):
        """Create a new conversation (authenticated) or temporary conversation (anonymous)"""
        title = request.data.get('title', 'New Conversation')
        
        # For authenticated users: persist conversation
        if request.user and request.user.is_authenticated:
            conversation = Conversation.objects.create(
                user=request.user,
                title=title
            )
        else:
            anonymous_id_hash = _anonymous_id_hash(request)
            if not anonymous_id_hash:
                return Response(
                    {"error": "A valid X-Anon-Id header is required."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            # For anonymous users: create temporary conversation (no user assigned)
            conversation = Conversation.objects.create(
                user=None,
                title=title,
                anonymous_id_hash=anonymous_id_hash,
            )
        
        serializer = ConversationSerializer(conversation)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class ConversationDetailView(APIView):
    """Get, update, or delete a specific conversation"""
    permission_classes = [IsAuthenticated]

    def get(self, request, conversation_id):
        # Ensure user can only access their own conversations
        conversation = get_object_or_404(
            Conversation, 
            id=conversation_id,
            user_id=request.user.id
        )
        serializer = ConversationSerializer(conversation)
        return Response(serializer.data)

    def patch(self, request, conversation_id):
        """Update conversation title"""
        conversation = get_object_or_404(
            Conversation,
            id=conversation_id,
            user_id=request.user.id
        )
        
        if 'title' in request.data:
            conversation.title = request.data['title']
            conversation.save()
        
        serializer = ConversationSerializer(conversation)
        return Response(serializer.data)

    def delete(self, request, conversation_id):
        """Delete a conversation"""
        conversation = get_object_or_404(
            Conversation,
            id=conversation_id,
            user_id=request.user.id
        )
        conversation.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ChatQueryView(APIView):
    """
    Send a message in a conversation and get AI response with intent analysis
    
    POST /api/chatbot/conversations/{id}/messages
    Body: {"query": "What are property rights in Kenya?"}
    
    Response includes:
    - response: The chatbot's answer
    - sources: List of legal sources used
    - intent: Detected query intent
    - confidence: Confidence score (0-1)
    - query_type: Type of query (brief/standard/comprehensive)
    - explanation_depth: How detailed the explanation is
    """
    permission_classes = []

    def post(self, request, conversation_id):
        # Get the conversation
        conversation = get_object_or_404(Conversation, id=conversation_id)

        # Authenticated conversations are private to their owner. Anonymous
        # conversations remain bound to the device that created them, even if
        # that visitor signs in later.
        if request.user and request.user.is_authenticated and conversation.user_id:
            if conversation.user_id != str(request.user.id):
                return Response(
                    {"error": "You don't have permission to access this conversation"},
                    status=status.HTTP_403_FORBIDDEN
                )
        elif not conversation.user_id and not _anonymous_conversation_matches(
            request, conversation
        ):
            # Return 404 rather than confirming that another visitor's
            # conversation id exists.
            return Response(status=status.HTTP_404_NOT_FOUND)

        raw_query = request.data.get("query", "")
        if not isinstance(raw_query, str):
            return Response(
                {"error": "Query must be text."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user_query = raw_query.strip()
        if not user_query:
            return Response(
                {"error": "Query cannot be empty"},
                status=status.HTTP_400_BAD_REQUEST
            )
        if len(user_query) > _MAX_CHAT_QUERY_CHARS:
            return Response(
                {"error": f"Query cannot exceed {_MAX_CHAT_QUERY_CHARS} characters."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        raw_preferences = request.data.get("preferences", {})
        if isinstance(raw_preferences, str):
            try:
                raw_preferences = json.loads(raw_preferences)
            except json.JSONDecodeError:
                return Response(
                    {"error": "Preferences must be valid JSON."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        preferences = normalise_preferences(raw_preferences)

        uploads = request.FILES.getlist("attachments")
        if uploads and not (request.user and request.user.is_authenticated):
            # Uploaded documents are stored and kept with the conversation, so
            # they need an account to belong to. Anonymous visitors can chat.
            return Response(
                {"error": "Please sign in to upload documents."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        try:
            documents = extract_uploaded_documents(uploads)
        except DocumentValidationError as exc:
            return Response(
                {"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST
            )

        # Anonymous free-usage guard: count this chat (or reject if over the
        # daily limit) BEFORE we start streaming (a StreamingHttpResponse is
        # already committed to 200, so the quota block must happen here).
        blocked = enforce_free_quota(request, "chat")
        if blocked:
            return blocked

        # Read request-scoped values now — the generator below runs after the
        # view returns, so it must not touch `request` lazily.
        session_id = request.data.get('session_id')
        current_turn = conversation.messages.count()
        user_message = Message.objects.create(
            conversation=conversation,
            role='user',
            content=user_query,
            metadata={
                "attachments": [
                    {"name": doc["name"], "characters": doc["characters"]}
                    for doc in documents
                ],
                "preferences": preferences,
            },
            conversation_turn=current_turn + 1,
        )
        # Documents stay with the conversation: save this turn's uploads, then
        # hand the chatbot everything attached so far, not just today's files.
        save_uploaded_documents(conversation, user_message, uploads, documents)
        documents = documents_for_turn(conversation, current_message=user_message)

        def event_stream():
            """Stream answer tokens, then persist + emit a final metadata frame.

            Client-facing SSE contract:
                data: {"type": "sources", "sources": [...]}
                data: {"type": "token", "text": "..."}          (repeated)
                data: {"type": "final", "response": ..., "sources": ...,
                       "interaction_id": ..., "assistant_message_id": ...}
                data: {"type": "error", "error": "..."}
            """
            from .agents.runtime import get_chatbot

            # The turn runs on a worker thread feeding a queue; this generator
            # drains the queue but wakes every _HEARTBEAT_SECONDS to emit a
            # keepalive when no real frame has arrived yet. Without that, the
            # silent triage+research window stalls the connection and a proxy
            # drops it (see _SSE_KEEPALIVE). A plain in-line `for` over
            # stream_query blocks with no chance to send the keepalive.
            events: "queue.Queue" = queue.Queue()
            _DONE = object()

            def run_turn():
                try:
                    for event in get_chatbot().stream_query(
                        user_query,
                        conversation_id=str(conversation_id),
                        documents=documents,
                        preferences=preferences,
                    ):
                        events.put(event)
                except Exception:  # model / retrieval failure mid-stream
                    logger.exception(
                        'Chat turn failed for conversation %s', conversation_id
                    )
                    events.put({
                        "type": "error",
                        "error": "The assistant could not complete this request.",
                    })
                finally:
                    # Release this thread's DB connection (memory persistence
                    # opened one) and signal completion.
                    close_old_connections()
                    events.put(_DONE)

            worker = threading.Thread(target=run_turn, daemon=True)
            worker.start()

            result = None
            failed = False
            max_turn_seconds = _max_turn_seconds()
            deadline = time.monotonic() + max_turn_seconds
            while True:
                try:
                    event = events.get(timeout=_HEARTBEAT_SECONDS)
                except queue.Empty:
                    if time.monotonic() >= deadline:
                        # The worker is wedged. It is a daemon thread, so we
                        # abandon it rather than wait: what matters is that the
                        # client stops waiting too.
                        logger.error(
                            'Chat turn exceeded %ss for conversation %s',
                            max_turn_seconds, conversation_id,
                        )
                        yield _sse({
                            "type": "error",
                            "error": "This is taking longer than expected. "
                                     "Please try asking again.",
                        })
                        failed = True
                        break
                    yield _SSE_KEEPALIVE
                    continue
                if event is _DONE:
                    break
                if event["type"] == "done":
                    result = event["result"]
                    continue  # drain until the worker signals _DONE
                if event["type"] == "error":
                    yield _sse(event)
                    failed = True
                    continue
                # sources + token frames pass straight through to the client
                yield _sse(event)

            if failed:
                return
            if result is None:
                # The worker finished without producing a result and without
                # raising — closing the stream here with no terminal frame is
                # what wedged the client: `final` never arrives, the fetch
                # resolves cleanly rather than throwing, so neither
                # finishStreamingTurn nor failStreamingTurn fires and the
                # bubble keeps saying "Still writing…" forever. Every exit
                # from this generator must emit `final` or `error`.
                logger.error(
                    'Chat turn produced no result for conversation %s',
                    conversation_id,
                )
                yield _sse({
                    "type": "error",
                    "error": "The assistant could not complete this request.",
                })
                return

            # Persistence must not be able to strand the client either: the
            # answer is already on screen, so a DB failure here should still
            # close the stream with a terminal frame rather than raise out of
            # the generator and leave the bubble spinning.
            try:
                # Persist the assistant turn now that we have the full text.
                assistant_message = Message.objects.create(
                    conversation=conversation,
                    role='assistant',
                    content=result["response"],
                    sources=result["sources"],
                    metadata={
                        'intent': result.get('intent'),
                        'confidence': result.get('confidence'),
                        'query_type': result.get('query_type'),
                        'explanation_depth': result.get('explanation_depth'),
                        'task_type': result.get('task_type'),
                        'audience': result.get('audience'),
                        'jurisdiction': result.get('jurisdiction'),
                        'analysis_plan': result.get('analysis_plan'),
                    },
                    conversation_turn=current_turn + 2,
                )

                # Auto-generate title from the first message if not set.
                if not conversation.title or conversation.title == 'New Conversation':
                    conversation.title = user_query[:50] + ('...' if len(user_query) > 50 else '')
                    conversation.save()

                # Record anonymous interaction for admin analytics.
                interaction = record_anonymous_interaction(
                    query=user_query,
                    response=result["response"],
                    session_id=session_id,
                )
            except Exception:
                logger.exception(
                    'Failed to persist chat turn for conversation %s',
                    conversation_id,
                )
                # The text itself is good and already streamed, so send it as
                # a normal final frame minus the ids the client would have
                # used for feedback.
                yield _sse({
                    "type": "final",
                    "response": result["response"],
                    "sources": result["sources"],
                    "interaction_id": None,
                })
                return

            yield _sse({
                "type": "final",
                "response": result["response"],
                "sources": result["sources"],
                "intent": result.get('intent'),
                "query_type": result.get('query_type'),
                "task_type": result.get('task_type'),
                "audience": result.get('audience'),
                "jurisdiction": result.get('jurisdiction'),
                "interaction_id": str(interaction.id) if interaction else None,
                "user_message_id": str(user_message.id),
                "assistant_message_id": str(assistant_message.id),
            })

        response = StreamingHttpResponse(
            event_stream(), content_type="text/event-stream"
        )
        response["Cache-Control"] = "no-cache"
        # Tell Nginx not to buffer the stream (otherwise tokens arrive in one
        # burst at the end). Harmless when there is no Nginx in front.
        response["X-Accel-Buffering"] = "no"
        return response


class LegacyChatbotQueryView(APIView):
    """
    Public chatbot endpoint - works for both authenticated and anonymous users.
    For authenticated users: saves conversation history.
    For anonymous users: returns response without saving.
    """
    permission_classes = []

    def post(self, request):
        user_query = request.data.get("query", "").strip()
        if not user_query:
            return Response(
                {"error": "Query cannot be empty"},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Anonymous free-usage guard (same daily "chat" allowance as the
        # conversation endpoint) before any model work.
        blocked = enforce_free_quota(request, "chat")
        if blocked:
            return blocked

        try:
            # Get response with intent analysis
            from .agents.runtime import get_chatbot

            bot = get_chatbot()
            
            # For authenticated users: save conversation and use memory
            if request.user and request.user.is_authenticated:
                # Create a new conversation
                conversation = Conversation.objects.create(
                    user=request.user,
                    title=user_query[:50]
                )

                # Save user message
                user_msg = Message.objects.create(
                    conversation=conversation,
                    role='user',
                    content=user_query,
                    conversation_turn=1
                )

                result = bot.query(user_query, conversation_id=str(conversation.id))

                # Save assistant response with metadata
                assistant_msg = Message.objects.create(
                    conversation=conversation,
                    role='assistant',
                    content=result["response"],
                    sources=result["sources"],
                    metadata={
                        'intent': result.get('intent'),
                        'confidence': result.get('confidence'),
                        'query_type': result.get('query_type'),
                        'explanation_depth': result.get('explanation_depth')
                    },
                    conversation_turn=2
                )

                interaction = record_anonymous_interaction(
                    query=user_query,
                    response=result["response"],
                    session_id=request.data.get('session_id'),
                )

                return Response({
                    "conversation_id": conversation.id,
                    "query": user_query,
                    "response": result["response"],
                    "sources": result["sources"],
                    "intent_analysis": {
                        "intent": result.get('intent'),
                        "confidence": result.get('confidence'),
                        "query_type": result.get('query_type'),
                        "explanation_depth": result.get('explanation_depth')
                    },
                    "interaction_id": str(interaction.id) if interaction else None,
                })
            else:
                # For anonymous users: no conversation saving
                result = bot.query(user_query, conversation_id=None)

                interaction = record_anonymous_interaction(
                    query=user_query,
                    response=result["response"],
                    session_id=request.data.get('session_id'),
                )

                return Response({
                    "query": user_query,
                    "response": result["response"],
                    "sources": result["sources"],
                    "intent_analysis": {
                        "intent": result.get('intent'),
                        "confidence": result.get('confidence'),
                        "query_type": result.get('query_type'),
                        "explanation_depth": result.get('explanation_depth')
                    },
                    "interaction_id": str(interaction.id) if interaction else None,
                })

        except Exception as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


def _meter_search(request, q, page, filter_values):
    """Apply the anonymous search quota, but only to a genuine user search.

    Returns a 403 ``Response`` when the visitor is over their daily limit, else
    ``None``. A request counts only when it carries the frontend's intent header,
    is the first page (pagination is the same search), and actually narrows
    results (a text query or at least one filter). Dashboard tiles and the
    initial browse-all load fail this and stay free.
    """
    is_search = (
        request.META.get("HTTP_X_SEARCH_INTENT") == "user"
        and page == 1
        and bool(q or any(filter_values))
    )
    if not is_search:
        return None
    return enforce_free_quota(request, "search", dedupe_seconds=5)


def _attach_snippets(cases, q):
    """
    Re-fetch one page of cases with their highlighted excerpts.

    A second query rather than an annotation on the paginated queryset: with
    `ORDER BY rank LIMIT n`, Postgres is free to evaluate the target list before
    the limit, which would run `ts_headline` over every match instead of the ten
    rows being shown. Restricting by primary key guarantees it runs exactly
    `page_size` times. Order comes from the caller — `IN` does not preserve it.
    """
    ids = [case.id for case in cases]
    highlighted = {
        case.id: case
        for case in annotate_snippets(Case.objects.filter(id__in=ids), q)
    }
    return [highlighted.get(case.id, case) for case in cases]


class CaseSearchView(APIView):
    """
    Search cases in PostgreSQL with filters and facets.
    Now uses PostgreSQL as the primary data source instead of ChromaDB.
    """
    permission_classes = []

    def get(self, request):
        # Parse query parameters
        q = request.query_params.get("q", "").strip()
        courts = _parse_list_param(request, "courts")
        judges_filter = _parse_list_param(request, "judges")
        categories = _parse_list_param(request, "categories")
        legal_domains = _parse_list_param(request, "legal_domains")
        outcomes = _parse_list_param(request, "outcomes")

        # Year supports either discrete multi-select (years=2024,2023) or a
        # range (year_from / year_to). Discrete list takes precedence when set.
        year_values = [
            _parse_int(v) for v in _parse_list_param(request, "years")
        ]
        year_values = [y for y in year_values if y is not None]
        year_from = _parse_int(request.query_params.get("year_from"))
        year_to = _parse_int(request.query_params.get("year_to"))

        sort = request.query_params.get("sort", "relevance")
        page = max(_parse_int(request.query_params.get("page"), 1), 1)
        page_size = max(min(_parse_int(request.query_params.get("page_size"), 10), 50), 1)

        # Anonymous free-usage guard. The search endpoint also powers the
        # dashboard stat tiles, pagination and the initial "browse all" load, so
        # we meter only a genuine, user-initiated search (see _meter_search).
        blocked = _meter_search(
            request, q, page,
            [courts, judges_filter, categories, legal_domains,
             outcomes, year_values, year_from, year_to],
        )
        if blocked:
            return blocked

        # Start with all cases
        queryset = Case.objects.all()

        # Court / judge filters
        queryset = filter_by_taxonomy(queryset, "court_level", courts, mode="iexact")
        queryset = apply_judge_filter(queryset, judges_filter)

        # Category and Legal Domain are independent dimensions (per dataset
        # schema). Do NOT cross-match.
        queryset = filter_by_taxonomy(queryset, "category", categories, mode="iexact")
        queryset = filter_by_taxonomy(queryset, "legal_domain", legal_domains, mode="iexact")

        # Outcome is short categorical (28 distinct values in the corpus,
        # e.g. 'Dismissed', 'Allowed') — exact match on whitespace/case-normalized
        # form.
        queryset = filter_by_taxonomy(queryset, "outcome", outcomes, mode="iexact")

        # Year — discrete list wins over range
        queryset = apply_year_filter(queryset, year_values, year_from, year_to)

        # Text search — a GIN-indexed tsvector match, ranked. `is_fuzzy` means
        # the strict query found next to nothing and these are trigram-similar
        # names instead, which the response has to disclose.
        is_fuzzy = False
        if q:
            queryset, is_fuzzy = apply_text_search(queryset, q)

        # Apply sorting
        if sort == "newest":
            queryset = queryset.order_by('-year', '-decision_date', '-created_at')
        elif sort == "oldest":
            queryset = queryset.order_by('year', 'decision_date', 'created_at')
        elif sort == "random":
            # Rotating showcase (landing/search idle view): a fresh random
            # sample per request. Fine at this corpus size; revisit if the
            # table grows past ~100k rows.
            queryset = queryset.order_by('?')
        elif sort == "relevance" and q:
            # Relevance used to mean "newest", which is why a party in the case
            # title ranked below a passing mention in a more recent judgment.
            queryset = queryset.order_by('-rank', '-year', '-decision_date')
        else:
            queryset = queryset.order_by('-year', '-decision_date', '-created_at')

        # Paginator caches the COUNT result; do not issue another COUNT here.
        paginator = Paginator(queryset, page_size)
        page_obj = paginator.get_page(page)
        page_cases = list(page_obj.object_list)

        # Highlighted excerpts are fetched for the page only. `ts_headline` is
        # not index-assisted and re-parses the judgment body (8KB average,
        # 47KB worst case), so annotating the whole result set would undo the
        # speed the index just bought.
        if q and page_cases:
            page_cases = _attach_snippets(page_cases, q)

        # One batched saved-case lookup per authenticated page, not one query
        # per result card (up to 50 separate queries previously).
        saved_ids = set()
        if request.user.is_authenticated and page_cases:
            saved_ids = set(SavedCase.objects.filter(
                user=request.user, case_id__in=[str(case.id) for case in page_cases]
            ).values_list('case_id', flat=True))

        serializer = CaseSerializer(
            page_cases,
            many=True,
            context={
                'request': request,
                'search_terms': query_terms(q),
                'saved_case_ids': saved_ids,
            }
        )

        # A lightweight page (such as the homepage preview) has no use for
        # six facet aggregation queries. The default preserves the API shape.
        include_facets = request.query_params.get('include_facets', '1') != '0'
        facets = build_case_facets(queryset) if include_facets else {}

        return Response({
            "results": serializer.data,
            "pagination": {
                "page": page_obj.number,
                "page_size": page_size,
                "total": paginator.count,
                "total_pages": paginator.num_pages,
            },
            # Tells the UI to render "No exact matches for X — showing similar"
            # rather than silently passing off near-spellings as hits.
            "is_fuzzy": is_fuzzy,
            "filters_applied": {
                "q": q,
                "courts": courts,
                "judges": judges_filter,
                "categories": categories,
                "legal_domains": legal_domains,
                "outcomes": outcomes,
                "years": year_values,
                "year_from": year_from,
                "year_to": year_to,
            },
            "facets": facets,
        })

class CaseFiltersView(APIView):
    """
    Return distinct filter options for the search UI, derived strictly from the
    real Case columns (no invented taxonomy). Values are normalized
    (whitespace/case-collapsed) and grouped so the frontend gets one clean
    entry per concept.
    """
    permission_classes = []

    def get(self, request):
        return Response(build_case_facets(Case.objects.all()))


class CaseDetailView(APIView):
    """Return full case content for the detail drawer from PostgreSQL."""
    permission_classes = []

    def get(self, request, case_id):
        # Fetch case from PostgreSQL
        case = get_object_or_404(Case, id=case_id)
        
        # Serialize with full details
        serializer = CaseDetailSerializer(case, context={'request': request})
        
        return Response(serializer.data)


class CaseSaveView(APIView):
    """Persist saved cases for the authenticated user using PostgreSQL."""
    permission_classes = [IsAuthenticated]

    def post(self, request, case_id):
        # Fetch case from PostgreSQL to ensure it exists
        case = get_object_or_404(Case, id=case_id)
        
        # Save case for user
        SavedCase.objects.get_or_create(
            user_id=str(request.user.id),
            case_id=str(case.id),
            defaults={
                "case_title": case.case_name or "",
                "case_citation": case.case_number or case.media_neutral_citation or "",
            },
        )

        return Response({"saved": True})

    def delete(self, request, case_id):
        SavedCase.objects.filter(
            user_id=str(request.user.id),
            case_id=str(case_id)
        ).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ConstitutionSearchView(APIView):
    """Search and filter the Constitution of Kenya at article level.

    Public read of the ConstitutionProvision table (the same rows that ground
    the chatbot's constitutional answers). Supports:
      * ``q``       — matches article number (when numeric), title, or text
      * ``chapter`` — exact chapter filter (as returned in the facets)
      * ``page`` / ``page_size`` pagination
    Facets list every chapter with its article count so the UI can render the
    filter rail without a second endpoint.
    """
    permission_classes = []

    def get(self, request):
        q = (request.query_params.get("q") or "").strip()
        chapter = (request.query_params.get("chapter") or "").strip()
        page = max(_parse_int(request.query_params.get("page"), 1), 1)
        page_size = max(min(_parse_int(request.query_params.get("page_size"), 12), 50), 1)

        provisions = ConstitutionProvision.objects.all().order_by("article_number")
        if q:
            text_match = (
                Q(title__icontains=q) | Q(text__icontains=q) | Q(chapter__icontains=q)
            )
            if q.isdigit():
                # "49" should find Article 49 first, but also mentions in text.
                text_match = Q(article_number=int(q)) | text_match
            provisions = provisions.filter(text_match)
            if q.isdigit():
                from django.db.models import Case as SqlCase, IntegerField, When
                provisions = provisions.annotate(
                    _exact=SqlCase(
                        When(article_number=int(q), then=0),
                        default=1, output_field=IntegerField(),
                    )
                ).order_by("_exact", "article_number")
        if chapter:
            provisions = provisions.filter(chapter=chapter)

        paginator = Paginator(provisions, page_size)
        page_obj = paginator.get_page(page)

        results = [
            {
                "id": p.id,
                "article_number": p.article_number,
                "title": p.title or "",
                "chapter": p.chapter or "",
                "text": p.text or "",
            }
            for p in page_obj.object_list
        ]

        chapters = [
            {"value": row["chapter"], "count": row["count"],
             "first_article": row["first_article"]}
            for row in ConstitutionProvision.objects.exclude(chapter__isnull=True)
            .exclude(chapter="")
            .values("chapter")
            .annotate(count=Count("id"), first_article=Min("article_number"))
            .order_by("first_article")
            .values("chapter", "count", "first_article")
        ]

        return Response({
            "results": results,
            "pagination": {
                "page": page_obj.number,
                "page_size": page_size,
                "total": paginator.count,
                "total_pages": paginator.num_pages,
            },
            "facets": {"chapters": chapters},
        })


class LegalSearchView(APIView):
    """Federated, inspectable search across every indexed primary-law source."""

    permission_classes = []

    def get(self, request):
        params = SearchRequest.from_request(request)
        blocked = _meter_search(
            request,
            params.q,
            params.page,
            [
                params.source_types if len(params.source_types) != 3 else [],
                params.courts, params.judges,
                params.categories, params.legal_domains, params.outcomes,
                params.years, params.year_from, params.year_to,
                params.chapters, params.instruments, params.instrument_types,
                params.statuses, params.provision_types,
            ],
        )
        if blocked:
            return blocked
        return Response(search_legal_sources(request))


class LegalSourceDetailView(APIView):
    """A source-neutral full-text reader endpoint."""

    permission_classes = []

    def get(self, request, source_type, source_id):
        result = source_detail(source_type, source_id)
        if result is None:
            return Response(status=status.HTTP_404_NOT_FOUND)
        return Response(result)


class ResearchProjectListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        projects = (
            ResearchProject.objects.filter(user=request.user)
            .annotate(item_count=Count("items"))
            .prefetch_related("issues", "items", "notes", "saved_searches")
        )
        return Response(ResearchProjectSerializer(projects, many=True).data)

    def post(self, request):
        serializer = ResearchProjectSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        project = serializer.save(user=request.user)
        return Response(
            ResearchProjectSerializer(project).data,
            status=status.HTTP_201_CREATED,
        )


class ResearchProjectDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def _project(self, request, project_id):
        return get_object_or_404(
            ResearchProject.objects.prefetch_related(
                "issues", "items", "notes", "saved_searches"
            ),
            id=project_id,
            user=request.user,
        )

    def get(self, request, project_id):
        return Response(ResearchProjectSerializer(self._project(request, project_id)).data)

    def patch(self, request, project_id):
        project = self._project(request, project_id)
        serializer = ResearchProjectSerializer(project, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def delete(self, request, project_id):
        self._project(request, project_id).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ResearchIssueListView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, project_id):
        project = get_object_or_404(ResearchProject, id=project_id, user=request.user)
        serializer = ResearchIssueSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        issue = serializer.save(project=project)
        return Response(ResearchIssueSerializer(issue).data, status=status.HTTP_201_CREATED)


class ResearchIssueDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def _issue(self, request, issue_id):
        return get_object_or_404(ResearchIssue, id=issue_id, project__user=request.user)

    def patch(self, request, issue_id):
        issue = self._issue(request, issue_id)
        serializer = ResearchIssueSerializer(issue, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def delete(self, request, issue_id):
        self._issue(request, issue_id).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ResearchItemListView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, project_id):
        project = get_object_or_404(ResearchProject, id=project_id, user=request.user)
        source_type = str(request.data.get("source_type") or "")
        source_id = str(request.data.get("source_id") or "")
        resolved = resolve_source_reference(source_type, source_id)
        if not resolved:
            return Response(
                {"error": "The selected legal source could not be verified."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        issue = None
        issue_id = request.data.get("issue")
        if issue_id:
            issue = get_object_or_404(ResearchIssue, id=issue_id, project=project)
        item, created = ResearchItem.objects.get_or_create(
            project=project,
            source_type=source_type,
            source_id=source_id,
            defaults={
                "issue": issue,
                "title": resolved["title"],
                "citation": resolved["citation"],
                "locator": resolved["locator"],
                "source_url": resolved["source_url"],
                "metadata": resolved["metadata"],
                "stance": request.data.get("stance", "neutral"),
                "note": request.data.get("note", ""),
            },
        )
        project.save(update_fields=["updated_at"])
        return Response(
            ResearchItemSerializer(item).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class ResearchItemDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def _item(self, request, item_id):
        return get_object_or_404(ResearchItem, id=item_id, project__user=request.user)

    def patch(self, request, item_id):
        item = self._item(request, item_id)
        allowed = {key: request.data[key] for key in ("stance", "note") if key in request.data}
        if "issue" in request.data:
            issue_id = request.data.get("issue")
            allowed["issue"] = (
                get_object_or_404(ResearchIssue, id=issue_id, project=item.project)
                if issue_id else None
            )
        serializer = ResearchItemSerializer(item, data=allowed, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def delete(self, request, item_id):
        self._item(request, item_id).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ResearchNoteListView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, project_id):
        project = get_object_or_404(ResearchProject, id=project_id, user=request.user)
        payload = request.data.copy()
        for relation in ("issue", "item"):
            relation_id = payload.get(relation)
            if relation_id:
                model = ResearchIssue if relation == "issue" else ResearchItem
                obj = get_object_or_404(model, id=relation_id, project=project)
                payload[relation] = obj.id
        serializer = ResearchNoteSerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        note = serializer.save(project=project)
        return Response(ResearchNoteSerializer(note).data, status=status.HTTP_201_CREATED)


class SavedSearchListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, project_id):
        project = get_object_or_404(ResearchProject, id=project_id, user=request.user)
        return Response(SavedSearchSerializer(project.saved_searches.all(), many=True).data)

    def post(self, request, project_id):
        project = get_object_or_404(ResearchProject, id=project_id, user=request.user)
        serializer = SavedSearchSerializer(data={**request.data, "project": project.id})
        serializer.is_valid(raise_exception=True)
        saved = serializer.save(user=request.user, project=project)
        return Response(SavedSearchSerializer(saved).data, status=status.HTTP_201_CREATED)


class SavedSearchDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, search_id):
        saved = get_object_or_404(SavedSearch, id=search_id, user=request.user)
        saved.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ResearchAssistantView(APIView):
    """Analyse an explicit, bounded set of authoritative research records."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        query = str(request.data.get("query") or "").strip()
        if not query or len(query) > _MAX_CHAT_QUERY_CHARS:
            return Response(
                {"error": f"Query must contain 1–{_MAX_CHAT_QUERY_CHARS} characters."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        refs = request.data.get("sources") or []
        project_id = request.data.get("project_id")
        if project_id:
            project = get_object_or_404(ResearchProject, id=project_id, user=request.user)
            if not refs:
                refs = [
                    {"source_type": item.source_type, "source_id": item.source_id}
                    for item in project.items.all()[:12]
                ]
        resolved = resolve_source_references(refs)
        if not resolved:
            return Response(
                {"error": "Select at least one verified authority for this analysis."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        from .agents.runtime import get_chatbot

        result = get_chatbot().query(
            query,
            preferences=normalise_preferences(request.data.get("preferences") or {}),
            research_context=resolved,
            research_scope_only=True,
        )
        return Response({
            "response": result["response"],
            "sources": result.get("sources") or [],
            "task_type": result.get("task_type"),
            "selected_source_count": len(resolved),
        })


class ResearchProjectExportView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, project_id):
        project = get_object_or_404(
            ResearchProject.objects.prefetch_related("issues", "items", "notes"),
            id=project_id,
            user=request.user,
        )
        lines = [f"# {project.title}"]
        if project.research_question:
            lines.extend(["", "## Research question", "", project.research_question])
        if project.description:
            lines.extend(["", project.description])
        lines.extend(["", "## Authorities", ""])
        for item in project.items.all():
            stance = f" — {item.get_stance_display()}" if item.stance != "neutral" else ""
            lines.append(f"- {item.citation or item.title}{stance}")
            if item.note:
                lines.append(f"  - Note: {item.note}")
        if project.notes.exists():
            lines.extend(["", "## Notes", ""])
            lines.extend(f"- {note.body}" for note in project.notes.all())
        return Response({
            "filename": f"{project.title[:80] or 'research'}.md",
            "content_type": "text/markdown",
            "content": "\n".join(lines),
        })


class PlatformStatsView(APIView):
    """Public, honest platform numbers for the landing page.

    Everything here is counted live from the database — no invented figures.
    """
    permission_classes = []

    def get(self, request):
        from django.core.cache import cache

        key = 'public:platform-stats:v2'
        # Counts can lag updates by one minute; never cache user-specific data.
        cached = cache.get(key)
        if cached is not None:
            return Response(cached)

        cases = Case.objects.all()
        years = cases.aggregate(first=Min('year'), last=Max('year'))
        data = {
            "cases": cases.count(),
            "constitution_articles": ConstitutionProvision.objects.count(),
            "courts": cases.exclude(court_level__isnull=True).exclude(court_level="")
                           .values(v=Trim(Lower("court_level"))).distinct().count(),
            "legal_domains": cases.exclude(legal_domain__isnull=True).exclude(legal_domain="")
                                  .values(v=Trim(Lower("legal_domain"))).distinct().count(),
            "years": {"from": years['first'], "to": years['last']},
        }
        cache.set(key, data, 60)
        return Response(data)