"""
A firm no longer holds practice areas of its own.

What a firm practises is now derived from the advocates attached to it — its
roster and any member with an advocate profile — so the column and its join
table go away (see `FirmProfile.practice_areas`).

Dropping it outright would make one class of existing firm disappear from
filtered search: firms whose roster advocates were listed without practice
areas, which the old application form allowed. For those the firm's own list
was the only signal there was, and it was a claim about the people on that
roster, so it is pushed down to them before the column is removed. Firms whose
advocates already carry areas are left alone — their advocates are the truth
and the firm's copy is exactly the duplication being removed here.
"""

from django.db import migrations


def push_areas_down_to_roster(apps, schema_editor):
    FirmProfile = apps.get_model('marketplace', 'FirmProfile')

    for firm in FirmProfile.objects.prefetch_related('practice_areas', 'roster'):
        areas = list(firm.practice_areas.all())
        roster = list(firm.roster.all())
        if not areas or not roster:
            continue
        if any(member.practice_areas.exists() for member in roster):
            continue
        for member in roster:
            member.practice_areas.set(areas)


def noop(apps, schema_editor):
    """
    Irreversible in substance, not in schema.

    Reversing recreates an empty column; the areas that were pushed down stay
    on the advocates, which is where a re-application of this migration would
    read them from anyway.
    """


class Migration(migrations.Migration):

    dependencies = [
        ('marketplace', '0012_application_privacy_consent'),
    ]

    operations = [
        migrations.RunPython(push_areas_down_to_roster, noop),
        migrations.RemoveField(
            model_name='firmprofile',
            name='practice_areas',
        ),
    ]
