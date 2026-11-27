from django.db import models
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from shortuuid.django_fields import ShortUUIDField

class UserManager(BaseUserManager):

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError('User must have an email address')

        user = self.model(
            email=self.normalize_email(email),
            **extra_fields
        )

        user.set_password(password)
        user.save(using=self._db)
        return user
    
    def create_user(self, email=None, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', False)
        extra_fields.setdefault('is_superuser', False)
        return self._create_user(email, password, **extra_fields)


    def create_superuser(self, email, password, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('is_verified', True)

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True')
        
        return self._create_user(email, password, **extra_fields)
    
class AccountType(models.TextChoices):
    """
    What a user joined the platform as.

    Drives marketplace permissions. Everyone starts as CLIENT; the value is
    promoted when a professional profile is created. It is deliberately a plain
    field rather than a lookup through the profile tables so permission checks
    stay a single column read.

    Note this is unrelated to `User.is_verified`, which means "email confirmed".
    Marketplace professional verification lives on the profile models.
    """

    CLIENT = 'client', 'Client'
    LAWYER = 'lawyer', 'Individual Lawyer'
    FIRM_ADMIN = 'firm_admin', 'Law Firm Administrator'


class User(AbstractBaseUser, PermissionsMixin):
    id = ShortUUIDField(primary_key=True, length=12, editable=False)
    email = models.EmailField(unique=True, max_length=255)
    account_type = models.CharField(
        max_length=20,
        choices=AccountType.choices,
        default=AccountType.CLIENT,
        db_index=True,
        help_text="Marketplace account type. Unrelated to is_verified (email).",
    )
    is_staff = models.BooleanField(default=False)
    is_superuser = models.BooleanField(default=False)
    is_verified = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    otp_code = models.CharField(max_length=6, blank=True, null=True)
    otp_expiry = models.DateTimeField(blank=True, null=True)
    date_joined = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_login = models.DateTimeField(null=True, blank=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    class Meta:
        db_table = "users"
        verbose_name_plural = "Users"

    def save(self, *args, **kwargs):
        # Email is USERNAME_FIELD and lookups are exact — stray whitespace or
        # domain case makes an account unreachable at login.
        if self.email:
            self.email = self.__class__.objects.normalize_email(self.email.strip())
        super().save(*args, **kwargs)

    def __str__(self):
        return self.email
    
    @property
    def get_full_name(self):
        profile = getattr(self, 'profile', None)
        if profile:
            first_name = profile.first_name or ''
            last_name = profile.last_name or ''
            full_name = f"{first_name} {last_name}".strip()
            return full_name if full_name else self.email
        return self.email
    
class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    first_name = models.CharField(max_length=100, blank=True, null=True)
    last_name = models.CharField(max_length=100, blank=True, null=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'user_profiles'
        verbose_name_plural = "User Profiles"

    def __str__(self):
        name = f"{self.first_name or ''} {self.last_name or ''}".strip()
        return name or f"Profile for {self.user.email}"