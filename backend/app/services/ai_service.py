"""
BRCRN Knowledge Center — AI Service
Low-cost AI feature integration:
  1. Abstract summarisation     (gpt-4o-mini / Ollama)
  2. Embedding generation       (text-embedding-3-small / nomic-embed-text)
  3. Auto-tagging               (gpt-4o-mini structured JSON output)
  4. Semantic search            (pgvector cosine similarity)

All AI operations are:
  - Optional (graceful degradation if AI_ENABLED=false or API unreachable)
  - Idempotent (safe to retry)
  - Async (non-blocking — run in Celery workers for uploads)
  - Cost-capped (model choice + max_tokens limits keep costs < $10/month)
"""

from __future__ import annotations

import json
from typing import Any
from uuid import UUID

import structlog

from app.core.config import settings
from app.db.database import get_supabase_service
from app.services.file_service import extract_pdf_text

log = structlog.get_logger(__name__)


# ── OpenAI Client (lazy init) ─────────────────────────────────────────────────

def _get_openai():
    if not settings.AI_ENABLED or not settings.OPENAI_API_KEY:
        return None
    try:
        from openai import AsyncOpenAI  # noqa: PLC0415
        return AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
    except Exception:
        return None


# ── Summarisation ─────────────────────────────────────────────────────────────

async def generate_summary(title: str, abstract: str | None, pdf_text: str = "") -> str | None:
    """
    Generate a 2-3 sentence plain-language summary.
    Input: title + abstract + first ~2000 chars of PDF text.
    Cost: ~$0.001 per document with gpt-4o-mini.
    """
    if not settings.AI_ENABLED:
        return None

    client = _get_openai()
    if client is None:
        return None

    source_text = f"Title: {title}\n"
    if abstract:
        source_text += f"Abstract: {abstract}\n"
    if pdf_text:
        source_text += f"\nDocument excerpt:\n{pdf_text[:2000]}"

    prompt = (
        "You are a scientific communication assistant for a government environmental research portal.\n"
        "Write a 2-3 sentence plain-language summary of the following research document.\n"
        "The summary should be understandable to a non-expert audience.\n"
        "Do not use jargon. Do not mention 'this document' or 'this paper' — just state the findings.\n\n"
        f"{source_text}"
    )

    try:
        response = await client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=200,
            temperature=0.3,
        )
        summary = response.choices[0].message.content
        if summary:
            return summary.strip()
    except Exception as exc:
        log.warning("ai_summary_failed", error=str(exc), title=title[:50])

    return None


# ── Embedding Generation ──────────────────────────────────────────────────────

async def generate_embedding(text: str) -> list[float] | None:
    """
    Generate a 1536-dimensional embedding vector for semantic search.
    Uses text-embedding-3-small — $0.02 per 1M tokens (extremely cheap).
    """
    if not settings.AI_ENABLED:
        return None

    client = _get_openai()
    if client is None:
        return None

    # Truncate to ~8000 chars to stay within token limits
    truncated = text[:8000]

    try:
        response = await client.embeddings.create(
            model=settings.OPENAI_EMBEDDING_MODEL,
            input=truncated,
        )
        return response.data[0].embedding
    except Exception as exc:
        log.warning("ai_embedding_failed", error=str(exc))

    return None


# ── Auto-Tagging ──────────────────────────────────────────────────────────────

BRCRN_TAG_TAXONOMY = [
    "climate-resilience", "churia-hills", "watershed-management", "biodiversity",
    "community-forestry", "soil-erosion", "flood-management", "reforestation",
    "sustainable-agriculture", "carbon-sequestration", "policy-brief",
    "field-study", "remote-sensing", "ecosystem-services", "livelihood",
    "water-resources", "natural-disaster", "nepal", "gcf-funded",
    "snrm", "agroforestry", "land-degradation", "climate-adaptation",
]


