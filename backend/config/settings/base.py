import os
from datetime import timedelta
from pathlib import Path

from decouple import config

# Build paths inside the project like this: BASE_DIR / 'subdir'.
# This file lives at config/settings/base.py, so the project root is three
# levels up from __file__.
BASE_DIR = Path(__file__).resolve().parent.parent.parent


# ---------------------------------------------------------------------------
# Core secrets / env
# ---------------------------------------------------------------------------

SECRET_KEY = config('SECRET_KEY')
FIELD_ENCRYPTION_KEY = config('FIELD_ENCRYPTION_KEY', default='')
FRONTEND_URL = config('FRONTEND_URL', default='')

DB_NAME = config('DB_NAME')
DB_USER = config('DB_USER')
DB_PASSWORD = config('DB_PASSWORD')
DB_HOST = config('DB_HOST')
DB_PORT = config('DB_PORT', default='')


# ---------------------------------------------------------------------------
# Application definition
# ---------------------------------------------------------------------------

INSTALLED_APPS = [
    # My apps
    'apps.authentication.apps.AuthenticationConfig',
    'apps.chatbot.apps.ChatbotConfig',
    'apps.admin.apps.AdminConfig',
    'apps.marketplace.apps.MarketplaceConfig',

    # Third-party apps
    'rest_framework',
    'corsheaders',
    'drf_yasg',

    # Django apps
    'django.contrib.postgres',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
]

SWAGGER_SETTINGS = {
    'SECURITY_DEFINITIONS': {
        'Bearer': {
            'type': 'apiKey',
            'name': 'Authorization',
            'in': 'header',
        },
    },
}
SWAGGER_USE_COMPAT_RENDERERS = False

MIDDLEWARE = [
    'config.timing.RequestTimingMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

INTERNAL_IPS = ['127.0.0.1']

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'


# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql_psycopg2',
        'NAME': DB_NAME,
        'USER': DB_USER,
        'PASSWORD': DB_PASSWORD,
        'HOST': DB_HOST,
        'PORT': DB_PORT,
        # Avoid opening a new PostgreSQL connection on every web request.
        'CONN_MAX_AGE': config('DB_CONN_MAX_AGE', default=60, cast=int),
        'CONN_HEALTH_CHECKS': True,
    },
}


# ---------------------------------------------------------------------------
# Password validation
# ---------------------------------------------------------------------------

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]


# ---------------------------------------------------------------------------
# Internationalization
# ---------------------------------------------------------------------------

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Africa/Nairobi'
USE_I18N = True
USE_TZ = True


# ---------------------------------------------------------------------------
# Static / media
# ---------------------------------------------------------------------------

STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# Private uploads — marketplace verification documents (practising certificates,
# IDs, firm registration papers).
#
# This must stay OUTSIDE MEDIA_ROOT. config/urls.py mounts
# django.views.static.serve on MEDIA_ROOT with no authentication, so anything
# under it is readable by anyone who has the path. Files here have no public URL
# at all and are reachable only through an authorised download view.
# See apps/marketplace/storage.py.
# The `or` matters: decouple returns '' for a key that is present but blank in
# .env, and Path('') would silently resolve to the current working directory.
PRIVATE_MEDIA_ROOT = Path(
    config('PRIVATE_MEDIA_ROOT', default='') or str(BASE_DIR / 'private_media')
)

# Chat document uploads — originals of files users attach to chat messages.
# Leave the bucket blank to keep them on local disk under PRIVATE_MEDIA_ROOT
# (development). Set it in production to store them in a private
# S3 bucket (AWS: dev-sheria-africa / sheria-africa).
# See apps/chatbot/storage.py.
CHAT_DOCUMENTS_S3_BUCKET = config('CHAT_DOCUMENTS_S3_BUCKET', default='')
CHAT_DOCUMENTS_S3_REGION = config('CHAT_DOCUMENTS_S3_REGION', default='')
# Blank for AWS S3. For DigitalOcean Spaces: https://<region>.digitaloceanspaces.com
CHAT_DOCUMENTS_S3_ENDPOINT_URL = config('CHAT_DOCUMENTS_S3_ENDPOINT_URL', default='')
CHAT_DOCUMENTS_S3_ACCESS_KEY_ID = config('CHAT_DOCUMENTS_S3_ACCESS_KEY_ID', default='')
CHAT_DOCUMENTS_S3_SECRET_ACCESS_KEY = config('CHAT_DOCUMENTS_S3_SECRET_ACCESS_KEY', default='')

