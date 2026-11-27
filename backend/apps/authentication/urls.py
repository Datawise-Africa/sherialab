from django.urls import path

from . import views

urlpatterns = [
    path('register/', views.RegisterViewSet.as_view({'post': 'create'}), name='register'),
    path('login/', views.CustomTokenObtainPairView.as_view(), name='login'),
    path('refresh-token/', views.RefreshTokenViewSet.as_view({'post': 'create'}), name='refresh_token'),
    path('change-password/', views.ChangePasswordView.as_view(), name='change_password'),
    path('change-email/', views.ChangeEmailView.as_view(), name='change_email'),
    path('profile/', views.UserProfileView.as_view(), name='profile'),
    path('forgot-password/', views.ForgotPasswordView.as_view(), name='forgot_password'),
    path('reset-password/', views.ResetPasswordView.as_view(), name='reset_password'),
    path('verify-email/', views.VerifyEmailView.as_view(), name='verify_email'),
    path('resend-verification/', views.ResendVerificationView.as_view(), name='resend_verification'),
]