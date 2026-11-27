"""
Repair accounts whose `account_type` never caught up with their profile.

Promotion used to live inline in the create views, so every profile written any
other way — the demo seeder, the Django admin, a shell session — left the owner
sitting at `client`. Those accounts were treated as clients by the API and the
site: no professional dashboard, no request inbox, and an invitation to join a
marketplace they were already listed on.

The signals in `marketplace.signals` stop new drift. This closes the gap for
rows that already exist.
"""

from django.db import migrations


def backfill(apps, schema_editor):
    User = apps.get_model('authentication', 'User')
    LawyerProfile = apps.get_model('marketplace', 'LawyerProfile')
    FirmMember = apps.get_model('marketplace', 'FirmMember')

    # Advocates first: an individual profile outranks a firm membership, and a
    # user with both keeps `lawyer`, matching what the signals do.
    lawyer_ids = set(
        LawyerProfile.objects.values_list('user_id', flat=True)
    )
    firm_admin_ids = set(
        FirmMember.objects.filter(
            role='firm_admin',
            is_active=True,
        ).values_list('user_id', flat=True)
    ) - lawyer_ids

    if lawyer_ids:
        User.objects.filter(id__in=lawyer_ids, account_type='client').update(
            account_type='lawyer'
        )

    if firm_admin_ids:
        User.objects.filter(id__in=firm_admin_ids, account_type='client').update(
            account_type='firm_admin'
        )


def unbackfill(apps, schema_editor):
    """
    Deliberately a no-op.

    Reversing would have to demote real advocates back to `client`, and there is
    no record of which rows this migration changed — the safe reverse is to
    leave the corrected values alone.
    """


class Migration(migrations.Migration):

    dependencies = [
        ('marketplace', '0008_notification'),
        ('authentication', '0004_user_account_type'),
    ]

    operations = [
        migrations.RunPython(backfill, unbackfill),
    ]