# How much document text (characters, across every document in a conversation)
# is sent to the model on each turn. Documents stay attached for the whole
# conversation; when they exceed this, the newest are kept and the oldest drop.
CHAT_DOCUMENT_CONTEXT_CHARS = config('CHAT_DOCUMENT_CONTEXT_CHARS', default=40_000, cast=int)

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

AUTH_USER_MODEL = 'authentication.User'


# ---------------------------------------------------------------------------
# DRF / JWT
# ---------------------------------------------------------------------------

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    'EXCEPTION_HANDLER': 'utils.general.error_handler.custom_exception_handler',
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
    # Scoped only — no global default, so nothing silently starts throttling.
    # `application_submit` covers the one unauthenticated endpoint that creates
    # work in a human queue and emails two people per call.
    'DEFAULT_THROTTLE_RATES': {
        'application_submit': '5/hour',
    },
}

# ---------------------------------------------------------------------------
# Anonymous free-usage quota
# ---------------------------------------------------------------------------
# Anonymous (signed-out) visitors get a small free daily allowance on the two
# public features; past it they must create an account. Enforced in
# apps/chatbot/throttling.py against a per-device id AND the client IP.
#
#   device -> the real PER-PERSON limit. The frontend generates a random id,
#             stores it in localStorage, and sends it as the X-Anon-Id header
#             (works regardless of frontend/API domain — no third-party cookie).
#   ip     -> a lenient backstop only. Many real users share one IP (homes,
#             offices, mobile-carrier NAT covering thousands of phones), so this
#             is intentionally far higher than the device cap — it exists only
#             to stop a single machine clearing its storage over and over.
#
# The device caps are env-tunable because they are a product decision that gets
# revisited (how much to give away before asking for an account), not a
# constant. The IP backstops stay in code — they are a safety valve, and a
# deploy that lowers one by accident locks out a whole office.
# Shared with the frontend's `/bff/*` proxy, which is the only thing that may
# name a visitor's IP on their behalf (`X-Client-Ip`). Unset, the header is
# ignored and every browser counts as the proxy machine — which is one shared
# bucket for the whole site, so this is set in every deployed environment.
BFF_PROXY_SECRET = config('BFF_PROXY_SECRET', default='')

FREE_DAILY_QUOTA = {
    'chat': {
        'device': config('FREE_CHAT_LIMIT', default=3, cast=int),
        'ip': 60,
    },
    'search': {
        'device': config('FREE_SEARCH_LIMIT', default=5, cast=int),
        'ip': 200,
    },
}

# Counters need a backend shared across all Gunicorn workers (per-process
# LocMemCache would give each worker its own count). A DB-backed cache table
# avoids adding Redis as a Python dependency; run `manage.py createcachetable`
# once after deploy. Swap to django-redis later with no code changes.
# Reuse Redis when available: quotas, throttles and search facets must be
# shared across gunicorn workers. Keep the historical DB cache for deployments
# without Redis; tests replace it with an isolated in-memory cache.
CACHE_URL = config('CACHE_URL', default='')
CACHES = {
    'default': (
        {
            'BACKEND': 'django.core.cache.backends.redis.RedisCache',
            'LOCATION': CACHE_URL,
            'KEY_PREFIX': 'sheria',
        } if CACHE_URL else {
            'BACKEND': 'django.core.cache.backends.db.DatabaseCache',
            'LOCATION': 'dw_cache_table',
        }
    )
}

SIMPLE_JWT = {
    'ALGORITHM': 'HS512',
    'AUTH_HEADER_TYPES': ('Bearer',),
    'ACCESS_TOKEN_LIFETIME': timedelta(days=1),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    'ROTATE_REFRESH_TOKENS': False,
    'BLACKLIST_AFTER_ROTATION': True,
    'UPDATE_LAST_LOGIN': True,
}


# ---------------------------------------------------------------------------
# CORS / CSRF
# ---------------------------------------------------------------------------

CORS_ALLOW_CREDENTIALS = True

