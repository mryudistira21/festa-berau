"""Scraper for Prokal (prokal.co).

Prokal is a Laravel + Inertia.js SSR app. The search page embeds the page object
as JSON inside `<script data-page="app" type="application/json">`. Articles live
at props.news.data; each has article_id, slug, description (lead paragraph), and
a nested category {name, slug}. Article URL = /{category.slug}/{article_id}/{slug}.
Results are newest-first with props.news.paginatorInfo.hasMorePages.
"""
import pandas as pd

from ..model import make_article
from ._inertia import extract_data_page
from .base import day_bounds, fetch_page

SOURCE = "Prokal"
BASE = "https://www.prokal.co"
MAX_PAGES = 30


def _build_url(item):
    cat = (item.get("category") or {}).get("slug") or "berau"
    art_id, slug = item.get("article_id", ""), item.get("slug", "")
    return f"{BASE}/{cat}/{art_id}/{slug}" if art_id and slug else ""


def scrape(start_date, end_date, max_pages=MAX_PAGES):
    start_dt, end_dt = day_bounds(start_date, end_date)
    articles = []
    page = 1
    while page <= max_pages:
        resp = fetch_page(f"{BASE}/search?q=berau&sort=latest&page={page}")
        if not resp:
            break
        news = (extract_data_page(resp.content).get("props") or {}).get("news") or {}
        rows = news.get("data") or []
        if not rows:
            break

        reached_old = False
        for it in rows:
            title = (it.get("title") or "").strip()
            cat = (it.get("category") or {}).get("name", "")
            ts = it.get("timestamp") or it.get("date", "")
            dt = pd.to_datetime(ts, errors="coerce")
            if pd.notna(dt):
                dt = dt.tz_localize(None) if dt.tzinfo else dt
                if dt < start_dt:
                    reached_old = True
                    continue
                if dt > end_dt:
                    continue
            if title:
                articles.append(make_article(
                    title=title, portal_category=cat, date=it.get("date", ts),
                    url=_build_url(it), source=SOURCE,
                    body=(it.get("description") or "").strip()))

        if reached_old or not (news.get("paginatorInfo") or {}).get("hasMorePages"):
            break
        page += 1
    return articles
