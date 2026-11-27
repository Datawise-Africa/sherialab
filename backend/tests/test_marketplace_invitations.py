"""
Past-client review invitations: issuing, redeeming, and the abuse controls
that stand in for engagement proof (spec §61–§65; Phase 11).

The invariant under test throughout is that an invited review is *weaker* than
an earned one and is treated as such: it arrives PENDING, it does not move a
professional's rating until an administrator publishes it, and the token that
produced it can only be spent once.
"""

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.marketplace.models import (
    FirmMember,
    FirmMemberRole,
    FirmProfile,
    InvitationStatus,
    LawyerProfile,
    ProfileStatus,
    Review,
    ReviewInvitation,
    ReviewStatus,
)
from apps.marketplace.models.invitation import INVITATION_DAILY_LIMIT

User = get_user_model()

INVITATIONS = '/api/marketplace/invitations/'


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


def make_firm(name='Njoroge & Co', admin_email='firmadmin@firm.example'):
    firm = FirmProfile.objects.create(name=name, status=ProfileStatus.APPROVED)
    admin = make_user(admin_email)
    FirmMember.objects.create(firm=firm, user=admin, role=FirmMemberRole.FIRM_ADMIN)
    return admin, firm


def invite(lawyer_user, **payload):
    body = {'client_name': 'Peter Otieno', 'email': 'peter@example.com'}
    body.update(payload)
    return auth(lawyer_user).post(INVITATIONS, body, format='json')


