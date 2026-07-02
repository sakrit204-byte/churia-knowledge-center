"""
BRCRN Knowledge Center — Pydantic Schemas
All request bodies, response models, and shared validators.
Strict validation at the API boundary — never trust raw input.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import (
    BaseModel,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)


# ── Enums (mirror database ENUMs) ────────────────────────────────────────────

class UserRole(str, Enum):
    PUBLIC = "public"
    VIEWER = "viewer"          # registered reader (read-only)
    PUBLISHER = "publisher"    # researcher (institutional account)
    OPERATOR = "operator"
    REVIEWER = "reviewer"
    SUPERADMIN = "superadmin"


class ContentStatus(str, Enum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    REVISION_REQUESTED = "revision_requested"
    REJECTED = "rejected"
    PUBLISHED = "published"
    ARCHIVED = "archived"


class ContentType(str, Enum):
    RESEARCH_PAPER = "research_paper"
    JOURNAL = "journal"
    BROCHURE = "brochure"
    NOTICE = "notice"


class ReviewDecision(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    REVISION_REQUESTED = "revision_requested"


class Language(str, Enum):
    EN = "en"
    NE = "ne"
    BOTH = "both"


# ── Base ─────────────────────────────────────────────────────────────────────

class BaseResponse(BaseModel):
    """Standard API response envelope."""
    success: bool = True
    message: str = "OK"


class PaginatedMeta(BaseModel):
    total: int
    limit: int
    offset: int
    has_more: bool


# ── Auth Schemas ─────────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)

    @field_validator("email")
    @classmethod
    def email_lowercase(cls, v: str) -> str:
        return v.lower().strip()


# Free/personal email providers are NOT accepted as institutional for researchers.
FREE_EMAIL_DOMAINS = {
    "gmail.com", "googlemail.com", "yahoo.com", "ymail.com", "hotmail.com",
    "outlook.com", "live.com", "msn.com", "icloud.com", "me.com", "aol.com",
    "proton.me", "protonmail.com", "gmx.com", "mail.com", "zoho.com",
    "yandex.com", "rediffmail.com",
}


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)
    full_name: str = Field(min_length=2, max_length=128)
    organization: str | None = Field(default=None, max_length=256)
    # "viewer" (reader, any email) or "researcher" (institutional email + ID).
    account_type: str = Field(default="viewer")
    institution_id: str | None = Field(default=None, max_length=128)

    @field_validator("account_type")
    @classmethod
    def valid_account_type(cls, v: str) -> str:
        v = v.strip().lower()
        if v not in ("viewer", "researcher"):
            raise ValueError("account_type must be 'viewer' or 'researcher'")
        return v

    @model_validator(mode="after")
    def researcher_requirements(self) -> RegisterRequest:
        if self.account_type == "researcher":
            if not self.institution_id or len(self.institution_id.strip()) < 3:
                raise ValueError("Researchers must provide an institutional ID.")
            if not self.organization or len(self.organization.strip()) < 2:
                raise ValueError("Researchers must provide their institution/organization.")
            domain = self.email.split("@")[-1].lower()
            if domain in FREE_EMAIL_DOMAINS:
                raise ValueError(
                    "Researchers must register with an institutional email "
                    "(personal email providers are not accepted)."
                )
        return self

    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        errors: list[str] = []
        if not re.search(r"[A-Z]", v):
            errors.append("uppercase letter")
        if not re.search(r"[a-z]", v):
            errors.append("lowercase letter")
        if not re.search(r"\d", v):
            errors.append("digit")
        if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", v):
            errors.append("special character")
        if errors:
            raise ValueError(f"Password must contain: {', '.join(errors)}")
        return v

    @field_validator("full_name")
    @classmethod
    def name_no_html(cls, v: str) -> str:
        if re.search(r"<[^>]+>", v):
            raise ValueError("Full name must not contain HTML tags")
        return v.strip()

    @field_validator("email")
    @classmethod
    def email_lowercase(cls, v: str) -> str:
        return v.lower().strip()


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds
    user_id: UUID
    role: UserRole


class RefreshRequest(BaseModel):
    # Optional: the refresh token is normally sent as an httpOnly cookie; the
    # body field remains for backward compatibility / non-browser clients.
    refresh_token: str | None = None


# ── User Schemas ──────────────────────────────────────────────────────────────

class UserPublicProfile(BaseModel):
    """Safe subset of user data exposed to the public."""
    id: UUID
    full_name: str
    organization: str | None


class UserProfile(BaseModel):
    """Full profile visible to the user themselves and admins."""
    id: UUID
    email: EmailStr
    full_name: str
    role: UserRole
    organization: str | None
    is_active: bool
    email_verified: bool
    mfa_enabled: bool
    created_at: datetime
    last_login_at: datetime | None


class UpdateProfileRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=128)
    organization: str | None = Field(default=None, max_length=256)

    @field_validator("full_name")
    @classmethod
    def name_no_html(cls, v: str | None) -> str | None:
        if v and re.search(r"<[^>]+>", v):
            raise ValueError("Full name must not contain HTML tags")
        return v.strip() if v else v


class UpdateUserRoleRequest(BaseModel):
    """SuperAdmin only — change a user's role."""
    role: UserRole
    reason: str = Field(min_length=10, max_length=500)


