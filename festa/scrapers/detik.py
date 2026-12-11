"""Scraper for Detik (detik.com) search, query 'berau'."""
from bs4 import BeautifulSoup

from ..model import make_article
from .base import fetch_page

SOURCE = "Detik"


def scrape(start_date, end_date):
    """start_date/end_date are datetime.date; Detik wants dd/mm/YYYY."""
    frm = start_date.strftime("%d/%m/%Y")
    to = end_date.strftime("%d/%m/%Y")
    articles = []
    page = 1
    while True:
        url = (f"https://www.detik.com/search/searchall?query=berau"
               f"&page={page}&result_type=latest&fromdatex={frm}&todatex={to}")
        resp = fetch_page(url)
        if not resp:
            break
        soup = BeautifulSoup(resp.content, "html.parser")
        items = soup.find_all("article", class_="list-content__item")
        if not items:
            break
        for it in items:
            link = it.find("a")
            articles.append(make_article(
                title=it.find("h3", class_="media__title").text,
                portal_category=it.find("h2", class_="media__subtitle").text,
                date=it.find("div", class_="media__date").text,
                url=link["href"] if link else "",
                source=SOURCE,
            ))
        if soup.find("a", class_="pagination__next"):
            page += 1
        else:
            break
    return articles
