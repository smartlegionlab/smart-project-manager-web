# Smart Project Manager Web

[![GitHub top language](https://img.shields.io/github/languages/top/smartlegionlab/smart-project-manager-web)](https://github.com/smartlegionlab/smart-project-manager-web)
[![GitHub license](https://img.shields.io/github/license/smartlegionlab/smart-project-manager-web)](https://github.com/smartlegionlab/smart-project-manager-web/blob/master/LICENSE)
[![GitHub release](https://img.shields.io/github/v/release/smartlegionlab/smart-project-manager-web)](https://github.com/smartlegionlab/smart-project-manager-web/releases)
[![Tests](https://github.com/smartlegionlab/smart-project-manager-web/actions/workflows/tests.yml/badge.svg)](https://github.com/smartlegionlab/smart-project-manager-web/actions/workflows/tests.yml)
[![Python](https://img.shields.io/badge/python-3.12-blue?logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/django-5.2-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![GitHub stars](https://img.shields.io/github/stars/smartlegionlab/smart-project-manager-web?style=social)](https://github.com/smartlegionlab/smart-project-manager-web/stargazers)
[![GitHub forks](https://img.shields.io/github/forks/smartlegionlab/smart-project-manager-web?style=social)](https://github.com/smartlegionlab/smart-project-manager-web/network/members)

**Repository:** [github.com/smartlegionlab/smart-project-manager-web](https://github.com/smartlegionlab/smart-project-manager-web)

**Issues:** [github.com/smartlegionlab/smart-project-manager-web/issues](https://github.com/smartlegionlab/smart-project-manager-web/issues)

**Releases:** [github.com/smartlegionlab/smart-project-manager-web/releases](https://github.com/smartlegionlab/smart-project-manager-web/releases)

Web application for hierarchical project and task management. It is the server-rendered counterpart of the Smart Project Manager desktop application and adds multi-user accounts, administrative controls and optional security features.

The interface is fully in English and uses a dark UIkit 3 theme. The backend is Django 5.2 with a server-rendered architecture and progressive JavaScript enhancement.

## Documentation

| Document | Contents |
|---|---|
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | systemd, Nginx, Caddy, Docker, PostgreSQL, cache, upgrades and rollback |
| [docs/PRODUCTION_CHECKLIST.md](docs/PRODUCTION_CHECKLIST.md) | pre-flight checklist, verification steps and operator responsibilities |
| [docs/OPERATIONS.md](docs/OPERATIONS.md) | health checks, logs, backup and restore, secret rotation, incident response |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | data model, request flow, query budgets and security model |
| [SECURITY.md](SECURITY.md) | vulnerability reporting and deployment hardening |

### Related projects

| Project | Description |
|---------|-------------|
| [Smart Project Manager](https://github.com/smartlegionlab/smart-project-manager) | Desktop application built with Python and PyQt5. |
| [Smart Password Manager Web](https://github.com/smartlegionlab/smart-password-manager-web) | Companion Django application with the same visual language. |
| [Smart Legion Lab](https://smartlegionlab.github.io/) | Author website and project index. |

## Interface preview

![Workspace overview](https://github.com/smartlegionlab/smart-project-manager-web/raw/master/data/images/smart-project-manager-web-main.png)

| Project workspace | Profile |
|---|---|
| ![Project workspace](https://github.com/smartlegionlab/smart-project-manager-web/raw/master/data/images/smart-project-manager-projects.png) | ![Profile](https://github.com/smartlegionlab/smart-project-manager-web/raw/master/data/images/smart-project-manager-profile.png) |

Workspace overview with project cards and derived progress. Project workspace with tasks, subtasks, search and filters. Profile page with account summary and security actions.

---

## Features

### Workspace

- Overview screen with project cards, derived progress, active task count, overdue count, last update and global statistics.
- Project workspace with task list, text search and filter chips for all, active, done and overdue tasks.
- Task page with description, priority, due date, completion state and a subtask list with search and filter chips.
- Ideas workspace with quick capture, search and conversion of an idea into a project or a task.
- Sidebar with the project list, responsive off-canvas navigation on narrow screens.
- Creation dialogs for projects, tasks, subtasks and ideas open in place without leaving the current workspace.
- Responsive layout from 320 px: action rows wrap, long names and descriptions break inside cards, tables scroll inside their containers and the footer reflows to a single column.
- Command palette and global search over projects, tasks, subtasks and ideas, opened with `Ctrl+K`.
- Confirmation dialogs for destructive actions and toast notifications for mutations.

### Project model

- Project: name, description, author, link, creation and update timestamps.
- Task: title, description, priority (High, Medium, Low), due date, completion state.
- Subtask: title, priority, completion state.
- Idea: plain text up to 500 characters, independent of projects.
- Progress, status, overdue state and counters are derived; no manual progress input exists.
- Every project, task, subtask and idea belongs to a single user. Access is scoped at the queryset level.

### Accounts and security

- Email-based authentication with a custom user model.
- Registration controlled by a global switch.
- Email confirmation controlled by a global switch. When disabled, new accounts are usable immediately; when enabled, an activation link is sent and sign-in is blocked until confirmation.
- TOTP two-factor authentication, controlled by a global switch. Enrollment is per user and opt-in.
- TOTP provisioning QR code, manual secret, hashed single-use backup codes and regeneration.
- Two-factor login challenge with a five-attempt limit and backup code fallback.
- Password change, forgot password and token-based reset with 24-hour expiry.
- Sign-in audit log with IP address and user agent.
- Login throttling after five failed attempts for fifteen minutes.
- Account deletion with password and typed confirmation.

### Administration

- Superuser-only admin panel with dashboard counters, recent accounts and recent sign-ins.
- Site configuration form with application name, description, contact email and all global switches.
- User list with filters, account detail, enable and disable, deletion with cascade, self-protection for the current account and superuser protection.
- Authentication log browser and cleanup.
- Django admin registrations for all models.

### Data portability

- JSON export of the complete personal dataset.
- JSON import that replaces the personal dataset atomically.
- Import accepts the native nested format and the flat format produced by the desktop application.
- Project export to Markdown.
- Import limits: 5 MB request body, values are truncated to model limits, invalid priorities become Low, invalid due dates are dropped.

---

## Technology stack

| Layer | Component |
|-------|-----------|
| Runtime | Python 3.12 |
| Web framework | Django 5.2 |
| Database | SQLite by default, PostgreSQL optional |
| Templates | Django templates |
| UI | UIkit 3, custom dark theme |
| TOTP | pyotp |
| QR codes | qrcode with inline SVG output |
| Production server | Gunicorn |
| Static files | WhiteNoise |
| Configuration | python-dotenv |

No Node.js toolchain and no frontend build step are required.

---

## Project structure

```
smart-project-manager-web/
  admin_panel/          superuser panel: dashboard, site config, users, auth logs
  accounts/             user model, managers, forms, auth, profile and 2FA views
  config/               Django settings, URLs, WSGI and ASGI entry points
  core/                 singleton site configuration, email service, context processors
  projects/             project, task, subtask and idea models, views and services
  static/               UIkit assets, application CSS and JavaScript
  templates/            base layout, partials, application and email templates
  docker/               container entrypoint
  docker-compose.yml    single-service deployment with a named data volume
  manage.py
  requirements.txt
  ROADMAP.md
```

---

## Requirements

- Python 3.11 or newer.
- pip and a virtual environment.
- PostgreSQL only if `DB_ENGINE=postgresql`.
- Docker and Docker Compose only for container deployment.

---

## Local installation with SQLite

```bash
git clone https://github.com/smartlegionlab/smart-project-manager-web.git
cd smart-project-manager-web

python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

cp .env.example .env
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
# Put the generated value into SECRET_KEY in .env

python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open `http://127.0.0.1:8000`. The Django admin is available at `/admin/`, the application admin panel at `/admin-panel/`.

Generate a secret key with the command above or any cryptographically secure method.

---

## PostgreSQL

Create a database and role:

```sql
CREATE DATABASE smart_project_manager_db OWNER postgres ENCODING 'UTF-8';
```

Set the following values in `.env`:

```ini
DB_ENGINE=postgresql
DB_NAME=smart_project_manager_db
DB_USER=postgres
DB_PASSWORD=postgres
DB_HOST=localhost
DB_PORT=5432
```

Then run migrations and start the server as usual.

---

## Docker deployment

```bash
cp .env.example .env
# Set SECRET_KEY and, optionally, DJANGO_SUPERUSER_EMAIL and DJANGO_SUPERUSER_PASSWORD
docker compose up -d --build
```

The container:

1. Applies migrations.
2. Collects static files.
3. Creates the first superuser when `DJANGO_SUPERUSER_EMAIL` and `DJANGO_SUPERUSER_PASSWORD` are set and the account does not exist.
4. Starts Gunicorn on port 8000.

Persistent data is stored in the named volumes `spm_data` and `spm_media`. The SQLite database lives at `/app/data/db.sqlite3`, and the shared cache at `/app/data/cache`. The compose file requires `SECRET_KEY`, defaults `ALLOWED_HOSTS` to `localhost,127.0.0.1` and disables HTTPS redirect for local networks.

For a public host use `docs/DEPLOYMENT.md` and `docker-compose.prod.yml`, which adds PostgreSQL, a database readiness check, HTTPS redirection and loopback-only port publishing.

Back up the database before upgrades:

```bash
docker compose exec web python manage.py dumpdata --natural-foreign --natural-primary -e contenttypes -e auth.Permission > backup.json
```

Restore with `python manage.py loaddata backup.json`.

---

## Configuration

### Environment variables

| Variable | Default | Purpose |
|----------|---------|---------|
| `DJANGO_ENV` | `development` | Set to `production` to skip `.env` loading. |
| `DEBUG` | `True` | Debug mode. Use `False` in production. |
| `SECRET_KEY` | insecure development value | Django cryptographic key. Set a unique value. |
| `ALLOWED_HOSTS` | `*` in debug, `localhost,127.0.0.1` otherwise | Comma-separated host names. |
| `TIME_ZONE` | `UTC` | Server timezone. |
| `DB_ENGINE` | `sqlite` | `sqlite` or `postgresql`. |
| `SQLITE_PATH` | `db.sqlite3` | SQLite database path. |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | see settings | PostgreSQL connection. |
| `EMAIL_ON` | `False` | Enable SMTP. When off, email is printed to the console. |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_USE_SSL` | see settings | SMTP endpoint. |
| `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | empty | SMTP credentials. |
| `DEFAULT_FROM_EMAIL` | `noreply@localhost` | Sender address. |
| `CACHE_URL` | empty | `redis://host:port/db` for shared limits, which both compose files configure. Empty or `locmem://` is per process; `file:///abs/path` is a single-host fallback. |
| `LOG_FORMAT` | `text` | `text` or `json` structured log records with a request identifier. |
| `GUNICORN_WORKERS` | `3` | Worker count used by the container command. |
| `GUNICORN_TIMEOUT` | `60` | Gunicorn worker timeout in seconds. |
| `SECURE_SSL_REDIRECT` | `False` | Force HTTPS and secure cookies. |
| `SECURE_HSTS_SECONDS` | `31536000` | HSTS lifetime when HTTPS is enforced. |
| `CSRF_TRUSTED_ORIGINS` | empty | Comma-separated trusted origins when serving through a proxy. |
| `TRUST_X_FORWARDED_FOR` | `False` | Trust `X-Forwarded-For` for client IPs and login throttling. Enable only behind a controlled reverse proxy. |
| `LOG_LEVEL` | `INFO` | Root logger level. |

### Global switches

Configured in the application admin panel under Site configuration. Changes invalidate the configuration cache immediately.

| Switch | Default | Effect |
|--------|---------|--------|
| `registration_enabled` | on | Public sign-up availability. |
| `email_verification_enabled` | off | New accounts must confirm the email address before sign-in. Existing verified accounts are unaffected. |
| `two_factor_enabled` | off | Exposes TOTP enrollment and enforces the challenge for users who enabled it. Turning it off bypasses the challenge to avoid lockout on isolated installations. |
| `password_reset_enabled` | on | Exposes forgot-password and reset routes. |

The defaults are intentionally permissive for local, offline and container deployments. Enable the security switches when the installation is reachable by untrusted users.

### Email

With `EMAIL_ON=False` the console backend is used. Registration and reset messages are written to the server console, which is sufficient to test the flows locally.

For SMTP set:

```ini
EMAIL_ON=True
EMAIL_HOST=smtp.example.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=no-reply@example.com
EMAIL_HOST_PASSWORD=secret
DEFAULT_FROM_EMAIL=no-reply@example.com
```

Verify the installation with a registration or password reset request after enabling email verification.

### Two-factor authentication

1. Sign in as a superuser and enable `two_factor_enabled` in Site configuration.
2. Open Profile, then Enable two-factor.
3. Scan the QR code with any TOTP application, or enter the secret manually.
4. Confirm the current 6-digit code.
5. Store the backup codes offline. They are displayed once and stored hashed.
6. At the next sign-in, enter a TOTP code or a backup code.

Backup codes are single use. Regenerating them invalidates all previous codes. Disabling two-factor requires the account password.

---

## Usage

### Projects and tasks

1. Sign in and open Overview.
2. Choose New project, fill the modal form and submit without leaving Overview.
3. Open the project and add tasks with the quick-add field at the bottom, or choose New task for description, priority and due date in a modal.
4. Open a task to add subtasks with New subtask, change priority, set a due date or mark it complete.
5. Use the filter chips and search field to narrow the list.
6. Project progress is the ratio of completed tasks. Task progress is the ratio of completed subtasks, or 100 percent for a completed task without subtasks.

### Ideas

1. Open Ideas from the sidebar.
2. Choose New idea or type a note in the quick-add field and press Enter.
3. Use the row menu to edit, delete, convert to a project or convert to a task in a selected project.
4. Conversion removes the idea after the target object is created.

### Import and export

- Overview, Export downloads a JSON file with projects, tasks, subtasks and ideas.
- Overview, Import reads a JSON file and replaces the current personal dataset in a single transaction.
- Project page, More, Export Markdown downloads a readable document.

Native export shape:

```json
{
  "_metadata": {
    "application": "smart-project-manager-web",
    "format_version": 1,
    "exported_at": "2026-01-01T12:00:00+00:00",
    "user": "user@example.com"
  },
  "projects": [
    {
      "name": "Project",
      "description": "",
      "author": "",
      "link": "",
      "created_at": "...",
      "updated_at": "...",
      "tasks": [
        {
          "title": "Task",
          "description": "",
          "priority": 1,
          "completed": false,
          "due_date": "2026-01-31",
          "completed_at": null,
          "created_at": "...",
          "updated_at": "...",
          "subtasks": [
            {"title": "Subtask", "priority": 3, "completed": false}
          ]
        }
      ]
    }
  ],
  "ideas": [{"text": "Idea"}]
}
```

Priority values: `1` High, `2` Medium, `3` Low.

Desktop-compatible flat input is also accepted: top-level objects keyed by id with `projects`, `tasks`, `subtasks` and `ideas`, where a project lists task ids and a task lists subtask ids. Ids are not preserved on import; new records are created for the current user.

### Search

Press `Ctrl+K` or click Search in the sidebar. The palette queries `/projects/search/` after two characters and groups results by entity type. Results navigate directly to the project, task or ideas page.

### Keyboard shortcuts

| Shortcut | Action |
|----------|--------|
| `Ctrl+K` | Open the command palette and global search. |
| `Ctrl+Alt+H` | Open Overview. |
| `Ctrl+Alt+N` | Create a project. |
| `Ctrl+Alt+I` | Open Ideas. |
| `Esc` | Close the command palette. |

---

## Security notes

- All object lookups are filtered by the authenticated owner. Administrative endpoints require `is_superuser`.
- All state-changing endpoints use POST and Django CSRF protection.
- Security headers are enabled: `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: same-origin`, a same-origin opener policy, `Permissions-Policy` and a nonce-based Content Security Policy. The Django admin is excluded from the policy because its templates rely on inline scripts.
- `X-Forwarded-For` is ignored unless `TRUST_X_FORWARDED_FOR=True`; enable it only behind a controlled reverse proxy.
- Imported project links are validated against the HTTP and HTTPS schemes; other schemes are discarded.
- 2FA secrets and backup codes are stored server-side; backup codes are hashed with the configured password hasher.
- Login attempts are throttled per email address and IP address, with an additional per-IP ceiling. Two-factor failures are throttled per user and IP across sessions. Registration, verification resend and password reset requests have separate per-IP and per-address limits.
- With `EMAIL_ON=False`, verification and reset links are written to the process log. On a public host enable SMTP or disable those flows.
- `manage.py check --deploy` warns when production runs without email delivery.
- The compose files run Redis and set `CACHE_URL=redis://cache:6379/1`, so throttling counters are shared. Without a container, set `CACHE_URL` to Redis; the default local-memory cache is per process.
- With `DJANGO_ENV=production`, startup fails when `SECRET_KEY` is shorter than 50 characters, contains a placeholder marker such as `change-me`, or `ALLOWED_HOSTS` contains `*`; `DEBUG=True` is forced to `False`.
- `/health/` is a dependency-free liveness probe. `/health/ready/` verifies the database and cache and returns 503 on failure.
- `manage.py backup` writes a validated JSON fixture with an optional media archive; `manage.py restore --yes` keeps a safety copy before replacing data.
- Email verification and two-factor authentication are deployment options, not mandatory defaults.
- Set `SECRET_KEY`, `DEBUG=False`, `ALLOWED_HOSTS` and `SECURE_SSL_REDIRECT=True` before exposing the service publicly.
- The bundled SQLite configuration is suitable for a single host with moderate concurrency. Use PostgreSQL for multiple workers and larger datasets.

---

## Testing

```bash
source .venv/bin/activate
python manage.py test
```

The suite covers registration and verification switches, login throttling, TOTP setup and challenge, backup codes, password reset, profile changes, ownership isolation, CRUD flows, progress derivation, filters, search, import and export, Markdown output and admin protection. It also asserts security headers, readiness probes, backup and restore round trips, path traversal rejection during media restore, and query budgets that must not grow with the number of tasks or subtasks.

Runtime dependencies can be audited with:

```bash
pip install -r requirements-dev.txt
pip-audit -r requirements.txt
```

`requirements-dev.txt` also contains `django-debug-toolbar`, which is not installed in the container. Enable it locally with `DEBUG_TOOLBAR_ENABLED=True` in `.env`.

Run Django checks:

```bash
python manage.py check
python manage.py check --deploy
```

`check --deploy` passes without warnings when production variables are set, as the CI deploy-check job does. Local HTTP deployments intentionally leave HSTS and secure cookies disabled.

---

## Roadmap

Delivery status and acceptance criteria are tracked in [ROADMAP.md](ROADMAP.md).

## Changelog

Release notes are tracked in [CHANGELOG.md](CHANGELOG.md).

---

## Support

- **Issues:** [GitHub Issues](https://github.com/smartlegionlab/smart-project-manager-web/issues)
- **Security reports:** [SECURITY.md](SECURITY.md) and [GitHub Security Advisories](https://github.com/smartlegionlab/smart-project-manager-web/security/advisories/new)
- **Source code:** [GitHub Repository](https://github.com/smartlegionlab/smart-project-manager-web)
- **Author:** [Alexander Suvorov](https://github.com/smartlegionlab)
- **Website:** [smartlegionlab.github.io](https://smartlegionlab.github.io/)

---

## License

BSD 3-Clause. See [LICENSE](LICENSE).

Copyright (c) 2026, Alexander Suvorov. All rights reserved.

See [DISCLAIMER.md](DISCLAIMER.md) for the operational disclaimer.
