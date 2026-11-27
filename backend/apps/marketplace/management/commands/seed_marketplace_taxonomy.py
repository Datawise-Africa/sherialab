"""
Seed the marketplace's controlled vocabularies.

Idempotent: run it as often as you like. Existing terms are matched by slug and
their display name / ordering refreshed; nothing is deleted, so a term a lawyer
already selected can never be pulled out from under them. Retire terms by
switching `is_active` off in the admin instead.

    python manage.py seed_marketplace_taxonomy
"""

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils.text import slugify

from apps.marketplace.models import (
    County,
    Language,
    PracticeArea,
    ProfessionalPosition,
    Specialization,
    VerificationDocumentType,
)

# Practice areas and their specializations (spec §14, §15). Areas beyond the
# spec's worked examples start with no specializations; administrators add them
# as the marketplace learns what clients actually search for.
PRACTICE_AREAS = [
    ('Criminal Law', ['Criminal Defence', 'Bail & Bond', 'Traffic Offences']),
    # 'Succession' appears both here and as a top-level area, which is why
    # specialization slugs are scoped to their parent (see Specialization.save).
    ('Family Law', ['Divorce', 'Child Custody', 'Matrimonial Property', 'Succession', 'Adoption']),
    ('Employment Law', ['Unfair Dismissal', 'Employment Contracts', 'Workplace Disputes']),
    ('Land & Property', ['Land Transactions', 'Land Disputes', 'Conveyancing', 'Tenancy Disputes']),
    ('Commercial Law', ['Contract Law', 'Commercial Litigation', 'Business Transactions']),
    ('Corporate Law', ['Company Formation', 'Mergers & Acquisitions', 'Corporate Governance']),
    ('Civil Litigation', ['Debt Recovery', 'Defamation', 'Civil Appeals']),
    ('Succession', ['Wills & Probate', 'Estate Administration', 'Inheritance Disputes']),
    ('Immigration', ['Work Permits', 'Citizenship', 'Visa Applications']),
    ('Tax Law', ['Tax Disputes', 'Tax Advisory', 'Customs & Excise']),
    ('Intellectual Property', ['Trademarks', 'Copyright', 'Patents']),
    ('Constitutional Law', ['Judicial Review', 'Public Interest Litigation']),
    ('Personal Injury', ['Road Accidents', 'Medical Negligence', 'Workplace Injury']),
    ('Alternative Dispute Resolution', ['Mediation', 'Arbitration', 'Negotiation']),
    ('Environmental Law', ['Environmental Compliance', 'Land & Environment Disputes']),
    ('Human Rights', ['Civil Liberties', 'Refugee & Asylum']),
    ('Banking & Finance', ['Loan Agreements', 'Debt Restructuring', 'Financial Regulation']),
    ('Insurance Law', ['Insurance Claims', 'Insurance Disputes']),
    ('Technology & Cyber Law', ['Data Protection', 'Cybercrime', 'Technology Contracts']),
]

# Spec §18. 'Other' sorts last so it does not lead the list alphabetically.
LANGUAGES = [
    'English', 'Kiswahili', 'Arabic', 'Kikuyu', 'Luo',
    'Luhya', 'Kamba', 'Kalenjin', 'Kisii', 'Other',
]

# Spec §13. Free-form titles still exist on the profile; this is the structured
# list the onboarding dropdown offers.
POSITIONS = [
    'Partner', 'Senior Associate', 'Associate',
    'Independent Advocate', 'Legal Consultant', 'Other',
]

# Verification documents the platform asks for (spec §21). Administrators change
# these at runtime — the tuple is (name, applies_to, is_required, description).
#
# Only one document is mandatory per profile kind for the MVP. Requiring a long
# checklist up front is the surest way to end a marketplace with no supply on it;
# administrators can raise the bar once professionals are actually joining.
VERIFICATION_DOCUMENT_TYPES = [
    (
        'Practising Certificate',
        'lawyer',
        True,
        "Your current Law Society of Kenya practising certificate.",
    ),
    (
        'National ID or Passport',
        'lawyer',
        False,
        "A government-issued photo identification document.",
    ),
    (
        'Admission to the Bar Certificate',
        'lawyer',
        False,
        "Certificate of admission as an Advocate of the High Court of Kenya.",
    ),
    (
        'Certificate of Registration',
        'firm',
        True,
        "The firm's registration or incorporation certificate.",
    ),
    (
        'KRA PIN Certificate',
        'firm',
        False,
        "The firm's Kenya Revenue Authority PIN certificate.",
    ),
    (
        'Proof of Address',
        'both',
        False,
        "A recent utility bill or lease showing the office address.",
    ),
]

