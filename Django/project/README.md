# Meme Atlas

Meme Atlas is a Django web application for publishing, browsing, rating, discussing, and organizing memes. It combines a public catalogue with authenticated member features, moderation tools, a REST API, and asynchronous image processing.

## Documentation

- [Installation](docs/installation.md)
- [Usage](docs/usage.md)
- [EC2 deployment](docs/deployment.md)
- [Contributors and License](docs/license.md)

## Deployed application

Public Elastic-IP endpoint:

- Application: <http://16.171.84.161/>
- REST API: <http://16.171.84.161/api/v1/>
- Django Admin: <http://16.171.84.161/admin/>

The deployed instance runs the GitHub version of the project through Docker Compose on Ubuntu EC2. The stack uses Nginx, Gunicorn, Celery, Redis, and PostgreSQL 16. Keep the EC2 instance and Elastic IP associated and running during evaluation.

## Features

- Register, sign in, sign out, view profiles, edit a profile, and access a private member dashboard.
- Use a custom `AbstractUser` model with display name, biography, avatar, and creation date.
- Create and browse categories and tags. Signed-in members can create them. Deleting requires `catalog.delete_category` or `catalog.delete_tag`.
- Upload memes, assign an owner and category, and optionally add tags.
- View, edit, and delete memes with owner and staff authorization.
- Browse memes in a lazy-loaded slideshow ordered by newest or top rating.
- Rate a meme persistently, with one vote per member and meme.
- Comment on memes and manage owned comments.
- Create, browse, edit, and delete collections containing selected memes.
- Browse paginated memes by category, tag, or collection.
- Report memes and review reports through the moderator workflow.
- Use migration-managed `Member` and `Moderator` groups with distinct permissions.
- Search memes, categories, collections, and tags. Live suggestions use HTMX from `https://unpkg.com/htmx.org@2.0.4`.
- Access a paginated Django REST Framework API.
- Generate optimized meme thumbnails asynchronously with Celery and Redis.
- Use custom 404/500 pages, reusable templates, custom template tags/filters, and responsive custom CSS.

## Models

- `User` (`accounts`) — extends `AbstractUser` with `display_name`, `bio`, `avatar`, and `created_at`.
- `Category` (`catalog`) — `name`. Many memes belong to one category.
- `Tag` (`catalog`) — `name`. Many-to-many with `Meme`.
- `Meme` (`memes`) — owner, title, original image, generated thumbnail, category, tags, rating, processing state, and creation date.
- `Showcase` (`showcases`) — owner, title, description, creation date, and many-to-many relationship with memes. It is displayed as a collection.
- `Comment` (`community`) — belongs to a meme and author.
- `Vote` (`community`) — belongs to a meme and voter, with a database constraint allowing only one vote per member and meme.
- `Report` (`community`) — belongs to a meme and reporter, with reason, status, reviewer, and review timestamp.

The project therefore includes two required many-to-many relationships and multiple many-to-one relationships.

## Requirements

### Native development

- Python 3.14
- `pip`
- A virtual environment
- SQLite, which is the default development database

### Docker deployment

- Docker Engine
- Docker Compose v2

The Docker stack uses PostgreSQL 16, Redis, Gunicorn, Celery, and Nginx. Python dependencies, including Django, Django REST Framework, Celery, Pillow, Psycopg, and Gunicorn, are pinned in `requirements.txt`.

## Local installation

Run from the directory containing `manage.py` (`project/`):

```zsh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
cp .env.example .env
```

Generate a development secret:

```zsh
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Place the generated value in `.env` and keep:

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

Initialize and start:

```zsh
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open <http://127.0.0.1:8000/>. Stop the server with `Ctrl+C`.

Eager task mode processes thumbnails during local requests, so Redis and a separate worker are not required for normal native development.

## Docker installation

Create `.env` from `.env.example`, set strong Django and PostgreSQL secrets, and use:

