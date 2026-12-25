from django.db.models import Count, Q

from accounts.models import User
from core.aggregates import scalar_count
from projects.models import Idea, Project, Subtask, Task


def dashboard_counters():
    user_stats = User.objects.aggregate(
        users=Count('id'),
        active=Count('id', filter=Q(is_active=True)),
        verified=Count('id', filter=Q(is_email_verified=True)),
        two_factor=Count('id', filter=Q(is_2fa_enabled=True)),
    )
    content = (
        User.objects.order_by('pk')[:1]
        .annotate(
            project_count=scalar_count(Project.objects.all(), 'owner'),
            task_count=scalar_count(Task.objects.all(), 'project__owner'),
            subtask_count=scalar_count(Subtask.objects.all(), 'task__project__owner'),
            idea_count=scalar_count(Idea.objects.all(), 'owner'),
        )
        .values('project_count', 'task_count', 'subtask_count', 'idea_count')
        .first()
    ) or {}
    return {
        'user_count': user_stats['users'],
        'active_user_count': user_stats['active'],
        'verified_user_count': user_stats['verified'],
        'two_factor_user_count': user_stats['two_factor'],
        'project_count': content.get('project_count') or 0,
        'task_count': content.get('task_count') or 0,
        'subtask_count': content.get('subtask_count') or 0,
        'idea_count': content.get('idea_count') or 0,
    }


def user_content_counters(user):
    counters = (
        User.objects.filter(pk=user.pk)
        .annotate(
            project_count=scalar_count(Project.objects.filter(owner=user), 'owner'),
            task_count=scalar_count(Task.objects.filter(project__owner=user), 'project__owner'),
            idea_count=scalar_count(Idea.objects.filter(owner=user), 'owner'),
        )
        .values('project_count', 'task_count', 'idea_count')
        .first()
    ) or {}
    return {
        'project_count': counters.get('project_count') or 0,
        'task_count': counters.get('task_count') or 0,
        'idea_count': counters.get('idea_count') or 0,
    }
