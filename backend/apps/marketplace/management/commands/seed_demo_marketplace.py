"""
Seed demo marketplace accounts and profiles for local development.

**Development only.** Every account this creates shares one well-known password,
so it must never run against a deployed database. The command refuses unless
`DEBUG` is on, which is the cheapest guard that cannot be forgotten.

Idempotent: accounts are matched by email and profiles by their owner, so
re-running refreshes rather than duplicates. Run the taxonomy seeder first —
practice areas and counties are looked up by slug and silently skipped if
absent.

    python manage.py seed_marketplace_taxonomy
    python manage.py seed_demo_marketplace

Credentials are documented in my_docs/DEMO_ACCOUNTS.md.
"""

from datetime import date

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.marketplace.models import (
    County,
    FirmMember,
    FirmOffice,
    FirmProfile,
    FirmRosterMember,
    Language,
    LawyerEducation,
    LawyerExperience,
    LawyerProfile,
    PracticeArea,
)
from apps.marketplace.models.enums import FirmMemberRole, ProfileStatus

User = get_user_model()

DEMO_PASSWORD = 'DemoPassw0rd!'  # noqa: S105 - development fixture, see docstring

CLIENTS = [
    ('demo.client@example.com', 'Peter', 'Otieno'),
    ('demo.client2@example.com', 'Amina', 'Yusuf'),
]

LAWYERS = [
    {
        'email': 'asha.njeri@example.com',
        'tagline': 'Criminal defence and human rights litigation for people facing the state',
        'first_name': 'Asha',
        'last_name': 'Njeri',
        'title': 'Advocate of the High Court of Kenya',
        'years': 11,
        'county': 'nairobi',
        'city': 'Nairobi',
        'office_area': 'Upper Hill',
        'bio': (
            'Criminal defence advocate with eleven years at the bar, appearing '
            'regularly before the High Court and the Court of Appeal. I take '
            'bail applications and appeals, and I answer the phone at odd hours '
            'because arrests do not keep office time.'
        ),
        'areas': ['criminal-law', 'human-rights'],
        'langs': ['english', 'kiswahili'],
        'remote': True,
        'verified': True,
    },
    {
        'email': 'david.kimani@example.com',
        'tagline': 'Commercial counsel for founders, from first contract to exit',
        'first_name': 'David',
        'last_name': 'Kimani',
        'title': 'Advocate | Commercial & Corporate',
        'years': 7,
        'county': 'nairobi',
        'city': 'Nairobi',
        'office_area': 'Westlands',
        'bio': (
            'I act for founders and small companies on incorporation, '
            'shareholder agreements and commercial contracts. Most of my '
            'clients are first-time company directors who want the paperwork '
            'right before it becomes a dispute.'
        ),
        'areas': ['commercial-law', 'corporate-law'],
        'langs': ['english', 'kiswahili'],
        'remote': True,
        'verified': True,
    },
    {
        'email': 'grace.wanjiku@example.com',
        'tagline': 'Family and succession matters handled with discretion and patience',
        'first_name': 'Grace',
        'last_name': 'Wanjiku',
        'title': 'Advocate | Family & Succession',
        'years': 14,
        'county': 'kiambu',
        'city': 'Thika',
        'office_area': 'Thika Town',
        'bio': (
            'Family law and succession, with a particular focus on contested '
            'estates and matrimonial property. Fourteen years of practice has '
            'taught me that most of these matters settle if someone is willing '
            'to do the arithmetic honestly.'
        ),
        'areas': ['family-law', 'succession'],
        'langs': ['english', 'kiswahili', 'kikuyu'],
        'remote': False,
        'verified': False,
    },
    {
        'email': 'omar.hassan@example.com',
        'tagline': 'Land, title and conveyancing work across the coast',
        'first_name': 'Omar',
        'last_name': 'Hassan',
        'title': 'Advocate | Land & Conveyancing',
        'years': 9,
        'county': 'mombasa',
        'city': 'Mombasa',
        'office_area': 'Nyali',
        'bio': (
            'Land, conveyancing and boundary disputes along the coast. I do a '
            'lot of title verification before purchase, which is unglamorous '
            'and saves clients more money than anything else I do.'
        ),
        'areas': ['land-property'],
        'langs': ['english', 'kiswahili', 'arabic'],
        'remote': True,
        'verified': True,
    },
    {
        'email': 'lucy.achieng@example.com',
        'tagline': 'Employment lawyer helping Kenyan workers enforce their rights',
        'first_name': 'Lucy',
        'last_name': 'Achieng',
        'title': 'Advocate | Employment & Labour',
        'years': 5,
        'county': 'kisumu',
        'city': 'Kisumu',
        'office_area': 'Milimani',
        'bio': (
            'Employment and labour law, acting mostly for employees in unfair '
            'termination and unpaid dues claims before the Employment and '
            'Labour Relations Court.'
        ),
        'areas': ['employment-law'],
        'langs': ['english', 'kiswahili', 'luo'],
        'remote': True,
        'verified': False,
    },
    {
        # Deliberately left in DRAFT: the onboarding wizard needs an account
        # that has not been submitted, and an unapproved profile must also stay
        # invisible to public search.
        'email': 'draft.advocate@example.com',
        'tagline': '',
        'first_name': 'Brian',
        'last_name': 'Mutiso',
        'title': '',
        'years': 3,
        'county': None,
        'city': '',
        'office_area': '',
        'bio': '',
        'areas': [],
        'langs': [],
        'remote': False,
        'verified': False,
        'status': ProfileStatus.DRAFT,
    },
    {
        # Left in SUBMITTED so the admin verification queue is never empty —
        # the moderation screens are unreviewable without something in them.
        'email': 'pending.advocate@example.com',
        'tagline': 'Civil litigation and dispute resolution in Nakuru and the Rift',
        'first_name': 'Faith',
        'last_name': 'Chebet',
        'title': 'Advocate of the High Court of Kenya',
        'years': 6,
        'county': 'nakuru',
        'city': 'Nakuru',
        'office_area': 'Nakuru Town',
        'bio': (
            'Civil litigation and debt recovery, acting for small businesses '
            'across the Rift Valley. Six years in practice.'
        ),
        'areas': ['civil-litigation'],
        'langs': ['english', 'kiswahili', 'kalenjin'],
        'remote': True,
        'verified': False,
        'status': ProfileStatus.SUBMITTED,
    },
]