# The 47 counties of Kenya with their official codes (spec §16).
COUNTIES = [
    ('001', 'Mombasa'), ('002', 'Kwale'), ('003', 'Kilifi'), ('004', 'Tana River'),
    ('005', 'Lamu'), ('006', 'Taita-Taveta'), ('007', 'Garissa'), ('008', 'Wajir'),
    ('009', 'Mandera'), ('010', 'Marsabit'), ('011', 'Isiolo'), ('012', 'Meru'),
    ('013', 'Tharaka-Nithi'), ('014', 'Embu'), ('015', 'Kitui'), ('016', 'Machakos'),
    ('017', 'Makueni'), ('018', 'Nyandarua'), ('019', 'Nyeri'), ('020', 'Kirinyaga'),
    ('021', "Murang'a"), ('022', 'Kiambu'), ('023', 'Turkana'), ('024', 'West Pokot'),
    ('025', 'Samburu'), ('026', 'Trans Nzoia'), ('027', 'Uasin Gishu'),
    ('028', 'Elgeyo-Marakwet'), ('029', 'Nandi'), ('030', 'Baringo'), ('031', 'Laikipia'),
    ('032', 'Nakuru'), ('033', 'Narok'), ('034', 'Kajiado'), ('035', 'Kericho'),
    ('036', 'Bomet'), ('037', 'Kakamega'), ('038', 'Vihiga'), ('039', 'Bungoma'),
    ('040', 'Busia'), ('041', 'Siaya'), ('042', 'Kisumu'), ('043', 'Homa Bay'),
    ('044', 'Migori'), ('045', 'Kisii'), ('046', 'Nyamira'), ('047', 'Nairobi'),
]


class Command(BaseCommand):
    help = "Seed or refresh marketplace practice areas, specializations, languages, counties and positions."

    def add_arguments(self, parser):
        parser.add_argument(
            '--reactivate',
            action='store_true',
            help="Also switch is_active back on for seeded terms an admin had disabled.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        reactivate = options['reactivate']

        areas = self._seed_practice_areas(reactivate)
        specializations = self._seed_specializations(reactivate)
        languages = self._seed_simple(Language, LANGUAGES, reactivate)
        positions = self._seed_simple(ProfessionalPosition, POSITIONS, reactivate)
        counties = self._seed_counties(reactivate)
        documents = self._seed_document_types(reactivate)

        self.stdout.write(self.style.SUCCESS(
            f"Taxonomy seeded — {areas} practice areas, {specializations} specializations, "
            f"{languages} languages, {counties} counties, {positions} positions, "
            f"{documents} verification document types."
        ))

    def _defaults(self, name, order, reactivate):
        defaults = {'name': name, 'sort_order': order}
        if reactivate:
            defaults['is_active'] = True
        return defaults

    def _seed_practice_areas(self, reactivate):
        for order, (name, _specializations) in enumerate(PRACTICE_AREAS, start=1):
            PracticeArea.objects.update_or_create(
                slug=slugify(name),
                defaults=self._defaults(name, order, reactivate),
            )
        return len(PRACTICE_AREAS)

    def _seed_specializations(self, reactivate):
        count = 0
        for name, specialization_names in PRACTICE_AREAS:
            area = PracticeArea.objects.get(slug=slugify(name))
            for order, specialization in enumerate(specialization_names, start=1):
                Specialization.objects.update_or_create(
                    slug=slugify(f"{area.slug}-{specialization}"),
                    defaults={
                        **self._defaults(specialization, order, reactivate),
                        'practice_area': area,
                    },
                )
                count += 1
        return count

    def _seed_simple(self, model, names, reactivate):
        for order, name in enumerate(names, start=1):
            model.objects.update_or_create(
                slug=slugify(name),
                defaults=self._defaults(name, order, reactivate),
            )
        return len(names)

    def _seed_document_types(self, reactivate):
        for order, (name, applies_to, is_required, description) in enumerate(
            VERIFICATION_DOCUMENT_TYPES, start=1
        ):
            VerificationDocumentType.objects.update_or_create(
                slug=slugify(f"{applies_to}-{name}"),
                defaults={
                    **self._defaults(name, order, reactivate),
                    'applies_to': applies_to,
                    'is_required': is_required,
                    'description': description,
                },
            )
        return len(VERIFICATION_DOCUMENT_TYPES)

    def _seed_counties(self, reactivate):
        for order, (code, name) in enumerate(COUNTIES, start=1):
            County.objects.update_or_create(
                slug=slugify(name),
                defaults={
                    **self._defaults(name, order, reactivate),
                    'code': code,
                    'country': 'Kenya',
                },
            )
        return len(COUNTIES)
