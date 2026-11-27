"""
Marketplace taxonomy — the controlled vocabularies lawyers, firms and search
filters all draw from.

These are database records on purpose (spec Rule 7/8): the frontend must render
whatever the platform has configured, so nothing here may be duplicated as a
hard-coded list in a component. Seed them with:

    python manage.py seed_marketplace_taxonomy
"""

from django.db import models
from django.utils.text import slugify


class TaxonomyTerm(models.Model):
    """
    Common shape for every controlled list: a display name, a stable slug the
    API and frontend filter on, an on/off switch and a manual ordering.

    `is_active` rather than deletion — a practice area that lawyers already
    selected must be retirable from new selections without orphaning profiles.
    """

    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True)
    is_active = models.BooleanField(
        default=True,
        db_index=True,
        help_text="Inactive terms stay attached to existing profiles but are hidden from new selections and filters.",
    )
    sort_order = models.PositiveIntegerField(
        default=0,
        help_text="Lower values appear first; ties fall back to name.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
        ordering = ['sort_order', 'name']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


class PracticeArea(TaxonomyTerm):
    """A broad field of legal practice, e.g. Criminal Law (spec §14, §27)."""

    description = models.TextField(blank=True)

    class Meta(TaxonomyTerm.Meta):
        abstract = False
        db_table = 'marketplace_practice_areas'
        verbose_name_plural = 'Practice areas'


class Specialization(TaxonomyTerm):
    """
    A narrower focus within a practice area, e.g. Bail & Bond under Criminal Law
    (spec §15). Shared by lawyers and firms (spec §28) — there is deliberately
    only one specialization table.
    """

    practice_area = models.ForeignKey(
        PracticeArea,
        on_delete=models.CASCADE,
        related_name='specializations',
    )
    description = models.TextField(blank=True)

    class Meta(TaxonomyTerm.Meta):
        abstract = False
        db_table = 'marketplace_specializations'
        ordering = ['practice_area__sort_order', 'sort_order', 'name']

    def __str__(self):
        return f"{self.practice_area.name} — {self.name}"

    def save(self, *args, **kwargs):
        # Slugs are globally unique, so scope them to the parent area to avoid
        # collisions like Succession appearing under both Family Law and its own
        # top-level area.
        if not self.slug and self.practice_area_id:
            self.slug = slugify(f"{self.practice_area.slug}-{self.name}")
        super().save(*args, **kwargs)


class Language(TaxonomyTerm):
    """A language a professional can serve clients in (spec §18, §29)."""

    class Meta(TaxonomyTerm.Meta):
        abstract = False
        db_table = 'marketplace_languages'


class County(TaxonomyTerm):
    """
    A Kenyan county, used as the controlled location list (spec §16).

    `country` exists so the table can hold non-Kenyan regions later without a
    schema change, since the marketplace is Kenya-first but not Kenya-only.
    """

    code = models.CharField(
        max_length=8,
        blank=True,
        help_text="Official county code, e.g. 047 for Nairobi.",
    )
    country = models.CharField(max_length=64, default='Kenya', db_index=True)

    class Meta(TaxonomyTerm.Meta):
        abstract = False
        db_table = 'marketplace_counties'
        verbose_name_plural = 'Counties'


class ProfessionalPosition(TaxonomyTerm):
    """
    A lawyer's current position, e.g. Partner or Independent Advocate.

    A table rather than hard-coded choices because spec §13 requires the list to
    stay configurable by the platform.
    """

    class Meta(TaxonomyTerm.Meta):
        abstract = False
        db_table = 'marketplace_professional_positions'
