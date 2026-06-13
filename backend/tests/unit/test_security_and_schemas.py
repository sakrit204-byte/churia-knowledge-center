"""
BRCRN Knowledge Center — Unit Tests
Tests for security utilities, schema validation, and file service.
No external dependencies required — pure unit tests.
"""

from __future__ import annotations

import uuid

import pytest
from jose import JWTError

from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_bypass_challenge,
    hash_password,
    validate_bypass_confirmation,
    verify_password,
)
from app.schemas.schemas import (
    BypassReviewRequest,
    LoginRequest,
    RegisterRequest,
    SubmitContentRequest,
    SubmitReviewDecisionRequest,
    ContentType,
    ReviewDecision,
    Language,
)


# ── Password Hashing ──────────────────────────────────────────────────────────

class TestPasswordHashing:
    def test_hash_and_verify_correct_password(self):
        plain = "SecureP@ssw0rd!"
        hashed = hash_password(plain)
        assert verify_password(plain, hashed)

    def test_wrong_password_returns_false(self):
        hashed = hash_password("CorrectP@ssw0rd!")
        assert not verify_password("WrongP@ssw0rd!", hashed)

    def test_hash_is_unique_per_call(self):
        plain = "SameP@ssw0rd1!"
        h1 = hash_password(plain)
        h2 = hash_password(plain)
        assert h1 != h2  # bcrypt salt ensures uniqueness

    def test_empty_password_hashes(self):
        # Should not raise — length validation is at schema level
        h = hash_password("")
        assert len(h) > 0


# ── JWT ───────────────────────────────────────────────────────────────────────

class TestJWT:
    def test_access_token_round_trip(self):
        user_id = str(uuid.uuid4())
        token = create_access_token(subject=user_id, role="publisher")
        payload = decode_token(token, expected_type="access")
        assert payload["sub"] == user_id
        assert payload["user_role"] == "publisher"
        assert payload["type"] == "access"

    def test_refresh_token_round_trip(self):
        user_id = str(uuid.uuid4())
        token = create_refresh_token(subject=user_id)
        payload = decode_token(token, expected_type="refresh")
        assert payload["sub"] == user_id
        assert payload["type"] == "refresh"

    def test_wrong_token_type_raises(self):
        token = create_access_token(subject=str(uuid.uuid4()), role="operator")
        with pytest.raises(JWTError, match="Expected token type 'refresh'"):
            decode_token(token, expected_type="refresh")

    def test_tampered_token_raises(self):
        token = create_access_token(subject=str(uuid.uuid4()), role="public")
        tampered = token[:-10] + "tampered!!"
        with pytest.raises(JWTError):
            decode_token(tampered)

    def test_roles_embedded_correctly(self):
        for role in ("public", "publisher", "operator", "reviewer", "superadmin"):
            token = create_access_token(subject=str(uuid.uuid4()), role=role)
            payload = decode_token(token)
            assert payload["user_role"] == role

    def test_jti_unique_per_token(self):
        uid = str(uuid.uuid4())
        t1 = create_access_token(subject=uid, role="public")
        t2 = create_access_token(subject=uid, role="public")
        p1 = decode_token(t1)
        p2 = decode_token(t2)
        assert p1["jti"] != p2["jti"]


# ── Bypass Confirmation ────────────────────────────────────────────────────────

class TestBypassConfirmation:
    def test_confirm_accepted(self):
        assert validate_bypass_confirmation("CONFIRM")

    def test_confirm_case_insensitive(self):
        assert validate_bypass_confirmation("confirm")
        assert validate_bypass_confirmation("Confirm")

    def test_wrong_word_rejected(self):
        assert not validate_bypass_confirmation("YES")
        assert not validate_bypass_confirmation("OK")
        assert not validate_bypass_confirmation("")
        assert not validate_bypass_confirmation("CONFRIM")  # typo

    def test_challenge_is_confirm(self):
        assert generate_bypass_challenge() == "CONFIRM"


# ── Schema Validation ─────────────────────────────────────────────────────────

class TestRegisterSchema:
    def test_valid_registration(self):
        req = RegisterRequest(
            email="researcher@brcrn.gov.np",
            password="SecureP@ssw0rd123!",
            full_name="Ram Bahadur",
            organization="BRCRN",
        )
        assert req.email == "researcher@brcrn.gov.np"

    def test_email_lowercased(self):
        req = RegisterRequest(
            email="Researcher@BRCRN.GOV.NP",
            password="SecureP@ssw0rd123!",
            full_name="Test User",
        )
        assert req.email == "researcher@brcrn.gov.np"

    def test_weak_password_rejected(self):
        from pydantic import ValidationError
        with pytest.raises(ValidationError, match="uppercase letter"):
            RegisterRequest(email="a@b.com", password="alllowercase1!", full_name="Test")

        with pytest.raises(ValidationError, match="special character"):
            RegisterRequest(email="a@b.com", password="NoSpecialChar1", full_name="Test")

        with pytest.raises(ValidationError, match="digit"):
            RegisterRequest(email="a@b.com", password="NoDigitsHere!!", full_name="Test")

    def test_short_password_rejected(self):
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            RegisterRequest(email="a@b.com", password="Sh0rt!", full_name="Test")

    def test_html_in_name_rejected(self):
        from pydantic import ValidationError
        with pytest.raises(ValidationError, match="HTML"):
            RegisterRequest(
                email="a@b.com",
                password="ValidP@ssw0rd!",
                full_name="<script>alert(1)</script>",
            )


