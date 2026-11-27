"""Text normalisation on the corpus: citations (Y9) and chapter labels (CN1)."""

from django.test import TestCase

from apps.chatbot.models import (
    Case,
    ConstitutionProvision,
    clean_chapter,
    clean_citation,
)


class CleanCitationTests(TestCase):
    def test_strips_the_copy_button_label_and_nbsp(self):
        self.assertEqual(
            clean_citation('[2025]\xa0KEHC\xa04253\xa0(KLR)               Copy'),
            '[2025] KEHC 4253 (KLR)',
        )

    def test_leaves_a_clean_citation_alone(self):
        self.assertEqual(clean_citation('[2026] KESC 47 (KLR)'), '[2026] KESC 47 (KLR)')

    def test_keeps_copy_when_it_is_not_the_trailing_label(self):
        # "Copyright" and a mid-string "Copy" are not the affordance.
        self.assertEqual(
            clean_citation('[2020] KECA 1 (KLR) Copyright'),
            '[2020] KECA 1 (KLR) Copyright',
        )

    def test_blank_becomes_null(self):
        self.assertIsNone(clean_citation('   '))
        self.assertEqual(clean_citation(None), None)

    def test_save_cleans_every_writer(self):
        case = Case.objects.create(
            case_name='Probe', media_neutral_citation='[2025]\xa0KEHC\xa01\xa0(KLR)  Copy'
        )
        case.refresh_from_db()
        self.assertEqual(case.media_neutral_citation, '[2025] KEHC 1 (KLR)')


class CleanChapterTests(TestCase):
    def test_folds_a_shouted_numeral(self):
        self.assertEqual(
            clean_chapter('Chapter ONE — Sovereignty Of The People'),
            'Chapter One — Sovereignty Of The People',
        )
        self.assertEqual(
            clean_chapter('Chapter TWELVE — Public Finance'),
            'Chapter Twelve — Public Finance',
        )

    def test_leaves_the_chapter_title_alone(self):
        # The title is content — folding its casing would be rewriting the
        # source, which is not what this fixes.
        self.assertEqual(
            clean_chapter('Chapter Four — The Bill Of Rights'),
            'Chapter Four — The Bill Of Rights',
        )

    def test_blank_is_untouched(self):
        self.assertEqual(clean_chapter(''), '')

    def test_save_cleans_every_writer(self):
        provision = ConstitutionProvision.objects.create(
            article_number='47',
            title='Fair administrative action',
            chapter='Chapter FOUR — The Bill Of Rights',
            text='Every person has the right to administrative action…',
        )
        provision.refresh_from_db()
        self.assertEqual(provision.chapter, 'Chapter Four — The Bill Of Rights')
