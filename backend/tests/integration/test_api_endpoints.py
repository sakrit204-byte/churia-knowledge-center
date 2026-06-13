"""
BRCRN Knowledge Center — Integration Tests
Tests for API endpoints using the test client.
External dependencies (Supabase, DB) are mocked.
"""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient

from tests.conftest import make_content_item, make_jwt_token, make_user, MockSupabaseTable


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
        """Login with wrong credentials must return 401 — not 500."""
        mock_supabase = AsyncMock()
        mock_supabase.auth.sign_in_with_password.side_effect = Exception("Invalid credentials")

        with patch("app.api.v1.endpoints.auth.get_supabase", return_value=mock_supabase), \
             patch("app.api.v1.endpoints.auth.get_supabase_service", return_value=mock_supabase), \
             patch("app.services.audit_service.get_supabase_service", return_value=mock_supabase):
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
        mock_service = AsyncMock()
        mock_service.table.return_value = MockSupabaseTable(
            return_data=mock_content, return_count=1
        )

        with patch("app.api.v1.endpoints.content.get_supabase_service", return_value=mock_service):
            response = await client.get("/api/v1/content")

        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        assert "meta" in data
        assert data["meta"]["total"] == 1

    async def test_filter_by_content_type(self, client: AsyncClient):
        mock_service = AsyncMock()
        mock_service.table.return_value = MockSupabaseTable(return_data=[], return_count=0)

        with patch("app.api.v1.endpoints.content.get_supabase_service", return_value=mock_service):
            response = await client.get("/api/v1/content?content_type=research_paper")

        assert response.status_code == 200

    async def test_invalid_content_type_returns_422(self, client: AsyncClient):
        response = await client.get("/api/v1/content?content_type=invalid_type")
        assert response.status_code == 422

    async def test_get_nonexistent_content_returns_404(self, client: AsyncClient):
        mock_service = AsyncMock()
        mock_service.table.return_value = MockSupabaseTable(return_data=None)

        with patch("app.api.v1.endpoints.content.get_supabase_service", return_value=mock_service):
            response = await client.get(f"/api/v1/content/{uuid.uuid4()}")

        assert response.status_code == 404

    async def test_limit_capped_at_100(self, client: AsyncClient):
        mock_service = AsyncMock()
        mock_service.table.return_value = MockSupabaseTable(return_data=[], return_count=0)

        with patch("app.api.v1.endpoints.content.get_supabase_service", return_value=mock_service):
            response = await client.get("/api/v1/content?limit=9999")

        # FastAPI clamps to max_length=100
        assert response.status_code == 422


# ── Bypass Toggle — Critical Security Tests ───────────────────────────────────

@pytest.mark.asyncio
class TestBypassToggle:
    def _make_auth_headers(self, role: str) -> dict:
        user_id = str(uuid.uuid4())
        token = make_jwt_token(user_id=user_id, role=role)
        return {"Authorization": f"Bearer {token}", "_user_id": user_id}

    async def test_reviewer_cannot_bypass(self, client: AsyncClient):
        """
        CRITICAL: Reviewers must NOT be able to use the bypass toggle,
        even though they have high privilege level.
        """
        reviewer = make_user(role="reviewer")
        token = make_jwt_token(user_id=reviewer["id"], role="reviewer")

        mock_service = AsyncMock()
        mock_service.table.return_value = MockSupabaseTable(return_data=[reviewer])

        with patch("app.api.deps.get_supabase_service", return_value=mock_service), \
             patch("app.api.v1.endpoints.content.get_supabase_service", return_value=mock_service):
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
        assert "Reviewer" in response.json()["detail"] or "Operator" in response.json()["detail"]

    async def test_bypass_requires_confirm_word(self, client: AsyncClient):
        """Server-side confirmation must be enforced — not just frontend."""
        operator = make_user(role="operator")
        token = make_jwt_token(user_id=operator["id"], role="operator")

        mock_service = AsyncMock()
        mock_service.table.return_value = MockSupabaseTable(return_data=[operator])

        with patch("app.api.deps.get_supabase_service", return_value=mock_service):
            response = await client.post(
                f"/api/v1/admin/content/{uuid.uuid4()}/bypass",
                json={
                    "reason": "Emergency publication needed for ministerial briefing tomorrow",
                    "confirmation": "YES",  # wrong word
                },
                headers={"Authorization": f"Bearer {token}"},
            )

        assert response.status_code == 422

    async def test_bypass_reason_too_short_rejected(self, client: AsyncClient):
        operator = make_user(role="operator")
        token = make_jwt_token(user_id=operator["id"], role="operator")

        with patch("app.api.deps.get_supabase_service", return_value=AsyncMock()):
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

        mock_service = AsyncMock()
        mock_service.table.return_value = MockSupabaseTable(return_data=[public_user])

        with patch("app.api.deps.get_supabase_service", return_value=mock_service):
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
    async def test_publisher_cannot_access_admin_endpoint(self, client: AsyncClient):
        publisher = make_user(role="publisher")
        token = make_jwt_token(user_id=publisher["id"], role="publisher")

        mock_service = AsyncMock()
        mock_service.table.return_value = MockSupabaseTable(return_data=[publisher])

        with patch("app.api.deps.get_supabase_service", return_value=mock_service):
            response = await client.get(
                "/api/v1/admin/content",
                headers={"Authorization": f"Bearer {token}"},
            )

        assert response.status_code == 403

    async def test_publisher_cannot_access_audit_logs(self, client: AsyncClient):
        publisher = make_user(role="publisher")
        token = make_jwt_token(user_id=publisher["id"], role="publisher")

        mock_service = AsyncMock()
        mock_service.table.return_value = MockSupabaseTable(return_data=[publisher])

        with patch("app.api.deps.get_supabase_service", return_value=mock_service):
            response = await client.get(
                "/api/v1/admin/audit-logs",
                headers={"Authorization": f"Bearer {token}"},
            )

        assert response.status_code == 403
