import ipaddress

from django.conf import settings


def _valid_ip(value):
    if not value:
        return None
    try:
        ipaddress.ip_address(value)
    except ValueError:
        return None
    return value


def get_client_ip(request):
    candidate = None
    if getattr(settings, 'TRUST_X_FORWARDED_FOR', False):
        forwarded = request.META.get('HTTP_X_FORWARDED_FOR')
        if forwarded:
            candidate = forwarded.split(',')[0].strip()
    candidate = _valid_ip(candidate)
    if candidate:
        return candidate
    return _valid_ip(request.META.get('REMOTE_ADDR'))


def get_user_agent(request):
    return (request.META.get('HTTP_USER_AGENT') or '')[:1000]
