from django.apps import AppConfig
from django.conf import settings
from django.core.checks import Tags, Warning, register


@register(Tags.security, deploy=True)
def email_delivery_check(app_configs, **kwargs):
    if not getattr(settings, 'PRODUCTION', False) or getattr(settings, 'EMAIL_ON', False):
        return []
    return [
        Warning(
            'Email delivery is disabled in production. Verification and password reset links are written to the process log.',
            hint='Set EMAIL_ON=True with SMTP settings, or disable registration and password reset in the admin panel.',
            id='core.W001',
        )
    ]


class CoreConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'core'
