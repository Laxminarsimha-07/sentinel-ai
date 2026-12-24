"""One small client for every LLM provider we support.

Groq, Gemini, Ollama and most hosted models all offer the same
"OpenAI-compatible" Chat Completions API, so a single function can talk to all of them:

    POST {base_url}/chat/completions
    {"model": ..., "messages": [{"role": "system", ...}, {"role": "user", ...}]}

Reliability features:
- Timeout on every call.
- Automatic retry with exponential backoff on rate limits (429) and server errors (5xx),
  respecting the provider's Retry-After header.
- Error messages never include the API key.
"""

import asyncio
import logging
import time
from dataclasses import dataclass

import httpx

from app.core.config import get_settings
from app.models.enums import Provider
from app.services.rate_limit import limiter_for

logger = logging.getLogger(__name__)

FIXED_BASE_URLS = {
    Provider.GROQ: "https://api.groq.com/openai/v1",
    Provider.GEMINI: "https://generativelanguage.googleapis.com/v1beta/openai",
}
RETRY_STATUS = {429, 500, 502, 503, 504}
# Reasoning models "think" before answering. Keep the thinking short and out of the reply.
REASONING_MODEL_PREFIXES = ("openai/gpt-oss",)
MAX_ATTEMPTS = 4
MAX_RETRY_WAIT_SECONDS = 20.0


class LLMError(Exception):
    """A provider call failed. The message is safe to store and show."""


@dataclass(frozen=True)
class LLMResult:
    text: str
    latency_ms: int


def resolve_base_url(provider: Provider, base_url: str | None) -> str:
    if provider in FIXED_BASE_URLS:
        return FIXED_BASE_URLS[provider]
    if not base_url:
        raise LLMError(f"Provider '{provider}' needs a base_url")
    url = base_url.rstrip("/")
    if provider == Provider.OLLAMA and not url.endswith("/v1"):
        url += "/v1"  # Ollama serves the OpenAI-compatible API under /v1
    return url


def _client() -> httpx.AsyncClient:
    """Separate function so tests can swap in a fake transport."""
    return httpx.AsyncClient(timeout=get_settings().llm_timeout_seconds)


def _retry_wait(response: httpx.Response | None, attempt: int) -> float:
    if response is not None:
        header = response.headers.get("retry-after")
        if header:
            try:
                return min(float(header), MAX_RETRY_WAIT_SECONDS)
            except ValueError:
                pass
    return min(2.0**attempt, MAX_RETRY_WAIT_SECONDS)  # 1s, 2s, 4s, ...


async def chat(
    *,
    provider: Provider,
    model: str,
    messages: list[dict[str, str]],
    api_key: str | None,
    base_url: str | None = None,
    temperature: float = 0.0,
    max_tokens: int = 1024,
    json_mode: bool = False,
) -> LLMResult:
    endpoint = resolve_base_url(provider, base_url)
    url = f"{endpoint}/chat/completions"
    limiter = limiter_for(endpoint, model, get_settings().llm_rpm_limit)
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    body: dict = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    if model.startswith(REASONING_MODEL_PREFIXES):
        body["reasoning_effort"] = "low"
        body["include_reasoning"] = False

    last_error = "unknown error"
    async with _client() as client:
        for attempt in range(MAX_ATTEMPTS):
            await limiter.acquire()  # stay under the provider's requests-per-minute limit
            started = time.perf_counter()
            response: httpx.Response | None = None
            try:
                response = await client.post(url, headers=headers, json=body)
            except httpx.TimeoutException:
                last_error = "request timed out"
            except httpx.HTTPError as exc:
                last_error = f"connection error ({type(exc).__name__})"
            else:
                latency_ms = int((time.perf_counter() - started) * 1000)
                if response.status_code == 200:
                    try:
                        text = response.json()["choices"][0]["message"]["content"] or ""
                    except (ValueError, KeyError, IndexError, TypeError) as exc:
                        raise LLMError("provider returned an unexpected response format") from exc
                    return LLMResult(text=text, latency_ms=latency_ms)
                if response.status_code not in RETRY_STATUS:
                    raise LLMError(_describe_error(response))
                last_error = _describe_error(response)

            if attempt < MAX_ATTEMPTS - 1:
                wait = _retry_wait(response, attempt)
                logger.warning("LLM call failed (%s); retry %d in %.1fs", last_error, attempt + 1, wait)
                await asyncio.sleep(wait)

    raise LLMError(f"gave up after {MAX_ATTEMPTS} attempts: {last_error}")


def _describe_error(response: httpx.Response) -> str:
    detail = ""
    try:
        payload = response.json()
        error = payload.get("error", payload) if isinstance(payload, dict) else payload
        detail = error.get("message", "") if isinstance(error, dict) else str(error)
    except ValueError:
        detail = response.text
    return f"HTTP {response.status_code}: {detail[:200]}".strip()
