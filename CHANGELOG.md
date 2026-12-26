# Changelog

All notable changes to this project are documented in this file.

The format follows Keep a Changelog and Semantic Versioning.

## [1.1.3] - 2026-12-26

### Documentation

- Interface preview now shows the workspace overview, project workspace and profile screenshots.

## [1.1.2] - 2026-12-26

### Fixed

- Container healthchecks no longer fail behind production settings. `/health/` and `/health/ready/` are exempt from HTTPS redirection, and `127.0.0.1` plus `localhost` are always present in `ALLOWED_HOSTS` when `DJANGO_ENV=production`, so internal probes over plain HTTP return 200 instead of 301 or 400.
- Documentation verification commands now work on hosts that force HTTPS.

### Added

- Cache-backed rate limits for registration, verification resend and password reset, separate per IP and per email address.
- A deployment check (`core.W001`) warns when production runs with `EMAIL_ON=False`, because verification and reset links would be written to the process log.
- Tests for health probes with HTTPS redirection enabled, loopback host handling and email flow throttling.

### Changed

- `django-debug-toolbar` moved from runtime dependencies to `requirements-dev.txt`, so it is no longer installed in the container.
- Django raised to 5.2.20 and `python-dotenv` to 1.2.2 to clear published advisories reported by `pip-audit`.
- TOTP provisioning QR codes are rendered as SVG, so the Pillow dependency and its advisory GHSA-rr9w-vmjp-9cg9 are removed entirely.
- Security notes document the log exposure of email links when SMTP is disabled and the unencrypted storage of TOTP secrets.

## [1.1.1] - 2026-12-26

### Changed

- Both compose files now run a `redis:7-alpine` service and set `CACHE_URL=redis://cache:6379/1`. Throttling, two-factor attempt counters and the site configuration cache are shared by every Gunicorn worker and survive container restarts.
- The `redis` client is a pinned runtime dependency in `requirements.txt`.
- The Docker image no longer prepares a file cache directory.
- Documentation describes Redis as the production cache and the file backend only as a single-host fallback.

## [1.1.0] - 2026-12-26

### Added

- Readiness endpoint `/health/ready/` that checks the database and the cache and returns 503 when either is unavailable. `/health/` remains a dependency-free liveness probe.
- `CACHE_URL` with locmem, file, Redis and Memcached backends. The container and production compose files use a file cache so throttling counters are shared by all Gunicorn workers on the host.
- Request identifier middleware with the `X-Request-ID` response header and log correlation.
- Structured JSON logging with `LOG_FORMAT=json`.
- `Permissions-Policy` and a nonce-based Content Security Policy for application pages.
- Production settings validation: `DJANGO_ENV=production` rejects a `SECRET_KEY` shorter than 50 characters, placeholder secrets such as `change-me` and a wildcard `ALLOWED_HOSTS`, and forces `DEBUG=False`.
- `manage.py backup` and `manage.py restore` with JSON validation, atomic writes, a pre-restore safety copy and path traversal protection for media archives.
- `manage.py query_report` for query counts and repeated statements on the main pages.
- Pagination for the admin user list and authentication log.
- `docker-compose.prod.yml` with PostgreSQL 16, database readiness, loopback-only port publishing and HTTPS redirection.
- Operator documentation: `docs/DEPLOYMENT.md`, `docs/PRODUCTION_CHECKLIST.md`, `docs/OPERATIONS.md` and `docs/ARCHITECTURE.md`.
- Threat model, scope and dependency policy in `SECURITY.md`.
- CI matrix for Python 3.11, 3.12 and 3.13, a production deploy-check job and a `pip-audit` job backed by `requirements-dev.txt`.

### Changed

- Page reads go through `projects/selectors.py` with explicit eager loading; statistics use scalar subqueries instead of one aggregate query per counter.
- Container command honours `GUNICORN_WORKERS`, `GUNICORN_TIMEOUT` and `PORT`, serves a readiness healthcheck and keeps running as the non-root `app` user.
- The local compose file now requires `SECRET_KEY` and defaults `ALLOWED_HOSTS` to `localhost,127.0.0.1` instead of `*`.
- README points to the operator documentation and documents the new environment variables.