async def suggest_tags(title: str, abstract: str | None) -> list[str]:
    """
    Suggest 3-5 tags from the BRCRN taxonomy for a submitted document.
    Returns a list of tag strings (operator should confirm before saving).
    Cost: ~$0.001 per document.
    """
    if not settings.AI_ENABLED:
        return []

    client = _get_openai()
    if client is None:
        return []

    taxonomy_str = ", ".join(BRCRN_TAG_TAXONOMY)
    source = f"Title: {title}"
    if abstract:
        source += f"\nAbstract: {abstract[:1000]}"

    prompt = (
        f"You are a librarian for a government environmental research portal.\n"
        f"Given the following document, select 3-5 most relevant tags from this taxonomy:\n"
        f"TAXONOMY: {taxonomy_str}\n\n"
        f"DOCUMENT:\n{source}\n\n"
        f"Respond ONLY with a JSON array of tag strings. Example: [\"churia-hills\", \"reforestation\"]"
    )

    try:
        response = await client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=100,
            temperature=0.1,
            response_format={"type": "json_object"},
        )
        content = response.choices[0].message.content or "{}"
        # The model returns a JSON object; extract the array
        parsed = json.loads(content)
        # Handle both {"tags": [...]} and [...] responses
        if isinstance(parsed, list):
            tags = parsed
        elif isinstance(parsed, dict):
            tags = next(
                (v for v in parsed.values() if isinstance(v, list)),
                []
            )
        else:
            tags = []

        # Validate against taxonomy
        valid_tags = [t for t in tags if t in BRCRN_TAG_TAXONOMY]
        return valid_tags[:5]

    except Exception as exc:
        log.warning("ai_tagging_failed", error=str(exc), title=title[:50])

    return []


# ── Full AI Processing Pipeline ───────────────────────────────────────────────

async def trigger_ai_processing(content_id: str | UUID) -> None:
    """
    Run the full AI pipeline for a content item:
      1. Extract PDF text
      2. Generate summary
      3. Generate embedding
      4. Suggest tags (stored separately — operator must confirm)
    
    Called after a file is uploaded or content is published.
    Designed to be run as a Celery background task.
    """
    if not settings.AI_ENABLED:
        log.info("ai_processing_skipped", reason="AI_ENABLED=false", content_id=str(content_id))
        return

    service = get_supabase_service()

    # 1. Fetch content record
    result = (
        await service.table("content_items")
        .select("id, title, abstract, file_path")
        .eq("id", str(content_id))
        .single()
        .execute()
    )

    if not result.data:
        log.warning("ai_processing_content_not_found", content_id=str(content_id))
        return

    content = result.data
    title = content["title"]
    abstract = content.get("abstract") or ""
    file_path = content.get("file_path")

    # 2. Extract PDF text if available
    pdf_text = ""
    if file_path and file_path.endswith(".pdf"):
        try:
            signed = await service.storage.from_("documents").create_signed_url(
                file_path, expires_in=300
            )
            if signed.get("signedURL"):
                import httpx  # noqa: PLC0415
                async with httpx.AsyncClient() as client:
                    resp = await client.get(signed["signedURL"], timeout=30)
                    if resp.status_code == 200:
                        pdf_text = await extract_pdf_text(resp.content)
        except Exception as exc:
            log.warning("ai_pdf_fetch_failed", error=str(exc), content_id=str(content_id))

    # 3. Generate summary
    summary = await generate_summary(title, abstract, pdf_text)

    # 4. Generate embedding
    embed_text = f"{title}\n{abstract}\n{pdf_text[:3000]}"
    embedding = await generate_embedding(embed_text)

    # 5. Update content_items
    update_data: dict[str, Any] = {}
    if summary:
        update_data["ai_summary"] = summary
    if embedding:
        # pgvector accepts the list directly via Supabase client
        update_data["embedding"] = embedding

    if update_data:
        try:
            await service.table("content_items").update(update_data).eq(
                "id", str(content_id)
            ).execute()
            log.info(
                "ai_processing_complete",
                content_id=str(content_id),
                has_summary=bool(summary),
                has_embedding=bool(embedding),
            )
        except Exception as exc:
            log.error("ai_update_failed", error=str(exc), content_id=str(content_id))
