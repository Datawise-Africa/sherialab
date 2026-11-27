"""
Keeping ``User.account_type`` true.

``account_type`` is a denormalised copy of a fact that really lives in the
profile tables: you are an advocate because a ``LawyerProfile`` points at you,
and a firm administrator because an active admin ``FirmMember`` row does. It is
denormalised on purpose — permission checks read one column instead of joining
two tables — but that only holds while the column and the tables agree.

Promotion used to happen inline in the create views, which meant any other
writer left the column stale: the demo seeder, the Django admin, a data
migration, a shell session. A seeded advocate stayed `client` and the site
treated them as one, offering to sign them up for the marketplace they were
already listed on.

Doing it here instead makes the profile row itself the trigger, so there is no
way to create one and forget.
"""

from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.authentication.models import AccountType

from .models import FirmMember, LawyerProfile


def _promote(user, account_type):
    """
    Move a client account up to a professional one.

    Only ``client`` is ever promoted. An advocate who joins a firm as its
    administrator keeps `lawyer` — they hold both hats, and the individual
    profile is the one that governs their own listing.
    """
    if user is None or user.account_type != AccountType.CLIENT:
        return

    user.account_type = account_type
    user.save(update_fields=['account_type'])


@receiver(post_save, sender=LawyerProfile, dispatch_uid='marketplace_promote_lawyer')
def promote_lawyer_account(sender, instance, **kwargs):
    _promote(instance.user, AccountType.LAWYER)


@receiver(post_save, sender=FirmMember, dispatch_uid='marketplace_promote_firm_admin')
def promote_firm_admin_account(sender, instance, **kwargs):
    # Ordinary members gain no authority, so they gain no promotion either.
    if instance.is_firm_admin:
        _promote(instance.user, AccountType.FIRM_ADMIN)
