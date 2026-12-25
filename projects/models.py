from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone


class Priority(models.IntegerChoices):
    HIGH = 1, 'High'
    MEDIUM = 2, 'Medium'
    LOW = 3, 'Low'


def calculate_progress(total, completed):
    if not total:
        return 0.0
    return round(completed / total * 100, 1)


class Project(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='projects')
    name = models.CharField(max_length=100, db_index=True)
    description = models.TextField(max_length=2000, blank=True, default='')
    author = models.CharField(max_length=50, blank=True, default='')
    link = models.URLField(max_length=500, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['created_at']
        indexes = [
            models.Index(fields=['owner', 'created_at']),
            models.Index(fields=['owner', '-updated_at']),
        ]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse('projects:detail', kwargs={'pk': self.pk})

    @property
    def progress(self):
        tasks = list(self.tasks.all())
        if not tasks:
            return 0.0
        completed = sum(1 for task in tasks if task.completed)
        return calculate_progress(len(tasks), completed)

    @property
    def status(self):
        progress = self.progress
        if progress >= 100:
            return 'Completed'
        if progress > 70:
            return 'In Progress'
        if progress > 30:
            return 'Active'
        if progress > 0:
            return 'Started'
        return 'Not Started'

    @property
    def status_slug(self):
        return self.status.lower().replace(' ', '-')

    @property
    def task_count(self):
        return len(list(self.tasks.all()))

    @property
    def completed_task_count(self):
        return sum(1 for task in self.tasks.all() if task.completed)

    @property
    def active_task_count(self):
        return sum(1 for task in self.tasks.all() if not task.completed)

    @property
    def overdue_task_count(self):
        today = timezone.localdate()
        return sum(1 for task in self.tasks.all() if task.is_overdue(today))

    @property
    def subtask_count(self):
        return sum(task.subtask_count for task in self.tasks.all())

    @property
    def completed_subtask_count(self):
        return sum(task.completed_subtask_count for task in self.tasks.all())


class Task(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='tasks')
    title = models.CharField(max_length=100, db_index=True)
    description = models.TextField(max_length=2000, blank=True, default='')
    priority = models.IntegerField(choices=Priority.choices, default=Priority.LOW)
    due_date = models.DateField(null=True, blank=True)
    completed = models.BooleanField(default=False)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['created_at']
        indexes = [
            models.Index(fields=['project', 'created_at']),
            models.Index(fields=['project', 'completed']),
            models.Index(fields=['due_date']),
        ]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse('projects:task_detail', kwargs={'pk': self.pk})

    @property
    def priority_label(self):
        return Priority(self.priority).label

    @property
    def priority_slug(self):
        return Priority(self.priority).label.lower()

    def is_overdue(self, today=None):
        today = today or timezone.localdate()
        return bool(self.due_date and not self.completed and self.due_date < today)

    @property
    def overdue(self):
        return self.is_overdue()

    @property
    def days_overdue(self):
        if not self.overdue:
            return 0
        return (timezone.localdate() - self.due_date).days

    @property
    def subtask_count(self):
        return len(list(self.subtasks.all()))

    @property
    def completed_subtask_count(self):
        return sum(1 for subtask in self.subtasks.all() if subtask.completed)

    @property
    def progress(self):
        subtasks = list(self.subtasks.all())
        if not subtasks:
            return 100.0 if self.completed else 0.0
        completed = sum(1 for subtask in subtasks if subtask.completed)
        return calculate_progress(len(subtasks), completed)

    def toggle_complete(self):
        self.completed = not self.completed
        self.completed_at = timezone.now() if self.completed else None
        self.save(update_fields=['completed', 'completed_at', 'updated_at'])


class Subtask(models.Model):
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='subtasks')
    title = models.CharField(max_length=100, db_index=True)
    priority = models.IntegerField(choices=Priority.choices, default=Priority.LOW)
    completed = models.BooleanField(default=False)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['created_at']
        indexes = [
            models.Index(fields=['task', 'created_at']),
            models.Index(fields=['task', 'completed']),
        ]

    def __str__(self):
        return self.title

    @property
    def priority_label(self):
        return Priority(self.priority).label

    @property
    def priority_slug(self):
        return Priority(self.priority).label.lower()

    def toggle_complete(self):
        self.completed = not self.completed
        self.completed_at = timezone.now() if self.completed else None
        self.save(update_fields=['completed', 'completed_at', 'updated_at'])


class Idea(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='ideas')
    text = models.CharField(max_length=500)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['owner', '-created_at']),
        ]

    def __str__(self):
        return self.text
