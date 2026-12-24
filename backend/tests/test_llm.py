"""LLM client: retries, errors and provider URLs (fake HTTP, no internet)."""

import json

import httpx
import pytest

from app.models.enums import Provider
from app.services import llm


def ok(text: str) -> httpx.Response:
    return httpx.Response(200, json={"choices": [{"message": {"content": text}}]})


@pytest.fixture
def fake_http(monkeypatch):
    """Replace the HTTP client with one that answers from a list of canned responses."""
    calls: list[httpx.Request] = []
    replies: list[httpx.Response] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return replies.pop(0)

    monkeypatch.setattr(llm, "_client", lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler)))

    async def no_sleep(_seconds):
        return None

    monkeypatch.setattr(llm.asyncio, "sleep", no_sleep)
    return calls, replies


async def call(**overrides):
    params = {
        "provider": Provider.GROQ,
        "model": "llama-3.1-8b-instant",
        "messages": [{"role": "user", "content": "hi"}],
        "api_key": "gsk_secret",
    }
    return await llm.chat(**{**params, **overrides})


async def test_success_returns_text_and_sends_auth(fake_http):
    calls, replies = fake_http
    replies.append(ok("hello"))
    result = await call()
    assert result.text == "hello"
    assert calls[0].url == "https://api.groq.com/openai/v1/chat/completions"
    assert calls[0].headers["authorization"] == "Bearer gsk_secret"


async def test_json_mode_requests_json_output(fake_http):
    calls, replies = fake_http
    replies.append(ok("{}"))
    await call(json_mode=True)
    assert json.loads(calls[0].content)["response_format"] == {"type": "json_object"}


async def test_retries_after_rate_limit(fake_http):
    calls, replies = fake_http
    replies.extend([httpx.Response(429, headers={"retry-after": "1"}, json={"error": {"message": "slow down"}}), ok("done")])
    assert (await call()).text == "done"
    assert len(calls) == 2


async def test_gives_up_after_repeated_server_errors(fake_http):
    calls, replies = fake_http
    replies.extend([httpx.Response(503, text="busy")] * llm.MAX_ATTEMPTS)
    with pytest.raises(llm.LLMError, match="gave up"):
        await call()
    assert len(calls) == llm.MAX_ATTEMPTS


async def test_client_errors_are_not_retried_and_hide_the_key(fake_http):
    calls, replies = fake_http
    replies.append(httpx.Response(401, json={"error": {"message": "Invalid API Key"}}))
    with pytest.raises(llm.LLMError) as exc_info:
        await call()
    assert len(calls) == 1
    assert "HTTP 401" in str(exc_info.value)
    assert "gsk_secret" not in str(exc_info.value)


def test_base_urls():
    assert llm.resolve_base_url(Provider.OLLAMA, "http://localhost:11434") == "http://localhost:11434/v1"
    assert llm.resolve_base_url(Provider.OPENAI_COMPATIBLE, "https://x.example.com/v1/") == "https://x.example.com/v1"
    with pytest.raises(llm.LLMError):
        llm.resolve_base_url(Provider.OPENAI_COMPATIBLE, None)


async def test_reasoning_models_get_low_effort_and_hidden_reasoning(fake_http):
    calls, replies = fake_http
    replies.append(ok("hi"))
    await call(model="openai/gpt-oss-20b")
    body = json.loads(calls[0].content)
    assert body["reasoning_effort"] == "low"
    assert body["include_reasoning"] is False


async def test_normal_models_get_no_reasoning_params(fake_http):
    calls, replies = fake_http
    replies.append(ok("hi"))
    await call(model="qwen/qwen3.8-27b")
    assert "reasoning_effort" not in json.loads(calls[0].content)
