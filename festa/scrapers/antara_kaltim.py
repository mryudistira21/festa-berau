"""Scraper for Antara Kaltim (kaltim.antaranews.com), search 'berau'."""
from bs4 import BeautifulSoup

from ..config import MAX_PAGES
from ..model import make_article
from .base import day_bounds, fetch_page_status, normalize_to_wita

SOURCE = "Antara Kaltim"
BASE = "https://kaltim.antaranews.com"


def _text(node):
    return node.get_text(" ", strip=True) if node else ""


def scrape(start_date, end_date, max_pages=MAX_PAGES):
    start_dt, end_dt = day_bounds(start_date, end_date)
    articles = []
    seen_urls = set()
    page = 1

    while page <= max_pages:
        url = f"{BASE}/search?q=berau&page={page}"
        resp, err = fetch_page_status(url)
        if not resp:
            if page == 1:
                raise RuntimeError(f"Antara Kaltim gagal diakses: {err}")
            break

        soup = BeautifulSoup(resp.content, "html.parser")
        cards = soup.find_all("div", class_="card__post__content")
        if not cards:
            break

        reached_old = False
        new_in_page = 0
        for card in cards:
            h = card.find("h2") or card.find("h3")
            link = h.find("a", href=True) if h else card.find("a", href=True)
            if not link:
                continue
            href = link["href"]
            if href in seen_urls:
                continue
            seen_urls.add(href)

            title = _text(link)
            date_node = card.find("span", class_="text-dark") or card.find("li", class_="list-inline-item")
            raw_date = _text(date_node)
            body = _text(card.find("p"))

            dt = normalize_to_wita(raw_date)
            if dt is None:
                continue
            if dt < start_dt:
                reached_old = True
                continue
            if dt > end_dt:
                continue

            new_in_page += 1
            articles.append(make_article(
                title=title,
                portal_category="Kaltim",
                date=dt.strftime("%Y-%m-%d %H:%M"),
                url=href,
                source=SOURCE,
                body=body,
            ))

        if reached_old or new_in_page == 0:
            break
        page += 1

    return articles
