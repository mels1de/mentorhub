# Diagrams

Architecture views in the [C4 model](https://c4model.com/) (context and containers), the
database schema, and the three flows the thesis describes step by step. They are written in
Mermaid, so GitHub draws them and they change in the same pull request as the code. The
reasons behind each part are in [ARCHITECTURE.md](ARCHITECTURE.md) and the [ADRs](adr/).

## 1. System context

Who uses MentorHub and which outside systems it depends on.

```mermaid
flowchart TB
    mentee(["<b>Mentee</b><br/>looks for a mentor, books sessions,<br/>asks the AI assistant"])
    mentor(["<b>Mentor</b><br/>keeps a profile and working hours,<br/>confirms sessions, writes notes"])
    admin(["<b>Admin</b><br/>manages users and skills,<br/>moderates reviews, follows up leads"])

    hub["<b>MentorHub</b><br/>mentoring marketplace:<br/>catalog, map, bookings, chat,<br/>AI search and assistant"]

    smtp["<b>Email relay</b><br/>SMTP (Mailpit locally)"]
    photon["<b>Photon</b><br/>geocoder for cities"]
    captcha["<b>Turnstile / reCAPTCHA</b><br/>bot check on login and sign-up"]
    llm["<b>Language models</b><br/>Ollama on our side,<br/>or the Anthropic API"]
    tiles["<b>OpenFreeMap</b><br/>map tiles, loaded by the browser"]

    mentee -- "HTTPS, WebSocket" --> hub
    mentor -- "HTTPS, WebSocket" --> hub
    admin -- HTTPS --> hub
    hub -- "sends emails" --> smtp
    hub -- "city → coordinates" --> photon
    hub -- "verifies tokens" --> captcha
    hub -- "embeddings, answers" --> llm
    mentee -. "map view" .-> tiles

    classDef person fill:#08427b,color:#fff,stroke:#052e56
    classDef system fill:#1168bd,color:#fff,stroke:#0b4884
    classDef external fill:#999,color:#fff,stroke:#6b6b6b
    class mentee,mentor,admin person
    class hub system
    class smtp,photon,captcha,llm,tiles external
```

## 2. Containers

What runs inside MentorHub. One codebase for the API and the workers (a modular monolith,
[ADR-0001](adr/0001-modular-monolith.md)); each box is a container in
[compose.prod.yaml](../compose.prod.yaml).

```mermaid
flowchart TB
    user(["User's browser"])

    subgraph hub["MentorHub"]
        direction TB
        web["<b>Web</b> · nginx<br/>serves the Vue 3 SPA,<br/>proxies /api, /ws and files"]
        api["<b>API</b> · FastAPI, Python 3.14<br/>REST, WebSocket, SSE streams<br/>router → service → repository"]
        worker["<b>Worker</b> · Celery<br/>emails, booking events,<br/>AI jobs, outbox relay"]
        beat["<b>Beat</b> · Celery<br/>schedules periodic jobs"]
        db[("<b>Postgres 17</b><br/>PostGIS, pgvector, pg_trgm<br/>all business data")]
        redis[("<b>Redis</b><br/>cache, refresh tokens, rate limits,<br/>pub/sub for live events")]
        mq[["<b>RabbitMQ</b><br/>task queues:<br/>default, emails, ai"]]
        s3[("<b>RustFS</b><br/>S3 storage for avatars")]
        ollama["<b>Ollama</b><br/>local text and<br/>embedding models"]
    end

    obs["<b>Prometheus + Grafana</b><br/>metrics, dashboard, alerts"]

    user -- HTTPS --> web
    user -. "presigned upload / download" .-> web
    web -- "HTTP, WebSocket" --> api
    web -- "/mentorhub/*" --> s3
    api -- "SQL (asyncpg)" --> db
    api -- "cache, tokens, subscribe" --> redis
    api -- "enqueue tasks" --> mq
    api -- "presign URLs" --> s3
    api -- "embed, answer" --> ollama
    beat -- "every 10 s … daily" --> mq
    mq --> worker
    worker -- SQL --> db
    worker -- "publish user:&lt;id&gt;" --> redis
    worker -- "plans, summaries" --> ollama
    obs -. "scrapes /metrics" .-> api

    classDef box fill:#1168bd,color:#fff,stroke:#0b4884
    classDef store fill:#438dd5,color:#fff,stroke:#2e6295
    classDef ext fill:#999,color:#fff,stroke:#6b6b6b
    class web,api,worker,beat,ollama box
    class db,redis,mq,s3 store
    class obs,user ext
```

## 3. Database

The main tables and their keys (Postgres, every id a UUIDv7). Left out: `spatial_ref_sys`
(PostGIS) and `alembic_version`. Overlapping bookings are refused by two exclusion
constraints on `slot` (per mentor and per mentee, for pending and confirmed bookings), not by
the application ([ADR-0018](adr/0018-bookings.md)).

```mermaid
erDiagram
    users ||--o| mentor_profiles : "is a mentor"
    users ||--o{ bookings : "books (mentee)"
    mentor_profiles ||--o{ bookings : "gives"
    mentor_profiles ||--o{ mentor_skills : has
    skills ||--o{ mentor_skills : "used in"
    mentor_profiles ||--o{ availability_rules : "weekly hours"
    mentor_profiles ||--o{ availability_overrides : "days off, extra hours"
    bookings ||--o| reviews : "rated in"
    bookings ||--o| session_notes : "notes"
    mentor_profiles ||--o| mentor_embeddings : "search vector"
    mentor_profiles ||--o{ chats : "mentor side"
    users ||--o{ chats : "mentee side"
    chats ||--o{ chat_messages : contains
    users ||--o{ notifications : receives
    users ||--o{ learning_plans : owns
    users ||--o{ ai_conversations : asks
    ai_conversations ||--o{ ai_turns : contains

    users {
        uuid id PK
        citext email UK
        varchar password_hash "Argon2id"
        varchar role "mentee | mentor | admin"
        bool is_email_verified
        bool is_2fa_enabled
    }
    mentor_profiles {
        uuid id PK
        uuid user_id FK,UK
        varchar display_name
        numeric hourly_rate
        bool is_published
        numeric rating_avg "kept by reviews"
        geography geog "GiST index"
        text search_text "trigram index"
    }
    skills {
        uuid id PK
        citext name UK
        varchar category
        bool is_active
    }
    mentor_skills {
        uuid mentor_id PK,FK
        uuid skill_id PK,FK
    }
    availability_rules {
        uuid id PK
        uuid mentor_id FK
        smallint weekday
        smallint start_minute
        smallint end_minute
    }
    availability_overrides {
        uuid id PK
        uuid mentor_id FK
        date date
        smallint start_minute
        smallint end_minute
    }
    bookings {
        uuid id PK
        uuid mentor_id FK
        uuid mentee_id FK
        tstzrange slot "no overlaps per mentor / mentee"
        varchar status "pending → confirmed → completed"
        numeric price
    }
    reviews {
        uuid id PK
        uuid booking_id FK,UK
        smallint rating "1–5"
        text comment
        varchar moderation
    }
    session_notes {
        uuid id PK
        uuid booking_id FK,UK
        text notes
        text summary "AI"
    }
    chats {
        uuid id PK
        uuid mentor_id FK
        uuid mentee_id FK "one chat per pair"
        timestamptz last_message_at
    }
    chat_messages {
        uuid id PK
        uuid chat_id FK
        uuid sender_id FK
        text body
    }
    notifications {
        uuid id PK
        uuid user_id FK
        varchar kind
        varchar dedupe_key "idempotent delivery"
        timestamptz read_at
    }
    mentor_embeddings {
        uuid mentor_id PK,FK
        vector embedding "HNSW, cosine"
        varchar fingerprint
    }
    knowledge_chunks {
        uuid id PK
        varchar article
        text content
        vector embedding "HNSW, cosine"
    }
    learning_plans {
        uuid id PK
        uuid user_id FK
        text goal
        jsonb weeks
    }
    ai_conversations {
        uuid id PK
        uuid user_id FK
    }
    ai_turns {
        uuid id PK
        uuid conversation_id FK
        smallint position "unique per conversation"
        text question
        text answer
        jsonb sources
    }
    leads {
        uuid id PK
        citext email
        timestamptz consent_at
        timestamptz next_followup_at
    }
    outbox_events {
        uuid id PK
        varchar topic
        jsonb payload "ids only"
        timestamptz published_at "null = waiting"
    }
```

## 4. Login and refresh-token rotation

A short-lived JWT for API calls and an opaque refresh token in an HttpOnly cookie, rotated on
every use; a used token shown again ends the whole login
([ADR-0005](adr/0005-auth-tokens.md), [ADR-0010](adr/0010-auth-implementation.md)).

```mermaid
sequenceDiagram
    autonumber
    actor U as Browser (SPA)
    participant A as API
    participant DB as Postgres
    participant R as Redis

    U->>A: POST /auth/login {email, password}
    A->>R: rate limit login:ip (10 / min)
    A->>DB: SELECT user BY email
    A->>A: Argon2id verify (dummy hash if no user)
    alt 2FA enabled
        A-->>U: 200 {challenge_id} — a code goes by email
        U->>A: POST /auth/2fa/verify {challenge_id, code}
    end
    A->>R: SET auth:rt:sha256(token) {uid, family}<br/>SET auth:fam:{family} (TTL 7 d)
    A-->>U: 200 {access_token (JWT, 15 min)}<br/>Set-Cookie: refresh (HttpOnly, Secure, SameSite=Strict)

    Note over U,A: API calls carry Authorization: Bearer JWT,<br/>the user is loaded from Postgres on each request

    U->>A: POST /auth/refresh (cookie)
    A->>R: Lua: HINCRBY used on auth:rt:… (atomic)
    alt first use
        A->>R: store the new token in the same family
        A-->>U: 200 new JWT + new refresh cookie
    else used again within 10 s (two tabs)
        A-->>U: 401, family kept
    else used again later (stolen token)
        A->>R: DEL family — every token of this login dies
        A-->>U: 401 — the user logs in again
    end
```

## 5. Booking a session

The overlap check is in the database, and the event that notifies the mentor is written in
the same transaction as the booking (transactional outbox,
[ADR-0024](adr/0024-transactional-outbox.md)), then delivered by the worker and pushed to the
mentor's open tabs over the WebSocket ([ADR-0023](adr/0023-realtime-websocket.md)).

```mermaid
sequenceDiagram
    autonumber
    actor Me as Mentee (SPA)
    participant A as API
    participant DB as Postgres
    participant MQ as RabbitMQ
    participant W as Worker
    participant R as Redis
    actor Mo as Mentor (SPA, WebSocket)

    Me->>A: POST /bookings {mentor_id, start, 60 min}
    A->>DB: mentor published? inside working hours?
    A->>DB: one transaction: INSERT booking (slot tstzrange, pending)<br/>+ INSERT outbox_events (booking.requested)
    alt slot overlaps another booking
        DB-->>A: exclusion constraint violated, ROLLBACK
        A-->>Me: 409 slot_taken / mentee_busy (and no event)
    else free
        A-->>Me: 201 booking
        A->>MQ: kick outbox.relay (best effort)
    end
    MQ->>W: outbox.relay (also every 10 s from beat)
    W->>DB: SELECT unpublished … FOR UPDATE SKIP LOCKED
    W->>MQ: emails.booking_event(booking_id, event)
    W->>DB: set published_at
    MQ->>W: emails.booking_event
    W->>DB: INSERT notification (dedupe_key)
    W->>R: PUBLISH user:mentor_id {notification}
    R-->>A: message on the subscribed channel
    A-->>Mo: WebSocket event → bell count and toast
    W->>W: SMTP email to the mentor (retried with backoff)
```

## 6. Asking the AI assistant (RAG)

The answer is built only from the help articles nearest to the question and cites them; it
streams to the browser as server-sent events ([ADR-0028](adr/0028-ai-search-and-models.md),
[ADR-0029](adr/0029-ai-assistant.md)).

```mermaid
sequenceDiagram
    autonumber
    actor U as User (SPA)
    participant A as API
    participant R as Redis
    participant DB as Postgres + pgvector
    participant L as Model (Ollama / Anthropic)

    U->>A: POST /ai/chat {question, conversation_id?}
    A->>R: daily AI limit ai:user:id (50 / day)
    A->>DB: last 3 turns of the conversation
    A->>L: embed(previous question + question)
    L-->>A: vector (768 numbers)
    A->>DB: 4 nearest knowledge_chunks<br/>ORDER BY embedding <=> vector (HNSW)
    A->>L: prompt: numbered sources, "only these facts, cite [n]"
    loop streaming
        L-->>A: next words
        A-->>U: SSE event: delta
    end
    A->>A: keep only the sources the answer really cites
    A->>DB: INSERT ai_turn (question, answer, sources)<br/>in a new session, next position under a lock
    A-->>U: SSE event: done {sources}
    Note over A,U: on a model error: SSE event failed,<br/>nothing saved, the page gives the question back
```
