"""Scraper for Kaltim Post — Berau channel (kaltimpost.jawapos.com/berau)."""
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from ..config import MAX_PAGES
from ..model import make_article
from .base import day_bounds, fetch_page_status, normalize_to_wita

SOURCE = "Kaltim Post"
BASE = "https://kaltimpost.jawapos.com"


def scrape(start_date, end_date, max_pages=MAX_PAGES):
    start_dt, end_dt = day_bounds(start_date, end_date)
    articles = []
    seen_urls = set()
    page = 1

    while page <= max_pages:
        url = f"{BASE}/berau?page={page}"
        resp, err = fetch_page_status(url)
        if not resp:
            if page == 1:
                raise RuntimeError(f"Kaltim Post gagal diakses: {err}")
            break

        soup = BeautifulSoup(resp.content, "html.parser")
        links = [
            a for a in soup.find_all("a", href=True)
            if "/berau/" in a["href"] and len(a.get_text(strip=True)) >= 20
        ]
        if not links:
            break

        reached_old = False
        new_in_page = 0
        for a in links:
            full_url = urljoin(BASE, a["href"])
            if full_url in seen_urls:
                continue
            seen_urls.add(full_url)
            title = a.get_text(" ", strip=True)

            # Date text sits in the enclosing card div
            parent = a.find_parent("div")
            raw_date = ""
            if parent:
                text_parts = [p.strip() for p in parent.get_text("|", strip=True).split("|")]
                for part in text_parts:
                    if "WIB" in part or "WITA" in part or "lalu" in part.lower():
                        idx = text_parts.index(part)
                        if idx > 0 and any(m in text_parts[idx - 1] for m in ("202", "Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des")):
                            raw_date = f"{text_parts[idx - 1]} {part}"
                        else:
                            raw_date = part
                        break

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
                portal_category="Berau",
                date=dt.strftime("%Y-%m-%d %H:%M"),
                url=full_url,
                source=SOURCE,
            ))

        if reached_old or new_in_page == 0:
            break
        page += 1

    return articles
