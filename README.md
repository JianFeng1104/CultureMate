# CultureMate

**A production-deployed language exchange partner matching platform with structured profile modeling, deterministic match scoring and a read-only AI match assistant.**

CultureMate is a personal portfolio project focused on relational language profiles and an explicit partner-relationship lifecycle. Server-rendered Flask pages and the DeepSeek assistant reuse the same Partner Service Layer, so search results, match scores and public profile data remain deterministic and traceable to application data.

## Live Demo

- Application: <https://culturemate-production.up.railway.app>
- Health check: <https://culturemate-production.up.railway.app/health>

### Demo Account

> **DEMO ONLY**

- Email: `xiaoyu@example.test`
- Password: `Demo123!`

## Product Preview

### Product landing

![CultureMate product landing](docs/screenshots/landing.png)

The public landing page explains the real `/60`, `/30`, `/10` matching model and read-only assistant boundary through a responsive cultural-magazine and postcard interface.

### Reciprocal partner discovery

![CultureMate reciprocal partner discovery](docs/screenshots/discover.png)

Discover combines native language, learning language and exact normalized-interest filters. Reciprocal matches remain first, with deterministic score and stable ordering within each group.

### Public profile and score breakdown

![CultureMate public profile](docs/screenshots/partner-profile.png)

Public profiles expose only approved fields and explain language, common-interest and learning-level score components.

### Read-only Match Assistant

![CultureMate Match Assistant](docs/screenshots/match-assistant.png)

The assistant translates natural-language requirements into validated read-only Service calls. Provider Markdown is rendered through an allowlist sanitizer before Jinja displays it.

## Core Features

- Account registration, login, logout and password hashing.
- Structured profile with display name, bio and normalized interest tags.
- Native and learning languages modeled through normalized `UserLanguage` relationships.
- `BEGINNER`, `INTERMEDIATE` and `ADVANCED` learning levels.
- Partner discovery by native language, learning language and exact interest tag.
- Reciprocal-first pagination with stable deterministic ranking.
- Explainable Match Score: language `/60`, interests `/30`, level `/10`.
- PartnerRequest lifecycle: `PENDING`, `ACCEPTED`, `REJECTED`, `CANCELLED`, `REMOVED`.
- Invitation cancellation, rejection/re-invitation and partner removal.
- Canonical user-pair identity preventing conflicting reverse-direction relationships.
- Service Layer reused by Web routes and Agent tools.
- DeepSeek read-only Match Assistant with safe Markdown presentation and accessible loading feedback.

## Backend Engineering Highlights

- **Relational profile model:** languages are normalized records; direction and learning level live on the UserLanguage relationship.
- **Relationship integrity:** a canonical undirected pair represents one relationship regardless of which user first sends an invitation.
- **Deterministic matching:** reciprocal language compatibility, exact shared interests and compatible learning levels are calculated by Python services rather than the LLM.
- **Database migrations:** Flask-Migrate/Alembic owns schema changes for both local SQLite and production PostgreSQL; language catalog data remains separate from schema migration.
- **Production deployment:** Railway executes Alembic before serving Flask through Gunicorn behind HTTPS.

## Read-only Agent

CultureMate uses DeepSeek Tool Calling as a constrained discovery and explanation interface.

Available business capabilities include:

- `search_partners`
- `get_partner_profile`
- `calculate_match_score`
- `get_common_interests`

Safety boundaries:

- The authenticated `current_user_id` comes from the trusted Flask Session and is never supplied by the model.
- Only explicitly registered read-only tools can execute.
- Tool arguments use strict key, type, length, range and canonical-language validation.
- Public DTOs and recursive filtering remove email, password hashes and other private fields.
- Display names, biographies, interests and database/tool output are treated as untrusted application data.
- No tool can send, accept or cancel invitations, remove partners or modify profiles.
- Provider Markdown is parsed and sanitized with a minimal HTML allowlist; untrusted LLM HTML never reaches Jinja directly.

## Production Architecture

```mermaid
flowchart TD
    Browser --> HTTPS[Railway HTTPS]
    HTTPS --> Gunicorn
    Gunicorn --> Flask[Flask SSR Routes]
    Flask --> Services[Partner Services]
    Services --> ORM[SQLAlchemy]
    ORM --> PostgreSQL[(PostgreSQL)]
```

Agent path:

