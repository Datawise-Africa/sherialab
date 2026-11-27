"""Durable marketplace background work."""

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail


@shared_task(autoretry_for=(Exception,), retry_backoff=True, retry_jitter=True, max_retries=5)
def deliver_marketplace_email(subject, body, recipients):
    send_mail(
        subject=subject,
        message=body,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=list(recipients),
        fail_silently=False,
    )


@shared_task(autoretry_for=(Exception,), retry_backoff=True, retry_jitter=True, max_retries=5)
def deliver_notification_email(notification_id):
    from .models import Notification

    notification = Notification.objects.select_related('recipient').filter(pk=notification_id).first()
    if notification is None or notification.email_sent or not notification.recipient.email:
        return
    base = (getattr(settings, 'FRONTEND_URL', '') or '').rstrip('/')
    link = f"{base}{notification.link}" if base and notification.link else notification.link
    lines = [notification.body or notification.title]
    if link:
        lines.append(f"\n{link}")
    lines.append('\n— The Sheria Africa team')
    deliver_marketplace_email.run(notification.title, '\n'.join(lines), [notification.recipient.email])
    Notification.objects.filter(pk=notification.pk).update(email_sent=True)