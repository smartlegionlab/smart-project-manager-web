# Changelog

All notable changes to this project are documented in this file.

The format follows Keep a Changelog and Semantic Versioning.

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
