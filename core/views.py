from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache


@never_cache
def health(request):
    return JsonResponse({'status': 'ok'})


def landing(request):
    if request.user.is_authenticated:
        return redirect('projects:overview')
    return render(request, 'core/landing.html')


def error_403(request, exception=None):
    return render(request, 'errors/403.html', status=403)


def error_404(request, exception=None):
    return render(request, 'errors/404.html', status=404)


def error_500(request):
    return render(request, 'errors/500.html', status=500)
