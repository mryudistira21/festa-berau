"""Classifier factory and the analysis pipeline (KBLI + sentiment).

Backends:
  - "local" / "keyword"   -> KeywordClassifier (offline, default, category only)
  - "embedding"           -> EmbeddingClassifier (local, needs sentence-transformers)
  - "gemini"              -> GeminiClassifier (needs google-generativeai + API key)

Sentiment: the Gemini backend returns it in the same call; for local backends the
offline lexicon (festa.sentiment) fills it in.
"""
from ..config import KBLI_COLUMNS, SENTIMENT_COLUMNS
from ..model import classification_text
from ..sentiment import LexiconSentiment
from .base import (LEVEL_CATEGORY, LEVEL_DIVISION, BaseClassifier,
                   Classification)
from .keyword import KeywordClassifier

ANALYSIS_COLUMNS = KBLI_COLUMNS + SENTIMENT_COLUMNS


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
                      level: str = LEVEL_CATEGORY, sentiment: bool = True,
                      progress=None):
    """Classify a list of article dicts in place, adding KBLI + sentiment columns.

    Falls back to category level if the backend doesn't support `level`. Sentiment
    comes from the classifier when it provides it, otherwise from the local lexicon.
    """
    if not classifier.supports(level):
        level = LEVEL_CATEGORY
    texts = [classification_text(a) for a in articles]
    titles = [a.get("title", "") for a in articles]
    results = classifier.classify_many(texts, level=level, titles=titles,
                                       progress=progress)

    lexicon = LexiconSentiment() if sentiment else None
    for art, res, text in zip(articles, results, texts):
        art["kbli_code"] = res.code
        art["kbli_name"] = res.name
        art["kbli_confidence"] = res.confidence
        art["kbli_level"] = res.level
        art["kbli_method"] = res.method
        if sentiment:
            # getattr guards against a stale/cached classifier whose Classification
            # predates the sentiment fields (e.g. Streamlit @st.cache_resource).
            res_sent = getattr(res, "sentiment", "")
            if res_sent:
                art["sentiment"] = res_sent
                art["sentiment_score"] = getattr(res, "sentiment_score", 0.0)
            else:
                art["sentiment"], art["sentiment_score"] = lexicon.score(text)
    return articles


__all__ = ["get_classifier", "classify_articles", "Classification",
           "BaseClassifier", "LEVEL_CATEGORY", "LEVEL_DIVISION",
           "KBLI_COLUMNS", "SENTIMENT_COLUMNS", "ANALYSIS_COLUMNS"]
