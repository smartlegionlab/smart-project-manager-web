import logging

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.debug import sensitive_post_parameters

from accounts.forms import (
    LoginForm,
    PasswordForgotForm,
    PasswordResetForm,
    RegisterForm,
    ResendVerificationForm,
)
from accounts.models import EmailVerificationToken, PasswordResetToken, User, UserAuthLog
from accounts.utils import get_client_ip, get_user_agent
from core.email_service import Email
from core.models import SiteConfig

logger = logging.getLogger(__name__)

LOGIN_ATTEMPT_LIMIT = 5
LOGIN_ATTEMPT_TIMEOUT = 900
REGISTRATION_ATTEMPT_LIMIT = 5
RESEND_IP_LIMIT = 10
RESEND_EMAIL_LIMIT = 3
PASSWORD_RESET_IP_LIMIT = 10
PASSWORD_RESET_EMAIL_LIMIT = 3
EMAIL_RATE_WINDOW = 3600


def _log_authentication(request, user):
    UserAuthLog.objects.create(
        user=user,
        ip=get_client_ip(request),
        user_agent=get_user_agent(request),
    )


def _consume_attempt(request, scope, limit, identifier=''):
    ip = get_client_ip(request) or 'unknown'
    key = f'{scope}_{ip}_{identifier}'
    attempts = cache.get(key, 0)
    if attempts >= limit:
        return False
    cache.set(key, attempts + 1, timeout=EMAIL_RATE_WINDOW)
    return True


