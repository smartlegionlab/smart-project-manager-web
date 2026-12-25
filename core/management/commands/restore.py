import json
import os
import tarfile
from io import StringIO
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError


def safe_extract(archive, target):
    target = Path(target).resolve()
    target.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive) as tar:
        for member in tar.getmembers():
            destination = (target / member.name).resolve()
            if destination != target and target not in destination.parents:
                raise CommandError(f'Unsafe path in media archive: {member.name}')
        tar.extractall(target, filter='data')


class Command(BaseCommand):
    help = 'Replace the current database with a JSON backup created by the backup command.'

    def add_arguments(self, parser):
        parser.add_argument('path', help='JSON backup file.')
        parser.add_argument('--yes', action='store_true', help='Confirm that the current data is replaced.')
        parser.add_argument('--media', action='store_true', help='Restore the sibling media archive when present.')

    def handle(self, *args, **options):
        path = Path(options['path']).expanduser()
        if not path.exists():
            raise CommandError(f'Backup file does not exist: {path}')
        if not options['yes']:
            raise CommandError('This command replaces all current data. Re-run with --yes to confirm.')

        try:
            with path.open(encoding='utf-8') as handle:
                payload = json.load(handle)
        except (OSError, json.JSONDecodeError) as exc:
            raise CommandError(f'Cannot read backup file: {exc}') from exc
        if not isinstance(payload, list):
            raise CommandError('Backup file must contain a JSON list of records.')

        safety = path.with_name(path.stem + '-pre-restore.json')
        buffer = StringIO()
        call_command(
            'dumpdata',
            exclude=['contenttypes', 'auth.Permission', 'sessions.Session', 'admin.LogEntry'],
            natural_foreign=True,
            natural_primary=True,
            stdout=buffer,
        )
        safety.write_text(buffer.getvalue(), encoding='utf-8')
        self.stdout.write(self.style.WARNING(f'Current data saved to {safety}'))

        call_command('flush', interactive=False, verbosity=0)
        call_command('loaddata', str(path), verbosity=1)
        self.stdout.write(self.style.SUCCESS(f'Data restored from {path}'))

        archive = path.with_name(path.name.replace('.json', '-media.tar.gz'))
        if options['media']:
            if not archive.exists():
                raise CommandError(f'Media archive not found: {archive}')
            safe_extract(archive, settings.MEDIA_ROOT)
            self.stdout.write(self.style.SUCCESS(f'Media restored from {archive}'))
