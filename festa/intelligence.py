"""Phase 4 Economic Intelligence: geographic mapping, phenomenon extraction, BPS comparison, & briefing."""
import re
from typing import Dict, List, Optional, Tuple

import pandas as pd

# 13 Kecamatan in Kabupaten Berau + prominent tourism/mining/economic locations
BERAU_LOCATIONS: Dict[str, Tuple[float, float]] = {
    "Tanjung Redeb": (2.1558, 117.4969),
    "Gunung Tabur": (2.1833, 117.4833),
    "Sambaliung": (2.1333, 117.5000),
    "Teluk Bayur": (2.1250, 117.4250),
    "Pulau Derawan": (2.2833, 118.2417),
    "Derawan": (2.2833, 118.2417),
    "Maratua": (2.2167, 118.5833),
    "Kakaban": (2.1500, 118.5333),
    "Sangalaki": (2.0833, 118.4000),
    "Biduk-Biduk": (1.1833, 118.7000),
    "Labuan Cermin": (1.2500, 118.6833),
    "Batu Putih": (1.4167, 118.4833),
    "Biatan": (1.6167, 118.2000),
    "Talisayan": (1.6833, 118.1000),
    "Tabalar": (1.8333, 117.9000),
    "Kelay": (1.8833, 117.0833),
    "Segah": (2.3167, 117.0500),
    "Kabupaten Berau": (2.1558, 117.4969),
}

_LOC_PATTERNS = [
    (name, coords, re.compile(rf"\b{re.escape(name)}\b", re.I))
    for name, coords in BERAU_LOCATIONS.items()
    if name != "Kabupaten Berau"
]

_PHENOMENON_RULES = [
    (re.compile(r"\b(kemiskinan|miskin|blt|bansos|pkh|pangan murah)\b.*\b(turun|menurun|cair|disalurkan|tekan)\b", re.I),
     "Penurunan / Penanganan Kemiskinan", "positive", "Perlindungan Sosial"),
    (re.compile(r"\b(kemiskinan|miskin)\b.*\b(naik|meningkat|bertambah)\b", re.I),
     "Kenaikan Kemiskinan", "negative", "Kemiskinan"),
    (re.compile(r"\b(pengangguran|phk|tpt)\b.*\b(naik|meningkat|bertambah|ancam)\b", re.I),
     "Tekanan Pengangguran / PHK", "negative", "Ketenagakerjaan"),
    (re.compile(r"\b(lowongan|bursa kerja|job fair|pelatihan kerja|tenaga kerja lokal)\b", re.I),
     "Penyerapan / Pelatihan Tenaga Kerja", "positive", "Ketenagakerjaan"),
    (re.compile(r"\b(wisatawan|kunjungan|okupansi|turis|liburan)\b.*\b(naik|meningkat|ramai|melonjak)\b", re.I),
     "Peningkatan Aktivitas Pariwisata", "positive", "Pariwisata"),
    (re.compile(r"\b(batu bara|tambang|pertambangan)\b.*\b(naik|meningkat|ekspor|produksi)\b", re.I),
     "Peningkatan Aktivitas Pertambangan", "positive", "Pertambangan"),
    (re.compile(r"\b(harga|beras|sembako|inflasi|pangan|bbm|elpiji)\b.*\b(naik|melonjak|mahal|langka)\b", re.I),
     "Kenaikan Harga / Tekanan Inflasi", "negative", "Harga & Inflasi"),
    (re.compile(r"\b(jalan|jembatan|bandara|pelabuhan|infrastruktur|listrik|air bersih)\b.*\b(bangun|perbaiki|resmikan|proyek|rampung)\b", re.I),
     "Pembangunan Infrastruktur", "positive", "Infrastruktur"),
    (re.compile(r"\b(panen|sawit|padi|ikan|udang|perkebunan|pertanian)\b.*\b(naik|meningkat|melimpah|ekspor)\b", re.I),
     "Peningkatan Produksi Primer", "positive", "Pertanian & Perikanan"),
    (re.compile(r"\b(banjir|longsor|kebakaran|kerusakan|limbah|pencemaran|pemadaman)\b", re.I),
     "Gangguan / Risiko Lingkungan & Utilitas", "negative", "Risiko Operasional"),
]