def _safe_next(request, candidate):
    if candidate and url_has_allowed_host_and_scheme(
        candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return candidate
    return ''


@never_cache
def login_view(request):
    if request.user.is_authenticated:
        return redirect('projects:overview')

    next_url = _safe_next(request, request.GET.get('next') or request.POST.get('next'))

    if request.method == 'POST':
        form = LoginForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data['email']
            password = form.cleaned_data['password']
            client_ip = get_client_ip(request)
            throttle_key = f'login_attempts_{client_ip}_{email}'
            ip_throttle_key = f'login_attempts_ip_{client_ip}'
            attempts = cache.get(throttle_key, 0)
            ip_attempts = cache.get(ip_throttle_key, 0)
            if attempts >= LOGIN_ATTEMPT_LIMIT or ip_attempts >= LOGIN_ATTEMPT_LIMIT * 4:
                messages.error(request, 'Too many failed sign-in attempts. Try again in 15 minutes.')
                return render(request, 'accounts/auth/login.html', {'form': form, 'next': next_url})

            user = authenticate(request, email=email, password=password)
            if user is None:
                candidate = User.objects.filter(email__iexact=email).first()
                if candidate and not candidate.is_active and candidate.check_password(password):
                    messages.error(request, 'This account is disabled. Contact an administrator.')
                else:
                    cache.set(throttle_key, attempts + 1, timeout=LOGIN_ATTEMPT_TIMEOUT)
                    cache.set(ip_throttle_key, ip_attempts + 1, timeout=LOGIN_ATTEMPT_TIMEOUT)
                    messages.error(request, 'Invalid email address or password.')
                return render(request, 'accounts/auth/login.html', {'form': form, 'next': next_url})

            cache.delete(throttle_key)

            if not user.is_active:
                messages.error(request, 'This account is disabled. Contact an administrator.')
                return render(request, 'accounts/auth/login.html', {'form': form, 'next': next_url})

            config = SiteConfig.load()
            if config.email_verification_enabled and not user.is_email_verified:
                messages.error(
                    request,
                    f'Confirm your email address first. Check {user.email} or request a new confirmation link.',
                )
                return render(request, 'accounts/auth/login.html', {'form': form, 'next': next_url})

            if config.two_factor_enabled and user.is_2fa_enabled:
                request.session['2fa_user_id'] = user.pk
                request.session['2fa_next_url'] = next_url
                request.session['2fa_failed_attempts'] = 0
                messages.info(request, 'Enter the authentication code from your authenticator app.')
                return redirect('accounts:two_factor_verify')

            login(request, user)
            _log_authentication(request, user)
            messages.success(request, f'Welcome back, {user.first_name}.')
            return redirect(next_url or 'projects:overview')

        messages.error(request, 'Please correct the errors below.')
    else:
        form = LoginForm()

    return render(request, 'accounts/auth/login.html', {'form': form, 'next': next_url})


def logout_view(request):
    logout(request)
    messages.success(request, 'You have been signed out.')
    return redirect('accounts:login')


def register_view(request):
    if request.user.is_authenticated:
        return redirect('projects:overview')

    config = SiteConfig.load()
    if not config.registration_enabled:
        return render(request, 'accounts/auth/register.html', {'registration_disabled': True})

    if request.method == 'POST':
        if not _consume_attempt(request, 'register_ip', REGISTRATION_ATTEMPT_LIMIT):
            messages.error(request, 'Too many registration attempts. Try again later.')
            return render(request, 'accounts/auth/register.html', {'form': RegisterForm()}, status=429)
        form = RegisterForm(request.POST)
        if form.is_valid():
            try:
                with transaction.atomic():
                    user = form.save(commit=False)
                    user.is_email_verified = not config.email_verification_enabled
                    user.save()

                    if config.email_verification_enabled:
                        token = EmailVerificationToken.create_for(user)
                        verification_url = request.build_absolute_uri(
                            reverse('accounts:verify_email', kwargs={'token': token.token})
                        )
                        Email.verification(
                            to=user.email,
                            url=verification_url,
                            username=user.first_name or user.email,
                            site_name=config.name,
                        )
            except IntegrityError:
                messages.error(request, 'This email address is already registered.')
                return render(request, 'accounts/auth/register.html', {'form': form})

            if config.email_verification_enabled:
                messages.success(
                    request,
                    f'Account created. Check {user.email} to confirm your address before signing in.',
                )
            else:
                messages.success(request, 'Account created. You can sign in now.')
            return redirect('accounts:login')
        messages.error(request, 'Please correct the errors below.')
    else:
        form = RegisterForm()

    return render(request, 'accounts/auth/register.html', {'form': form})


@never_cache
def verify_email_view(request, token):
    token_obj = EmailVerificationToken.objects.filter(token=token, is_used=False).select_related('user').first()
    if token_obj is None or not token_obj.is_valid():
        messages.error(request, 'This confirmation link is invalid or has expired.')
        return redirect('accounts:login')

    user = token_obj.user
    user.is_email_verified = True
    user.save(update_fields=['is_email_verified', 'updated_at'])
    token_obj.use()
    messages.success(request, 'Email address confirmed. You can sign in now.')
    return redirect('accounts:login')


@never_cache
def resend_verification_view(request):
    config = SiteConfig.load()
    if not config.email_verification_enabled:
        messages.info(request, 'Email verification is disabled for this installation.')
        return redirect('accounts:login')

    if request.method == 'POST':
        form = ResendVerificationForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data['email']
            allowed = _consume_attempt(request, 'resend_ip', RESEND_IP_LIMIT) and _consume_attempt(
                request, 'resend_email', RESEND_EMAIL_LIMIT, email.lower()
            )
            user = (
                User.objects.filter(email__iexact=email, is_active=True, is_email_verified=False).first()
                if allowed
                else None
            )
            if user:
                token = EmailVerificationToken.create_for(user)
                verification_url = request.build_absolute_uri(
                    reverse('accounts:verify_email', kwargs={'token': token.token})
                )
                Email.verification(
                    to=user.email,
                    url=verification_url,
                    username=user.first_name or user.email,
                    site_name=config.name,
                )
            messages.success(request, 'If the account exists and needs confirmation, a new link has been sent.')
            return redirect('accounts:login')
    else:
        initial = request.GET.get('email', '')
        form = ResendVerificationForm(initial={'email': initial})

    return render(request, 'accounts/auth/resend_verification.html', {'form': form})


@never_cache
def password_forgot_view(request):
    config = SiteConfig.load()
    if not config.password_reset_enabled:
        messages.info(request, 'Password recovery is disabled for this installation.')
        return redirect('accounts:login')

    if request.method == 'POST':
        form = PasswordForgotForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data['email']
            allowed = _consume_attempt(request, 'reset_ip', PASSWORD_RESET_IP_LIMIT) and _consume_attempt(
                request, 'reset_email', PASSWORD_RESET_EMAIL_LIMIT, email.lower()
            )
            user = User.objects.filter(email__iexact=email, is_active=True).first() if allowed else None
            if user:
                token = PasswordResetToken.create_for(user)
                reset_url = request.build_absolute_uri(
                    reverse('accounts:password_reset', kwargs={'token': token.token})
                )
                Email.reset_password(
                    to=user.email,
                    url=reset_url,
                    username=user.first_name or user.email,
                    site_name=config.name,
                )
            messages.success(request, 'If the account exists, a password reset link has been sent.')
            return redirect('accounts:login')
    else:
        form = PasswordForgotForm()

    return render(request, 'accounts/auth/password_forgot.html', {'form': form})


@never_cache
def password_reset_view(request, token):
    config = SiteConfig.load()
    if not config.password_reset_enabled:
        messages.info(request, 'Password recovery is disabled for this installation.')
        return redirect('accounts:login')

    token_obj = PasswordResetToken.objects.filter(token=token, is_used=False).select_related('user').first()
    if token_obj is None or not token_obj.is_valid():
        messages.error(request, 'This password reset link is invalid or has expired.')
        return redirect('accounts:login')

    user = token_obj.user
    if request.method == 'POST':
        form = PasswordResetForm(user, request.POST)
        if form.is_valid():
            user.set_password(form.cleaned_data['new_password'])
            user.save(update_fields=['password', 'updated_at'])
            token_obj.use()
            PasswordResetToken.objects.filter(user=user, is_used=False).delete()
            messages.success(request, 'Password updated. Sign in with your new password.')
            return redirect('accounts:login')
    else:
        form = PasswordResetForm(user)

    return render(request, 'accounts/auth/password_reset.html', {'form': form})
