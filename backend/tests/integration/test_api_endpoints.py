"""
BRCRN Knowledge Center — Integration Tests
Tests for API endpoints using the test client.
The PostgreSQL (asyncpg) layer is mocked — no real DB is required.
"""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient

from tests.conftest import make_content_item, make_jwt_token, make_user


# ── Health Check ──────────────────────────────────────────────────────────────

@pytest.mark.asyncio
class TestHealthCheck:
    async def test_health_returns_200(self, client: AsyncClient):
        with patch("app.db.database.check_db_health", return_value=True):
            response = await client.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "version" in data


# ── Authentication ────────────────────────────────────────────────────────────

@pytest.mark.asyncio
class TestAuthentication:
    async def test_login_invalid_credentials_returns_401(self, client: AsyncClient):
        """Login with an unknown user must return 401 — not 500."""
        # fetchrow returns None → user not found → 401.
        with patch("app.api.v1.endpoints.auth.fetchrow", AsyncMock(return_value=None)):
            response = await client.post("/api/v1/auth/login", json={
                "email": "wrong@example.com",
                "password": "wrongpassword",
            })
        assert response.status_code == 401
        data = response.json()
        # Must not leak whether email exists
        assert "Invalid email or password" in data["detail"]

    async def test_login_missing_body_returns_422(self, client: AsyncClient):
        response = await client.post("/api/v1/auth/login", json={})
        assert response.status_code == 422

    async def test_register_password_too_short_returns_422(self, client: AsyncClient):
        response = await client.post("/api/v1/auth/register", json={
            "email": "test@brcrn.gov.np",
            "password": "short",
            "full_name": "Test User",
        })
        assert response.status_code == 422

    async def test_unauthenticated_admin_endpoint_returns_401(self, client: AsyncClient):
        response = await client.get("/api/v1/admin/content")
        assert response.status_code == 401

    async def test_me_without_token_returns_401(self, client: AsyncClient):
        response = await client.get("/api/v1/auth/me")
        assert response.status_code == 401


# ── Content — Public ──────────────────────────────────────────────────────────

@pytest.mark.asyncio
class TestPublicContent:
    async def test_list_content_returns_200(self, client: AsyncClient):
        mock_content = [make_content_item(status="published")]
        # fetchval → total count, fetch → rows.
        with patch("app.api.v1.endpoints.content.fetchval", AsyncMock(return_value=1)), \
             patch("app.api.v1.endpoints.content.fetch", AsyncMock(return_value=mock_content)):
            response = await client.get("/api/v1/content")

        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        assert "meta" in data
        assert data["meta"]["total"] == 1

    async def test_filter_by_content_type(self, client: AsyncClient):
        with patch("app.api.v1.endpoints.content.fetchval", AsyncMock(return_value=0)), \
             patch("app.api.v1.endpoints.content.fetch", AsyncMock(return_value=[])):
            response = await client.get("/api/v1/content?content_type=research_paper")

        assert response.status_code == 200

    async def test_invalid_content_type_returns_422(self, client: AsyncClient):
        response = await client.get("/api/v1/content?content_type=invalid_type")
        assert response.status_code == 422

    async def test_get_nonexistent_content_returns_404(self, client: AsyncClient):
        with patch("app.api.v1.endpoints.content.fetchrow", AsyncMock(return_value=None)):
            response = await client.get(f"/api/v1/content/{uuid.uuid4()}")

        assert response.status_code == 404

    async def test_limit_capped_at_100(self, client: AsyncClient):
        response = await client.get("/api/v1/content?limit=9999")
        # FastAPI clamps to le=100
        assert response.status_code == 422


# ── Bypass Toggle — Critical Security Tests ───────────────────────────────────

@pytest.mark.asyncio
class TestBypassToggle:
    async def test_reviewer_cannot_bypass(self, client: AsyncClient):
        """
        CRITICAL: Reviewers must NOT be able to use the bypass toggle,
        even though they have a high privilege level.
        """
        reviewer = make_user(role="reviewer")
        token = make_jwt_token(user_id=reviewer["id"], role="reviewer")

        # get_current_user loads the user via deps.fetchrow.
        with patch("app.api.deps.fetchrow", AsyncMock(return_value=reviewer)):
            response = await client.post(
                f"/api/v1/admin/content/{uuid.uuid4()}/bypass",
                json={
                    "reason": "Emergency publication needed for ministerial briefing tomorrow",
                    "confirmation": "CONFIRM",
                },
                headers={"Authorization": f"Bearer {token}"},
            )

        # Reviewer must be denied — 403
        assert response.status_code == 403
        assert "operator" in response.json()["detail"].lower()

    async def test_bypass_requires_confirm_word(self, client: AsyncClient):
        """Server-side confirmation must be enforced — not just the frontend."""
        operator = make_user(role="operator")
        token = make_jwt_token(user_id=operator["id"], role="operator")

        with patch("app.api.deps.fetchrow", AsyncMock(return_value=operator)):
            response = await client.post(
                f"/api/v1/admin/content/{uuid.uuid4()}/bypass",
                json={
                    "reason": "Emergency publication needed for ministerial briefing tomorrow",
                    "confirmation": "YES",  # wrong word — rejected by schema validator
                },
                headers={"Authorization": f"Bearer {token}"},
            )

        assert response.status_code == 422

    async def test_bypass_reason_too_short_rejected(self, client: AsyncClient):
        operator = make_user(role="operator")
        token = make_jwt_token(user_id=operator["id"], role="operator")

        with patch("app.api.deps.fetchrow", AsyncMock(return_value=operator)):
            response = await client.post(
                f"/api/v1/admin/content/{uuid.uuid4()}/bypass",
                json={
                    "reason": "Short",  # < 20 chars
                    "confirmation": "CONFIRM",
                },
                headers={"Authorization": f"Bearer {token}"},
            )

        assert response.status_code == 422

    async def test_public_user_cannot_bypass(self, client: AsyncClient):
        public_user = make_user(role="public")
        token = make_jwt_token(user_id=public_user["id"], role="public")

        with patch("app.api.deps.fetchrow", AsyncMock(return_value=public_user)):
            response = await client.post(
                f"/api/v1/admin/content/{uuid.uuid4()}/bypass",
                json={
                    "reason": "This is a reason that is definitely long enough",
                    "confirmation": "CONFIRM",
                },
                headers={"Authorization": f"Bearer {token}"},
            )

        assert response.status_code == 403


# ── Role Escalation Prevention ────────────────────────────────────────────────

@pytest.mark.asyncio
class TestRoleEscalation:
    async def test_publisher_cannot_access_operator_endpoint(self, client: AsyncClient):
        """Publishers must not reach an operator-only endpoint (bypass window status)."""
        publisher = make_user(role="publisher")
        token = make_jwt_token(user_id=publisher["id"], role="publisher")

        with patch("app.api.deps.fetchrow", AsyncMock(return_value=publisher)):
            response = await client.get(
                "/api/v1/admin/content/bypass-status",
                headers={"Authorization": f"Bearer {token}"},
            )

        assert response.status_code == 403

    async def test_publisher_cannot_access_audit_logs(self, client: AsyncClient):
        publisher = make_user(role="publisher")
        token = make_jwt_token(user_id=publisher["id"], role="publisher")

        with patch("app.api.deps.fetchrow", AsyncMock(return_value=publisher)):
            response = await client.get(
                "/api/v1/admin/audit-logs",
                headers={"Authorization": f"Bearer {token}"},
            )

        assert response.status_code == 403
