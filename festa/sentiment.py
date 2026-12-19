"""Context-aware local lexicon sentiment for Indonesian economic & regional news.

Fixes the naive word-bag bug where 'turun' appeared in both positive and negative
sets (and positive always won via if/elif). Evaluates indicator + direction pairs
first (e.g., 'kemiskinan menurun' -> positive, 'produksi menurun' -> negative,
'kemiskinan naik' -> negative) before falling back to single-word cues.

Labels: "Positif", "Netral", "Negatif".
"""
import re

LABELS = ("Positif", "Netral", "Negatif")

_BAD_THINGS = (
    r"(?:angka\s+)?(?:kemiskinan|miskin|pengangguran|tpt|inflasi|harga(?:\s+bahan)?\s+pokok|"
    r"kasus|kriminalitas|stunting|korupsi|kecelakaan|kebakaran|banjir|bencana|utang|tunggakan)"
)
_GOOD_THINGS = (
    r"(?:ekonomi|pdrb|pertumbuhan|produksi|panen|wisatawan|kunjungan|investasi|"
    r"pendapatan|ekspor|pendapatan\s+asli|pad|daya\s+beli|kesejahteraan|lapangan\s+kerja|"
    r"bsu|bansos|blt|bantuan|subsidi|gaji|upah|tunjangan|anggaran|kuota)"
)
_UP_VERBS = r"(?:naik|meningkat|melonjak|tumbuh|bertambah|melambung)"
_DOWN_VERBS = r"(?:turun|menurun|berkurang|merosot|anjlok|menyusut|dipotong|potong|dipangkas|pangkas|dikurangi)"

_PHRASE_RULES = [
    # Bad indicator going down -> positive
    (re.compile(rf"\b{_BAD_THINGS}\b(?:\s+\w+){{0,3}}\s+\b{_DOWN_VERBS}\b", re.I), 2),
    # Bad indicator going up -> negative
    (re.compile(rf"\b{_BAD_THINGS}\b(?:\s+\w+){{0,3}}\s+\b{_UP_VERBS}\b", re.I), -2),
    # Good indicator going up -> positive
    (re.compile(rf"\b{_GOOD_THINGS}\b(?:\s+\w+){{0,3}}\s+\b{_UP_VERBS}\b", re.I), 2),
    # Good indicator going down -> negative
    (re.compile(rf"\b{_GOOD_THINGS}\b(?:\s+\w+){{0,3}}\s+\b{_DOWN_VERBS}\b", re.I), -2),
]

_POSITIVE = {
    "berhasil", "sukses", "tumbuh", "untung", "juara", "menang", "kemenangan",
    "prestasi", "penghargaan", "apresiasi", "dukung", "mendukung", "dukungan",
    "sepakat", "resmikan", "meresmikan", "bangun", "membangun", "pembangunan",
    "kembangkan", "mengembangkan", "perbaikan", "bantu", "membantu", "bantuan",
    "sejahtera", "kesejahteraan", "maju", "kemajuan", "positif", "optimis",
    "optimisme", "lancar", "aman", "selamat", "sehat", "gratis", "hemat",
    "surplus", "panen", "rekor", "terbaik", "unggul", "unggulan", "inovasi",
    "peluang", "investasi", "hibah", "raih", "meraih", "lulus", "wisuda",
    "meriah", "antusias", "pulih", "membaik", "harapan", "berkualitas",
    "berkembang", "produktif", "efektif", "efisien", "nyaman", "bahagia",
    "senang", "syukur", "bersyukur", "stabil", "menguat",
}

_NEGATIVE = {
    "gagal", "kegagalan", "anjlok", "merosot", "rugi", "kerugian", "korupsi",
    "koruptor", "tangkap", "ditangkap", "tersangka", "bencana", "banjir",
    "kebakaran", "terbakar", "kecelakaan", "tewas", "meninggal", "korban",
    "longsor", "krisis", "konflik", "protes", "demo", "tolak", "menolak",
    "penolakan", "keluhan", "keluh", "mengeluh", "masalah", "bermasalah",
    "ancaman", "terancam", "bahaya", "darurat", "pemadaman", "byarpet",
    "padam", "mahal", "langka", "defisit", "utang", "kemiskinan",
    "pengangguran", "phk", "stunting", "wabah", "penyakit", "narkoba",
    "judi", "perjudian", "pencurian", "curi", "perampokan", "pembunuhan",
    "kekerasan", "pelecehan", "tppo", "ilegal", "illegal", "pungli",
    "sengketa", "gugat", "digugat", "denda", "sanksi", "bangkrut", "runtuh",
    "rusak", "kerusakan", "bocor", "pencemaran", "limbah", "macet",
    "tunggak", "tunggakan", "telat", "batal", "dibatalkan", "tunda",
    "ditunda", "kritik", "dikritik", "geram", "kecewa", "kekecewaan",
    "resah", "cemas", "khawatir", "waspada", "ricuh", "bentrok", "razia",
    "tertibkan", "bongkar", "dibongkar", "hiv", "kriminal", "lesu",
    "dipotong", "potong", "pemotongan", "dipangkas", "pangkas", "pemangkasan",
    "dikurangi", "pengurangan", "penyusutan",
}

_NEGATORS = {"tidak", "tak", "tanpa", "bukan", "belum", "kurang", "anti", "jangan"}

_WORD = re.compile(r"[a-z]+")


class LexiconSentiment:
    name = "local-lexicon"

    def score(self, text: str):
        raw = text or ""
        pos = neg = 0

        for rx, weight in _PHRASE_RULES:
            hits = len(rx.findall(raw))
            if hits:
                if weight > 0:
                    pos += weight * hits
                else:
                    neg += abs(weight) * hits

        tokens = _WORD.findall(raw.lower())
        for i, w in enumerate(tokens):
            flipped = (i >= 1 and tokens[i - 1] in _NEGATORS) or \
                      (i >= 2 and tokens[i - 2] in _NEGATORS)
            if w in _POSITIVE:
                if flipped:
                    neg += 1
                else:
                    pos += 1
            elif w in _NEGATIVE:
                if flipped:
                    pos += 1
                else:
                    neg += 1

        total = pos + neg
        if total == 0:
            return "Netral", 0.0
        s = (pos - neg) / total
        label = "Positif" if s > 0.15 else "Negatif" if s < -0.15 else "Netral"
        return label, round(s, 3)

    def score_many(self, texts):
        return [self.score(t) for t in texts]
