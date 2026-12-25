from django.db.models import Count, Q

from projects.models import Idea, Project, Subtask, Task


def get_user_statistics(user):
    project_stats = Project.objects.filter(owner=user).aggregate(
        total=Count('id'),
    )
    task_stats = Task.objects.filter(project__owner=user).aggregate(
        total=Count('id'),
        completed=Count('id', filter=Q(completed=True)),
    )
    subtask_stats = Subtask.objects.filter(task__project__owner=user).aggregate(
        total=Count('id'),
        completed=Count('id', filter=Q(completed=True)),
    )
    idea_total = Idea.objects.filter(owner=user).count()

    total_tasks = task_stats['total'] or 0
    completed_tasks = task_stats['completed'] or 0
    total_subtasks = subtask_stats['total'] or 0
    completed_subtasks = subtask_stats['completed'] or 0

    return {
        'projects': project_stats['total'] or 0,
        'tasks': total_tasks,
        'subtasks': total_subtasks,
        'ideas': idea_total,
        'completed_tasks': completed_tasks,
        'completed_subtasks': completed_subtasks,
        'active_tasks': total_tasks - completed_tasks,
        'task_completion_rate': round(completed_tasks / total_tasks * 100, 1) if total_tasks else 0,
        'subtask_completion_rate': round(completed_subtasks / total_subtasks * 100, 1) if total_subtasks else 0,
    }
