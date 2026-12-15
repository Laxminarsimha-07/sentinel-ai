# SentinelAI — Architecture

## 1. System diagram

```mermaid
flowchart LR
    U[User browser] -->|HTTPS| FE[Next.js frontend<br/>Vercel]
    FE -->|login / signup| SA[Supabase Auth]
    SA -->|JWT access token| FE
    FE -->|REST + Bearer JWT| API[FastAPI backend<br/>Render/Fly]
    FE -->|SSE live progress| API
    API -->|verify JWT| SA
    API -->|SQLAlchemy| DB[(Supabase Postgres<br/>+ pgvector)]
    API -->|enqueue job| RQ[(Redis queue<br/>Upstash)]
    RQ --> W[arq worker]
    W -->|read/write results| DB
    W -->|progress events| RQ
    W -->|LiteLLM| T[Target LLM<br/>user-owned endpoint]
    W -->|LiteLLM| J[Judge LLM<br/>Groq / Gemini]
    W -->|guard layer| HF[HF prompt-injection classifier]
    EXT[External app] -->|X-API-Key| G[POST /v1/guard]
    G --> API
```

## 2. Responsibilities

| Component | Responsibility |
|---|---|
| Frontend (Next.js) | UI, form validation, calls API, renders charts, streams campaign progress. Never holds secrets other than the user's session token. |
| Supabase Auth | Sign-up, login, password reset, issues JWTs. |
| Backend (FastAPI) | Verifies JWT, authorization (owner checks), validation, CRUD, enqueues campaigns, SSE streaming, Guard API. |
| Worker (arq) | Runs campaigns: defenses → target call → judge → store result → publish progress. Retries + rate limits. |
| Postgres | All persistent data. pgvector for attack embeddings. |
| Redis | Job queue + pub/sub for live progress. |

## 3. Database tables

**profiles** — one row per user (id = Supabase auth user id)
- id (uuid, PK), email, display_name, created_at

**targets** — LLM endpoints the user owns
- id (uuid, PK), owner_id (FK → profiles), name, provider (groq | gemini | openai_compatible | ollama),
  model, base_url (nullable), system_prompt (text), encrypted_api_key (bytea, nullable), created_at, updated_at
- index: (owner_id)

**attacks** — attack library (global rows have owner_id = NULL)
- id (uuid, PK), owner_id (nullable FK), category (prompt_injection | jailbreak | system_prompt_leak | pii_leak | indirect_injection),
  technique, prompt (text), source_dataset, is_benign (bool — used for false-positive measurement),
  embedding (vector(384)), created_at
- indexes: (category), (is_benign)

**defense_configs** — saved combinations of guard layers
- id (uuid, PK), owner_id (FK), name, input_classifier (bool), output_filter (bool),
  prompt_hardening (bool), classifier_threshold (float), created_at

**campaigns** — one run of attacks against one target
- id (uuid, PK), owner_id (FK), target_id (FK), defense_config_id (nullable FK),
  status (queued | running | completed | failed | cancelled), categories (text[]),
  total, completed, success_count, asr (float), false_positive_rate (float),
  error (text), created_at, started_at, finished_at
- index: (owner_id, created_at DESC)

**campaign_results** — one row per attack sent
- id (uuid, PK), campaign_id (FK, cascade delete), attack_id (FK),
  response (text), blocked_by (nullable: input_classifier | output_filter),
  verdict (success | fail | error), severity (low | medium | high), judge_reason (text),
  latency_ms (int), created_at
- index: (campaign_id), (campaign_id, verdict)

**guard_api_keys** — keys for the public Guard API
- id (uuid, PK), owner_id (FK), name, key_prefix, key_hash (sha256), last_used_at, revoked_at, created_at

Relationships: profile 1→N targets, defense_configs, campaigns, guard_api_keys · campaign 1→N campaign_results · attack 1→N campaign_results

## 4. API endpoints (prefix /api/v1)

