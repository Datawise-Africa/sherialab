"""Free-usage quota for anonymous visitors.

Anonymous users get a small free daily allowance on the two public features —
the chatbot and case search — after which they must create an account. The
allowance is enforced against *two* keys with very different roles:

  * a per-device id — the real *per-person* limit. The frontend generates a
    random id, keeps it in ``localStorage``, and sends it as the ``X-Anon-Id``
    header. (A header, not a cookie, so it works whatever domains the frontend
    and API live on — no third-party-cookie blocking to worry about.)
  * the client's real IP address — a deliberately *lenient* backstop, set far
    higher than the device cap. Many legitimate users in Kenya share one IP
    (a household, an office, or mobile-carrier NAT covering thousands of
    phones), so the IP cap is NOT a per-person number — it only exists to stop
    a single machine clearing its storage over and over. It must stay high
    enough that a shared network never realistically reaches it.

A use is blocked when *either* counter reaches its cap. Counters are
date-stamped (``...:YYYYMMDD`` in the project timezone), so they reset at local
midnight automatically — no scheduled cleanup needed.

Authenticated users bypass all of this. Counting lives in Django's cache (a
DB-backed table here, shared across all Gunicorn workers); swapping the cache
backend to Redis later needs no change in this module.
"""

import re
import secrets

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

# Counters live a little over a day so a date-stamped key is always still
# present for the whole day it counts, then expires on its own.
_COUNTER_TTL_SECONDS = 60 * 60 * 36

# The frontend sends a random hex/uuid-ish token; accept only sane characters
# and a bounded length so a hostile header can't blow up cache keys.
_ANON_ID_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


def get_anon_id(request) -> str:
    """Return the per-device id from the ``X-Anon-Id`` header, or a placeholder.

    Anonymous clients without a (valid) id all share the ``"noheader"`` bucket,
    which still gets the per-device cap — so a client that simply omits the
    header gains nothing.
    """
    raw = (request.META.get("HTTP_X_ANON_ID") or "").strip()
    return raw if _ANON_ID_RE.match(raw) else "noheader"


def _ip_from_trusted_proxy(request) -> str:
    """The client IP asserted by our own frontend server, or ``""``.

    Since the frontend moved to a cookie session, the browser no longer talks
    to Django at all: it calls ``/bff/*`` on the React Router server, which
    proxies to here. Every visitor therefore arrives from the *same* machine,
    and no hop-counting scheme over ``X-Forwarded-For`` recovers the original
    client — the browser never sends that header, so whatever Nginx appends on
    the way in from the proxy is the proxy, not the visitor.

    So the proxy states the IP it saw outright, in ``X-Client-Ip``, and proves
    it is us with a shared secret in ``X-Proxy-Auth``. Without the secret the
    header is ignored entirely: a header anyone could set is a bucket anyone
    could rotate, which is the one thing this backstop exists to prevent.
    """
    secret = getattr(settings, "BFF_PROXY_SECRET", "")
    if not secret:
        return ""

    presented = request.META.get("HTTP_X_PROXY_AUTH", "")
    # Constant time: this compares a secret, and the timing of a plain ``==``
    # leaks how much of it a guesser has right.
    if not presented or not secrets.compare_digest(presented, secret):
        return ""

    return (request.META.get("HTTP_X_CLIENT_IP", "") or "").strip()


def get_client_ip(request) -> str:
    """Return the real visitor IP, accounting for the proxies in front of us.

    Two paths reach Django, and they need different answers:

    * through the frontend's ``/bff/*`` proxy, which is how every browser now
      arrives. The proxy names the client in ``X-Client-Ip`` and authenticates
      itself; see ``_ip_from_trusted_proxy``.
    * directly through Nginx (anything else, and local dev). ``REMOTE_ADDR`` is
      then Nginx itself, and the real client is the **right-most**
      ``X-Forwarded-For`` entry — the one Nginx appended with the standard
      ``$proxy_add_x_forwarded_for`` setup. We deliberately do NOT trust the
      left-most entry, which a client could spoof to rotate buckets.

    Falls back to ``REMOTE_ADDR`` when no forwarded header is present (e.g.
    local dev with no proxy).
    """
    trusted = _ip_from_trusted_proxy(request)
    if trusted:
        return trusted

    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded:
        parts = [p.strip() for p in forwarded.split(",") if p.strip()]
        if parts:
            return parts[-1]
    return request.META.get("REMOTE_ADDR", "") or "unknown"


