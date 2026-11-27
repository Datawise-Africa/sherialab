"""
Reviews and ratings: eligibility, the rating aggregates, author rights,
professional protections, and admin moderation
(spec §53–§60, §91, §120; Phase 10).
"""

from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.marketplace.models import (
    Conversation,
    FirmMember,
    FirmMemberRole,
    FirmProfile,
    LawyerProfile,
    LegalRequest,
    MarketplaceAuditLog,
    PracticeArea,
    ProfileStatus,
    Review,
    ReviewReport,
    ReviewStatus,
)

User = get_user_model()

REVIEWS = '/api/marketplace/reviews/'
ELIGIBLE = '/api/marketplace/reviews/eligible/'
ADMIN_REVIEWS = '/api/marketplace/admin/reviews/'


def make_user(email, **kwargs):
    return User.objects.create_user(email=email, password='pass12345', **kwargs)


def auth(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def make_lawyer(email='advocate@example.com'):
    user = make_user(email)
    profile = LawyerProfile.objects.create(
        user=user, first_name='Asha', last_name='Njeri',
        display_name='Asha Njeri', status=ProfileStatus.APPROVED,
    )
    return user, profile


def make_firm(name='Njoroge & Co', admin_email='admin@firm.example'):
    firm = FirmProfile.objects.create(name=name, status=ProfileStatus.APPROVED)
    admin = make_user(admin_email)
    FirmMember.objects.create(firm=firm, user=admin, role=FirmMemberRole.FIRM_ADMIN)
    return admin, firm


def make_engagement(client_user, *, accepted_by=None, contact_name='Peter Otieno', **target):
    """A request, optionally taken all the way to an accepted conversation."""
    request = LegalRequest.objects.create(
        client=client_user,
        practice_area=PracticeArea.objects.get(slug='criminal-law'),
        title='Arrested at a roadblock',
        description='I was arrested yesterday evening and held overnight.',
        contact_name=contact_name,
        **target,
    )
    if accepted_by is not None:
        request.accept(actor=accepted_by)
    return request


class ReviewEligibilityTests(TestCase):
    """Spec §54 — a review has to be earned through a platform interaction."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.client_user = make_user('client@example.com')
        self.lawyer_user, self.lawyer = make_lawyer()

    def test_a_client_can_review_after_an_accepted_request(self):
        request = make_engagement(self.client_user, lawyer=self.lawyer, accepted_by=self.lawyer_user)

        response = auth(self.client_user).post(
            REVIEWS, {'legal_request': request.pk, 'rating': 5, 'comment': 'Excellent.'}, format='json'
        )

        self.assertEqual(response.status_code, 201)
        review = Review.objects.get()
        self.assertEqual(review.lawyer, self.lawyer)
        self.assertEqual(review.client, self.client_user)
        self.assertEqual(review.status, ReviewStatus.PUBLISHED)

    def test_a_stranger_cannot_review_a_lawyer_they_never_contacted(self):
        """The core protection: no engagement, no review."""
        stranger = make_user('stranger@example.com')
        request = make_engagement(self.client_user, lawyer=self.lawyer, accepted_by=self.lawyer_user)

        response = auth(stranger).post(
            REVIEWS, {'legal_request': request.pk, 'rating': 1}, format='json'
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(Review.objects.count(), 0)

    def test_a_pending_request_is_not_enough(self):
        request = make_engagement(self.client_user, lawyer=self.lawyer)

        response = auth(self.client_user).post(
            REVIEWS, {'legal_request': request.pk, 'rating': 5}, format='json'
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn('accepted', str(response.data).lower())

    def test_a_declined_request_is_not_enough(self):
        request = make_engagement(self.client_user, lawyer=self.lawyer)
        request.decline(actor=self.lawyer_user)

        response = auth(self.client_user).post(
            REVIEWS, {'legal_request': request.pk, 'rating': 1}, format='json'
        )
        self.assertEqual(response.status_code, 400)

    def test_a_ghosting_professional_can_still_be_reviewed(self):
        """
        Acceptance alone qualifies. Requiring a reply would let a professional
        mute every complaint about non-responsiveness by staying silent.
        """
        request = make_engagement(self.client_user, lawyer=self.lawyer, accepted_by=self.lawyer_user)
        Conversation.objects.get().messages.filter(is_from_client=False).delete()

        response = auth(self.client_user).post(
            REVIEWS, {'legal_request': request.pk, 'rating': 1, 'comment': 'Never replied.'},
            format='json',
        )
        self.assertEqual(response.status_code, 201)

    def test_one_review_per_engagement(self):
        request = make_engagement(self.client_user, lawyer=self.lawyer, accepted_by=self.lawyer_user)
        client = auth(self.client_user)

        first = client.post(REVIEWS, {'legal_request': request.pk, 'rating': 5}, format='json')
        second = client.post(REVIEWS, {'legal_request': request.pk, 'rating': 1}, format='json')

        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 400)
        self.assertEqual(Review.objects.count(), 1)

    def test_a_second_engagement_earns_a_second_review(self):
        first_matter = make_engagement(self.client_user, lawyer=self.lawyer, accepted_by=self.lawyer_user)
        auth(self.client_user).post(REVIEWS, {'legal_request': first_matter.pk, 'rating': 5}, format='json')

        second_matter = make_engagement(self.client_user, lawyer=self.lawyer, accepted_by=self.lawyer_user)
        response = auth(self.client_user).post(
            REVIEWS, {'legal_request': second_matter.pk, 'rating': 4}, format='json'
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(Review.objects.count(), 2)

    def test_the_target_comes_from_the_engagement_not_the_payload(self):
        """A payload must not be able to aim a rating at an unrelated professional."""
        _, other = make_lawyer('other@example.com')
        request = make_engagement(self.client_user, lawyer=self.lawyer, accepted_by=self.lawyer_user)

        auth(self.client_user).post(
            REVIEWS,
            {'legal_request': request.pk, 'rating': 1, 'lawyer': other.pk, 'firm': None},
            format='json',
        )

        review = Review.objects.get()
        self.assertEqual(review.lawyer, self.lawyer)
        other.refresh_from_db()
        self.assertEqual(other.review_count, 0)

    def test_ratings_outside_one_to_five_are_refused(self):
        request = make_engagement(self.client_user, lawyer=self.lawyer, accepted_by=self.lawyer_user)
        client = auth(self.client_user)

        for rating in (0, 6, -1):
            with self.subTest(rating=rating):
                response = client.post(
                    REVIEWS, {'legal_request': request.pk, 'rating': rating}, format='json'
                )
                self.assertEqual(response.status_code, 400)

    def test_anonymous_users_cannot_review(self):
        request = make_engagement(self.client_user, lawyer=self.lawyer, accepted_by=self.lawyer_user)
        response = APIClient().post(
            REVIEWS, {'legal_request': request.pk, 'rating': 5}, format='json'
        )
        self.assertEqual(response.status_code, 401)

    def test_a_firm_engagement_is_reviewable(self):
        admin, firm = make_firm()
        request = make_engagement(self.client_user, firm=firm, accepted_by=admin)

        response = auth(self.client_user).post(
            REVIEWS, {'legal_request': request.pk, 'rating': 4}, format='json'
        )

        self.assertEqual(response.status_code, 201)
        review = Review.objects.get()
        self.assertEqual(review.firm, firm)
        self.assertIsNone(review.lawyer)


class EligiblePromptTests(TestCase):
    """The 'Review available' prompt must agree with what submission allows."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.client_user = make_user('client@example.com')
        self.lawyer_user, self.lawyer = make_lawyer()

    def test_an_accepted_engagement_is_offered(self):
        make_engagement(self.client_user, lawyer=self.lawyer, accepted_by=self.lawyer_user)

        response = auth(self.client_user).get(ELIGIBLE)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['professional']['name'], 'Asha Njeri')

    def test_a_pending_engagement_is_not_offered(self):
        make_engagement(self.client_user, lawyer=self.lawyer)
        self.assertEqual(len(auth(self.client_user).get(ELIGIBLE).data), 0)

    def test_an_already_reviewed_engagement_drops_off(self):
        request = make_engagement(self.client_user, lawyer=self.lawyer, accepted_by=self.lawyer_user)
        auth(self.client_user).post(REVIEWS, {'legal_request': request.pk, 'rating': 5}, format='json')

        self.assertEqual(len(auth(self.client_user).get(ELIGIBLE).data), 0)

    def test_another_clients_engagement_is_never_offered(self):
        make_engagement(self.client_user, lawyer=self.lawyer, accepted_by=self.lawyer_user)
        self.assertEqual(len(auth(make_user('other@example.com')).get(ELIGIBLE).data), 0)


