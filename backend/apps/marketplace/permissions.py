"""
Marketplace permission classes (spec §84).

Two things worth knowing before adding a view here:

1. This project sets no DEFAULT_PERMISSION_CLASSES, so DRF's fallback is
   AllowAny. Every marketplace view must state `permission_classes` explicitly —
   omitting it publishes the endpoint. `tests/test_marketplace.py` enforces this.
2. Role checks below are coarse ("is this user a lawyer?"). They never replace
   object-level ownership checks — a lawyer must not reach another lawyer's
   requests, so views also need `IsObjectOwner` or an equivalent queryset filter.
"""

from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.authentication.models import AccountType
from apps.marketplace.models import FirmMember


def is_marketplace_admin(user):
    """Platform administrators, matching the existing admin app's definition."""
    return bool(user and user.is_authenticated and user.is_superuser)


def firm_membership(user, firm):
    """Return the user's active membership of `firm`, or None."""
    if not (user and user.is_authenticated and firm):
        return None
    return FirmMember.objects.filter(
        firm=firm,
        user=user,
        is_active=True,
    ).first()


def is_firm_admin(user, firm):
    """True when the user may administer `firm` (spec §31)."""
    membership = firm_membership(user, firm)
    return bool(membership and membership.is_firm_admin)


class ReadOnly(BasePermission):
    """Allows GET/HEAD/OPTIONS only. Combine with `|` to make a view read-only."""

    def has_permission(self, request, view):
        return request.method in SAFE_METHODS


class IsMarketplaceAdmin(BasePermission):
    """Platform administrator: verification, moderation and taxonomy management."""

    message = "Marketplace administrator access required."

    def has_permission(self, request, view):
        return is_marketplace_admin(request.user)


class IsLawyer(BasePermission):
    """A user who joined as an individual lawyer."""

    message = "A lawyer account is required."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.account_type == AccountType.LAWYER
        )


def is_client(user):
    """True for an account whose whole identity on the platform is client."""
    return bool(
        user
        and user.is_authenticated
        and not user.is_superuser
        and user.account_type == AccountType.CLIENT
    )


class IsClient(BasePermission):
    """
    A user acting as a client — and only a client.

    An account is one thing here. A verified advocate is an advocate every time
    they sign in: they answer requests, they do not send them, and they are not
    also somebody's client on the same platform that lists them. The same goes
    for a firm, which cannot ask other advocates for help, and for an
    administrator, who oversees the marketplace rather than shopping in it.

    This is what keeps the client-side surfaces — sending a request, writing a
    review, the client dashboard — to the people they are for. The professional
    side is guarded by `IsLawyer`, `IsFirmAdminForObject` and the inbox
    querysets, which never had this ambiguity.
    """

    message = "Only a client account can do this."

    def has_permission(self, request, view):
        return is_client(request.user)


class IsProfessional(BasePermission):
    """An advocate or a firm administrator — the two accounts that receive work."""

    message = "An advocate or firm account is required."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.account_type in (AccountType.LAWYER, AccountType.FIRM_ADMIN)
        )


class IsObjectOwner(BasePermission):
    """
    Object-level ownership, checked against the attribute named by the view's
    `owner_field` (default `user`).

    Administrators pass, so moderation tooling does not need a parallel view.
    """

    message = "You do not have access to this resource."

    def has_object_permission(self, request, view, obj):
        if is_marketplace_admin(request.user):
            return True
        owner_field = getattr(view, 'owner_field', 'user')
        return getattr(obj, owner_field, None) == request.user


class IsFirmAdminForObject(BasePermission):
    """
    Firm administration rights over the object's firm.

    The firm is read from the attribute named by the view's `firm_field`
    (default `firm`); a `FirmProfile` instance is treated as its own firm.
    """

    message = "Firm administrator access required."

    def has_object_permission(self, request, view, obj):
        if is_marketplace_admin(request.user):
            return True
        firm_field = getattr(view, 'firm_field', 'firm')
        firm = obj if obj.__class__.__name__ == 'FirmProfile' else getattr(obj, firm_field, None)
        return is_firm_admin(request.user, firm)
