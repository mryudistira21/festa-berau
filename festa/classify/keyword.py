"""Local, offline keyword/rule-based classifier (KBLI category, thematic, or both)."""
import re
import unicodedata

from ..kbli import load_categories, load_thematic_categories
from .base import (LEVEL_ALL, LEVEL_CATEGORY, LEVEL_THEMATIC, BaseClassifier,
                   Classification)


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "")
    return "".join(c for c in s if not unicodedata.combining(c)).lower()


def _compile_patterns(cats):
    names = {}
    patterns = {}
    for cat in cats:
        code = cat["code"]
        names[code] = cat["name"]
        pats = []
        for kw in cat["keywords"]:
            kw_n = _norm(kw)
            if not kw_n:
                continue
            weight = 1.0 + 0.5 * kw_n.count(" ")
            rx = re.compile(r"(?<![a-z0-9])" + re.escape(kw_n) + r"(?![a-z0-9])")
            pats.append((weight, rx))
        patterns[code] = pats
    return names, patterns


class KeywordClassifier(BaseClassifier):
    name = "local-keyword"
    supported_levels = (LEVEL_CATEGORY, LEVEL_THEMATIC, LEVEL_ALL)

    def __init__(self, include_thematic: bool = True):
        self._by_level = {}
        kbli_cats = load_categories(include_thematic=False)
        them_cats = load_thematic_categories()
        self._by_level[LEVEL_CATEGORY] = _compile_patterns(kbli_cats)
        self._by_level[LEVEL_THEMATIC] = _compile_patterns(them_cats)
        all_cats = kbli_cats + them_cats if include_thematic else kbli_cats
        self._by_level[LEVEL_ALL] = _compile_patterns(all_cats)

    def classify(self, text, level=LEVEL_CATEGORY, title=""):
        if level not in self._by_level:
            level = LEVEL_CATEGORY
        names, patterns = self._by_level[level]
        body = _norm(text)
        head = _norm(title)
        scores = {}
        for code, pats in patterns.items():
            s = 0.0
            for weight, rx in pats:
                hits = len(rx.findall(body))
                if hits:
                    s += weight * hits
                if head and rx.search(head):
                    s += weight * 1.5
            if s:
                scores[code] = s

        if not scores:
            return Classification.empty(level, self.name)

        ranked = sorted(scores.items(), key=lambda kv: -kv[1])
        total = sum(scores.values())
        top_code, top_score = ranked[0]
        alts = [(c, names[c], round(sc / total, 3)) for c, sc in ranked[1:4]]
        secondary = [c for c, sc in ranked[1:3] if sc >= 0.45 * top_score]
        return Classification(
            code=top_code,
            name=names[top_code],
            confidence=round(top_score / total, 3),
            level=level,
            method=self.name,
            alternatives=alts,
            secondary_codes=secondary,
        )
