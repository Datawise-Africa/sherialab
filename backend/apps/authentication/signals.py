from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import User, UserProfile

@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    """
    Automatically create a UserProfile when a new user is created.
    Only populate profile fields if they are provided in instance creation.
    """
    if not created:
        return
    
    UserProfile.objects.get_or_create(user=instance)