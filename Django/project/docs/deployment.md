# EC2 and Docker Compose Deployment

This guide describes the verified low-cost deployment model used for Meme Atlas:

```text
Internet
   ↓
Elastic IP
   ↓
Ubuntu EC2
   └── Docker Compose
       ├── Nginx :80
       ├── Gunicorn/Django
       ├── Celery worker
       ├── Celery Beat
       ├── Redis
       └── PostgreSQL 16
```

This arrangement avoids ECS/Fargate, RDS, ElastiCache, EFS, and load-balancer charges. It is suitable for one-host coursework evaluation, not multi-region or high-availability production.

## 1. Create the EC2 instance

Recommended values:

- Ubuntu Server 24.04.
- `t3.small` or larger.
- 20–30 GB gp3 root EBS volume.
- Default instance storage only; no EFS or FSx.
- Key-pair SSH access.

Associate an Elastic IP with the instance.

Create security-group rules:

| Port | Source | Purpose |
| --- | --- | --- |
| 22 | Your current public IP | SSH |
| 80 | Anywhere | HTTP application |
| 443 | Anywhere, if HTTPS is added | HTTPS |

Do not expose ports 5432, 6379, or 8000.

## 2. Connect

On the local machine:

```zsh
chmod 400 meme_atlas.pem
ssh -i meme_atlas.pem ubuntu@YOUR_ELASTIC_IP
```

## 3. Install Docker

```zsh
sudo apt update
sudo apt install -y ca-certificates curl git

sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg \
  -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc

. /etc/os-release
echo \
  "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu ${VERSION_CODENAME} stable" \
  | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io \
  docker-buildx-plugin docker-compose-plugin

sudo systemctl enable --now docker
sudo usermod -aG docker ubuntu
```

Reconnect through SSH, then verify:

```zsh
docker --version
docker compose version
docker ps
```

## 4. Clone the repository

```zsh
cd ~
git clone https://github.com/plamengrudev/Softuni.git
cd Softuni/Django/project
```

## 5. Create the server environment

Generate two separate secrets:

```zsh
python3 -c "import secrets; print(secrets.token_urlsafe(64))"
python3 -c "import secrets; print(secrets.token_urlsafe(40))"
```

Create `.env`:

```zsh
nano .env
```

Use:

```dotenv
DJANGO_SECRET_KEY=first-generated-secret
DJANGO_DEBUG=False
DJANGO_ALLOWED_HOSTS=YOUR_ELASTIC_IP
DJANGO_CSRF_TRUSTED_ORIGINS=http://YOUR_ELASTIC_IP
DJANGO_SESSION_COOKIE_SECURE=False
DJANGO_CSRF_COOKIE_SECURE=False
DJANGO_SECURE_SSL_REDIRECT=False

DJANGO_DB_ENGINE=sqlite
POSTGRES_DB=meme_atlas
POSTGRES_USER=meme_atlas
POSTGRES_PASSWORD=second-generated-secret
POSTGRES_HOST=postgres
POSTGRES_PORT=5432

CELERY_BROKER_URL=redis://redis:6379/0
CELERY_RESULT_BACKEND=redis://redis:6379/1
CELERY_TASK_ALWAYS_EAGER=False
CELERY_TASK_EAGER_PROPAGATES=False

NGINX_PORT=80
```

Compose overrides `DJANGO_DB_ENGINE=postgres` for its web and worker services. The `sqlite` value keeps native commands from outside Compose separate.

Protect the file:

```zsh
chmod 600 .env
```

Do not commit `.env`.

## 6. Start the stack

```zsh
docker compose config -q
docker compose up -d --build
docker compose ps
```

Expected services:

- `project-nginx-1`
- `project-web-1`
- `project-worker-1`
- `project-beat-1`
- `project-postgres-1`
- `project-redis-1`

Create an administrator:

```zsh
docker compose exec web python manage.py createsuperuser
```

Open:

```text
http://YOUR_ELASTIC_IP/
```

## 7. Verify the deployment

Check PostgreSQL:

```zsh
docker compose exec web python manage.py shell -c \
  "from django.db import connection; print(connection.vendor, connection.settings_dict['HOST'])"
```

Check groups:

```zsh
docker compose exec web python manage.py shell -c \
  "from django.contrib.auth.models import Group; print([(g.name, g.permissions.count()) for g in Group.objects.order_by('name')])"
```

Check worker readiness:

```zsh
docker compose logs --tail=100 worker
docker compose logs --tail=50 beat
```

Upload a meme through the site, then verify processing:

```zsh
docker compose exec web python manage.py shell -c \
  "from memes.models import Meme; m=Meme.objects.latest('id'); print(m.processing_status, bool(m.thumbnail), repr(m.processing_error))"
```

Expected:

```text
ready True ''
```

Verify static and media:

```zsh
curl -I http://127.0.0.1/static/memes/css/site.css
curl -I http://127.0.0.1/api/v1/
```

## 8. Persistence and backup

Named volumes store:

- PostgreSQL data.
- Redis data.
- Uploaded originals and thumbnails.
- Collected static files.

Container rebuilds and `docker compose down` preserve these volumes.

Never run:

```zsh
docker compose down -v
```

unless permanent deletion is intended.

Use EC2/EBS snapshots for the backup strategy. For the cleanest manual snapshot, stop the stack first:

```zsh
docker compose down
```

Create the EBS snapshot in AWS, then restart:

```zsh
docker compose up -d
```

## 9. Update an existing deployment

On the EC2 instance:

```zsh
cd ~/Softuni/Django/project
git pull --ff-only
docker compose config -q
docker compose up -d --build
docker compose ps
```

The `web` entrypoint runs migrations and collects static files during startup. Review migration changes in Git before updating an evaluation environment.

## 10. Optional HTTPS

For a stable domain, terminate TLS through an HTTPS reverse proxy or certificate-enabled Nginx.

After HTTPS is confirmed, update `.env`:

```dotenv
DJANGO_CSRF_TRUSTED_ORIGINS=https://your-domain.example
DJANGO_SESSION_COOKIE_SECURE=True
DJANGO_CSRF_COOKIE_SECURE=True
DJANGO_SECURE_SSL_REDIRECT=True
DJANGO_SECURE_HSTS_SECONDS=31536000
DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS=True
```

Do not enable secure cookies while the evaluated site is available only through plain HTTP.
