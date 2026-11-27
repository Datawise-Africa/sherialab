"""
Public discovery: search, filters, ranking and public-profile privacy
(spec §33–§39, §85, §94, §95; Phase 7).
"""

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.marketplace.models import (
    County,
    FirmMember,
    FirmMemberRole,
    FirmOffice,
    FirmProfile,
    FirmRosterMember,
    Language,
    LawyerProfile,
    PracticeArea,
    ProfileStatus,
    Specialization,
)

User = get_user_model()

SEARCH = '/api/marketplace/search/'


def make_lawyer(email, *, status=ProfileStatus.APPROVED, areas=(), specs=(), languages=(), **fields):
    user = User.objects.create_user(email=email, password='pass12345')
    profile = LawyerProfile.objects.create(
        user=user,
        first_name=fields.pop('first_name', 'Test'),
        last_name=fields.pop('last_name', 'Lawyer'),
        status=status,
        **fields,
    )
    for slug in areas:
        profile.practice_areas.add(PracticeArea.objects.get(slug=slug))
    for slug in specs:
        profile.specializations.add(Specialization.objects.get(slug=slug))
    for slug in languages:
        profile.languages.add(Language.objects.get(slug=slug))
    return profile


def make_firm(name, *, status=ProfileStatus.APPROVED, areas=(), city='Nairobi', county='nairobi', **fields):
    """
    A firm with `areas` — carried by an advocate, since that is the only place
    a firm's practice areas can come from now (FirmProfile.practice_areas).
    """
    firm = FirmProfile.objects.create(name=name, status=status, **fields)
    if areas:
        advocate = FirmRosterMember.objects.create(
            firm=firm,
            full_name=f'{name} Advocate',
            practising_number=f'LSK/{firm.pk}/1',
        )
        advocate.practice_areas.set(
            [PracticeArea.objects.get(slug=slug) for slug in areas]
        )
    FirmOffice.objects.create(
        firm=firm,
        label='Head Office',
        city=city,
        county=County.objects.get(slug=county) if county else None,
        is_primary=True,
    )
    return firm


