# Changelog

All notable changes to this project are documented in this file.

The format follows Keep a Changelog and Semantic Versioning.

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
