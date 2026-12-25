# Security policy

## Supported versions

Security fixes are applied to the latest release on the `master` branch.

## Reporting a vulnerability

Do not open a public issue for a vulnerability that could expose user data, bypass authentication or allow privilege escalation.

Report it privately through GitHub Security Advisories:

https://github.com/smartlegionlab/smart-project-manager-web/security/advisories/new

Include:

- Affected version or commit.
- Deployment mode: SQLite or PostgreSQL, reverse proxy, container.
- Reproduction steps and required configuration.
- Impact assessment.

A response with triage status is provided as soon as possible. Confirmed issues are fixed on `master` and documented in the release notes.

## Deployment hardening

- Set a unique `SECRET_KEY` and `DEBUG=False`.
- Serve the application over HTTPS and set `SECURE_SSL_REDIRECT=True`.
- Restrict `ALLOWED_HOSTS` to the deployment host names.
- Set `TRUST_X_FORWARDED_FOR=True` only when a controlled reverse proxy overwrites the header.
- Use a shared cache backend when running multiple workers so login and 2FA throttling is global.
- Enable email verification and two-factor authentication when the installation is reachable by untrusted users.
- Protect the database, backups and `.env` file with restrictive permissions.
- Keep Python, Django and the dependencies from `requirements.txt` patched.

The application stores password hashes with the Django password hasher, TOTP backup codes as hashes, and scopes every project record to its owner. Authentication events are recorded with IP address and user agent.
