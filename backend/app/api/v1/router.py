"""
BRCRN Knowledge Center — Main Router
Aggregates all API v1 endpoints under a unified router structure.
"""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.endpoints.auth import router as auth_router
from app.api.v1.endpoints.files import router as files_router
from app.api.v1.endpoints.content import router as content_router
from app.api.v1.endpoints.review import router as review_router
from app.api.v1.endpoints.gateway import router as gateway_router

api_router = APIRouter()

api_router.include_router(auth_router)
api_router.include_router(files_router)
api_router.include_router(content_router)
api_router.include_router(review_router)
api_router.include_router(gateway_router)
