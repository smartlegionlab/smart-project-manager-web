import secrets
from datetime import timedelta

import pyotp
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.core.cache import cache
from django.db import models
from django.utils import timezone
from django.utils.functional import cached_property

from accounts.managers import CustomUserManager


class User(AbstractBaseUser, PermissionsMixin):
    email = models.EmailField(unique=True, db_index=True)
    first_name = models.CharField(max_length=30, db_index=True)
    last_name = models.CharField(max_length=30, db_index=True)
    bio = models.TextField(max_length=500, blank=True, default='')
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    is_email_verified = models.BooleanField(default=False)
    is_2fa_enabled = models.BooleanField(default=False)
    two_fa_secret = models.CharField(max_length=64, blank=True, null=True)
    backup_codes = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_activity = models.DateTimeField(default=timezone.now)

    objects = CustomUserManager()

    EMAIL_FIELD = 'email'
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['first_name', 'last_name']

    class Meta:
        db_table = 'accounts_user'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['first_name'], name='user_first_name_idx'),
            models.Index(fields=['last_name'], name='user_last_name_idx'),
        ]

    def __str__(self):
        return self.full_name or self.email

    @cached_property
    def full_name(self):
        return f'{self.first_name} {self.last_name}'.strip()

    @cached_property
    def initials(self):
        first = self.first_name[:1] if self.first_name else ''
        last = self.last_name[:1] if self.last_name else ''
        value = f'{first}{last}'.strip()
        return value.upper() if value else self.email[:1].upper()

    @property
    def is_online(self):
        last_active = cache.get(f'user_{self.pk}_last_activity') or self.last_activity
        if last_active is None:
            return False
        return timezone.now() - last_active < timedelta(minutes=5)

    def enable_2fa(self, secret):
        self.two_fa_secret = secret
        self.is_2fa_enabled = True
        self.save(update_fields=['two_fa_secret', 'is_2fa_enabled', 'updated_at'])

    def disable_2fa(self):
        self.two_fa_secret = None
        self.is_2fa_enabled = False
        self.backup_codes = []
        self.save(update_fields=['two_fa_secret', 'is_2fa_enabled', 'backup_codes', 'updated_at'])

    def generate_backup_codes(self, count=10):
        from django.contrib.auth.hashers import make_password

        plain_codes = []
        hashed_codes = []
        for _ in range(count):
            code = secrets.token_urlsafe(6).upper()[:10]
            plain_codes.append(code)
            hashed_codes.append(make_password(code))
        self.backup_codes = hashed_codes
        self.save(update_fields=['backup_codes', 'updated_at'])
        return plain_codes

    def verify_backup_code(self, code):
        from django.contrib.auth.hashers import check_password

        normalized = (code or '').strip().upper()
        for index, hashed_code in enumerate(self.backup_codes):
            if check_password(normalized, hashed_code):
                remaining = list(self.backup_codes)
                remaining.pop(index)
                self.backup_codes = remaining
                self.save(update_fields=['backup_codes', 'updated_at'])
                return True
        return False

    def get_totp_device(self):
        if self.two_fa_secret:
            return pyotp.TOTP(self.two_fa_secret, interval=30)
        return None

    def verify_totp(self, code):
        totp = self.get_totp_device()
        if not totp or not code:
            return False
        return totp.verify(str(code).strip(), valid_window=1)


class EmailVerificationToken(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='verification_tokens')
    token = models.CharField(max_length=100, unique=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_used = models.BooleanField(default=False)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'Verification token for {self.user.email}'

    def is_valid(self):
        if self.is_used:
            return False
        return timezone.now() <= self.created_at + timedelta(hours=24)

    def use(self):
        self.is_used = True
        self.save(update_fields=['is_used'])

    @classmethod
    def create_for(cls, user):
        cls.objects.filter(user=user, is_used=False).delete()
        return cls.objects.create(user=user, token=secrets.token_urlsafe(32))

    @classmethod
    def cleanup_expired(cls):
        threshold = timezone.now() - timedelta(hours=24)
        return cls.objects.filter(created_at__lte=threshold, is_used=False).delete()[0]


class PasswordResetToken(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='password_reset_tokens')
    token = models.CharField(max_length=100, unique=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_used = models.BooleanField(default=False)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'Password reset token for {self.user.email}'

    def is_valid(self):
        if self.is_used:
            return False
        return timezone.now() <= self.created_at + timedelta(hours=24)

    def use(self):
        self.is_used = True
        self.save(update_fields=['is_used'])

    @classmethod
    def create_for(cls, user):
        cls.objects.filter(user=user, is_used=False).delete()
        return cls.objects.create(user=user, token=secrets.token_urlsafe(32))

    @classmethod
    def cleanup_expired(cls):
        threshold = timezone.now() - timedelta(hours=24)
        return cls.objects.filter(created_at__lte=threshold, is_used=False).delete()[0]


class UserAuthLog(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='auth_logs')
    ip = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user.email} at {self.created_at:%Y-%m-%d %H:%M}'
