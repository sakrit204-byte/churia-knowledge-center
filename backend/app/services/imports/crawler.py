from bs4 import BeautifulSoup

from app.services.imports.page_fetcher import get_html


def fetch_page(url: str) -> str:
    """Fetch a page (Selenium-rendered when available, HTTP fallback)."""
    html = get_html(url)

    if not html:
        print(f'Crawler failed: {url}')

    return html


def get_soup(html: str):

    return BeautifulSoup(
        html,
        'html.parser',
    )