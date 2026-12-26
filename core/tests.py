import io
import re
import tarfile
import tempfile
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, TransactionTestCase, override_settings
from django.urls import reverse

from accounts.models import User
from core.hosts import with_probe_hosts
from core.management.commands.restore import safe_extract
from projects.models import Project, Subtask, Task


class SecurityHeaderTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email='headers@example.com', password='StrongPass123!', first_name='Header', last_name='User'
        )

    def test_csp_header_with_nonce(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse('projects:overview'))
        policy = response['Content-Security-Policy']
        self.assertIn("default-src 'self'", policy)
        self.assertIn("frame-ancestors 'none'", policy)
        self.assertIn("object-src 'none'", policy)
        match = re.search(r"'nonce-([A-Za-z0-9_-]+)'", policy)
        self.assertIsNotNone(match)
        self.assertIn(f'nonce="{match.group(1)}"', response.content.decode())

    def test_permissions_policy_header(self):
        response = self.client.get(reverse('accounts:login'))
        self.assertIn('camera=()', response['Permissions-Policy'])
        self.assertIn('geolocation=()', response['Permissions-Policy'])

    def test_django_admin_keeps_working_without_csp(self):
        admin = User.objects.create_superuser(
            email='admin@example.com', password='StrongPass123!', first_name='Admin', last_name='Root'
        )
        self.client.force_login(admin)
        response = self.client.get('/admin/')
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('Content-Security-Policy', response)


class ReadinessTests(TestCase):
    def test_ready_reports_database_and_cache(self):
        response = self.client.get(reverse('health_ready'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'status': 'ok', 'database': 'ok', 'cache': 'ok'})

    def test_liveness_does_not_touch_the_database(self):
        with patch('core.views.connection.cursor', side_effect=RuntimeError('offline')):
            response = self.client.get(reverse('health'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'status': 'ok'})

    def test_ready_fails_when_database_is_unavailable(self):
        with patch('core.views.connection.cursor', side_effect=RuntimeError('offline')):
            response = self.client.get(reverse('health_ready'))
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()['database'], 'error')

    def test_ready_fails_when_cache_is_unavailable(self):
        with patch('core.views.cache.set', side_effect=RuntimeError('offline')):
            response = self.client.get(reverse('health_ready'))
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()['cache'], 'error')


class BackupCommandTests(TransactionTestCase):
    def test_backup_and_restore_round_trip(self):
        user = User.objects.create_user(
            email='backup@example.com', password='StrongPass123!', first_name='Backup', last_name='User'
        )
        project = Project.objects.create(owner=user, name='Backup project')
        task = Task.objects.create(project=project, title='Backup task')
        Subtask.objects.create(task=task, title='Backup subtask')

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'backup.json'
            call_command('backup', output=str(path), stdout=StringIO())
            self.assertTrue(path.exists())

            Project.objects.all().delete()
            self.assertFalse(Project.objects.exists())

            call_command('restore', str(path), yes=True, stdout=StringIO())
            self.assertTrue(Project.objects.filter(name='Backup project').exists())
            self.assertEqual(Subtask.objects.count(), 1)

    def test_restore_requires_confirmation(self):
        with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False) as handle:
            handle.write('[]')
            path = handle.name
        try:
            with self.assertRaises(CommandError):
                call_command('restore', path, stdout=StringIO())
        finally:
            Path(path).unlink(missing_ok=True)

    def test_safe_extract_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / 'media.tar.gz'
            with tarfile.open(archive, 'w:gz') as tar:
                info = tarfile.TarInfo('../escape.txt')
                payload = b'x'
                info.size = len(payload)
                tar.addfile(info, io.BytesIO(payload))
            with self.assertRaises(CommandError):
                safe_extract(archive, Path(directory) / 'target')
            self.assertFalse((Path(directory) / 'escape.txt').exists())


class HealthProbeDeploymentTests(TestCase):
    def test_probe_hosts_are_always_allowed(self):
        hosts = with_probe_hosts(['projects.example.com'])
        self.assertIn('projects.example.com', hosts)
        self.assertIn('127.0.0.1', hosts)
        self.assertIn('localhost', hosts)

    def test_probe_hosts_are_not_duplicated(self):
        hosts = with_probe_hosts(['127.0.0.1', 'localhost'])
        self.assertEqual(hosts, ['127.0.0.1', 'localhost'])

    @override_settings(
        SECURE_SSL_REDIRECT=True,
        ALLOWED_HOSTS=['projects.example.com', '127.0.0.1', 'localhost'],
    )
    def test_health_endpoints_bypass_https_redirect_for_loopback(self):
        for name in ('health', 'health_ready'):
            response = self.client.get(reverse(name), HTTP_HOST='127.0.0.1:8000')
            self.assertEqual(response.status_code, 200, name)
            self.assertFalse(response.get('Location'), name)

    @override_settings(
        SECURE_SSL_REDIRECT=True,
        ALLOWED_HOSTS=['projects.example.com', '127.0.0.1', 'localhost'],
    )
    def test_application_still_redirects_to_https(self):
        response = self.client.get(reverse('accounts:login'), HTTP_HOST='projects.example.com')
        self.assertEqual(response.status_code, 301)
        self.assertEqual(response['Location'], 'https://projects.example.com/login/')
