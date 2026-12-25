from django.shortcuts import get_object_or_404

from projects.models import Project, Task


def owned_projects(user):
    return Project.objects.filter(owner=user)


def owned_projects_with_tasks(user):
    return owned_projects(user).prefetch_related('tasks__subtasks')


def owned_project(user, pk):
    return get_object_or_404(owned_projects_with_tasks(user), pk=pk)


def owned_tasks(user):
    return Task.objects.select_related('project').filter(project__owner=user)


def owned_task(user, pk):
    return get_object_or_404(owned_tasks(user).prefetch_related('subtasks'), pk=pk)


def navigation_projects(user):
    return owned_projects(user).only('id', 'name').order_by('name')
