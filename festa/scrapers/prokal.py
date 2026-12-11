"""Scraper for Prokal (prokal.co).

Prokal is now a Laravel + Inertia.js SPA: the search page embeds the article
list as JSON in `<div id="app" data-page="{...}">`, so we parse that JSON
instead of CSS classes (the old `div.latest__item` markup no longer exists).
"""
import pandas as pd

from ..config import MAX_PAGES
from ..model import make_article
from ._inertia import extract_data_page, find_article_list, normalize_article
from .base import day_bounds, fetch_page

SOURCE = "Prokal"
BASE = "https://www.prokal.co"


def scrape(start_date, end_date, max_pages=MAX_PAGES):
    articles = []
    start_dt, end_dt = day_bounds(start_date, end_date)
    page = 1
    while page <= max_pages:
        url = f"{BASE}/search?q=berau&sort=latest&page={page}"
        resp = fetch_page(url)
        if not resp:
            break
        props = extract_data_page(resp.content).get("props", {})
        rows = find_article_list(props)
        if not rows:
            break
        for raw in rows:
            art = normalize_article(raw, base_url=BASE)
            if not art["title"]:
                continue
            dt = pd.to_datetime(art["date"], errors="coerce")
            # keep if date is unknown, or within the requested range
            if pd.notna(dt):
                dt = dt.tz_localize(None) if dt.tzinfo else dt
                if not (start_dt <= dt <= end_dt):
                    continue
            articles.append(make_article(
                title=art["title"], portal_category=art["category"],
                date=art["date"], url=art["url"], source=SOURCE))
        page += 1
    return articles
