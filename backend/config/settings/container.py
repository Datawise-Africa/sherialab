"""Production Django behavior with an explicit localhost-only HTTP override.

Do not set LOCAL_HTTP=true on a publicly accessible environment.
"""
from decouple import config

from .production import *  # noqa: F403,F401

if config('LOCAL_HTTP', default=False, cast=bool):
    SECURE_SSL_REDIRECT = False
    SECURE_HSTS_SECONDS = 0
    SECURE_HSTS_INCLUDE_SUBDOMAINS = False
    SECURE_HSTS_PRELOAD = False
    SESSION_COOKIE_SECURE = False
    CSRF_COOKIE_SECURE = False
    CSRF_TRUSTED_ORIGINS += ['http://localhost:3000', 'http://127.0.0.1:3000']
