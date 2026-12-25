import json
import os
import tarfile
from datetime import datetime
from io import StringIO
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

EXCLUDED_APPS = ['contenttypes', 'auth.Permission', 'sessions.Session', 'admin.LogEntry']


def default_backup_path():
    stamp = datetime.now().strftime('%Y%m%d-%H%M%S')
    return Path(settings.BASE_DIR) / 'backups' / f'spm-{stamp}.json'


def atomic_write(path, content):
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(content, encoding='utf-8')
    os.replace(tmp, path)


class Command(BaseCommand):
    help = 'Write a portable JSON backup and optionally archive uploaded media.'

    def add_arguments(self, parser):
        parser.add_argument('--output', default='', help='Destination JSON file.')
        parser.add_argument('--media', action='store_true', help='Archive MEDIA_ROOT next to the JSON file.')

    def handle(self, *args, **options):
        output = Path(options['output']).expanduser() if options['output'] else default_backup_path()
        output.parent.mkdir(parents=True, exist_ok=True)

        buffer = StringIO()
        call_command(
            'dumpdata',
            exclude=EXCLUDED_APPS,
            natural_foreign=True,
            natural_primary=True,
            indent=2,
            stdout=buffer,
        )
        payload = buffer.getvalue()
        try:
            json.loads(payload)
        except json.JSONDecodeError as exc:
            raise CommandError(f'Backup payload is not valid JSON: {exc}') from exc

        atomic_write(output, payload)
        self.stdout.write(self.style.SUCCESS(f'Backup written to {output}'))

        if options['media']:
            media_root = Path(settings.MEDIA_ROOT)
            if not media_root.exists():
                self.stdout.write(self.style.WARNING(f'Media directory does not exist, skipped: {media_root}'))
                return
            archive = output.with_name(output.name.replace('.json', '-media.tar.gz'))
            tmp = archive.with_name(archive.name + '.tmp')
            with tarfile.open(tmp, 'w:gz') as tar:
                tar.add(media_root, arcname='media')
            os.replace(tmp, archive)
            self.stdout.write(self.style.SUCCESS(f'Media archive written to {archive}'))