```dotenv
DJANGO_DEBUG=False
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost
DJANGO_CSRF_TRUSTED_ORIGINS=http://127.0.0.1:8080,http://localhost:8080
DJANGO_SESSION_COOKIE_SECURE=False
DJANGO_CSRF_COOKIE_SECURE=False
NGINX_PORT=8080
```

Build and start:

```zsh
docker compose config -q
docker compose up --build
```

In another terminal:

```zsh
docker compose exec web python manage.py createsuperuser
```

Open:

- Application: <http://127.0.0.1:8080/>
- API: <http://127.0.0.1:8080/api/v1/>
- Admin: <http://127.0.0.1:8080/admin/>

Compose starts Nginx, Gunicorn, Celery, Redis, and PostgreSQL 16. Named volumes persist database, Redis, media, and static data.

Stop without deleting data:

```zsh
docker compose down
```

Do not run `docker compose down -v` unless permanent data deletion is intended.

## Getting started in the app

1. Register a member account or sign in.
2. Create a category and any required tags.
3. Use **Create a meme** to upload an image, enter a title, choose a category, and optionally assign tags.
4. Open the member dashboard to manage recent owned content.
5. Create collections and select memes for them.
6. Vote, comment, and report from meme detail pages.
7. Assign a trusted user to the `Moderator` group in Admin to review reports. Sign in at `/admin/` as a superuser, open Users, select the user, add `Moderator` under Permissions, and save. That user must sign out and back in before the Moderation link appears.

The migrations create the `Member` and `Moderator` groups and their distinct permissions. Public registration automatically assigns new users to `Member`.

## REST API

The browsable API starts at `/api/v1/`. Navigation and the footer link to that root. It provides:

- `/api/v1/memes/`
- `/api/v1/categories/`
- `/api/v1/tags/`
- `/api/v1/collections/`
- `/api/v1/comments/`
- `/api/v1/reports/`

The endpoints use DRF `ModelViewSet` and `ReadOnlyModelViewSet` classes behind a router. Meme, collection, comment, and report responses nest a read-only public-user representation for owner and reviewer fields, while relationship IDs remain writable where that matches the domain.

Public resources are read-only where appropriate. API writes use Django session authentication and CSRF protection. Authenticated users can create owned content, while object changes require ownership or staff permission. Duplicate reports and invalid serializer fields return structured `400 Bad Request` validation responses through DRF's standard exception handling.

Report list/review operations require moderator permission. Moderators update a report with `PATCH /api/v1/reports/<id>/` and a `status` value of `open`, `reviewed`, or `dismissed`. The API assigns `reviewed_by` and `reviewed_at` server-side and does not allow clients to rewrite the original reporter, meme, or reason.

## Background processing

Meme thumbnail creation is an asynchronous production workflow built with Celery and Redis.

The upload flow is:

```text
HTML or REST image upload
          ↓
Django/Gunicorn saves the meme in PostgreSQL
          ↓
transaction.on_commit queues generate_meme_thumbnail
          ↓
Redis delivers the task to the Celery worker
          ↓
Pillow generates and stores a JPEG thumbnail
          ↓
Meme processing status becomes ready or failed
```

Using `transaction.on_commit` means the worker never receives a task before the new database record is committed. The same queueing path is used for HTML uploads and REST API uploads. Replacing an image through the REST API clears the stale thumbnail and queues one new task; a text-only update does not regenerate the thumbnail. Collection and report mutations do not queue image work.

After a meme image is saved, the task:

1. Marks the meme as processing.
2. Loads the image and normalizes EXIF orientation.
3. Generates a maximum 640×640 RGB JPEG thumbnail.
4. Stores the thumbnail in shared media storage.
5. Updates the stored processing status.
6. Records an error message if processing fails.
7. Retries transient `OSError` failures with Celery backoff.

Original images remain unchanged. Meme cards and the slideshow use the thumbnail with an original-image fallback. Later slideshow images use browser lazy loading.

The model exposes these states:

- `pending`
- `processing`
- `ready`
- `failed`

Deleted memes are treated as safe no-op tasks so a worker race cannot recreate or fail on removed content. Replacing an image clears its stale thumbnail before queueing the new task. Deleting a meme removes both original and thumbnail files.

