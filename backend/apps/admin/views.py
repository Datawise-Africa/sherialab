"""
Admin dashboard views.

All analytics endpoints require ``is_superuser=True``. Feedback submission
only requires authentication. No endpoint returns user-identifying data
from the chat interaction or feedback tables.
"""

from datetime import timedelta

from django.db.models import Count, F, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.authentication.models import User

from . import logs
from .models import ChatInteraction, InteractionFeedback
from .permissions import IsSuperUser
from .serializers import (
    ChatInteractionDetailSerializer,
    ChatInteractionListSerializer,
    FeedbackSubmissionSerializer,
    InteractionFeedbackSerializer,
)


class ChatLogsPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100


def _parse_feedback_filter(value):
    """Normalise the ``feedback`` query param to one of: liked, disliked, none, any."""
    if not value:
        return 'any'
    value = str(value).strip().lower()
    if value in ('liked', 'like', 'true', '1'):
        return 'liked'
    if value in ('disliked', 'dislike', 'not_liked', 'false', '0'):
        return 'disliked'
    if value in ('none', 'no_feedback', 'null'):
        return 'none'
    return 'any'


RANGE_DAYS = (7, 30, 90)


def _range_days(value):
    """Normalise the ``days`` query param to one of the offered windows."""
    try:
        days = int(value)
    except (TypeError, ValueError):
        return RANGE_DAYS[0]
    return days if days in RANGE_DAYS else RANGE_DAYS[0]


class DashboardStatsView(APIView):
    """Aggregate metrics for the admin overview page."""

    permission_classes = [IsSuperUser]

    def get(self, request):
        total_queries = ChatInteraction.objects.count()
        total_feedback = InteractionFeedback.objects.count()
        total_likes = InteractionFeedback.objects.filter(liked=True).count()
        total_dislikes = InteractionFeedback.objects.filter(liked=False).count()

        ratio = None
        if total_feedback:
            ratio = round(total_likes / total_feedback, 4)

        # The window the caller asked for, defaulting to a week.
        days = _range_days(request.query_params.get('days'))
        today = timezone.localdate()
        start = today - timedelta(days=days - 1)

        queries_per_day_qs = (
            ChatInteraction.objects
            .filter(created_at__date__gte=start)
            .extra(select={'day': "DATE(created_at)"})
            .values('day')
            .annotate(count=Count('id'))
            .order_by('day')
        )
        feedback_per_day_qs = (
            InteractionFeedback.objects
            .filter(created_at__date__gte=start)
            .extra(select={'day': "DATE(created_at)"})
            .values('day', 'liked')
            .annotate(count=Count('id'))
            .order_by('day')
        )

        queries_per_day = [
            {'date': str(row['day']), 'count': row['count']}
            for row in queries_per_day_qs
        ]
        feedback_per_day = {}
        for row in feedback_per_day_qs:
            day = str(row['day'])
            bucket = feedback_per_day.setdefault(day, {'date': day, 'likes': 0, 'dislikes': 0})
            if row['liked']:
                bucket['likes'] = row['count']
            else:
                bucket['dislikes'] = row['count']
        feedback_trends = sorted(feedback_per_day.values(), key=lambda r: r['date'])

        return Response({
            'total_queries': total_queries,
            'total_feedback': total_feedback,
            'total_likes': total_likes,
            'total_dislikes': total_dislikes,
            'feedback_ratio': ratio,
            'queries_per_day': queries_per_day,
            'feedback_trends': feedback_trends,
            # Echoed so the client labels the charts with the window it got,
            # not the one it asked for.
            'days': days,
            'start_date': str(start),
            'end_date': str(today),
        })


class UsersOverviewView(APIView):
    """
    Aggregate user counts only — no per-user data, no PII.

    Exposes totals so admins can see how many accounts exist without
    breaking the anonymity of chat interactions.
    """

    permission_classes = [IsSuperUser]

    def get(self, request):
        total = User.objects.count()
        active = User.objects.filter(is_active=True).count()
        verified = User.objects.filter(is_verified=True).count()
        superusers = User.objects.filter(is_superuser=True).count()

        return Response({
            'total_users': total,
            'active_users': active,
            'verified_users': verified,
            'superusers': superusers,
        })


# Ordering is a whitelist: the value names an intent, so no caller can order by
# an arbitrary column (or a related one, which would join the whole table).
CHAT_LOG_ORDERINGS = {
    'newest': ('-created_at',),
    'oldest': ('created_at',),
    'liked': (F('feedback__liked').desc(nulls_last=True), '-created_at'),
    'disliked': (F('feedback__liked').asc(nulls_last=True), '-created_at'),
}


def _parse_ordering(value):
    """Normalise the ``ordering`` query param, defaulting to newest first."""
    key = str(value or '').strip().lower()
    return CHAT_LOG_ORDERINGS.get(key, CHAT_LOG_ORDERINGS['newest'])


