from django.core.exceptions import ImproperlyConfigured

from .base import *  # NOSONAR

DEBUG = False

ALLOWED_HOSTS = [
    host.strip()
    for host in config(
        'ALLOWED_HOSTS',
        default=(
            '127.0.0.1,localhost,64.23.234.152,'
            'gpt.datawiseafrica.com,sheria.datawiseafrica.com'
        ),
    ).split(',')
    if host.strip()
]

INSTALLED_APPS += ['whitenoise.runserver_nostatic']
MIDDLEWARE.insert(
    MIDDLEWARE.index('django.middleware.security.SecurityMiddleware') + 1,
    'whitenoise.middleware.WhiteNoiseMiddleware',
)

# TLS terminates at the reverse proxy. It must set X-Forwarded-Proto so Django
# can distinguish the original HTTPS request and avoid redirect loops.
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SECURE_SSL_REDIRECT = config('SECURE_SSL_REDIRECT', default=True, cast=bool)
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = config('SECURE_HSTS_SECONDS', default=31536000, cast=int)
SECURE_HSTS_INCLUDE_SUBDOMAINS = config(
    'SECURE_HSTS_INCLUDE_SUBDOMAINS', default=False, cast=bool
)
SECURE_HSTS_PRELOAD = config('SECURE_HSTS_PRELOAD', default=False, cast=bool)


# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,

    'formatters': {
        'verbose': {
            'format': '[{asctime}] {levelname} {name} ({module}:{lineno}) — {message}',
            'style': '{',
        },
    },

    'handlers': {
        'debug_file': {
            'level': 'DEBUG',
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': DEBUG_LOG_PATH,
            'maxBytes': 1024 * 1024 * 5,
            'backupCount': 5,
            'formatter': 'verbose',
        },
        'audit_file': {
            'level': 'INFO',
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': AUDIT_LOG_PATH,
            'maxBytes': 1024 * 1024 * 10,
            'backupCount': 5,
            'formatter': 'verbose',
        },
    },

    'loggers': {
        'django': {
            'handlers': ['debug_file'],
            'level': 'INFO',
            'propagate': True,
        },
        'audit': {
            'handlers': ['audit_file'],
            'level': 'INFO',
            'propagate': False,
        },
        **{
            name: {
                'handlers': ['debug_file'],
                'level': 'WARNING',
                'propagate': False,
            }
            for name in (
                'groq', 'httpcore', 'httpx', 'huggingface_hub',
                'sentence_transformers', 'chromadb',
            )
        },
        # Telemetry is disabled (ANONYMIZED_TELEMETRY=False), but chromadb 0.6
        # still calls posthog>=6 with a removed signature and logs an ERROR per
        # client/collection call. Nothing is sent; this only drops the noise.
        'chromadb.telemetry.product.posthog': {
            'handlers': ['debug_file'],
            'level': 'CRITICAL',
            'propagate': False,
        },
    },
}

# Container logs should go to stdout/stderr, not per-process local files.
# The existing file handlers stay unchanged on non-container installations.
if config('LOG_TO_CONSOLE', default=False, cast=bool):
    LOGGING['handlers'] = {
        'console': {
            'class': 'logging.StreamHandler',
            'level': 'INFO',
            'formatter': 'verbose',
        },
    }
    for logger_config in LOGGING['loggers'].values():
        logger_config['handlers'] = ['console']
