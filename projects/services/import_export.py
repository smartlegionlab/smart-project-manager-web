from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import transaction
from django.utils import timezone

from projects.models import Idea, Priority, Project, Subtask, Task

FORMAT_VERSION = 1
FORMAT_NAME = 'smart-project-manager-web'
URL_VALIDATOR = URLValidator(schemes=['http', 'https'])


def _safe_link(value):
    link = str(value or '').strip()[:500]
    if not link:
        return ''
    try:
        URL_VALIDATOR(link)
    except ValidationError:
        return ''
    return link


def _iso(value):
    return value.isoformat() if value else None


def export_user_data(user):
    projects = Project.objects.filter(owner=user).prefetch_related('tasks__subtasks')
    data = {
        '_metadata': {
            'application': FORMAT_NAME,
            'format_version': FORMAT_VERSION,
            'exported_at': timezone.now().isoformat(),
            'user': user.email,
        },
        'projects': [],
        'ideas': [],
    }

    for project in projects:
        project_data = {
            'name': project.name,
            'description': project.description,
            'author': project.author,
            'link': project.link,
            'created_at': _iso(project.created_at),
            'updated_at': _iso(project.updated_at),
            'tasks': [],
        }
        for task in project.tasks.all():
            task_data = {
                'title': task.title,
                'description': task.description,
                'priority': task.priority,
                'completed': task.completed,
                'due_date': task.due_date.isoformat() if task.due_date else None,
                'completed_at': _iso(task.completed_at),
                'created_at': _iso(task.created_at),
                'updated_at': _iso(task.updated_at),
                'subtasks': [
                    {
                        'title': subtask.title,
                        'priority': subtask.priority,
                        'completed': subtask.completed,
                        'completed_at': _iso(subtask.completed_at),
                        'created_at': _iso(subtask.created_at),
                        'updated_at': _iso(subtask.updated_at),
                    }
                    for subtask in task.subtasks.all()
                ],
            }
            project_data['tasks'].append(task_data)
        data['projects'].append(project_data)

    for idea in Idea.objects.filter(owner=user):
        data['ideas'].append(
            {
                'text': idea.text,
                'created_at': _iso(idea.created_at),
                'updated_at': _iso(idea.updated_at),
            }
        )

    return data


def _normalize_import(data):
    if not isinstance(data, dict):
        raise ValueError('Import data must be a JSON object.')

    projects = data.get('projects', [])
    ideas = data.get('ideas', [])

    if isinstance(projects, dict):
        flat_tasks = data.get('tasks', {})
        flat_subtasks = data.get('subtasks', {})
        if not isinstance(flat_tasks, dict) or not isinstance(flat_subtasks, dict):
            raise ValueError('Invalid task or subtask section.')

        normalized = []
        for project in projects.values():
            if not isinstance(project, dict) or not project.get('name'):
                continue
            task_list = []
            for task_id in project.get('tasks', []):
                task = flat_tasks.get(task_id)
                if not isinstance(task, dict) or not task.get('title'):
                    continue
                subtask_list = []
                for subtask_id in task.get('subtasks', []):
                    subtask = flat_subtasks.get(subtask_id)
                    if not isinstance(subtask, dict) or not subtask.get('title'):
                        continue
                    subtask_list.append(
                        {
                            'title': str(subtask.get('title'))[:100],
                            'priority': _priority(subtask.get('priority')),
                            'completed': bool(subtask.get('completed')),
                        }
                    )
                task_list.append(
                    {
                        'title': str(task.get('title'))[:100],
                        'description': str(task.get('description') or '')[:2000],
                        'priority': _priority(task.get('priority')),
                        'completed': bool(task.get('completed')),
                        'due_date': task.get('due_date'),
                        'subtasks': subtask_list,
                    }
                )
            normalized.append(
                {
                    'name': str(project.get('name'))[:100],
                    'description': str(project.get('description') or '')[:2000],
                    'author': str(project.get('author') or '')[:50],
                    'link': str(project.get('link') or '')[:500],
                    'tasks': task_list,
                }
            )
        projects = normalized

    if not isinstance(projects, list):
        raise ValueError('The projects section must be a list or an object.')
    if not isinstance(ideas, list):
        if isinstance(ideas, dict):
            ideas = list(ideas.values())
        else:
            raise ValueError('The ideas section must be a list or an object.')

    return projects, ideas


def _priority(value):
    try:
        value = int(value)
    except (TypeError, ValueError):
        return Priority.LOW
    return value if value in (1, 2, 3) else Priority.LOW


def _due_date(value):
    if not value:
        return None
    from datetime import date

    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _as_list(value):
    if isinstance(value, list):
        return value
    if isinstance(value, dict):
        return list(value.values())
    return []


def import_user_data(user, data):
    projects, ideas = _normalize_import(data)

    project_count = 0
    task_count = 0
    subtask_count = 0
    idea_count = 0

    with transaction.atomic():
        Project.objects.filter(owner=user).delete()
        Idea.objects.filter(owner=user).delete()

        for project_data in _as_list(projects):
            if not isinstance(project_data, dict):
                continue
            name = str(project_data.get('name') or '').strip()
            if not name:
                continue
            project = Project.objects.create(
                owner=user,
                name=name[:100],
                description=str(project_data.get('description') or '')[:2000],
                author=str(project_data.get('author') or '')[:50],
                link=_safe_link(project_data.get('link')),
            )
            project_count += 1

            for task_data in _as_list(project_data.get('tasks')):
                if not isinstance(task_data, dict):
                    continue
                title = str(task_data.get('title') or '').strip()
                if not title:
                    continue
                task = Task.objects.create(
                    project=project,
                    title=title[:100],
                    description=str(task_data.get('description') or '')[:2000],
                    priority=_priority(task_data.get('priority')),
                    due_date=_due_date(task_data.get('due_date')),
                    completed=bool(task_data.get('completed')),
                )
                if task.completed:
                    task.completed_at = timezone.now()
                    task.save(update_fields=['completed_at'])
                task_count += 1

                for subtask_data in _as_list(task_data.get('subtasks')):
                    if not isinstance(subtask_data, dict):
                        continue
                    subtask_title = str(subtask_data.get('title') or '').strip()
                    if not subtask_title:
                        continue
                    subtask = Subtask.objects.create(
                        task=task,
                        title=subtask_title[:100],
                        priority=_priority(subtask_data.get('priority')),
                        completed=bool(subtask_data.get('completed')),
                    )
                    if subtask.completed:
                        subtask.completed_at = timezone.now()
                        subtask.save(update_fields=['completed_at'])
                    subtask_count += 1

        for idea_data in _as_list(ideas):
            if isinstance(idea_data, str):
                text = idea_data.strip()
            elif isinstance(idea_data, dict):
                text = str(idea_data.get('text') or '').strip()
            else:
                text = ''
            if not text:
                continue
            Idea.objects.create(owner=user, text=text[:500])
            idea_count += 1

    return {
        'projects': project_count,
        'tasks': task_count,
        'subtasks': subtask_count,
        'ideas': idea_count,
    }
