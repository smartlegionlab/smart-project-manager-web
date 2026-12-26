# Deployment

This document covers three deployment classes. Choose one, then work through `PRODUCTION_CHECKLIST.md` before exposing the service.

- Workstation or home server, SQLite, no email.
- Private network behind a router, container or systemd, optional SMTP.
- Public HTTPS host behind Nginx or Caddy, PostgreSQL, SMTP and 2FA.

The application is a single Django process with WhiteNoise serving static files. It has no background worker, no message broker and no external service dependency unless you configure PostgreSQL, Redis or SMTP.

## Requirements

- Python 3.11 or newer, or Docker with Compose.
- PostgreSQL 16 only when `DB_ENGINE=postgresql`.
- A reverse proxy for TLS termination in public deployments.
- A writable directory for the SQLite database or `MEDIA_ROOT`.
- A Redis instance for the cache, or a writable directory when `CACHE_URL` uses the file backend.

## Environment baseline

Copy `.env.example` to `.env` and set at least:

| Variable | Production value |
|---|---|
| `DJANGO_ENV` | `production` |
| `DEBUG` | `False` |
| `SECRET_KEY` | 50 or more random characters |
| `ALLOWED_HOSTS` | comma-separated host names, no wildcards |
| `SECURE_SSL_REDIRECT` | `True` when served over HTTPS |
| `CSRF_TRUSTED_ORIGINS` | `https://your-host` when a proxy terminates TLS |
| `TRUST_X_FORWARDED_FOR` | `True` only behind a trusted proxy |
| `TIME_ZONE` | your local zone, for example `Europe/Berlin` |
| `EMAIL_ON` | `True` on a public host, or disable registration and password reset |

With `DJANGO_ENV=production` the application refuses to start when `SECRET_KEY` is shorter than 50 characters, contains a placeholder marker such as `change-me`, or when `ALLOWED_HOSTS` contains `*`. `DEBUG=True` is forced to `False`. This prevents an accidentally public development instance.

Generate a key:

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

## Option 1: systemd and a reverse proxy

Install the application:

```bash
sudo useradd --system --home /srv/spm --shell /usr/sbin/nologin spm
sudo mkdir -p /srv/spm
sudo chown spm:spm /srv/spm
sudo -u spm git clone https://github.com/smartlegionlab/smart-project-manager-web.git /srv/spm
cd /srv/spm
sudo -u spm python3 -m venv .venv
sudo -u spm .venv/bin/pip install --upgrade pip
sudo -u spm .venv/bin/pip install -r requirements.txt
sudo -u spm cp .env.example .env
```

Edit `/srv/spm/.env`, then prepare the runtime:

```bash
sudo -u spm .venv/bin/python manage.py migrate
sudo -u spm .venv/bin/python manage.py collectstatic --noinput
sudo -u spm .venv/bin/python manage.py createsuperuser
```

`/etc/systemd/system/spm.service`:

```ini
[Unit]
Description=Smart Project Manager Web
After=network.target postgresql.service
Wants=postgresql.service

[Service]
Type=simple
User=spm
Group=spm
WorkingDirectory=/srv/spm
EnvironmentFile=/srv/spm/.env
Environment=DJANGO_ENV=production
Environment=DEBUG=False
ExecStart=/srv/spm/.venv/bin/gunicorn config.wsgi:application \
    --bind 127.0.0.1:8000 \
    --workers 3 \
    --timeout 60 \
    --access-logfile - \
    --error-logfile -
Restart=always
RestartSec=5
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=full
ReadWritePaths=/srv/spm/media /srv/spm/staticfiles /srv/spm/data
UMask=0027

[Install]
WantedBy=multi-user.target
```

Adjust `ReadWritePaths` for the SQLite and cache locations. Enable and start:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now spm
sudo systemctl status spm
curl -fsS http://127.0.0.1:8000/health/ready/
```

### Nginx

```nginx
server {
    listen 80;
    server_name projects.example.com;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl http2;
    server_name projects.example.com;

    ssl_certificate     /etc/letsencrypt/live/projects.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/projects.example.com/privkey.pem;

    client_max_body_size 20m;

    location /media/ {
        alias /srv/spm/media/;
        expires 7d;
        add_header Cache-Control "public";
    }

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Request-ID $request_id;
        proxy_read_timeout 60s;
    }
}
```

Static files are served by WhiteNoise from `/srv/spm/staticfiles`; no Nginx alias is required for `/static/`.

Issue a certificate:

```bash
sudo apt install certbot python3-certbot-nginx
sudo certbot --nginx -d projects.example.com
```

For Nginx, set `TRUST_X_FORWARDED_FOR=True` and `CSRF_TRUSTED_ORIGINS=https://projects.example.com`. Nginx overwrites `X-Forwarded-For` with the client address and appends the proxy chain, so the application takes the first entry.

### Caddy

```caddyfile
projects.example.com {
    encode gzip
    handle_path /media/* {
        root * /srv/spm/media
        file_server
    }
    reverse_proxy 127.0.0.1:8000 {
        header_up X-Real-IP {remote_host}
        header_up X-Request-ID {http.request.uuid}
    }
}
```