# ── Content Schemas ───────────────────────────────────────────────────────────

class ContentMetadataResearchPaper(BaseModel):
    doi: str | None = Field(default=None, max_length=256)
    funding_source: str | None = Field(default=None, max_length=512)


class ContentMetadataJournal(BaseModel):
    journal_name: str = Field(min_length=1, max_length=256)
    volume: str | None = Field(default=None, max_length=32)
    issue: str | None = Field(default=None, max_length=32)
    pages: str | None = Field(default=None, max_length=32)
    issn: str | None = Field(default=None, max_length=20)


class ContentMetadataBrochure(BaseModel):
    target_audience: str | None = Field(default=None, max_length=256)


class SubmitContentRequest(BaseModel):
    title: str = Field(min_length=3, max_length=512)
    abstract: str | None = Field(default=None, max_length=5000)
    content_type: ContentType
    author_ids: list[UUID] = Field(default_factory=list, max_length=20)
    tags: list[str] = Field(default_factory=list, max_length=20)
    language: Language = Language.EN
    publication_year: int | None = Field(default=None, ge=1990, le=2100)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("title")
    @classmethod
    def title_no_html(cls, v: str) -> str:
        if re.search(r"<[^>]+>", v):
            raise ValueError("Title must not contain HTML tags")
        return v.strip()

    @field_validator("tags")
    @classmethod
    def tags_clean(cls, v: list[str]) -> list[str]:
        cleaned = [t.strip().lower() for t in v if t.strip()]
        if any(len(t) > 64 for t in cleaned):
            raise ValueError("Each tag must be 64 characters or fewer")
        return list(dict.fromkeys(cleaned))  # deduplicate, preserve order


class UpdateContentRequest(BaseModel):
    """Operators and publishers (for own drafts) can update these fields."""
    title: str | None = Field(default=None, min_length=3, max_length=512)
    abstract: str | None = Field(default=None, max_length=5000)
    tags: list[str] | None = Field(default=None, max_length=20)
    language: Language | None = None
    publication_year: int | None = Field(default=None, ge=1990, le=2100)
    metadata: dict[str, Any] | None = None
    is_featured: bool | None = None


class ContentItemPublic(BaseModel):
    """Public-facing content representation (published content only)."""
    id: UUID
    title: str
    abstract: str | None
    content_type: ContentType
    tags: list[str]
    language: Language
    publication_year: int | None
    view_count: int
    download_count: int
    is_featured: bool
    ai_summary: str | None
    published_at: datetime | None
    metadata: dict[str, Any]
    # Absolute (or relative) URLs to the server-rendered first-page thumbnail
    # and the document file, served from the backend /storage mount.
    thumbnail_url: str | None = None
    file_url: str | None = None
    # Author info is fetched separately (JOIN) and injected
    authors: list[UserPublicProfile] = Field(default_factory=list)


