"""Scraper for Detik (detik.com) search, query 'berau'."""
from bs4 import BeautifulSoup

from ..config import MAX_PAGES
from ..model import make_article
from .base import day_bounds, fetch_page_status, normalize_to_wita

SOURCE = "Detik"


def _text(node):
    return node.get_text(" ", strip=True) if node else ""


def scrape(start_date, end_date, max_pages=MAX_PAGES):
    """start_date/end_date are datetime.date; Detik wants dd/mm/YYYY."""
    frm = start_date.strftime("%d/%m/%Y")
    to = end_date.strftime("%d/%m/%Y")
    start_dt, end_dt = day_bounds(start_date, end_date)
    articles = []
    page = 1
    while page <= max_pages:
        url = (f"https://www.detik.com/search/searchall?query=berau"
               f"&page={page}&result_type=latest&fromdatex={frm}&todatex={to}")
        resp, err = fetch_page_status(url)
        if not resp:
            if page == 1:
                raise RuntimeError(f"Detik gagal diakses: {err}")
            break
        soup = BeautifulSoup(resp.content, "html.parser")
        items = soup.find_all("article", class_="list-content__item")
        if not items:
            break
        for it in items:
            title_tag = it.find("h3", class_="media__title") or it.find(["h3", "h2"])
            title = _text(title_tag)
            if not title:
                continue
            link = it.find("a", href=True)
            cat_tag = it.find("h2", class_="media__subtitle")
            date_tag = it.find("div", class_="media__date")
            raw_date = _text(date_tag)
            dt = normalize_to_wita(raw_date)
            if dt is not None and not (start_dt <= dt <= end_dt):
                continue
            articles.append(make_article(
                title=title,
                portal_category=_text(cat_tag),
                date=dt.strftime("%Y-%m-%d %H:%M") if dt else raw_date,
                url=link["href"] if link else "",
                source=SOURCE,
            ))
        if soup.find("a", class_="pagination__next"):
            page += 1
        else:
            break
    return articles
