from projects.selectors import navigation_projects


def navigation(request):
    if not request.user.is_authenticated:
        return {'nav_projects': []}
    return {'nav_projects': list(navigation_projects(request.user))}
