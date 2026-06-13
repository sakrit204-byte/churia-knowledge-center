"""
BRCRN Knowledge Center — Scraper Parser
Scrapes publications, bulletins, and reports from the BRCRN website.
Uses a safe print helper to handle Devanagari text on Windows consoles.
"""

from __future__ import annotations

import re
import sys
from urllib.parse import urljoin
import httpx
from bs4 import BeautifulSoup
import structlog

log = structlog.get_logger(__name__)

# List of target categories on the BRCRN website
CATEGORIES = {
    "publications": ("https://brcrn.gov.np/category/publications/", "research_paper"),
    "bulletin": ("https://brcrn.gov.np/category/bulletin/", "brochure"),
    "research": ("https://brcrn.gov.np/category/research/", "research_paper"),
    "reports": ("https://brcrn.gov.np/category/reports/", "journal"),
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}


def safe_print(*args, **kwargs) -> None:
    """Print encoding-safe wrapper for Windows console Unicode compatibility."""
    try:
        msg = " ".join(str(arg) for arg in args)
        encoding = sys.stdout.encoding or "utf-8"
        sys.stdout.write(msg.encode("utf-8", errors="replace").decode(encoding, errors="replace") + "\n")
        sys.stdout.flush()
    except Exception:
        try:
            cleaned_args = [str(a).encode("ascii", "ignore").decode("ascii") for a in args]
            print(*cleaned_args, **kwargs)
        except Exception:
            pass


async def scrape_category_page(category_name: str, url: str) -> list[str]:
    """Scrape a category listing page and return all detail page URLs."""
    safe_print(f"[Scraper] Fetching category page: {url}")
    detail_urls: list[str] = []

    try:
        async with httpx.AsyncClient(headers=HEADERS, timeout=20.0, verify=False) as client:
            resp = await client.get(url)
            if resp.status_code != 200:
                log.warning("scraper_category_http_error", status_code=resp.status_code, url=url)
                return []

            soup = BeautifulSoup(resp.text, "html.parser")
            # Find detail page links. Detail pages usually have "/content/" or "/post/"
            # or are under the main domain.
            links = soup.find_all("a", href=True)
            for link in links:
                href = link["href"].strip()
                full_url = urljoin(url, href)
                # Ensure it belongs to the domain and points to detail page
                if "brcrn.gov.np" in full_url:
                    # Content pages match pattern like /content/117/...
                    # Post pages match pattern like /post/ or /legislation/
                    if "/content/" in full_url or "/post/" in full_url or "/legislation/" in full_url:
                        if full_url not in detail_urls:
                            detail_urls.append(full_url)

            safe_print(f"[Scraper] Found {len(detail_urls)} detail pages under category '{category_name}'.")
    except Exception as exc:
        log.error("scraper_category_failed", url=url, error=str(exc))
        safe_print(f"[Scraper] Error scraping category page: {exc}")

    return detail_urls


async def scrape_detail_page(detail_url: str, default_content_type: str) -> dict | None:
    """
    Scrapes a detail page to extract:
    - Title
    - Abstract / Description
    - PDF Document URL
    """
    safe_print(f"[Scraper] Extracting detail from: {detail_url}")
    try:
        async with httpx.AsyncClient(headers=HEADERS, timeout=20.0, verify=False) as client:
            resp = await client.get(detail_url)
            if resp.status_code != 200:
                log.warning("scraper_detail_http_error", status_code=resp.status_code, url=detail_url)
                return None

            soup = BeautifulSoup(resp.text, "html.parser")

            # Extract title
            title_tag = soup.find("h1") or soup.find("h2") or soup.find("title")
            title = title_tag.get_text().strip() if title_tag else "Untitled Publication"
            # Clean up title whitespace
            title = re.sub(r"\s+", " ", title)

            # Extract abstract/body text
            paragraphs = []
            content_div = soup.find(class_="entry-content") or soup.find(class_="post-content") or soup.find("article")
            if content_div:
                paragraphs = [p.get_text().strip() for p in content_div.find_all("p")]
            else:
                paragraphs = [p.get_text().strip() for p in soup.find_all("p")]

            abstract = "\n\n".join([p for p in paragraphs if len(p) > 20][:3])
            if not abstract:
                abstract = "No abstract description provided."

            # Find PDF Links
            pdf_url = None

            # Strategy A: Simple links ending with .pdf
            for link in soup.find_all("a", href=True):
                href = link["href"].strip()
                if href.lower().endswith(".pdf"):
                    pdf_url = urljoin(detail_url, href)
                    break

            # Strategy B: If no direct link, search script tags for DearFlip configurations or relative PDFs
            if not pdf_url:
                for script in soup.find_all("script"):
                    script_text = script.get_text()
                    # Look for http links to pdfs
                    matches = re.findall(r'https?://[^\s"\'\`\(\)\{\}\[\]]+\.pdf', script_text)
                    if matches:
                        pdf_url = matches[0]
                        break
                    # Look for relative links to pdfs
                    relative_matches = re.findall(r'["\'](/uploads/[^\s"\'\`]+\.pdf)["\']', script_text)
                    if relative_matches:
                        pdf_url = urljoin("https://brcrn.gov.np", relative_matches[0])
                        break

            # Strategy C: Look for element attributes holding PDFs (flipbook elements)
            if not pdf_url:
                for tag in soup.find_all(attrs={"data-pdf": True}):
                    pdf_url = urljoin(detail_url, tag["data-pdf"])
                    break
                for tag in soup.find_all(attrs={"source": True}):
                    src = tag["source"]
                    if src.lower().endswith(".pdf"):
                        pdf_url = urljoin(detail_url, src)
                        break

            if not pdf_url:
                safe_print(f"[Scraper] No PDF document found on detail page: {detail_url}")
                return None

            safe_print(f"[Scraper] Found document! Title: '{title[:40]}...', PDF: {pdf_url}")
            return {
                "title": title,
                "abstract": abstract,
                "pdf_url": pdf_url,
                "source_url": detail_url,
                "content_type": default_content_type,
            }

    except Exception as exc:
        log.error("scraper_detail_failed", url=detail_url, error=str(exc))
        safe_print(f"[Scraper] Error scraping detail page: {exc}")
        return None


async def run_scraper_discovery() -> list[dict]:
    """Execute discovery scraping across all categories and return found items."""
    results: list[dict] = []
    
    # We scrape concurrently category pages, then resolve detail pages
    for category_name, (url, content_type) in CATEGORIES.items():
        detail_urls = await scrape_category_page(category_name, url)
        # Limit per category to prevent overloading during sync cycle
        for detail_url in detail_urls[:5]:
            item = await scrape_detail_page(detail_url, content_type)
            if item:
                results.append(item)

    return results
