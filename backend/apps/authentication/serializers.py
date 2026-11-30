from rest_framework import serializers
from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError as DjangoValidationError

from rest_framework.exceptions import AuthenticationFailed

import uuid

from .backends import EmailAuthenticationBackend as EAuth
from .models import UserProfile

User = get_user_model()

class UserProfileSerializer(serializers.ModelSerializer):

    class Meta:
        model = UserProfile
        fields = ['first_name', 'last_name', 'updated_at']
        read_only_fields = ['updated_at']

class UpdateUserSerializer(serializers.ModelSerializer):
    profile = UserProfileSerializer()

    class Meta:
        model = User
        fields = ['id', 'email', 'profile']
        read_only_fields = ['id', 'email']

    def update(self, instance, validated_data):
        profile_data = validated_data.pop('profile', {})
        
        for attr, value in validated_data.items():
            setattr(instance, attr,value)
        instance.save()

        profile = getattr(instance, 'profile', None)
        if profile and profile_data:
            for attr, value in profile_data.items():
                setattr(profile, attr, value)
            profile.save()

        return instance
    
class UserSerializer(serializers.ModelSerializer):
    profile = UserProfileSerializer(read_only=True)

    class Meta:
        model = User
        fields = ['id', 'email', 'account_type', 'is_verified', 'date_joined', 'last_login', 'profile']
        read_only_fields = ['account_type']

class SimpleUserSerializer(serializers.ModelSerializer):
    profile = UserProfileSerializer(read_only=True)

    class Meta:
        model = User
        fields = ['id', 'email', 'account_type', 'profile']
        read_only_fields = ['id', 'email', 'account_type']

class RegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(
        max_length=68, min_length=6, write_only=True)
    profile = UserProfileSerializer(required=False)

    class Meta:
        model = User
        fields = ['email', 'password', 'profile']

    def create(self, validated_data):
        profile_data = validated_data.pop('profile', None)
        password = validated_data.pop('password')

        user = User.objects.create_user(password=password, **validated_data)

        if profile_data:
            profile, _ = UserProfile.objects.get_or_create(user=user)
            for attr, value in profile_data.items():
                setattr(profile, attr, value)
            profile.save()

        return user
    
class RefreshTokenSerializer(serializers.Serializer):
    """
    Accepts the token as `refresh` (SimpleJWT's name, which the frontend BFF
    sends) or the legacy `refresh_token`. Accepting only the legacy name made
    every BFF refresh fail, logging users out when their access token expired.
    """

    refresh = serializers.CharField(max_length=1000, required=False)
    refresh_token = serializers.CharField(max_length=1000, required=False)

    def validate(self, attrs):
        token = attrs.get('refresh') or attrs.get('refresh_token')
        if not token:
            raise serializers.ValidationError({'refresh': 'This field is required.'})
        return {'refresh': token}

class PasswordResetSerializer(serializers.Serializer):
    email = serializers.EmailField()

    class Meta:
        fields = ['email']

class SetNewPasswordSerializer(serializers.Serializer):
    otp_code = serializers.CharField(min_length=4, max_length=6, write_only=True)
    new_password = serializers.CharField(min_length=6, max_length=68, write_only=True)

    class Meta:
        fields = ['otp_code', 'new_password']


class EmailOnlySerializer(serializers.Serializer):
    """Used by endpoints that only need an email (e.g. resend verification)."""
    email = serializers.EmailField()


class VerifyEmailSerializer(serializers.Serializer):
    email = serializers.EmailField()
    otp_code = serializers.CharField(min_length=4, max_length=6, write_only=True)

class ChangeEmailSerializer(serializers.Serializer):
    """Serializer for changing user email"""
    new_email = serializers.EmailField(required=True)
    password = serializers.CharField(max_length=68, required=True, write_only=True)
    
    def validate_new_email(self, value):
        """Ensure new email is not already in use"""
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("This email is already registered.")
        return value

class ChangePasswordSerializer(serializers.Serializer):
    """Serializer for changing user password"""
    old_password = serializers.CharField(max_length=68, required=True, write_only=True)
    new_password = serializers.CharField(max_length=68, required=True, write_only=True, min_length=6)
    confirm_password = serializers.CharField(max_length=68, required=True, write_only=True)

    def validate_new_password(self, value):
        request = self.context.get('request')
        user = getattr(request, 'user', None)
        try:
            password_validation.validate_password(value, user=user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(list(exc.messages)) from exc
        return value
    
    def validate(self, data):
        if data['new_password'] != data['confirm_password']:
            raise serializers.ValidationError({"confirm_password": "Passwords do not match."})
        return data

class ChangePasswordConfirmedSerializer(serializers.Serializer):
    """Serializer for validating old password before change"""
    old_password = serializers.CharField(max_length=68, required=True)
    new_password = serializers.CharField(max_length=68, required=True, min_length=6)

class UserProfileUpdateSerializer(serializers.ModelSerializer):
    """Serializer for updating user profile"""
    profile = UserProfileSerializer(required=False)

    # `account_type` is read-only on purpose: the marketplace promotes it when a
    # professional profile is created, the account holder never picks it. It is
    # exposed because the client needs it to decide which dashboard to send a
    # signed-in user to and which menu entries they get.
    #
    # `is_superuser` and `is_verified` are here for the same reason. The client
    # persists them at login and gates the admin entry on them, so leaving them
    # out of this response meant a session that lost them locally could never
    # recover — this endpoint is the only thing it re-reads while signed in.
    class Meta:
        model = User
        fields = [
            'id', 'email', 'account_type', 'is_superuser', 'is_verified', 'profile',
        ]
        read_only_fields = [
            'id', 'email', 'account_type', 'is_superuser', 'is_verified',
        ]
    
    def update(self, instance, validated_data):
        profile_data = validated_data.pop('profile', {})
        
        # Update profile if provided
        if profile_data:
            profile, _ = UserProfile.objects.get_or_create(user=instance)
            for attr, value in profile_data.items():
                setattr(profile, attr, value)
            profile.save()
        
        return instance