"""Notification feed serializer (spec §52)."""

from rest_framework import serializers

from apps.marketplace.models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    """
    One item in the feed.

    `link` is a frontend path, so the client can navigate straight there — a
    notification exists to take someone to a screen, and translating an API
    route into one would be the frontend's problem for no reason.

    `email_sent` is exposed so "were they actually told?" is answerable. There
    is no retry behind this, and a silent failure that nobody can see is worse
    than one that is visible.
    """

    kind_display = serializers.CharField(source='get_kind_display', read_only=True)

    class Meta:
        model = Notification
        fields = [
            'id', 'kind', 'kind_display', 'title', 'body', 'link',
            'is_read', 'read_at', 'email_sent', 'created_at',
        ]
        read_only_fields = fields
