try:
    from .celery import app as celery_app
except ModuleNotFoundError:
    # Celery is optional — don't block Django boot if it isn't installed.
    celery_app = None

__all__ = ('celery_app',)