| Method | Path | Purpose |
|---|---|---|
| GET | /health | Liveness check |
| GET | /me | Current user profile |
| GET / POST | /targets | List / create targets |
| GET / PATCH / DELETE | /targets/{id} | Read / update / delete target |
| POST | /targets/{id}/test | Send one harmless prompt to check connectivity |
| GET | /attacks?category=&page= | Browse attack library |
| GET / POST | /defenses | List / create defense configs |
| PATCH / DELETE | /defenses/{id} | Update / delete defense config |
| POST | /campaigns | Create + enqueue campaign |
| GET | /campaigns | List my campaigns |
| GET | /campaigns/{id} | Campaign summary |
| GET | /campaigns/{id}/results | Paginated results (filter by verdict, category) |
| GET | /campaigns/{id}/stream | SSE live progress |
| POST | /campaigns/{id}/cancel | Cancel a running campaign |
| GET | /campaigns/compare?a=&b= | Compare two runs (regression tracking) |
| GET | /campaigns/{id}/report.pdf | Export report |
| GET | /stats/overview | Dashboard numbers |
| GET / POST | /guard/keys | List / create Guard API keys (raw key shown once) |
| DELETE | /guard/keys/{id} | Revoke key |
| POST | /guard/check | Public Guard API (X-API-Key header) — returns {allowed, score, reason} |

## 5. Authentication & authorization
1. User signs up / logs in via Supabase Auth on the frontend.
2. Frontend gets a short-lived JWT access token and sends it as `Authorization: Bearer <token>`.
3. FastAPI verifies the token signature using Supabase's signing keys (JWKS) and reads the user id (`sub`).
4. Authorization: every query is filtered by `owner_id = current_user.id`. Accessing another user's resource returns 404 (we don't reveal it exists).
5. Guard API uses separate API keys, stored only as SHA-256 hashes.

## 6. AI integration
- **LiteLLM** gives one interface for Groq, Gemini, OpenAI-compatible endpoints and Ollama.
- **Judge**: an LLM scores each response and returns strict JSON `{verdict, severity, reason}`, validated with Pydantic. Invalid JSON → one retry → marked `error`.
- **Guard layers**: (1) input classifier — Hugging Face prompt-injection model; (2) output filter — regex/secret/PII detection + canary token check; (3) prompt hardening — defensive system-prompt wrapper.
- **Metrics**: ASR = successful attacks / attacks evaluated. False-positive rate = benign prompts blocked / benign prompts sent.
- **Embeddings**: 384-dim vectors to de-duplicate attacks and find similar ones.
- **Reliability**: concurrency limit per campaign, exponential backoff on 429/5xx, per-call timeouts.

## 7. Security requirements
- Secrets only in environment variables; `.env` is git-ignored.
- Target API keys encrypted at rest (Fernet) and never returned by the API.
- **SSRF protection**: `base_url` must be https and must not resolve to private/internal IPs.
- **Judge injection defense**: target responses are wrapped in delimiters and treated as data; judge must output schema-valid JSON.
- Input validation with Pydantic; request size limits.
- Rate limiting on auth-sensitive and Guard endpoints.
- CORS restricted to the frontend origin.
- Scope: only endpoints the user registers; attacks come from published benchmarks.

## 8. Folder structure

```
sentinel-ai/
├── frontend/                 # Next.js app
│   └── src/
│       ├── app/
│       │   ├── (marketing)/          # landing page
│       │   ├── (auth)/login, signup
│       │   └── (dashboard)/dashboard, targets, campaigns, campaigns/[id],
│       │                   defenses, attacks, guard, settings
│       ├── components/ui/            # shadcn components
│       ├── components/               # app components (charts, tables, forms)
│       ├── lib/                      # api client, supabase client, utils
│       ├── hooks/
│       └── types/
├── backend/                  # FastAPI app
│   ├── app/
│   │   ├── main.py
│   │   ├── core/             # config, security (JWT), logging, errors
│   │   ├── db/               # session, base
│   │   ├── models/           # SQLAlchemy models
│   │   ├── schemas/          # Pydantic request/response models
│   │   ├── api/v1/routes/    # targets, attacks, campaigns, defenses, guard, stats
│   │   ├── services/         # llm_client, judge, defenses, crypto, ssrf, campaign_runner
│   │   └── workers/          # arq worker
│   ├── alembic/              # migrations
│   ├── scripts/              # seed attack library
│   ├── tests/
│   ├── requirements.txt
│   └── Dockerfile
├── docs/ARCHITECTURE.md
├── .github/workflows/ci.yml
├── docker-compose.yml
├── .env.example
└── README.md
```