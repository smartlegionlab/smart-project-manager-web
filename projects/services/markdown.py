from datetime import datetime

from projects.models import Priority, calculate_progress


def _status_for_progress(progress):
    if progress >= 100:
        return 'Completed'
    if progress > 70:
        return 'In Progress'
    if progress > 30:
        return 'Active'
    if progress > 0:
        return 'Started'
    return 'Not Started'


def _format_date(value):
    if not value:
        return '--'
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value.replace('Z', '+00:00'))
        except ValueError:
            return value
    return value.strftime('%d %b %Y, %H:%M')


def _format_short_date(value):
    if not value:
        return ''
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value.replace('Z', '+00:00'))
        except ValueError:
            return value
    return value.strftime('%d %b %Y')


def build_project_markdown(project):
    tasks = list(project.tasks.prefetch_related('subtasks'))
    total_tasks = len(tasks)
    completed_tasks = sum(1 for task in tasks if task.completed)
    total_subtasks = sum(len(task.subtasks.all()) for task in tasks)
    completed_subtasks = sum(
        1 for task in tasks for subtask in task.subtasks.all() if subtask.completed
    )
    progress = calculate_progress(total_tasks, completed_tasks)

    lines = [
        f'# {project.name}',
        '',
        f'**Created:** {_format_date(project.created_at)}  ',
        f'**Updated:** {_format_date(project.updated_at)}  ',
        f'**Author:** {project.author or "Not specified"}  ',
    ]
    if project.link:
        lines.append(f'**Link:** [{project.link}]({project.link})  ')
    lines.append(
        f'**Progress:** {progress:.0f}% ({completed_tasks}/{total_tasks} tasks, '
        f'{completed_subtasks}/{total_subtasks} subtasks)  '
    )
    lines.append(f'**Status:** {_status_for_progress(progress)}  ')
    lines.append('')
    lines.append('---')
    lines.append('')

    if project.description:
        lines.extend(['## Description', '', project.description, '', '---', ''])

    lines.append(f'## Tasks ({completed_tasks}/{total_tasks})')
    lines.append('')

    if not tasks:
        lines.extend(['_No tasks yet._', ''])
    else:
        for index, task in enumerate(tasks, start=1):
            subtasks = list(task.subtasks.all())
            total = len(subtasks)
            completed = sum(1 for subtask in subtasks if subtask.completed)
            task_progress = (
                calculate_progress(total, completed) if total else (100.0 if task.completed else 0.0)
            )
            lines.append(f'### {index}. {task.title}')
            lines.append('')
            lines.append(f'- **Priority:** {Priority(task.priority).label}')
            lines.append(f'- **Status:** {"Completed" if task.completed else "Pending"}')
            if task.due_date:
                lines.append(f'- **Due:** {_format_short_date(task.due_date)}')
            if total:
                lines.append(
                    f'- **Progress:** {task_progress:.0f}% ({completed}/{total} subtasks)'
                )
            else:
                lines.append(f'- **Progress:** {task_progress:.0f}%')
            created = _format_short_date(task.created_at)
            if created:
                lines.append(f'- **Created:** {created}')
            lines.append('')

            if task.description:
                lines.extend([task.description, ''])

            if subtasks:
                lines.append(f'**Subtasks ({len(subtasks)}):**')
                lines.append('')
                for subtask in subtasks:
                    checkbox = '[x]' if subtask.completed else '[ ]'
                    lines.append(
                        f'- {checkbox} {subtask.title} _({Priority(subtask.priority).label})_'
                    )
                lines.append('')

            lines.extend(['---', ''])

    lines.extend(
        [
            '',
            f'_Exported from Smart Project Manager Web on '
            f'{datetime.now().strftime("%d %b %Y, %H:%M")}_',
            '',
        ]
    )
    return '\n'.join(lines)
