# Architecture

## Scope

Smart Project Manager Web is a server-rendered Django application for hierarchical project management: projects contain tasks, tasks contain subtasks, and a separate idea inbox captures unstructured notes. Every record is scoped to its owner. A superuser panel manages accounts, global switches and the authentication log.

The application targets three deployment classes: a single workstation or home server with SQLite and no email, a private network behind a router or in a container, and a public HTTPS host with SMTP and two-factor authentication. It deliberately excludes real-time collaboration, websockets, native clients, file attachments, comments and third-party OAuth providers.

## Stack

| Layer | Component | Notes |
|---|---|---|
| Runtime | Python 3.11 to 3.13 | 3.12 is the container baseline |
| Framework | Django 5.2 | ORM, templates, sessions, CSRF, auth |
| UI | Django templates, UIkit 3, custom CSS, vanilla JS | No frontend build step |
| Database | SQLite by default, PostgreSQL 16 optional | Selected with `DB_ENGINE` |
| Cache | LocMem, file, Redis or Memcached | Selected with `CACHE_URL` |
| Static files | WhiteNoise | `collectstatic` at container start |
| WSGI | Gunicorn | Non-root container user |
| 2FA | pyotp, qrcode | TOTP plus hashed backup codes |

## Application layout

| Path | Responsibility |
|---|---|
| `config/` | Settings, URL root, WSGI and ASGI entry points |
| `core/` | Landing page, health probes, site configuration, version, middleware, logging, backup commands |
| `accounts/` | Custom email user, registration, login, 2FA, password reset, profile, authentication log |
| `projects/` | Project, task, subtask and idea domain, workspace views, search, import and export |
| `admin_panel/` | Superuser dashboard, user administration, global switches, log browser |
| `templates/` | Templates grouped by application area |
| `static/` | Vendored UIkit, application CSS and JavaScript |
| `docs/` | Deployment, operations, production checklist and this document |

## Domain model

- `User` uses email as the login identifier. It stores first and last name, biography, email verification state, TOTP secret, hashed backup codes, active flag and last activity timestamp.
- `Project` belongs to a user and stores name, description, author, link and timestamps.
- `Task` belongs to a project and stores title, description, priority, due date, completion flag and completion timestamp.
- `Subtask` belongs to a task with the same priority and completion fields.
- `Idea` belongs to a user and stores up to 500 characters of text.
- `SiteConfig` is a singleton with the application name, description, contact email and global switches for registration, email verification, 2FA and password reset.
- `UserAuthLog` records successful sign-ins with IP address, user agent and timestamp.

Derived values are computed from related rows:

- Project progress is completed tasks divided by total tasks, 0 when empty.
- Task progress is completed subtasks divided by total subtasks, falling back to the task completion flag when no subtasks exist.
- Project status maps progress to `Not Started`, `Started`, `Active`, `In Progress` and `Completed`.
- Overdue means not completed and due date before the current local date.

## Request flow

1. `SecurityMiddleware` applies transport and content security settings.
2. `RequestIdMiddleware` assigns a request identifier and exposes it in `X-Request-ID` and log records.
3. `ContentSecurityPolicyMiddleware` generates a per-request nonce, attaches it to `request.csp_nonce` and sets the policy header.
4. WhiteNoise serves static assets.
5. Session, common, CSRF and authentication middleware resolve the user and enforce CSRF on state changes.
6. `UpdateLastActivityMiddleware` writes `last_activity` at most once per minute per user.
7. A view applies `login_required` or `superuser_required`, reads data through `projects/selectors.py`, renders a template and returns a response.
8. Mutating views redirect after `POST`, show a Django message and rely on the shared confirmation dialog for destructive actions.

## Read path and query budgets

Database access is centralized:

- `projects/selectors.py` provides owner-scoped querysets with the eager loading each page requires.
- `projects/services/statistics.py` computes user counters with scalar subqueries in one query.
- `admin_panel/selectors.py` computes dashboard and user counters with aggregate counts and scalar subqueries.
- `core/aggregates.py` holds the `scalar_count` helper used by both.

