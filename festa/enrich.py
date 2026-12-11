"""Fetch each article's lead paragraph to give the classifier more context.

Kept deliberately generic: try the OpenGraph/meta description first (cheap and
usually the article summary), then fall back to the first substantial <p> inside
the main/article element. Failures are silent — classification still works on
the title alone.
"""
from bs4 import BeautifulSoup

from .scrapers.base import fetch_page

_MIN_LEN = 40          # ignore tiny boilerplate paragraphs
_MAX_LEN = 600         # cap body length fed to the classifier


def fetch_lead_paragraph(url: str) -> str:
    if not url:
        return ""
    resp = fetch_page(url, retries=2)
    if not resp:
        return ""
    soup = BeautifulSoup(resp.content, "html.parser")

    for attrs in ({"property": "og:description"}, {"name": "description"}):
        tag = soup.find("meta", attrs=attrs)
        if tag and tag.get("content") and len(tag["content"]) >= _MIN_LEN:
            return tag["content"].strip()[:_MAX_LEN]

    container = soup.find("article") or soup.find("main") or soup
    for p in container.find_all("p"):
        text = p.get_text(" ", strip=True)
        if len(text) >= _MIN_LEN:
            return text[:_MAX_LEN]
    return ""


def enrich_bodies(articles, progress=None):
    """Populate `body` for each article in place. `progress(i, total)` optional."""
    total = len(articles)
    for i, art in enumerate(articles):
        if not art.get("body"):
            art["body"] = fetch_lead_paragraph(art.get("url", ""))
        if progress:
            progress(i + 1, total)
    return articles