class DirectoryVisibilityTests(TestCase):
    """Only APPROVED profiles are discoverable (spec §22, §32)."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)
        for index, status in enumerate(ProfileStatus.values):
            make_lawyer(f'l{index}@example.com', status=status, last_name=status)
            make_firm(f'Firm {status}', status=status)

    def setUp(self):
        self.client = APIClient()

    def test_lawyer_directory_shows_only_approved(self):
        response = self.client.get('/api/marketplace/lawyers/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['name'], 'Test approved')

    def test_firm_directory_shows_only_approved(self):
        response = self.client.get('/api/marketplace/firms/')
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['name'], 'Firm approved')

    def test_browsing_requires_no_account(self):
        """Spec §8 puts the sign-in prompt at Contact, not at search."""
        self.assertEqual(self.client.get(SEARCH).status_code, 200)
        self.assertEqual(self.client.get('/api/marketplace/lawyers/').status_code, 200)

    def test_a_non_public_profile_is_404_not_403(self):
        """
        A rejected advocate must be indistinguishable from one who never
        applied — otherwise the endpoint confirms who was turned down.
        """
        rejected = LawyerProfile.objects.get(status=ProfileStatus.REJECTED)
        response = self.client.get(f'/api/marketplace/lawyers/{rejected.pk}/')
        self.assertEqual(response.status_code, 404)

    def test_suspended_profile_disappears_from_its_public_url(self):
        approved = LawyerProfile.objects.get(status=ProfileStatus.APPROVED)
        url = f'/api/marketplace/lawyers/{approved.pk}/'
        self.assertEqual(self.client.get(url).status_code, 200)

        LawyerProfile.objects.filter(pk=approved.pk).update(status=ProfileStatus.SUSPENDED)
        self.assertEqual(self.client.get(url).status_code, 404)


class PublicProfilePrivacyTests(TestCase):
    """Spec §94, §95 — what must never appear in a public payload."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)
        cls.lawyer = make_lawyer(
            'john@example.com',
            first_name='John',
            last_name='Mwangi',
            phone_number='+254700000000',
            physical_address='4th Floor, Secret Chambers, Koinange Street',
            city='Nairobi',
            county=County.objects.get(slug='nairobi'),
            biography='Commercial litigator.',
            areas=['criminal-law'],
        )
        LawyerProfile.objects.filter(pk=cls.lawyer.pk).update(
            review_notes='Internal: roll number pending confirmation.'
        )

    def setUp(self):
        self.client = APIClient()

    def test_lawyer_profile_hides_personal_contact_and_internal_notes(self):
        response = self.client.get(f'/api/marketplace/lawyers/{self.lawyer.pk}/')
        self.assertEqual(response.status_code, 200)

        body = str(response.data)
        for secret in [
            '+254700000000',            # personal phone
            'Secret Chambers',          # home/office street address
            'Internal:',                # admin notes
            'john@example.com',         # account email
        ]:
            self.assertNotIn(secret, body, f"{secret!r} leaked into the public profile.")

        for field in ['phone_number', 'physical_address', 'review_notes', 'email', 'user']:
            self.assertNotIn(field, response.data)

    def test_lawyer_profile_still_shows_area_level_location(self):
        response = self.client.get(f'/api/marketplace/lawyers/{self.lawyer.pk}/')
        self.assertIn('Nairobi', response.data['location'])

    def test_the_headline_reaches_both_the_card_and_the_profile(self):
        """The headline only earns its keep if it survives to the search card —
        that is where a client chooses between advocates with identical
        titles."""
        LawyerProfile.objects.filter(pk=self.lawyer.pk).update(
            tagline='Commercial litigator for Kenyan SMEs'
        )

        profile = self.client.get(f'/api/marketplace/lawyers/{self.lawyer.pk}/')
        self.assertEqual(profile.data['tagline'], 'Commercial litigator for Kenyan SMEs')

        card = next(
            result
            for result in self.client.get(SEARCH).data['results']
            if result['id'] == self.lawyer.pk
        )
        self.assertEqual(card['tagline'], 'Commercial litigator for Kenyan SMEs')

    def test_search_cards_carry_no_private_fields(self):
        response = self.client.get(SEARCH)
        card = response.data['results'][0]

        for field in ['phone_number', 'physical_address', 'review_notes', 'email']:
            self.assertNotIn(field, card)

    def test_verification_documents_never_appear_publicly(self):
        response = self.client.get(f'/api/marketplace/lawyers/{self.lawyer.pk}/')
        self.assertNotIn('verification_documents', response.data)
        self.assertNotIn('download', str(response.data))

    def test_firm_business_contact_details_are_public(self):
        """
        Deliberate asymmetry: a firm is a business advertising for instruction,
        so its address and switchboard are public where an individual's are not.
        """
        firm = make_firm(
            'ABC Advocates',
            email='info@abc.com',
            phone_number='+254200000000',
            website='https://abc.example',
        )
        response = self.client.get(f'/api/marketplace/firms/{firm.pk}/')

        self.assertEqual(response.data['email'], 'info@abc.com')
        self.assertEqual(response.data['phone_number'], '+254200000000')
        self.assertTrue(response.data['offices'])

    def test_firm_team_listing_never_exposes_member_emails(self):
        firm = make_firm('ABC Advocates')
        FirmMember.objects.create(
            firm=firm,
            user=self.lawyer.user,
            lawyer_profile=self.lawyer,
            role=FirmMemberRole.PARTNER,
        )
        response = self.client.get(f'/api/marketplace/firms/{firm.pk}/')

        team = response.data['team']
        self.assertEqual(len(team), 1)
        self.assertEqual(team[0]['name'], 'John Mwangi')
        self.assertNotIn('john@example.com', str(team))

    def test_team_links_through_only_to_public_profiles(self):
        firm = make_firm('ABC Advocates')
        hidden_user = User.objects.create_user(email='hidden@example.com', password='p')
        hidden = LawyerProfile.objects.create(
            user=hidden_user, first_name='Draft', last_name='Person',
            status=ProfileStatus.DRAFT,
        )
        FirmMember.objects.create(firm=firm, user=hidden_user, lawyer_profile=hidden)

        response = self.client.get(f'/api/marketplace/firms/{firm.pk}/')
        entry = next(t for t in response.data['team'] if t['name'] == 'Draft Person')
        self.assertIsNone(entry['lawyer_id'], "Linked through to a non-public profile.")

    def test_a_lawyer_page_does_not_reveal_non_public_firms(self):
        hidden_firm = make_firm('Secret Chambers LLP', status=ProfileStatus.DRAFT)
        FirmMember.objects.create(firm=hidden_firm, user=self.lawyer.user, lawyer_profile=self.lawyer)

        response = self.client.get(f'/api/marketplace/lawyers/{self.lawyer.pk}/')
        self.assertEqual(response.data['firms'], [])


