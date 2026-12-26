# Operations

Runbook for a deployed instance. Commands assume the systemd layout from `DEPLOYMENT.md`; replace paths for containers.

## Daily checks

```bash
curl -fsS http://127.0.0.1:8000/health/ready/
sudo systemctl status spm
sudo journalctl -u spm --since "24 hours ago" -p warning
df -h /srv/spm
```

Expected: readiness returns `{"status": "ok", "database": "ok", "cache": "ok"}`. A 503 means the database or the cache is unavailable; the response names the failing component. The health endpoints are exempt from HTTPS redirection and accept loopback hosts, so the command works behind TLS termination.

## Health endpoints

| Endpoint | Meaning | Action on failure |
|---|---|---|
| `/health/` | Process is alive | Restart the service; check the unit status |
| `/health/ready/` | Database and cache respond | Check PostgreSQL, disk space and cache path permissions |

Do not use `/health/ready/` as a liveness probe. A slow database would cause unnecessary restarts.

## Logs

Logs go to stdout, which means the systemd journal or the container log driver.

- `LOG_LEVEL` controls application loggers and the root logger.
- `LOG_FORMAT=json` emits one JSON object per line with `level`, `time`, `logger`, `request_id` and `message`.
- `X-Request-ID` is returned to the client and stored in every log record for that request. Supply your own identifier in the request header to correlate proxy and application logs.
- `django.request` logs server errors at warning level. `django.security` logs security events.
- Sign-in history is stored in the database and visible in the admin panel under Authentication log, not only in the process log.

Retention:

```bash
sudo journalctl --vacuum-time=30d
```

For containers, configure the log driver limits, for example `--log-opt max-size=20m --log-opt max-file=5`.

## Backup

Application-level backup, portable between SQLite and PostgreSQL:

```bash
sudo -u spm /srv/spm/.venv/bin/python /srv/spm/manage.py backup \
    --output /var/backups/spm/spm-$(date +%F).json --media
```

The command writes a JSON fixture with natural keys and, with `--media`, a sibling `-media.tar.gz`. The JSON payload is validated before it is written and the file is replaced atomically.

Database-native backup for PostgreSQL, preferred for large installations:

```bash
sudo -u postgres pg_dump --format=custom --no-owner \
    smart_project_manager_db > /var/backups/spm/spm-$(date +%F).dump
```

Container equivalents:

```bash
docker compose -f docker-compose.prod.yml exec -T web \
    python manage.py backup --output /app/data/spm-backup.json
docker compose -f docker-compose.prod.yml exec -T db \
    pg_dump -U postgres -Fc smart_project_manager_db > spm-$(date +%F).dump
```

Back up `.env` separately with restrictive permissions. It contains `SECRET_KEY` and SMTP credentials; without the same key, outstanding password reset and email verification links stop working after a restore.

Retention suggestion: 7 daily, 4 weekly, 12 monthly copies, stored outside the application host. Test a restore quarterly.

## Restore

```bash
sudo systemctl stop spm
sudo -u spm /srv/spm/.venv/bin/python /srv/spm/manage.py restore \
    /var/backups/spm/spm-2026-12-01.json --yes --media
sudo systemctl start spm
curl -fsS http://127.0.0.1:8000/health/ready/
```

Behaviour:

- `--yes` is mandatory; without it the command refuses to touch existing data.
- The current database is exported to `<backup>-pre-restore.json` before the flush.
- The JSON must be a list of records; invalid files are rejected before anything is deleted.
- Media archives are validated against path traversal and extracted with the `data` filter.

PostgreSQL restore:

```bash
sudo systemctl stop spm
sudo -u postgres dropdb smart_project_manager_db
sudo -u postgres createdb -O postgres smart_project_manager_db
sudo -u postgres pg_restore --no-owner -d smart_project_manager_db /var/backups/spm/spm-2026-12-01.dump
sudo systemctl start spm
```

## Upgrades

1. Announce a maintenance window for major upgrades.
2. Take a database backup and a copy of `.env`.
3. Deploy the new tag.
4. Run `migrate` and `collectstatic`.
5. Start the service.
6. Check `/health/ready/` and sign in with a test account.
7. Review the journal for new warnings.

