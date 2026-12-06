# Installation

## Requirements

### Native development

- Python 3.14
- `pip`
- A virtual environment
- SQLite

### Docker deployment

- Docker Engine
- Docker Compose v2

Python packages, including Django, Django REST Framework, Celery, Pillow, Psycopg, and Gunicorn, are pinned in `requirements.txt`.

## Local installation

Run from the directory containing `manage.py` (`project/`):

```zsh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
cp .env.example .env
```

Generate a secret:

```zsh
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Replace `DJANGO_SECRET_KEY` in `.env` and use:

```dotenv
DJANGO_DEBUG=True
DJANGO_DB_ENGINE=sqlite
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost
DJANGO_CSRF_TRUSTED_ORIGINS=http://127.0.0.1:8000,http://localhost:8000
CELERY_TASK_ALWAYS_EAGER=True
CELERY_TASK_EAGER_PROPAGATES=True
DJANGO_SESSION_COOKIE_SECURE=False
DJANGO_CSRF_COOKIE_SECURE=False
```

Initialize and run:

```zsh
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open <http://127.0.0.1:8000/>. The migrations create the `Member` and `Moderator` groups and their permissions.

Celery eager mode is convenient for native development because thumbnail tasks execute synchronously without a separate worker. Set `CELERY_TASK_ALWAYS_EAGER=False` only when Redis and a worker are running.

## Docker Compose installation

Create and protect `.env`:

```zsh
cp .env.example .env
chmod 600 .env
```

Set unique Django and PostgreSQL secrets. For local HTTP Compose:

```dotenv
DJANGO_DEBUG=False
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost
DJANGO_CSRF_TRUSTED_ORIGINS=http://127.0.0.1:8080,http://localhost:8080
DJANGO_SESSION_COOKIE_SECURE=False
DJANGO_CSRF_COOKIE_SECURE=False
NGINX_PORT=8080
```

Validate and start:

```zsh
docker compose config -q
docker compose up --build
```

In another terminal:

```zsh
docker compose exec web python manage.py createsuperuser
```

Open <http://127.0.0.1:8080/>.

The stack includes:

- Nginx for HTTP, static, and media.
- Gunicorn for Django.
- Celery for asynchronous tasks.
- Celery Beat for the five-minute thumbnail recovery schedule.
- Redis for task messaging/results.
- PostgreSQL 16 for application data.

The web entrypoint applies migrations and collects static files. Compose uses named volumes for persistence.

## Production installation

The supported production installation runs Docker Compose on one Ubuntu EC2 instance with an Elastic IP:

```text
Internet → Elastic IP → EC2
                         ├── Nginx
                         ├── Gunicorn/Django
                         ├── Celery worker
                         ├── Celery Beat
                         ├── Redis
                         └── PostgreSQL 16
```

The production guide covers:

- Instance, EBS, Elastic IP, and security-group setup.
- Docker Engine and Docker Compose installation.
- Repository cloning and server-only `.env` creation.
- PostgreSQL, Redis, Gunicorn, Celery, and Nginx startup.
- Nginx publication on port 80.
- Administrator creation and end-to-end verification.
- Named-volume persistence and EBS snapshot backups.
- Deployment updates and HTTPS settings.

Follow [Production EC2 and Docker Compose deployment](deployment.md) for the complete command-by-command procedure.

## Native Redis/Celery mode

To exercise a real worker outside Docker:

1. Start Redis.
2. Set `CELERY_TASK_ALWAYS_EAGER=False`.
3. Start Django:

   ```zsh
   python manage.py runserver
   ```

4. Start the worker:

   ```zsh
   celery -A config worker --loglevel=info
   ```

5. Start the scheduler:

   ```zsh
   celery -A config beat --loglevel=info
   ```

## Useful commands

```zsh
python manage.py check
python manage.py showmigrations
python manage.py migrate
python manage.py makemigrations --check --dry-run
python manage.py test --verbosity 2
```

Docker checks:

```zsh
docker compose config -q
docker compose ps
docker compose logs --tail=100 web worker beat nginx postgres redis
```

For EC2/Elastic IP installation, continue with [deployment.md](deployment.md).

