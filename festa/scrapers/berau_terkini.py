"""Scraper for Berau Terkini (berauterkini.co.id).

Redesigned late 2026 but still WordPress with a server-rendered index at
/indeks/. Article cards: `article.bt-news-card-row` containing the title
(`h2.bt-news-card-title a`), ISO datetime (`time.bt-news-card-time[datetime]`),
category (`a.bt-cat-pill` or `span.bt-badge`), and a lead excerpt
(`p.bt-news-card-excerpt`). Pagination is `?hal=N` (newest first), so we page
until articles fall before the start date.

Berau Terkini is a Berau-local paper, so every article is Berau-relevant — we
date-filter but don't keyword-filter.
"""
import pandas as pd
from bs4 import BeautifulSoup

from ..model import make_article
from .base import day_bounds, fetch_page

SOURCE = "Berau Terkini"
BASE = "https://berauterkini.co.id"
MAX_PAGES = 60          # pagination is cheap; we stop early at the start date


def _text(node):
    return node.get_text(strip=True) if node else ""


def scrape(start_date, end_date, max_pages=MAX_PAGES):
    start_dt, end_dt = day_bounds(start_date, end_date)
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
            url = link["href"] if link and link.has_attr("href") else ""

            time_tag = card.find("time", class_="bt-news-card-time")
            date_iso = (time_tag["datetime"] if time_tag and time_tag.has_attr("datetime")
                        else _text(time_tag))

            pill = card.find("a", class_="bt-cat-pill") or card.find("span", class_="bt-badge")
            category = _text(pill)
            body = _text(card.find("p", class_="bt-news-card-excerpt"))

            dt = pd.to_datetime(date_iso, errors="coerce")
            if pd.notna(dt):
                dt = dt.tz_localize(None) if dt.tzinfo else dt
                if dt < start_dt:
                    reached_old = True      # newest-first: everything after is older
                    continue
                if dt > end_dt:
                    continue
            if title:
                articles.append(make_article(
                    title=title, portal_category=category, date=date_iso,
                    url=url, source=SOURCE, body=body))

        if reached_old:
            break
        page += 1
    return articles
