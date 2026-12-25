from django.core.cache import cache
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from accounts.models import User
from projects.models import Project, Subtask, Task


class QueryBudgetMixin:
    def setUp(self):
        super().setUp()
        cache.clear()
        self.user = User.objects.create_user(
            email='budget@example.com', password='StrongPass123!', first_name='Budget', last_name='User'
        )
        self.admin = User.objects.create_superuser(
            email='budget-admin@example.com', password='StrongPass123!', first_name='Budget', last_name='Admin'
        )

    def count_queries(self, url, user=None):
        user = user or self.user
        self.client.force_login(user)
        self.client.get(url)
        with CaptureQueriesContext(connection) as context:
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200, url)
        return len(context)

    def build_project(self):
        project = Project.objects.create(owner=self.user, name='Budget project')
        return project

    def add_tasks(self, project, count):
        for index in range(count):
            task = Task.objects.create(project=project, title=f'Task {index}')
            for subtask_index in range(2):
                Subtask.objects.create(task=task, title=f'Subtask {index}.{subtask_index}')


class WorkspaceQueryBudgetTests(QueryBudgetMixin, TestCase):
    def test_project_detail_query_count_is_constant(self):
        project = self.build_project()
        self.add_tasks(project, 1)
        url = reverse('projects:detail', args=[project.pk])
        baseline = self.count_queries(url)
        self.add_tasks(project, 30)
        self.assertEqual(self.count_queries(url), baseline)
        self.assertLessEqual(baseline, 8)

    def test_task_detail_query_count_is_constant(self):
        project = self.build_project()
        self.add_tasks(project, 1)
        task = project.tasks.first()
        url = reverse('projects:task_detail', args=[task.pk])
        baseline = self.count_queries(url)
        for index in range(30):
            Subtask.objects.create(task=task, title=f'Extra {index}')
        self.assertEqual(self.count_queries(url), baseline)
        self.assertLessEqual(baseline, 7)

    def test_overview_query_budget(self):
        project = self.build_project()
        self.add_tasks(project, 5)
        self.assertLessEqual(self.count_queries(reverse('projects:overview')), 11)

    def test_ideas_query_budget(self):
        self.assertLessEqual(self.count_queries(reverse('projects:ideas')), 7)

    def test_markdown_export_query_count_is_constant(self):
        project = self.build_project()
        self.add_tasks(project, 1)
        url = reverse('projects:export_markdown', args=[project.pk])
        baseline = self.count_queries(url)
        self.add_tasks(project, 30)
        self.assertEqual(self.count_queries(url), baseline)
        self.assertLessEqual(baseline, 8)


class AdminQueryBudgetTests(QueryBudgetMixin, TestCase):
    def test_dashboard_query_budget(self):
        project = self.build_project()
        self.add_tasks(project, 3)
        self.assertLessEqual(self.count_queries(reverse('admin_panel:dashboard'), self.admin), 10)

    def test_user_detail_query_budget(self):
        project = self.build_project()
        self.add_tasks(project, 3)
        url = reverse('admin_panel:user_detail', args=[self.user.pk])
        self.assertLessEqual(self.count_queries(url, self.admin), 8)

    def test_auth_logs_query_budget(self):
        self.assertLessEqual(self.count_queries(reverse('admin_panel:auth_logs'), self.admin), 7)


class PrefetchedPropertyTests(TestCase):
    def test_project_properties_do_not_query_when_prefetched(self):
        user = User.objects.create_user(
            email='prefetch@example.com', password='StrongPass123!', first_name='Pre', last_name='Fetch'
        )
        project = Project.objects.create(owner=user, name='P')
        task = Task.objects.create(project=project, title='T', completed=True)
        Subtask.objects.create(task=task, title='S', completed=True)

        loaded = Project.objects.prefetch_related('tasks__subtasks').get(pk=project.pk)
        with CaptureQueriesContext(connection) as context:
            self.assertEqual(loaded.progress, 100.0)
            self.assertEqual(loaded.status, 'Completed')
            self.assertEqual(loaded.task_count, 1)
            self.assertEqual(loaded.completed_task_count, 1)
            self.assertEqual(loaded.active_task_count, 0)
            self.assertEqual(loaded.overdue_task_count, 0)
            self.assertEqual(loaded.subtask_count, 1)
            self.assertEqual(loaded.completed_subtask_count, 1)
            loaded_task = loaded.tasks.all()[0]
            self.assertEqual(loaded_task.progress, 100.0)
            self.assertEqual(loaded_task.subtask_count, 1)
        self.assertEqual(len(context), 0)
