from django.core.cache import cache
from django.db import models


class SingletonModel(models.Model):
    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)
        cache.delete('site_config_cache')

    def delete(self, *args, **kwargs):
        cache.delete('site_config_cache')
        return super().delete(*args, **kwargs)

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class SiteConfig(SingletonModel):
    name = models.CharField(max_length=100, default='Smart Project Manager')
    description = models.TextField(
        default=(
            'Hierarchical project and task management for teams and individuals. '
            'Organize projects, tasks, subtasks and ideas in a single workspace.'
        )
    )
    email = models.EmailField(default='', blank=True)
    registration_enabled = models.BooleanField(default=True)
    email_verification_enabled = models.BooleanField(default=False)
    two_factor_enabled = models.BooleanField(default=False)
    password_reset_enabled = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Site configuration'
        verbose_name_plural = 'Site configuration'

    def __str__(self):
        return self.name
