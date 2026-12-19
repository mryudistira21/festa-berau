"""Duplicate news clustering across portals (same event reported by multiple sources)."""
import re
from datetime import datetime
from typing import Dict, List, Set

import pandas as pd

_STOPWORDS = {
    "di", "ke", "dari", "dan", "yang", "untuk", "pada", "dengan", "ini", "itu",
    "dalam", "akan", "oleh", "sebagai", "tak", "tidak", "ada", "bisa", "jadi",
    "berau", "kaltim", "kabupaten", "tahun", "hari", "warga", "rp",
}
_TOKEN_RE = re.compile(r"[a-z0-9]{3,}")


def _tokens(title: str) -> Set[str]:
    return {t for t in _TOKEN_RE.findall((title or "").lower()) if t not in _STOPWORDS}


def _jaccard(a: Set[str], b: Set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _parse_day(raw_date: str):
    ts = pd.to_datetime(raw_date, errors="coerce")
    if pd.isna(ts):
        return None
    return ts.to_pydatetime().date()


def cluster_articles(articles: List[Dict], threshold: float = 0.48,
                     max_day_gap: int = 2) -> List[Dict]:
    """Assign `cluster_id` and `cluster_size` to articles reporting the same event."""
    if not articles:
        return articles

    toks = [_tokens(a.get("title", "")) for a in articles]
    days = [_parse_day(a.get("date", "")) for a in articles]

    parent = list(range(len(articles)))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(x: int, y: int) -> None:
        rx, ry = find(x), find(y)
        if rx != ry:
            parent[ry] = rx

    n = len(articles)
    for i in range(n):
        if not toks[i]:
            continue
        for j in range(i + 1, n):
            if not toks[j]:
                continue
            if days[i] and days[j] and abs((days[i] - days[j]).days) > max_day_gap:
                continue
            if _jaccard(toks[i], toks[j]) >= threshold:
                union(i, j)

    groups: Dict[int, List[int]] = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)

    for cid_num, (_, idxs) in enumerate(groups.items(), start=1):
        cid = f"EVT-{cid_num:03d}"
        size = len(idxs)
        for idx in idxs:
            articles[idx]["cluster_id"] = cid
            articles[idx]["cluster_size"] = size

    return articles
