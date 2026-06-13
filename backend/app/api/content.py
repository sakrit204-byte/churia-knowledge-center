"""
BRCRN Content Endpoints
"""

from fastapi import APIRouter

from app.db.database import (
    get_supabase_service,
)

public_router = APIRouter(
    prefix="/content",
    tags=["Content"],
)

admin_router = APIRouter(
    prefix="/admin/content",
    tags=["Admin Content"],
)


@public_router.get("")
async def get_content():

    supabase = get_supabase_service()

    response = (
        supabase
        .table("content_items")
        .select("*")
        .order("created_at", desc=True)
        .execute()
    )

    return response.data