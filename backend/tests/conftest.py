"""
BRCRN Knowledge Center — Test Configuration & Fixtures
pytest configuration, shared fixtures, and test helpers.
"""

from __future__ import annotations

import asyncio
import uuid
from typing import AsyncGenerator
from unittest.mock import patch

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient


# ── Event Loop ────────────────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def event_loop():
    """Use a single event loop for all session-scoped async tests."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


# ── App Fixture ───────────────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def test_app() -> FastAPI:
    """
    Create a test FastAPI app with mocked external dependencies.
    The PostgreSQL (asyncpg) layer is mocked per-test — no real DB needed.
    """
    # Patch settings before app import
    with patch.dict("os.environ", {
        "SECRET_KEY": "test-secret-key-that-is-long-enough-for-testing-purposes",
        "DATABASE_URL": "postgresql+asyncpg://test:test@localhost:5432/test",
        "APP_ENV": "development",
        "AI_ENABLED": "false",
        "CLAMAV_ENABLED": "false",
        "RESEND_API_KEY": "",
    }):
        from app.main import create_app  # noqa: PLC0415
        return create_app()


@pytest.fixture
async def client(test_app: FastAPI) -> AsyncGenerator[AsyncClient, None]:
    """Async test client with mocked DB."""
    async with AsyncClient(
        transport=ASGITransport(app=test_app),
        base_url="http://test",
    ) as c:
        yield c


# ── Mock Factories ─────────────────────────────────────────────────────────────

def make_user(
    role: str = "publisher",
    email: str | None = None,
    user_id: str | None = None,
) -> dict:
    """Factory for test user records."""
    return {
        "id": user_id or str(uuid.uuid4()),
        "auth_id": str(uuid.uuid4()),
        "email": email or f"test_{uuid.uuid4().hex[:8]}@brcrn.gov.np",
        "full_name": "Test User",
        "role": role,
        "organization": "Test Org",
        "is_active": True,
        "email_verified": True,
        "mfa_enabled": False,
        "created_at": "2025-01-01T00:00:00Z",
        "last_login_at": None,
        "deleted_at": None,
    }


def make_content_item(
    status: str = "published",
    content_type: str = "research_paper",
    submitted_by: str | None = None,
) -> dict:
    """Factory for test content item records."""
    return {
        "id": str(uuid.uuid4()),
        "title": "Test Research Paper on Churia Conservation",
        "abstract": "This paper examines conservation efforts in the Churia hills of Nepal.",
        "content_type": content_type,
        "submitted_by": submitted_by or str(uuid.uuid4()),
        "author_ids": [],
        "tags": ["churia-hills", "conservation"],
        "language": "en",
        "publication_year": 2024,
        "status": status,
        "bypass_review": False,
        "bypassed_by": None,
        "bypass_reason": None,
        "file_path": f"published/{uuid.uuid4()}/document.pdf",
        "thumbnail_path": None,
        "file_size_bytes": 1024000,
        "original_filename": "research_paper.pdf",
        "view_count": 42,
        "download_count": 15,
        "is_featured": False,
        "ai_summary": "A study on Churia conservation approaches.",
        "metadata": {},
        "created_at": "2025-01-01T00:00:00Z",
        "updated_at": "2025-01-01T00:00:00Z",
        "submitted_at": "2025-01-02T00:00:00Z",
        "published_at": "2025-01-05T00:00:00Z",
        "deleted_at": None,
    }


def make_jwt_token(user_id: str, role: str) -> str:
    """Generate a real JWT token for testing."""
    from app.core.security import create_access_token  # noqa: PLC0415
    return create_access_token(subject=user_id, role=role)