class FirmPracticeAreaDerivationTests(TestCase):
    """
    A firm's practice areas are its advocates' (spec §27, revised).

    A firm no longer chooses them: it is listed under what the people
    practising there actually do, so the two can never disagree.
    """

    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.client = APIClient()

    def _slugs(self, firm):
        return {area.slug for area in firm.practice_areas}

    def test_roster_advocates_supply_the_firms_areas(self):
        firm = make_firm('Roster Chambers', areas=['criminal-law'])
        self.assertEqual(self._slugs(firm), {'criminal-law'})

    def test_member_advocates_supply_them_too(self):
        """An advocate who joins with their own account counts the same."""
        firm = make_firm('Member Chambers')
        lawyer = make_lawyer('member@example.com', areas=['family-law'])
        FirmMember.objects.create(
            firm=firm, user=lawyer.user, lawyer_profile=lawyer, is_active=True,
        )
        self.assertEqual(self._slugs(firm), {'family-law'})

    def test_areas_are_the_union_and_are_not_repeated(self):
        firm = make_firm('Union Chambers', areas=['criminal-law'])
        lawyer = make_lawyer(
            'union@example.com', areas=['criminal-law', 'family-law'],
        )
        FirmMember.objects.create(
            firm=firm, user=lawyer.user, lawyer_profile=lawyer, is_active=True,
        )
        areas = list(firm.practice_areas)
        self.assertEqual({a.slug for a in areas}, {'criminal-law', 'family-law'})
        self.assertEqual(len(areas), 2)

    def test_a_departed_member_stops_contributing(self):
        """Deactivating a member is how a firm stops claiming their work."""
        firm = make_firm('Departure Chambers')
        lawyer = make_lawyer('departed@example.com', areas=['land-property'])
        membership = FirmMember.objects.create(
            firm=firm, user=lawyer.user, lawyer_profile=lawyer, is_active=True,
        )
        self.assertEqual(self._slugs(firm), {'land-property'})

        membership.is_active = False
        membership.save(update_fields=['is_active'])
        self.assertEqual(self._slugs(firm), set())

    def test_search_finds_a_firm_by_its_member_advocates_area(self):
        firm = make_firm('Findable Partners')
        lawyer = make_lawyer('findable@example.com', areas=['employment-law'])
        FirmMember.objects.create(
            firm=firm, user=lawyer.user, lawyer_profile=lawyer, is_active=True,
        )

        response = self.client.get(f'{SEARCH}?type=firms&practice_area=employment-law')
        names = {row['name'] for row in response.data['results']}
        self.assertEqual(names, {'Findable Partners'})

    def test_search_does_not_match_through_an_inactive_member(self):
        firm = make_firm('Stale Partners')
        lawyer = make_lawyer('stale@example.com', areas=['employment-law'])
        FirmMember.objects.create(
            firm=firm, user=lawyer.user, lawyer_profile=lawyer, is_active=False,
        )

        response = self.client.get(f'{SEARCH}?type=firms&practice_area=employment-law')
        self.assertEqual(response.data['count'], 0)

    def test_a_firm_matching_on_two_advocates_appears_once(self):
        """The OR across roster and members must not multiply rows."""
        firm = make_firm('Duplicate Partners', areas=['criminal-law'])
        lawyer = make_lawyer('dup@example.com', areas=['criminal-law'])
        FirmMember.objects.create(
            firm=firm, user=lawyer.user, lawyer_profile=lawyer, is_active=True,
        )

        response = self.client.get(f'{SEARCH}?type=firms&practice_area=criminal-law')
        self.assertEqual(response.data['count'], 1)

    def test_the_public_card_lists_the_derived_areas(self):
        firm = make_firm('Public Partners', areas=['criminal-law'])
        response = self.client.get(f'/api/marketplace/firms/{firm.pk}/')
        slugs = {area['slug'] for area in response.data['practice_areas']}
        self.assertEqual(slugs, {'criminal-law'})


class SearchFilterTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)
        nairobi = County.objects.get(slug='nairobi')
        mombasa = County.objects.get(slug='mombasa')

        cls.criminal = make_lawyer(
            'criminal@example.com', last_name='Criminal', county=nairobi, city='Nairobi',
            areas=['criminal-law'], specs=['criminal-law-bail-bond'],
            languages=['english', 'kiswahili'], years_of_experience=10,
            remote_consultation_available=True, average_rating=4.8, review_count=24,
        )
        cls.family = make_lawyer(
            'family@example.com', last_name='Family', county=mombasa, city='Mombasa',
            areas=['family-law'], languages=['english'], years_of_experience=3,
            average_rating=4.2, review_count=5,
        )
        cls.firm = make_firm('ABC Advocates', areas=['commercial-law'], average_rating=4.5, review_count=10)

    def setUp(self):
        self.client = APIClient()

    def _names(self, response):
        return {row['name'] for row in response.data['results']}

    def test_type_filter_splits_lawyers_and_firms(self):
        self.assertEqual(self.client.get(f'{SEARCH}?type=firms').data['count'], 1)
        self.assertEqual(self.client.get(f'{SEARCH}?type=lawyers').data['count'], 2)
        self.assertEqual(self.client.get(f'{SEARCH}?type=all').data['count'], 3)

    def test_combined_results_carry_a_type_discriminator(self):
        response = self.client.get(f'{SEARCH}?type=all')
        types = {row['type'] for row in response.data['results']}
        self.assertEqual(types, {'lawyer', 'firm'})

    def test_practice_area_filter(self):
        response = self.client.get(f'{SEARCH}?type=lawyers&practice_area=criminal-law')
        self.assertEqual(self._names(response), {'Test Criminal'})

    def test_specialization_filter(self):
        response = self.client.get(f'{SEARCH}?type=lawyers&specialization=criminal-law-bail-bond')
        self.assertEqual(self._names(response), {'Test Criminal'})

    def test_county_filter(self):
        response = self.client.get(f'{SEARCH}?type=lawyers&county=mombasa')
        self.assertEqual(self._names(response), {'Test Family'})

    def test_language_filter(self):
        response = self.client.get(f'{SEARCH}?type=lawyers&language=kiswahili')
        self.assertEqual(self._names(response), {'Test Criminal'})

    def test_remote_filter_is_tri_state(self):
        """An absent filter must mean 'no opinion', not 'remote=false'."""
        self.assertEqual(self.client.get(f'{SEARCH}?type=lawyers').data['count'], 2)
        self.assertEqual(self.client.get(f'{SEARCH}?type=lawyers&remote=true').data['count'], 1)
        self.assertEqual(self.client.get(f'{SEARCH}?type=lawyers&remote=false').data['count'], 1)

    def test_minimum_rating_filter(self):
        response = self.client.get(f'{SEARCH}?type=lawyers&min_rating=4.5')
        self.assertEqual(self._names(response), {'Test Criminal'})

    def test_free_text_matches_names_and_practice_areas(self):
        by_name = self.client.get(f'{SEARCH}?type=lawyers&q=Criminal')
        self.assertIn('Test Criminal', self._names(by_name))

        by_firm = self.client.get(f'{SEARCH}?type=firms&q=ABC')
        self.assertEqual(self._names(by_firm), {'ABC Advocates'})

    def test_filters_combine_as_and(self):
        response = self.client.get(f'{SEARCH}?type=lawyers&practice_area=criminal-law&county=mombasa')
        self.assertEqual(response.data['count'], 0)

    def test_unknown_filter_values_are_ignored_not_fatal(self):
        """A stale bookmark should degrade to unfiltered, not 500."""
        response = self.client.get(f'{SEARCH}?type=lawyers&sort=nonsense&min_rating=abc')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 2)

    def test_no_duplicate_rows_when_several_taxonomy_terms_match(self):
        multi = make_lawyer(
            'multi@example.com', last_name='Multi',
            areas=['criminal-law', 'family-law', 'commercial-law'],
        )
        response = self.client.get(f'{SEARCH}?type=lawyers&practice_area=criminal-law&practice_area=family-law')
        ids = [row['id'] for row in response.data['results']]
        self.assertEqual(len(ids), len(set(ids)), "A join across to-many relations duplicated rows.")
        self.assertIn(str(multi.pk), ids)

    def test_response_echoes_the_applied_filters(self):
        response = self.client.get(f'{SEARCH}?type=lawyers&county=nairobi')
        self.assertEqual(response.data['type'], 'lawyers')
        self.assertEqual(response.data['filters_applied']['counties'], ['nairobi'])


class RankingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.client = APIClient()

    def test_a_paid_badge_never_buys_position(self):
        """
        Spec §37 and Rule 16. The badge is filterable but must not rank — the
        whole credibility of the ordering rests on this.
        """
        make_lawyer('weak@example.com', last_name='Badged', average_rating=2.0, review_count=1)
        LawyerProfile.objects.filter(last_name='Badged').update(verified_badge_active=True)
        make_lawyer('strong@example.com', last_name='Unbadged', average_rating=4.9, review_count=50)

        response = self.client.get(f'{SEARCH}?type=lawyers')
        names = [row['name'] for row in response.data['results']]
        self.assertEqual(names[0], 'Test Unbadged', "A verification badge changed the ranking.")

    def test_verified_filter_still_works(self):
        make_lawyer('badged@example.com', last_name='Badged')
        LawyerProfile.objects.filter(last_name='Badged').update(verified_badge_active=True)
        make_lawyer('plain@example.com', last_name='Plain')

        response = self.client.get(f'{SEARCH}?type=lawyers&verified=true')
        self.assertEqual(response.data['count'], 1)
        self.assertTrue(response.data['results'][0]['is_verified'])

    def test_default_order_is_rating_then_review_count(self):
        make_lawyer('a@example.com', last_name='Low', average_rating=3.0, review_count=100)
        make_lawyer('b@example.com', last_name='High', average_rating=4.9, review_count=2)

        response = self.client.get(f'{SEARCH}?type=lawyers')
        self.assertEqual(response.data['results'][0]['name'], 'Test High')

    def test_experience_sort(self):
        make_lawyer('junior@example.com', last_name='Junior', years_of_experience=1, average_rating=5.0)
        make_lawyer('senior@example.com', last_name='Senior', years_of_experience=20, average_rating=3.0)

        response = self.client.get(f'{SEARCH}?type=lawyers&sort=experience')
        self.assertEqual(response.data['results'][0]['name'], 'Test Senior')

    def test_experience_sort_does_not_break_firms(self):
        """Firms have no years_of_experience column — it must fall back, not 500."""
        make_firm('Old Firm', year_established=1990)
        make_firm('New Firm', year_established=2020)

        response = self.client.get(f'{SEARCH}?type=firms&sort=experience')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['results'][0]['name'], 'New Firm')

    def test_pagination_is_stable_across_pages(self):
        """Identical ratings must still produce a deterministic order."""
        for index in range(25):
            make_lawyer(f'same{index}@example.com', last_name=f'N{index:02d}', average_rating=4.0, review_count=5)

        first = self.client.get(f'{SEARCH}?type=lawyers&page_size=10')
        second = self.client.get(f'{SEARCH}?type=lawyers&page_size=10&page=2')

        page_one = [r['id'] for r in first.data['results']]
        page_two = [r['id'] for r in second.data['results']]
        self.assertEqual(len(set(page_one) & set(page_two)), 0, "A profile appeared on two pages.")

    def test_page_size_is_capped(self):
        for index in range(5):
            make_lawyer(f'x{index}@example.com', last_name=f'X{index}')
        response = self.client.get(f'{SEARCH}?type=lawyers&page_size=10000')
        self.assertLessEqual(len(response.data['results']), 50)
