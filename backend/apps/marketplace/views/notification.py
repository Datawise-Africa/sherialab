"""
Notification feed endpoints (spec §52).

The feed is the primary channel and email the courtesy copy, not the reverse:
email delivery here has no queue and no retry, so a notification that failed to
send still has to be findable. That is what these endpoints are for.

Still polled — there is no broker in this repo, so `unread_count` is what the
frontend badge reads on page load. The shape is deliberately the same as the
request inbox and conversation list, both of which already work this way.
"""

from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.marketplace.models import Notification
from apps.marketplace.serializers import NotificationSerializer

from .public import MarketplacePagination


class NotificationListView(ListAPIView):
    """
    GET /api/marketplace/notifications/?unread=true

    Newest first — unlike the moderation queue, this is a feed, and the most
    recent thing that happened is the one someone came to see.
    """

    permission_classes = [IsAuthenticated]
    serializer_class = NotificationSerializer
    pagination_class = MarketplacePagination

    def get_queryset(self):
        queryset = Notification.objects.for_user(self.request.user)
        if self.request.query_params.get('unread') == 'true':
            queryset = queryset.unread()
        return queryset

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        # The badge number, alongside the page. It ignores `?unread=` so the
        # count stays truthful while the list is filtered — same contract as
        # `pending_count` on the request inbox.
        response.data['unread_count'] = (
            Notification.objects.for_user(request.user).unread().count()
        )
        return response


class NotificationReadView(APIView):
    """
    POST /api/marketplace/notifications/read/            mark everything read
    POST /api/marketplace/notifications/<id>/read/       mark one read

    Idempotent in both forms: re-marking a read notification leaves its
    original `read_at` alone rather than moving the timestamp.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request, notification_id=None):
        queryset = Notification.objects.for_user(request.user)

        if notification_id:
            notification = queryset.filter(pk=notification_id).first()
            # 404 rather than 403 — consistent with the rest of the marketplace,
            # where confirming an id exists is itself a disclosure.
            if not notification:
                raise NotFound("Notification not found.")
            notification.mark_read()
        else:
            queryset.mark_all_read()

        return Response(
            {'unread_count': queryset.unread().count()},
            status=status.HTTP_200_OK,
        )
