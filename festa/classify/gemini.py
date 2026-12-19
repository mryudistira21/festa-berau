"""Gemini zero-shot classifier (KBLI category/2-digit + thematic) & sentiment via google-genai."""
import json
import re
from typing import Dict, Tuple

from ..config import GEMINI_BATCH_SIZE, GEMINI_DEFAULT_MODEL
from ..kbli import (category_names, golongan_pokok_divisions, load_categories,
                    load_thematic_categories)
from .base import (LEVEL_ALL, LEVEL_CATEGORY, LEVEL_DIVISION, LEVEL_THEMATIC,
                   BaseClassifier, Classification)

_SENTIMENT_MAP = {
    "positif": "Positif", "positive": "Positif",
    "negatif": "Negatif", "negative": "Negatif",
    "netral": "Netral", "neutral": "Netral",
}
_DEFAULT_SENTIMENT_SCORE = {"Positif": 0.7, "Netral": 0.0, "Negatif": -0.7}


class GeminiClassifier(BaseClassifier):
    name = "gemini"
    supported_levels = (LEVEL_CATEGORY, LEVEL_DIVISION, LEVEL_THEMATIC, LEVEL_ALL)
    provides_sentiment = True

    def __init__(self, api_key: str, model: str = GEMINI_DEFAULT_MODEL,
                 batch_size: int = GEMINI_BATCH_SIZE, include_thematic: bool = True):
        if not api_key:
            raise ValueError("Gemini API key is required.")
        try:
            from google import genai
        except ImportError as exc:
            raise ImportError(
                "google-genai is not installed. Run: pip install google-genai"
            ) from exc
        self._client = genai.Client(api_key=api_key)
        self.model_name = model
        self.batch_size = max(1, batch_size)
        self.include_thematic = include_thematic
        self._cat_names = category_names(include_thematic=include_thematic)
        self._kbli_cat_names = category_names(include_thematic=False)
        self._them_names = {c["code"]: c["name"] for c in load_thematic_categories()}
        self._div_names = {d["code"]: d["name"] for d in golongan_pokok_divisions()}

    # ---- prompt ----------------------------------------------------------
    def _taxonomy_block(self, level):
        if level == LEVEL_DIVISION:
            lines = [f"{d['code']}\t{d['category']}\t{d['name']}"
                     for d in golongan_pokok_divisions()]
            header = ("Daftar golongan pokok KBLI 2025 (kode 2 digit\tkategori\tnama). "
                      "Pilih SATU kode 2 digit utama:")
            return header + "\n" + "\n".join(lines)
        if level == LEVEL_THEMATIC:
            lines = [f"{c['code']}\t{c['name']} — {c['scope']}"
                     for c in load_thematic_categories()]
            header = ("Daftar kategori tematik sosial-ekonomi (kode\tnama — cakupan). "
                      "Pilih SATU kode yang paling sesuai (atau '?' jika tidak relevan):")
            return header + "\n" + "\n".join(lines)
        inc_them = (level == LEVEL_ALL) or self.include_thematic
        lines = [f"{c['code']}\t{c['name']} — {c['scope']}"
                 for c in load_categories(include_thematic=inc_them)]
        header = ("Daftar kategori KBLI 2025" + (" & tematik" if inc_them else "") +
                  " (kode\tnama — cakupan). Pilih SATU kode utama (dan opsional secondary):")
        return header + "\n" + "\n".join(lines)

    def _prompt(self, batch, level):
        items = "\n".join(f"{i+1}. {t}" for i, t in enumerate(batch))
        code_kind = "kode golongan pokok 2 digit" if level == LEVEL_DIVISION else "kode kategori"
        return f"""Anda menganalisis berita ekonomi daerah (KBLI 2025) dan sentimennya.
{self._taxonomy_block(level)}

Untuk setiap berita:
1. Tentukan {code_kind} utama yang paling mencerminkan topik/aktivitas utamanya.
2. Jika ada sektor/tema tambahan yang jelas terlibat, isi array "secondary" (maks 2 kode), jika tidak ada isi [].
3. Tentukan sentimen beritanya: "positif", "netral", atau "negatif", serta "sentiment_score" (-1.0 sampai 1.0).

Berita:
{items}

Jawab HANYA dengan array JSON, satu objek per berita, urut sesuai nomor:
[{{"n": 1, "code": "...", "secondary": [], "confidence": 0.0, "sentiment": "netral", "sentiment_score": 0.0}}]
confidence antara 0 dan 1. Tanpa teks lain."""

    # ---- parsing ---------------------------------------------------------
    @staticmethod
    def _parse(raw_text: str) -> Tuple[Dict[int, dict], str]:
        m = re.search(r"\[.*\]", raw_text or "", re.S)
        if not m:
            return {}, "invalid_json"
        try:
            data = json.loads(m.group(0))
        except json.JSONDecodeError:
            return {}, "invalid_json"
        if not isinstance(data, list):
            return {}, "invalid_json"

        out: Dict[int, dict] = {}
        for obj in data:
            if not isinstance(obj, dict):
                continue
            try:
                n = int(obj["n"])
                code = str(obj.get("code", "")).strip()
                conf = max(0.0, min(1.0, float(obj.get("confidence", 0.0))))
                sent = _SENTIMENT_MAP.get(str(obj.get("sentiment", "")).strip().lower(), "")
                raw_score = obj.get("sentiment_score", None)
                if raw_score is not None:
                    sent_score = max(-1.0, min(1.0, float(raw_score)))
                else:
                    sent_score = _DEFAULT_SENTIMENT_SCORE.get(sent, 0.0)
                sec = [str(s).strip() for s in (obj.get("secondary") or []) if str(s).strip()]
                out[n] = {
                    "code": code,
                    "confidence": conf,
                    "sentiment": sent,
                    "sentiment_score": round(sent_score, 3),
                    "secondary": sec[:2],
                }
            except (KeyError, ValueError, TypeError):
                continue
        return out, ""

    def _valid_codes(self, level: str) -> dict:
        if level == LEVEL_DIVISION:
            return self._div_names
        if level == LEVEL_THEMATIC:
            return self._them_names
        if level == LEVEL_CATEGORY and not self.include_thematic:
            return self._kbli_cat_names
        if level == LEVEL_CATEGORY:
            return self._kbli_cat_names
        return self._cat_names

    # ---- classification --------------------------------------------------
    def classify(self, text, level=LEVEL_CATEGORY, title=""):
        return self.classify_many([text], level=level, titles=[title])[0]

    def classify_many(self, texts, level=LEVEL_CATEGORY, titles=None, progress=None):
        results = [Classification.empty(level, self.name) for _ in texts]
        valid = self._valid_codes(level)
        done = 0

        for start in range(0, len(texts), self.batch_size):
            batch = texts[start:start + self.batch_size]
            batch_err = ""
            parsed: Dict[int, dict] = {}
            try:
                resp = self._client.models.generate_content(
                    model=self.model_name,
                    contents=self._prompt(batch, level),
                )
                parsed, parse_err = self._parse(getattr(resp, "text", "") or "")
                if parse_err:
                    batch_err = parse_err
            except Exception as exc:
                batch_err = f"api_error: {exc}"

            for j in range(len(batch)):
                item = parsed.get(j + 1)
                if not item:
                    results[start + j] = Classification.empty(
                        level, self.name, error=batch_err or "empty_response"
                    )
                    continue
                code = item["code"]
                if code not in valid:
                    results[start + j] = Classification.empty(
                        level, self.name, error=f"invalid_kbli_code:{code}"
                    )
                    continue
                sec = [s for s in item["secondary"] if s in valid and s != code]
                results[start + j] = Classification(
                    code=code,
                    name=valid[code],
                    confidence=round(item["confidence"], 3),
                    level=level,
                    method=self.name,
                    secondary_codes=sec,
                    sentiment=item["sentiment"],
                    sentiment_score=item["sentiment_score"],
                )
            done += len(batch)
            if progress:
                progress(done, len(texts))
        return results
