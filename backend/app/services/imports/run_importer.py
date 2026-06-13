import asyncio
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

from app.services.imports.importer import (
    import_content,
)

from app.db.database import init_db_pool, close_db_pool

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

        # LOOP ITEMS
        for item in items:

            try:

                normalized = normalize_content(item)

                title = normalized.get(
                    'title',
                    'Untitled'
                )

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
        print(f'Failed   : {failed}')
        print('=================================\n')
    finally:
        await close_db_pool()


if __name__ == '__main__':

    asyncio.run(run())