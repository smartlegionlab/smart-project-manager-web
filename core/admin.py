from django.contrib import admin

from core.models import SiteConfig


@admin.register(SiteConfig)
class SiteConfigAdmin(admin.ModelAdmin):
    list_display = ('name', 'email', 'registration_enabled', 'email_verification_enabled', 'two_factor_enabled')

    def has_add_permission(self, request):
        return not SiteConfig.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False
