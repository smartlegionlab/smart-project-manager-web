from django.core.cache import cache

from core import version
from core.models import SiteConfig

CACHE_KEY = 'site_config_cache'
CACHE_TIMEOUT = 300


def get_site_config():
    config = cache.get(CACHE_KEY)
    if config is None:
        config = SiteConfig.load()
        cache.set(CACHE_KEY, config, timeout=CACHE_TIMEOUT)
    return config


def site_config(request):
    return {'site_config': get_site_config()}


def app_info(request):
    return {
        'app_version': version.version,
        'app_author': version.author,
        'app_email': version.email,
        'app_year': version.year,
    }