If the release notes list a destructive migration, keep the pre-upgrade backup until the new version has been verified in production.

## Rollback

Application rollback without a database change:

```bash
sudo systemctl stop spm
sudo -u spm git -C /srv/spm checkout v1.1.0
sudo -u spm /srv/spm/.venv/bin/pip install -r /srv/spm/requirements.txt
sudo systemctl start spm
```

If the newer release applied migrations that the older code cannot read, restore the pre-upgrade backup before starting the older release.

## Secret rotation

`SECRET_KEY` signs password reset tokens and CSRF-related values.

1. Generate a new key.
2. Update `.env`.
3. Restart the service.
4. Expect all users to sign in again, and all outstanding password reset and verification links to become invalid.
5. Notify users if the rotation follows an incident.

SMTP and database credentials are read only at process start; restart after changing them.

## Account and access operations

- Create the first administrator with `manage.py createsuperuser` or the `DJANGO_SUPERUSER_*` variables on first container start.
- Disable a compromised account from the admin panel or with:

```bash
.venv/bin/python manage.py shell -c "from accounts.models import User; User.objects.filter(email='user@example.com').update(is_active=False)"
```

- The admin panel refuses to disable or delete the current superuser and refuses to delete any superuser.
- Clear the authentication log from the admin panel; the action is irreversible and is not covered by the database backup retention unless a backup exists.

## Throttling and cache

Sign-in throttling uses cache keys derived from the client IP and the email address, with a 15-minute window. Two-factor failures use a key per user and IP.

Reset all counters during a lockout investigation:

```bash
.venv/bin/python manage.py shell -c "from django.core.cache import cache; cache.clear()"
```

Reset a single address by deleting keys with the `login_attempts_` prefix. With Redis, flush the dedicated database:

```bash
docker compose exec cache redis-cli -n 1 FLUSHDB
```

With the file backend, stop the service and delete the cache directory.

## Common failures

| Symptom | Likely cause | Fix |
|---|---|---|
| 502 from the proxy | Gunicorn not listening | `systemctl status spm`, check bind address and port |
| `DisallowedHost` | Host missing from `ALLOWED_HOSTS` | Add the exact host name, restart |
| 403 on forms | `CSRF_TRUSTED_ORIGINS` missing or proxy scheme wrong | Set the HTTPS origin and `X-Forwarded-Proto` |
| Static files 404 after upgrade | `collectstatic` not executed | Run it and restart |
| Readiness 503, `database: error` | PostgreSQL down, wrong credentials or locked SQLite | Check the database and `DB_*` variables |
| Readiness 503, `cache: error` | Cache directory not writable or Redis down | Fix permissions or the `CACHE_URL` value |
| `database is locked` | Concurrent SQLite writers | Reduce workers or move to PostgreSQL |
| Login says too many attempts | Throttle counters | Wait 15 minutes or clear the cache keys |
| Emails not delivered | `EMAIL_ON=False` or SMTP rejected | Check the journal for SMTP errors |

## Performance checks

```bash
.venv/bin/python manage.py query_report --user admin@example.com
```

The report prints query counts and repeated statements for the main pages. Compare against the budgets in `docs/ARCHITECTURE.md`. A rising count after a change usually means a missing eager load in `projects/selectors.py`.

Scaling guidance:

- Keep Gunicorn workers at two to four per CPU core, `GUNICORN_TIMEOUT=60`.
- Use PostgreSQL beyond a handful of concurrent writers.
- Use a shared cache backend when more than one worker or host is active.
- Put a reverse proxy in front for TLS, request limits and static offload if needed.

## Incident response

1. Preserve logs and the current database backup.
2. Rotate `SECRET_KEY` and any SMTP or database credentials that may be exposed.
3. Disable affected accounts and review the Authentication log for IP addresses and clients.
4. Verify `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `TRUST_X_FORWARDED_FOR` and that the proxy overwrites forwarding headers.
5. Apply the fix from a tagged release and record it in `CHANGELOG.md`.
6. Report application vulnerabilities through GitHub Security Advisories as described in `SECURITY.md`.
