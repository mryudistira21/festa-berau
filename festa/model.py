"""Article data shape shared across scrapers and the classifier.

Articles are plain dicts (pandas-friendly) with a fixed set of keys. Use
`make_article` so every scraper emits the same schema.
"""
from typing import Optional

ARTICLE_FIELDS = ["title", "portal_category", "date", "url", "source", "body"]


def make_article(title: str, url: str, source: str,
                 portal_category: str = "", date: str = "",
                 body: str = "") -> dict:
    """Build a normalised article record."""
    return {
        "title": (title or "").strip(),
        "portal_category": (portal_category or "").strip(),
        "date": (date or "").strip(),
        "url": (url or "").strip(),
        "source": source,
        "body": (body or "").strip(),
    }


def classification_text(article: dict) -> str:
    """Text fed to the classifier: title + lead paragraph (if fetched)."""
    parts = [article.get("title", "")]
    body = article.get("body", "")
    if body:
        parts.append(body)
    return ". ".join(p for p in parts if p).strip()
