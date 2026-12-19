from unittest.mock import MagicMock, patch

from festa.classify import get_classifier
from festa.classify.base import LEVEL_ALL, LEVEL_CATEGORY, LEVEL_THEMATIC
from festa.classify.gemini import GeminiClassifier
from festa.enrich import fetch_article_text
from festa.sentiment import LexiconSentiment


def test_sentiment_context_turun():
    s = LexiconSentiment()
    lbl1, sc1 = s.score("Angka kemiskinan di Berau menurun tahun ini")
    assert lbl1 == "Positif" and sc1 > 0

    lbl2, sc2 = s.score("Produksi batu bara menurun tajam")
    assert lbl2 == "Negatif" and sc2 < 0

    lbl3, sc3 = s.score("Pengangguran meningkat akibat PHK")
    assert lbl3 == "Negatif" and sc3 < 0

    lbl4, sc4 = s.score("BSU Tahun Ini Dipotong Rp300 Ribu, Kemnaker Beri Penjelasan")
    assert lbl4 == "Negatif" and sc4 < 0


def test_keyword_classifier_kbli_and_thematic():
    clf = get_classifier("local")
    r_mining = clf.classify("Ekspor batu bara dan izin tambang di Berau meningkat", level=LEVEL_ALL)
    assert r_mining.code == "B"

    r_pov = clf.classify("BLT dan bansos untuk keluarga miskin di Berau segera cair", level=LEVEL_THEMATIC)
    assert r_pov.code == "KEMISKINAN"

    r_lab = clf.classify("Disnaker menggelar bursa kerja untuk menekan pengangguran dan PHK", level=LEVEL_ALL)
    assert r_lab.code == "TENAGA_KERJA"

    r_kbli_only = clf.classify("BLT dan bansos untuk keluarga miskin", level=LEVEL_CATEGORY)
    assert r_kbli_only.code not in ("KEMISKINAN", "TENAGA_KERJA")


def test_fetch_full_article_body():
    html = (
        b"<article>"
        b"<p>Paragraf pertama artikel ekonomi Kabupaten Berau yang cukup panjang untuk diambil.</p>"
        b"<p>Paragraf kedua membahas sektor pertambangan dan pariwisata di daerah pesisir.</p>"
        b"</article>"
    )
    with patch("festa.enrich.fetch_page", return_value=MagicMock(content=html)):
        text = fetch_article_text("https://example.com/a", full_body=True)
    assert "Paragraf pertama" in text and "Paragraf kedua" in text


def test_gemini_error_and_sentiment_score_handling():
    with patch("google.genai.Client") as mock_client_cls:
        client = MagicMock()
        mock_client_cls.return_value = client

        clf = GeminiClassifier(api_key="dummy-key")

        # 1. Valid response with sentiment_score & secondary
        client.models.generate_content.return_value = MagicMock(
            text='[{"n": 1, "code": "B", "secondary": ["TENAGA_KERJA"], "confidence": 0.9, "sentiment": "positif", "sentiment_score": 0.8}]'
        )
        res = clf.classify_many(["Produksi tambang menyerap tenaga kerja"], level=LEVEL_ALL)
        assert res[0].code == "B"
        assert res[0].secondary_codes == ["TENAGA_KERJA"]
        assert res[0].sentiment == "Positif"
        assert res[0].sentiment_score == 0.8
        assert res[0].error == ""

        # 2. Invalid JSON response
        client.models.generate_content.return_value = MagicMock(text="not json at all")
        res_bad = clf.classify_many(["Berita uji"], level=LEVEL_CATEGORY)
        assert res_bad[0].code == "?"
        assert res_bad[0].error == "invalid_json"

        # 3. Invalid KBLI code
        client.models.generate_content.return_value = MagicMock(
            text='[{"n": 1, "code": "ZZ", "confidence": 0.5, "sentiment": "netral"}]'
        )
        res_code = clf.classify_many(["Berita uji"], level=LEVEL_CATEGORY)
        assert res_code[0].code == "?"
        assert res_code[0].error == "invalid_kbli_code:ZZ"

        # 4. API exception
        client.models.generate_content.side_effect = RuntimeError("quota exceeded")
        res_err = clf.classify_many(["Berita uji"], level=LEVEL_CATEGORY)
        assert res_err[0].code == "?"
        assert "api_error" in res_err[0].error
