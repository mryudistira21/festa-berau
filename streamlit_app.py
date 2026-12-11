"""Festa Berau — news scraper + KBLI 2025 sector classifier + sentiment (Streamlit)."""
from datetime import date, timedelta

import pandas as pd
import streamlit as st

from festa import dashboard
from festa.classify import (LEVEL_CATEGORY, LEVEL_DIVISION, classify_articles,
                            get_classifier)
from festa.config import (CLASSIFIER_BACKENDS, DEFAULT_BACKEND, DEFAULT_LOOKBACK_DAYS,
                          DEFAULT_SOURCES, GEMINI_DEFAULT_MODEL, NEWS_SOURCES)
from festa.enrich import enrich_bodies
from festa.scrapers import scrape_news

st.set_page_config(page_title="Festa Berau", layout="wide")
st.header("Fenomena Statistik Kabupaten Berau")
st.caption("Berita daerah → sektor ekonomi KBLI 2025 (kategori A–V) + analisis sentimen")

if "df" not in st.session_state:
    st.session_state.df = None


@st.cache_resource(show_spinner=False)
def _keyword_classifier():
    return get_classifier("local")


# --------------------------------------------------------------------------- #
# Sidebar
# --------------------------------------------------------------------------- #
with st.sidebar:
    st.header("Pengaturan")
    start_date = st.date_input("Tanggal Awal",
                               date.today() - timedelta(days=DEFAULT_LOOKBACK_DAYS))
    end_date = st.date_input("Tanggal Akhir", date.today())
    sources = st.multiselect("Sumber Berita", NEWS_SOURCES, default=DEFAULT_SOURCES)

    st.divider()
    st.subheader("Klasifikasi & Sentimen")
    backend = st.radio("Mesin analisis", CLASSIFIER_BACKENDS,
                       index=CLASSIFIER_BACKENDS.index(DEFAULT_BACKEND))
    is_gemini = backend.startswith("Gemini")

    level_label = st.radio(
        "Tingkat klasifikasi KBLI",
        ["Kategori (A–V)", "Golongan pokok (2 digit)"],
        help="Golongan pokok hanya didukung oleh Gemini.",
    )
    level = LEVEL_DIVISION if level_label.startswith("Golongan") else LEVEL_CATEGORY
    if level == LEVEL_DIVISION and not is_gemini:
        st.info("Mode lokal hanya mendukung tingkat kategori. Akan memakai kategori.")
        level = LEVEL_CATEGORY

    gem_key, gem_model = "", GEMINI_DEFAULT_MODEL
    if is_gemini:
        gem_key = st.text_input(
            "Gemini API key", type="password",
            help="Dibiarkan kosong akan memakai st.secrets['GEMINI_API_KEY'].")
        if not gem_key:
            try:
                gem_key = st.secrets.get("GEMINI_API_KEY", "")
            except Exception:
                gem_key = ""
        gem_model = st.text_input("Model Gemini", value=GEMINI_DEFAULT_MODEL)
    else:
        st.caption("Sentimen lokal memakai kamus kata (lexicon) Bahasa Indonesia.")

    fetch_body = st.checkbox(
        "Ambil paragraf awal artikel bila belum ada (lebih akurat, lebih lambat)",
        value=True)
    dedup = st.checkbox("Hapus duplikat (judul + URL)", value=True)

    run = st.button("Scrape & Analisis", type="primary", use_container_width=True)


# --------------------------------------------------------------------------- #
# Run pipeline
# --------------------------------------------------------------------------- #
if run:
    if not sources:
        st.warning("Pilih minimal satu sumber berita.")
        st.stop()

    with st.spinner("Mengambil berita…"):
        status = st.empty()
        articles = scrape_news(
            start_date, end_date, sources,
            progress=lambda s, n: status.write(f"• {s}: {n} berita"))

    if not articles:
        st.warning("Tidak ada berita ditemukan.")
        st.stop()

    if dedup:
        seen, unique = set(), []
        for a in articles:
            key = (a["title"], a["url"])
            if key not in seen:
                seen.add(key)
                unique.append(a)
        articles = unique
    st.success(f"Terkumpul {len(articles)} berita.")

    # lead paragraph (only for articles that don't already carry one)
    if fetch_body and any(not a.get("body") for a in articles):
        bar = st.progress(0.0, text="Mengambil paragraf awal artikel…")
        enrich_bodies(articles, progress=lambda i, n: bar.progress(i / n))
        bar.empty()

    try:
        if is_gemini:
            if not gem_key:
                st.error("Gemini dipilih tetapi API key kosong. "
                         "Isi key atau set st.secrets['GEMINI_API_KEY'].")
                st.stop()
            classifier = get_classifier("gemini", api_key=gem_key, model=gem_model)
        else:
            classifier = _keyword_classifier()
    except Exception as exc:
        st.error(f"Gagal menyiapkan analisis: {exc}")
        st.stop()

    bar = st.progress(0.0, text="Mengklasifikasikan KBLI & sentimen…")
    try:
        classify_articles(articles, classifier, level=level,
                          progress=lambda i, n: bar.progress(i / n))
    except Exception as exc:
        bar.empty()
        st.error(f"Analisis gagal: {exc}")
        st.stop()
    bar.empty()

    st.session_state.df = pd.DataFrame(articles)


# --------------------------------------------------------------------------- #
# Results
# --------------------------------------------------------------------------- #
df = st.session_state.df
if df is not None and not df.empty:
    tab_dash, tab_data = st.tabs(["Dashboard", "Data"])

    with tab_dash:
        dashboard.render(df)

    with tab_data:
        show_cols = [c for c in
                     ["title", "kbli_code", "kbli_name", "kbli_confidence",
                      "sentiment", "portal_category", "date", "source", "url"]
                     if c in df.columns]
        st.dataframe(
            df[show_cols], use_container_width=True, hide_index=True,
            column_config={"url": st.column_config.LinkColumn("url")})

        col1, col2 = st.columns(2)
        with col1:
            st.download_button(
                "Download CSV", df.to_csv(index=False).encode("utf-8"),
                "festa_berau_kbli.csv", "text/csv", use_container_width=True)
        with col2:
            st.download_button(
                "Download JSON", df.to_json(orient="records", indent=2,
                                            force_ascii=False),
                "festa_berau_kbli.json", "application/json",
                use_container_width=True)

with st.expander("Cara Penggunaan"):
    st.markdown("""
1. Pilih rentang tanggal dan sumber berita.
2. Pilih **mesin analisis**: *Local (offline)* atau *Gemini (zero-shot)*.
   Untuk Gemini, isi API key Anda (atau set di `st.secrets`).
3. Pilih tingkat klasifikasi (kategori A–V; golongan pokok hanya di Gemini).
4. Klik **Scrape & Analisis**. Setiap berita diberi sektor KBLI **dan** sentimen.
5. Lihat **Dashboard** untuk sebaran sektor, tren, dan sentimen; atau tab **Data**
   untuk tabel lengkap dan unduhan CSV/JSON.
""")

st.caption("Copyright (c) 2024–2025 BPS Kabupaten Berau")
