"""Client-side rate limiting for LLM providers (sliding window).

Free tiers cap requests per minute (Groq: about 10 RPM on some models). Instead of
firing requests until the provider answers 429 and then backing off, we pace
ourselves: each (endpoint, model) pair may start at most `rpm` requests in any
60-second window. Callers simply `await limiter.acquire()` before each request.

Sliding window vs token bucket: a token bucket allows short bursts and refills
smoothly; a sliding window enforces "no more than N in any 60 s", which matches
how providers count. One asyncio.Lock per limiter keeps it safe when many attacks
run concurrently in the same process.
"""

import asyncio
import time
from collections import deque


class SlidingWindowLimiter:
    def __init__(self, max_requests: int, window_seconds: float = 60.0):
        if max_requests < 1:
            raise ValueError("max_requests must be at least 1")
        self.max_requests = max_requests
        self.window = window_seconds
        self._starts: deque[float] = deque()
        self._lock = asyncio.Lock()

    async def acquire(self) -> None:
        async with self._lock:
            while True:
                now = time.monotonic()
                while self._starts and now - self._starts[0] >= self.window:
                    self._starts.popleft()
                if len(self._starts) < self.max_requests:
                    self._starts.append(now)
                    return
                # Wait until the oldest request leaves the window.
                await asyncio.sleep(self.window - (now - self._starts[0]))


_limiters: dict[tuple[str, str], SlidingWindowLimiter] = {}


def limiter_for(endpoint: str, model: str, rpm: int) -> SlidingWindowLimiter:
    key = (endpoint, model)
    limiter = _limiters.get(key)
    if limiter is None or limiter.max_requests != rpm:
        limiter = _limiters[key] = SlidingWindowLimiter(rpm)
    return limiter