class RatingAggregateTests(TestCase):
    """The numbers that have read 0.00 since Phase 1 finally move."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.lawyer_user, self.lawyer = make_lawyer()

    def _review(self, rating, email):
        client_user = make_user(email)
        request = make_engagement(client_user, lawyer=self.lawyer, accepted_by=self.lawyer_user)
        return auth(client_user).post(
            REVIEWS, {'legal_request': request.pk, 'rating': rating}, format='json'
        )

    def test_a_review_updates_the_profile_aggregate(self):
        self._review(5, 'a@example.com')

        self.lawyer.refresh_from_db()
        self.assertEqual(self.lawyer.average_rating, Decimal('5.00'))
        self.assertEqual(self.lawyer.review_count, 1)

    def test_the_average_is_the_mean_of_published_reviews(self):
        self._review(5, 'a@example.com')
        self._review(4, 'b@example.com')
        self._review(3, 'c@example.com')

        self.lawyer.refresh_from_db()
        self.assertEqual(self.lawyer.average_rating, Decimal('4.00'))
        self.assertEqual(self.lawyer.review_count, 3)

    def test_editing_a_review_moves_the_average(self):
        response = self._review(5, 'a@example.com')
        review_id = response.data['id']
        client_user = User.objects.get(email='a@example.com')

        auth(client_user).patch(f'{REVIEWS}{review_id}/', {'rating': 1}, format='json')

        self.lawyer.refresh_from_db()
        self.assertEqual(self.lawyer.average_rating, Decimal('1.00'))
        self.assertEqual(self.lawyer.review_count, 1)

    def test_deleting_a_review_removes_it_from_the_average(self):
        first = self._review(5, 'a@example.com')
        self._review(1, 'b@example.com')
        auth(User.objects.get(email='a@example.com')).delete(f"{REVIEWS}{first.data['id']}/")

        self.lawyer.refresh_from_db()
        self.assertEqual(self.lawyer.average_rating, Decimal('1.00'))
        self.assertEqual(self.lawyer.review_count, 1)

    def test_hiding_a_review_drops_it_from_the_rating_immediately(self):
        self._review(5, 'a@example.com')
        self._review(1, 'b@example.com')
        hidden = Review.objects.get(rating=1)

        hidden.apply_moderation(status=ReviewStatus.HIDDEN, actor=make_user('admin@x.com'))

        self.lawyer.refresh_from_db()
        self.assertEqual(self.lawyer.average_rating, Decimal('5.00'))
        self.assertEqual(self.lawyer.review_count, 1)

    def test_a_reported_review_still_counts(self):
        """Spec §59 — objecting to a review must not suppress it."""
        self._review(1, 'a@example.com')
        Review.objects.update(status=ReviewStatus.REPORTED)
        from apps.marketplace.models import recalculate_rating

        recalculate_rating(self.lawyer)

        self.lawyer.refresh_from_db()
        self.assertEqual(self.lawyer.review_count, 1)

    def test_the_rating_reaches_search_and_cards(self):
        self._review(5, 'a@example.com')

        card = APIClient().get('/api/marketplace/lawyers/').data['results'][0]
        self.assertEqual(card['average_rating'], '5.00')
        self.assertEqual(card['review_count'], 1)

    def test_min_rating_filtering_works_once_ratings_exist(self):
        self._review(2, 'a@example.com')

        self.assertEqual(APIClient().get('/api/marketplace/search/?min_rating=4').data['count'], 0)
        self.assertEqual(APIClient().get('/api/marketplace/search/?min_rating=2').data['count'], 1)


class ReviewDisplayTests(TestCase):
    """Spec §60 — and the privacy line the public list must not cross."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.client_user = make_user('client@example.com')
        self.lawyer_user, self.lawyer = make_lawyer()
        request = make_engagement(self.client_user, lawyer=self.lawyer, accepted_by=self.lawyer_user)
        auth(self.client_user).post(
            REVIEWS,
            {'legal_request': request.pk, 'rating': 5, 'comment': 'Handled my case well.'},
            format='json',
        )
        self.url = f'/api/marketplace/lawyers/{self.lawyer.pk}/reviews/'

    def test_reviews_are_public(self):
        response = APIClient().get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['comment'], 'Handled my case well.')

    def test_the_list_carries_the_rating_summary(self):
        response = APIClient().get(self.url)
        self.assertEqual(response.data['average_rating'], '5.00')
        self.assertEqual(response.data['review_count'], 1)

    def test_the_reviewers_email_is_never_published(self):
        response = APIClient().get(self.url)
        self.assertNotIn('client@example.com', str(response.data))
        self.assertEqual(response.data['results'][0]['author'], 'Peter O.')

    def test_a_client_with_no_stated_name_shows_as_a_verified_client(self):
        other = make_user('anon@example.com')
        request = make_engagement(other, lawyer=self.lawyer, accepted_by=self.lawyer_user, contact_name='')
        auth(other).post(REVIEWS, {'legal_request': request.pk, 'rating': 4}, format='json')

        authors = [r['author'] for r in APIClient().get(self.url).data['results']]
        self.assertIn('Verified client', authors)

    def test_the_engagement_behind_a_review_is_never_published(self):
        """Which matter a named person brought is not public detail (spec §94)."""
        response = APIClient().get(self.url)
        body = str(response.data)
        self.assertNotIn('legal_request', body)
        self.assertNotIn('Arrested at a roadblock', body)

    def test_the_profile_carries_recent_reviews(self):
        response = APIClient().get(f'/api/marketplace/lawyers/{self.lawyer.pk}/')
        self.assertEqual(len(response.data['recent_reviews']), 1)
        self.assertEqual(response.data['average_rating'], '5.00')

    def test_hidden_reviews_disappear_from_the_public_list(self):
        Review.objects.get().apply_moderation(
            status=ReviewStatus.HIDDEN, actor=make_user('admin@x.com')
        )
        self.assertEqual(APIClient().get(self.url).data['count'], 0)

    def test_reviews_of_a_non_public_profile_are_404(self):
        LawyerProfile.objects.filter(pk=self.lawyer.pk).update(status=ProfileStatus.SUSPENDED)
        self.assertEqual(APIClient().get(self.url).status_code, 404)


