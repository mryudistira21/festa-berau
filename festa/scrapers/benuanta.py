"""Scraper for Benuanta (benuanta.co.id), search 'Berau', filtered by date."""
from datetime import datetime

from bs4 import BeautifulSoup

from ..config import MAX_PAGES
from ..model import make_article
from .base import day_bounds, fetch_page

SOURCE = "Benuanta"


def scrape(start_date, end_date, max_pages=MAX_PAGES):
    articles = []
    start_dt, end_dt = day_bounds(start_date, end_date)
    page = 1
    while page <= max_pages:
        url = f"https://benuanta.co.id/index.php/page/{page}/?s=Berau"
        resp = fetch_page(url)
        if not resp:
            break
        soup = BeautifulSoup(resp.content, "html.parser")
        items = soup.find_all("article")
        if not items:
            break
        for it in items:
            time_tag = it.find("time")
            if not (time_tag and time_tag.get("datetime")):
                continue
            art_dt = datetime.strptime(
                time_tag["datetime"], "%Y-%m-%dT%H:%M:%S%z").replace(tzinfo=None)
            if not (start_dt <= art_dt <= end_dt):
                continue
            title_tag = it.find("h2")
            cat_tag = it.find("span", class_="gmr-meta-topic")
            link_tag = it.find("a")
            if title_tag and cat_tag and link_tag:
                articles.append(make_article(
                    title=title_tag.text,
                    portal_category=cat_tag.text,
                    date=art_dt.strftime("%Y-%m-%d"),
                    url=link_tag["href"],
                    source=SOURCE,
                ))
        if not soup.find("a", class_="next page-numbers"):
            break
        page += 1
    return articles
