"""
Heuristic, fully-offline retrieval/classification engine for ingested documents.

NO AI and NO external API calls — pure keyword/dictionary scoring. Two jobs:

1. ``is_chure_related(text)`` — relevance gate. Only documents about Nepal's
   Chure / Churia (Siwalik) region should be ingested.
2. ``classify_document_type(text)`` — bucket a document into one of the three
   schema content types: ``journal`` | ``research_paper`` | ``brochure``
   (pamphlet ≈ brochure).

Both operate on whatever text the caller can cheaply provide (title + abstract,
link text, filename, and/or first-page text).
"""

from __future__ import annotations

import re

# ── Chure relevance dictionary ────────────────────────────────────────────────
# A document is considered Chure-related if it contains at least one of these
# region-specific terms. General environmental words (forest, watershed, …) are
# intentionally excluded — they are too broad to imply the Chure region.
CHURE_TERMS: tuple[str, ...] = (
    "chure",
    "churia",
    "चुरे",          # Nepali: Chure
    "चुरिया",        # Nepali: Churia
    "शिवालिक",       # Nepali: Shivalik
    "भावर",          # Nepali: Bhabar
    "तराई",          # Nepali: Terai (Chure-Terai landscape)
    "siwalik",
    "shivalik",
    "sivalik",
    "bhabar",
    "brcrn",
    "resilient churia",
    "chure terai madhesh",
    "chure-terai",
    "rastrapati chure",
    "president chure",
    "chure conservation",
)

# Compiled, case-insensitive matchers. Word boundaries for ASCII terms; plain
# substring for Devanagari (where \b does not behave as expected).
_CHURE_PATTERNS = [
    re.compile(rf"\b{re.escape(term)}\b", re.IGNORECASE)
    if term.isascii()
    else re.compile(re.escape(term))
    for term in CHURE_TERMS
]


def is_chure_related(text: str | None) -> tuple[bool, list[str]]:
    """
    Return ``(is_related, matched_terms)``.

    Related when the text mentions at least one Chure-specific term. Returns the
    list of distinct matched terms so callers can log *why* something passed.
    """
    if not text:
        return False, []

    matched: list[str] = []
    for term, pattern in zip(CHURE_TERMS, _CHURE_PATTERNS):
        if pattern.search(text):
            matched.append(term)

    return (len(matched) > 0), matched


# ── Document-type classification ──────────────────────────────────────────────
# Weighted signal words per type. The type with the highest total score wins;
# ties and zero-score documents fall back to ``brochure`` (the safest default,
# matching the legacy importer behaviour).
_TYPE_SIGNALS: dict[str, dict[str, int]] = {
    "journal": {
        "journal": 5, "issn": 5, "volume": 3, "issue": 3, "vol.": 3,
        "peer-reviewed": 4, "peer reviewed": 4, "editorial": 3,
        "quarterly": 2, "bulletin": 2, "proceedings": 3, "newsletter": 2,
    },
    "research_paper": {
        "abstract": 4, "methodology": 4, "doi": 5, "et al": 4,
        "references": 3, "findings": 3, "results": 2, "conclusion": 2,
        "study": 2, "research": 2, "analysis": 2, "assessment": 2,
        "survey": 2, "report": 1,
    },
    "brochure": {
        "brochure": 5, "pamphlet": 5, "leaflet": 5, "flyer": 4, "poster": 4,
        "factsheet": 4, "fact sheet": 4, "infographic": 4, "guideline": 3,
        "awareness": 3, "plan": 2, "manual": 2,
    },
    "notice": {
        "notice": 5, "notification": 5, "circular": 5, "सूचना": 6, "बोलपत्र": 6,
        "tender": 4, "bid": 4, "vacancy": 4, "recruitment": 4, "advertisement": 3,
        "shortlist": 3, "result": 2, "deadline": 2, "call for": 3,
    },
}

VALID_CONTENT_TYPES: tuple[str, ...] = ("journal", "research_paper", "brochure", "notice")


def classify_document_type(text: str | None) -> str:
    """
    Classify text into ``journal`` | ``research_paper`` | ``brochure``.

    Pure keyword scoring; defaults to ``brochure`` when no signal is found.
    """
    if not text:
        return "brochure"

    lowered = text.lower()
    scores: dict[str, int] = {}
    for ctype, signals in _TYPE_SIGNALS.items():
        scores[ctype] = sum(
            weight for word, weight in signals.items() if word in lowered
        )

    best_type = max(scores, key=lambda k: scores[k])
    if scores[best_type] == 0:
        return "brochure"
    return best_type
