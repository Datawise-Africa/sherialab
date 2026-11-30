from rest_framework.viewsets import ModelViewSet
from rest_framework.response import Response
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView, TokenObtainPairView
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from django.utils import timezone
import logging

from .models import User, UserProfile
from .emails import send_password_reset_otp, send_verification_otp

from .sessions import issue_session, user_payload
from .serializers import (RegistrationSerializer, RefreshTokenSerializer,
                          ChangePasswordSerializer, PasswordResetSerializer,
                          SetNewPasswordSerializer, SimpleUserSerializer,
                          ChangeEmailSerializer, ChangePasswordConfirmedSerializer,
                          UserProfileUpdateSerializer, EmailOnlySerializer,
                          VerifyEmailSerializer)

logger = logging.getLogger(__name__)

class RegisterViewSet(ModelViewSet):
    http_method_names = ['post']

    serializer_class = RegistrationSerializer
    queryset = User.objects.none()

    def create(self, request):
        serializer = self.serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()

        try:
            send_verification_otp(user)
        except Exception:
            # User row exists; surface a clear error so the frontend can offer "resend".
            return Response(
                {
                    'detail': 'Account created, but we could not send the verification email. '
                              'Please use the resend option.',
                    'email': user.email,
                    'requires_verification': True,
                },
                status=status.HTTP_201_CREATED,
            )

        return Response(
            {
                'detail': 'Account created. Check your email for a verification code.',
                'email': user.email,
                'requires_verification': True,
            },
            status=status.HTTP_201_CREATED,
        )

