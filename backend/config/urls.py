from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from . import health

from drf_yasg import openapi
from drf_yasg.views import get_schema_view
from rest_framework import permissions

schema_view = get_schema_view(
    openapi.Info(
        title="Datawise LLM",
        default_version='v1',
        description="LLM API for Datawise Africa",
        contact=openapi.Contact(email="brianodhiambo530@gmail.com"),
    ),
    public=True,
    permission_classes=[permissions.AllowAny],
)

urlpatterns = [
    path('health/live/', health.live, name='health_live'),
    path('health/ready/', health.ready, name='health_ready'),
    path('admin/', admin.site.urls),
    path('auth/', include('apps.authentication.urls')),
    path('api/chatbot/', include('apps.chatbot.urls')),
    path('api/marketplace/', include('apps.marketplace.urls')),
    path('api/admin/', include(('apps.admin.urls', 'admin_analytics'), namespace='admin_analytics')),
    path('', schema_view.with_ui('swagger', cache_timeout=0), name='schema-swagger-ui'),
    path('redoc/', schema_view.with_ui('redoc', cache_timeout=0), name='schema-redoc'),
]

if settings.DEBUG and 'debug_toolbar' in settings.INSTALLED_APPS:
    import debug_toolbar

    urlpatterns += [path('__debug__/', include(debug_toolbar.urls))]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)

admin.site.site_header = "Datawise LLM Administration"
admin.site.site_title = "Datawise LLM Admin"