class ContentItemAdmin(ContentItemPublic):
    """Full content item visible to operators/reviewers."""
    status: ContentStatus
    submitted_by: UUID
    bypass_review: bool
    bypassed_by: UUID | None
    bypass_reason: str | None
    file_path: str | None
    thumbnail_path: str | None
    file_size_bytes: int | None
    original_filename: str | None
    created_at: datetime
    updated_at: datetime
    submitted_at: datetime | None
    deleted_at: datetime | None


class ContentListResponse(BaseModel):
    items: list[ContentItemPublic]
    meta: PaginatedMeta


class ContentAdminListResponse(BaseModel):
    items: list[ContentItemAdmin]
    meta: PaginatedMeta


# ── Import Source Schemas ─────────────────────────────────────────────────────

class ImportSourceCreate(BaseModel):
    """Superadmin-registered generic source: a URL plus optional headers."""
    name: str = Field(min_length=1, max_length=255)
    url: str = Field(min_length=8, max_length=2048)
    # Optional request/auth headers — stored server-side, never returned.
    headers: dict[str, str] = Field(default_factory=dict)

    @field_validator("url")
    @classmethod
    def url_must_be_http(cls, v: str) -> str:
        if not (v.startswith("http://") or v.startswith("https://")):
            raise ValueError("url must start with http:// or https://")
        return v


class ImportSourceResponse(BaseModel):
    """Public-safe view of an import source — headers are intentionally omitted."""
    id: UUID
    name: str
    url: str
    is_active: bool
    created_at: datetime
    last_run_at: datetime | None = None
    last_status: str | None = None
    last_error: str | None = None
    last_result: dict[str, Any] | None = None


# ── Bypass Schemas ────────────────────────────────────────────────────────────

class BypassReviewRequest(BaseModel):
    """
    Three fields enforce the multi-step UI confirmation:
    - reason:       operator's written justification (min 20 chars)
    - confirmation: operator must type "CONFIRM" (validated server-side)
    """
    reason: str = Field(min_length=20, max_length=1000)
    confirmation: str = Field(min_length=1, max_length=20)

    @field_validator("confirmation")
    @classmethod
    def must_say_confirm(cls, v: str) -> str:
        if v.strip().upper() != "CONFIRM":
            raise ValueError("You must type exactly 'CONFIRM' to activate bypass")
        return v


# ── Review Schemas ────────────────────────────────────────────────────────────

class SubmitReviewDecisionRequest(BaseModel):
    decision: ReviewDecision
    comments: str | None = Field(default=None, max_length=5000)

    @model_validator(mode="after")
    def comments_required_on_reject(self) -> SubmitReviewDecisionRequest:
        if self.decision in (ReviewDecision.REJECTED, ReviewDecision.REVISION_REQUESTED):
            if not self.comments or len(self.comments.strip()) < 10:
                raise ValueError(
                    "Comments are required (min 10 chars) when rejecting or requesting revision"
                )
        return self


class ReviewDecisionResponse(BaseModel):
    id: UUID
    content_id: UUID
    reviewer_id: UUID
    decision: ReviewDecision
    comments: str | None
    reviewed_at: datetime | None
    created_at: datetime


class ReviewPanelStatus(BaseModel):
    """Summary of review panel progress for a content item."""
    content_id: UUID
    total_reviewers: int
    decisions: list[ReviewDecisionResponse]
    approved_count: int
    pending_count: int
    rejected_count: int
    revision_count: int
    is_consensus_reached: bool


# ── Search Schemas ────────────────────────────────────────────────────────────