class InvitationCreationTests(TestCase):
    """Spec §61 — a professional invites someone they acted for before."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.lawyer_user, self.lawyer = make_lawyer()

    def test_a_lawyer_can_invite_a_past_client(self):
        response = invite(self.lawyer_user)

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['client_name'], 'Peter Otieno')
        self.assertEqual(response.data['status'], InvitationStatus.PENDING)
        self.assertTrue(response.data['is_redeemable'])

    def test_the_invite_url_is_returned_so_the_professional_can_send_it(self):
        """Nothing in the repo sends email, so the link is the delivery."""
        response = invite(self.lawyer_user)

        self.assertIsNotNone(response.data['invite_url'])
        self.assertIn('/review-invitation/', response.data['invite_url'])

    def test_the_invitation_records_who_created_it(self):
        """Spec §65 — an unattributable invitation cannot be investigated."""
        invite(self.lawyer_user)

        invitation = ReviewInvitation.objects.get()
        self.assertEqual(invitation.created_by, self.lawyer_user)
        self.assertEqual(invitation.lawyer, self.lawyer)

    def test_a_contact_detail_is_required(self):
        response = invite(self.lawyer_user, email='', phone='')

        self.assertEqual(response.status_code, 400)

    def test_a_phone_number_alone_is_enough(self):
        response = invite(self.lawyer_user, email='', phone='+254700000000')

        self.assertEqual(response.status_code, 201)

    def test_a_plain_client_cannot_invite_anyone(self):
        """No advocate profile, no firm rights — nothing to be reviewed for."""
        response = invite(make_user('nobody@example.com'))

        self.assertEqual(response.status_code, 403)

    def test_anonymous_users_cannot_create_invitations(self):
        response = APIClient().post(
            INVITATIONS, {'client_name': 'X', 'email': 'x@example.com'}, format='json'
        )

        self.assertEqual(response.status_code, 401)

    def test_the_target_cannot_be_set_from_the_payload(self):
        """
        The professional is resolved from the caller, so naming another
        advocate in the body must not credit them.
        """
        _, other = make_lawyer('other@example.com')

        invite(self.lawyer_user, lawyer=other.pk)

        self.assertEqual(ReviewInvitation.objects.get().lawyer, self.lawyer)


class FirmInvitationTests(TestCase):
    """Spec §64 — the same flow for a firm, restricted to its administrators."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.admin_user, self.firm = make_firm()

    def test_a_firm_admin_can_invite_on_behalf_of_the_firm(self):
        response = auth(self.admin_user).post(
            INVITATIONS,
            {'client_name': 'Amina Yusuf', 'email': 'amina@example.com',
             'firm': self.firm.pk},
            format='json',
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(ReviewInvitation.objects.get().firm, self.firm)

    def test_an_ordinary_member_cannot_invite_in_the_firms_name(self):
        associate = make_user('associate@firm.example')
        FirmMember.objects.create(
            firm=self.firm, user=associate, role=FirmMemberRole.ASSOCIATE
        )

        response = auth(associate).post(
            INVITATIONS,
            {'client_name': 'Amina', 'email': 'a@example.com', 'firm': self.firm.pk},
            format='json',
        )

        self.assertEqual(response.status_code, 403)


class InvitationAbuseControlTests(TestCase):
    """Spec §65 — the controls standing in for engagement proof."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.lawyer_user, self.lawyer = make_lawyer()

    def test_the_same_email_cannot_be_invited_twice_while_pending(self):
        invite(self.lawyer_user)

        response = invite(self.lawyer_user)

        self.assertEqual(response.status_code, 409)

    def test_the_same_email_can_be_invited_again_once_the_first_is_spent(self):
        """A genuine repeat client is not an abuse case."""
        invite(self.lawyer_user)
        ReviewInvitation.objects.update(status=InvitationStatus.ACCEPTED)

        response = invite(self.lawyer_user)

        self.assertEqual(response.status_code, 201)

    def test_a_daily_limit_caps_bulk_invitations(self):
        for index in range(INVITATION_DAILY_LIMIT):
            ReviewInvitation.objects.create(
                lawyer=self.lawyer,
                created_by=self.lawyer_user,
                client_name=f'Client {index}',
                email=f'client{index}@example.com',
            )

        response = invite(self.lawyer_user, email='onemore@example.com')

        self.assertEqual(response.status_code, 429)

    def test_tokens_are_unguessable_and_unique(self):
        invite(self.lawyer_user, email='a@example.com')
        invite(self.lawyer_user, email='b@example.com')

        tokens = list(ReviewInvitation.objects.values_list('token', flat=True))
        self.assertEqual(len(set(tokens)), 2)
        # 256 bits, url-safe base64 — comfortably beyond brute force.
        self.assertGreaterEqual(min(len(token) for token in tokens), 40)

    def test_an_invitation_expires(self):
        invite(self.lawyer_user)
        invitation = ReviewInvitation.objects.get()

        self.assertTrue(invitation.is_redeemable)

        invitation.expires_at = timezone.now() - timezone.timedelta(seconds=1)
        invitation.save(update_fields=['expires_at'])

        self.assertFalse(invitation.is_redeemable)
        self.assertEqual(invitation.display_status, InvitationStatus.EXPIRED)

    def test_the_history_lists_only_the_professionals_own_invitations(self):
        invite(self.lawyer_user)
        other_user, other = make_lawyer('other@example.com')
        ReviewInvitation.objects.create(
            lawyer=other, created_by=other_user,
            client_name='Someone else', email='else@example.com',
        )

        response = auth(self.lawyer_user).get(INVITATIONS)

        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['client_name'], 'Peter Otieno')


class InvitationRevocationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.lawyer_user, self.lawyer = make_lawyer()
        invite(self.lawyer_user)
        self.invitation = ReviewInvitation.objects.get()

    def revoke(self, user, invitation=None):
        target = invitation or self.invitation
        return auth(user).post(f'{INVITATIONS}{target.pk}/revoke/')

    def test_a_professional_can_withdraw_an_unspent_invitation(self):
        response = self.revoke(self.lawyer_user)

        self.assertEqual(response.status_code, 200)
        self.invitation.refresh_from_db()
        self.assertEqual(self.invitation.status, InvitationStatus.REVOKED)

    def test_revoking_keeps_the_row_so_the_history_stays_complete(self):
        self.revoke(self.lawyer_user)

        self.assertEqual(ReviewInvitation.objects.count(), 1)

    def test_a_revoked_token_no_longer_opens_a_review_form(self):
        self.revoke(self.lawyer_user)

        response = APIClient().get(f'{INVITATIONS}{self.invitation.token}/')

        self.assertEqual(response.status_code, 404)

    def test_another_professional_gets_404_not_403(self):
        """A 403 would confirm the invitation exists."""
        other_user, _ = make_lawyer('other@example.com')

        response = self.revoke(other_user)

        self.assertEqual(response.status_code, 404)


class PublicInvitationTests(TestCase):
    """What the invitee can see before they write anything."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.lawyer_user, self.lawyer = make_lawyer()
        invite(self.lawyer_user)
        self.invitation = ReviewInvitation.objects.get()

    def test_the_link_shows_who_is_asking(self):
        response = APIClient().get(f'{INVITATIONS}{self.invitation.token}/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['professional']['name'], 'Asha Njeri')
        self.assertEqual(response.data['client_name'], 'Peter Otieno')

    def test_the_public_view_leaks_nothing_else(self):
        """A leaked token must not become a data source."""
        response = APIClient().get(f'{INVITATIONS}{self.invitation.token}/')

        for leaked in ('token', 'email', 'phone', 'created_by', 'invite_url'):
            self.assertNotIn(leaked, response.data)

    def test_an_unknown_token_is_404(self):
        response = APIClient().get(f'{INVITATIONS}not-a-real-token/')

        self.assertEqual(response.status_code, 404)


class InvitedReviewTests(TestCase):
    """Spec §63 — redeeming a token produces a review awaiting moderation."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.lawyer_user, self.lawyer = make_lawyer()
        invite(self.lawyer_user)
        self.invitation = ReviewInvitation.objects.get()
        self.url = f'{INVITATIONS}{self.invitation.token}/review/'

    def submit(self, **payload):
        body = {'rating': 5, 'comment': 'Handled my matter well back in 2023.'}
        body.update(payload)
        return APIClient().post(self.url, body, format='json')

    def test_a_past_client_can_submit_without_an_account(self):
        response = self.submit()

        self.assertEqual(response.status_code, 201)
        self.assertEqual(Review.objects.count(), 1)
        self.assertIsNone(Review.objects.get().client)

    def test_the_review_is_pending_not_published(self):
        """
        The difference that matters: an earned review publishes immediately,
        an invited one is checked first because the professional solicited it.
        """
        self.submit()

        self.assertEqual(Review.objects.get().status, ReviewStatus.PENDING)

    def test_a_pending_invited_review_does_not_move_the_rating(self):
        self.submit()
        self.lawyer.refresh_from_db()

        self.assertEqual(self.lawyer.review_count, 0)
        self.assertEqual(float(self.lawyer.average_rating), 0.0)

    def test_publishing_it_then_counts_towards_the_rating(self):
        self.submit()
        review = Review.objects.get()
        review.status = ReviewStatus.PUBLISHED
        review.save(update_fields=['status'])

        from apps.marketplace.models import recalculate_rating
        recalculate_rating(self.lawyer)
        self.lawyer.refresh_from_db()

        self.assertEqual(self.lawyer.review_count, 1)
        self.assertEqual(float(self.lawyer.average_rating), 5.0)

    def test_the_token_is_single_use(self):
        self.submit()

        response = self.submit()

        self.assertEqual(response.status_code, 404)
        self.assertEqual(Review.objects.count(), 1)

    def test_submitting_marks_the_invitation_accepted(self):
        self.submit()
        self.invitation.refresh_from_db()

        self.assertEqual(self.invitation.status, InvitationStatus.ACCEPTED)
        self.assertIsNotNone(self.invitation.accepted_at)

    def test_an_expired_token_is_refused(self):
        self.invitation.expires_at = timezone.now() - timezone.timedelta(seconds=1)
        self.invitation.save(update_fields=['expires_at'])

        response = self.submit()

        self.assertEqual(response.status_code, 404)
        self.assertEqual(Review.objects.count(), 0)

    def test_the_rating_is_still_bounded(self):
        response = self.submit(rating=9)

        self.assertEqual(response.status_code, 400)

    def test_the_review_is_credited_to_the_invited_name(self):
        self.submit()
        review = Review.objects.get()

        self.assertTrue(review.is_invited)
        self.assertEqual(review.author_display, 'Peter O.')

    def test_an_invited_review_is_never_labelled_verified(self):
        """
        "Verified client" means the platform saw the engagement. Nothing
        verified this one, so the label must not claim otherwise.
        """
        self.invitation.client_name = ''
        self.invitation.save(update_fields=['client_name'])
        self.submit()

        self.assertEqual(Review.objects.get().author_display, 'Past client')

    def test_an_invited_review_is_not_owned_by_anonymous_visitors(self):
        """
        A null client and an anonymous user both have no id — comparing them
        naively would make every invited review look like the reader's own.
        """
        self.submit()
        review = Review.objects.get()

        self.assertFalse(review.is_authored_by(None))
        self.assertFalse(review.is_authored_by(make_user('bystander@example.com')))


class InvitedReviewVisibilityTests(TestCase):
    """How an invited review appears once an administrator publishes it."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.lawyer_user, self.lawyer = make_lawyer()
        invite(self.lawyer_user)
        invitation = ReviewInvitation.objects.get()
        APIClient().post(
            f'{INVITATIONS}{invitation.token}/review/',
            {'rating': 4, 'comment': 'Good work.'},
            format='json',
        )
        self.review = Review.objects.get()

    def test_a_pending_review_is_absent_from_the_public_profile(self):
        response = APIClient().get(
            f'/api/marketplace/lawyers/{self.lawyer.pk}/reviews/'
        )

        self.assertEqual(response.data['count'], 0)

    def test_a_published_invited_review_is_flagged_as_invited(self):
        """
        A reader weighing a rating is entitled to know it was solicited by the
        professional rather than earned through the platform.
        """
        self.review.status = ReviewStatus.PUBLISHED
        self.review.save(update_fields=['status'])

        response = APIClient().get(
            f'/api/marketplace/lawyers/{self.lawyer.pk}/reviews/'
        )

        self.assertEqual(response.data['count'], 1)
        self.assertTrue(response.data['results'][0]['is_invited'])

    def test_an_earned_review_is_not_flagged_as_invited(self):
        from apps.marketplace.models import LegalRequest, PracticeArea

        client_user = make_user('client@example.com')
        request = LegalRequest.objects.create(
            client=client_user,
            lawyer=self.lawyer,
            practice_area=PracticeArea.objects.get(slug='criminal-law'),
            title='Bail application',
            description='I was arrested yesterday evening and held overnight.',
            contact_name='Peter Otieno',
        )
        request.accept(actor=self.lawyer_user)
        Review.objects.create(
            client=client_user, lawyer=self.lawyer, legal_request=request, rating=5
        )

        response = APIClient().get(
            f'/api/marketplace/lawyers/{self.lawyer.pk}/reviews/'
        )

        flags = [row['is_invited'] for row in response.data['results']]
        self.assertIn(False, flags)
