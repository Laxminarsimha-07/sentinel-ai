"""FastAPI application entry point.

Run locally:  uvicorn app.main:app --reload
API docs:     http://localhost:8000/docs
"""

import asyncio
import contextlib
import logging
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import engine
from app.workers.worker import worker_loop

settings = get_settings()
configure_logging(settings.log_level)
logger = logging.getLogger("sentinel")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    logger.info("Starting %s (%s)", settings.app_name, settings.environment)
    stop = asyncio.Event()
    worker_task = None
    if settings.run_worker_in_api:
        worker_task = asyncio.create_task(worker_loop(stop), name="campaign-worker")
    yield
    if worker_task is not None:
        stop.set()
        worker_task.cancel()  # a running campaign is interrupted; it will be marked failed
        with contextlib.suppress(asyncio.CancelledError):
            await worker_task
    await engine.dispose()  # close database connections cleanly on shutdown
    logger.info("Shutdown complete")


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)

@app.middleware("http")
async def request_context(request: Request, call_next):
    """Give every request an ID and log method, path, status and duration."""
    request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        # Handle crashes HERE (inside the CORS middleware) so the 500 still carries CORS
        # headers. Otherwise the browser hides the real error behind a "CORS error".
        logger.exception("Unhandled error on %s %s [req=%s]", request.method, request.url.path, request_id)
        response = JSONResponse(status_code=500, content={"detail": "Internal server error"})
    duration_ms = (time.perf_counter() - start) * 1000
    response.headers["X-Request-ID"] = request_id
    logger.info(
        "%s %s -> %s (%.1f ms) [req=%s]",
        request.method, request.url.path, response.status_code, duration_ms, request_id,
    )
    return response


# Middleware order matters: the LAST one added runs FIRST (outermost).
# CORS must be outermost so every response, including 500s, gets CORS headers.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)
