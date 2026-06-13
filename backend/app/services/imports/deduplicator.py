from app.db.database import fetchval

async def content_exists(title: str) -> bool:
    """Check if a content item with this exact title already exists in PostgreSQL."""
    count = await fetchval(
        "SELECT COUNT(*) FROM content_items WHERE title = $1 AND deleted_at IS NULL",
        title
    )
    return count > 0