# Reference macro indicators for Kabupaten Berau (BPS Kabupaten Berau baseline)
BPS_BERAU_INDICATORS = pd.DataFrame([
    {"Indikator": "Pertumbuhan Ekonomi (PDRB ADHK)", "Nilai": "5.42%", "Periode": "2024", "Sektor_Terkait": "B, A, F, G"},
    {"Indikator": "Tingkat Pengangguran Terbuka (TPT)", "Nilai": "4.82%", "Periode": "Agustus 2024", "Sektor_Terkait": "TENAGA_KERJA"},
    {"Indikator": "Persentase Penduduk Miskin", "Nilai": "5.08%", "Periode": "Maret 2024", "Sektor_Terkait": "KEMISKINAN"},
    {"Indikator": "Tingkat Penghunian Kamar (TPK) Hotel", "Nilai": "52.40%", "Periode": "2024", "Sektor_Terkait": "I"},
    {"Indikator": "Share Sektor Pertambangan thd PDRB", "Nilai": "~62.5%", "Periode": "2024", "Sektor_Terkait": "B"},
])


def extract_geo(text: str) -> Tuple[str, float, float]:
    """Return (location_name, lat, lon) matched in text, defaulting to Kabupaten Berau."""
    raw = text or ""
    for name, (lat, lon), rx in _LOC_PATTERNS:
        if rx.search(raw):
            return name, lat, lon
    lat, lon = BERAU_LOCATIONS["Kabupaten Berau"]
    return "Kabupaten Berau", lat, lon


def extract_phenomenon(article: Dict) -> Dict[str, str]:
    """Extract structured economic phenomenon fields locally from title + body."""
    text = f"{article.get('title', '')}. {article.get('body', '')}".strip()
    for rx, label, direction, activity in _PHENOMENON_RULES:
        if rx.search(text):
            return {
                "phenomenon": label,
                "phenomenon_direction": direction,
                "phenomenon_activity": activity,
                "phenomenon_entity": article.get("source", ""),
            }
    sent = article.get("sentiment", "Netral")
    direction = "positive" if sent == "Positif" else "negative" if sent == "Negatif" else "neutral"
    return {
        "phenomenon": article.get("kbli_name", "Aktivitas Ekonomi Umum") or "Aktivitas Ekonomi Umum",
        "phenomenon_direction": direction,
        "phenomenon_activity": article.get("kbli_code", "?"),
        "phenomenon_entity": article.get("source", ""),
    }


def enrich_intelligence(articles: List[Dict]) -> List[Dict]:
    """Populate geo_* and phenomenon_* fields on each article in place."""
    for art in articles:
        text = f"{art.get('title', '')}. {art.get('body', '')}"
        loc, lat, lon = extract_geo(text)
        art["geo_location"] = loc
        art["geo_lat"] = lat
        art["geo_lon"] = lon
        phen = extract_phenomenon(art)
        art.update(phen)
    return articles


def generate_weekly_briefing(df: pd.DataFrame) -> str:
    """Generate a concise Markdown economic phenomenon briefing from analyzed articles."""
    if df is None or df.empty:
        return "Belum ada data berita untuk diringkas."

    total = len(df)
    n_clusters = df["cluster_id"].nunique() if "cluster_id" in df.columns else total
    top_sectors = (
        df[df["kbli_code"] != "?"]["kbli_name"]
        .value_counts()
        .head(5)
    )
    sent_counts = df["sentiment"].value_counts() if "sentiment" in df.columns else pd.Series(dtype=int)
    top_locs = df["geo_location"].value_counts().head(5) if "geo_location" in df.columns else pd.Series(dtype=int)
    top_phen = df["phenomenon"].value_counts().head(5) if "phenomenon" in df.columns else pd.Series(dtype=int)

    lines = [
        "# Briefing Mingguan Fenomena Ekonomi Kabupaten Berau",
        "",
        f"- **Total Artikel Teranalisis:** {total} artikel ({n_clusters} klaster peristiwa unik)",
        f"- **Sentimen Media:** Positif: {int(sent_counts.get('Positif', 0))}, "
        f"Netral: {int(sent_counts.get('Netral', 0))}, Negatif: {int(sent_counts.get('Negatif', 0))}",
        "",
        "> *Catatan Metodologis: Volume berita mencerminkan intensitas liputan media, bukan pengukuran langsung pertumbuhan ekonomi resmi BPS.*",
        "",
        "## Sektor KBLI & Tema Teratas",
    ]
    for name, cnt in top_sectors.items():
        lines.append(f"- **{name}**: {cnt} berita")

    if not top_phen.empty:
        lines.extend(["", "## Fenomena Ekonomi Utama"])
        for ph, cnt in top_phen.items():
            lines.append(f"- {ph} ({cnt} berita)")

    if not top_locs.empty:
        lines.extend(["", "## Sebaran Wilayah Liputan"])
        for loc, cnt in top_locs.items():
            lines.append(f"- {loc}: {cnt} berita")

    return "\n".join(lines)
