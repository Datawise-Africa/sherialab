"""
Join applications: the public form, the admin queue, and account activation.

The create endpoint is the only unauthenticated write in the marketplace. That
is deliberate — the whole point of this flow is that a professional applies
before they have an account — and it is safe because nothing an applicant
submits is published until an administrator approves it.
"""

from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Q
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode
from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.authentication.models import User
from apps.authentication.sessions import issue_session
from apps.chatbot.throttling import ClientIPScopedRateThrottle

from ..models import ApplicantType, ApplicationStatus, MarketplaceApplication
from ..onboarding import (
    ApplicationError,
    approve_application,
    reject_application,
    send_application_received,
    send_application_to_reviewers,
)
from ..permissions import IsMarketplaceAdmin
from ..serializers import (
    ApplicationCreateSerializer,
    ApplicationDecisionSerializer,
    ApplicationDetailSerializer,
    ApplicationQueueSerializer,
    ApplicationStatusSerializer,
)


class ApplicationCreateView(APIView):
    """
    POST /api/marketplace/applications/

    Open to anyone. Returns the application id so the applicant has a
    reference, and nothing else — the response must not become a way to
    enumerate who has applied.
    """

    permission_classes = [AllowAny]
    # Anyone can post here, it creates a row in a human review queue and sends
    # two emails, so it is rate limited per client. Per *client* specifically:
    # DRF's own scoped throttle would key every browser on the `/bff/*` proxy's
    # address and make this five submissions an hour for the whole site.
    throttle_classes = [ClientIPScopedRateThrottle]
    throttle_scope = 'application_submit'

    @transaction.atomic
    def post(self, request):
        serializer = ApplicationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        application = serializer.save()

        send_application_received(application)
        # The reviewers are told at the same moment, with the full list of
        # numbers to check on LSK — see `_verification_sheet`.
        send_application_to_reviewers(application)

        return Response(
            ApplicationStatusSerializer(application).data,
            status=status.HTTP_201_CREATED,
        )


class ApplicationStatusView(APIView):
    """
    GET /api/marketplace/applications/<application_id>/

    Lets an applicant check progress with the reference from their email. The
    id is a 12-character short uuid, so it is not guessable, and the serializer
    withholds the internal review notes.
    """

    permission_classes = [AllowAny]

    def get(self, request, application_id):
        application = MarketplaceApplication.objects.filter(pk=application_id).first()
        if application is None:
            raise NotFound("Application not found.")
        return Response(ApplicationStatusSerializer(application).data)


class ApplicationQueueView(ListAPIView):
    """
    GET /api/marketplace/admin/applications/

    Defaults to what still needs a human, oldest first, for the same reason as
    the profile moderation queue: newest-first starves the earliest applicant.
    """

    permission_classes = [IsAuthenticated, IsMarketplaceAdmin]
    serializer_class = ApplicationQueueSerializer

    def get_queryset(self):
        queryset = MarketplaceApplication.objects.prefetch_related('roster')

        requested = self.request.query_params.getlist('status')
        valid = [s for s in requested if s in ApplicationStatus.values]
        queryset = queryset.filter(status__in=valid or ApplicationStatus.open_values())

        applicant_type = self.request.query_params.get('type')
        if applicant_type in ApplicantType.values:
            queryset = queryset.filter(applicant_type=applicant_type)

        search = self.request.query_params.get('search')
        if search:
            queryset = queryset.filter(
                Q(first_name__icontains=search)
                | Q(last_name__icontains=search)
                | Q(firm_name__icontains=search)
                | Q(contact_email__icontains=search)
                | Q(practising_number__icontains=search)
                | Q(kra_pin__icontains=search)
            )

        return queryset.order_by('submitted_at')


class ApplicationDetailView(APIView):
    """
    GET  /api/marketplace/admin/applications/<application_id>/ — full submission.
    POST — approve or reject.

    Approval runs in one transaction: account, profile, roster and the stamped
    application either all land or none do.
    """

    permission_classes = [IsAuthenticated, IsMarketplaceAdmin]

    def get_object(self, application_id):
        application = (
            MarketplaceApplication.objects
            .prefetch_related('roster__practice_areas', 'practice_areas')
            .filter(pk=application_id)
            .first()
        )
        if application is None:
            raise NotFound("Application not found.")
        return application

    def get(self, request, application_id):
        application = self.get_object(application_id)
        return Response(ApplicationDetailSerializer(application).data)

    @transaction.atomic
    def post(self, request, application_id):
        application = self.get_object(application_id)

        decision = ApplicationDecisionSerializer(data=request.data)
        decision.is_valid(raise_exception=True)
        notes = decision.validated_data['notes']

        try:
            if decision.validated_data['action'] == 'approve':
                approve_application(application, actor=request.user, notes=notes)
            else:
                reject_application(application, actor=request.user, notes=notes)
        except ApplicationError as exc:
            # A stale queue or a taken email — the administrator can act on
            # this, so it is a 400 with the reason, not a 500.
            raise ValidationError({'detail': str(exc)}) from exc

        application.refresh_from_db()
        return Response(ApplicationDetailSerializer(application).data)


class ApplicationActivateView(APIView):
    """
    POST /api/marketplace/applications/activate/

    Completes onboarding: the approved professional sets their own password
    using the single-use link from the approval email.

    Deliberately gives the same generic error for an unknown uid, a bad token
    and an expired one — distinguishing them would turn this into an oracle for
    which accounts exist.
    """

    permission_classes = [AllowAny]

    INVALID = "This link is no longer valid. Ask an administrator to resend it."

    def post(self, request):
        uidb64 = request.data.get('uid') or ''
        token = request.data.get('token') or ''
        password = request.data.get('password') or ''

        if not password:
            raise ValidationError({'password': "Choose a password."})

        user = self._user_from_uid(uidb64)
        if user is None or not default_token_generator.check_token(user, token):
            raise ValidationError({'detail': self.INVALID})

        try:
            validate_password(password, user)
        except DjangoValidationError as exc:
            raise ValidationError({'password': list(exc.messages)}) from exc

        user.set_password(password)
        user.is_verified = True
        user.save(update_fields=['password', 'is_verified', 'updated_at'])

        # The activation link is single-use and signed; following it is proof
        # enough to sign them in, rather than handing them to a login form with
        # the password they typed two seconds ago.
        return Response({
            'detail': 'Password set.',
            'email': user.email,
            **issue_session(user),
        })

    def _user_from_uid(self, uidb64):
        try:
            uid = force_str(urlsafe_base64_decode(uidb64))
        except (TypeError, ValueError, OverflowError):
            return None
        return User.objects.filter(pk=uid).first()
