from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from accounts.models import User, UserAuthLog
from core.models import SiteConfig
from projects.models import Idea, Project, Subtask, Task

PASSWORD = 'StrongPass123!'


class AdminPanelAccessTests(TestCase):
    def setUp(self):
        cache.clear()
        self.admin = User.objects.create_superuser(
            email='admin@example.com', password=PASSWORD, first_name='Admin', last_name='Root'
        )
        self.user = User.objects.create_user(
            email='user@example.com', password=PASSWORD, first_name='Plain', last_name='User'
        )

    def test_anonymous_redirected_to_login(self):
        response = self.client.get(reverse('admin_panel:dashboard'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response['Location'])

    def test_regular_user_denied(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse('admin_panel:dashboard'))
        self.assertRedirects(response, reverse('projects:overview'))

    def test_superuser_can_open_dashboard(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse('admin_panel:dashboard'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Admin panel')

    def test_health_endpoint(self):
        response = self.client.get(reverse('health'))
        self.assertEqual(response.json(), {'status': 'ok'})


class SiteConfigTests(TestCase):
    def setUp(self):
        cache.clear()
        self.admin = User.objects.create_superuser(
            email='admin@example.com', password=PASSWORD, first_name='Admin', last_name='Root'
        )
        self.client.force_login(self.admin)

    def test_update_switches(self):
        response = self.client.post(
            reverse('admin_panel:site_config'),
            {
                'name': 'Custom Name',
                'description': 'Custom description',
                'email': 'support@example.com',
                'registration_enabled': 'on',
                'email_verification_enabled': 'on',
                'two_factor_enabled': 'on',
                'password_reset_enabled': 'on',
            },
        )
        self.assertRedirects(response, reverse('admin_panel:site_config'))
        config = SiteConfig.load()
        self.assertEqual(config.name, 'Custom Name')
        self.assertTrue(config.registration_enabled)
        self.assertTrue(config.email_verification_enabled)
        self.assertTrue(config.two_factor_enabled)
        self.assertTrue(config.password_reset_enabled)

    def test_switches_can_be_disabled(self):
        config = SiteConfig.load()
        config.two_factor_enabled = True
        config.save()
        self.client.post(
            reverse('admin_panel:site_config'),
            {
                'name': 'Custom Name',
                'description': 'Custom description',
                'email': '',
            },
        )
        config.refresh_from_db()
        self.assertFalse(config.two_factor_enabled)
        self.assertFalse(config.email_verification_enabled)


class UserAdministrationTests(TestCase):
    def setUp(self):
        cache.clear()
        self.admin = User.objects.create_superuser(
            email='admin@example.com', password=PASSWORD, first_name='Admin', last_name='Root'
        )
        self.user = User.objects.create_user(
            email='user@example.com', password=PASSWORD, first_name='Plain', last_name='User'
        )
        self.client.force_login(self.admin)

    def test_user_list_and_detail(self):
        response = self.client.get(reverse('admin_panel:users'))
        self.assertContains(response, 'user@example.com')
        response = self.client.get(reverse('admin_panel:user_detail', args=[self.user.pk]))
        self.assertContains(response, 'Plain User')

    def test_toggle_user(self):
        response = self.client.post(reverse('admin_panel:user_toggle', args=[self.user.pk]))
        self.assertRedirects(response, reverse('admin_panel:user_detail', args=[self.user.pk]))
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)

    def test_cannot_disable_self(self):
        response = self.client.post(reverse('admin_panel:user_toggle', args=[self.admin.pk]))
        self.assertRedirects(response, reverse('admin_panel:user_detail', args=[self.admin.pk]))
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)

    def test_delete_user_cascades(self):
        project = Project.objects.create(owner=self.user, name='Owned')
        Task.objects.create(project=project, title='Task')
        Idea.objects.create(owner=self.user, text='Idea')
        response = self.client.post(reverse('admin_panel:user_delete', args=[self.user.pk]))
        self.assertRedirects(response, reverse('admin_panel:users'))
        self.assertFalse(User.objects.filter(pk=self.user.pk).exists())
        self.assertEqual(Project.objects.count(), 0)
        self.assertEqual(Idea.objects.count(), 0)

    def test_cannot_delete_superuser_or_self(self):
        response = self.client.post(reverse('admin_panel:user_delete', args=[self.admin.pk]))
        self.assertRedirects(response, reverse('admin_panel:user_detail', args=[self.admin.pk]))
        self.assertTrue(User.objects.filter(pk=self.admin.pk).exists())

    def test_auth_log_list_and_clear(self):
        UserAuthLog.objects.create(user=self.user, ip='127.0.0.1', user_agent='Test')
        response = self.client.get(reverse('admin_panel:auth_logs'))
        self.assertContains(response, '127.0.0.1')
        response = self.client.post(reverse('admin_panel:auth_log_clear'))
        self.assertRedirects(response, reverse('admin_panel:auth_logs'))
        self.assertEqual(UserAuthLog.objects.count(), 0)

    def test_dashboard_counters(self):
        project = Project.objects.create(owner=self.user, name='P')
        task = Task.objects.create(project=project, title='T')
        Subtask.objects.create(task=task, title='S')
        response = self.client.get(reverse('admin_panel:dashboard'))
        self.assertEqual(response.context['project_count'], 1)
        self.assertEqual(response.context['task_count'], 1)
        self.assertEqual(response.context['subtask_count'], 1)
