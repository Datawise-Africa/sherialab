"""
Conversations and messaging: creation on acceptance, the thread, read state,
attachments, and the authorization boundary spec §51 insists on
(spec §48–§51, §79, §120; Phase 9).
"""

import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.marketplace.models import (
    Conversation,
    ConversationStatus,
    FirmMember,
    FirmMemberRole,
    FirmProfile,
    LawyerProfile,
    LegalRequest,
    Message,
    PracticeArea,
    ProfileStatus,
    RequestStatus,
)

User = get_user_model()

CONVERSATIONS = '/api/marketplace/conversations/'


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


def make_request(client_user, **target):
    return LegalRequest.objects.create(
        client=client_user,
        practice_area=PracticeArea.objects.get(slug='criminal-law'),
        title='Arrested at a roadblock',
        description='I was arrested yesterday evening and held overnight.',
        contact_name='Peter Otieno',
        **target,
    )


class ConversationCreationTests(TestCase):
    """Spec §47 — acceptance is what opens the channel."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.client_user = make_user('client@example.com')
        self.lawyer_user, self.lawyer = make_lawyer()
        self.request = make_request(self.client_user, lawyer=self.lawyer)

    def test_accepting_a_request_opens_a_conversation(self):
        response = auth(self.lawyer_user).post(
            f'/api/marketplace/requests/{self.request.pk}/accept/'
        )
        self.assertEqual(response.status_code, 200)

        conversation = Conversation.objects.get()
        self.assertEqual(conversation.client, self.client_user)
        self.assertEqual(conversation.lawyer, self.lawyer)
        self.assertEqual(conversation.legal_request, self.request)
        self.assertEqual(conversation.status, ConversationStatus.ACTIVE)

    def test_the_accept_response_carries_the_conversation_id(self):
        response = auth(self.lawyer_user).post(
            f'/api/marketplace/requests/{self.request.pk}/accept/'
        )
        self.assertEqual(response.data['conversation_id'], Conversation.objects.get().pk)

    def test_the_client_request_view_links_to_the_conversation(self):
        self.request.accept(actor=self.lawyer_user)

        response = auth(self.client_user).get(f'/api/marketplace/requests/{self.request.pk}/')
        self.assertEqual(response.data['conversation_id'], Conversation.objects.get().pk)

    def test_a_pending_request_has_no_conversation(self):
        response = auth(self.client_user).get(f'/api/marketplace/requests/{self.request.pk}/')
        self.assertIsNone(response.data['conversation_id'])
        self.assertEqual(Conversation.objects.count(), 0)

    def test_declining_opens_nothing(self):
        auth(self.lawyer_user).post(f'/api/marketplace/requests/{self.request.pk}/decline/')
        self.assertEqual(Conversation.objects.count(), 0)

    def test_the_conversation_opens_with_the_clients_original_words(self):
        self.request.accept(actor=self.lawyer_user)

        message = Message.objects.get()
        self.assertEqual(message.content, self.request.description)
        self.assertEqual(message.sender, self.client_user)
        self.assertTrue(message.is_from_client)

    def test_opening_is_idempotent(self):
        """A retried acceptance must not produce a second thread."""
        self.request.accept(actor=self.lawyer_user)
        Conversation.open_for(self.request)

        self.assertEqual(Conversation.objects.count(), 1)
        self.assertEqual(Message.objects.count(), 1)

    def test_a_firm_acceptance_opens_a_firm_conversation(self):
        admin, firm = make_firm()
        firm_request = make_request(self.client_user, firm=firm)
        firm_request.accept(actor=admin)

        conversation = Conversation.objects.get(firm=firm)
        self.assertIsNone(conversation.lawyer)
        self.assertEqual(conversation.professional_type, 'firm')


class ConversationAccessTests(TestCase):
    """Spec §51 — changing an id must never reach someone else's conversation."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.client_user = make_user('client@example.com')
        self.lawyer_user, self.lawyer = make_lawyer()
        request = make_request(self.client_user, lawyer=self.lawyer)
        request.accept(actor=self.lawyer_user)
        self.conversation = Conversation.objects.get()
        self.url = f'{CONVERSATIONS}{self.conversation.pk}/'
        self.messages_url = f'{self.url}messages/'

    def test_the_client_can_open_it(self):
        response = auth(self.client_user).get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data['is_client'])

    def test_the_professional_can_open_it(self):
        response = auth(self.lawyer_user).get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data['is_client'])

    def test_an_outsider_gets_404_on_every_route(self):
        outsider = make_user('outsider@example.com')
        client = auth(outsider)

        self.assertEqual(client.get(self.url).status_code, 404)
        self.assertEqual(client.get(self.messages_url).status_code, 404)
        self.assertEqual(
            client.post(self.messages_url, {'content': 'Hello'}, format='json').status_code, 404
        )
        self.assertEqual(client.post(f'{self.url}read/').status_code, 404)

    def test_another_lawyer_cannot_reach_it(self):
        other_user, _ = make_lawyer('other@example.com')
        self.assertEqual(auth(other_user).get(self.url).status_code, 404)

    def test_anonymous_access_is_refused(self):
        self.assertEqual(APIClient().get(self.url).status_code, 401)
        self.assertEqual(APIClient().get(self.messages_url).status_code, 401)

    def test_an_outsider_cannot_list_it(self):
        outsider = make_user('outsider@example.com')
        response = auth(outsider).get(CONVERSATIONS)
        self.assertEqual(response.data['count'], 0)

    def test_an_ordinary_firm_member_cannot_reach_a_firm_conversation(self):
        """Spec §84 — firm matters belong to firm administrators."""
        admin, firm = make_firm()
        associate = make_user('associate@firm.example')
        FirmMember.objects.create(firm=firm, user=associate, role=FirmMemberRole.ASSOCIATE)

        firm_request = make_request(self.client_user, firm=firm)
        firm_request.accept(actor=admin)
        firm_conversation = Conversation.objects.get(firm=firm)

        self.assertEqual(
            auth(associate).get(f'{CONVERSATIONS}{firm_conversation.pk}/').status_code, 404
        )
        self.assertEqual(auth(admin).get(f'{CONVERSATIONS}{firm_conversation.pk}/').status_code, 200)

    def test_a_deactivated_administrator_loses_access(self):
        admin, firm = make_firm()
        firm_request = make_request(self.client_user, firm=firm)
        firm_request.accept(actor=admin)
        firm_conversation = Conversation.objects.get(firm=firm)

        FirmMember.objects.filter(firm=firm, user=admin).update(is_active=False)

        self.assertEqual(
            auth(admin).get(f'{CONVERSATIONS}{firm_conversation.pk}/').status_code, 404
        )


class MessagingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.client_user = make_user('client@example.com')
        self.lawyer_user, self.lawyer = make_lawyer()
        request = make_request(self.client_user, lawyer=self.lawyer)
        request.accept(actor=self.lawyer_user)
        self.conversation = Conversation.objects.get()
        self.messages_url = f'{CONVERSATIONS}{self.conversation.pk}/messages/'

    def test_both_parties_can_send_and_both_see_the_thread(self):
        auth(self.lawyer_user).post(
            self.messages_url, {'content': 'I can take this. Can you call today?'}, format='json'
        )
        auth(self.client_user).post(
            self.messages_url, {'content': 'Yes, after 4pm.'}, format='json'
        )

        thread = auth(self.client_user).get(self.messages_url)
        self.assertEqual(len(thread.data['results']), 3)  # seeded + two
        self.assertEqual(thread.data['results'][-1]['content'], 'Yes, after 4pm.')

    def test_the_thread_reads_oldest_first(self):
        auth(self.lawyer_user).post(self.messages_url, {'content': 'First reply'}, format='json')

        results = auth(self.client_user).get(self.messages_url).data['results']
        self.assertEqual(results[0]['content'], self.conversation.legal_request.description)

    def test_an_empty_message_is_refused(self):
        response = auth(self.client_user).post(
            self.messages_url, {'content': '   '}, format='json'
        )
        self.assertEqual(response.status_code, 400)

    def test_a_sender_cannot_post_as_the_other_party(self):
        auth(self.lawyer_user).post(
            self.messages_url,
            {'content': 'Reply', 'sender': self.client_user.pk, 'is_read': True},
            format='json',
        )
        message = Message.objects.latest('created_at')
        self.assertEqual(message.sender, self.lawyer_user)
        self.assertFalse(message.is_from_client)
        self.assertFalse(message.is_read)

    def test_is_mine_is_answered_per_viewer(self):
        auth(self.lawyer_user).post(self.messages_url, {'content': 'Reply'}, format='json')

        as_lawyer = auth(self.lawyer_user).get(self.messages_url).data['results'][-1]
        as_client = auth(self.client_user).get(self.messages_url).data['results'][-1]
        self.assertTrue(as_lawyer['is_mine'])
        self.assertFalse(as_client['is_mine'])

    def test_sending_updates_the_conversation_recency(self):
        self.conversation.refresh_from_db()
        opened_at = self.conversation.last_message_at

        auth(self.lawyer_user).post(self.messages_url, {'content': 'Reply'}, format='json')

        self.conversation.refresh_from_db()
        self.assertGreater(self.conversation.last_message_at, opened_at)

    def test_the_since_cursor_returns_only_new_messages(self):
        first = auth(self.client_user).get(self.messages_url)
        cursor = first.data['cursor']

        auth(self.lawyer_user).post(self.messages_url, {'content': 'Later reply'}, format='json')

        polled = auth(self.client_user).get(f'{self.messages_url}?since={cursor}')
        self.assertEqual(len(polled.data['results']), 1)
        self.assertEqual(polled.data['results'][0]['content'], 'Later reply')

    def test_an_idle_poll_returns_nothing_and_keeps_the_cursor(self):
        cursor = auth(self.client_user).get(self.messages_url).data['cursor']

        polled = auth(self.client_user).get(f'{self.messages_url}?since={cursor}')
        self.assertEqual(polled.data['results'], [])
        self.assertEqual(polled.data['cursor'], cursor)

    def test_a_malformed_cursor_is_refused(self):
        response = auth(self.client_user).get(f'{self.messages_url}?since=yesterday')
        self.assertEqual(response.status_code, 400)

    def test_a_closed_conversation_takes_no_messages(self):
        Conversation.objects.filter(pk=self.conversation.pk).update(
            status=ConversationStatus.CLOSED
        )
        response = auth(self.client_user).post(
            self.messages_url, {'content': 'Anything?'}, format='json'
        )
        self.assertEqual(response.status_code, 409)

    def test_a_client_sees_the_firm_not_the_individual_who_wrote(self):
        """Spec §79 — the client should not have to learn the firm's structure."""
        admin, firm = make_firm()
        firm_request = make_request(make_user('client2@example.com'), firm=firm)
        firm_request.accept(actor=admin)
        conversation = Conversation.objects.get(firm=firm)
        url = f'{CONVERSATIONS}{conversation.pk}/messages/'

        auth(admin).post(url, {'content': 'We can help.'}, format='json')

        as_client = auth(firm_request.client).get(url).data['results'][-1]
        self.assertEqual(as_client['sender_name'], 'Njoroge & Co')
        self.assertNotIn('admin@firm.example', str(as_client))

    def test_firm_colleagues_see_who_actually_wrote(self):
        admin, firm = make_firm()
        firm_request = make_request(make_user('client2@example.com'), firm=firm)
        firm_request.accept(actor=admin)
        conversation = Conversation.objects.get(firm=firm)
        url = f'{CONVERSATIONS}{conversation.pk}/messages/'

        auth(admin).post(url, {'content': 'We can help.'}, format='json')

        as_colleague = auth(admin).get(url).data['results'][-1]
        self.assertEqual(as_colleague['sender_name'], 'admin@firm.example')

    def test_the_professional_sees_the_clients_stated_name(self):
        results = auth(self.lawyer_user).get(self.messages_url).data['results']
        self.assertEqual(results[0]['sender_name'], 'Peter Otieno')


class ReadStateTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.client_user = make_user('client@example.com')
        self.lawyer_user, self.lawyer = make_lawyer()
        request = make_request(self.client_user, lawyer=self.lawyer)
        request.accept(actor=self.lawyer_user)
        self.conversation = Conversation.objects.get()
        self.messages_url = f'{CONVERSATIONS}{self.conversation.pk}/messages/'
        self.read_url = f'{CONVERSATIONS}{self.conversation.pk}/read/'

    def test_the_opening_message_is_unread_for_the_professional(self):
        response = auth(self.lawyer_user).get(CONVERSATIONS)
        self.assertEqual(response.data['results'][0]['unread_count'], 1)
        self.assertEqual(response.data['total_unread'], 1)

    def test_your_own_messages_are_never_unread_for_you(self):
        response = auth(self.client_user).get(CONVERSATIONS)
        self.assertEqual(response.data['results'][0]['unread_count'], 0)
        self.assertEqual(response.data['total_unread'], 0)

    def test_marking_read_clears_the_count(self):
        response = auth(self.lawyer_user).post(self.read_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['marked_read'], 1)

        listing = auth(self.lawyer_user).get(CONVERSATIONS)
        self.assertEqual(listing.data['results'][0]['unread_count'], 0)

    def test_marking_read_does_not_touch_the_other_sides_count(self):
        auth(self.lawyer_user).post(self.messages_url, {'content': 'Reply'}, format='json')
        auth(self.lawyer_user).post(self.read_url)

        client_view = auth(self.client_user).get(CONVERSATIONS)
        self.assertEqual(client_view.data['results'][0]['unread_count'], 1)

    def test_marking_read_is_idempotent(self):
        auth(self.lawyer_user).post(self.read_url)
        again = auth(self.lawyer_user).post(self.read_url)
        self.assertEqual(again.data['marked_read'], 0)

    def test_two_firm_administrators_share_one_read_state(self):
        """
        Read state is per side, not per person (spec §50). Neither administrator
        should see a colleague's own message sitting in their unread count.
        """
        admin, firm = make_firm()
        second_admin = make_user('second@firm.example')
        FirmMember.objects.create(firm=firm, user=second_admin, role=FirmMemberRole.FIRM_ADMIN)

        firm_request = make_request(make_user('client2@example.com'), firm=firm)
        firm_request.accept(actor=admin)
        conversation = Conversation.objects.get(firm=firm)

        auth(admin).post(
            f'{CONVERSATIONS}{conversation.pk}/messages/', {'content': 'Taking this.'}, format='json'
        )

        # The colleague's message is not "mail waiting" for the second admin.
        self.assertEqual(
            auth(second_admin).get(CONVERSATIONS).data['results'][0]['unread_count'], 1
        )

        auth(admin).post(f'{CONVERSATIONS}{conversation.pk}/read/')
        self.assertEqual(
            auth(second_admin).get(CONVERSATIONS).data['results'][0]['unread_count'], 0
        )

    def test_the_unread_filter_narrows_the_list(self):
        with_unread = auth(self.lawyer_user).get(f'{CONVERSATIONS}?unread=true')
        self.assertEqual(with_unread.data['count'], 1)

        auth(self.lawyer_user).post(self.read_url)
        cleared = auth(self.lawyer_user).get(f'{CONVERSATIONS}?unread=true')
        self.assertEqual(cleared.data['count'], 0)


class ConversationListTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.client_user = make_user('client@example.com')
        self.lawyer_user, self.lawyer = make_lawyer()
        request = make_request(self.client_user, lawyer=self.lawyer)
        request.accept(actor=self.lawyer_user)
        self.conversation = Conversation.objects.get()

    def test_each_side_sees_the_other_as_the_participant(self):
        as_client = auth(self.client_user).get(CONVERSATIONS).data['results'][0]
        as_lawyer = auth(self.lawyer_user).get(CONVERSATIONS).data['results'][0]

        self.assertEqual(as_client['participant']['name'], 'Asha Njeri')
        self.assertEqual(as_client['participant']['type'], 'lawyer')
        self.assertEqual(as_lawyer['participant']['name'], 'Peter Otieno')
        self.assertEqual(as_lawyer['participant']['type'], 'client')

    def test_the_row_carries_the_matter_it_is_about(self):
        row = auth(self.lawyer_user).get(CONVERSATIONS).data['results'][0]
        self.assertEqual(row['subject'], 'Arrested at a roadblock')
        self.assertEqual(row['practice_area'], 'Criminal Law')
        self.assertEqual(row['legal_request_id'], self.conversation.legal_request_id)

    def test_the_row_previews_the_latest_message(self):
        auth(self.lawyer_user).post(
            f'{CONVERSATIONS}{self.conversation.pk}/messages/',
            {'content': 'I can take this on.'}, format='json',
        )
        row = auth(self.client_user).get(CONVERSATIONS).data['results'][0]
        self.assertEqual(row['last_message']['preview'], 'I can take this on.')
        self.assertFalse(row['last_message']['is_mine'])

    def test_the_most_recent_conversation_comes_first(self):
        other_user, other_lawyer = make_lawyer('other@example.com')
        second = make_request(self.client_user, lawyer=other_lawyer)
        second.accept(actor=other_user)

        results = auth(self.client_user).get(CONVERSATIONS).data['results']
        self.assertEqual(results[0]['participant']['name'], 'Asha Njeri')
        self.assertEqual(len(results), 2)

    def test_one_user_can_be_a_client_here_and_a_professional_there(self):
        """A lawyer who also needs legal help sees both threads, framed correctly."""
        other_user, other_lawyer = make_lawyer('other@example.com')
        own_matter = make_request(self.lawyer_user, lawyer=other_lawyer)
        own_matter.accept(actor=other_user)

        results = auth(self.lawyer_user).get(CONVERSATIONS).data['results']
        self.assertEqual(len(results), 2)
        self.assertEqual(
            {row['participant']['type'] for row in results}, {'client', 'lawyer'}
        )


