"""Local, offline keyword/rule-based classifier (category level only).

Transparent and dependency-free: scores each KBLI category by weighted keyword
matches in the article text, with a bonus for matches in the title. Good enough
for clearly-worded headlines and safe for Streamlit Cloud (no model download).
"""
import re
import unicodedata

from ..kbli import load_categories
from .base import LEVEL_CATEGORY, BaseClassifier, Classification


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "")
    return "".join(c for c in s if not unicodedata.combining(c)).lower()


class KeywordClassifier(BaseClassifier):
    name = "local-keyword"
    supported_levels = (LEVEL_CATEGORY,)

    def __init__(self):
        self._names = {}
        self._patterns = {}   # code -> list[(weight, compiled_regex)]
        for cat in load_categories():
            code = cat["code"]
            self._names[code] = cat["name"]
            pats = []
            for kw in cat["keywords"]:
                kw_n = _norm(kw)
                if not kw_n:
                    continue
                weight = 1.0 + 0.5 * kw_n.count(" ")   # multiword terms heavier
                rx = re.compile(r"(?<![a-z0-9])" + re.escape(kw_n) + r"(?![a-z0-9])")
                pats.append((weight, rx))
            self._patterns[code] = pats

    def classify(self, text, level=LEVEL_CATEGORY, title=""):
        body = _norm(text)
        head = _norm(title)
        scores = {}
        for code, pats in self._patterns.items():
            s = 0.0
            for weight, rx in pats:
                hits = len(rx.findall(body))
                if hits:
                    s += weight * hits
                if head and rx.search(head):
                    s += weight * 1.5        # title match bonus
            if s:
                scores[code] = s

        if not scores:
            return Classification.empty(LEVEL_CATEGORY, self.name)

        ranked = sorted(scores.items(), key=lambda kv: -kv[1])
        total = sum(scores.values())
        top_code, top_score = ranked[0]
        alts = [(c, self._names[c], round(sc / total, 3)) for c, sc in ranked[1:4]]
        return Classification(
            code=top_code,
            name=self._names[top_code],
            confidence=round(top_score / total, 3),
            level=LEVEL_CATEGORY,
            method=self.name,
            alternatives=alts,
        )