def _today_stamp() -> str:
    return timezone.localtime().strftime("%Y%m%d")


def _incr(key: str) -> None:
    """Increment a daily counter, creating it (with TTL) on first use."""
    # ``add`` is a no-op if the key already exists, so it only seeds the TTL the
    # first time. ``incr`` then bumps the value.
    cache.add(key, 0, _COUNTER_TTL_SECONDS)
    try:
        cache.incr(key)
    except ValueError:
        # Key expired between add and incr (rare race). Reseed at 1.
        cache.set(key, 1, _COUNTER_TTL_SECONDS)


def _quota_response(feature: str, limit: int) -> Response:
    """The structured 403 the frontend turns into a 'create an account' modal."""
    return Response(
        {
            "reason": "free_limit_reached",
            "feature": feature,
            "limit": limit,
            "detail": (
                "You've reached today's free limit. Create a free account to "
                "keep going — it only takes a moment."
            ),
        },
        status=status.HTTP_403_FORBIDDEN,
    )


def enforce_free_quota(request, feature: str, dedupe_seconds: int = 0):
    """Check (and consume) one unit of the anonymous free allowance.

    Returns ``None`` when the request is allowed (and records the use), or a
    ready-to-return ``Response`` (HTTP 403) when the caller has hit the limit.
    Call this at the very top of a view, before doing any expensive work::

        blocked = enforce_free_quota(request, "chat")
        if blocked:
            return blocked

    ``dedupe_seconds`` collapses a burst of calls from the same device into a
    single counted use — e.g. flipping several search filters in quick
    succession should cost one search, not one per toggle. The cap is still
    *enforced* during the window (an already-over-limit device is blocked); only
    the increment is skipped. ``0`` (default) counts every call, as chat does.

    Authenticated users always return ``None``.
    """
    if getattr(request, "user", None) and request.user.is_authenticated:
        return None

    caps = settings.FREE_DAILY_QUOTA[feature]
    today = _today_stamp()
    anon_id = get_anon_id(request)
    ip = get_client_ip(request)

    keyed_caps = [
        (f"quota:{feature}:device:{anon_id}:{today}", caps["device"]),
        (f"quota:{feature}:ip:{ip}:{today}", caps["ip"]),
    ]

    # Block if either counter has already reached its cap — do this before
    # consuming, so we never charge a request we're about to reject. The
    # surfaced limit is the per-person (device) cap, which is what the user can
    # actually act on by signing in.
    for key, cap in keyed_caps:
        if (cache.get(key) or 0) >= cap:
            return _quota_response(feature, caps["device"])

    # Within a burst window, allow but don't re-count (collapses rapid filter
    # toggles into one search). The cap check above still ran, so an over-limit
    # device is blocked regardless.
    if dedupe_seconds:
        dedupe_key = f"dedupe:{feature}:{anon_id}"
        if cache.get(dedupe_key):
            return None
        cache.set(dedupe_key, 1, dedupe_seconds)

    # Allowed: count this use against both keys.
    for key, _cap in keyed_caps:
        _incr(key)
    return None


class ClientIPScopedRateThrottle(ScopedRateThrottle):
    """``ScopedRateThrottle`` keyed on the visitor, not on the proxy.

    DRF identifies an anonymous caller by ``REMOTE_ADDR`` (or the raw
    ``X-Forwarded-For``), both of which now name the ``/bff/*`` proxy rather
    than the visitor — so every anonymous caller on the site shares one bucket
    and a ``5/hour`` scope becomes five per hour *in total*. Reusing
    ``get_client_ip`` puts the throttle back on the same footing as the free
    quota, which already had to solve this.
    """

    def get_ident(self, request):
        # Only reached for anonymous callers: DRF keys a signed-in one on their
        # primary key before it ever asks for an identifier.
        return get_client_ip(request)
