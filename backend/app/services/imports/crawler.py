import requests
from bs4 import BeautifulSoup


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

    'Connection':
    'keep-alive',
}


def fetch_page(url: str):

    try:

        response = requests.get(
            url,
            timeout=40,
            headers=HEADERS,
        )

        response.raise_for_status()

        print(
            f'Status Code: {response.status_code}'
        )

        return response.text

    except requests.RequestException as e:

        print(
            f'Crawler failed: {url}'
        )

        print(e)

        return ''


def get_soup(html: str):

    return BeautifulSoup(
        html,
        'html.parser',
    )