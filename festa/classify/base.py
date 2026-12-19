"""Classifier interface shared by every backend."""
from dataclasses import dataclass, field
from typing import List, Tuple

LEVEL_CATEGORY = "kategori"
LEVEL_DIVISION = "golongan_pokok"
LEVEL_THEMATIC = "tematik"
LEVEL_ALL = "semua"

UNCLASSIFIED = "?"


@dataclass
class Classification:
    code: str                 # e.g. "B" (kategori), "05" (golongan pokok), or "KEMISKINAN"
    name: str                 # human-readable label
    confidence: float         # heuristic classification score in 0..1
    level: str = LEVEL_CATEGORY
    method: str = ""          # which backend produced it
    alternatives: List[Tuple[str, str, float]] = field(default_factory=list)
    secondary_codes: List[str] = field(default_factory=list)
    # sentiment, filled by the Gemini backend; left blank by local backends
    # (the pipeline then applies the local lexicon).
    sentiment: str = ""       # "Positif" | "Netral" | "Negatif" | ""
    sentiment_score: float = 0.0
    error: str = ""           # non-empty if backend encountered an error

    @classmethod
    def empty(cls, level=LEVEL_CATEGORY, method="", error: str = ""):
        return cls(UNCLASSIFIED, "Tidak terklasifikasi", 0.0, level, method, error=error)


class BaseClassifier:
    """Base class. Subclasses implement `classify`; `classify_many` can be
    overridden for batching (e.g. Gemini)."""

    name = "base"
    supported_levels = (LEVEL_CATEGORY,)
    provides_sentiment = False

    def supports(self, level: str) -> bool:
        return level in self.supported_levels

    def classify(self, text: str, level: str = LEVEL_CATEGORY,
                 title: str = "") -> Classification:
        raise NotImplementedError

    def classify_many(self, texts, level=LEVEL_CATEGORY, titles=None,
                      progress=None):
        titles = titles or [""] * len(texts)
        out = []
        for i, (t, ttl) in enumerate(zip(texts, titles)):
            out.append(self.classify(t, level=level, title=ttl))
            if progress:
                progress(i + 1, len(texts))
        return out