Model properties such as `Project.progress` iterate related objects. They do not issue queries only when the relation is prefetched, which is why pages always use selectors. Regression tests compare query counts with one related row and with thirty related rows, so a missing prefetch fails the suite instead of degrading silently.

Current budgets in `projects/tests_performance.py`:

| Page | Queries | Test |
|---|---|---|
| Overview | 9 | at most 11 |
| Project workspace | 6 | at most 8, constant in the number of tasks |
| Task inspector | 5 | at most 7, constant in the number of subtasks |
| Ideas | 5 | at most 7 |
| Markdown export | 7 | at most 8, constant in the number of tasks |
| Admin dashboard | 8 | at most 10 |
| Admin user detail | 6 | at most 8 |
| Authentication log | 5 | at most 7 |

`python manage.py query_report --user EMAIL` prints the same numbers outside the test suite and lists repeated statements. Use it after adding a page or a relation.

## Security model

- Authentication is session based. Session and CSRF cookies are HttpOnly with `SameSite=Lax`; `Secure` is enabled when HTTPS redirection is active.
- CSRF protection is enabled for every mutating view. Forms include the token.
- Passwords use the Django password hasher and the configured validators.
- TOTP secrets and backup codes stay server-side; backup codes are hashed.
- Sign-in attempts are throttled per email and IP, with an additional per-IP ceiling. Two-factor failures are throttled per user and IP across sessions.
- Ownership is enforced in querysets, not templates. Cross-user access returns 404.
- The admin panel requires an active superuser and rejects self-disable and self-delete.
- Imported project links are restricted to `http` and `https`.
- Responses carry `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: same-origin`, a same-origin opener policy, `Permissions-Policy` and a nonce-based Content Security Policy.

Content Security Policy details:

- Scripts must come from the application origin or carry the request nonce.
- Styles allow inline attributes because templates and UIkit set presentational widths; this is tracked as technical debt.
- Images allow `self` and `data:` for generated QR codes.
- The Django admin at `/admin/` is excluded from the policy because its own templates use inline scripts. It remains protected by frame denial and content type sniffing protections.

## Caching and throttling

`CACHE_URL` selects the backend:

- `redis://host:port/db` is the default in the container and production compose files, where a `redis:7-alpine` service provides the cache. `redis` is a pinned runtime dependency.
- Empty or `locmem://` uses per-process memory. Suitable for a single process and for development without containers.
- `file:///absolute/path` uses a file-backed cache shared by every worker on one host. Acceptable only as a single-host fallback.
- `memcached://host:port` uses `PyMemcacheCache` and requires `pymemcache`.

Login and 2FA throttling, the site configuration cache and the last-activity cache all use the configured backend. With several workers or hosts, use Redis so limits are shared; otherwise each process applies its own counters.

## Import and export

- JSON export contains the owned project tree and ideas with a format version.
- JSON import validates structure, types, priorities, dates and links, then replaces owned data in a transaction.
- Markdown export renders a project with tasks, subtasks, progress and status without additional queries beyond the eager-loaded tree.

## Observability

- `/health/` is a liveness probe with no dependencies.
- `/health/ready/` checks the database with `SELECT 1` and a cache round trip, returning 503 when either fails.
- Logs go to stdout with level from `LOG_LEVEL`. `LOG_FORMAT=json` emits one JSON object per record with level, time, logger, request identifier and message.
- `django.request` and `django.security` loggers record server errors and security events at warning level.

## Known limitations

- No Content Security Policy report collection endpoint.
- Style sources allow inline attributes.
- SQLite serializes writers; use PostgreSQL for concurrent multi-user deployments.
- No asynchronous task queue, no email retries and no outbound webhooks.
- The interface is English only; Django i18n is available but translations are not shipped.
- No file attachments, comments, notifications or audit trail beyond sign-ins.
