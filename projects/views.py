import json
import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.text import slugify
from django.views.decorators.http import require_GET, require_POST

from projects.forms import (
    IdeaForm,
    ProjectForm,
    QuickAddForm,
    QuickIdeaForm,
    SubtaskForm,
    TaskForm,
)
from projects.models import Idea, Project, Subtask, Task
from projects.services.import_export import export_user_data, import_user_data
from projects.services.markdown import build_project_markdown
from projects.services.statistics import get_user_statistics

logger = logging.getLogger(__name__)


def _redirect_back(request, fallback):
    candidate = request.POST.get('next') or request.META.get('HTTP_REFERER', '')
    if candidate and url_has_allowed_host_and_scheme(
        candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(candidate)
    return redirect(fallback)


def _user_projects(user):
    return Project.objects.filter(owner=user)


def _get_project(request, pk):
    return get_object_or_404(_user_projects(request.user), pk=pk)


def _get_task(request, pk):
    return get_object_or_404(
        Task.objects.select_related('project').filter(project__owner=request.user),
        pk=pk,
    )


def _get_subtask(request, pk):
    return get_object_or_404(
        Subtask.objects.select_related('task__project').filter(task__project__owner=request.user),
        pk=pk,
    )


def _get_idea(request, pk):
    return get_object_or_404(Idea.objects.filter(owner=request.user), pk=pk)


def _filter_tasks(tasks, mode):
    if mode == 'active':
        return [task for task in tasks if not task.completed]
    if mode == 'done':
        return [task for task in tasks if task.completed]
    if mode == 'overdue':
        today = timezone.localdate()
        return [task for task in tasks if task.is_overdue(today)]
    return tasks


def _filter_subtasks(subtasks, mode):
    if mode == 'active':
        return [subtask for subtask in subtasks if not subtask.completed]
    if mode == 'done':
        return [subtask for subtask in subtasks if subtask.completed]
    return subtasks


@login_required
def overview_view(request):
    project_form = ProjectForm()
    open_project_modal = request.GET.get('new') == 'project'

    if request.method == 'POST' and request.POST.get('action') == 'create_project':
        project_form = ProjectForm(request.POST)
        if project_form.is_valid():
            project = project_form.save(commit=False)
            project.owner = request.user
            project.save()
            messages.success(request, f'Project "{project.name}" created.')
            return redirect('projects:detail', pk=project.pk)
        open_project_modal = True
        messages.error(request, 'Please correct the errors below.')

    query = (request.GET.get('q') or '').strip()
    projects = _user_projects(request.user).prefetch_related('tasks__subtasks')
    if query:
        projects = projects.filter(
            Q(name__icontains=query)
            | Q(description__icontains=query)
            | Q(author__icontains=query)
        )
    projects = list(projects.order_by('-updated_at'))
    stats = get_user_statistics(request.user)
    return render(
        request,
        'projects/overview.html',
        {
            'projects': projects,
            'stats': stats,
            'query': query,
            'project_form': project_form,
            'open_project_modal': open_project_modal,
        },
    )


@login_required
def project_detail_view(request, pk):
    project = _get_project(request, pk)
    task_form = TaskForm()
    open_task_modal = request.GET.get('new') == 'task'

    if request.method == 'POST' and request.POST.get('action') == 'create_task':
        task_form = TaskForm(request.POST)
        if task_form.is_valid():
            task = task_form.save(commit=False)
            task.project = project
            task.save()
            messages.success(request, 'Task created.')
            return redirect('projects:task_detail', pk=task.pk)
        open_task_modal = True
        messages.error(request, 'Please correct the errors below.')

    all_tasks = list(
        project.tasks.prefetch_related('subtasks').order_by('created_at')
    )
    query = (request.GET.get('q') or '').strip()
    mode = request.GET.get('filter', 'all')
    if mode not in {'all', 'active', 'done', 'overdue'}:
        mode = 'all'

    filtered = _filter_tasks(all_tasks, mode)
    if query:
        lowered = query.lower()
        filtered = [
            task for task in filtered
            if lowered in task.title.lower() or lowered in task.description.lower()
        ]

    today = timezone.localdate()
    counts = {
        'all': len(all_tasks),
        'active': sum(1 for task in all_tasks if not task.completed),
        'done': sum(1 for task in all_tasks if task.completed),
        'overdue': sum(1 for task in all_tasks if task.is_overdue(today)),
    }

    return render(
        request,
        'projects/project_detail.html',
        {
            'project': project,
            'tasks': filtered,
            'counts': counts,
            'mode': mode,
            'query': query,
            'quick_add_form': QuickAddForm(),
            'task_form': task_form,
            'open_task_modal': open_task_modal,
        },
    )


@login_required
def project_update_view(request, pk):
    project = _get_project(request, pk)
    if request.method == 'POST':
        form = ProjectForm(request.POST, instance=project)
        if form.is_valid():
            form.save()
            messages.success(request, 'Project updated.')
            return redirect('projects:detail', pk=project.pk)
    else:
        form = ProjectForm(instance=project)
    return render(request, 'projects/project_form.html', {'form': form, 'mode': 'edit', 'project': project})


@login_required
@require_POST
def project_delete_view(request, pk):
    project = _get_project(request, pk)
    if request.POST.get('confirmation', '').strip() != project.name:
        messages.error(request, 'Project name does not match. Deletion cancelled.')
        return redirect('projects:detail', pk=project.pk)
    name = project.name
    project.delete()
    messages.success(request, f'Project "{name}" and all related tasks deleted.')
    return redirect('projects:overview')


@login_required
@require_POST
def quick_task_view(request, pk):
    project = _get_project(request, pk)
    form = QuickAddForm(request.POST)
    if form.is_valid():
        Task.objects.create(
            project=project,
            title=form.cleaned_data['title'],
            priority=form.cleaned_data['priority'],
        )
        messages.success(request, 'Task added.')
    else:
        messages.error(request, 'Task title is required.')
    return _redirect_back(request, reverse('projects:detail', kwargs={'pk': project.pk}))


@login_required
def task_detail_view(request, pk):
    task = _get_task(request, pk)
    subtask_form = SubtaskForm()
    open_subtask_modal = request.GET.get('new') == 'subtask'

    if request.method == 'POST' and request.POST.get('action') == 'create_subtask':
        subtask_form = SubtaskForm(request.POST)
        if subtask_form.is_valid():
            subtask = subtask_form.save(commit=False)
            subtask.task = task
            subtask.save()
            messages.success(request, 'Subtask created.')
            return redirect('projects:task_detail', pk=task.pk)
        open_subtask_modal = True
        messages.error(request, 'Please correct the errors below.')

    all_subtasks = list(task.subtasks.order_by('created_at'))
    query = (request.GET.get('q') or '').strip()
    mode = request.GET.get('filter', 'all')
    if mode not in {'all', 'active', 'done'}:
        mode = 'all'

    filtered = _filter_subtasks(all_subtasks, mode)
    if query:
        lowered = query.lower()
        filtered = [subtask for subtask in filtered if lowered in subtask.title.lower()]

    counts = {
        'all': len(all_subtasks),
        'active': sum(1 for subtask in all_subtasks if not subtask.completed),
        'done': sum(1 for subtask in all_subtasks if subtask.completed),
    }
    return render(
        request,
        'projects/task_detail.html',
        {
            'task': task,
            'project': task.project,
            'subtasks': filtered,
            'counts': counts,
            'mode': mode,
            'query': query,
            'quick_add_form': QuickAddForm(),
            'subtask_form': subtask_form,
            'open_subtask_modal': open_subtask_modal,
        },
    )


@login_required
def task_update_view(request, pk):
    task = _get_task(request, pk)
    if request.method == 'POST':
        form = TaskForm(request.POST, instance=task)
        if form.is_valid():
            form.save()
            messages.success(request, 'Task updated.')
            return redirect('projects:task_detail', pk=task.pk)
    else:
        form = TaskForm(instance=task)
    return render(
        request,
        'projects/task_form.html',
        {'form': form, 'project': task.project, 'task': task, 'mode': 'edit'},
    )


@login_required
@require_POST
def task_delete_view(request, pk):
    task = _get_task(request, pk)
    project_id = task.project_id
    task.delete()
    messages.success(request, 'Task and its subtasks deleted.')
    return _redirect_back(request, reverse('projects:detail', kwargs={'pk': project_id}))


@login_required
@require_POST
def task_toggle_view(request, pk):
    task = _get_task(request, pk)
    task.toggle_complete()
    return _redirect_back(request, reverse('projects:task_detail', kwargs={'pk': task.pk}))


@login_required
@require_POST
def quick_subtask_view(request, pk):
    task = _get_task(request, pk)
    form = QuickAddForm(request.POST)
    if form.is_valid():
        Subtask.objects.create(
            task=task,
            title=form.cleaned_data['title'],
            priority=form.cleaned_data['priority'],
        )
        messages.success(request, 'Subtask added.')
    else:
        messages.error(request, 'Subtask title is required.')
    return _redirect_back(request, reverse('projects:task_detail', kwargs={'pk': task.pk}))


@login_required
def subtask_update_view(request, pk):
    subtask = _get_subtask(request, pk)
    if request.method == 'POST':
        form = SubtaskForm(request.POST, instance=subtask)
        if form.is_valid():
            form.save()
            messages.success(request, 'Subtask updated.')
            return redirect('projects:task_detail', pk=subtask.task_id)
    else:
        form = SubtaskForm(instance=subtask)
    return render(
        request,
        'projects/subtask_form.html',
        {
            'form': form,
            'subtask': subtask,
            'task': subtask.task,
            'project': subtask.task.project,
            'mode': 'edit',
        },
    )


@login_required
@require_POST
def subtask_delete_view(request, pk):
    subtask = _get_subtask(request, pk)
    task_id = subtask.task_id
    subtask.delete()
    messages.success(request, 'Subtask deleted.')
    return _redirect_back(request, reverse('projects:task_detail', kwargs={'pk': task_id}))


@login_required
@require_POST
def subtask_toggle_view(request, pk):
    subtask = _get_subtask(request, pk)
    subtask.toggle_complete()
    return _redirect_back(request, reverse('projects:task_detail', kwargs={'pk': subtask.task_id}))


@login_required
def idea_list_view(request):
    idea_form = IdeaForm()
    open_idea_modal = request.GET.get('new') == 'idea'

    if request.method == 'POST' and request.POST.get('action') == 'create_idea':
        idea_form = IdeaForm(request.POST)
        if idea_form.is_valid():
            idea = idea_form.save(commit=False)
            idea.owner = request.user
            idea.save()
            messages.success(request, 'Idea captured.')
            return redirect('projects:ideas')
        open_idea_modal = True
        messages.error(request, 'Please correct the errors below.')

    query = (request.GET.get('q') or '').strip()
    ideas = Idea.objects.filter(owner=request.user)
    if query:
        ideas = ideas.filter(text__icontains=query)
    projects = _user_projects(request.user).order_by('name')
    return render(
        request,
        'projects/idea_list.html',
        {
            'ideas': list(ideas),
            'query': query,
            'projects': projects,
            'quick_add_form': QuickIdeaForm(),
            'idea_form': idea_form,
            'open_idea_modal': open_idea_modal,
        },
    )


@login_required
@require_POST
def idea_quick_add_view(request):
    form = QuickIdeaForm(request.POST)
    if form.is_valid():
        Idea.objects.create(owner=request.user, text=form.cleaned_data['text'])
        messages.success(request, 'Idea captured.')
    else:
        messages.error(request, 'Idea text is required.')
    return redirect('projects:ideas')


@login_required
def idea_update_view(request, pk):
    idea = _get_idea(request, pk)
    if request.method == 'POST':
        form = IdeaForm(request.POST, instance=idea)
        if form.is_valid():
            form.save()
            messages.success(request, 'Idea updated.')
            return redirect('projects:ideas')
    else:
        form = IdeaForm(instance=idea)
    return render(request, 'projects/idea_form.html', {'form': form, 'mode': 'edit', 'idea': idea})


@login_required
@require_POST
def idea_delete_view(request, pk):
    idea = _get_idea(request, pk)
    idea.delete()
    messages.success(request, 'Idea deleted.')
    return redirect('projects:ideas')


@login_required
@require_POST
def idea_to_project_view(request, pk):
    idea = _get_idea(request, pk)
    project = Project.objects.create(
        owner=request.user,
        name=idea.text[:100],
        description=idea.text,
    )
    idea.delete()
    messages.success(request, 'Idea converted to a project.')
    return redirect('projects:detail', pk=project.pk)


@login_required
@require_POST
def idea_to_task_view(request, pk):
    idea = _get_idea(request, pk)
    project = get_object_or_404(_user_projects(request.user), pk=request.POST.get('project_id'))
    task = Task.objects.create(
        project=project,
        title=idea.text[:100],
        description=idea.text,
    )
    idea.delete()
    messages.success(request, 'Idea converted to a task.')
    return redirect('projects:task_detail', pk=task.pk)


@login_required
@require_GET
def search_view(request):
    query = (request.GET.get('q') or '').strip()
    if len(query) < 2:
        return JsonResponse({'query': query, 'groups': []})

    groups = []

    projects = _user_projects(request.user).filter(
        Q(name__icontains=query) | Q(description__icontains=query)
    )[:8]
    if projects:
        groups.append(
            {
                'label': 'Projects',
                'items': [
                    {
                        'title': project.name,
                        'subtitle': project.description[:80],
                        'url': project.get_absolute_url(),
                    }
                    for project in projects
                ],
            }
        )

    tasks = Task.objects.filter(project__owner=request.user).filter(
        Q(title__icontains=query) | Q(description__icontains=query)
    ).select_related('project')[:8]
    if tasks:
        groups.append(
            {
                'label': 'Tasks',
                'items': [
                    {
                        'title': task.title,
                        'subtitle': task.project.name,
                        'url': task.get_absolute_url(),
                    }
                    for task in tasks
                ],
            }
        )

    subtasks = Subtask.objects.filter(task__project__owner=request.user, title__icontains=query).select_related(
        'task', 'task__project'
    )[:8]
    if subtasks:
        groups.append(
            {
                'label': 'Subtasks',
                'items': [
                    {
                        'title': subtask.title,
                        'subtitle': f'{subtask.task.project.name} / {subtask.task.title}',
                        'url': reverse('projects:task_detail', kwargs={'pk': subtask.task_id}),
                    }
                    for subtask in subtasks
                ],
            }
        )

    ideas = Idea.objects.filter(owner=request.user, text__icontains=query)[:8]
    if ideas:
        groups.append(
            {
                'label': 'Ideas',
                'items': [
                    {
                        'title': idea.text[:80],
                        'subtitle': 'Idea',
                        'url': reverse('projects:ideas'),
                    }
                    for idea in ideas
                ],
            }
        )

    return JsonResponse({'query': query, 'groups': groups})


@login_required
@require_GET
def export_json_view(request):
    data = export_user_data(request.user)
    response = HttpResponse(
        json.dumps(data, indent=2, ensure_ascii=False),
        content_type='application/json',
    )
    filename = f'smart-project-manager-{timezone.now():%Y%m%d-%H%M%S}.json'
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response


@login_required
@require_POST
def import_json_view(request):
    if len(request.body) > 5 * 1024 * 1024:
        return JsonResponse({'success': False, 'error': 'File is larger than 5 MB.'}, status=400)
    try:
        data = json.loads(request.body.decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({'success': False, 'error': 'Invalid JSON payload.'}, status=400)

    try:
        summary = import_user_data(request.user, data)
    except ValueError as exc:
        return JsonResponse({'success': False, 'error': str(exc)}, status=400)
    except Exception:
        logger.exception('Import failed for user %s', request.user.pk)
        return JsonResponse({'success': False, 'error': 'Import failed. Existing data was not changed.'}, status=400)

    return JsonResponse({'success': True, 'imported': summary})


@login_required
@require_GET
def export_markdown_view(request, pk):
    project = _get_project(request, pk)
    content = build_project_markdown(project)
    response = HttpResponse(content, content_type='text/markdown; charset=utf-8')
    filename = f'{slugify(project.name) or "project"}.md'
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response
