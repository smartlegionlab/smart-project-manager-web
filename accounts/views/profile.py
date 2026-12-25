from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from accounts.forms import (
    AccountDeleteForm,
    PasswordChangeForm,
    ProfileForm,
)
from accounts.models import UserAuthLog
from core.models import SiteConfig
from projects.services.statistics import get_user_statistics


@login_required
def profile_detail_view(request):
    stats = get_user_statistics(request.user)
    auth_logs = UserAuthLog.objects.filter(user=request.user)[:10]
    return render(
        request,
        'accounts/profile/detail.html',
        {'stats': stats, 'auth_logs': auth_logs, 'config': SiteConfig.load()},
    )


@login_required
def profile_update_view(request):
    if request.method == 'POST':
        form = ProfileForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Profile updated.')
            return redirect('accounts:profile')
    else:
        form = ProfileForm(instance=request.user)
    return render(request, 'accounts/profile/update.html', {'form': form})


@login_required
def password_change_view(request):
    if request.method == 'POST':
        form = PasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            request.user.set_password(form.cleaned_data['new_password'])
            request.user.save(update_fields=['password', 'updated_at'])
            update_session_auth_hash(request, request.user)
            messages.success(request, 'Password changed.')
            return redirect('accounts:profile')
    else:
        form = PasswordChangeForm(request.user)
    return render(request, 'accounts/profile/password_change.html', {'form': form})


@login_required
def account_delete_view(request):
    if request.method == 'POST':
        form = AccountDeleteForm(request.user, request.POST)
        if form.is_valid():
            user = request.user
            logout(request)
            user.delete()
            messages.success(request, 'Your account and all related data have been deleted.')
            return redirect('accounts:login')
    else:
        form = AccountDeleteForm(request.user)
    return render(request, 'accounts/profile/delete.html', {'form': form})
