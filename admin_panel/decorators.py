from functools import wraps

from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse


def superuser_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            login_url = reverse('accounts:login')
            return redirect(f'{login_url}?next={request.path}')
        if not request.user.is_superuser:
            messages.error(request, 'Administrator access is required.')
            return redirect('projects:overview')
        return view_func(request, *args, **kwargs)

    return wrapper
