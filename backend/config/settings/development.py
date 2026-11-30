from .base import *  # NOSONAR

DEBUG = True

ALLOWED_HOSTS = ["*"]

INSTALLED_APPS += ['debug_toolbar']
MIDDLEWARE.insert(
    MIDDLEWARE.index('django.contrib.sessions.middleware.SessionMiddleware'),
    'debug_toolbar.middleware.DebugToolbarMiddleware',
)

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
        },
    },
    'root': {
        'handlers': ['console'],
        'level': 'DEBUG',
    },
    # These clients log complete request payloads at DEBUG, including legal
    # questions, retrieved judgments and attached-document text. Keep useful
    # application debugging without leaking prompts or flooding the terminal.
    'loggers': {
        **{
            name: {
                'handlers': ['console'],
                'level': 'WARNING',
                'propagate': False,
            }
            for name in (
                'groq', 'httpcore', 'httpx', 'huggingface_hub',
                'sentence_transformers', 'chromadb',
            )
        },
        # See production.py: disabled chromadb telemetry still logs errors.
        'chromadb.telemetry.product.posthog': {
            'handlers': ['console'],
            'level': 'CRITICAL',
            'propagate': False,
        },
    },
}