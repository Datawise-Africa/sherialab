import os
import sys

from .base import *  # NOSONAR

DEBUG = True
IS_LOCAL_DEV = True

WEBSITE_URL = 'http://localhost:8000'
FRONTEND_URL = 'http://localhost:3000'

if 'pytest' in sys.argv:
    INSTALLED_APPS = [app for app in INSTALLED_APPS if app != 'debug_toolbar']

RUNNING_TESTS = os.environ.get('RUNNING_TESTS', 'True')

# Tests run on PostgreSQL, not SQLite.
#
# Case search is built on a `tsvector` column, a GIN index, `websearch_to_tsquery`
# and trigram operators, and the marketplace leans on Postgres behaviour too.
# None of that exists in SQLite, so a SQLite test database could not even apply
# the migrations, let alone catch a search regression. `DATABASES` is inherited
# from base with only the test database name overridden, so tests exercise the
# same engine production does.
DATABASES['default']['TEST'] = {'NAME': f"test_{DATABASES['default']['NAME']}"}

CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True

# Capture outbound email in `django.core.mail.outbox` instead of hitting SMTP.
EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'

PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']

LOGGING = {
    'version': 1,
    'disable_existing_loggers': True,
}

# The free-usage counters live in a DB-backed cache whose table is created by
# `manage.py createcachetable`, not by a migration — so it does not exist in a
# freshly built test database, and a test that touches the cache would either
# error or (worse, when the table is found) clear the counters real visitors
# are being measured against. Tests get their own in-memory cache, which is
# also faster and isolated per process.
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
        'LOCATION': 'sheria-tests',
    }
}

# Throttling is off by default in tests, and switched back on by the one test
# module that covers it.
#
# The rate is per hour, and the counter lives in the cache above — which is one
# object for the whole test process, not one per test. So the sixth application
# any test posted got a 429 meant for the test before it, and 45 tests that
# never mentioned throttling failed on it. Rates are read through
# `SimpleRateThrottle.THROTTLE_RATES`, a dict bound at import; the throttle
# test patches that dict rather than these settings, which are long since read
# by then.
REST_FRAMEWORK = {
    **REST_FRAMEWORK,
    'DEFAULT_THROTTLE_RATES': {
        scope: None for scope in REST_FRAMEWORK['DEFAULT_THROTTLE_RATES']
    },
}

# Chat documents always go to local disk in tests. A developer's .env names the
# real dev bucket, and without this every test run uploaded files into it.
CHAT_DOCUMENTS_S3_BUCKET = ''