CORS_ALLOWED_ORIGINS = [
    'https://datawise.africa',
    'https://datawiseafrica.com',
    'https://datalab.datawiseafrica.com',
    'http://localhost:5173',
    'http://localhost:5174',
    'http://localhost:3000',
    'http://localhost:8000',
    'https://backend.datawise.africa',
    'https://backend.datawiseafrica.com',
    'https://sheria.africa',
    'https://sheria.datawiseafrica.com',
    'https://sherialab.com',
]

CORS_ALLOW_HEADERS = [
    'Content-Type',
    'Access-Control-Allow-Origin',
    'Access-Control-Allow-Methods',
    'Access-Control-Allow-Headers',
    'Origin',
    'X-Requested-With',
    'Accept',
    'Authorization',
    'Access-Control-Allow-Credentials',
    # Anonymous per-device id for the free-usage quota (apps/chatbot/throttling).
    'X-Anon-Id',
    # Marks a genuine user-initiated search so only those count (not dashboards).
    'X-Search-Intent',
]

# Allow the future SheriaLab hostname without a code deploy; only put trusted
# origins here. CORS is not an authentication mechanism.
CORS_ALLOWED_ORIGINS += [
    origin.strip() for origin in config('CORS_EXTRA_ORIGINS', default='').split(',')
    if origin.strip()
]

CORS_ALLOW_METHODS = [
    'GET',
    'PUT',
    'POST',
    'DELETE',
    'PATCH',
    'OPTIONS',
]

CSRF_TRUSTED_ORIGINS = [
    'https://gpt.datawiseafrica.com',
    'https://sheria.datawiseafrica.com',
]


CSRF_TRUSTED_ORIGINS += [
    origin.strip() for origin in config('CSRF_EXTRA_TRUSTED_ORIGINS', default='').split(',')
    if origin.strip()
]

# ---------------------------------------------------------------------------
# Authentication backends
# ---------------------------------------------------------------------------

AUTHENTICATION_BACKENDS = [
    'django.contrib.auth.backends.ModelBackend',
    'apps.authentication.backends.EmailAuthenticationBackend',
]


# ---------------------------------------------------------------------------
# Email (SMTP)
# ---------------------------------------------------------------------------

# Gmail configuration.
#
# The backend is configurable so local development can point at the console
# backend and print emails instead of sending them. It was previously
# hardcoded to SMTP, which meant any local run with credentials in .env sent
# real mail — including test traffic.
EMAIL_BACKEND = config(
    'EMAIL_BACKEND',
    default='django.core.mail.backends.smtp.EmailBackend',
)
EMAIL_HOST = config('EMAIL_HOST', cast=str, default=None)
EMAIL_PORT = config('EMAIL_PORT', cast=str, default='587')
EMAIL_HOST_USER = config('EMAIL_HOST_USER', cast=str, default=None)
EMAIL_HOST_PASSWORD = config('EMAIL_HOST_PASSWORD', cast=str, default=None)
EMAIL_USE_TLS = config('EMAIL_USE_TLS', cast=bool, default=True)
EMAIL_USE_SSL = config('EMAIL_USE_SSL', cast=bool, default=False)

DEFAULT_FROM_EMAIL = config('EMAIL_HOST_USER', default='noreply@example.com')

OTP_EXPIRY_MINUTES = config('OTP_EXPIRY_MINUTES', default=15, cast=int)


# ---------------------------------------------------------------------------
# Celery
# ---------------------------------------------------------------------------

CELERY_BROKER_URL = config('CELERY_BROKER_URL', default='redis://localhost:6379/0')
CELERY_RESULT_BACKEND = config('CELERY_RESULT_BACKEND', default='redis://localhost:6379/0')
CELERY_ACCEPT_CONTENT = ['application/json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TIMEZONE = TIME_ZONE


# ---------------------------------------------------------------------------
# Logging paths
# ---------------------------------------------------------------------------

LOG_DIR = BASE_DIR / 'logs'
DEBUG_LOG_PATH = LOG_DIR / 'debug.log'
AUDIT_LOG_PATH = LOG_DIR / 'audit.log'

if not os.path.exists(LOG_DIR):
    os.mkdir(LOG_DIR)

for _log_path in (DEBUG_LOG_PATH, AUDIT_LOG_PATH):
    if not os.path.exists(_log_path):
        open(_log_path, 'a').close()