@override_settings(PRIVATE_MEDIA_ROOT=tempfile.mkdtemp())
class AttachmentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    @classmethod
    def tearDownClass(cls):
        from django.conf import settings

        shutil.rmtree(settings.PRIVATE_MEDIA_ROOT, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.client_user = make_user('client@example.com')
        self.lawyer_user, self.lawyer = make_lawyer()
        request = make_request(self.client_user, lawyer=self.lawyer)
        request.accept(actor=self.lawyer_user)
        self.conversation = Conversation.objects.get()
        self.messages_url = f'{CONVERSATIONS}{self.conversation.pk}/messages/'

    def _upload(self, name='charge-sheet.pdf', content=b'%PDF-1.4 evidence'):
        return auth(self.client_user).post(
            self.messages_url,
            {'content': '', 'attachment': SimpleUploadedFile(name, content, content_type='application/pdf')},
            format='multipart',
        )

    def test_a_client_can_attach_a_document_with_no_text(self):
        response = self._upload()

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['attachment_filename'], 'charge-sheet.pdf')
        self.assertIsNotNone(response.data['attachment_url'])

    def test_the_attachment_reports_its_size(self):
        # The chip in the thread says how big the file is before anyone
        # downloads it, so the serializer has to carry the byte count (X14).
        response = self._upload()

        self.assertEqual(
            response.data['attachment_size'], len(b'%PDF-1.4 evidence')
        )

    def test_a_message_without_an_attachment_has_no_size(self):
        response = auth(self.client_user).post(
            self.messages_url, {'content': 'No file here'}, format='multipart'
        )

        self.assertIsNone(response.data['attachment_size'])

    def test_the_attachment_has_no_public_url(self):
        """Private storage refuses to produce one — that is the whole point."""
        self._upload()
        message = Message.objects.latest('created_at')
        with self.assertRaises(ValueError):
            message.attachment.url

    def test_a_participant_can_download_it(self):
        url = self._upload().data['attachment_url']

        response = auth(self.lawyer_user).get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b''.join(response.streaming_content), b'%PDF-1.4 evidence')
        self.assertEqual(response['Cache-Control'], 'private, no-store')

    def test_an_outsider_cannot_download_it(self):
        url = self._upload().data['attachment_url']
        outsider = make_user('outsider@example.com')

        self.assertEqual(auth(outsider).get(url).status_code, 404)
        self.assertEqual(APIClient().get(url).status_code, 401)

    def test_executables_are_refused(self):
        response = auth(self.client_user).post(
            self.messages_url,
            {'content': '', 'attachment': SimpleUploadedFile('payload.exe', b'MZ', content_type='application/octet-stream')},
            format='multipart',
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Message.objects.filter(attachment_filename='payload.exe').count(), 0)

    def test_oversized_attachments_are_refused(self):
        response = auth(self.client_user).post(
            self.messages_url,
            {
                'content': '',
                'attachment': SimpleUploadedFile('huge.pdf', b'x' * (11 * 1024 * 1024), content_type='application/pdf'),
            },
            format='multipart',
        )
        self.assertEqual(response.status_code, 400)


class RequestConversationLinkTests(TestCase):
    """The two phases have to agree about what an acceptance means."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_marketplace_taxonomy', verbosity=0)

    def setUp(self):
        self.client_user = make_user('client@example.com')
        self.lawyer_user, self.lawyer = make_lawyer()

    def test_a_cancelled_request_never_gets_a_conversation(self):
        request = make_request(self.client_user, lawyer=self.lawyer)
        auth(self.client_user).post(f'/api/marketplace/requests/{request.pk}/cancel/')
        response = auth(self.lawyer_user).post(f'/api/marketplace/requests/{request.pk}/accept/')

        self.assertEqual(response.status_code, 409)
        self.assertEqual(Conversation.objects.count(), 0)

    def test_deleting_the_request_takes_the_conversation_with_it(self):
        request = make_request(self.client_user, lawyer=self.lawyer)
        request.accept(actor=self.lawyer_user)

        request.delete()
        self.assertEqual(Conversation.objects.count(), 0)
        self.assertEqual(Message.objects.count(), 0)

    def test_the_accepted_status_and_the_conversation_arrive_together(self):
        request = make_request(self.client_user, lawyer=self.lawyer)
        request.accept(actor=self.lawyer_user)

        request.refresh_from_db()
        self.assertEqual(request.status, RequestStatus.ACCEPTED)
        self.assertTrue(Conversation.objects.filter(legal_request=request).exists())