class ChatLogsListView(APIView):
    """
    Paginated list of anonymous chat interactions.

    Query params:
        q            - substring matched against query OR response
        date_from    - inclusive ISO date (YYYY-MM-DD)
        date_to      - inclusive ISO date (YYYY-MM-DD)
        feedback     - liked | disliked | none | any (default any)
        ordering     - newest | oldest | liked | disliked (default newest)
        session_id   - exact UUID match
        page         - page number (default 1)
        page_size    - items per page (default 20, max 100)
    """

    permission_classes = [IsSuperUser]
    pagination_class = ChatLogsPagination

    def get(self, request):
        qs = ChatInteraction.objects.select_related('feedback').all()

        q = (request.query_params.get('q') or '').strip()
        if q:
            qs = qs.filter(Q(query__icontains=q) | Q(response__icontains=q))

        date_from = request.query_params.get('date_from')
        if date_from:
            parsed = parse_date(date_from)
            if parsed:
                qs = qs.filter(created_at__date__gte=parsed)

        date_to = request.query_params.get('date_to')
        if date_to:
            parsed = parse_date(date_to)
            if parsed:
                qs = qs.filter(created_at__date__lte=parsed)

        session_id = request.query_params.get('session_id')
        if session_id:
            qs = qs.filter(session_id=session_id)

        feedback_filter = _parse_feedback_filter(request.query_params.get('feedback'))
        if feedback_filter == 'liked':
            qs = qs.filter(feedback__liked=True)
        elif feedback_filter == 'disliked':
            qs = qs.filter(feedback__liked=False)
        elif feedback_filter == 'none':
            qs = qs.filter(feedback__isnull=True)

        qs = qs.order_by(*_parse_ordering(request.query_params.get('ordering')))

        paginator = self.pagination_class()
        page = paginator.paginate_queryset(qs, request, view=self)
        serializer = ChatInteractionListSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class ChatLogDetailView(APIView):
    """Full anonymous interaction detail including feedback."""

    permission_classes = [IsSuperUser]

    def get(self, request, interaction_id):
        interaction = get_object_or_404(
            ChatInteraction.objects.select_related('feedback'),
            id=interaction_id,
        )
        serializer = ChatInteractionDetailSerializer(interaction)
        return Response(serializer.data)


class InteractionFeedbackView(APIView):
    """
    Submit feedback for an interaction.

    POST body: {"liked": true | false}

    Authenticated users only. Feedback is stored WITHOUT any user reference —
    the authenticated check is only to prevent unauthenticated spam.
    Only one feedback entry is allowed per interaction; resubmission returns
    409 CONFLICT.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request, interaction_id):
        interaction = get_object_or_404(ChatInteraction, id=interaction_id)

        serializer = FeedbackSubmissionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        liked = serializer.validated_data['liked']

        if InteractionFeedback.objects.filter(interaction=interaction).exists():
            return Response(
                {'error': 'Feedback already submitted for this interaction.'},
                status=status.HTTP_409_CONFLICT,
            )

        feedback = InteractionFeedback.objects.create(
            interaction=interaction,
            liked=liked,
        )
        return Response(
            InteractionFeedbackSerializer(feedback).data,
            status=status.HTTP_201_CREATED,
        )


class SystemLogsView(APIView):
    """
    GET /api/admin/system-logs/

    The server's own log, for an administrator who needs to know whether
    anything is wrong without opening a shell.

    Query params:
        source    - audit | debug (default audit)
        level     - repeatable; ERROR, WARNING, INFO, DEBUG…
        q         - substring of the message, logger or origin
        page      - page number (default 1)
        page_size - entries per page (default 50, max 200)

    Every entry carries a `severity` of error / warning / ok, which is what the
    page colours: an administrator should see a red line before they read one.
    """

    permission_classes = [IsAuthenticated, IsSuperUser]

    MAX_PAGE_SIZE = 200

    def get(self, request):
        source = request.query_params.get('source') or logs.DEFAULT_SOURCE
        if source not in logs.SOURCES:
            return Response(
                {
                    'detail': "Unknown log source.",
                    'sources': sorted(logs.SOURCES),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        entries, truncated = logs.read_entries(
            source,
            levels=request.query_params.getlist('level'),
            search=request.query_params.get('q', ''),
        )

        page_size = self._bounded(request.query_params.get('page_size'), 50)
        page = max(self._bounded(request.query_params.get('page'), 1), 1)
        start = (page - 1) * page_size

        return Response({
            'source': source,
            'sources': sorted(logs.SOURCES),
            'count': len(entries),
            'page': page,
            'page_size': page_size,
            # The tail is a window on a file that keeps growing, so the page
            # says so rather than implying the log begins where we started
            # reading.
            'truncated': truncated,
            'severity_counts': logs.counts_by_severity(entries),
            'results': entries[start:start + page_size],
        })

    def _bounded(self, raw, default):
        try:
            value = int(raw)
        except (TypeError, ValueError):
            return default
        return min(value, self.MAX_PAGE_SIZE) if value > 0 else default
