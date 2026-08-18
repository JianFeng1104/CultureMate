# CultureMate

**A Flask language-exchange platform with normalized multilingual profiles, reciprocal partner matching, and a trusted-context DeepSeek match assistant.**

## Overview

CultureMate helps language learners find exchange partners whose native and learning languages complement each other. Users build structured profiles with language direction, learning level and interests, discover candidates, exchange invitations and manage an explicit relationship lifecycle.

The project focuses on relational modeling rather than opaque recommendations. `UserLanguage` represents a normalized many-to-many language profile, while `PartnerRequest` combines directional invitations with a canonical undirected pair identity so A→B and B→A cannot create conflicting relationships. Reciprocal compatibility, exact common interests and learning levels feed an explainable deterministic Match Engine.

The DeepSeek Match Assistant translates natural language into read-only Service calls. It may search public candidates and explain real scores, but cannot edit profiles, send invitations or change relationships. The authenticated user's ID is supplied by trusted server context and is never chosen by the model.

## Key Features

- Session authentication and password hashing.
- Public profile with display name, bio and normalized interest tags.
- Native and learning languages modeled through `UserLanguage`.
- `BEGINNER`, `INTERMEDIATE` and `ADVANCED` learning levels.
- Reciprocal language compatibility and exact interest filtering.
- Deterministic Match Score: language `/60`, interests `/30`, level `/10`.
- Paginated reciprocal-first partner discovery with stable ranking.
- `PENDING / ACCEPTED / REJECTED / CANCELLED / REMOVED` PartnerRequest lifecycle.
- Invitation cancellation, rejection/re-invitation and partner removal.
- DeepSeek V4 Flash Match Assistant with real read-only Tool Calling.
- Independent Alembic history, CSRF and SQLite foreign-key enforcement.

## Demo Preview

### Reciprocal Partner Discovery

![CultureMate reciprocal partner discovery and match scores](docs/screenshots/discover.png)

Discover ranks reciprocal language partners with deterministic language, interest and learning-level scoring; Emma and Amir are real seeded Demo profiles.

### Public Profile and Score Breakdown

![CultureMate public partner profile and score breakdown](docs/screenshots/partner-profile.png)

The public profile exposes only allowed profile fields and explains the `/60`, `/30` and `/10` Match Score components.

### Read-only Match Assistant

![CultureMate read-only match assistant](docs/screenshots/match-assistant.png)

The Match Assistant translates natural-language requirements into read-only Service calls while trusted user identity remains in the authenticated server context.

## Engineering Highlights

- Normalized many-to-many language modeling preserves language direction and level.
- Canonical pair IDs model one relationship identity independently of invitation direction.
- Search, public DTOs and Match Engine output are reused by Web pages and Agent tools.
- The Match Agent receives `current_user_id` only from the authenticated Flask Session.
- Agent tool schemas use canonical language codes from the existing language catalog.
- Alembic manages Schema while fixed language records remain explicit seed data.

## AI Agent Architecture

```text
Natural Language Request
        ↓
DeepSeek V4 Flash
        ↓
Tool Calling
        ↓
Read-only Tool Registry + Trusted User Context
        ↓
Existing Partner Services
        ↓
SQLAlchemy → SQLite
```

The LLM does not calculate language compatibility, common interests, relationship state or Match Score. Those values come from the deterministic Python Match Engine and persisted application data.

Profile bios, display names and interests returned by tools are treated as untrusted application data. This reduces indirect Prompt Injection risk through defense-in-depth without claiming that all model-security risks can be eliminated.

## Architecture

```mermaid
flowchart TD
    Browser --> Routes[Flask SSR Routes]
    Routes --> Services[Partner Services]
    Services --> Models[SQLAlchemy Models]
    Models --> DB[(SQLite)]
    Browser --> Assistant[Match Assistant Route]
    Assistant --> Runner[Bounded Agent Runner]
    Runner <--> DeepSeek[DeepSeek API]
    Runner --> Tools[Read-only Tool Registry]
    Tools --> Services
    Session[Authenticated Session] --> Runner
```

See [Architecture](docs/ARCHITECTURE.md) for layer responsibilities, pair identity and trusted-context details.

## Technology Stack

- Python 3.13
- Flask 3.1 and Jinja2
- Flask-SQLAlchemy / SQLAlchemy 2
- Flask-Migrate / Alembic
- SQLite locally; PostgreSQL-ready deployment through `DATABASE_URL`
- HTML, CSS and vanilla JavaScript
- DeepSeek Chat Completions API with Tool Calling
- Gunicorn production WSGI server
- pytest

## Security

- Werkzeug password hashing and server-side authentication checks.
- CSRF validation on profile and relationship mutations.
- Independent `culturemate_session` cookie with `HttpOnly` and `SameSite=Lax`.
- Production requires an environment Secret Key and enables `Secure` cookies.
- Current-user identity is taken from the Flask Session, not LLM arguments.
- Tool parameters use canonical language enums and strict type/range validation.
- Public DTO and recursive private-field filtering before LLM access.
- Explicit read-only tool allowlist with no dynamic function execution.
- Indirect Prompt Injection defense treats Tool content as untrusted data.
- `nosniff` and conservative referrer-policy response headers.

Strict CSP and distributed Agent rate limiting remain future hardening work.

## Local Setup — Windows PowerShell

```powershell
git clone <your-repository-url>
cd 02_CultureMate_MVP

py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt

# One-time local configuration. Edit .env and add your own values.
Copy-Item .env.example .env

python -m flask --app run:app db upgrade
python -m flask --app run:app seed-languages
python -m flask --app run:app seed-demo
python -m flask --app run:app run --debug --port 5001
```