class CustomTokenObtainPairView(TokenObtainPairView):
    serializer_class = TokenObtainPairSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)

        try:
            serializer.is_valid(raise_exception=True)
        except Exception:
            return Response({'detail': 'Invalid credentials'}, status=status.HTTP_400_BAD_REQUEST)

        user = serializer.user

        # Block login until email is verified.
        if not user.is_verified:
            return Response(
                {
                    'detail': 'Please verify your email before logging in. '
                              'We sent a code when you registered.',
                    'code': 'email_not_verified',
                    'email': user.email,
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        tokens = serializer.validated_data

        user.last_login = timezone.now()
        user.save(update_fields=['last_login'])

        # One shape for every flow that hands back a session — login included,
        # which used to build its own and drift from the others.
        tokens['user'] = user_payload(user)
        return Response(tokens, status=status.HTTP_200_OK)
    
class RefreshTokenViewSet(ModelViewSet):

    http_method_names = ['post']
    serializer_class = RefreshTokenSerializer

    def create(self, request, format=None):
        serializer = self.serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            refresh_token = serializer.validated_data['refresh']
            token = RefreshToken(refresh_token)
            access_token = str(token.access_token)

            # `access`/`refresh` are what the frontend BFF reads; the
            # `*_token` keys are kept for existing clients.
            return Response({
                'access': access_token,
                'refresh': refresh_token,
                'access_token': access_token,
                'refresh_token': refresh_token,
            }, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({'error': 'Invalid refresh token'}, status=status.HTTP_400_BAD_REQUEST)


class ChangePasswordView(APIView):
    """
    Change user password endpoint.
    Authenticated users only.
    
    POST /api/auth/change-password/
    {
        "old_password": "currentpassword",
        "new_password": "newpassword123",
        "confirm_password": "newpassword123"
    }
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(
            data=request.data,
            context={'request': request},
        )
        serializer.is_valid(raise_exception=True)
        
        user = request.user
        old_password = serializer.validated_data['old_password']
        new_password = serializer.validated_data['new_password']
        
        # Verify old password
        if not user.check_password(old_password):
            return Response(
                {'error': 'Old password is incorrect'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Ensure new password is different
        if user.check_password(new_password):
            return Response(
                {'error': 'New password must be different from the old password'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Set new password
        user.set_password(new_password)
        user.save()
        
        return Response(
            {'detail': 'Password changed successfully'},
            status=status.HTTP_200_OK
        )


class ChangeEmailView(APIView):
    """
    Change user email address.
    Authenticated users only.
    
    POST /api/auth/change-email/
    {
        "new_email": "newemail@example.com",
        "password": "userpassword"
    }
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangeEmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        user = request.user
        password = serializer.validated_data['password']
        new_email = serializer.validated_data['new_email']
        
        # Verify password
        if not user.check_password(password):
            return Response(
                {'error': 'Password is incorrect'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Check if new email already exists
        if User.objects.filter(email=new_email).exclude(id=user.id).exists():
            return Response(
                {'error': 'Email already in use'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Update email
        user.email = new_email
        user.save()
        
        return Response(
            {'detail': 'Email changed successfully', 'email': new_email},
            status=status.HTTP_200_OK
        )


class UserProfileView(APIView):
    """
    Get/Update user profile and basic information.
    Authenticated users only.
    
    GET /api/auth/profile/
    Returns user profile data
    
    PUT /api/auth/profile/
    {
        "profile": {
            "first_name": "John",
            "last_name": "Doe"
        }
    }
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        """Get user profile and details"""
        serializer = UserProfileUpdateSerializer(request.user)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def put(self, request):
        """Update user profile"""
        serializer = UserProfileUpdateSerializer(
            request.user,
            data=request.data,
            partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        
        return Response(
            {'detail': 'Profile updated successfully', 'data': serializer.data},
            status=status.HTTP_200_OK
        )

    def patch(self, request):
        """Partial update of user profile"""
        serializer = UserProfileUpdateSerializer(
            request.user,
            data=request.data,
            partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        
        return Response(
            {'detail': 'Profile updated successfully', 'data': serializer.data},
            status=status.HTTP_200_OK
        )


_GENERIC_OTP_SENT = 'If an account exists with this email, a code has been sent.'


class ForgotPasswordView(APIView):
    """
    Request password reset via email (OTP).
    Anonymous users can request password reset.

    POST /api/auth/forgot-password/
    { "email": "user@example.com" }

    Always returns 200 with a generic message — does not reveal whether the
    email is registered.
    """
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = PasswordResetSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data['email']

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return Response(
                {'detail': _GENERIC_OTP_SENT, 'email': email},
                status=status.HTTP_200_OK,
            )

        try:
            send_password_reset_otp(user)
        except Exception:
            # OTP was persisted; email failed. Don't leak this to the client either.
            logger.exception('Password reset email failed for %s', email)

        return Response(
            {'detail': _GENERIC_OTP_SENT, 'email': email},
            status=status.HTTP_200_OK,
        )


class ResetPasswordView(APIView):
    """
    Reset password using OTP.
    Anonymous users can reset their password.

    POST /api/auth/reset-password/
    {
        "email": "user@example.com",
        "otp_code": "123456",
        "new_password": "newpassword123"
    }
    """
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = SetNewPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = request.data.get('email')
        otp_code = serializer.validated_data['otp_code']
        new_password = serializer.validated_data['new_password']

        # Generic error to avoid email enumeration.
        invalid_response = Response(
            {'error': 'Invalid or expired code'},
            status=status.HTTP_400_BAD_REQUEST,
        )

        if not email:
            return invalid_response

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return invalid_response

        if not user.otp_code or user.otp_code != otp_code:
            return invalid_response

        if user.otp_expiry and timezone.now() > user.otp_expiry:
            return invalid_response

        user.set_password(new_password)
        user.otp_code = None
        user.otp_expiry = None
        user.save()

        # Same reasoning as verify-email: the OTP proved the mailbox, and they
        # chose this password one field ago.
        return Response(
            {
                'detail': 'Password reset successfully',
                **issue_session(user),
            },
            status=status.HTTP_200_OK,
        )


class VerifyEmailView(APIView):
    """
    Verify a newly registered email using the OTP sent at registration.

    POST /api/auth/verify-email/
    { "email": "user@example.com", "otp_code": "123456" }
    """
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = VerifyEmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data['email']
        otp_code = serializer.validated_data['otp_code']

        invalid_response = Response(
            {'error': 'Invalid or expired code'},
            status=status.HTTP_400_BAD_REQUEST,
        )

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return invalid_response

        if user.is_verified:
            return Response(
                {'detail': 'Email already verified. You can log in.'},
                status=status.HTTP_200_OK,
            )

        if not user.otp_code or user.otp_code != otp_code:
            return invalid_response

        if user.otp_expiry and timezone.now() > user.otp_expiry:
            return invalid_response

        user.is_verified = True
        user.otp_code = None
        user.otp_expiry = None
        user.save(update_fields=['is_verified', 'otp_code', 'otp_expiry'])

        # The code that just matched came from an email only this account can
        # read — the same proof login asks for. Sending them to a login form
        # to retype a password they entered a minute ago buys nothing.
        return Response(
            {
                'detail': 'Email verified successfully.',
                **issue_session(user),
            },
            status=status.HTTP_200_OK,
        )


class ResendVerificationView(APIView):
    """
    Resend the email-verification OTP.

    POST /api/auth/resend-verification/
    { "email": "user@example.com" }

    Always returns 200 with a generic message — does not reveal whether the
    email is registered or already verified.
    """
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = EmailOnlySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data['email']

        generic = Response(
            {'detail': 'If an unverified account exists, a new code has been sent.',
             'email': email},
            status=status.HTTP_200_OK,
        )

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return generic

        if user.is_verified:
            return generic

        try:
            send_verification_otp(user)
        except Exception:
            logger.exception('Resend verification email failed for %s', email)

        return generic