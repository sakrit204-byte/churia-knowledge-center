from urllib.parse import urljoin
import re

import requests
from bs4 import BeautifulSoup


BASE_URL = 'https://brcrn.gov.np'

MAX_PAGES = 8

CATEGORY_URLS = [

    'https://brcrn.gov.np/category/restoration-plan/',

    'https://brcrn.gov.np/category/study-report/',

    'https://brcrn.gov.np/category/other/',

    'https://brcrn.gov.np/category/journal-newspaper/',

    'https://brcrn.gov.np/category/publications/',

    'https://brcrn.gov.np/category/report-progress-report/',

    'https://brcrn.gov.np/category/useful-information/',
]

HEADERS = {

    'User-Agent':
    (
        'Mozilla/5.0 '
        '(Windows NT 10.0; Win64; x64) '
        'AppleWebKit/537.36 '
        '(KHTML, like Gecko) '
        'Chrome/124.0.0.0 Safari/537.36'
    ),

    'Accept':
    'text/html,application/xhtml+xml',

    'Accept-Language':
    'en-US,en;q=0.9',
}

PDF_REGEX = re.compile(
    r'https?:\/\/[^\s"\']+\.pdf',
    re.IGNORECASE,
)


# ─────────────────────────────────────────
# MAIN PARSER
# ─────────────────────────────────────────

def parse_publications(_soup=None):

    items = []

    visited_posts = set()

    for category_url in CATEGORY_URLS:

        print('\n====================================')
        print(f'SCANNING CATEGORY: {category_url}')
        print('====================================')

        for page in range(1, MAX_PAGES + 1):

            paged_url = (

                category_url

                if page == 1

                else f'{category_url}page/{page}/'
            )

            print(f'\nScanning: {paged_url}')

            try:

                response = requests.get(
                    paged_url,
                    headers=HEADERS,
                    timeout=30,
                )

                soup = BeautifulSoup(
                    response.text,
                    'html.parser',
                )

                links = soup.find_all('a')

                page_links_found = 0

                for link in links:

                    href = link.get('href')

                    if not href:
                        continue

                    # Clean whitespace and newlines from link
                    href = href.strip()

                    full_url = urljoin(
                        BASE_URL,
                        href,
                    )

                    # ONLY CONTENT LINKS
                    if '/content/' not in full_url:
                        continue

                    # DEDUP
                    if full_url in visited_posts:
                        continue

                    visited_posts.add(full_url)

                    page_links_found += 1

                    process_content_page(
                        full_url,
                        category_url,
                        items,
                    )

                print(
                    f'Found {page_links_found} content links.'
                )

                # STOP PAGINATION
                if (
                    page_links_found == 0
                    and page > 1
                ):

                    print(
                        'No more content pages.'
                    )

                    break

            except Exception as e:

                print(
                    f'Category failed: {paged_url}'
                )

                print(e)

    print(
        f'\nTOTAL CONTENT ITEMS: {len(items)}'
    )

    return items


# ─────────────────────────────────────────
# PROCESS PAGE
# ─────────────────────────────────────────

def process_content_page(
    full_url: str,
    category_url: str,
    items: list,
):

    try:

        print(f'\nVisiting: {full_url}')

        response = requests.get(
            full_url,
            headers=HEADERS,
            timeout=30,
        )

        html = response.text

        soup = BeautifulSoup(
            html,
            'html.parser',
        )

        title = extract_title(
            soup,
            full_url,
        )

        abstract = extract_abstract(
            soup
        )

        pdf_url = extract_pdf_url(
            html,
            soup,
        )

        hero_image = extract_hero_image(
            soup
        )

        # SKIP TRULY INVALID PAGES
        if (

            not title
            and
            not pdf_url
            and
            len(abstract) < 30

        ):

            print(
                'Skipping empty page.'
            )

            return

        item = {

            'title':
            title,

            'url':
            full_url,

            'pdf_url':
            pdf_url,

            'is_pdf':
            pdf_url is not None,

            'hero_image':
            hero_image,

            'abstract':
            abstract,

            'category':
            refine_content_type(
                title,
                abstract,
                detect_category(
                    category_url
                ),
            ),
        }

        items.append(item)

        print(f'Added: {title}')

        if pdf_url:

            print(f'PDF: {pdf_url}')

    except Exception as e:

        print(
            f'Failed page: {full_url}'
        )

        print(e)


# ─────────────────────────────────────────
# PDF EXTRACTION
# ─────────────────────────────────────────

