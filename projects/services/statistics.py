from django.utils import timezone

from accounts.models import User
from core.aggregates import scalar_count
from projects.models import Idea, Project, Subtask, Task


def get_user_statistics(user):
    today = timezone.localdate()
    tasks = Task.objects.filter(project__owner=user)
    subtasks = Subtask.objects.filter(task__project__owner=user)

    stats = (
        User.objects.filter(pk=user.pk)
        .annotate(
            total_projects=scalar_count(Project.objects.filter(owner=user), 'owner'),
            total_tasks=scalar_count(tasks, 'project__owner'),
            done_tasks=scalar_count(tasks.filter(completed=True), 'project__owner'),
            late_tasks=scalar_count(
                tasks.filter(completed=False, due_date__lt=today), 'project__owner'
            ),
            total_subtasks=scalar_count(subtasks, 'task__project__owner'),
            done_subtasks=scalar_count(
                subtasks.filter(completed=True), 'task__project__owner'
            ),
            total_ideas=scalar_count(Idea.objects.filter(owner=user), 'owner'),
        )
        .values(
            'total_projects',
            'total_tasks',
            'done_tasks',
            'late_tasks',
            'total_subtasks',
            'done_subtasks',
            'total_ideas',
        )
        .first()
    ) or {}

    total_tasks = stats.get('total_tasks') or 0
    completed_tasks = stats.get('done_tasks') or 0
    total_subtasks = stats.get('total_subtasks') or 0
    completed_subtasks = stats.get('done_subtasks') or 0

    return {
        'projects': stats.get('total_projects') or 0,
        'tasks': total_tasks,
        'subtasks': total_subtasks,
        'ideas': stats.get('total_ideas') or 0,
        'completed_tasks': completed_tasks,
        'completed_subtasks': completed_subtasks,
        'overdue_tasks': stats.get('late_tasks') or 0,
        'active_tasks': total_tasks - completed_tasks,
        'task_completion_rate': round(completed_tasks / total_tasks * 100, 1) if total_tasks else 0,
        'subtask_completion_rate': round(completed_subtasks / total_subtasks * 100, 1) if total_subtasks else 0,
    }
