from projects.models import Idea, Project, Subtask, Task


def navigation(request):
    if not request.user.is_authenticated:
        return {'nav_projects': []}
    projects = Project.objects.filter(owner=request.user).only('id', 'name').order_by('created_at')
    return {'nav_projects': list(projects)}