class TestBypassSchema:
    def test_valid_bypass_request(self):
        req = BypassReviewRequest(
            reason="Emergency publication needed for ministry briefing tomorrow morning",
            confirmation="CONFIRM",
        )
        assert req.reason

    def test_short_reason_rejected(self):
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            BypassReviewRequest(reason="Too short", confirmation="CONFIRM")

    def test_wrong_confirmation_rejected(self):
        from pydantic import ValidationError
        with pytest.raises(ValidationError, match="CONFIRM"):
            BypassReviewRequest(
                reason="This reason is long enough to pass the minimum length check",
                confirmation="YES",
            )


class TestReviewDecisionSchema:
    def test_approval_without_comment_ok(self):
        req = SubmitReviewDecisionRequest(decision=ReviewDecision.APPROVED)
        assert req.decision == ReviewDecision.APPROVED

    def test_rejection_requires_comment(self):
        from pydantic import ValidationError
        with pytest.raises(ValidationError, match="Comments are required"):
            SubmitReviewDecisionRequest(
                decision=ReviewDecision.REJECTED,
                comments=None,
            )

    def test_rejection_with_short_comment_rejected(self):
        from pydantic import ValidationError
        with pytest.raises(ValidationError, match="Comments are required"):
            SubmitReviewDecisionRequest(
                decision=ReviewDecision.REJECTED,
                comments="too short",
            )

    def test_revision_requires_comment(self):
        from pydantic import ValidationError
        with pytest.raises(ValidationError, match="Comments are required"):
            SubmitReviewDecisionRequest(
                decision=ReviewDecision.REVISION_REQUESTED,
                comments=None,
            )

    def test_valid_rejection_with_comment(self):
        req = SubmitReviewDecisionRequest(
            decision=ReviewDecision.REJECTED,
            comments="The methodology section is missing key citations and data sources.",
        )
        assert req.decision == ReviewDecision.REJECTED


class TestContentSchema:
    def test_tags_deduplicated(self):
        req = SubmitContentRequest(
            title="Study on Churia watershed management practices",
            content_type=ContentType.RESEARCH_PAPER,
            tags=["churia-hills", "watershed-management", "churia-hills"],  # duplicate
        )
        assert req.tags.count("churia-hills") == 1

    def test_tags_lowercased(self):
        req = SubmitContentRequest(
            title="Churia hills biodiversity assessment study",
            content_type=ContentType.JOURNAL,
            tags=["CHURIA-HILLS", "Biodiversity"],
        )
        assert all(t == t.lower() for t in req.tags)

    def test_html_in_title_rejected(self):
        from pydantic import ValidationError
        with pytest.raises(ValidationError, match="HTML"):
            SubmitContentRequest(
                title="<img src=x onerror=alert(1)>",
                content_type=ContentType.BROCHURE,
            )


# ── File Service ──────────────────────────────────────────────────────────────

class TestStoragePathGeneration:
    def test_path_uses_uuid_not_original_filename(self):
        from app.services.file_service import generate_storage_path
        path = generate_storage_path(
            content_id="abc-123",
            mime_type="application/pdf",
            folder="pending",
        )
        assert "abc-123" in path
        assert "pending/" in path
        assert path.endswith(".pdf")
        # Original filename never appears
        assert "original" not in path
        assert "document" not in path

    def test_correct_extension_for_mime(self):
        from app.services.file_service import generate_storage_path
        cases = {
            "application/pdf": ".pdf",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
            "image/jpeg": ".jpg",
            "image/png": ".png",
            "image/webp": ".webp",
        }
        for mime, expected_ext in cases.items():
            path = generate_storage_path("test-id", mime)
            assert path.endswith(expected_ext), f"Expected {expected_ext} for {mime}"

    def test_each_path_is_unique(self):
        from app.services.file_service import generate_storage_path
        paths = {
            generate_storage_path("same-content-id", "application/pdf")
            for _ in range(100)
        }
        assert len(paths) == 100  # All unique


@pytest.mark.asyncio
class TestMagicBytesDetection:
    async def test_pdf_detected(self):
        from app.services.file_service import validate_file_magic_bytes
        pdf_bytes = b"%PDF-1.4 fake pdf content for testing purposes..."
        mime = await validate_file_magic_bytes(pdf_bytes)
        assert mime == "application/pdf"

    async def test_png_detected(self):
        from app.services.file_service import validate_file_magic_bytes
        png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
        mime = await validate_file_magic_bytes(png_bytes)
        assert mime == "image/png"

    async def test_jpeg_detected(self):
        from app.services.file_service import validate_file_magic_bytes
        jpeg_bytes = b"\xff\xd8\xff\xe0" + b"\x00" * 100
        mime = await validate_file_magic_bytes(jpeg_bytes)
        assert mime == "image/jpeg"
