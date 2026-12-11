"""Scraper for Berau Terkini (berauterkini.co.id).

The site was redesigned, so the old date-indexed HTML (`indeks-item media`) is
gone. We try, in order:
  1. WordPress REST API (/wp-json/wp/v2/posts) — survives theme redesigns.
  2. Inertia.js `data-page` JSON on the index/search page.
  3. Legacy date-indexed HTML (kept as a last-resort fallback).
Berau Terkini is a Berau-local paper, so every article is already Berau-relevant
— we date-filter but don't keyword-filter.
"""
import pandas as pd
from bs4 import BeautifulSoup

from ..config import MAX_PAGES
from ..model import make_article
from ._inertia import (extract_data_page, find_article_list, normalize_article,
                       wp_rest_posts)
from .base import day_bounds, fetch_page, get_date_range

SOURCE = "Berau Terkini"
BASE = "https://berauterkini.co.id"


def _in_range(date_str, start_dt, end_dt):
    """True if date is within range OR unparseable (don't silently drop)."""
    dt = pd.to_datetime(date_str, errors="coerce")
    if pd.isna(dt):
        return True
    dt = dt.tz_localize(None) if dt.tzinfo else dt
    return start_dt <= dt <= end_dt


def _build(rows, start_dt, end_dt):
    out = []
    for r in rows:
        if not r.get("title"):
            continue
        if not _in_range(r.get("date", ""), start_dt, end_dt):
            continue
        out.append(make_article(title=r["title"], portal_category=r.get("category", ""),
                                date=r.get("date", ""), url=r.get("url", ""), source=SOURCE))
    return out


def _try_wp(start_dt, end_dt, max_pages):
    rows = wp_rest_posts(BASE, search="", max_pages=max_pages)
    return _build(rows, start_dt, end_dt)


def _try_inertia(start_dt, end_dt):
    for path in ("/indeks/", "/?s=berau", "/"):
        resp = fetch_page(f"{BASE}{path}", retries=2)
        if not resp:
            continue
        props = extract_data_page(resp.content).get("props", {})
        rows = [normalize_article(x, base_url=BASE) for x in find_article_list(props)]
        built = _build(rows, start_dt, end_dt)
        if built:
            return built
    return []


def _try_legacy_html(start_date, end_date):
    out = []
    for date_str in get_date_range(start_date, end_date):
        page = 1
        while True:
            url = (f"{BASE}/indeks/page/{page}/?category=all&date={date_str}")
            resp = fetch_page(url)
            if not resp:
                break
            soup = BeautifulSoup(resp.content, "html.parser")
            items = soup.find_all(class_="indeks-item media")
            if not items:
                break
            for it in items:
                link = it.find("a")
                title = it.find("a", class_="media-title")
                out.append(make_article(
                    title=title.text if title else "",
                    portal_category=(it.find("div", class_="indeks-category").text
                                     if it.find("div", class_="indeks-category") else ""),
                    date=(it.find("div", class_="indeks-date").text
                          if it.find("div", class_="indeks-date") else date_str),
                    url=link["href"] if link else "", source=SOURCE))
            page += 1
    return out


def scrape(start_date, end_date, max_pages=MAX_PAGES):
    start_dt, end_dt = day_bounds(start_date, end_date)
    for attempt in (lambda: _try_wp(start_dt, end_dt, max_pages),
                    lambda: _try_inertia(start_dt, end_dt)):
        rows = attempt()
        if rows:
            return rows
    # last resort: original date-indexed HTML (only if the old markup still exists)
    return _try_legacy_html(start_date, end_date)