def extract_pdf_url(
    html: str,
    soup: BeautifulSoup,
):
    # 1. Search script tags for PDF variables (dflip / flipbook config)
    for script in soup.find_all('script'):
        text = script.get_text()
        # Look for: var pdf = 'https://...'
        match = re.search(r"var\s+pdf\s*=\s*['\"](https?://[^\s'\"]+\.pdf)['\"]", text, re.IGNORECASE)
        if match:
            return match.group(1).strip()
        # General PDF regex search inside script tag text
        pdf_matches = re.findall(r"https?://[^\s'\"\`\(\)\{\}\[\]]+\.pdf", text, re.IGNORECASE)
        if pdf_matches:
            return pdf_matches[0].strip()

    # 2. Raw HTML regex fallback
    regex_matches = PDF_REGEX.findall(html)
    if regex_matches:
        return regex_matches[0].strip()

    # 3. A TAGS
    links = soup.find_all('a')
    for a in links:
        href = a.get('href')
        if href:
            href_clean = href.strip()
            if '.pdf' in href_clean.lower():
                return urljoin(BASE_URL, href_clean)

    # 4. IFRAMES
    iframes = soup.find_all('iframe')
    for iframe in iframes:
        src = iframe.get('src')
        if src:
            src_clean = src.strip()
            if '.pdf' in src_clean.lower():
                return urljoin(BASE_URL, src_clean)

    # 5. EMBED
    embeds = soup.find_all('embed')
    for embed in embeds:
        src = embed.get('src')
        if src:
            src_clean = src.strip()
            if '.pdf' in src_clean.lower():
                return urljoin(BASE_URL, src_clean)

    return None


# ─────────────────────────────────────────
# TITLE EXTRACTION
# ─────────────────────────────────────────
def extract_title(
    soup: BeautifulSoup,
    full_url: str,
):

    INVALID_PATTERNS = [

        'error',
        '404',
        '403',
        'forbidden',
        'not found',
        'permission',
    ]

    # ─────────────────────────────
    # H1
    # ─────────────────────────────

    h1 = soup.find('h1')

    if h1:

        text = (
            h1.get_text(
                strip=True
            )
            .strip()
        )

        if text:

            lower = text.lower()

            if not any(
                bad in lower
                for bad in INVALID_PATTERNS
            ):

                return text

    # ─────────────────────────────
    # TITLE TAG
    # ─────────────────────────────

    if soup.title:

        title = (
            soup.title.text
            .split('|')[0]
            .strip()
        )

        if title:

            lower = title.lower()

            if not any(
                bad in lower
                for bad in INVALID_PATTERNS
            ):

                return title

    # ─────────────────────────────
    # URL SLUG FALLBACK
    # ─────────────────────────────

    slug = (
        full_url
        .rstrip('/')
        .split('/')[-1]
        .strip()
    )

    # REMOVE NUMBERS
    slug = re.sub(
        r'^\d+',
        '',
        slug,
    )

    slug = (
        slug
        .replace('-', ' ')
        .replace('_', ' ')
        .replace('  ', ' ')
        .strip()
        .title()
    )

    # FINAL SAFETY
    if not slug:

        return 'Untitled'

    return slug
# ─────────────────────────────────────────
# ABSTRACT EXTRACTION
# ─────────────────────────────────────────

def extract_abstract(
    soup: BeautifulSoup
):

    paragraphs = soup.find_all('p')

    text = []

    for p in paragraphs:

        content = p.get_text(
            strip=True
        )

        if (

            content
            and
            len(content) > 30

        ):

            lower = content.lower()

            # SKIP ERROR TEXT
            if (

                'you don\'t have permission'
                in lower

                or

                '403 forbidden'
                in lower

                or

                '404'
                in lower

            ):

                continue

            text.append(content)

        if len(text) >= 10:
            break

    joined = ' '.join(text)

    return joined[:2500]


# ─────────────────────────────────────────
# HERO IMAGE
# ─────────────────────────────────────────

def extract_hero_image(
    soup: BeautifulSoup
):

    selectors = [

        '.featured-image img',

        '.post-thumbnail img',

        '.content img',

        'img',
    ]

    for selector in selectors:

        img = soup.select_one(
            selector
        )

        if not img:
            continue

        src = img.get('src')

        if not src:
            continue

        # SKIP BASE64 IMAGES
        if src.startswith('data:image'):
            continue

        return urljoin(
            BASE_URL,
            src,
        )

    return None


# ─────────────────────────────────────────
# CONTENT TYPE DETECTION
# ─────────────────────────────────────────

def refine_content_type(
    title: str,
    abstract: str,
    current: str,
):

    combined = (
        f'{title} {abstract}'
        .lower()
    )

    if (

        'notice' in combined

        or 'bid' in combined

        or 'attendance' in combined

    ):

        return 'notice'

    if (

        'map' in combined

        or 'river system' in combined

        or 'gis' in combined

    ):

        return 'gis'

    if 'plan' in combined:

        return 'brochure'

    if (

        'report' in combined

        or 'study' in combined

        or 'research' in combined

    ):

        return 'research'

    return current


# ─────────────────────────────────────────
# CATEGORY DETECTION
# ─────────────────────────────────────────

def detect_category(
    url: str
):

    lower = url.lower()

    if 'restoration-plan' in lower:

        return 'brochure'

    elif 'study-report' in lower:

        return 'research'

    elif 'journal' in lower:

        return 'journal'

    elif 'report-progress' in lower:

        return 'report'

    elif 'useful-information' in lower:

        return 'article'

    return 'article'