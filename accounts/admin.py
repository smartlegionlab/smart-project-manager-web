from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from accounts.models import EmailVerificationToken, PasswordResetToken, User, UserAuthLog


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    ordering = ('-created_at',)
    list_display = ('email', 'first_name', 'last_name', 'is_active', 'is_email_verified', 'is_2fa_enabled', 'is_staff')
    list_filter = ('is_active', 'is_email_verified', 'is_2fa_enabled', 'is_staff', 'is_superuser')
    search_fields = ('email', 'first_name', 'last_name')
    readonly_fields = ('created_at', 'updated_at', 'last_activity', 'last_login')
    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('Personal info', {'fields': ('first_name', 'last_name', 'bio')}),
        ('Security', {'fields': ('is_email_verified', 'is_2fa_enabled', 'two_fa_secret')}),
        ('Permissions', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('Dates', {'fields': ('last_login', 'last_activity', 'created_at', 'updated_at')}),
    )
    add_fieldsets = (
        (None, {'classes': ('wide',), 'fields': ('email', 'first_name', 'last_name', 'password1', 'password2')}),
    )


@admin.register(UserAuthLog)
class UserAuthLogAdmin(admin.ModelAdmin):
    list_display = ('user', 'ip', 'created_at')
    search_fields = ('user__email', 'ip')
    readonly_fields = ('user', 'ip', 'user_agent', 'created_at')


admin.site.register(EmailVerificationToken)
admin.site.register(PasswordResetToken)
