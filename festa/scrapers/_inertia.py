"""Helper for Inertia.js apps (Laravel + Vue/React).

The initial HTML carries the page props as JSON, either as a div attribute
(`<div id="app" data-page="{...}">`) or, with Inertia SSR, as the body of a
`<script data-page type="application/json">{...}</script>` tag (Prokal does the
latter). We parse that JSON instead of chasing CSS classes.
"""
import json

from bs4 import BeautifulSoup


def extract_data_page(html_bytes) -> dict:
    """Return the parsed Inertia page object, or {} if not an Inertia page."""
    soup = BeautifulSoup(html_bytes, "html.parser")
    node = soup.find(attrs={"data-page": True})
    if not node:
        return {}

    # Pattern A: data-page attribute holds the (HTML-escaped) JSON.
    attr = node.get("data-page", "")
    if isinstance(attr, str) and attr.strip().startswith("{"):
        try:
            return json.loads(attr)
        except json.JSONDecodeError:
            pass

    # Pattern B: <script data-page="app" type="application/json">{json}</script>
    text = node.string or node.get_text() or ""
    if text.strip().startswith("{"):
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass
    return {}