FIRMS = [
    {
        'email': 'info@mwangiassociates.example.com',
        'name': 'Mwangi & Associates Advocates',
        'tagline': 'Commercial counsel to Kenyan banks, SACCOs and growing companies',
        'year': 2009,
        'advocates': 12,
        'county': 'nairobi',
        'city': 'Nairobi',
        'about': (
            'A Nairobi commercial practice acting for banks, SACCOs and mid-'
            'sized companies. Established 2009, twelve advocates across '
            'commercial litigation, corporate advisory and debt recovery.'
        ),
        'kra_pin': 'P051234567M',
        # A firm has no practice areas of its own — its listing shows the union
        # of what these advocates practise, so this roster is what makes the
        # firm findable under 'commercial law' at all.
        'roster': [
            {
                'name': 'Grace Mwangi',
                'number': 'LSK/2009/00412',
                'areas': ['commercial-law', 'corporate-law'],
                'focus': 'Banking, SACCO regulation and debt recovery',
            },
            {
                'name': 'Daniel Kariuki',
                'number': 'LSK/2013/01188',
                'areas': ['commercial-law'],
                'focus': 'Commercial litigation',
            },
        ],
        'langs': ['english', 'kiswahili'],
        'verified': True,
    },
    {
        'email': 'contact@coastlegal.example.com',
        'name': 'Coast Legal Partners LLP',
        'tagline': 'Land, shipping and tourism law from Mombasa to Malindi',
        'year': 2015,
        'advocates': 6,
        'county': 'mombasa',
        'city': 'Mombasa',
        'about': (
            'Coast-based partnership handling land, shipping and tourism-sector '
            'work. Six advocates, offices in Mombasa and Malindi.'
        ),
        'kra_pin': 'P052345678N',
        'roster': [
            {
                'name': 'Amina Salim',
                'number': 'LSK/2015/02233',
                'areas': ['land-property'],
                'focus': 'Conveyancing and land disputes',
            },
            {
                'name': 'Joseph Mwakio',
                'number': 'LSK/2017/03390',
                'areas': ['commercial-law'],
                'focus': 'Shipping and tourism-sector contracts',
            },
        ],
        'langs': ['english', 'kiswahili', 'arabic'],
        'verified': False,
    },
]


def term(model, slug):
    """Look a taxonomy term up by slug, tolerating an unseeded vocabulary."""
    return model.objects.filter(slug=slug).first() if slug else None


def terms(model, slugs, on_missing):
    """
    Resolve a list of slugs, reporting any that do not exist.

    Silently dropping unknown slugs is how a typo turns into a profile that is
    quietly missing half its practice areas — the seeder appears to succeed and
    the gap only shows up later in search results. Anything unmatched is
    surfaced instead.
    """
    resolved = []
    for slug in slugs:
        match = term(model, slug)
        if match is None:
            on_missing(f'{model.__name__} slug not found: {slug!r}')
        else:
            resolved.append(match)
    return resolved