The Celery task has tests for successful thumbnail generation, image dimensions, deleted-object races, persisted failure state, and retry behavior.

Celery Beat runs `retry_incomplete_thumbnails` every five minutes. The worker then requeues pending memes older than one minute and processing memes older than fifteen minutes. Failed memes are not requeued.

### Verifying async processing on Docker/EC2

Upload a meme, then inspect the worker:

```zsh
docker compose logs --tail=100 worker
docker compose logs --tail=50 beat
```

Check the newest meme in the deployed database:

```zsh
docker compose exec web python manage.py shell -c \
  "from memes.models import Meme; m=Meme.objects.latest('id'); print(m.processing_status, bool(m.thumbnail), repr(m.processing_error))"
```

A successful task prints:

```text
ready True ''
```

Native development uses Celery eager mode by default, while Docker Compose sets `CELERY_TASK_ALWAYS_EAGER=False` and runs a real Redis-backed worker container.

## Configuration and security

Sensitive values are supplied through `.env` or the deployment environment. `.env`, local databases, media, collected static files, and virtual environments are ignored by Git.

Security includes:

- CSRF protection for forms and session-authenticated API requests.
- Template auto-escaping.
- Django ORM queries instead of manually built SQL.
- Image type and size validation.
- Owner, staff, and moderator checks in views and API permissions.
- Protected category deletion.
- Environment-controlled cookie, HTTPS, and HSTS settings.
- PostgreSQL, Redis, media, and static persistence through named volumes.

For HTTPS:

```dotenv
DJANGO_CSRF_TRUSTED_ORIGINS=https://your-domain.example
DJANGO_SESSION_COOKIE_SECURE=True
DJANGO_CSRF_COOKIE_SECURE=True
DJANGO_SECURE_SSL_REDIRECT=True
DJANGO_SECURE_HSTS_SECONDS=31536000
DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS=True
```

Do not enable secure cookies or HTTPS redirects on a plain-HTTP Elastic-IP endpoint.

## Project structure

- `accounts/` — custom user, registration, profiles, dashboard.
- `api/` — REST serializers, permissions, viewsets, and tests.
- `catalog/` — categories and tags.
- `community/` — comments, votes, reports, and moderation.
- `config/` — settings, root URLs, Celery, search, and custom errors.
- `memes/` — meme CRUD, voting, slideshow, storage, and thumbnail tasks.
- `showcases/` — user-owned collections.
- `templates/` — shared base, search, pagination, and custom error templates.
- `docker/` — container entrypoint and Nginx configuration.
- `media/` — uploaded images and generated thumbnails at runtime.

## Useful commands

```zsh
python manage.py check
python manage.py showmigrations
python manage.py migrate
python manage.py makemigrations --check --dry-run
python manage.py test --verbosity 2
docker compose config -q
docker compose ps
```

## Deployment

The verified low-cost cloud deployment runs Docker Compose on one Ubuntu EC2 instance with an Elastic IP, Gunicorn, Nginx, PostgreSQL 16, Redis, and Celery. See [EC2 deployment](docs/deployment.md) for setup, security-group, persistence, update, and backup steps.

Production installation is intentionally the Docker Compose path:

1. Provision an Ubuntu EC2 instance and associate an Elastic IP.
2. Open only SSH, HTTP/HTTPS, and no public database/worker ports.
3. Install Docker Engine and Docker Compose.
4. Clone the repository into `~/Softuni/Django/project`.
5. Create the server-only `.env` with the Elastic IP, trusted origin, and strong Django/PostgreSQL secrets.
6. Set `NGINX_PORT=80`.
7. Run:

   ```zsh
   docker compose config -q
   docker compose up -d --build
   docker compose exec web python manage.py createsuperuser
   ```

The complete command-by-command production procedure is in [Production EC2/Elastic IP installation](docs/deployment.md). It includes Docker installation, security groups, environment variables, migration/static startup, verification, updates, backups, and HTTPS settings.

