# CultureMate Architecture

CultureMate separates Web interaction, reciprocal matching rules, relationship lifecycle, persistence, and DeepSeek Tool Calling. The Agent never owns language compatibility rules, pair identity, authorization, or Match Score calculation.

```mermaid
flowchart TD
    A[Browser] --> B[Flask SSR Routes]
    B --> C[Partner Services]
    C --> D[SQLAlchemy Models]
    D --> E[(SQLite)]

    A --> F[Match Assistant Route]
    F --> G[Agent Runner]
    G --> H[DeepSeek API]
    H --> G
    G --> I[Read-only Tool Registry]
    I --> C
```

## Layers

- **Web layer:** authenticated Session, CSRF, profile forms, invitation actions and Jinja rendering.
- **Service layer:** partner discovery, reciprocal ordering, deterministic Match Score and safe public DTOs.
- **Domain/persistence layer:** `User`, `Language`, `UserLanguage` and `PartnerRequest`; directed invitations share one canonical undirected pair identity.
- **Agent layer:** bounded DeepSeek calls and explicit read-only wrappers. The authenticated `current_user_id` travels through trusted server context and is never an LLM argument.
- **Migration/data layer:** Alembic owns Schema; `seed-languages` owns the fixed language catalog; `seed-demo` is development-only data.

## Important invariants

- Native and learning languages use normalized `UserLanguage` rows with learning levels.
- Pair uniqueness prevents conflicting A→B and B→A relationship records.
- Reciprocal compatibility, interests and learning levels feed the deterministic Match Engine.
- Tool-returned profile content is untrusted data, not instructions.
