"""Scraper for Prokal (prokal.co) search, query 'berau'."""
import re
from datetime import datetime

from bs4 import BeautifulSoup

from ..config import MAX_PAGES
from ..model import make_article
from .base import day_bounds, fetch_page, translate_date

SOURCE = "Prokal"


def scrape(start_date, end_date, max_pages=MAX_PAGES):
    articles = []
    start_dt, end_dt = day_bounds(start_date, end_date)
    base = "https://www.prokal.co/search?q=berau&sort=latest&page="
    page = 1
    while page <= max_pages:
        resp = fetch_page(f"{base}{page}")
        if not resp:
            break
        soup = BeautifulSoup(resp.content, "html.parser")
        items = soup.find_all("div", class_="latest__item")
        if not items:
            break
        for it in items:
            try:
                link = it.find("a")["href"].strip()
                raw = it.find("date", class_="latest__date").text.strip().split("|")[0]
                clean = re.sub(r"citation_\d+", "", raw).strip()
                art_dt = datetime.strptime(translate_date(clean), "%A, %d %B %Y")
                if start_dt <= art_dt <= end_dt:
                    articles.append(make_article(
                        title=it.find("h2").text,
                        portal_category=it.find("h4").text,
                        date=clean,
                        url=link,
                        source=SOURCE,
                    ))
            except Exception:
                continue
        if not soup.find("a", class_="next"):
            break
        page += 1
    return articles
