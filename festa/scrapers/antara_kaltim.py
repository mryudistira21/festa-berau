"""Scraper for Antara Kaltim (kaltim.antaranews.com), search 'berau' with RSS fallback."""
import html
import re
import xml.etree.ElementTree as ET

from bs4 import BeautifulSoup

from ..config import MAX_PAGES
from ..model import make_article
from .base import day_bounds, fetch_page_status, normalize_to_wita

SOURCE = "Antara Kaltim"
BASE = "https://kaltim.antaranews.com"
_TAG_RE = re.compile(r"<[^>]+>")


def _text(node):
    return node.get_text(" ", strip=True) if node else ""


def _clean_html_text(raw: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(_TAG_RE.sub(" ", raw or ""))).strip()


def _scrape_rss(start_dt, end_dt):
    resp, err = fetch_page_status(f"{BASE}/rss/terkini.xml", retries=1)
    if not resp:
        raise RuntimeError(f"RSS Antara Kaltim gagal diakses: {err}")
    try:
        root = ET.fromstring(resp.content)
    except ET.ParseError as exc:
        raise RuntimeError(f"RSS Antara Kaltim tidak valid: {exc}")

    articles = []
    for it in root.findall("./channel/item"):
        title = (it.findtext("title") or "").strip()
        url = (it.findtext("link") or "").strip()
        body = _clean_html_text(it.findtext("description") or "")
        # RSS feed is Kaltim-wide; keep Berau-relevant items
        if "berau" not in f"{title} {body} {url}".lower():
            continue
        dt = normalize_to_wita((it.findtext("pubDate") or "").strip())
        if dt is None or not (start_dt <= dt <= end_dt):
            continue
        articles.append(make_article(
            title=title,
            portal_category="Kaltim",
            date=dt.strftime("%Y-%m-%d %H:%M"),
            url=url,
            source=SOURCE,
            body=body[:600],
        ))
    return articles


def scrape(start_date, end_date, max_pages=MAX_PAGES):
    start_dt, end_dt = day_bounds(start_date, end_date)
    articles = []
    seen_urls = set()
    page = 1

    while page <= max_pages:
        url = f"{BASE}/search?q=berau&page={page}"
        resp, err = fetch_page_status(url, retries=2)
        if not resp:
            if page == 1:
                try:
                    return _scrape_rss(start_dt, end_dt)
                except Exception as rss_err:
                    raise RuntimeError(
                        f"Antara Kaltim gagal diakses (search: {err}; RSS: {rss_err})"
                    )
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
