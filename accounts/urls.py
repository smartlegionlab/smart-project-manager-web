from django.urls import path

from accounts.views import auth, profile, two_factor

app_name = 'accounts'

urlpatterns = [
    path('login/', auth.login_view, name='login'),
    path('logout/', auth.logout_view, name='logout'),
    path('register/', auth.register_view, name='register'),
    path('verify/resend/', auth.resend_verification_view, name='resend_verification'),
    path('verify/<str:token>/', auth.verify_email_view, name='verify_email'),
    path('password/forgot/', auth.password_forgot_view, name='password_forgot'),
    path('password/reset/<str:token>/', auth.password_reset_view, name='password_reset'),

    path('profile/', profile.profile_detail_view, name='profile'),
    path('profile/update/', profile.profile_update_view, name='profile_update'),
    path('profile/password/', profile.password_change_view, name='password_change'),
    path('profile/delete/', profile.account_delete_view, name='account_delete'),

    path('2fa/setup/', two_factor.two_factor_setup_view, name='two_factor_setup'),
    path('2fa/backup-codes/', two_factor.two_factor_backup_codes_view, name='two_factor_backup_codes'),
    path('2fa/manage/', two_factor.two_factor_manage_view, name='two_factor_manage'),
    path('2fa/disable/', two_factor.two_factor_disable_view, name='two_factor_disable'),
    path('2fa/verify/', two_factor.two_factor_verify_view, name='two_factor_verify'),
]