### Fixed

- Removed N+1 queries. The project workspace dropped from 28 to 6 queries with two tasks, the task inspector from 8 to 5, the overview from 12 to 9 and the admin dashboard from 14 to 8.
- Query counts for the project workspace, task inspector and Markdown export no longer grow with the number of tasks or subtasks.
- Added indexes for task and subtask completion filters and for project update ordering.
- Markdown export no longer issues a query per task.

### Security

- Content Security Policy with per-request nonces. The Django admin is exempt because its own templates use inline scripts.
- Structured production validation prevents accidental public deployments with development secrets or wildcard hosts.
- Media restore validates archive members before extraction.
- Dependency audit runs in CI.

### Tests

- Security header, readiness probe, backup and restore round trip, restore confirmation, path traversal rejection and query budget tests added. The suite enforces constant query counts with one and with thirty related rows.

## [1.0.2] - 2026-12-26

### Fixed

- Removed horizontal overflow at 320, 360, 390, 768 and 1280 px across Overview, project workspace, task inspector, Ideas, profile, admin panel, authentication pages and action dialogs.
- Replaced the footer UIkit grid with a CSS grid to eliminate negative margins and reflow it into one column on narrow screens.
- Long project names, task titles, idea text, descriptions, author names, links, breadcrumbs, emails and table cells now wrap inside their containers instead of leaving the block.
- Project cards and detail grids no longer expand beyond the viewport because of unbreakable content.
- Task side metadata wraps on mobile, and the row action menu stays inside the viewport.
- The off-canvas width is capped at the viewport width minus 40 px, and modal dialogs scroll within the viewport height.

### Security

- Added explicit security headers: `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: same-origin` and a same-origin opener policy.
- HttpOnly session and CSRF cookies with `SameSite=Lax`.
- `X-Forwarded-For` is ignored unless `TRUST_X_FORWARDED_FOR=True`, and forwarded addresses are validated before use.
- Imported project links are restricted to HTTP and HTTPS schemes.
- Login throttling now includes a per-IP ceiling in addition to per-email limits.
- Two-factor failures are throttled per user and IP across sessions with a 15-minute window.
- Production deploy checks pass with no warnings when HTTPS settings and a unique secret key are configured.

### Added

- Regression tests for security headers, client IP resolution, unsafe import links and cross-session 2FA throttling.

## [1.0.1] - 2026-12-26

### Changed

- Project, task, subtask and idea creation now opens in modal dialogs on the current workspace instead of separate pages.
- Authentication forms are wider: sign-in uses a 680 px card, registration uses an 820 px card with a two-column field grid.
- Primary action buttons, dropdown toggles and sidebar controls share a 40 px height and a 10 px radius.
- Project and task headers use a consistent title row with a 10 px gap before status, priority and due badges.
- Account, admin and profile badges use a shared label row with uniform spacing.
- Command palette close button and input padding no longer overlap.
- The footer now contains the product, security, contact and repository sections.

### Added

- Repository badges, interface screenshot and related project links in the README.
- Security policy and private vulnerability reporting instructions.
- GitHub Actions workflow that runs Django checks and the test suite.
- Changelog and roadmap release tracking.

### Fixed

- The "More" dropdown in project and task headers no longer inherits row-menu styling.
- The sidebar search button height now matches the other controls.

## [1.0.0] - 2026-12-26

### Added

- Django 5.2 project with SQLite default database, PostgreSQL option, Docker deployment and Gunicorn entry point.
- Email-based authentication, optional email confirmation, TOTP two-factor authentication with backup codes, password reset and authentication audit log.
- Hierarchical projects, tasks, subtasks and ideas with derived progress, status, overdue state and global statistics.
- Overview, project workspace, task inspector, ideas workspace, filters, search and command palette.
- JSON import and export, desktop-compatible flat import format and project Markdown export.
- Superuser admin panel with site configuration, user administration, authentication log and Django admin registrations.
- Dark UIkit 3 interface and responsive sidebar navigation.
- Test suite covering authentication, security switches, ownership isolation, CRUD, progress derivation, search, import and export.