class Command(BaseCommand):
    help = 'Seed demo marketplace accounts and profiles (development only).'

    def add_arguments(self, parser):
        parser.add_argument(
            '--force',
            action='store_true',
            help='Run even when DEBUG is off. Never use this on a shared database.',
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG and not options['force']:
            raise CommandError(
                'Refusing to run with DEBUG off — every account created here '
                'shares one published password. Pass --force only if you are '
                'certain this is a throwaway database.'
            )

        self._seed_clients()
        self._seed_lawyers()
        self._seed_firms()

        self.stdout.write(self.style.SUCCESS(
            f'\nDone. {LawyerProfile.objects.filter(status=ProfileStatus.APPROVED).count()} '
            f'approved lawyers, '
            f'{FirmProfile.objects.filter(status=ProfileStatus.APPROVED).count()} approved firms. '
            f'Password for every demo account: {DEMO_PASSWORD}'
        ))

    def _warn(self, message):
        self.stderr.write(self.style.WARNING(f'  ! {message}'))

    def _user(self, email):
        """Create or refresh a demo account, verified so it can log straight in."""
        user, _ = User.objects.get_or_create(email=email, defaults={'is_active': True})
        user.set_password(DEMO_PASSWORD)
        user.is_active = True
        if hasattr(user, 'is_verified'):
            user.is_verified = True
        user.save()
        return user

    def _seed_clients(self):
        self.stdout.write('Clients:')
        for email, first, last in CLIENTS:
            user = self._user(email)
            profile = getattr(user, 'profile', None)
            if profile is not None:
                profile.first_name = first
                profile.last_name = last
                profile.save()
            self.stdout.write(f'  {email}')

    def _seed_lawyers(self):
        self.stdout.write('Lawyers:')
        for spec in LAWYERS:
            user = self._user(spec['email'])
            status = spec.get('status', ProfileStatus.APPROVED)

            # A submitted profile without a timestamp shows a blank date in the
            # moderation queue, which sorts oldest-first on exactly this field.
            submitted_at = (
                timezone.now() if status == ProfileStatus.SUBMITTED else None
            )

            profile, _ = LawyerProfile.objects.update_or_create(
                user=user,
                defaults={
                    'submitted_at': submitted_at,
                    'first_name': spec['first_name'],
                    'last_name': spec['last_name'],
                    'professional_title': spec['title'],
                    'tagline': spec.get('tagline', ''),
                    'years_of_experience': spec['years'],
                    'biography': spec['bio'],
                    'city': spec['city'],
                    'office_area': spec['office_area'],
                    'county': term(County, spec['county']),
                    'remote_consultation_available': spec['remote'],
                    'status': status,
                    'verified_badge_active': spec['verified'],
                },
            )

            profile.practice_areas.set(
                terms(PracticeArea, spec['areas'], self._warn)
            )
            profile.languages.set(terms(Language, spec['langs'], self._warn))

            if spec['years'] and not profile.experiences.exists():
                LawyerExperience.objects.create(
                    lawyer=profile,
                    organization='Own practice',
                    position='Principal Advocate',
                    start_date=date(date.today().year - spec['years'], 1, 1),
                    # `is_current` is derived — a null end_date is what makes
                    # the role current.
                    end_date=None,
                    description='Private practice.',
                )
            if spec['years'] and not profile.education.exists():
                LawyerEducation.objects.create(
                    lawyer=profile,
                    institution='University of Nairobi',
                    qualification='LL.B',
                    field_of_study='Law',
                    start_year=date.today().year - spec['years'] - 5,
                    end_year=date.today().year - spec['years'] - 1,
                )

            self.stdout.write(f'  {spec["email"]} ({status}) → {profile.id}')

    def _seed_firms(self):
        self.stdout.write('Firms:')
        for spec in FIRMS:
            user = self._user(spec['email'])

            firm, _ = FirmProfile.objects.update_or_create(
                name=spec['name'],
                defaults={
                    'created_by': user,
                    'year_established': spec['year'],
                    'number_of_advocates': spec['advocates'],
                    'tagline': spec.get('tagline', ''),
                    'about': spec['about'],
                    'email': spec['email'],
                    'status': ProfileStatus.APPROVED,
                    'verified_badge_active': spec['verified'],
                    # The credential an administrator checks the firm against.
                    # Approval writes it from the application; a seeded firm has
                    # no application, so it landed NULL and the firm's own
                    # "Verified details" panel read "KRA PIN —" (Y8).
                    'kra_pin': spec['kra_pin'],
                },
            )

            # Location lives on FirmOffice, not on the profile itself.
            FirmOffice.objects.update_or_create(
                firm=firm,
                is_primary=True,
                defaults={
                    'label': 'Head office',
                    'city': spec['city'],
                    'county': term(County, spec['county']),
                },
            )

            firm.languages.set(terms(Language, spec['langs'], self._warn))

            # The advocates the firm listed. They carry the practice areas: the
            # firm's own are derived from them, so a firm seeded without a
            # roster would be invisible under every practice-area filter.
            for entry in spec['roster']:
                advocate, _ = FirmRosterMember.objects.update_or_create(
                    firm=firm,
                    practising_number=entry['number'],
                    defaults={'full_name': entry['name'], 'focus': entry['focus']},
                )
                advocate.practice_areas.set(
                    terms(PracticeArea, entry['areas'], self._warn)
                )

            # Membership is what grants firm authority: `MyFirmsView` resolves
            # access purely through `FirmMember`, so a seeded firm without one
            # printed a working login that then said "You don't administer a
            # firm on this account yet" — while that firm was live and public
            # (Y2). The seeder creates the account, so it owns making it usable.
            FirmMember.objects.update_or_create(
                firm=firm,
                user=user,
                defaults={
                    'role': FirmMemberRole.FIRM_ADMIN,
                    'title': 'Managing Partner',
                    'is_active': True,
                },
            )

            self.stdout.write(f'  {spec["email"]} → {firm.id} (firm admin)')
