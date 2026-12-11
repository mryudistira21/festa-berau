"""Scraper for Berau Terkini (berauterkini.co.id), indexed by date."""
from bs4 import BeautifulSoup

from ..model import make_article
from .base import fetch_page, get_date_range

SOURCE = "Berau Terkini"


def scrape(start_date, end_date):
    articles = []
    for date_str in get_date_range(start_date, end_date):
        page = 1
        while True:
            url = (f"https://berauterkini.co.id/indeks/page/{page}/"
                   f"?category=all&date={date_str}")
            resp = fetch_page(url)
            if not resp:
                break
            soup = BeautifulSoup(resp.content, "html.parser")
            items = soup.find_all(class_="indeks-item media")
            if not items:
                break
            for it in items:
                link = it.find("a")
                articles.append(make_article(
                    title=it.find("a", class_="media-title").text,
                    portal_category=it.find("div", class_="indeks-category").text,
                    date=it.find("div", class_="indeks-date").text,
                    url=link["href"] if link else "",
                    source=SOURCE,
                ))
            page += 1
    return articles
