from datetime import datetime

from projects.models import Priority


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
    tasks = list(project.tasks.all())
    total_tasks = len(tasks)
    completed_tasks = sum(1 for task in tasks if task.completed)
    total_subtasks = sum(task.subtask_count for task in tasks)
    completed_subtasks = sum(task.completed_subtask_count for task in tasks)
    progress = project.progress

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
    lines.append(f'**Status:** {project.status}  ')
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
            lines.append(f'### {index}. {task.title}')
            lines.append('')
            lines.append(f'- **Priority:** {Priority(task.priority).label}')
            lines.append(f'- **Status:** {"Completed" if task.completed else "Pending"}')
            if task.due_date:
                lines.append(f'- **Due:** {_format_short_date(task.due_date)}')
            if task.subtask_count:
                lines.append(
                    f'- **Progress:** {task.progress:.0f}% '
                    f'({task.completed_subtask_count}/{task.subtask_count} subtasks)'
                )
            else:
                lines.append(f'- **Progress:** {task.progress:.0f}%')
            created = _format_short_date(task.created_at)
            if created:
                lines.append(f'- **Created:** {created}')
            lines.append('')

            if task.description:
                lines.extend([task.description, ''])

            subtasks = list(task.subtasks.all())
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
