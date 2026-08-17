# CultureMate Deployment Guide

This guide is provider-neutral and does not perform a deployment.

## Runtime assumptions

- Linux Python service for the production Gunicorn command.
- HTTPS terminated by the platform or a trusted reverse proxy.
- Persistent storage when retaining the current SQLite database.
- Python 3.13-compatible runtime and dependencies from `requirements.txt`.

## Build and release

```bash
python -m pip install -r requirements.txt
python -m flask --app run:app db upgrade
python -m flask --app run:app seed-languages
```

Set at minimum:

```text
CULTUREMATE_ENV=production
CULTUREMATE_SECRET_KEY=<strong random secret>
DATABASE_URL=<database URI, optional when persistent SQLite is available>
```

`seed-languages` maintains required catalog data and is separate from Schema migration. `seed-demo` is never part of production startup. Set `DEEPSEEK_API_KEY` only when enabling the Match Assistant.

## Start command

```bash
gunicorn --bind 0.0.0.0:${PORT:-8000} --workers 2 --access-logfile - --error-logfile - wsgi:app
```

Gunicorn is the Linux production WSGI process. Windows development continues to use the documented Flask/PowerShell workflow.

## Health and proxy settings

- Configure platform health checks to `GET /health`.
- Leave `CULTUREMATE_TRUST_PROXY=false` unless exactly one trusted reverse proxy sets `X-Forwarded-*` headers.
- Set it to `true` only for that confirmed topology; the app trusts one proxy hop.

## SQLite persistence

The MVP defaults to `instance/culturemate.db`. Ephemeral deployment filesystems can erase this file during restart or redeployment. A persistent volume is acceptable for a portfolio demo. A long-running public service should migrate to managed PostgreSQL through a separate SQLAlchemy/Alembic change with data-migration testing. V1.7 does not change the database engine or Schema.

## Release safety

- Run migrations before starting new workers.
- Never use `db.create_all()` as a production migration mechanism.
- Never run `seed-demo` in production; the command rejects production mode.
- Keep Secret Keys and DeepSeek credentials in environment settings.
- Add platform-level request/rate limits before broad public access.
