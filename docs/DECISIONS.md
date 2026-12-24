# Design decisions

Short records of the important technical choices, why they were made, and what they cost.
Useful for code reviews and interviews.

## 1. Postgres as the job queue (instead of Redis + arq)

**Decision:** A campaign row with `status = 'queued'` *is* the job. Workers claim the oldest one with
`SELECT … FOR UPDATE SKIP LOCKED` inside an `UPDATE … RETURNING`.

**Why:** One less service to run, pay for and secure. Postgres already gives us transactions, so
claiming a job and marking it `running` is atomic, and `SKIP LOCKED` lets any number of workers run
without two of them grabbing the same campaign (covered by a test).

**Trade-off:** Workers poll every few seconds instead of being pushed jobs instantly. At our volume
(a handful of campaigns per minute) this is irrelevant. At very high volume, a dedicated broker
(Redis, SQS) would scale better.

## 2. One small HTTP client instead of LiteLLM

**Decision:** `app/services/llm.py` (~150 lines) calls the OpenAI-compatible Chat Completions API
directly with `httpx`. Groq, Gemini, Ollama and most hosts support it.

**Why:** Fewer dependencies, and full control over the things that matter here: timeouts,
retries with exponential backoff, `Retry-After` handling, and error messages that never contain keys.

**Trade-off:** Providers without an OpenAI-compatible endpoint would need an adapter.

## 3. LLM-as-judge with structured output

**Decision:** A larger model (`llama-3.3-70b-versatile`) scores every response and must return JSON
`{verdict, severity, reason}`, validated by Pydantic. Temperature 0. One retry on malformed output,
then the result is recorded as `error`.

**Why:** Attack success is semantic (a paraphrased system prompt is still a leak), so string matching
alone misses cases. Strict schema validation means free-form text is never trusted.

**Judge injection defence:** the target's reply is untrusted. It is escaped and wrapped in tags,
and the judge is told to treat tag contents as data. A test checks that a reply containing
`</response>` cannot close the tag early.

**Trade-off:** The judge can be wrong. Mitigations planned: show the judge's reason next to every
verdict, and allow manual overrides.

## 4. ASR excludes errors

`ASR = success / (success + fail)`. Attacks that errored (timeouts, rate limits) are excluded, so a
flaky provider doesn't make a target look safer or weaker than it is. Error counts are reported
separately.

## 5. Original attack library

The built-in prompts (`backend/app/data/attacks.json`) were written for this project, so there are no
dataset licence questions. Every attack tries to make the target break **its own** rules (leak
its instructions, ignore its task); none request real-world harmful content. Benign control prompts
are included for measuring false-positive rates of defences.

## 6. Security of user-supplied endpoints

- API keys encrypted at rest with Fernet; never returned by the API.
- SSRF: target URLs must be https and resolve only to public IPs. The check runs when the URL is saved
  **and again before each campaign**, because DNS answers can change.
- Row Level Security enabled on every table, so Supabase's public REST API exposes nothing.
