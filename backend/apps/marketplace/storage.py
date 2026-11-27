"""
Private storage for marketplace verification documents (spec §96).

Why this exists: `config/urls.py` mounts `django.views.static.serve` on
MEDIA_ROOT with no authentication, in every environment. Anything written under
MEDIA_ROOT is therefore world-readable to anyone who can guess or obtain the
path. Verification documents — practising certificates, IDs, firm registration
papers — must never be reachable that way.

Files stored here live outside MEDIA_ROOT and have no public URL at all. Serving
them requires an authenticated, authorisation-checked view.
"""

import os

from django.conf import settings
from django.core.files.storage import FileSystemStorage


class PrivateMediaStorage(FileSystemStorage):
    """
    Filesystem storage rooted at PRIVATE_MEDIA_ROOT that refuses to produce URLs.

    `url()` is overridden rather than left to `base_url=None`, which does NOT do
    what it looks like it does: Django's `FileSystemStorage.base_url` is a
    cached_property that falls back to `settings.MEDIA_URL` when unset, so a
    None base_url would hand back a perfectly ordinary `/media/...` path — the
    exact public route this class exists to avoid.

    Raising means any template or serializer that reaches for `.url` on a
    verification document fails loudly in development instead of quietly
    publishing it. Serving these files requires an authorised download view.

    `location` is resolved on every access rather than captured in __init__.
    The module-level instance below is built at import time, so a baked-in path
    would ignore any later change to the setting — which silently defeats
    `override_settings(PRIVATE_MEDIA_ROOT=...)` in tests and writes real uploads
    into whatever directory happened to be configured at import.
    """

    # Plain properties deliberately shadowing FileSystemStorage's
    # cached_property versions, so nothing is memoised.
    @property
    def base_location(self):
        return settings.PRIVATE_MEDIA_ROOT

    @property
    def location(self):
        return os.path.abspath(self.base_location)

    def url(self, name):
        raise ValueError(
            "Private marketplace files have no public URL. Serve them through an "
            "authenticated, authorisation-checked download view."
        )


private_media_storage = PrivateMediaStorage()


def get_private_storage():
    """
    Storage callable for `FileField(storage=...)`.

    A callable rather than the instance: Django serialises a storage *instance*
    into the migration with its `location` baked in, which would pin every
    environment to whatever PRIVATE_MEDIA_ROOT was set to on the machine that
    generated the migration. A callable is recorded as an import reference and
    resolved at runtime instead.
    """
    return private_media_storage