class ReviewAuthorRightsTests(TestCase):
    """Spec §59 — the author manages their own review; nobody else touches it."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.client_user = make_user('client@example.com')
        self.lawyer_user, self.lawyer = make_lawyer()
        request = make_engagement(self.client_user, lawyer=self.lawyer, accepted_by=self.lawyer_user)
        self.review = Review.objects.create(
            client=self.client_user, lawyer=self.lawyer, legal_request=request,
            conversation=Conversation.objects.get(), rating=2, comment='Slow to respond.',
        )
        self.url = f'{REVIEWS}{self.review.pk}/'

    def test_the_author_can_edit_their_review(self):
        response = auth(self.client_user).patch(
            self.url, {'rating': 4, 'comment': 'Sorted it out in the end.'}, format='json'
        )

        self.assertEqual(response.status_code, 200)
        self.review.refresh_from_db()
        self.assertEqual(self.review.rating, 4)

    def test_the_author_can_delete_their_review(self):
        response = auth(self.client_user).delete(self.url)

        self.assertEqual(response.status_code, 204)
        self.assertEqual(Review.objects.count(), 0)

    def test_the_reviewed_lawyer_cannot_edit_it(self):
        response = auth(self.lawyer_user).patch(self.url, {'rating': 5}, format='json')

        self.assertEqual(response.status_code, 403)
        self.review.refresh_from_db()
        self.assertEqual(self.review.rating, 2)

    def test_the_reviewed_lawyer_cannot_delete_it(self):
        response = auth(self.lawyer_user).delete(self.url)

        self.assertEqual(response.status_code, 403)
        self.assertEqual(Review.objects.count(), 1)

    def test_another_client_cannot_edit_it(self):
        response = auth(make_user('other@example.com')).patch(self.url, {'rating': 5}, format='json')
        self.assertEqual(response.status_code, 403)

    def test_an_author_cannot_move_their_review_to_another_professional(self):
        _, other = make_lawyer('other@example.com')
        auth(self.client_user).patch(self.url, {'rating': 3, 'lawyer': other.pk}, format='json')

        self.review.refresh_from_db()
        self.assertEqual(self.review.lawyer, self.lawyer)

    def test_the_author_still_sees_their_hidden_review(self):
        self.review.apply_moderation(status=ReviewStatus.HIDDEN, actor=make_user('admin@x.com'))

        response = auth(self.client_user).get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], ReviewStatus.HIDDEN)

    def test_an_outsider_cannot_see_a_hidden_review(self):
        self.review.apply_moderation(status=ReviewStatus.HIDDEN, actor=make_user('admin@x.com'))
        self.assertEqual(auth(make_user('nosy@example.com')).get(self.url).status_code, 404)


class ReviewReportTests(TestCase):
    """A professional's only recourse (spec §59)."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.client_user = make_user('client@example.com')
        self.lawyer_user, self.lawyer = make_lawyer()
        request = make_engagement(self.client_user, lawyer=self.lawyer, accepted_by=self.lawyer_user)
        self.review = Review.objects.create(
            client=self.client_user, lawyer=self.lawyer, legal_request=request,
            rating=1, comment='Terrible.',
        )
        self.url = f'{REVIEWS}{self.review.pk}/report/'

    def test_the_reviewed_lawyer_can_report_it(self):
        response = auth(self.lawyer_user).post(
            self.url, {'reason': 'not_a_client', 'details': 'Never instructed me.'}, format='json'
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(ReviewReport.objects.count(), 1)

    def test_reporting_flags_but_does_not_hide(self):
        """The whole point: objecting must not remove the rating."""
        auth(self.lawyer_user).post(self.url, {'reason': 'false_claim'}, format='json')

        self.review.refresh_from_db()
        self.assertEqual(self.review.status, ReviewStatus.REPORTED)
        self.assertTrue(self.review.is_public)

        public = APIClient().get(f'/api/marketplace/lawyers/{self.lawyer.pk}/reviews/')
        self.assertEqual(public.data['count'], 1)

    def test_a_reported_review_still_counts_towards_the_rating(self):
        auth(self.lawyer_user).post(self.url, {'reason': 'false_claim'}, format='json')

        self.lawyer.refresh_from_db()
        self.assertEqual(self.lawyer.review_count, 1)

    def test_repeat_reports_are_refused(self):
        client = auth(self.lawyer_user)
        client.post(self.url, {'reason': 'false_claim'}, format='json')
        second = client.post(self.url, {'reason': 'abusive'}, format='json')

        self.assertEqual(second.status_code, 409)
        self.assertEqual(ReviewReport.objects.count(), 1)

    def test_an_unrelated_lawyer_cannot_report_it(self):
        other_user, _ = make_lawyer('other@example.com')
        self.assertEqual(auth(other_user).post(self.url, {'reason': 'spam'}, format='json').status_code, 404)

    def test_the_client_cannot_report_their_own_review(self):
        # Reporting is the reviewed professional's lever, so a client account
        # is refused before the review is even looked up.
        response = auth(self.client_user).post(self.url, {'reason': 'spam'}, format='json')
        self.assertEqual(response.status_code, 403)

    def test_a_firm_administrator_can_report_a_firm_review(self):
        admin, firm = make_firm()
        request = make_engagement(make_user('c2@example.com'), firm=firm, accepted_by=admin)
        review = Review.objects.create(
            client=request.client, firm=firm, legal_request=request, rating=1,
        )

        response = auth(admin).post(
            f'{REVIEWS}{review.pk}/report/', {'reason': 'not_a_client'}, format='json'
        )
        self.assertEqual(response.status_code, 201)

    def test_an_ordinary_firm_member_cannot_report(self):
        admin, firm = make_firm()
        # Practising, so the refusal is about the firm's review not being
        # theirs to report — not about the account lacking a professional role.
        associate, _ = make_lawyer('associate@firm.example')
        FirmMember.objects.create(firm=firm, user=associate, role=FirmMemberRole.ASSOCIATE)
        request = make_engagement(make_user('c2@example.com'), firm=firm, accepted_by=admin)
        review = Review.objects.create(
            client=request.client, firm=firm, legal_request=request, rating=1,
        )

        response = auth(associate).post(
            f'{REVIEWS}{review.pk}/report/', {'reason': 'spam'}, format='json'
        )
        self.assertEqual(response.status_code, 404)


class ReviewModerationTests(TestCase):
    """Spec §91 — admin review management, and it must be auditable."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.admin = make_user('admin@sheria.africa', is_staff=True, is_superuser=True)
        self.client_user = make_user('client@example.com')
        self.lawyer_user, self.lawyer = make_lawyer()
        request = make_engagement(self.client_user, lawyer=self.lawyer, accepted_by=self.lawyer_user)
        self.review = Review.objects.create(
            client=self.client_user, lawyer=self.lawyer, legal_request=request,
            rating=1, comment='Terrible.',
        )
        self.url = f'{ADMIN_REVIEWS}{self.review.pk}/'

    def test_the_queue_defaults_to_reported_reviews(self):
        listing = auth(self.admin).get(ADMIN_REVIEWS)
        self.assertEqual(listing.data['count'], 0)

        auth(self.lawyer_user).post(f'{REVIEWS}{self.review.pk}/report/', {'reason': 'spam'}, format='json')

        listing = auth(self.admin).get(ADMIN_REVIEWS)
        self.assertEqual(listing.data['count'], 1)
        self.assertEqual(listing.data['results'][0]['open_report_count'], 1)

    def test_the_queue_can_show_everything(self):
        self.assertEqual(auth(self.admin).get(f'{ADMIN_REVIEWS}?all=true').data['count'], 1)

    def test_an_admin_sees_who_really_wrote_it(self):
        response = auth(self.admin).get(self.url)
        self.assertEqual(response.data['client_email'], 'client@example.com')

    def test_an_admin_can_hide_a_review(self):
        response = auth(self.admin).post(
            self.url, {'action': 'hide', 'notes': 'Confirmed not a client.'}, format='json'
        )

        self.assertEqual(response.status_code, 200)
        self.review.refresh_from_db()
        self.assertEqual(self.review.status, ReviewStatus.HIDDEN)
        self.assertEqual(self.review.moderated_by, self.admin)
        self.assertIsNotNone(self.review.moderated_at)

    def test_a_takedown_requires_a_reason(self):
        response = auth(self.admin).post(self.url, {'action': 'remove'}, format='json')

        self.assertEqual(response.status_code, 400)
        self.review.refresh_from_db()
        self.assertEqual(self.review.status, ReviewStatus.PUBLISHED)

    def test_an_admin_can_restore_a_hidden_review(self):
        self.review.apply_moderation(status=ReviewStatus.HIDDEN, actor=self.admin)

        auth(self.admin).post(self.url, {'action': 'publish'}, format='json')

        self.review.refresh_from_db()
        self.assertEqual(self.review.status, ReviewStatus.PUBLISHED)
        self.lawyer.refresh_from_db()
        self.assertEqual(self.lawyer.review_count, 1)

    def test_every_decision_is_audited(self):
        auth(self.admin).post(self.url, {'action': 'hide', 'notes': 'Abusive.'}, format='json')

        entry = MarketplaceAuditLog.objects.latest('created_at')
        self.assertEqual(entry.actor, self.admin)
        self.assertEqual(entry.lawyer, self.lawyer)
        self.assertEqual(entry.notes, 'Abusive.')
        self.assertEqual(entry.new_status, ReviewStatus.HIDDEN)

    def test_moderating_resolves_the_open_reports(self):
        auth(self.lawyer_user).post(f'{REVIEWS}{self.review.pk}/report/', {'reason': 'spam'}, format='json')

        auth(self.admin).post(self.url, {'action': 'hide', 'notes': 'Agreed.'}, format='json')

        self.assertEqual(ReviewReport.objects.filter(resolved=False).count(), 0)

    def test_a_professional_can_report_again_after_resolution(self):
        client = auth(self.lawyer_user)
        client.post(f'{REVIEWS}{self.review.pk}/report/', {'reason': 'spam'}, format='json')
        auth(self.admin).post(self.url, {'action': 'publish'}, format='json')

        again = client.post(f'{REVIEWS}{self.review.pk}/report/', {'reason': 'abusive'}, format='json')
        self.assertEqual(again.status_code, 201)

    def test_the_moderation_queue_is_admin_only(self):
        self.assertEqual(auth(self.lawyer_user).get(ADMIN_REVIEWS).status_code, 403)
        self.assertEqual(auth(self.client_user).get(self.url).status_code, 403)
        self.assertEqual(APIClient().get(ADMIN_REVIEWS).status_code, 401)

    def test_a_professional_cannot_moderate_a_review_about_themselves(self):
        response = auth(self.lawyer_user).post(
            self.url, {'action': 'remove', 'notes': 'I disagree.'}, format='json'
        )

        self.assertEqual(response.status_code, 403)
        self.review.refresh_from_db()
        self.assertEqual(self.review.status, ReviewStatus.PUBLISHED)

    def test_internal_moderation_notes_stay_internal(self):
        auth(self.admin).post(self.url, {'action': 'hide', 'notes': 'Suspected competitor.'}, format='json')

        as_author = auth(self.client_user).get(f'{REVIEWS}{self.review.pk}/')
        self.assertNotIn('Suspected competitor', str(as_author.data))
        self.assertNotIn('moderation_notes', as_author.data)
