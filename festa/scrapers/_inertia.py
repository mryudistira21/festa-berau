"""Helpers for Inertia.js apps (Laravel + Vue/React) and WordPress REST API.

Modern Indonesian news sites increasingly ship as either:
  - Inertia.js SPAs: the initial HTML has a `<div id="app" data-page="{...}">`
    whose attribute is a JSON blob containing the page props (article list
    included). We parse that JSON instead of chasing CSS classes.
  - WordPress with the REST API at /wp-json/wp/v2/posts (robust to theme redesigns).
"""
import json

from bs4 import BeautifulSoup

# keys that commonly hold the article's title / url / date / category
_TITLE_KEYS = ("title", "judul", "headline", "name", "post_title")
_URL_KEYS = ("url", "link", "permalink", "slug", "href", "canonical")
_DATE_KEYS = ("published_at", "created_at", "date", "tanggal", "publish_date",
              "post_date", "datetime")
_CAT_KEYS = ("category", "kategori", "category_name", "rubrik", "kanal", "topic")


def extract_data_page(html_bytes) -> dict:
    """Return the parsed Inertia `data-page` JSON, or {} if not an Inertia page."""
    soup = BeautifulSoup(html_bytes, "html.parser")
    node = soup.find(attrs={"data-page": True})
    if not node:
        return {}
    try:
        return json.loads(node["data-page"])   # bs4 already HTML-unescapes it
    except (json.JSONDecodeError, TypeError):
        return {}


def _first(d: dict, keys):
    for k in keys:
        if k in d and isinstance(d[k], (str, int, float)) and str(d[k]).strip():
            return str(d[k]).strip()
    return ""


def _looks_like_article(d: dict) -> bool:
    return isinstance(d, dict) and bool(_first(d, _TITLE_KEYS))


def _has_date(d: dict) -> bool:
    return isinstance(d, dict) and bool(_first(d, _DATE_KEYS))


def find_article_list(props):
    """Recursively locate the article list in Inertia props.

    Prefers the largest list whose items carry a date (real article rows) over a
    title-only list, so navigation menus (name+url, no date) aren't mistaken for
    articles.
    """
    best_dated, best_any = [], []

    def walk(node):
        nonlocal best_dated, best_any
        if isinstance(node, list):
            if node and all(_looks_like_article(x) for x in node):
                if len(node) > len(best_any):
                    best_any = node
                if all(_has_date(x) for x in node) and len(node) > len(best_dated):
                    best_dated = node
            for item in node:
                walk(item)
        elif isinstance(node, dict):
            for v in node.values():       # paginated rows often nest under "data"
                walk(v)

    walk(props)
    return best_dated or best_any


def normalize_article(d: dict, base_url: str = "") -> dict:
    """Pull title/url/date/category out of a raw Inertia article dict."""
    title = _first(d, _TITLE_KEYS)
    url = _first(d, _URL_KEYS)
    if url and not url.startswith("http") and base_url:
        url = base_url.rstrip("/") + "/" + url.lstrip("/")
    cat = _first(d, _CAT_KEYS)
    if not cat:                       # category sometimes nested as an object
        for k in _CAT_KEYS:
            v = d.get(k)
            if isinstance(v, dict):
                cat = _first(v, ("name", "title", "nama", "slug"))
                if cat:
                    break
    return {"title": title, "url": url, "date": _first(d, _DATE_KEYS),
            "category": cat}


# --- WordPress REST API -------------------------------------------------------
def wp_rest_posts(base_url, search="", max_pages=10, per_page=100):
    """Fetch posts via /wp-json/wp/v2/posts. Returns [] if the site has no WP API.

    Each returned dict: {title, url, date, category}. Date is WordPress ISO.
    """
    from .base import fetch_page

    out = []
    for page in range(1, max_pages + 1):
        q = f"search={search}&" if search else ""
        url = (f"{base_url.rstrip('/')}/wp-json/wp/v2/posts?"
               f"{q}per_page={per_page}&page={page}&_embed=wp:term")
        resp = fetch_page(url, retries=2)
        if not resp:
            break
        try:
            data = resp.json()
        except ValueError:
            break                       # not JSON -> no WP REST API here
        if not isinstance(data, list) or not data:
            break
        for p in data:
            if not isinstance(p, dict):
                continue
            title = (p.get("title") or {}).get("rendered", "")
            title = BeautifulSoup(title, "html.parser").get_text(strip=True)
            cat = ""
            terms = (p.get("_embedded") or {}).get("wp:term") or []
            if terms and terms[0]:
                cat = (terms[0][0] or {}).get("name", "")
            out.append({"title": title, "url": p.get("link", ""),
                        "date": p.get("date", ""), "category": cat})
        if len(data) < per_page:
            break
    return out
