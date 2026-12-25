from django.contrib import admin

from projects.models import Idea, Project, Subtask, Task


class SubtaskInline(admin.TabularInline):
    model = Subtask
    extra = 0


class TaskInline(admin.TabularInline):
    model = Task
    extra = 0


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ('name', 'owner', 'author', 'created_at', 'updated_at')
    search_fields = ('name', 'owner__email', 'author')
    list_filter = ('created_at',)
    inlines = [TaskInline]


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ('title', 'project', 'priority', 'completed', 'due_date', 'created_at')
    search_fields = ('title', 'project__name', 'project__owner__email')
    list_filter = ('priority', 'completed')
    inlines = [SubtaskInline]


@admin.register(Subtask)
class SubtaskAdmin(admin.ModelAdmin):
    list_display = ('title', 'task', 'priority', 'completed')
    search_fields = ('title', 'task__title')
    list_filter = ('priority', 'completed')


@admin.register(Idea)
class IdeaAdmin(admin.ModelAdmin):
    list_display = ('text', 'owner', 'created_at')
    search_fields = ('text', 'owner__email')
