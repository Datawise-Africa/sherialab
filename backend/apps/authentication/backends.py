from django.contrib.auth.hashers import check_password
from django.contrib.auth import get_user_model
from django.db.models import Q

User = get_user_model()

class EmailAuthenticationBackend(object):
    """
    Custom authentication backend to authenticate users using their email and password.
    """

    @staticmethod
    def authenticate(username, password):
        try:
            user = User.objects.get(
                Q(email=username)
            )
        except User.DoesNotExist:
            return None

        if user.is_active and check_password(password, user.password):
            return user
        
        return None
    
    @staticmethod
    def get_user(user_id):
        try:
            return User.objects.get(pk=user_id)
        except User.DoesNotExist:
            return None