import requests
from bs4 import BeautifulSoup

URL = (
    'https://brcrn.gov.np/content/6/'
    'sensitive-ecosystem-restoration-scheme-of-andheri-barua-dwar-river/'
)

response = requests.get(
    URL,
    headers={
        'User-Agent':
        'Mozilla/5.0'
    }
)

html = response.text

print('\n===== RAW HTML =====\n')

print(html[:15000])

print('\n===== LINKS =====\n')

soup = BeautifulSoup(
    html,
    'html.parser',
)

for a in soup.find_all('a'):

    href = a.get('href')

    text = a.get_text(strip=True)

    print(text)
    print(href)
    print('---')