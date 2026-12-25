from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import User, UserAuthLog
from admin_panel.decorators import superuser_required
from core.forms import SiteConfigForm
from core.models import SiteConfig
from projects.models import Idea, Project, Subtask, Task


@superuser_required
def dashboard_view(request):
    context = {
        'user_count': User.objects.count(),
        'active_user_count': User.objects.filter(is_active=True).count(),
        'verified_user_count': User.objects.filter(is_email_verified=True).count(),
        'two_factor_user_count': User.objects.filter(is_2fa_enabled=True).count(),
        'project_count': Project.objects.count(),
        'task_count': Task.objects.count(),
        'subtask_count': Subtask.objects.count(),
        'idea_count': Idea.objects.count(),
        'recent_users': User.objects.order_by('-created_at')[:5],
        'recent_logs': UserAuthLog.objects.select_related('user')[:8],
        'config': SiteConfig.load(),
    }
    return render(request, 'admin_panel/dashboard.html', context)


@superuser_required
def site_config_view(request):
    config = SiteConfig.load()
    if request.method == 'POST':
        form = SiteConfigForm(request.POST, instance=config)
        if form.is_valid():
            form.save()
            messages.success(request, 'Site configuration updated.')
            return redirect('admin_panel:site_config')
    else:
        form = SiteConfigForm(instance=config)
    return render(request, 'admin_panel/site_config.html', {'form': form, 'config': config})


@superuser_required
def user_list_view(request):
    query = (request.GET.get('q') or '').strip()
    state = request.GET.get('state', 'all')
    users = User.objects.all()
    if query:
        users = users.filter(
            Q(email__icontains=query)
            | Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
        )
    if state == 'active':
        users = users.filter(is_active=True)
    elif state == 'blocked':
        users = users.filter(is_active=False)
    elif state == 'unverified':
        users = users.filter(is_email_verified=False)
    elif state == 'staff':
        users = users.filter(is_superuser=True)
    return render(
        request,
        'admin_panel/user_list.html',
        {'users': users, 'query': query, 'state': state},
    )


@superuser_required
def user_detail_view(request, pk):
    user = get_object_or_404(User, pk=pk)
    return render(
        request,
        'admin_panel/user_detail.html',
        {
            'target_user': user,
            'auth_logs': UserAuthLog.objects.filter(user=user)[:20],
            'projects': Project.objects.filter(owner=user)[:20],
            'project_count': Project.objects.filter(owner=user).count(),
            'task_count': Task.objects.filter(project__owner=user).count(),
            'idea_count': Idea.objects.filter(owner=user).count(),
        },
    )


@superuser_required
@require_POST
def user_toggle_view(request, pk):
    user = get_object_or_404(User, pk=pk)
    if user.pk == request.user.pk:
        messages.error(request, 'You cannot disable your own account.')
        return redirect('admin_panel:user_detail', pk=user.pk)
    user.is_active = not user.is_active
    user.save(update_fields=['is_active', 'updated_at'])
    messages.success(request, f'Account {"enabled" if user.is_active else "disabled"}.')
    return redirect('admin_panel:user_detail', pk=user.pk)


@superuser_required
@require_POST
def user_delete_view(request, pk):
    user = get_object_or_404(User, pk=pk)
    if user.pk == request.user.pk:
        messages.error(request, 'You cannot delete your own account.')
        return redirect('admin_panel:user_detail', pk=user.pk)
    if user.is_superuser:
        messages.error(request, 'Superuser accounts cannot be deleted from the panel.')
        return redirect('admin_panel:user_detail', pk=user.pk)
    email = user.email
    user.delete()
    messages.success(request, f'Account {email} deleted.')
    return redirect('admin_panel:users')


@superuser_required
def auth_log_list_view(request):
    query = (request.GET.get('q') or '').strip()
    logs = UserAuthLog.objects.select_related('user')
    if query:
        logs = logs.filter(Q(user__email__icontains=query) | Q(ip__icontains=query))
    return render(request, 'admin_panel/auth_logs.html', {'logs': logs[:200], 'query': query})


@superuser_required
@require_POST
def auth_log_clear_view(request):
    deleted = UserAuthLog.objects.all().delete()[0]
    messages.success(request, f'Authentication log cleared ({deleted} entries).')
    return redirect('admin_panel:auth_logs')