```mermaid
flowchart TD
    Browser --> Assistant[Match Assistant]
    Assistant --> Runner[Bounded Agent Runner]
    Runner <--> DeepSeek[DeepSeek API]
    Runner --> Tools[Validated Read-only Tools]
    Tools --> Matching[Partner Services + Match Engine]
    Matching --> PostgreSQL[(PostgreSQL)]
    Session[Trusted Flask Session] --> Runner
```

The LLM does not invent profile data or calculate Match Scores. Tool responses come from persisted PostgreSQL data and deterministic services.

## Technology Stack

- Python 3.13
- Flask 3.1, Jinja2 and vanilla JavaScript
- SQLAlchemy 2 and Flask-SQLAlchemy
- Flask-Migrate / Alembic
- PostgreSQL in production; SQLite for isolated local development and tests
- DeepSeek Chat Completions API with Tool Calling
- Markdown + Bleach for sanitized Agent presentation
- Gunicorn
- Railway
- pytest
- Git and GitHub

## Database Migration and Seed Data

Alembic manages schema. Application startup does not call `db.create_all()` to upgrade production databases.

```powershell
python -m flask --app run:app db current
python -m flask --app run:app db heads
python -m flask --app run:app db upgrade
python -m flask --app run:app seed-languages
```

`seed-languages` manages the fixed language catalog separately from schema migration. `seed-demo` is intended only for controlled demo initialization and is not an application-startup migration mechanism.

## Local Setup — Windows PowerShell

```powershell
git clone https://github.com/JianFeng1104/CultureMate.git
cd CultureMate

py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt

Copy-Item .env.example .env
python -m flask --app run:app db upgrade
python -m flask --app run:app seed-languages
python -m flask --app run:app seed-demo
python -m flask --app run:app run --debug --port 5001
```

Open <http://127.0.0.1:5001>. The ignored `.env` file is for local secrets only; hosting environments provide their own variables.

## Important Environment Variables

| Variable | Purpose |
|---|---|
| `CULTUREMATE_ENV` | Selects development, testing, demo or production behavior |
| `CULTUREMATE_SECRET_KEY` | Required production Session-signing secret |
| `DATABASE_URL` | Deployment database URI; Railway supplies a private PostgreSQL reference |
| `DEEPSEEK_API_KEY` | Enables Match Assistant requests |
| `DEEPSEEK_BASE_URL` | DeepSeek API base URL |
| `DEEPSEEK_MODEL` | Configured DeepSeek model |
| `CULTUREMATE_TRUST_PROXY` | Enables the expected single trusted proxy hop |

Never commit a populated `.env`, database credentials or API keys.

## Deployment

Railway deployment uses:

```text
Pre-deploy: python -m flask --app run:app db upgrade
Start:      gunicorn --bind 0.0.0.0:$PORT --workers 2 wsgi:app
Health:     GET /health
```

Production uses a private Railway PostgreSQL connection. PostgreSQL public access is not required.

## Testing

```powershell
python -m pytest -q
python -m pip check
```

Current local result: **132 passed**.

Automated tests use fake provider clients and do not call the real DeepSeek API. Coverage includes authentication, profile validation, relationship lifecycle, foreign keys, migrations, Match Engine ranking, trusted Agent context, Prompt Injection hardening and presentation security.

## Project Structure

```text
culturemate/
├─ agent/          # DeepSeek client, bounded runner and read-only tools
├─ services/       # Discovery, matching, public DTOs and relationship queries
├─ templates/      # Jinja server-rendered pages
├─ static/         # CSS, vanilla JavaScript and local images
├─ presentation.py # Sanitized Agent Markdown rendering
├─ config.py       # Environment-specific configuration
├─ models.py       # User, Language, UserLanguage and PartnerRequest
└─ main.py         # Profile and relationship Web workflows
migrations/        # Independent Alembic history
scripts/           # E-drive setup, launch and Agent smoke test
tests/             # Unit, integration, migration and security regression tests
docs/              # Architecture, deployment and screenshot documentation
railway.json       # Railway build/deploy configuration
wsgi.py            # Gunicorn WSGI entry point
```

## Limitations

- The Agent is intentionally stateless, non-streaming and read-only.
- Matching is deterministic rule scoring, not a learned recommendation model.
- Partner ranking currently performs Python-side scoring and would need optimization for a substantially larger candidate pool.
- Local development defaults to SQLite; the live deployment uses PostgreSQL.
- Distributed rate limiting and persistent Agent conversation history are outside this portfolio scope.
- Prompt Injection risk cannot be eliminated completely; the project uses explicit tools, validation, trusted context and untrusted-data labeling as defense in depth.
