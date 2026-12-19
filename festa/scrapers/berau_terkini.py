"""Scraper for Berau Terkini (berauterkini.co.id).

WordPress with a server-rendered index at /indeks/. Article cards:
`article.bt-news-card-row` containing title (`h2.bt-news-card-title a`),
ISO datetime (`time.bt-news-card-time[datetime]`), category (`a.bt-cat-pill` or
`span.bt-badge`), and lead excerpt (`p.bt-news-card-excerpt`). Pagination is
`?hal=N` (newest first), stopping early at start_date.
"""
from bs4 import BeautifulSoup

from ..model import make_article
from .base import day_bounds, fetch_page_status, normalize_to_wita

SOURCE = "Berau Terkini"
BASE = "https://berauterkini.co.id"
MAX_PAGES = 20          # ~300 articles max; keeps Streamlit Cloud fast


def _text(node):
    return node.get_text(" ", strip=True) if node else ""


def scrape(start_date, end_date, max_pages=MAX_PAGES):
    start_dt, end_dt = day_bounds(start_date, end_date)
    articles = []
    page = 1
    while page <= max_pages:
        resp, err = fetch_page_status(f"{BASE}/indeks/?hal={page}")
        if not resp:
            if page == 1:
                raise RuntimeError(f"Berau Terkini gagal diakses: {err}")
            break
        soup = BeautifulSoup(resp.content, "html.parser")
        cards = soup.find_all("article", class_="bt-news-card-row")
        if not cards:
            # Fallback if theme class changed slightly
            cards = [a for a in soup.find_all("article") if a.find("a", href=True)]
        if not cards:
            if page == 1:
                raise RuntimeError("Struktur HTML Berau Terkini tidak dikenali (0 kartu berita).")
            break

        reached_old = False
        for card in cards:
            title_tag = card.find("h2", class_="bt-news-card-title") or card.find(["h2", "h3"])
            link = title_tag.find("a") if title_tag else card.find("a", href=True)
            title = _text(link)
            url = link["href"] if link and link.has_attr("href") else ""

            time_tag = card.find("time", class_="bt-news-card-time") or card.find("time")
            date_iso = (time_tag["datetime"] if time_tag and time_tag.has_attr("datetime")
                        else _text(time_tag))

            pill = card.find("a", class_="bt-cat-pill") or card.find("span", class_="bt-badge")
            category = _text(pill)
            body = _text(card.find("p", class_="bt-news-card-excerpt") or card.find("p"))

            dt = normalize_to_wita(date_iso)
            if dt is None:
                continue        # reject unparseable dates rather than leaking out-of-range articles
            if dt < start_dt:
                reached_old = True      # newest-first: everything after is older
                continue
            if dt > end_dt:
                continue
            if title:
                articles.append(make_article(
                    title=title, portal_category=category,
                    date=dt.strftime("%Y-%m-%d %H:%M"),
                    url=url, source=SOURCE, body=body))

        if reached_old:
            break
        page += 1
    return articles
