from collections import Counter

from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.test import Client, override_settings
from django.test.utils import CaptureQueriesContext

from accounts.models import User
from projects.models import Project, Task


class Command(BaseCommand):
    help = 'Report database query counts for the main workspace pages.'

    def add_arguments(self, parser):
        parser.add_argument('--user', required=True, help='Email address used to open the pages.')
        parser.add_argument('--top', type=int, default=5, help='Number of repeated statements to show.')

    def handle(self, *args, **options):
        try:
            user = User.objects.get(email__iexact=options['user'])
        except User.DoesNotExist as exc:
            raise CommandError(f'User not found: {options["user"]}') from exc

        urls = ['/projects/', '/projects/ideas/', '/profile/', '/admin-panel/', '/admin-panel/users/']
        project = Project.objects.filter(owner=user).order_by('pk').first()
        if project:
            urls.append(f'/projects/{project.pk}/')
            task = Task.objects.filter(project=project).order_by('pk').first()
            if task:
                urls.append(f'/projects/tasks/{task.pk}/')

        client = Client()
        client.force_login(user)

        with override_settings(ALLOWED_HOSTS=['*']):
            for url in urls:
                client.get(url)
                with CaptureQueriesContext(connection) as context:
                    response = client.get(url)
                statements = Counter(' '.join(query['sql'].split())[:120] for query in context.captured_queries)
                self.stdout.write(f'{url} {response.status_code} queries={len(context)}')
                for sql, count in statements.most_common(options['top']):
                    if count > 1:
                        self.stdout.write(f'    {count}x {sql}')
