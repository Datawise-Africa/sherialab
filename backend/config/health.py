"""Lightweight liveness/readiness, no external model calls or data disclosure."""
from django.conf import settings
from django.core.cache import cache
from django.db import connections
from django.http import JsonResponse


def live(request):
    return JsonResponse({'status': 'ok'})


def ready(request):
    try:
        with connections['default'].cursor() as cursor:
            cursor.execute('SELECT 1')
            cursor.fetchone()
        # When Redis is the quota/cache backend, it must be ready too.
        if getattr(settings, 'CACHE_URL', ''):
            cache.set('health:ready', 'ok', timeout=10)
            if cache.get('health:ready') != 'ok':
                raise RuntimeError('Cache not accepting writes')
    except Exception:
        # No credentials, database hostname or exception strings in response.
        return JsonResponse({'status': 'unavailable'}, status=503)
    return JsonResponse({'status': 'ok'})
