# SentinelAI

**Security testing for AI chatbots.** SentinelAI sends attack prompts to an LLM endpoint you own, checks whether each attack worked, and shows the results in a live report.

**Live demo:** https://sentinel-ai-web-xl6n.onrender.com
(Free hosting: the first load can be slow while the server wakes up.)

## What it does

1. You sign up and add a **target**: the model, its system prompt and, if needed, an API key.
2. You start a **campaign** and choose the attack categories.
3. A background worker sends each attack to the target.
4. A second LLM, the **judge**, decides whether the attack succeeded and gives a reason.
5. The report updates live and shows the **attack success rate** for each category.

The built-in library has 36 attack prompts and 10 harmless control prompts in five categories: prompt injection, jailbreak, system prompt leak, PII leak and indirect injection.

## Tech stack

| Part | Technology |
|---|---|
| Frontend | Next.js, React, TypeScript, Tailwind CSS, TanStack Query |
| Backend | Python, FastAPI, Pydantic, SQLAlchemy (async) |
| Database and login | PostgreSQL and Auth on Supabase, Alembic migrations |
| LLM providers | Groq, Gemini, Ollama and other OpenAI-compatible APIs |
| Testing and deployment | Pytest, Vitest, GitHub Actions, Render |

## How it works

```
Browser (Next.js)
   |  REST + live updates (server-sent events)
   v
FastAPI  ---->  PostgreSQL  <----  Campaign worker
                                     |-->  Target LLM (being tested)
                                     |-->  Judge LLM (scores the reply)
```

## Engineering highlights

- **Job queue in PostgreSQL.** Workers claim jobs with `SELECT ... FOR UPDATE SKIP LOCKED`, so two workers cannot run the same campaign.
- **Access control.** Each user can see only their own targets and campaigns. Row Level Security is enabled on the tables.
- **Protected API keys.** Keys are encrypted before they are stored and are never returned by the API.
- **SSRF protection.** Target URLs must use HTTPS and resolve to public IP addresses. This is checked when a URL is saved and again before a campaign runs.
- **Safe judging.** The judge must return JSON in a fixed format, and the target's reply is treated as untrusted data.
- **Rate limiting.** Calls to LLM providers are paced to stay within free-tier limits.

The reasons and trade-offs are in [docs/DECISIONS.md](docs/DECISIONS.md). The full design is in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Run it locally

You need Python 3.13, Node.js 22, a Supabase project and a Groq API key.

**Backend**

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env          # macOS/Linux: cp .env.example .env
# Fill in the values in .env, then:
alembic upgrade head
python scripts/seed_attacks.py
uvicorn app.main:app --reload
```

API docs: http://localhost:8000/docs

**Frontend** (in a second terminal)

```bash
cd frontend
npm install
copy .env.example .env.local    # macOS/Linux: cp .env.example .env.local
# Fill in your own Supabase URL and publishable key, then:
npm run dev
```

App: http://localhost:3000

## Tests

```bash
cd backend && pytest -q
cd frontend && npm test
```

Database tests are skipped unless `TEST_DATABASE_URL` points to an empty test database. GitHub Actions is set up to run them against PostgreSQL on every push to `main`.

## Next steps

- Add defense layers (input classifier, output filter, prompt hardening) and measure how much each one helps
- Let users add their own attack prompts
- Let users correct a judge's decision

## Responsible use

Test only systems you own or have permission to test.
