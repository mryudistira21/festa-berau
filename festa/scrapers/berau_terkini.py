"""Scraper for Berau Terkini (berauterkini.co.id).

Primary: server-rendered index at `/indeks/?hal=N` (`article.bt-news-card-row`).
Fallback: paginated WordPress RSS feed at `/feed/?paged=N` (helpful when cloud
datacenter IPs like Streamlit Cloud receive HTTP 403 on HTML index pages).
"""
import html
import re
import xml.etree.ElementTree as ET

from bs4 import BeautifulSoup

from ..model import make_article
from .base import day_bounds, fetch_page_status, normalize_to_wita

SOURCE = "Berau Terkini"
BASE = "https://berauterkini.co.id"
MAX_PAGES = 20
_TAG_RE = re.compile(r"<[^>]+>")


def _text(node):
    return node.get_text(" ", strip=True) if node else ""


def _clean_html_text(raw: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(_TAG_RE.sub(" ", raw or ""))).strip()


def _scrape_rss(start_dt, end_dt, max_pages: int = MAX_PAGES):
    articles = []
    seen_urls = set()
    page = 1
    while page <= max_pages:
        resp, err = fetch_page_status(f"{BASE}/feed/?paged={page}", retries=2)
        if not resp:
            if page == 1:
                raise RuntimeError(f"RSS Berau Terkini gagal diakses: {err}")
            break
        try:
            root = ET.fromstring(resp.content)
        except ET.ParseError as exc:
            if page == 1:
                raise RuntimeError(f"RSS Berau Terkini tidak valid: {exc}")
            break
        items = root.findall("./channel/item")
        if not items:
            break

        reached_old = False
        new_in_page = 0
        for it in items:
            title = (it.findtext("title") or "").strip()
            url = (it.findtext("link") or "").strip()
            if not url or url in seen_urls:
                continue
            seen_urls.add(url)
            pub_date = (it.findtext("pubDate") or "").strip()
            dt = normalize_to_wita(pub_date)
            if dt is None:
                continue
            if dt < start_dt:
                reached_old = True
                continue
            if dt > end_dt:
                continue
            cats = [c.text.strip() for c in it.findall("category") if c.text and c.text.strip()]
            body = _clean_html_text(it.findtext("description") or "")
            new_in_page += 1
            if title:
                articles.append(make_article(
                    title=title,
                    portal_category=cats[0] if cats else "",
                    date=dt.strftime("%Y-%m-%d %H:%M"),
                    url=url,
                    source=SOURCE,
                    body=body[:600],
                ))

        if reached_old or new_in_page == 0:
            break
        page += 1
    return articles


def scrape(start_date, end_date, max_pages=MAX_PAGES):
    start_dt, end_dt = day_bounds(start_date, end_date)
    articles = []
    page = 1
    while page <= max_pages:
        resp, err = fetch_page_status(f"{BASE}/indeks/?hal={page}")
        if not resp:
            if page == 1:
                # Fallback to RSS feed (often bypasses WAF/403 on Streamlit Cloud)
                try:
                    return _scrape_rss(start_dt, end_dt, max_pages=max_pages)
                except Exception as rss_err:
                    raise RuntimeError(
                        f"Berau Terkini gagal diakses (indeks: {err}; RSS: {rss_err})"
                    )
            break
        soup = BeautifulSoup(resp.content, "html.parser")
        cards = soup.find_all("article", class_="bt-news-card-row")
        if not cards:
            cards = [a for a in soup.find_all("article") if a.find("a", href=True)]
        if not cards:
            if page == 1:
                try:
                    return _scrape_rss(start_dt, end_dt, max_pages=max_pages)
                except Exception:
                    raise RuntimeError("Struktur HTML Berau Terkini tidak dikenali (0 kartu berita).")
            break

        reached_old = False
        for card in cards:
            title_tag = card.find("h2", class_="bt-news-card-title") or card.find(["h2", "h3"])
            link = title_tag.find("a") if title_tag else card.find("a", href=True)
            title = _text(link)
            url = link["href"] if link and link.has_attr("href") else ""

            time_tag = card.find("time", class_="bt-news-card-time") or card.find("time")
            date_iso = (time_tag["datetime"] if time_tag and time_tag.has_attr("datetime")
                        else _text(time_tag))

            pill = card.find("a", class_="bt-cat-pill") or card.find("span", class_="bt-badge")
            category = _text(pill)
            body = _text(card.find("p", class_="bt-news-card-excerpt") or card.find("p"))

            dt = normalize_to_wita(date_iso)
            if dt is None:
                continue
            if dt < start_dt:
                reached_old = True
                continue
            if dt > end_dt:
                continue
            if title:
                articles.append(make_article(
                    title=title, portal_category=category,
                    date=dt.strftime("%Y-%m-%d %H:%M"),
                    url=url, source=SOURCE, body=body))

        if reached_old:
            break
        page += 1
    return articles
