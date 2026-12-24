"""Collects every v1 route module under the /api/v1 prefix."""

from fastapi import APIRouter

from app.api.v1.routes import health, me, targets

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(me.router)
api_router.include_router(targets.router)
