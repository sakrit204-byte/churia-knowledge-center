"""
BRCRN Knowledge Center — API v1 Router
Mounts all endpoint routers under /api/v1.
"""

from fastapi import APIRouter

from app.api.v1.endpoints.auth import (
    router as auth_router,
)

from app.api.v1.endpoints.content import (
    public_router as content_public_router,
)

from app.api.v1.endpoints.content import (
    admin_router as content_admin_router,
)

from app.api.v1.endpoints.review import (
    router as review_router,
)

from app.api.v1.endpoints.files import (
    router as files_router,
)

from app.api.v1.endpoints.admin import (
    admin_router as admin_mgmt_router,
    notif_router,
    health_router,
)

# ─────────────────────────────────────────────
# NEW IMPORT ROUTER
# ─────────────────────────────────────────────

from app.api.v1.endpoints.imports import (
    router as imports_router,
)

from app.api.v1.endpoints.gateway import (
    router as gateway_router,
)

from app.api.v1.endpoints.events import (
    public_router as events_public_router,
    admin_router as events_admin_router,
)

from app.api.v1.endpoints.apikeys import (
    admin_router as apikeys_admin_router,
    data_router as apikeys_data_router,
)

from app.api.v1.endpoints.scraping import (
    router as scraping_router,
)

api_router = APIRouter()

# ─────────────────────────────────────────────
# PUBLIC / USER ROUTES
# ─────────────────────────────────────────────

api_router.include_router(auth_router)

api_router.include_router(
    content_public_router
)

api_router.include_router(
    files_router
)

api_router.include_router(
    review_router
)

api_router.include_router(
    notif_router
)

api_router.include_router(
    gateway_router
)

api_router.include_router(
    events_public_router
)

api_router.include_router(
    events_admin_router
)

api_router.include_router(
    apikeys_data_router
)

api_router.include_router(
    apikeys_admin_router
)

api_router.include_router(
    scraping_router
)

# ─────────────────────────────────────────────
# IMPORT ROUTES
# ─────────────────────────────────────────────

api_router.include_router(
    imports_router,

    prefix="/imports",

    tags=["Imports"],
)

# ─────────────────────────────────────────────
# ADMIN ROUTES
# ─────────────────────────────────────────────

api_router.include_router(
    content_admin_router
)

api_router.include_router(
    admin_mgmt_router
)

# ─────────────────────────────────────────────
# HEALTH ROUTES
# ─────────────────────────────────────────────

api_router.include_router(
    health_router
)