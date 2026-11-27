from django.core.management.base import BaseCommand
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from datetime import timedelta

from apps.marketplace.models import (
    LegalRequest, Message, RequestStatus, VerificationStatus,
)


class Command(BaseCommand):
    help = 'Expire stale marketplace records; optionally redact old closed-matter content.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--purge-content',
            action='store_true',
            help='Redact sensitive content from closed matters older than MARKETPLACE_RETENTION_DAYS.',
        )
        parser.add_argument('--dry-run', action='store_true')

    @transaction.atomic
    def handle(self, *args, **options):
        now = timezone.now()
        expiring_requests = LegalRequest.objects.filter(
            status=RequestStatus.PENDING, expires_at__lte=now,
        )

        from apps.marketplace.models import FirmProfile, LawyerProfile
        expiring_profiles = []
        for model in (LawyerProfile, FirmProfile):
            expiring_profiles.append(model.objects.filter(
                verification_status=VerificationStatus.VERIFIED,
                verification_expires_at__lte=now,
            ))

        requests = expiring_requests.count()
        verifications = sum(queryset.count() for queryset in expiring_profiles)
        redacted = 0
        messages_redacted = 0
        if options['purge_content']:
            cutoff = now - timedelta(days=settings.MARKETPLACE_RETENTION_DAYS)
            old_closed = LegalRequest.objects.filter(
                status__in=[RequestStatus.COMPLETED, RequestStatus.DECLINED, RequestStatus.CANCELLED],
                updated_at__lte=cutoff,
            ).exclude(description='[redacted after retention period]')
            redacted = old_closed.count()
            old_messages = Message.objects.filter(
                conversation__legal_request__in=old_closed,
            )
            messages_redacted = old_messages.count()

        if not options['dry_run']:
            expiring_requests.update(status=RequestStatus.EXPIRED, updated_at=now)
            for queryset in expiring_profiles:
                queryset.update(
                    verification_status=VerificationStatus.EXPIRED,
                    verified_badge_active=False,
                    updated_at=now,
                )
            if options['purge_content']:
                for message in old_messages.iterator(chunk_size=250):
                    if message.attachment:
                        message.attachment.delete(save=False)
                    message.content = '[redacted after retention period]'
                    message.attachment = ''
                    message.attachment_filename = ''
                    message.save(update_fields=['content', 'attachment', 'attachment_filename'])
                old_closed.update(
                    description='[redacted after retention period]',
                    opposing_parties='', contact_phone='', accessibility_needs='',
                    ai_summary='', updated_at=now,
                )
        self.stdout.write(self.style.SUCCESS(
            f"{'Would expire' if options['dry_run'] else 'Expired'} {requests} requests and "
            f"{verifications} verifications; {'would redact' if options['dry_run'] else 'redacted'} "
            f"{redacted} old matters and {messages_redacted} messages."
        ))