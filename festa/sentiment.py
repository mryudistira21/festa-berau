"""Local lexicon-based sentiment for Indonesian news headlines.

Offline and transparent: counts positive vs. negative cue words (with simple
negation handling) and returns a label + score in [-1, 1]. Good enough as a
baseline; the Gemini backend produces sentiment of higher quality.

Labels: "Positif", "Netral", "Negatif".
"""
import re

LABELS = ("Positif", "Netral", "Negatif")

_POSITIVE = {
    "berhasil", "sukses", "untung", "juara", "menang", "kemenangan", "prestasi",
    "penghargaan", "apresiasi", "dukung", "mendukung", "dukungan", "sepakat",
    "resmikan", "meresmikan", "bangun", "membangun", "pembangunan", "kembangkan",
    "mengembangkan", "perbaikan", "bantu", "membantu", "bantuan", "sejahtera",
    "kesejahteraan", "maju", "kemajuan", "positif", "optimis", "optimisme",
    "lancar", "aman", "selamat", "sehat", "gratis", "hemat", "surplus", "panen",
    "rekor", "terbaik", "unggul", "unggulan", "inovasi", "peluang", "investasi",
    "hibah", "raih", "meraih", "lulus", "wisuda", "meriah", "antusias", "pulih",
    "membaik", "harapan", "berkualitas", "produktif", "efektif", "efisien",
    "nyaman", "bahagia", "senang", "syukur", "bersyukur",
}
# Directional words (naik, turun, meningkat, menurun, berkurang) are deliberately
# excluded: their valence depends on the subject ("harga naik" is bad, "kemiskinan
# turun" is good), so counting them causes systematic errors.

_NEGATIVE = {
    "gagal", "kegagalan", "anjlok", "merosot", "rugi", "kerugian", "korupsi",
    "koruptor", "tangkap", "ditangkap", "tersangka", "kasus", "bencana",
    "banjir", "kebakaran", "terbakar", "kecelakaan", "tewas", "meninggal",
    "korban", "longsor", "krisis", "konflik", "protes", "demo", "tolak",
    "menolak", "penolakan", "keluhan", "keluh", "mengeluh", "masalah",
    "bermasalah", "ancaman", "terancam", "bahaya", "darurat", "pemadaman",
    "byarpet", "padam", "mahal", "langka", "defisit", "utang", "miskin",
    "kemiskinan", "pengangguran", "phk", "stunting", "wabah", "penyakit",
    "narkoba", "judi", "perjudian", "pencurian", "curi", "perampokan",
    "pembunuhan", "kekerasan", "pelecehan", "tppo", "ilegal", "illegal",
    "pungli", "sengketa", "gugat", "digugat", "denda", "sanksi", "bangkrut",
    "runtuh", "rusak", "kerusakan", "bocor", "pencemaran", "limbah", "macet",
    "tunggak", "tunggakan", "telat", "batal", "dibatalkan", "tunda", "ditunda",
    "kritik", "dikritik", "geram", "kecewa", "kekecewaan", "resah", "cemas",
    "khawatir", "waspada", "ricuh", "bentrok", "razia", "tertibkan", "bongkar",
    "dibongkar", "hiv", "kriminal", "lesu",
}

_NEGATORS = {"tidak", "tak", "tanpa", "bukan", "belum", "kurang", "anti", "jangan"}

_WORD = re.compile(r"[a-z]+")


class LexiconSentiment:
    name = "local-lexicon"

    def score(self, text: str):
        tokens = _WORD.findall((text or "").lower())
        pos = neg = 0
        for i, w in enumerate(tokens):
            flipped = (i >= 1 and tokens[i - 1] in _NEGATORS) or \
                      (i >= 2 and tokens[i - 2] in _NEGATORS)
            if w in _POSITIVE:
                neg += 1 if flipped else 0
                pos += 0 if flipped else 1
            elif w in _NEGATIVE:
                pos += 1 if flipped else 0
                neg += 0 if flipped else 1
        total = pos + neg
        if total == 0:
            return "Netral", 0.0
        s = (pos - neg) / total
        label = "Positif" if s > 0.15 else "Negatif" if s < -0.15 else "Netral"
        return label, round(s, 3)

    def score_many(self, texts):
        return [self.score(t) for t in texts]
