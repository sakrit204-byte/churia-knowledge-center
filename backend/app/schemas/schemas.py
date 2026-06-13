"""
BRCRN Knowledge Center — Pydantic Schemas
Defines all API request/response validation schemas.
"""

from __future__ import annotations

from enum import Enum
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, EmailStr, Field


# ── Roles ────────────────────────────────────────────────────────────────────

class UserRole(str, Enum):
    PUBLIC = "public"
    PUBLISHER = "publisher"
    OPERATOR = "operator"
    REVIEWER = "reviewer"
    SUPERADMIN = "superadmin"


# ── Auth ─────────────────────────────────────────────────────────────────────

class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8)
    full_name: str = Field(..., min_length=2)
    organization: str | None = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "Bearer"
    email: str
    role: str
    full_name: str


class UserProfile(BaseModel):
    id: UUID
    email: EmailStr
    full_name: str
    role: UserRole
    organization: str | None
    is_active: bool
    email_verified: bool
    created_at: datetime


class UpdateProfileRequest(BaseModel):
    full_name: str | None = None
    organization: str | None = None


class UpdateUserRoleRequest(BaseModel):
    role: UserRole


# ── Content Library ──────────────────────────────────────────────────────────

class ContentType(str, Enum):
    RESEARCH_PAPER = "research_paper"
    JOURNAL = "journal"
    BROCHURE = "brochure"


class ContentStatus(str, Enum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    PUBLISHED = "published"
    ARCHIVED = "archived"


# ── File Upload ──────────────────────────────────────────────────────────────

class FileUploadResponse(BaseModel):
    file_path: str
    thumbnail_path: str | None = None
    original_filename: str
    file_size_bytes: int


# ── Forest Gateway ───────────────────────────────────────────────────────────

class InventoryCreate(BaseModel):
    forest_name: str
    fug_name: str
    dfo_office: str
    area_hectares: float
    major_species: list[str] = []
    tree_count: int = 0
    carbon_stock_tons: float = 0.0
    latitude: float | None = None
    longitude: float | None = None


class PlanCreate(BaseModel):
    forest_name: str
    fug_name: str
    dfo_office: str
    plan_file_path: str
