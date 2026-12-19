"""Fetch article lead paragraph or full body concurrently for classification & sentiment."""
from concurrent.futures import ThreadPoolExecutor, as_completed

from bs4 import BeautifulSoup

from .scrapers.base import fetch_page

_MIN_LEN = 40          # ignore tiny boilerplate paragraphs
_MAX_LEAD_LEN = 600    # cap lead paragraph length
_MAX_FULL_LEN = 3000   # cap full article body length


def fetch_article_text(url: str, full_body: bool = False) -> str:
    if not url:
        return ""
    resp = fetch_page(url, retries=2)
    if not resp:
        return ""
    soup = BeautifulSoup(resp.content, "html.parser")

    if full_body:
        container = soup.find("article") or soup.find("main") or soup
        paras = [
            p.get_text(" ", strip=True)
            for p in container.find_all("p")
            if len(p.get_text(" ", strip=True)) >= _MIN_LEN
        ]
        if paras:
            return " ".join(paras)[:_MAX_FULL_LEN]

    for attrs in ({"property": "og:description"}, {"name": "description"}):
        tag = soup.find("meta", attrs=attrs)
        if tag and tag.get("content") and len(tag["content"]) >= _MIN_LEN:
            return tag["content"].strip()[:_MAX_LEAD_LEN]

    container = soup.find("article") or soup.find("main") or soup
    for p in container.find_all("p"):
        text = p.get_text(" ", strip=True)
        if len(text) >= _MIN_LEN:
            return text[:_MAX_LEAD_LEN]
    return ""


def fetch_lead_paragraph(url: str) -> str:
    return fetch_article_text(url, full_body=False)


def enrich_bodies(articles, progress=None, max_workers: int = 6, full_body: bool = False):
    """Populate `body` for each article in place using a thread pool."""
    if full_body:
        targets = [a for a in articles if a.get("url")]
    else:
        targets = [a for a in articles if not a.get("body") and a.get("url")]

    total = len(targets)
    if total == 0:
        if progress:
            progress(1, 1)
        return articles

    done = 0
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {pool.submit(fetch_article_text, a["url"], full_body): a for a in targets}
        for fut in as_completed(futures):
            art = futures[fut]
            try:
                text = fut.result()
                if text:
                    art["body"] = text
            except Exception:
                pass
            done += 1
            if progress:
                progress(done, total)
    return articles
