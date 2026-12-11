"""Classifier factory and public classification helpers.

Backends:
  - "local" / "keyword"   -> KeywordClassifier (offline, default, category only)
  - "embedding"           -> EmbeddingClassifier (local, needs sentence-transformers)
  - "gemini"              -> GeminiClassifier (needs google-generativeai + API key)
"""
from ..config import KBLI_COLUMNS
from ..model import classification_text
from .base import (LEVEL_CATEGORY, LEVEL_DIVISION, BaseClassifier,
                   Classification)
from .keyword import KeywordClassifier


def get_classifier(backend: str, **kwargs) -> BaseClassifier:
    key = (backend or "").strip().lower()
    if key in ("local", "local (offline)", "keyword", "local-keyword"):
        return KeywordClassifier()
    if key in ("embedding", "local-embedding"):
        from .embedding import EmbeddingClassifier
        return EmbeddingClassifier(**kwargs)
    if key in ("gemini", "gemini (zero-shot)"):
        from .gemini import GeminiClassifier
        return GeminiClassifier(**kwargs)
    raise ValueError(f"Unknown classifier backend: {backend!r}")


def classify_articles(articles, classifier: BaseClassifier,
                      level: str = LEVEL_CATEGORY, progress=None):
    """Classify a list of article dicts in place, adding KBLI_COLUMNS.

    Falls back to category level if the backend doesn't support `level`.
    """
    if not classifier.supports(level):
        level = LEVEL_CATEGORY
    texts = [classification_text(a) for a in articles]
    titles = [a.get("title", "") for a in articles]
    results = classifier.classify_many(texts, level=level, titles=titles,
                                       progress=progress)
    for art, res in zip(articles, results):
        art["kbli_code"] = res.code
        art["kbli_name"] = res.name
        art["kbli_confidence"] = res.confidence
        art["kbli_level"] = res.level
        art["kbli_method"] = res.method
    return articles


__all__ = ["get_classifier", "classify_articles", "Classification",
           "BaseClassifier", "LEVEL_CATEGORY", "LEVEL_DIVISION", "KBLI_COLUMNS"]
