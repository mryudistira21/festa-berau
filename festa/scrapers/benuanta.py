"""Scraper for Benuanta (benuanta.co.id), search 'Berau', filtered by date."""
from bs4 import BeautifulSoup

from ..config import MAX_PAGES
from ..model import make_article
from .base import day_bounds, fetch_page_status, normalize_to_wita

SOURCE = "Benuanta"


def scrape(start_date, end_date, max_pages=MAX_PAGES):
    articles = []
    start_dt, end_dt = day_bounds(start_date, end_date)
    page = 1
    while page <= max_pages:
        url = f"https://benuanta.co.id/index.php/page/{page}/?s=Berau"
        resp, err = fetch_page_status(url)
        if not resp:
            if page == 1:
                raise RuntimeError(f"Benuanta gagal diakses: {err}")
            break
        soup = BeautifulSoup(resp.content, "html.parser")
        items = soup.find_all("article")
        if not items:
            break

        page_has_newer = False
        page_has_dates = False
        for it in items:
            time_tag = it.find("time")
            raw_ts = (
                time_tag.get("datetime")
                if time_tag and time_tag.get("datetime")
                else (time_tag.get_text(strip=True) if time_tag else "")
            )
            art_dt = normalize_to_wita(raw_ts)
            if art_dt is None:
                continue
            page_has_dates = True
            if art_dt >= start_dt:
                page_has_newer = True
            if not (start_dt <= art_dt <= end_dt):
                continue
            title_tag = it.find("h2") or it.find("h3")
            cat_tag = it.find("span", class_="gmr-meta-topic")
            link_tag = it.find("a", href=True)
            if title_tag and link_tag:
                articles.append(make_article(
                    title=title_tag.get_text(" ", strip=True),
                    portal_category=cat_tag.get_text(" ", strip=True) if cat_tag else "",
                    date=art_dt.strftime("%Y-%m-%d %H:%M"),
                    url=link_tag["href"],
                    source=SOURCE,
                ))

        # Results are newest-first: stop immediately if the whole page is older than start_date
        if page_has_dates and not page_has_newer:
            break
        if not soup.find("a", class_="next page-numbers"):
            break
        page += 1
    return articles
