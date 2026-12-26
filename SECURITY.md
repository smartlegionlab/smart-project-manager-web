# Security policy

## Supported versions

Security fixes are applied to the latest release on the `master` branch. The current release line is 1.1.x. Older tags do not receive fixes; upgrade instructions are in `docs/DEPLOYMENT.md`.

## Reporting a vulnerability

Do not open a public issue for a vulnerability that could expose user data, bypass authentication, allow privilege escalation or cause data loss.

Report it privately through GitHub Security Advisories:

https://github.com/smartlegionlab/smart-project-manager-web/security/advisories/new

Include:

- Affected version, tag or commit.
- Deployment mode: SQLite or PostgreSQL, reverse proxy, container, systemd.
- Reproduction steps and the configuration required to trigger the issue.
- Observed impact and any proof of concept.
- Whether the issue is already public.

A triage response is provided as soon as possible. Confirmed issues are fixed on `master`, released from a tagged version and recorded in `CHANGELOG.md`. Credit is given unless the reporter asks otherwise.

## Scope

In scope:

- Authentication, session handling, CSRF, password reset and 2FA flows.
- Ownership isolation between users.
- Admin panel authorization.
- Import and export handling, including link validation and media extraction.
- Injection, cross-site scripting, clickjacking, open redirects and header configuration.
- Denial of service caused by application code, for example unbounded queries.
- Secrets or credentials committed to the repository.

Out of scope:

- Vulnerabilities in the operating system, reverse proxy, database or SMTP provider.
- Misconfiguration described in `docs/PRODUCTION_CHECKLIST.md`, for example `DEBUG=True` on a public host, wildcard `ALLOWED_HOSTS` or a missing proxy header.
- Missing controls that are explicitly delegated to the operator: WAF, edge rate limiting, monitoring, backups, TLS issuance, SPF/DKIM/DMARC, legal texts.
- Social engineering and physical access.
- Reports produced only by automated scanners without a demonstrated impact.

## Threat model

Assets:

- User credentials, TOTP secrets and backup codes.
- Project, task, subtask and idea content.
- Authentication log with IP addresses and user agents.
- Administrative control over accounts and global switches.

Trust boundaries:

1. Browser to reverse proxy. TLS terminates at the proxy or at Caddy.
2. Reverse proxy to Gunicorn on loopback or a private network.
3. Application to the database and cache.
4. Application to SMTP.
5. Operator to `.env`, database backups and media archives.

Threats and mitigations:

| Threat | Mitigation |
|---|---|
| Credential stuffing and password guessing | Per email and IP throttling, per-IP ceiling, optional 2FA |
| Session theft | HttpOnly and SameSite cookies, `Secure` under HTTPS, server-side sessions |
| CSRF | Django CSRF middleware, tokens on every mutating form, POST-only mutations |
| Cross-user data access | Owner-filtered querysets in `projects/selectors.py`, 404 for foreign objects |
| Privilege escalation | `superuser_required` on the admin panel, self-protection rules, Django admin restricted to staff |
| Stored XSS through project content | Django template autoescaping, no `safe` filter on user data, CSP with nonces |
| Clickjacking | `X-Frame-Options: DENY` and `frame-ancestors 'none'` |
| MIME sniffing | `X-Content-Type-Options: nosniff` |
| Open redirect after actions | `url_has_allowed_host_and_scheme` on return URLs |
| Unsafe import links | URL validator limited to `http` and `https` |
| Malicious media archive | Path traversal check and the `data` extraction filter |
| IP spoofing in throttling | `X-Forwarded-For` ignored unless explicitly trusted, addresses validated |
| Log injection | Request identifiers restricted to a safe character set |
| Enumeration through login errors | Generic invalid credentials message, disabled account handled separately |
| 2FA brute force | Attempt budget per session plus cache-backed counter per user and IP |
| Registration and email flooding | Cache-backed limits per IP for registration and per IP plus address for verification resend and password reset |

Residual risks:

- The Django admin at `/admin/` is exempt from the Content Security Policy because its templates use inline scripts. It remains protected by frame denial, content type sniffing protection and authentication.
- The style policy allows inline attributes for presentational widths. This weakens defence against style injection but not against script execution.
- With `CACHE_URL` unset, throttling counters live per process. Several workers therefore apply separate limits.
- SQLite serializes writers; concurrent write load can cause temporary lock errors.
- Email verification and 2FA are deployment options. An installation that disables both relies on password strength alone.
- Backups are only as safe as their storage. A leaked JSON backup exposes all project content, password hashes and TOTP secrets.
- With `EMAIL_ON=False`, emails are written to the process log. Anyone with log access can use verification and password reset links, so public installations must enable SMTP or disable those flows.
- TOTP secrets are stored unencrypted in the database. A database or backup leak allows generating valid codes; encrypting the column requires an external key management decision.

## Deployment hardening

- Set a unique `SECRET_KEY` of 50 or more characters and `DJANGO_ENV=production`. Startup then rejects short or placeholder secrets and wildcard hosts.
- Serve the application over HTTPS and set `SECURE_SSL_REDIRECT=True`.
- Restrict `ALLOWED_HOSTS` to the deployment host names and list public origins in `CSRF_TRUSTED_ORIGINS`.
- Set `TRUST_X_FORWARDED_FOR=True` only when a controlled reverse proxy overwrites the header.
- Set `CACHE_URL` to Redis when running multiple workers or hosts so login and 2FA throttling is global; both compose files already do this.
- Enable email verification and two-factor authentication when the installation is reachable by untrusted users.
- Configure SMTP before enabling verification or password reset. Without it, users cannot complete those flows.
- Protect the database, backups, media archives and `.env` with restrictive permissions and off-host storage.
- Poll `/health/ready/` and alert on 503 responses.
- Keep Python, Django and the pinned dependencies patched. `pip-audit -r requirements.txt` runs in CI; review its output before each release.
- Review the authentication log and remove or disable unused accounts.

## Dependency policy

- Runtime dependencies are pinned in `requirements.txt`.
- Development and audit tools are pinned separately in `requirements-dev.txt` and are not installed in the container.
- The Redis client is a pinned runtime dependency because the compose files use it for the shared cache. Memcached support remains optional and requires `pymemcache`.
- A dependency is replaced or removed when it is unmaintained or when an advisory has no fixed release.

## Application data handling

Password hashes use the Django password hasher. TOTP backup codes are hashed. Every project record is scoped to its owner. Authentication events are stored with IP address and user agent in `UserAuthLog`; administrators can clear this log from the admin panel. JSON export contains all owned projects, tasks, subtasks and ideas in clear text and must be handled as sensitive data.
