import json
from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from core.models import SiteConfig
from projects.models import Idea, Priority, Project, Subtask, Task
from projects.services.import_export import export_user_data, import_user_data
from projects.services.statistics import get_user_statistics

PASSWORD = 'StrongPass123!'


class ProjectModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email='owner@example.com', password=PASSWORD, first_name='Owner', last_name='One'
        )

    def test_progress_and_status(self):
        project = Project.objects.create(owner=self.user, name='Alpha')
        self.assertEqual(project.progress, 0.0)
        self.assertEqual(project.status, 'Not Started')

        task_one = Task.objects.create(project=project, title='One')
        Task.objects.create(project=project, title='Two')
        self.assertEqual(project.progress, 0.0)
        self.assertEqual(project.status, 'Not Started')

        task_one.toggle_complete()
        project.refresh_from_db()
        self.assertEqual(project.progress, 50.0)
        self.assertEqual(project.status, 'Active')

    def test_task_progress_with_and_without_subtasks(self):
        project = Project.objects.create(owner=self.user, name='Beta')
        task = Task.objects.create(project=project, title='Task')
        self.assertEqual(task.progress, 0.0)
        Subtask.objects.create(task=task, title='A')
        Subtask.objects.create(task=task, title='B')
        self.assertEqual(task.progress, 0.0)
        task.subtasks.first().toggle_complete()
        task.refresh_from_db()
        self.assertEqual(task.progress, 50.0)
        task.toggle_complete()
        self.assertEqual(task.progress, 50.0)

        empty_task = Task.objects.create(project=project, title='Empty', completed=True)
        self.assertEqual(empty_task.progress, 100.0)

    def test_overdue_detection(self):
        project = Project.objects.create(owner=self.user, name='Gamma')
        yesterday = timezone.localdate() - timedelta(days=2)
        task = Task.objects.create(project=project, title='Late', due_date=yesterday)
        self.assertTrue(task.overdue)
        self.assertEqual(task.days_overdue, 2)
        task.toggle_complete()
        self.assertFalse(task.overdue)

    def test_cascade_delete(self):
        project = Project.objects.create(owner=self.user, name='Delta')
        task = Task.objects.create(project=project, title='Task')
        Subtask.objects.create(task=task, title='Sub')
        project.delete()
        self.assertEqual(Task.objects.count(), 0)
        self.assertEqual(Subtask.objects.count(), 0)

    def test_statistics(self):
        project = Project.objects.create(owner=self.user, name='Stats')
        task = Task.objects.create(project=project, title='Task', completed=True)
        Subtask.objects.create(task=task, title='A', completed=True)
        Subtask.objects.create(task=task, title='B')
        Idea.objects.create(owner=self.user, text='Idea')
        stats = get_user_statistics(self.user)
        self.assertEqual(stats['projects'], 1)
        self.assertEqual(stats['tasks'], 1)
        self.assertEqual(stats['subtasks'], 2)
        self.assertEqual(stats['ideas'], 1)
        self.assertEqual(stats['task_completion_rate'], 100.0)
        self.assertEqual(stats['subtask_completion_rate'], 50.0)


class ProjectViewTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            email='owner@example.com', password=PASSWORD, first_name='Owner', last_name='One',
            is_email_verified=True,
        )
        self.other = User.objects.create_user(
            email='other@example.com', password=PASSWORD, first_name='Other', last_name='Two',
            is_email_verified=True,
        )
        self.client.force_login(self.user)
        self.project = Project.objects.create(owner=self.user, name='Alpha', description='First project')
        self.task = Task.objects.create(project=self.project, title='Build API', priority=Priority.HIGH)
        self.subtask = Subtask.objects.create(task=self.task, title='Write tests')

    def test_overview_requires_login(self):
        self.client.logout()
        response = self.client.get(reverse('projects:overview'))
        self.assertEqual(response.status_code, 302)

    def test_overview_lists_projects_and_stats(self):
        response = self.client.get(reverse('projects:overview'))
        self.assertContains(response, 'Alpha')
        self.assertContains(response, 'First project')

    def test_project_create(self):
        response = self.client.post(
            reverse('projects:overview'),
            {
                'action': 'create_project',
                'name': 'New project',
                'description': 'Desc',
                'author': 'Author',
                'link': 'https://example.com',
            },
        )
        project = Project.objects.get(name='New project')
        self.assertRedirects(response, reverse('projects:detail', args=[project.pk]))
        self.assertEqual(project.owner, self.user)

    def test_project_update(self):
        response = self.client.post(
            reverse('projects:update', args=[self.project.pk]),
            {'name': 'Renamed', 'description': 'Changed', 'author': '', 'link': ''},
        )
        self.assertRedirects(response, reverse('projects:detail', args=[self.project.pk]))
        self.project.refresh_from_db()
        self.assertEqual(self.project.name, 'Renamed')

    def test_project_delete_requires_matching_name(self):
        response = self.client.post(
            reverse('projects:delete', args=[self.project.pk]),
            {'confirmation': 'Wrong'},
        )
        self.assertRedirects(response, reverse('projects:detail', args=[self.project.pk]))
        self.assertTrue(Project.objects.filter(pk=self.project.pk).exists())

        response = self.client.post(
            reverse('projects:delete', args=[self.project.pk]),
            {'confirmation': 'Alpha'},
        )
        self.assertRedirects(response, reverse('projects:overview'))
        self.assertFalse(Project.objects.filter(pk=self.project.pk).exists())
        self.assertEqual(Task.objects.count(), 0)

    def test_workspace_pages_use_shared_ui_components(self):
        response = self.client.get(reverse('projects:detail', args=[self.project.pk]))
        self.assertContains(response, 'app-title-row')
        self.assertContains(response, 'app-dropdown-toggle')

        response = self.client.get(reverse('projects:task_detail', args=[self.task.pk]))
        self.assertContains(response, 'app-title-row')
        self.assertContains(response, 'app-dropdown-toggle')

    def test_other_user_cannot_access_project(self):
        other_project = Project.objects.create(owner=self.other, name='Secret')
        response = self.client.get(reverse('projects:detail', args=[other_project.pk]))
        self.assertEqual(response.status_code, 404)

    def test_other_user_cannot_access_task_or_subtask(self):
        other_project = Project.objects.create(owner=self.other, name='Secret')
        other_task = Task.objects.create(project=other_project, title='Hidden')
        other_subtask = Subtask.objects.create(task=other_task, title='Hidden sub')
        self.assertEqual(self.client.get(reverse('projects:task_detail', args=[other_task.pk])).status_code, 404)
        self.assertEqual(
            self.client.post(reverse('projects:task_toggle', args=[other_task.pk])).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(reverse('projects:subtask_toggle', args=[other_subtask.pk])).status_code,
            404,
        )

    def test_task_create_and_quick_add(self):
        response = self.client.post(
            reverse('projects:detail', args=[self.project.pk]),
            {
                'action': 'create_task',
                'title': 'Design UI',
                'description': 'Screens',
                'priority': '2',
                'due_date': '',
            },
        )
        task = Task.objects.get(title='Design UI')
        self.assertRedirects(response, reverse('projects:task_detail', args=[task.pk]))

        response = self.client.post(
            reverse('projects:quick_task', args=[self.project.pk]),
            {'title': 'Quick task', 'priority': '1', 'next': reverse('projects:detail', args=[self.project.pk])},
        )
        self.assertRedirects(response, reverse('projects:detail', args=[self.project.pk]))
        self.assertTrue(Task.objects.filter(project=self.project, title='Quick task', priority=1).exists())

    def test_task_toggle_and_delete(self):
        response = self.client.post(
            reverse('projects:task_toggle', args=[self.task.pk]),
            {'next': reverse('projects:detail', args=[self.project.pk])},
        )
        self.assertRedirects(response, reverse('projects:detail', args=[self.project.pk]))
        self.task.refresh_from_db()
        self.assertTrue(self.task.completed)
        self.assertIsNotNone(self.task.completed_at)

        response = self.client.post(
            reverse('projects:task_delete', args=[self.task.pk]),
            {'next': reverse('projects:detail', args=[self.project.pk])},
        )
        self.assertRedirects(response, reverse('projects:detail', args=[self.project.pk]))
        self.assertFalse(Task.objects.filter(pk=self.task.pk).exists())
        self.assertEqual(Subtask.objects.count(), 0)

    def test_subtask_create_quick_add_toggle_delete(self):
        response = self.client.post(
            reverse('projects:task_detail', args=[self.task.pk]),
            {'action': 'create_subtask', 'title': 'Detailed step', 'priority': '2'},
        )
        self.assertRedirects(response, reverse('projects:task_detail', args=[self.task.pk]))

        self.client.post(
            reverse('projects:quick_subtask', args=[self.task.pk]),
            {'title': 'Quick step', 'priority': '3', 'next': reverse('projects:task_detail', args=[self.task.pk])},
        )
        subtask = Subtask.objects.get(title='Quick step')

        self.client.post(
            reverse('projects:subtask_toggle', args=[subtask.pk]),
            {'next': reverse('projects:task_detail', args=[self.task.pk])},
        )
        subtask.refresh_from_db()
        self.assertTrue(subtask.completed)

        self.client.post(
            reverse('projects:subtask_delete', args=[subtask.pk]),
            {'next': reverse('projects:task_detail', args=[self.task.pk])},
        )
        self.assertFalse(Subtask.objects.filter(pk=subtask.pk).exists())

    def test_project_filters_and_search(self):
        done = Task.objects.create(project=self.project, title='Done task', completed=True)
        overdue = Task.objects.create(
            project=self.project,
            title='Overdue task',
            due_date=timezone.localdate() - timedelta(days=3),
        )
        response = self.client.get(reverse('projects:detail', args=[self.project.pk]), {'filter': 'done'})
        self.assertContains(response, 'Done task')
        self.assertNotContains(response, 'Overdue task')
        response = self.client.get(reverse('projects:detail', args=[self.project.pk]), {'filter': 'overdue'})
        self.assertContains(response, 'Overdue task')
        self.assertNotContains(response, 'Done task')
        response = self.client.get(reverse('projects:detail', args=[self.project.pk]), {'q': 'Build'})
        self.assertContains(response, 'Build API')
        self.assertNotContains(response, 'Done task')

    def test_idea_create_from_modal(self):
        response = self.client.post(
            reverse('projects:ideas'),
            {'action': 'create_idea', 'text': 'Captured from modal'},
        )
        self.assertRedirects(response, reverse('projects:ideas'))
        self.assertTrue(Idea.objects.filter(owner=self.user, text='Captured from modal').exists())

        response = self.client.get(reverse('projects:ideas'), {'new': 'idea'})
        self.assertTrue(response.context['open_idea_modal'])

    def test_ideas_crud_and_conversion(self):
        idea = Idea.objects.create(owner=self.user, text='Big idea')
        response = self.client.get(reverse('projects:ideas'))
        self.assertContains(response, 'Big idea')
        response = self.client.post(
            reverse('projects:idea_to_task', args=[idea.pk]),
            {'project_id': self.project.pk},
        )
        task = Task.objects.get(title='Big idea')
        self.assertRedirects(response, reverse('projects:task_detail', args=[task.pk]))
        self.assertFalse(Idea.objects.filter(pk=idea.pk).exists())

        idea = Idea.objects.create(owner=self.user, text='Project idea')
        response = self.client.post(reverse('projects:idea_to_project', args=[idea.pk]))
        project = Project.objects.get(name='Project idea')
        self.assertRedirects(response, reverse('projects:detail', args=[project.pk]))
        self.assertFalse(Idea.objects.filter(pk=idea.pk).exists())

    def test_other_user_cannot_delete_idea(self):
        idea = Idea.objects.create(owner=self.other, text='Private')
        response = self.client.post(reverse('projects:idea_delete', args=[idea.pk]))
        self.assertEqual(response.status_code, 404)
        self.assertTrue(Idea.objects.filter(pk=idea.pk).exists())

    def test_search_api(self):
        response = self.client.get(reverse('projects:search'), {'q': 'Build'})
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        labels = [group['label'] for group in payload['groups']]
        self.assertIn('Tasks', labels)

    def test_search_api_ignores_short_query(self):
        response = self.client.get(reverse('projects:search'), {'q': 'a'})
        self.assertEqual(response.json()['groups'], [])

    def test_export_and_import_json(self):
        export_response = self.client.get(reverse('projects:export'))
        self.assertEqual(export_response.status_code, 200)
        payload = json.loads(export_response.content)
        self.assertEqual(len(payload['projects']), 1)
        self.assertEqual(payload['projects'][0]['name'], 'Alpha')
        self.assertEqual(len(payload['projects'][0]['tasks']), 1)
        self.assertEqual(len(payload['projects'][0]['tasks'][0]['subtasks']), 1)

        imported = {
            'projects': [
                {
                    'name': 'Imported',
                    'description': 'From file',
                    'author': 'Importer',
                    'link': '',
                    'tasks': [
                        {
                            'title': 'Imported task',
                            'description': '',
                            'priority': 1,
                            'completed': False,
                            'due_date': None,
                            'subtasks': [{'title': 'Imported sub', 'priority': 2, 'completed': True}],
                        }
                    ],
                }
            ],
            'ideas': [{'text': 'Imported idea'}],
        }
        response = self.client.post(
            reverse('projects:import'),
            data=json.dumps(imported),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()['success'])
        self.assertFalse(Project.objects.filter(name='Alpha').exists())
        self.assertTrue(Project.objects.filter(name='Imported').exists())
        self.assertEqual(Task.objects.count(), 1)
        self.assertEqual(Subtask.objects.count(), 1)
        self.assertEqual(Idea.objects.count(), 1)

    def test_invalid_import_keeps_existing_data(self):
        response = self.client.post(
            reverse('projects:import'),
            data=json.dumps({'projects': 'broken', 'ideas': []}),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertTrue(Project.objects.filter(pk=self.project.pk).exists())

    def test_invalid_json_returns_error(self):
        response = self.client.post(
            reverse('projects:import'),
            data='{not json',
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()['success'])

    def test_markdown_export(self):
        response = self.client.get(reverse('projects:export_markdown', args=[self.project.pk]))
        self.assertEqual(response.status_code, 200)
        content = response.content.decode()
        self.assertIn('# Alpha', content)
        self.assertIn('Build API', content)
        self.assertIn('Write tests', content)
        self.assertIn('attachment;', response['Content-Disposition'])


class ImportServiceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email='owner@example.com', password=PASSWORD, first_name='Owner', last_name='One'
        )

    def test_export_format(self):
        project = Project.objects.create(owner=self.user, name='Alpha')
        Task.objects.create(project=project, title='Task')
        data = export_user_data(self.user)
        self.assertEqual(data['_metadata']['application'], 'smart-project-manager-web')
        self.assertEqual(data['projects'][0]['tasks'][0]['title'], 'Task')

    def test_import_desktop_flat_format(self):
        data = {
            'projects': {'p1': {'id': 'p1', 'name': 'Flat', 'description': None, 'tasks': ['t1']}},
            'tasks': {'t1': {'title': 'Flat task', 'project_id': 'p1', 'priority': 1, 'completed': False, 'subtasks': ['s1']}},
            'subtasks': {'s1': {'title': 'Flat sub', 'priority': 2, 'completed': True}},
            'ideas': {'i1': {'text': 'Flat idea'}},
        }
        summary = import_user_data(self.user, data)
        self.assertEqual(summary['projects'], 1)
        self.assertEqual(summary['tasks'], 1)
        self.assertEqual(summary['subtasks'], 1)
        self.assertEqual(summary['ideas'], 1)
        self.assertEqual(Project.objects.get().name, 'Flat')
        self.assertTrue(Subtask.objects.get().completed)

    def test_import_replaces_previous_data(self):
        old = Project.objects.create(owner=self.user, name='Old')
        Idea.objects.create(owner=self.user, text='Old idea')
        import_user_data(self.user, {'projects': [], 'ideas': []})
        self.assertFalse(Project.objects.filter(pk=old.pk).exists())
        self.assertEqual(Idea.objects.count(), 0)

    def test_import_normalizes_invalid_priority_and_due_date(self):
        import_user_data(
            self.user,
            {
                'projects': [
                    {
                        'name': 'P',
                        'tasks': [{'title': 'T', 'priority': 99, 'due_date': 'not-a-date', 'subtasks': []}],
                    }
                ],
                'ideas': [],
            },
        )
        task = Task.objects.get()
        self.assertEqual(task.priority, Priority.LOW)
        self.assertIsNone(task.due_date)

    def test_import_rejects_unsafe_links(self):
        import_user_data(
            self.user,
            {
                'projects': [
                    {'name': 'Unsafe', 'link': 'javascript:alert(1)'},
                    {'name': 'Safe', 'link': 'https://example.com/path'},
                ],
                'ideas': [],
            },
        )
        self.assertEqual(Project.objects.get(name='Unsafe').link, '')
        self.assertEqual(Project.objects.get(name='Safe').link, 'https://example.com/path')
