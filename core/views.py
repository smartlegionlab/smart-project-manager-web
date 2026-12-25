import logging

from django.core.cache import cache
from django.db import connection
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

logger = logging.getLogger('core.health')


@never_cache
@require_GET
def health(request):
    return JsonResponse({'status': 'ok'})


@never_cache
@require_GET
def health_ready(request):
    checks = {}

    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
            cursor.fetchone()
        checks['database'] = 'ok'
    except Exception:
        logger.exception('Readiness check failed for the database')
        checks['database'] = 'error'

    try:
        cache.set('health:ready', 'ok', timeout=5)
        checks['cache'] = 'ok' if cache.get('health:ready') == 'ok' else 'error'
    except Exception:
        logger.exception('Readiness check failed for the cache')
        checks['cache'] = 'error'

    healthy = all(value == 'ok' for value in checks.values())
    return JsonResponse(
        {'status': 'ok' if healthy else 'error', **checks},
        status=200 if healthy else 503,
    )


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
