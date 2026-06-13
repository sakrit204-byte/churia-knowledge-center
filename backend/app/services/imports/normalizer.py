def normalize_content(item):

    return {

        'title':
        item.get(
            'title',
            'Untitled',
        ),

        'abstract':
        item.get(
            'abstract',
            '',
        ),

        'content_type':
        item.get(
            'category',
            'article',
        ),

        'source_type':
        'external',

        'external_page_url':
        item.get('url'),

        'file_path':
        item.get('pdf_url'),

        'is_pdf':
        item.get(
            'is_pdf',
            False,
        ),

        'tags': [
            item.get(
                'category',
                'article',
            ),
            'Government',
            'BRCRN',
        ],

        'hero_image':
        item.get(
            'hero_image'
        ),

        'scrape_metadata': {

            'source':
            'brcrn',

            'scraped':
            True,
        },
    }