Open <http://127.0.0.1:5001>. The E-drive workflow remains available:

```powershell
.\scripts\setup_e_drive.ps1
.\scripts\run_e_drive.ps1 -SeedDemo
```

`seed-demo` is idempotent for an empty demo database, refuses to overwrite existing users and is disabled in production. `seed-languages` manages required catalog records separately from demo data.

## Environment Variables

For local development, copy [.env.example](.env.example) to the ignored `.env` file once and edit it locally. `.env` is local only and ignored by Git. Flask startup and the manual Agent smoke script load it automatically, so reopening PowerShell no longer requires setting the same variables again. Existing PowerShell/OS variables take precedence, and production continues to use hosting-platform variables. The application still starts without `.env`; never commit a populated `.env` file.

| Variable | Required | Purpose |
|---|---:|---|
| `CULTUREMATE_ENV` | Production | `development`, `testing`, `demo` or `production` |
| `CULTUREMATE_SECRET_KEY` or `SECRET_KEY` | Production | Flask Session signing secret |
| `CULTUREMATE_DATABASE_URI` | No | Project-specific SQLAlchemy URI override |
| `DATABASE_URL` | No | Deployment-friendly database URI override |
| `DEEPSEEK_API_KEY` | Agent only | Enables the Match Assistant |
| `DEEPSEEK_BASE_URL` | No | Defaults to `https://api.deepseek.com` |
| `DEEPSEEK_MODEL` | No | Defaults to `deepseek-v4-flash` |
| `CULTUREMATE_TRUST_PROXY` | No | Trust exactly one proxy hop when explicitly true |
| `LOG_LEVEL` | No | Standard Python log level; defaults to `INFO` |

Missing `DEEPSEEK_API_KEY` does not affect profile, discovery or invitation workflows; only Agent submissions show a friendly configuration message.

## Database Migrations and Seed Data

```powershell
python -m flask --app run:app db current
python -m flask --app run:app db heads
python -m flask --app run:app db upgrade
python -m flask --app run:app seed-languages
```

Alembic owns Schema changes. `seed-languages` owns the fixed language catalog. Production never uses `db.create_all()` or `seed-demo` as a release mechanism.

## DeepSeek Agent

```powershell
# Put DEEPSEEK_API_KEY in the ignored .env file, then restart the app.
python -m flask --app run:app run --port 5001
```

After login, open `/match-assistant`. The manual smoke test requires an existing complete-profile user ID and is not collected by pytest:

```powershell
python scripts\deepseek_agent_smoke.py --user-id 1
```

## Testing

```powershell
python -m pytest -q
```

Current result: **105 passed**. Automated tests block the real DeepSeek transport and use Fake Clients. Coverage includes authentication, language/profile validation, pair uniqueness, invitation permissions, relationship lifecycle, migrations, Match Engine ranking, trusted Agent context, Prompt Injection hardening and production-readiness behavior.

## Project Structure

```text
culturemate/
├─ agent/          # DeepSeek client, runner, instructions and read-only tools
├─ services/       # Partner discovery, Match Engine and public DTOs
├─ templates/      # Jinja SSR pages and friendly error page
├─ static/         # CSS, JavaScript and local imagery
├─ config.py       # Development/testing/production configuration
├─ models.py       # User, Language, UserLanguage and PartnerRequest
└─ main.py         # Profile and relationship Web workflows
migrations/        # Independent Alembic history
scripts/           # E-drive workflow and manual Agent smoke test
tests/             # Unit, integration, migration and readiness tests
docs/              # Architecture, deployment and screenshot guidance
wsgi.py            # Production WSGI entry point
```

## Demo

Run `seed-demo` only in development. All accounts use password `Demo123!` and fake `example.test` addresses:

| Username | Email | Languages | Portfolio scenario |
|---|---|---|---|
| `xiaoyu` | `xiaoyu@example.test` | Native Chinese, intermediate English | Strong reciprocal match with Emma |
| `emma` | `emma@example.test` | Native English, intermediate Chinese | Accepted partnership |
| `haru` | `haru@example.test` | Native Japanese, beginner Chinese, advanced English | Weaker one-way match and pending invitation |
| `amir` | `amir@example.test` | Native Malay/English, advanced Chinese | Alternative reciprocal candidate |

The seed includes varied interests and learning levels plus accepted and pending relationship states. Credentials are **DEMO ONLY** and are never created automatically in production.

- Screenshot plan: [docs/SCREENSHOTS.md](docs/SCREENSHOTS.md)
- Railway-ready; live demo URL will be added only after a real deployment.

## Production Start

Development uses Flask's server. A Linux production service uses Gunicorn:

```bash
python -m flask --app run:app db upgrade
python -m flask --app run:app seed-languages
gunicorn --bind 0.0.0.0:$PORT --workers 2 wsgi:app
```

Health check: `GET /health` → `{"service":"CultureMate","status":"ok"}`. See [Deployment Guide](docs/DEPLOYMENT.md) before publishing.

## Limitations

- Local development defaults to SQLite; Railway deployment is configured for managed PostgreSQL.
- A live fresh-PostgreSQL migration run remains a deployment-time verification because no local PostgreSQL service is bundled.
- Partner ranking currently performs Python-side scoring and should be optimized for a substantially larger candidate pool.
- The Agent has no persistent chat history, streaming, write actions or distributed per-user rate limit.
- Prompt Injection risk cannot be completely eliminated.
- No public live-demo URL is currently included.
