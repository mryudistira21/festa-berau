"""Gemini zero-shot classifier (KBLI category or 2-digit) + sentiment in one call.

Needs the `google-generativeai` package and a Gemini API key (supplied by the
caller, never hard-coded). Classifies in batches to keep request count low, and
returns KBLI code + sentiment together so sentiment costs no extra API calls.
"""
import json
import re

from ..config import GEMINI_BATCH_SIZE, GEMINI_DEFAULT_MODEL
from ..kbli import category_names, golongan_pokok_divisions, load_categories
from .base import (LEVEL_CATEGORY, LEVEL_DIVISION, BaseClassifier,
                   Classification)

_SENTIMENT_MAP = {
    "positif": "Positif", "positive": "Positif",
    "negatif": "Negatif", "negative": "Negatif",
    "netral": "Netral", "neutral": "Netral",
}


class GeminiClassifier(BaseClassifier):
    name = "gemini"
    supported_levels = (LEVEL_CATEGORY, LEVEL_DIVISION)
    provides_sentiment = True

    def __init__(self, api_key: str, model: str = GEMINI_DEFAULT_MODEL,
                 batch_size: int = GEMINI_BATCH_SIZE):
        if not api_key:
            raise ValueError("Gemini API key is required.")
        try:
            import google.generativeai as genai
        except ImportError as exc:
            raise ImportError(
                "google-generativeai is not installed. "
                "Run: pip install google-generativeai"
            ) from exc
        genai.configure(api_key=api_key)
        self._model = genai.GenerativeModel(model)
        self.model_name = model
        self.batch_size = max(1, batch_size)
        self._cat_names = category_names()

    # ---- prompt ----------------------------------------------------------
    def _taxonomy_block(self, level):
        if level == LEVEL_DIVISION:
            lines = [f"{d['code']}\t{d['category']}\t{d['name']}"
                     for d in golongan_pokok_divisions()]
            header = ("Daftar golongan pokok KBLI 2025 (kode 2 digit\tkategori\tnama). "
                      "Pilih SATU kode 2 digit yang paling sesuai:")
            return header + "\n" + "\n".join(lines)
        lines = [f"{c['code']}\t{c['name']} — {c['scope']}" for c in load_categories()]
        header = ("Daftar kategori KBLI 2025 (kode 1 huruf\tnama — cakupan). "
                  "Pilih SATU huruf kategori yang paling sesuai:")
        return header + "\n" + "\n".join(lines)

    def _prompt(self, batch, level):
        items = "\n".join(f"{i+1}. {t}" for i, t in enumerate(batch))
        code_kind = "kode golongan pokok 2 digit" if level == LEVEL_DIVISION else "huruf kategori"
        return f"""Anda menganalisis berita ekonomi daerah (KBLI 2025) dan sentimennya.
{self._taxonomy_block(level)}

Untuk setiap berita: (1) tentukan {code_kind} KBLI yang paling mencerminkan aktivitas ekonomi utamanya, dan (2) tentukan sentimen beritanya: "positif", "netral", atau "negatif".

Berita:
{items}

Jawab HANYA dengan array JSON, satu objek per berita, urut sesuai nomor:
[{{"n": 1, "code": "...", "confidence": 0.0, "sentiment": "netral"}}]
confidence antara 0 dan 1. Tanpa teks lain."""

    # ---- parsing ---------------------------------------------------------
    @staticmethod
    def _parse(raw_text):
        m = re.search(r"\[.*\]", raw_text, re.S)
        if not m:
            return {}
        try:
            data = json.loads(m.group(0))
        except json.JSONDecodeError:
            return {}
        out = {}
        for obj in data:
            try:
                sentiment = _SENTIMENT_MAP.get(str(obj.get("sentiment", "")).strip().lower(), "")
                out[int(obj["n"])] = (str(obj["code"]).strip(),
                                      float(obj.get("confidence", 0.0)), sentiment)
            except (KeyError, ValueError, TypeError):
                continue
        return out

    def _name_for(self, code, level):
        if level == LEVEL_DIVISION:
            for d in golongan_pokok_divisions():
                if d["code"] == code:
                    return d["name"]
            return code
        return self._cat_names.get(code, code)

    # ---- classification --------------------------------------------------
    def classify(self, text, level=LEVEL_CATEGORY, title=""):
        return self.classify_many([text], level=level, titles=[title])[0]

    def classify_many(self, texts, level=LEVEL_CATEGORY, titles=None, progress=None):
        results = [Classification.empty(level, self.name) for _ in texts]
        done = 0
        for start in range(0, len(texts), self.batch_size):
            batch = texts[start:start + self.batch_size]
            try:
                resp = self._model.generate_content(self._prompt(batch, level))
                parsed = self._parse(resp.text)
            except Exception:
                parsed = {}
            for j in range(len(batch)):
                code, conf, sentiment = parsed.get(j + 1, ("", 0.0, ""))
                if code:
                    results[start + j] = Classification(
                        code=code, name=self._name_for(code, level),
                        confidence=round(conf, 3), level=level, method=self.name,
                        sentiment=sentiment)
            done += len(batch)
            if progress:
                progress(done, len(texts))
        return results