Caddy obtains and renews certificates automatically. Keep `TRUST_X_FORWARDED_FOR=True` and add the public origin to `CSRF_TRUSTED_ORIGINS`.

## Option 2: Docker with SQLite

```bash
cp .env.example .env
# Set SECRET_KEY, then optionally DJANGO_SUPERUSER_EMAIL and DJANGO_SUPERUSER_PASSWORD
docker compose up -d --build
docker compose ps
curl -fsS http://127.0.0.1:8000/health/ready/
```

The container applies migrations, collects static files, creates the first superuser when both credentials are present, and starts Gunicorn as the non-root `app` user. Data lives in the named volumes `spm_data` and `spm_media`. The compose file publishes port 8000 on all interfaces; for a public host, bind it to loopback or put a proxy in front.

The compose file starts a `redis:7-alpine` service and sets `CACHE_URL=redis://cache:6379/1`, so throttling and the site configuration cache are shared by all Gunicorn workers. Redis is configured without persistence because it only stores throttling counters and cached configuration.

## Option 3: Docker with PostgreSQL for a public host

```bash
cp .env.example .env
```

Required values in `.env`:

```ini
SECRET_KEY=<50+ random characters>
ALLOWED_HOSTS=projects.example.com
CSRF_TRUSTED_ORIGINS=https://projects.example.com
DB_NAME=smart_project_manager_db
DB_USER=postgres
DB_PASSWORD=<strong password>
DB_ENGINE=postgresql
SECURE_SSL_REDIRECT=True
EMAIL_ON=True
EMAIL_HOST=smtp.example.com
EMAIL_PORT=587
EMAIL_HOST_USER=<smtp user>
EMAIL_HOST_PASSWORD=<smtp password>
DEFAULT_FROM_EMAIL=noreply@example.com
```

Start:

```bash
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml ps
curl -fsS http://127.0.0.1:8000/health/ready/
```

The production compose file:

- Publishes port 8000 on `127.0.0.1` only, for a host reverse proxy.
- Runs PostgreSQL 16 with a persistent volume and a readiness check.
- Waits for the database health before starting the application.
- Sets `TRUST_X_FORWARDED_FOR=True` and HTTPS redirection by default.

Run the same Nginx or Caddy configuration in front of it, pointing to `127.0.0.1:8000`.

## Cache and multiple workers

Throttling counters live in the configured cache. With several Gunicorn workers:

- `CACHE_URL=` (empty) or `locmem://` keeps counters per process. Acceptable for a single user.
- `CACHE_URL=redis://127.0.0.1:6379/1` shares counters between all workers and hosts. This is the default in both compose files, which start a Redis service. For systemd, install Redis on the host and set this value.
- `CACHE_URL=file:///srv/spm/data/cache` is a single-host fallback that shares counters between workers in the same filesystem.
- `CACHE_URL=memcached://127.0.0.1:11211` works when the `pymemcache` package is installed.

## Email

Without SMTP, email is printed to the container log or the systemd journal. Registration, verification, password reset and 2FA notifications still work, but users cannot read the messages. Set `EMAIL_ON=True` and the SMTP variables for any internet-facing installation.

## Upgrades

```bash
sudo -u spm git -C /srv/spm pull --ff-only
sudo -u spm /srv/spm/.venv/bin/pip install -r /srv/spm/requirements.txt
sudo -u spm /srv/spm/.venv/bin/python /srv/spm/manage.py migrate
sudo -u spm /srv/spm/.venv/bin/python /srv/spm/manage.py collectstatic --noinput
sudo systemctl restart spm
curl -fsS http://127.0.0.1:8000/health/ready/
```

For Docker:

```bash
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml ps
```

Migrations run in the entrypoint. Back up the database before every upgrade; see `OPERATIONS.md`.

## Rollback

1. Stop the service.
2. Check out the previous tag, for example `git checkout v1.1.0`.
3. Reinstall dependencies from that tag.
4. Restore the database backup taken before the upgrade if the new release applied destructive migrations.
5. Start the service and check `/health/ready/`.

Application releases do not delete user data on upgrade. Restoring a backup is only required when a migration changes columns in a way the old code cannot read.

## Assets and permissions

- `staticfiles/` is generated by `collectstatic`; never edit it by hand.
- `media/` is empty by default and reserved for future uploads; back it up with the database.
- The SQLite file, `media/`, `data/` and `.env` must not be world-readable.
- The application writes only to the database, the cache directory, `media/` and logs.

## Health endpoints

| Endpoint | Purpose | Expected |
|---|---|---|
| `/health/` | Liveness, no dependencies | 200 `{"status": "ok"}` |
| `/health/ready/` | Database and cache readiness | 200 when both work, 503 otherwise |

Use `/health/` for process supervision and `/health/ready/` for load balancer membership.

Both health endpoints are exempt from HTTPS redirection and the loopback hosts `127.0.0.1` and `localhost` are always allowed in production. Container healthchecks and the `curl` commands in this document therefore work over plain HTTP on the internal interface while the public site still redirects to HTTPS.
