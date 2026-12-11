"""Scraper for Berau Terkini (berauterkini.co.id).

Redesigned late 2026 but still WordPress with a server-rendered index at
/indeks/. Primary path scrapes the `article.bt-news-card-row` cards there,
paging `?hal=N` (newest first) and stopping at the start date.

The site sits behind Cloudflare, which may challenge datacenter IPs (e.g.
Streamlit Cloud) and return an interstitial instead of the article HTML -> 0
cards. As a fallback we try the WordPress REST API (/wp-json/wp/v2/posts), which
Cloudflare sometimes lets through. If both are blocked from the server's IP, run
Festa locally.

Berau Terkini is a Berau-local paper, so every article is Berau-relevant -- we
date-filter but don't keyword-filter.
"""
import pandas as pd
from bs4 import BeautifulSoup

from ..model import make_article
from .base import day_bounds, fetch_page

SOURCE = "Berau Terkini"
BASE = "https://berauterkini.co.id"
MAX_PAGES = 60


def _text(node):
    return node.get_text(strip=True) if node else ""


def _in_range(date_str, start_dt, end_dt):
    dt = pd.to_datetime(date_str, errors="coerce")
    if pd.isna(dt):
        return True, False
    dt = dt.tz_localize(None) if dt.tzinfo else dt
    return (start_dt <= dt <= end_dt), (dt < start_dt)


def _scrape_html(start_dt, end_dt, max_pages):
    articles = []
    page = 1
    while page <= max_pages:
        resp = fetch_page(f"{BASE}/indeks/?hal={page}")
        if not resp:
            break
        soup = BeautifulSoup(resp.content, "html.parser")
        cards = soup.find_all("article", class_="bt-news-card-row")
        if not cards:
            break
        reached_old = False
        for card in cards:
            title_tag = card.find("h2", class_="bt-news-card-title")
            link = title_tag.find("a") if title_tag else None
            title = _text(link)
            if not title:
                continue
            time_tag = card.find("time", class_="bt-news-card-time")
            date_iso = (time_tag["datetime"] if time_tag and time_tag.has_attr("datetime")
                        else _text(time_tag))
            in_range, too_old = _in_range(date_iso, start_dt, end_dt)
            if too_old:
                reached_old = True
                continue
            if not in_range:
                continue
            pill = card.find("a", class_="bt-cat-pill") or card.find("span", class_="bt-badge")
            articles.append(make_article(
                title=title, portal_category=_text(pill), date=date_iso,
                url=link["href"] if link and link.has_attr("href") else "",
                source=SOURCE, body=_text(card.find("p", class_="bt-news-card-excerpt"))))
        if reached_old:
            break
        page += 1
    return articles


def _scrape_wp_api(start_dt, end_dt, max_pages):
    """Fallback: WordPress REST API. Returns [] if unavailable/blocked."""
    articles = []
    for page in range(1, max_pages + 1):
        url = (f"{BASE}/wp-json/wp/v2/posts?per_page=50&page={page}&_embed=wp:term")
        resp = fetch_page(url, retries=2)
        if not resp:
            break
        try:
            posts = resp.json()
        except ValueError:
            break
        if not isinstance(posts, list) or not posts:
            break
        reached_old = False
        for p in posts:
            if not isinstance(p, dict):
                continue
            title = BeautifulSoup((p.get("title") or {}).get("rendered", ""),
                                  "html.parser").get_text(strip=True)
            date_iso = p.get("date", "")
            in_range, too_old = _in_range(date_iso, start_dt, end_dt)
            if too_old:
                reached_old = True
                continue
            if not in_range or not title:
                continue
            terms = (p.get("_embedded") or {}).get("wp:term") or []
            cat = (terms[0][0] or {}).get("name", "") if terms and terms[0] else ""
            excerpt = BeautifulSoup((p.get("excerpt") or {}).get("rendered", ""),
                                    "html.parser").get_text(strip=True)
            articles.append(make_article(title=title, portal_category=cat,
                            date=date_iso, url=p.get("link", ""), source=SOURCE,
                            body=excerpt))
        if reached_old:
            break
    return articles


def scrape(start_date, end_date, max_pages=MAX_PAGES):
    start_dt, end_dt = day_bounds(start_date, end_date)
    articles = _scrape_html(start_dt, end_dt, max_pages)
    if not articles:                       # HTML blocked (Cloudflare?) -> try the API
        articles = _scrape_wp_api(start_dt, end_dt, max_pages)
    return articles
