from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.utils import timezone


class UpdateLastActivityMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            key = f'user_{request.user.pk}_last_activity'
            now = timezone.now()
            cached = cache.get(key)
            if cached is None or (now - cached).total_seconds() > 60:
                get_user_model().objects.filter(pk=request.user.pk).update(last_activity=now)
                cache.set(key, now, timeout=600)
                request.user.last_activity = now
        return self.get_response(request)
