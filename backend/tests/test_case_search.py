"""
Case search: ranking, highlighting and the spell-correction fallback.

These tests exist because the old search was not wrong so much as unexplained.
`ILIKE '%q%'` across seven columns found genuine matches, but scored a party
named in the case title exactly the same as one word buried in paragraph forty,
and the card showed the first 200 characters of the summary — which for a deep
match contains none of the searched words. Users reasonably concluded the search
was broken. So what is asserted here is mostly *ordering* and *evidence*, not
mere recall.
"""

from django.test import TestCase
from rest_framework.test import APIClient

from apps.chatbot.models import Case


SEARCH = '/api/chatbot/search/cases/'


def make_case(**kwargs):
    """A case with every searchable column set, so weights are exercised."""
    defaults = {
        'case_name': 'Unnamed v Republic',
        'case_number': 'Criminal Appeal 1 of 2024',
        'media_neutral_citation': '[2024] KEHC 1 (KLR)',
        'court_name': 'High Court of Kenya',
        'court_level': 'High Court',
        'judges': 'AB Otieno, J',
        'parties': 'Unnamed v Republic',
        'summary_text': 'A summary.',
        'introduction_and_background': 'Background.',
        'analysis_and_determination': 'Analysis.',
        'outcome': 'Dismissed',
        'category': 'Criminal',
        'legal_domain': 'Criminal Law',
        'year': 2024,
    }
    return Case.objects.create(**{**defaults, **kwargs})


class CaseSearchRankingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.titled = make_case(
            case_name='Abdallah v Independent Electoral & Boundaries Commission',
            parties='Abdallah v IEBC',
        )
        cls.in_parties = make_case(
            case_name='Mulwa t/a Mulwa & Partners v Mokoosio',
            parties='Mulwa v Mokoosio, instructed by Abdallah & Co Advocates',
        )
        cls.in_body = make_case(
            case_name="In re Estate of Thomas Kiprop Ng'eno (Deceased)",
            parties="In re Estate of Ng'eno",
            analysis_and_determination=(
                'Counsel submitted at length. Mr Abdallah, for the respondent, '
                'urged the court to find that the deceased had capacity.'
            ),
        )

    def setUp(self):
        self.client = APIClient()

    def _search(self, q, **params):
        return self.client.get(SEARCH, {'q': q, 'sort': 'relevance', **params}).data

    def test_a_name_in_the_title_outranks_a_mention_in_the_judgment(self):
        """
        The whole point of the weighted vector.

        Under the previous ILIKE these three sorted by year, so the estate case
        — which mentions Abdallah once, as opposing counsel — could and did land
        above the case he is actually a party to.
        """
        results = self._search('Abdallah')['results']
        ids = [r['id'] for r in results]

        self.assertEqual(ids[0], self.titled.id)
        self.assertLess(ids.index(self.in_parties.id), ids.index(self.in_body.id))

    def test_every_result_genuinely_contains_the_term(self):
        results = self._search('Abdallah')['results']
        self.assertEqual(len(results), 3)
        for result in results:
            case = Case.objects.get(id=result['id'])
            haystack = ' '.join(
                filter(None, [case.case_name, case.parties, case.analysis_and_determination])
            ).lower()
            self.assertIn('abdallah', haystack)

    def test_a_multi_word_query_matches_without_being_contiguous(self):
        """
        ILIKE needed the phrase verbatim, so "County Government of Kajiado"
        missed every case that wrote it any other way and reported no matches.
        """
        spaced = make_case(
            case_name='Ole Sipitiek v County Government of Kajiado',
            parties='Ole Sipitiek v County Government of Kajiado',
        )
        reordered = make_case(
            case_name='Kajiado County Government v Nkedianye',
            parties='Kajiado County Government v Nkedianye',
        )

        ids = [r['id'] for r in self._search('County Government of Kajiado')['results']]

        self.assertIn(spaced.id, ids)
        self.assertIn(reordered.id, ids)

    def test_an_unrelated_case_is_not_returned(self):
        make_case(case_name='Wetinda v Republic', parties='Wetinda v Republic')
        ids = [r['id'] for r in self._search('Abdallah')['results']]
        self.assertEqual(len(ids), 3)


class CaseSearchHighlightTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.titled = make_case(
            case_name='Abdallah v Republic',
            parties='Abdallah v Republic',
        )
        cls.deep = make_case(
            case_name="In re Estate of Ng'eno (Deceased)",
            parties="In re Estate of Ng'eno",
            analysis_and_determination=(
                'The court considered the evidence. Mr Abdallah, for the '
                'respondent, urged that the deceased had testamentary capacity '
                'at the material time.'
            ),
        )

    def setUp(self):
        self.client = APIClient()

    def test_the_title_comes_back_with_the_match_marked(self):
        results = self.client.get(SEARCH, {'q': 'Abdallah', 'sort': 'relevance'}).data['results']
        titled = next(r for r in results if r['id'] == self.titled.id)

        self.assertEqual(titled['name_highlight'], '<mark>Abdallah</mark> v Republic')

    def test_a_deep_match_returns_the_sentence_that_proves_it(self):
        """
        Without this the card shows a summary containing none of the searched
        words, and a correct result looks like a false positive.
        """
        results = self.client.get(SEARCH, {'q': 'Abdallah', 'sort': 'relevance'}).data['results']
        deep = next(r for r in results if r['id'] == self.deep.id)

        self.assertIsNotNone(deep['highlight'])
        self.assertIn('<mark>Abdallah</mark>', deep['highlight'])
        self.assertEqual(deep['matched_in'], 'judgment')

    def test_browsing_without_a_query_carries_no_highlights(self):
        results = self.client.get(SEARCH).data['results']
        self.assertTrue(all(r['highlight'] is None for r in results))
        self.assertTrue(all(r['matched_in'] is None for r in results))


class CaseSearchFuzzyFallbackTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for i in range(4):
            make_case(
                case_name=f'Mohamed v Republic ({i})',
                parties=f'Mohamed v Republic ({i})',
            )

    def setUp(self):
        self.client = APIClient()

    def test_an_exact_query_does_not_trigger_the_fallback(self):
        body = self.client.get(SEARCH, {'q': 'Mohamed', 'sort': 'relevance'}).data

        self.assertFalse(body['is_fuzzy'])
        self.assertEqual(body['pagination']['total'], 4)

    def test_a_misspelling_falls_back_to_similar_names_and_says_so(self):
        """
        `is_fuzzy` is not decoration: showing Mohamed to someone who typed
        Mohammed without saying why is the behaviour being fixed here.
        """
        body = self.client.get(SEARCH, {'q': 'Mohammedd', 'sort': 'relevance'}).data

        self.assertTrue(body['is_fuzzy'])
        self.assertGreater(body['pagination']['total'], 0)

    def test_a_term_in_nothing_returns_nothing_rather_than_guessing(self):
        body = self.client.get(SEARCH, {'q': 'zzzqqqxxx', 'sort': 'relevance'}).data

        self.assertEqual(body['pagination']['total'], 0)
        self.assertFalse(body['is_fuzzy'])


class CaseSearchFacetTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        make_case(case_name='Abdallah v Republic', parties='Abdallah v Republic',
                  court_level='High Court', category='Criminal', year=2024,
                  judges='AB Otieno, J')
        make_case(case_name='Abdallah v Attorney General', parties='Abdallah v AG',
                  court_level='Court of Appeal', category='Civil', year=2023,
                  judges='CD Wanjiru, JA')
        make_case(case_name='Unrelated v Republic', parties='Unrelated v Republic',
                  court_level='High Court', category='Criminal', year=2024,
                  judges='AB Otieno, J')

    def setUp(self):
        self.client = APIClient()

    def test_facets_describe_the_matched_set_not_the_whole_corpus(self):
        facets = self.client.get(SEARCH, {'q': 'Abdallah'}).data['facets']

        courts = {c['value']: c['count'] for c in facets['courts']}
        self.assertEqual(courts, {'High Court': 1, 'Court of Appeal': 1})

        years = {y['value']: y['count'] for y in facets['years']}
        self.assertEqual(years, {2024: 1, 2023: 1})

    def test_judge_facets_survive_sql_grouping(self):
        """
        Judges are parsed out of a packed string ("DK Maraga, CJ, PM Mwilu,
        DCJ"), so grouping in SQL has to weight each parsed name by the group
        count rather than counting rows.
        """
        facets = self.client.get(SEARCH).data['facets']
        judges = {j['value']: j['count'] for j in facets['judges']}

        self.assertEqual(judges['AB Otieno'], 2)
        self.assertEqual(judges['CD Wanjiru'], 1)


class CaseSearchVectorMaintenanceTests(TestCase):
    """The trigger, not `save()`, is what keeps the vector true."""

    def test_a_new_case_is_searchable_immediately(self):
        case = make_case(case_name='Freshly Ingested v Republic',
                         parties='Freshly Ingested v Republic')

        results = APIClient().get(SEARCH, {'q': 'Freshly Ingested'}).data['results']
        self.assertEqual([r['id'] for r in results], [case.id])

    def test_renaming_a_case_updates_what_it_matches(self):
        case = make_case(case_name='Sipitiek v Republic', parties='Sipitiek v Republic')

        Case.objects.filter(id=case.id).update(
            case_name='Renamed Entirely v Republic',
            parties='Renamed Entirely v Republic',
        )

        client = APIClient()
        # "Before" would be a poor probe — it is an English stop word, so the
        # tsquery drops it and the assertion would really be testing "Republic".
        self.assertEqual(client.get(SEARCH, {'q': 'Renamed Entirely'}).data['pagination']['total'], 1)
        self.assertEqual(client.get(SEARCH, {'q': 'Sipitiek'}).data['pagination']['total'], 0)
