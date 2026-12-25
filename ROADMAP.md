# Smart Project Manager Web

Roadmap, specification and delivery plan.

Status legend: `[x]` done, `[ ]` pending. Priorities: `P0` release blocker, `P1` core product, `P2` enhancement.

## 1. Product Definition

### 1.1 Vision

Smart Project Manager Web is a multi-user web application for hierarchical project management. It reproduces the workflow of the Smart Project Manager desktop application and adds server-side accounts, administrative controls and optional security features suitable for public internet deployments and isolated local networks.

### 1.2 Target deployments

- Single user on a workstation or home server without email infrastructure.
- Corporate or home network behind a router, in a container, without SMTP access.
- Public server with SMTP and two-factor authentication enabled.

### 1.3 Non-goals

- Real-time collaboration and websockets.
- Mobile native clients.
- File attachments and comments.
- Third-party OAuth providers.

## 2. Technology Decision

### 2.1 Stack

- Python 3.12, Django 5.2.
- Django templates and UIkit 3, dark theme inherited from the Smart Password Manager Web reference.
- SQLite by default, PostgreSQL through environment variables.
- Gunicorn and WhiteNoise for container deployment.
- pyotp for TOTP, qrcode for provisioning QR codes.
- Vanilla JavaScript for progressive enhancement (command palette, confirmations, copy actions). No frontend build step.

### 2.2 Rationale

- The reference products are Django and PyQt, so the domain language, UI conventions and deployment expectations carry over.
- A server-rendered architecture has no Node toolchain, which matches local and container deployments.
- One dependency set covers development, tests and production.

## 3. Domain Specification

### 3.1 Entities

- `Project`: owner, name (100), description (2000), author (50), link (valid URL), created/updated.
- `Task`: project, title (100), description (2000), priority (1 High, 2 Medium, 3 Low), due date, completed, completed_at.
- `Subtask`: task, title (100), priority, completed, completed_at.
- `Idea`: owner, text (500), created/updated.
- `User`: email login, first/last name, verification and 2FA state, backup codes.
- `SiteConfig`: singleton with application name, description, contact email and global security switches.
- `UserAuthLog`: user, IP, user agent, timestamp.

### 3.2 Derived values

- Project progress: completed tasks / total tasks, 0 percent when empty.
- Task progress: completed subtasks / total subtasks; falls back to the task completion flag when no subtasks exist.
- Project status: Completed at 100 percent; In Progress above 70; Active above 30; Started above 0; Not Started otherwise.
- Overdue: not completed and due date before today.

### 3.3 Ordering

- Sidebar projects: creation time, oldest first.
- Overview cards: last update, newest first.
- Tasks and subtasks: creation time, oldest first.
- Ideas: creation time, newest first.

### 3.4 Global site switches

- `registration_enabled`: public sign-up availability. Default on.
- `email_verification_enabled`: require email confirmation for new accounts. Default off for local deployments.
- `two_factor_enabled`: expose TOTP enrollment to all users. Default off.
- `password_reset_enabled`: expose password recovery. Default on.

## 4. Milestones

### M0 Foundations `P0`

- [x] Create Django project layout and settings with environment configuration.
- [x] Add SQLite default database and PostgreSQL option.
- [x] Add static assets, UIkit, base template and dark theme.
- [x] Add error pages (403, 404, 500) and health endpoint.
- [x] Add `.env.example`, `.gitignore`, license and disclaimer.
- [x] Add Dockerfile, entrypoint and compose file for local container deployment.
- [x] Add test runner configuration and CI-ready `manage.py test`.

### M1 Accounts and Security `P0`

- [x] Custom email-based user model and manager.
- [x] Registration with optional email verification controlled by `SiteConfig`.
- [x] Email verification token model, verification view and resend flow.
- [x] Login, logout and last-activity tracking.
- [x] TOTP enrollment with QR code, verification, backup codes, regeneration and disable flow, gated by `SiteConfig.two_factor_enabled`.
- [x] Login-time 2FA challenge with attempt limit and backup code fallback.
- [x] Password change, forgot password and reset token flow.
- [x] Profile view and profile update.
- [x] Authentication log with IP and user agent.
- [x] Account deletion with password confirmation.

### M2 Core Domain `P0`

- [x] Project, task, subtask and idea models with constraints and ownership.
- [x] Progress and status derivation with unit tests.
- [x] Project CRUD scoped to the owner.
- [x] Task CRUD, quick add, completion toggle and cascade delete.
- [x] Subtask CRUD, quick add and completion toggle.
- [x] Idea CRUD and quick capture.
- [x] Convert idea into a project or task.
- [x] Global statistics service.

### M3 Workspace and UX `P1`

- [x] Overview cards with progress, active, overdue and last update.
- [x] Project workspace with task list, search and filter chips.
- [x] Task inspector with subtask list, search and filters.
- [x] Idea workspace with search and quick add.
- [x] Sidebar, breadcrumbs and responsive off-canvas navigation.
- [x] Command palette and global search across projects, tasks, subtasks and ideas.
- [x] Confirmation dialogs for destructive actions.
- [x] Toast notifications for all mutations.
- [x] Keyboard shortcuts for primary actions.

### M4 Administration `P0`

- [x] Superuser-only admin panel with dashboard counters.
- [x] Site configuration form and cache invalidation.
- [x] User list with verification, 2FA and activity state.
- [x] User activation toggle and deletion with self-protection.
- [x] Authentication log browser and cleanup.
- [x] Django admin registrations.

### M5 Data Portability `P1`

- [x] JSON export of all owned entities.
- [x] JSON import with validation, summary and replace-all transaction.
- [x] Project Markdown export.
- [x] Import/export format documented and covered by tests.

### M6 Quality and Release `P0`

- [x] Unit tests for models, services, forms and views.
- [x] Integration tests for authentication, security switches and ownership isolation.
- [x] Lint pass and Django system checks.
- [x] README with architecture, installation, configuration, deployment, API and usage.
- [x] Roadmap status synchronized with delivered scope.
- [x] Version 1.0.2 release commit and tag.

## 5. Acceptance Criteria

### 5.1 Security switches

- With email verification off, a new account can sign in immediately.
- With email verification on, sign-in is blocked until the token link is used.
- Enabling the switch later does not lock out existing verified accounts.
- With 2FA off, enrollment routes return a clear message and login never asks for a code.
- With 2FA on, any user can enroll and the login flow asks for TOTP or a backup code.
- Backup codes are single use and stored hashed.
- Five failed 2FA attempts invalidate the pending login.

### 5.2 Ownership isolation

- A user cannot read, update or delete another user's project, task, subtask, idea or export.
- Admin panel access is restricted to superusers.

### 5.3 Data integrity

- Deleting a project removes its tasks and subtasks.
- Deleting a task removes its subtasks.
- Progress calculations stay consistent after completion toggles and deletes.
- Import is atomic: invalid input leaves existing data unchanged.

### 5.4 Usability

- All primary pages work without JavaScript; JavaScript only adds palette, confirmations and notifications.
- Layout is usable from 360 px wide.
- All user-facing text is English.