class SearchParams(BaseModel):
    q: str | None = Field(default=None, max_length=256)
    content_type: ContentType | None = None
    language: Language | None = None
    year_from: int | None = Field(default=None, ge=1990, le=2100)
    year_to: int | None = Field(default=None, ge=1990, le=2100)
    tags: list[str] | None = None
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)
    sort_by: str = Field(default="published_at", pattern="^(published_at|view_count|download_count|publication_year|relevance)$")
    sort_dir: str = Field(default="desc", pattern="^(asc|desc)$")


# ── File Upload Schemas ────────────────────────────────────────────────────────

class FileUploadResponse(BaseModel):
    file_path: str
    file_size_bytes: int
    original_filename: str
    mime_type: str
    content_id: UUID | None = None   # Set after linking to content item


# ── Notification Schemas ───────────────────────────────────────────────────────

class NotificationResponse(BaseModel):
    id: UUID
    type: str
    title: str
    message: str
    related_table: str | None
    related_id: UUID | None
    is_read: bool
    created_at: datetime


# ── Audit Log Schemas ─────────────────────────────────────────────────────────

class AuditLogResponse(BaseModel):
    id: UUID
    actor_id: UUID | None
    action: str
    target_table: str | None
    target_id: UUID | None
    old_value: dict[str, Any] | None
    new_value: dict[str, Any] | None
    ip_address: str | None
    created_at: datetime


class AuditLogListResponse(BaseModel):
    items: list[AuditLogResponse]
    meta: PaginatedMeta


# ── Analytics Schemas ─────────────────────────────────────────────────────────

class ContentAnalytics(BaseModel):
    total_published: int
    total_under_review: int
    total_drafts: int
    total_rejected: int
    total_downloads: int
    total_views: int
    by_type: dict[str, int]


# ── Health Check ──────────────────────────────────────────────────────────────

class HealthCheckResponse(BaseModel):
    status: str
    version: str
    database: bool
    timestamp: datetime


# ── Forest Ecosystem Digital Gateway Schemas ──────────────────────────

class ForestInventoryCreate(BaseModel):
    forest_name: str = Field(min_length=2, max_length=255)
    fug_name: str = Field(min_length=2, max_length=255)
    dfo_office: str = Field(min_length=2, max_length=255)
    area_hectares: Decimal = Field(ge=0.0)
    major_species: list[str] = Field(default_factory=list)
    tree_count: int = Field(ge=0)
    carbon_stock_tons: Decimal = Field(ge=0.0)
    latitude: Decimal | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: Decimal | None = Field(default=None, ge=-180.0, le=180.0)

class ForestInventoryResponse(BaseModel):
    id: UUID
    forest_name: str
    fug_name: str
    dfo_office: str
    area_hectares: Decimal
    major_species: list[str]
    tree_count: int
    carbon_stock_tons: Decimal
    latitude: Decimal | None
    longitude: Decimal | None
    created_at: datetime
    updated_at: datetime

class OperationalPlanCreate(BaseModel):
    forest_name: str = Field(min_length=2, max_length=255)
    fug_name: str = Field(min_length=2, max_length=255)
    dfo_office: str = Field(min_length=2, max_length=255)
    plan_file_path: str = Field(min_length=1, max_length=512)
    expiration_date: date | None = None

class OperationalPlanDecide(BaseModel):
    status: str = Field(pattern="^(approved|revision_requested)$")
    expiration_date: date | None = None

class OperationalPlanResponse(BaseModel):
    id: UUID
    forest_name: str
    fug_name: str
    dfo_office: str
    plan_file_path: str
    status: str
    submitted_by: UUID | None
    approved_by: UUID | None
    submitted_at: datetime
    reviewed_at: datetime | None
    expiration_date: date | None
    created_at: datetime

class NfisSyncLogResponse(BaseModel):
    id: UUID
    sync_type: str
    status: str
    records_synced: int
    error_message: str | None
    synced_at: datetime

