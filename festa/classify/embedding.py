"""Local semantic classifier using sentence-transformers (optional, off by default).

Best run locally with a GPU — it downloads a multilingual embedding model
(~470 MB) and is too heavy for Streamlit Cloud's free tier. Enable it when
running Festa on your own machine for better accuracy than the keyword backend,
without any API cost.

Install:  pip install sentence-transformers
"""
import numpy as np

from ..kbli import (golongan_pokok_divisions, load_categories)
from .base import (LEVEL_CATEGORY, LEVEL_DIVISION, BaseClassifier,
                   Classification)

DEFAULT_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


class EmbeddingClassifier(BaseClassifier):
    name = "local-embedding"
    supported_levels = (LEVEL_CATEGORY, LEVEL_DIVISION)

    def __init__(self, model_name: str = DEFAULT_MODEL):
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise ImportError(
                "sentence-transformers is not installed. "
                "Run: pip install sentence-transformers  (best on your local GPU)"
            ) from exc
        self._model = SentenceTransformer(model_name)
        self.model_name = model_name
        self._anchors = {}      # level -> (codes, names, matrix)
        self._build(LEVEL_CATEGORY)

    def _build(self, level):
        if level in self._anchors:
            return
        if level == LEVEL_DIVISION:
            rows = golongan_pokok_divisions()
            codes = [r["code"] for r in rows]
            names = [r["name"] for r in rows]
            texts = [f"{r['name']}" for r in rows]
        else:
            rows = load_categories()
            codes = [r["code"] for r in rows]
            names = [r["name"] for r in rows]
            texts = [f"{r['name']}. {r['scope']} {' '.join(r['keywords'])}" for r in rows]
        mat = self._model.encode(texts, normalize_embeddings=True,
                                 convert_to_numpy=True)
        self._anchors[level] = (codes, names, mat)

    def classify(self, text, level=LEVEL_CATEGORY, title=""):
        return self.classify_many([text], level=level, titles=[title])[0]

    def classify_many(self, texts, level=LEVEL_CATEGORY, titles=None, progress=None):
        self._build(level)
        codes, names, mat = self._anchors[level]
        titles = titles or [""] * len(texts)
        queries = [f"{ttl}. {t}".strip(". ") for t, ttl in zip(texts, titles)]
        emb = self._model.encode(queries, normalize_embeddings=True,
                                 convert_to_numpy=True)
        sims = emb @ mat.T              # cosine similarity (rows normalised)
        out = []
        for row in sims:
            order = np.argsort(-row)
            best = int(order[0])
            # map cosine [-1,1] -> [0,1] as a rough confidence
            conf = float((row[best] + 1) / 2)
            alts = [(codes[int(k)], names[int(k)], round(float((row[int(k)] + 1) / 2), 3))
                    for k in order[1:4]]
            out.append(Classification(codes[best], names[best], round(conf, 3),
                                      level, self.name, alts))
        if progress:
            progress(len(texts), len(texts))
        return out
