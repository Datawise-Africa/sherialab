from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.translation import gettext_lazy as _
from .models import User, UserProfile

class UserProfileInline(admin.StackedInline):
    """
    Inline admin descriptor for UserProfile model.
    """
    model = UserProfile
    can_delete = False
    verbose_name_plural = 'Profile'
    fk_name = 'user'
    extra = 0
    fields = ['first_name', 'last_name', 'updated_at']
    readonly_fields = ['updated_at']

@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """
    Custom admin for User model with inline profile view.
    """
    inlines = (UserProfileInline,)

    list_display = ['email', 'account_type', 'is_staff', 'is_superuser', 'is_verified', 'date_joined', 'last_login']
    list_filter = ['account_type', 'is_staff', 'is_superuser', 'is_verified', 'date_joined']
    search_fields = ['email']
    ordering = ['-date_joined']

    fieldsets = (
        (None, {'fields': ('email', 'password', 'account_type')}),
        (_('Permissions and Roles'), {'fields': ('is_staff', 'is_superuser', 'is_verified', 'groups', 'user_permissions')}),
        (_('Important dates'), {'fields': ('last_login', 'date_joined', 'updated_at')}),
    )

    readonly_fields = ('date_joined', 'updated_at', 'last_login')

    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'password1', 'password2', 'is_staff', 'is_superuser', 'is_verified')
        })
    )

    def get_inline_instances(self, request, obj=None):
        """Only show profile inline if user exists (editing)"""
        if not obj:
            return  []
        return super().get_inline_instances(request, obj)

    def save_model(self, request, obj, form, change):
        """
        Ensure profile is created if not existing.
        """
        super().save_model(request, obj, form, change)
        if not hasattr(obj, 'profile'):
            UserProfile.objects.created(user=obj)

@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    """Userprofile stand alone view"""
    list_display = ['user', 'first_name', 'last_name']
    search_fields = ['first_name', 'last_name', 'user__email']
    list_filter = ['updated_at']
    ordering = ['-updated_at']
    readonly_fields = ['updated_at']