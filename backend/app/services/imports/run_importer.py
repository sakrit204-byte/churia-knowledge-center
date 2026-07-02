import asyncio
import json
from uuid import UUID
from urllib.parse import urlparse

from app.services.imports.crawler import (
    fetch_page,
    get_soup,
)

from app.services.imports.parser import (
    parse_publications,
)

from app.services.imports.normalizer import (
    normalize_content,
)

from app.services.imports.deduplicator import (
    content_exists,
)

from app.services.imports.classifier import (
    is_chure_related,
    classify_document_type,
)

from app.services.imports.importer import (
    import_content,
)

from app.services.imports.page_fetcher import shutdown as shutdown_browser

from app.services.imports.api_source import ingest_source

from app.services.imports.discovery import (
    discover_brcrn,
    discover_pdfs,
    is_known,
    process_new_pdf,
)

from app.core.config import settings

from app.db.database import init_db_pool, close_db_pool, fetchrow, execute

BRCRN_URL = 'https://brcrn.gov.np/'


async def run():

    print('\n=================================')
    print(' BRCRN IMPORTER STARTED ')
    print('=================================\n')

    # INITIALIZE DB POOL
    await init_db_pool()

    try:
        # FETCH WEBSITE
        print('Fetching website...')

        html = fetch_page(BRCRN_URL)

        soup = get_soup(html)

        # PARSE DOCUMENTS
        print('Parsing publications...')

        items = parse_publications(soup)

        print(f'Found {len(items)} items\n')

        imported = 0
        skipped = 0
        failed = 0
        filtered = 0

        # LOOP ITEMS
        for item in items:

            try:

                normalized = normalize_content(item)

                title = normalized.get(
                    'title',
                    'Untitled'
                )

                # RELEVANCE GATE — only proceed if Chure-related.
                # Tags include 'BRCRN' (matches the 'brcrn' term), so the
                # official Chure project site passes; arbitrary sources are
                # judged on their actual title/abstract text.
                relevance_text = ' '.join([
                    normalized.get('title', '') or '',
                    normalized.get('abstract', '') or '',
                    ' '.join(normalized.get('tags', []) or []),
                ])

                relevant, terms = is_chure_related(relevance_text)
                if not relevant:
                    print(f'Skipping (not Chure-related): {title}')
                    filtered += 1
                    continue

                # CLASSIFY into journal / research_paper / brochure
                normalized['content_type'] = classify_document_type(relevance_text)

                # DUPLICATE CHECK
                if await content_exists(title):

                    print(
                        f'Skipping duplicate: {title}'
                    )

                    skipped += 1

                    continue

                # IMPORT
                success = await import_content(normalized)

                if success:
                    print(
                        f'Imported: {title}'
                    )
                    imported += 1
                else:
                    print(
                        f'Failed importing item: {title}'
                    )
                    failed += 1

            except Exception as e:

                print(
                    f'Failed importing item: {e}'
                )

                failed += 1

        # SUMMARY
        print('\n=================================')
        print(' IMPORT COMPLETED ')
        print('=================================')

        print(f'Imported : {imported}')
        print(f'Skipped  : {skipped}')
        print(f'Filtered : {filtered}  (not Chure-related)')
        print(f'Failed   : {failed}')
        print('=================================\n')
    finally:
        # Release the shared headless browser, then the DB pool.
        shutdown_browser()
        await close_db_pool()


async def run_source(source_id: str):
    """
    Run a single superadmin-registered external source by id: load it, ingest
    all its Chure-related PDFs (referenced, not stored), and persist run status.
    """
    await init_db_pool()
    try:
        row = await fetchrow(
            "SELECT id, url, headers, is_active FROM import_sources WHERE id = $1",
            UUID(source_id),
        )

        if not row:
            print(f'Import source not found: {source_id}')
            return

        if not row['is_active']:
            print(f'Import source inactive: {source_id}')
            return

        url = row['url']
        headers = row['headers'] or {}
        # asyncpg returns JSONB as a string — decode to a dict.
        if isinstance(headers, str):
            try:
                headers = json.loads(headers)
            except ValueError:
                headers = {}

        await execute(
            "UPDATE import_sources SET last_status = 'running', last_error = NULL WHERE id = $1",
            UUID(source_id),
        )

        try:
            stats = await ingest_source(url, headers)
            await execute(
                """
                UPDATE import_sources
                SET last_status = 'success', last_run_at = NOW(),
                    last_result = $1, last_error = NULL
                WHERE id = $2
                """,
                json.dumps(stats),
                UUID(source_id),
            )
            print(f'Source ingested: {stats}')
        except Exception as exc:
            await execute(
                """
                UPDATE import_sources
                SET last_status = 'failed', last_run_at = NOW(), last_error = $1
                WHERE id = $2
                """,
                str(exc),
                UUID(source_id),
            )
            print(f'Source ingest failed: {exc}')
    finally:
        shutdown_browser()
        await close_db_pool()


async def run_discovery(full: bool = False):
    """
    Discover PDFs across all configured sources and ingest ONLY new files.

    full=True  → bounded deep crawl (used at startup / daily).
    full=False → fast entry-page check (used every 30s) for new/updated files.
    """
    await init_db_pool()

    stats = {
        'sites': 0, 'found': 0, 'new': 0,
        'chure': 0, 'recorded': 0, 'failed': 0,
    }

    try:
        for site in settings.import_source_sites_list:
            stats['sites'] += 1

            # BRCRN is a Chure-specific project — every file is a Chure doc, so
            # accept all without spending model compute on classification.
            # Host match (not substring) so 'brcrn.gov.np.evil.com' is NOT trusted.
            _host = urlparse(site).netloc.lower().split(":")[0]
            trusted = _host == 'brcrn.gov.np' or _host.endswith('.brcrn.gov.np')

            try:
                # BRCRN needs its dedicated category→content→dflip crawler to
                # reach the flipbook PDFs; only worth it on a full run.
                if full and trusted:
                    pdfs = discover_brcrn()
                else:
                    pdfs = discover_pdfs(site, full)
            except Exception as exc:
                print(f'Discovery failed for site {site}: {exc}')
                continue

            stats['found'] += len(pdfs)

            for file_url, link_text, page_context, kind in pdfs:
                try:
                    # Only NEW files are processed — never reprocess existing.
                    if await is_known(file_url):
                        continue

                    stats['new'] += 1
                    outcome = await process_new_pdf(
                        file_url, link_text, page_context, site, kind, trusted
                    )
                    stats[outcome] = stats.get(outcome, 0) + 1
                except Exception as exc:
                    print(f'Discovery item failed ({file_url}): {exc}')
                    stats['failed'] += 1

        print(f'Discovery complete (full={full}): {stats}')
    finally:
        shutdown_browser()
        await close_db_pool()

    return stats


if __name__ == '__main__':

    asyncio.run(run())