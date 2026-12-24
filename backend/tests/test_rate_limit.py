"""Sliding-window rate limiter, tested with a fake clock (no real waiting)."""

import asyncio

import pytest

from app.services import rate_limit
from app.services.rate_limit import SlidingWindowLimiter, limiter_for


@pytest.fixture
def fake_clock(monkeypatch):
    """time.monotonic() returns `now`; asyncio.sleep() advances it instantly."""
    state = {"now": 1000.0, "slept": []}

    async def fake_sleep(seconds):
        state["slept"].append(round(seconds, 3))
        state["now"] += seconds

    monkeypatch.setattr(rate_limit.time, "monotonic", lambda: state["now"])
    monkeypatch.setattr(rate_limit.asyncio, "sleep", fake_sleep)
    return state


async def test_allows_up_to_the_limit_without_waiting(fake_clock):
    limiter = SlidingWindowLimiter(3, window_seconds=60)
    for _ in range(3):
        await limiter.acquire()
    assert fake_clock["slept"] == []


async def test_waits_until_the_oldest_request_leaves_the_window(fake_clock):
    limiter = SlidingWindowLimiter(2, window_seconds=60)
    await limiter.acquire()  # t = 1000
    fake_clock["now"] += 10
    await limiter.acquire()  # t = 1010
    await limiter.acquire()  # must wait until t = 1060
    assert fake_clock["slept"] == [50.0]


async def test_never_exceeds_limit_in_any_window(fake_clock):
    limiter = SlidingWindowLimiter(10, window_seconds=60)
    starts = []
    for _ in range(35):
        await limiter.acquire()
        starts.append(fake_clock["now"])
    for i, t in enumerate(starts):
        in_window = [s for s in starts[i:] if s - t < 60]
        assert len(in_window) <= 10


async def test_concurrent_callers_share_the_budget(fake_clock):
    limiter = SlidingWindowLimiter(5, window_seconds=60)
    await asyncio.gather(*(limiter.acquire() for _ in range(5)))
    assert fake_clock["slept"] == []
    await limiter.acquire()
    assert fake_clock["slept"] == [60.0]


def test_one_limiter_per_endpoint_and_model():
    a = limiter_for("https://api.groq.com/openai/v1", "model-a", 10)
    assert limiter_for("https://api.groq.com/openai/v1", "model-a", 10) is a
    assert limiter_for("https://api.groq.com/openai/v1", "model-b", 10) is not a


def test_rejects_invalid_limit():
    with pytest.raises(ValueError):
        SlidingWindowLimiter(0)
