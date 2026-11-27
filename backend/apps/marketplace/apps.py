from django.apps import AppConfig


class MarketplaceConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.marketplace'
    label = 'marketplace'
    verbose_name = 'Legal Marketplace'

    def ready(self):
        # Registers the account-type promotion receivers.
        from . import signals  # noqa: F401
