# CultureMate Deployment Guide

This guide prepares a Railway deployment but does not create or deploy a service.

## Runtime assumptions

- Linux Python service for the production Gunicorn command.
- HTTPS terminated by the platform or a trusted reverse proxy.
- Managed PostgreSQL for Railway; local development continues to default to SQLite.
- Python 3.13-compatible runtime and dependencies from `requirements.txt`.

## Build and release

```bash
python -m pip install -r requirements.txt
python -m flask --app run:app db upgrade
```

`railway.json` runs only the Schema migration as a pre-deploy step. Seed data remains an explicit administrative action.

## Railway variables

For a complete portfolio demo, configure these names in the Railway Web Service:

```text
CULTUREMATE_ENV=demo
SECRET_KEY=<set a strong secret in Railway>
DATABASE_URL=${{Postgres.DATABASE_URL}}
DEEPSEEK_API_KEY=<set only in Railway>
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-v4-flash
CULTUREMATE_TRUST_PROXY=true
```

`Postgres` is an example service name. Adjust the reference to match the PostgreSQL service in the same Railway project. Do not paste or commit its generated credentials. `CULTUREMATE_SECRET_KEY` may be used instead of the generic `SECRET_KEY`.

Use `CULTUREMATE_ENV=production` for a non-demo production service. The Agent variables are optional when the Match Assistant is intentionally disabled; the normal Web application and `/health` remain available without them. Railway variables override local files, and `demo`/`production` never load `.env`.

## Start command

```bash
gunicorn --bind 0.0.0.0:$PORT --workers 2 wsgi:app
```

Gunicorn is the Linux production WSGI process. Windows development continues to use the documented Flask/PowerShell workflow.

## Health and proxy settings

- Configure platform health checks to `GET /health`.
- Leave `CULTUREMATE_TRUST_PROXY=false` unless exactly one trusted reverse proxy sets `X-Forwarded-*` headers.
- Set it to `true` only for that confirmed topology; the app trusts one proxy hop.

## PostgreSQL and migrations

`DATABASE_URL` accepts Railway's `postgresql://` form and is normalized to SQLAlchemy's installed psycopg 3 dialect. `python -m flask --app run:app db upgrade` must build an empty database through the complete Alembic history. Application startup never calls `db.create_all()` or `stamp`.

No local PostgreSQL server is installed by this repository. Before a public release, verify the migration history against a disposable PostgreSQL service; never point migration tests at user data.

## Catalog and portfolio demo data

`seed-languages` owns the fixed language catalog separately from Schema migration. In `demo`, one explicit `seed-demo` call also ensures the catalog before adding the portfolio dataset:

```bash
python -m flask --app run:app seed-demo
```

`demo` inherits all production security flags and requires a real environment Secret Key. The command is not part of `railway.json`, Gunicorn startup or application startup. It refuses to run when `CULTUREMATE_ENV=production` and refuses to overwrite a database that already contains users. A non-demo production service can instead run `seed-languages` explicitly after migration.

## Release safety

- Run migrations before starting new workers.
- Never use `db.create_all()` as a production migration mechanism.
- Never run `seed-demo` in production; use `demo` only for an intentional portfolio dataset.
- Keep Secret Keys and DeepSeek credentials in environment settings.
- Add platform-level request/rate limits before broad public access.
