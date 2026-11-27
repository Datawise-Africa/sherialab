"""The legal-domain normaliser (D1): fold variants, never reclassify."""

from django.test import TestCase

from apps.chatbot.legal_domains import canonical_legal_domain
from apps.chatbot.models import Case


class CanonicalLegalDomainTests(TestCase):
    def test_folds_the_typos_that_split_commercial_and_tax(self):
        for variant in (
            'Commercal and Tax',
            'Commercial an Tax',
            'Commercial and tax',
            'Commercial & Tax',
            '  Commercial and Tax  ',
        ):
            self.assertEqual(
                canonical_legal_domain(variant), 'Commercial and Tax', variant
            )

    def test_takes_the_canonical_casing(self):
        self.assertEqual(canonical_legal_domain('civil'), 'Civil')
        self.assertEqual(
            canonical_legal_domain('anti-corruption and economic crimes'),
            'Anti-Corruption and Economic Crimes',
        )

    def test_blank_is_blank_not_a_domain(self):
        for value in ('', '   ', None):
            self.assertEqual(canonical_legal_domain(value), '')

    def test_does_not_reclassify_what_it_does_not_recognise(self):
        # `Election` may or may not be `Election Petitions`; that is a taxonomy
        # decision, and a normaliser making it silently is how data gets worse.
        for value in ('Election', 'Probate & Administration', 'Petition'):
            self.assertEqual(canonical_legal_domain(value), value)


class CaseSaveNormalisationTests(TestCase):
    def test_save_folds_the_value(self):
        case = Case.objects.create(case_name='X v Y', legal_domain='Commercal and Tax')
        case.refresh_from_db()
        self.assertEqual(case.legal_domain, 'Commercial and Tax')

    def test_save_stores_blank_as_null(self):
        case = Case.objects.create(case_name='X v Y', legal_domain='')
        case.refresh_from_db()
        self.assertIsNone(case.legal_domain)
