# Production checklist

Every item is either implemented by the application or owned by the operator. The second group is not a defect: the product is deliberately deployment-agnostic, and these concerns belong to the host, the network and the organisation that runs it.

## 1. Configuration

- [ ] `DJANGO_ENV=production`.
- [ ] `DEBUG=False`. The application forces it, but keep the variable explicit.
- [ ] `SECRET_KEY` has 50 or more random characters and is not reused from another service.
- [ ] `ALLOWED_HOSTS` lists exact host names, no `*`.
- [ ] `CSRF_TRUSTED_ORIGINS` contains every public origin, for example `https://projects.example.com`.
- [ ] `TRUST_X_FORWARDED_FOR=True` only when a controlled proxy overwrites the header.
- [ ] `TIME_ZONE` matches the expected due-date behaviour.
- [ ] `.env` is readable only by the service account.

## 2. Transport and proxy

- [ ] HTTPS is terminated by a proxy and HTTP redirects to HTTPS.
- [ ] `SECURE_SSL_REDIRECT=True`.
- [ ] The proxy sends `X-Forwarded-Proto: https`.
- [ ] The proxy overwrites `X-Forwarded-For` instead of appending untrusted values.
- [ ] HSTS is enabled and tested on a staging host first.
- [ ] Request body limits are set for JSON imports, for example `client_max_body_size 20m`.
- [ ] The application port is not reachable from the internet directly.

## 3. Database

- [ ] PostgreSQL 16 for multi-user or public deployments; SQLite only for single-user instances.
- [ ] `DB_PASSWORD` is strong and not reused.
- [ ] Connections come from the application host only, through a firewall rule.
- [ ] Backups run on a schedule and are copied off the host.
- [ ] A restore has been tested at least once.
- [ ] Disk space alerts cover the database volume.

## 4. Cache and throttling

- [ ] With more than one worker or host, `CACHE_URL` points to a file, Redis or Memcached location.
- [ ] The cache directory is writable by the service account and included in backups if it stores anything you care about.
- [ ] Sign-in throttling was verified with several failed attempts.
- [ ] Two-factor throttling was verified when 2FA is enabled.

## 5. Email

- [ ] `EMAIL_ON=True` for any internet-facing installation.
- [ ] SMTP credentials are valid and the sender domain passes SPF, DKIM and DMARC.
- [ ] Verification and password reset emails arrive in a test mailbox.
- [ ] Bounce and complaint handling exists at the mail provider.

Without SMTP, email is written to the process log; users cannot complete verification or password reset, so disable those flows in the admin panel.

## 6. Accounts and access

- [ ] The first superuser exists and its password is stored in a password manager.
- [ ] The default test accounts were removed or their passwords rotated.
- [ ] Registration is enabled only when intended.
- [ ] Email verification is enabled when registration is public.
- [ ] Two-factor authentication is enabled when the installation is reachable by untrusted users.
- [ ] The authentication log is reviewed after the first week and periodically afterwards.
- [ ] Unused accounts are disabled rather than left active.

## 7. Backups and recovery

- [ ] `manage.py backup` or `pg_dump` runs on a schedule.
- [ ] The media directory is included when attachments are introduced.
- [ ] The retention policy is documented: for example 7 daily, 4 weekly, 12 monthly.
- [ ] A restore was executed on a staging instance and the result verified.
- [ ] `.env` and the database backup are stored separately from the application host.

## 8. Monitoring

- [ ] `/health/ready/` is polled by the load balancer or an external check.
- [ ] `/health/` is used by process supervision.
- [ ] Alerts exist for readiness failures, 5xx responses, disk usage and backup failures.
- [ ] Logs are shipped or rotated with a defined retention period.
- [ ] `LOG_FORMAT=json` when a log collector expects structured records.
- [ ] Response time and query counts are sampled after changes with `manage.py query_report`.

## 9. Legal and organisational

- [ ] A privacy policy and terms of use are published if personal data is collected.
- [ ] The data retention period is defined for accounts, projects and authentication logs.
- [ ] A contact address is configured in the site configuration.
- [ ] Incident response steps from `OPERATIONS.md` are known to the operators.
- [ ] Vulnerability reports are routed to the address in `SECURITY.md`.

## 10. Verification after deployment

```bash
curl -fsS https://projects.example.com/health/
curl -fsS https://projects.example.com/health/ready/
curl -sSI https://projects.example.com/login/ | grep -i -E "content-security-policy|permissions-policy|x-frame-options"
```

- [ ] Sign-in works and the session survives a restart.
- [ ] Project, task, subtask and idea creation works.
- [ ] Import and export round trip works with a small file.
- [ ] Admin dashboard and user administration work.
- [ ] A non-superuser cannot open `/admin-panel/`.
- [ ] A second user cannot open another user's project by URL.
- [ ] The interface renders without horizontal scrolling at 360 px and 1280 px.

## Operator responsibilities and extension points

These are intentionally not shipped. Each entry names where to integrate.

### Localisation

The interface is English only. `USE_I18N=True` is already set. To add a language:

1. Add `django.middleware.locale.LocaleMiddleware` after `SessionMiddleware`.
2. Define `LANGUAGES` and `LOCALE_PATHS`.
3. Wrap user-facing strings in `{% trans %}` and `gettext_lazy`.
4. Run `manage.py makemessages -l <code>` and `compilemessages`.
5. Add a language selector or rely on `Accept-Language`.

Templates currently contain literal English text, so wrapping them is a translation project, not a configuration switch.

### Single sign-on

Authentication is local. To add OAuth or SAML, integrate a provider library with `django.contrib.auth` and keep `accounts.User` as the profile model. Map the provider subject to a stable user attribute and provision accounts through a controlled flow.

### File attachments

`MEDIA_ROOT` and `MEDIA_URL` exist and the Docker image provides a media volume. Attachments require a model with owner checks, upload validation, size limits, content type checks and a storage backend. Serve media through the proxy, never through WhiteNoise, and consider object storage for multi-host deployments.

### Real-time updates

Out of scope by design. Add websockets through Django Channels and a channel layer backed by Redis, or poll a JSON endpoint. The current query budgets assume request-response rendering.

### Horizontal scaling

The application scales statelessly except for sessions, cache and media:

- Move sessions to the database (already) and cache to Redis.
- Move media to shared storage.
- Run several containers behind a load balancer with sticky sessions not required for database-backed sessions.

### Observability stack

Application logs are plain stdout. Add a collector, for example Prometheus with `django-prometheus`, OpenTelemetry tracing or Sentry for exceptions. The request identifier is already propagated and can be attached to traces.

### Email deliverability and notifications

The application sends verification, reset and 2FA messages. Transactional providers, bounce handling and notification preferences are deployment concerns.

### WAF, rate limiting at the edge and bot protection

Application throttling covers sign-in and 2FA. Add edge rate limits and a WAF for public deployments. Keep `/health/` and `/health/ready/` allowlisted.

### Auditing beyond sign-ins

The authentication log records successful sign-ins. A full audit trail of data changes requires an application-level audit model or database triggers, plus a retention policy.

### Legal and data subject requests

Export and import cover project data. Account deletion exists for users and administrators. A formal GDPR or similar process, including response timelines and verification of identity, remains an organisational responsibility.
