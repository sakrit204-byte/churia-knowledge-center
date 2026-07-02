"""
Local-model classifier (Ollama, OpenAI-compatible) — NO external API calls.

Runs a small local LLM to decide (1) Chure relevance and (2) document type.
The backend talks to the Ollama container over HTTP on the local network only.

Robust by design: if the local model is disabled, still downloading, unreachable,
or returns something unparseable, we transparently fall back to the offline
keyword heuristic — so classification always produces a result.
"""

from __future__ import annotations

import json
import re

import structlog

from app.core.config import settings
from app.services.imports.classifier import (
    VALID_CONTENT_TYPES,
    classify_document_type,
    is_chure_related,
)

log = structlog.get_logger(__name__)

_SYSTEM = (
    "You classify documents for a Nepal government environmental repository. "
    "The Chure (also spelled Churia / Siwalik / Shivalik) is a fragile hill "
    "region of Nepal. Respond ONLY with compact JSON, no prose."
)

_JSON_RE = re.compile(r"\{.*\}", re.DOTALL)


# Keywords that suggest an image is a substantive downloadable document
# (map/chart/etc.) rather than decoration — used by the heuristic fallback.
_IMAGE_DOC_HINTS = (
    "map", "chart", "poster", "infographic", "figure", "diagram", "scan",
    "plan", "layout", "atlas", "gis", "satellite", "imagery", "table",
)


def _prompt(text: str, is_image: bool = False) -> str:
    image_rule = ""
    if is_image:
        image_rule = (
            "This candidate is an IMAGE offered for download. Set is_chure=false "
            "if it is decorative (logo, icon, banner, header, profile or gallery "
            "photo, UI graphic) rather than a substantive downloadable document "
            "such as a map, chart, infographic, poster, diagram, or scanned page. "
            "It must be BOTH a substantive document AND about the Chure region.\n\n"
        )
    return (
        "Decide if a document is specifically about Nepal's Chure (also spelled "
        "Churia / Siwalik / Shivalik) hill region, or the Chure-Terai landscape. "
        "If it is not clearly about that Nepali region, answer false.\n\n"
        "Examples:\n"
        '- "Churia watershed restoration in Nepal" -> {"is_chure": true, "doc_type": "research_paper"}\n'
        '- "Tokyo urban traffic congestion report" -> {"is_chure": false, "doc_type": "research_paper"}\n'
        '- "Annual budget of Kathmandu municipality" -> {"is_chure": false, "doc_type": "brochure"}\n'
        '- "Siwalik forest biodiversity awareness leaflet" -> {"is_chure": true, "doc_type": "brochure"}\n'
        '- "site logo header banner" (image) -> {"is_chure": false, "doc_type": "brochure"}\n'
        '- "Chure region land cover map" (image) -> {"is_chure": true, "doc_type": "brochure"}\n\n'
        + image_rule +
        'Now classify the item below. "doc_type" must be one of '
        '"journal", "research_paper", "brochure", "notice" '
        '(use "notice" for notifications, circulars, tenders, vacancies).\n\n'
        f"DOCUMENT:\n{text[:3000]}\n\n"
        'Answer with ONLY JSON: {"is_chure": true/false, "doc_type": "..."}'
    )


def _heuristic(text: str, is_image: bool = False) -> tuple[bool, str, list[str]]:
    relevant, terms = is_chure_related(text)
    # Without the model, only accept an image if it also looks like a document
    # (a map/chart/etc.) — this filters out decorative graphics.
    if is_image and relevant:
        lowered = text.lower()
        relevant = any(hint in lowered for hint in _IMAGE_DOC_HINTS)
    return relevant, classify_document_type(text), terms


def _get_client():
    from openai import OpenAI  # noqa: PLC0415

    # api_key is required by the client but ignored by Ollama.
    return OpenAI(
        base_url=settings.LOCAL_MODEL_BASE_URL,
        api_key="ollama",
        timeout=settings.LOCAL_MODEL_TIMEOUT,
    )


def classify_document(text: str, is_image: bool = False) -> tuple[bool, str, list[str]]:
    """
    Return ``(is_chure, doc_type, matched_terms)``.

    Uses the local LLM when available; otherwise the keyword heuristic. When
    ``is_image`` is set, the model also gates out decorative graphics so only
    genuine downloadable documents (maps/charts/etc.) are accepted. The
    ``matched_terms`` (heuristic keyword hits) are always recorded for the
    registry, regardless of which engine made the decision.
    """
    if not settings.LOCAL_MODEL_ENABLED or not text:
        return _heuristic(text, is_image)

    try:
        client = _get_client()
        resp = client.chat.completions.create(
            model=settings.LOCAL_MODEL,
            messages=[
                {"role": "system", "content": _SYSTEM},
                {"role": "user", "content": _prompt(text, is_image)},
            ],
            temperature=0,
            max_tokens=80,
            # Ollama-specific: unload the model this long after the request so
            # RAM is freed when we're not actively classifying.
            extra_body={"keep_alive": settings.LOCAL_MODEL_KEEP_ALIVE},
        )
        content = resp.choices[0].message.content or ""
        match = _JSON_RE.search(content)
        if not match:
            raise ValueError(f"no JSON in model output: {content[:120]!r}")
        data = json.loads(match.group(0))

        is_chure = bool(data.get("is_chure"))
        doc_type = str(data.get("doc_type", "")).strip().lower()
        if doc_type not in VALID_CONTENT_TYPES:
            doc_type = classify_document_type(text)

        # Record keyword hits for the registry (best-effort, informational).
        _, terms = is_chure_related(text)
        return is_chure, doc_type, terms

    except Exception as exc:  # noqa: BLE001
        log.warning("local_model_classify_failed", error=str(exc))
        return _heuristic(text, is_image)
