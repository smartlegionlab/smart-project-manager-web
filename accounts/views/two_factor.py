import base64
from io import BytesIO

import pyotp
import qrcode
import qrcode.image.svg
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from accounts.forms import Disable2FAForm, Enable2FAForm, TwoFactorLoginForm
from accounts.models import User, UserAuthLog
from accounts.utils import get_client_ip, get_user_agent
from core.models import SiteConfig

MAX_2FA_ATTEMPTS = 5


def _two_factor_available():
    return SiteConfig.load().two_factor_enabled


def _require_two_factor_enabled(request):
    if not _two_factor_available():
        messages.warning(request, 'Two-factor authentication is disabled for this installation.')
        return redirect('accounts:profile')
    return None


@never_cache
@require_http_methods(['GET', 'POST'])
def two_factor_verify_view(request):
    pending_user_id = request.session.get('2fa_user_id')
    if not pending_user_id:
        messages.error(request, 'Your sign-in session has expired. Please sign in again.')
        return redirect('accounts:login')

    if not _two_factor_available():
        for key in ('2fa_user_id', '2fa_next_url', '2fa_failed_attempts'):
            request.session.pop(key, None)
        messages.info(request, 'Two-factor authentication is disabled for this installation.')
        return redirect('accounts:login')

    user = get_object_or_404(User, pk=pending_user_id)
    failed_attempts = int(request.session.get('2fa_failed_attempts', 0))
    client_ip = get_client_ip(request)
    throttle_key = f'2fa_attempts_{user.pk}_{client_ip}'
    cache_attempts = int(cache.get(throttle_key, 0))

    if failed_attempts >= MAX_2FA_ATTEMPTS or cache_attempts >= MAX_2FA_ATTEMPTS:
        for key in ('2fa_user_id', '2fa_next_url', '2fa_failed_attempts'):
            request.session.pop(key, None)
        messages.error(request, 'Too many failed authentication attempts. Please sign in again.')
        return redirect('accounts:login')

    if request.method == 'POST':
        form = TwoFactorLoginForm(user, request.POST)
        if form.is_valid():
            next_url = request.session.get('2fa_next_url', '')
            for key in ('2fa_user_id', '2fa_next_url', '2fa_failed_attempts'):
                request.session.pop(key, None)
            cache.delete(throttle_key)
            login(request, user)
            UserAuthLog.objects.create(
                user=user,
                ip=client_ip,
                user_agent=get_user_agent(request),
            )
            messages.success(request, f'Welcome back, {user.first_name}.')
            return redirect(next_url or 'projects:overview')

        failed_attempts += 1
        request.session['2fa_failed_attempts'] = failed_attempts
        cache.set(throttle_key, cache_attempts + 1, timeout=900)
        remaining = MAX_2FA_ATTEMPTS - failed_attempts
        if remaining > 0:
            messages.error(request, f'Invalid authentication code. {remaining} attempt(s) remaining.')
        else:
            for key in ('2fa_user_id', '2fa_next_url', '2fa_failed_attempts'):
                request.session.pop(key, None)
            messages.error(request, 'No attempts remaining. Please sign in again.')
            return redirect('accounts:login')
        form = TwoFactorLoginForm(user)
    else:
        form = TwoFactorLoginForm(user)

    return render(
        request,
        'accounts/two_factor/verify.html',
        {'form': form, 'remaining_attempts': MAX_2FA_ATTEMPTS - failed_attempts, 'pending_user': user},
    )


@login_required
@require_http_methods(['GET', 'POST'])
def two_factor_setup_view(request):
    response = _require_two_factor_enabled(request)
    if response:
        return response

    user = request.user
    if user.is_2fa_enabled:
        messages.warning(request, 'Two-factor authentication is already enabled.')
        return redirect('accounts:two_factor_manage')

    if not user.two_fa_secret:
        user.two_fa_secret = pyotp.random_base32()
        user.save(update_fields=['two_fa_secret', 'updated_at'])

    totp = pyotp.TOTP(user.two_fa_secret, interval=30)
    config = SiteConfig.load()
    issuer = config.name.replace(' ', '-')
    account_name = user.email
    uri = totp.provisioning_uri(name=account_name, issuer_name=issuer)

    if request.method == 'POST':
        form = Enable2FAForm(user, request.POST)
        if form.is_valid():
            user.enable_2fa(user.two_fa_secret)
            plain_codes = user.generate_backup_codes()
            request.session['backup_codes'] = plain_codes
            request.session['backup_codes_shown'] = False
            messages.success(request, 'Two-factor authentication enabled. Save your backup codes.')
            return redirect('accounts:two_factor_backup_codes')
    else:
        form = Enable2FAForm(user)

    qr = qrcode.QRCode(version=1, box_size=8, border=4)
    qr.add_data(uri)
    qr.make(fit=True)
    image = qr.make_image(image_factory=qrcode.image.svg.SvgPathImage)
    buffer = BytesIO()
    image.save(buffer)
    qr_code = base64.b64encode(buffer.getvalue()).decode()

    return render(
        request,
        'accounts/two_factor/setup.html',
        {'form': form, 'qr_code': qr_code, 'secret': user.two_fa_secret, 'uri': uri},
    )


@login_required
def two_factor_backup_codes_view(request):
    codes = request.session.pop('backup_codes', [])
    request.session.pop('backup_codes_shown', None)

    if not codes:
        return redirect('accounts:two_factor_manage')

    return render(request, 'accounts/two_factor/backup_codes.html', {'backup_codes': codes})


@login_required
@require_http_methods(['GET', 'POST'])
def two_factor_manage_view(request):
    response = _require_two_factor_enabled(request)
    if response:
        return response

    if request.method == 'POST' and 'regenerate_backup_codes' in request.POST:
        if not request.user.is_2fa_enabled:
            messages.warning(request, 'Enable two-factor authentication first.')
            return redirect('accounts:two_factor_setup')
        plain_codes = request.user.generate_backup_codes()
        request.session['backup_codes'] = plain_codes
        request.session['backup_codes_shown'] = False
        messages.success(request, 'New backup codes generated. Previous codes are no longer valid.')
        return redirect('accounts:two_factor_backup_codes')

    return render(
        request,
        'accounts/two_factor/manage.html',
        {
            'is_2fa_enabled': request.user.is_2fa_enabled,
            'backup_code_count': len(request.user.backup_codes),
        },
    )


@login_required
@require_http_methods(['GET', 'POST'])
def two_factor_disable_view(request):
    response = _require_two_factor_enabled(request)
    if response:
        return response

    user = request.user
    if not user.is_2fa_enabled:
        messages.warning(request, 'Two-factor authentication is not enabled.')
        return redirect('accounts:two_factor_manage')

    if request.method == 'POST':
        form = Disable2FAForm(user, request.POST)
        if form.is_valid():
            user.disable_2fa()
            messages.success(request, 'Two-factor authentication disabled.')
            return redirect('accounts:profile')
    else:
        form = Disable2FAForm(user)

    return render(request, 'accounts/two_factor/disable.html', {'form': form})
