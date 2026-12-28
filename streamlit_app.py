"""Festa Berau — Local Economic Intelligence System (Streamlit)."""
import os
from datetime import date, timedelta

import pandas as pd
import streamlit as st

from festa import dashboard
from festa.classify import (LEVEL_ALL, LEVEL_CATEGORY, LEVEL_DIVISION,
                            LEVEL_THEMATIC, classify_articles, get_classifier)
from festa.clustering import cluster_articles
from festa.config import (CLASSIFIER_BACKENDS, DEFAULT_BACKEND, DEFAULT_LOOKBACK_DAYS,
                          DEFAULT_SOURCES, GEMINI_DEFAULT_MODEL, NEWS_SOURCES)
from festa.enrich import enrich_bodies
from festa.intelligence import (BPS_BERAU_INDICATORS, enrich_intelligence,
                                generate_weekly_briefing)
from festa.kbli import category_names
from festa.scrapers import scrape_news_with_health
from festa.storage import (filter_articles_df, load_articles_df, load_health_df,
                           save_analyst_review, save_articles,
                           save_health_records)
from festa.validation import compute_classification_metrics

st.set_page_config(page_title="Festa Berau", layout="wide")
st.header("Festa Berau — Fenomena Daerah")
st.caption(
    "Berita Kabupaten Berau (6 portal) → KBLI 2025 (22 kategori & 87 golongan pokok) "
    "+ Kemiskinan & Tenaga Kerja + Sentimen"
)

if "df" not in st.session_state:
    try:
        hist = load_articles_df(limit=500)
        st.session_state.df = hist if not hist.empty else None
    except Exception:
        st.session_state.df = None

if "health" not in st.session_state:
    st.session_state.health = []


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

    level_options = [
        "Kategori (A-V)",
        "Golongan Pokok (2 digit, 87 Golongan)",
        "Tematik (Kemiskinan dan Tenaga Kerja)",
        "Semua",
    ]
    level_label = st.radio(
        "Tingkat klasifikasi KBLI",
        level_options,
        index=3,
        help="Golongan Pokok (2 digit) didukung oleh Gemini. Pilihan lain didukung penuh oleh Local & Gemini.",
    )
    if level_label.startswith("Golongan"):
        level = LEVEL_DIVISION
    elif level_label.startswith("Tematik"):
        level = LEVEL_THEMATIC
    elif level_label == "Semua":
        level = LEVEL_ALL
    else:
        level = LEVEL_CATEGORY

    if level == LEVEL_DIVISION and not is_gemini:
        st.info("Mode lokal belum mendukung Golongan Pokok 2 digit; otomatis memakai Kategori (A-V).")
        level = LEVEL_CATEGORY

    gem_key, gem_model = "", GEMINI_DEFAULT_MODEL
    if is_gemini:
        gem_key = st.text_input(
            "Gemini API key (wajib isi sendiri)", type="password",
            help="Aplikasi publik tidak memakai secret server. Masukkan API key Anda sendiri.")
        gem_model = st.text_input("Model Gemini", value=GEMINI_DEFAULT_MODEL)
    else:
        st.caption("Sentimen lokal memakai kamus kontekstual Bahasa Indonesia.")

    fetch_body = st.checkbox(
        "Ambil paragraf awal artikel bila belum ada (lebih akurat)", value=True)
    read_full_body = st.checkbox(
        "Baca isi artikel",
        value=False,
        help="Mengambil isi paragraf lengkap artikel untuk klasifikasi dan sentimen lokal yang lebih akurat (lebih lambat).",
    )
    dedup = st.checkbox("Hapus duplikat (judul + URL)", value=True)
    filter_active_range = st.checkbox(
        "Filter tampilan sesuai rentang tanggal & sumber",
        value=True,
        help="Jika dimatikan, seluruh riwayat artikel dari database akan ditampilkan.",
    )

    run = st.button("Scrape & Analisis", type="primary", width="stretch")

    if st.button("Muat Riwayat Database", width="stretch"):
        st.session_state.df = load_articles_df(limit=2000)
        st.rerun()

    if not os.environ.get("FESTA_DESKTOP"):  # hidden inside the Windows app itself
        st.info(
            "💻 Sebagian portal (mis. Berau Terkini, Prokal) memblokir server cloud, "
            "jadi hasil di sini tidak lengkap. Untuk hasil lengkap, "
            "[unduh Festa untuk Windows](https://github.com/mryudistira21/festa-berau/releases/latest) "
            "— berjalan di komputer Anda sendiri."
        )

    with st.expander("Impor Data Lokal (CSV/JSON)"):
        st.caption(
            "Jika portal berita memblokir IP Streamlit Cloud, jalankan scrape di lokal "
            "(atau dengan Festa untuk Windows) lalu unggah hasil CSV/JSON di sini."
        )
        uploaded_data = st.file_uploader(
            "Unggah hasil scrape", type=["csv", "json"], key="import_local_data"
        )
        if uploaded_data is not None and st.button("Simpan ke Aplikasi", width="stretch"):
            try:
                imp_df = (
                    pd.read_csv(uploaded_data)
                    if uploaded_data.name.lower().endswith(".csv")
                    else pd.read_json(uploaded_data)
                )
                records = imp_df.to_dict(orient="records")
                saved_n = save_articles(records)
                st.session_state.df = load_articles_df(limit=2000)
                st.success(f"Berhasil mengimpor {saved_n} artikel.")
                st.rerun()
            except Exception as exc:
                st.error(f"Gagal mengimpor data: {exc}")


# --------------------------------------------------------------------------- #
# Run pipeline
# --------------------------------------------------------------------------- #
if run:
    if not sources:
        st.warning("Pilih minimal satu sumber berita.")
        st.stop()

    st.session_state.df = None

    with st.spinner("Mengambil berita…"):
        log_box = st.container()
        progress_lines = []
        status = log_box.empty()

        def _on_progress(s, n):
            progress_lines.append(f"• {s}: {n} berita")
            status.markdown("  \n".join(progress_lines))

        articles, health = scrape_news_with_health(
            start_date, end_date, sources, progress=_on_progress
        )
        st.session_state.health = health
        save_health_records(health)

    if not articles:
        st.warning("Tidak ada berita ditemukan pada rentang tanggal/sumber yang dipilih.")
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

    if read_full_body:
        bar = st.progress(0.0, text="Membaca isi lengkap artikel…")
        enrich_bodies(articles, full_body=True, progress=lambda i, n: bar.progress(i / n))
        bar.empty()
    elif fetch_body and any(not a.get("body") for a in articles):
        bar = st.progress(0.0, text="Mengambil paragraf awal artikel…")
        enrich_bodies(articles, full_body=False, progress=lambda i, n: bar.progress(i / n))
        bar.empty()

    try:
        if is_gemini:
            if not gem_key:
                st.error("Gemini dipilih tetapi API key kosong. Masukkan Gemini API key Anda.")
                st.stop()
            classifier = get_classifier("gemini", api_key=gem_key, model=gem_model)
        else:
            classifier = _keyword_classifier()
    except Exception as exc:
        st.error(f"Gagal menyiapkan analisis: {exc}")
        st.stop()

    bar = st.progress(0.0, text="Mengklasifikasikan KBLI, tematik & sentimen…")
    try:
        classify_articles(articles, classifier, level=level,
                          progress=lambda i, n: bar.progress(i / n))
    except Exception as exc:
        bar.empty()
        st.error(f"Analisis gagal: {exc}")
        st.stop()
    bar.empty()

    cluster_articles(articles)
    enrich_intelligence(articles)
    save_articles(articles)
    st.session_state.df = load_articles_df(limit=2000)


# --------------------------------------------------------------------------- #
# Source Health Summary Banner (persists after scrape)
# --------------------------------------------------------------------------- #
if st.session_state.health:
    h_err = [h for h in st.session_state.health if h["status"] == "error"]
    h_empty = [h for h in st.session_state.health if h["status"] == "empty"]
    if h_err:
        err_msg = "; ".join(f"**{h['source']}** ({h['error']})" for h in h_err)
        st.error(f"Kendala sumber berita: {err_msg}")
    if h_empty:
        emp_msg = ", ".join(f"**{h['source']}** ({h['latency_sec']}s)" for h in h_empty)
        st.warning(f"Sumber tanpa berita pada rentang ini: {emp_msg}")


# --------------------------------------------------------------------------- #
# Results
# --------------------------------------------------------------------------- #
raw_df = st.session_state.df
df = (
    filter_articles_df(raw_df, start_date=start_date, end_date=end_date, sources=sources)
    if (filter_active_range and raw_df is not None and not raw_df.empty)
    else raw_df
)
if raw_df is not None and not raw_df.empty and df is not None and len(df) != len(raw_df):
    st.caption(
        f"Menampilkan **{len(df)}** dari **{len(raw_df)}** artikel di database "
        f"(difilter sesuai tanggal & sumber di sidebar)."
    )
if df is not None and not df.empty:
    tab_dash, tab_review, tab_intel, tab_data = st.tabs([
        "Dashboard",
        "Verifikasi Analis & Kualitas",
        "Fenomena Ekonomi & BPS",
        "Data & Kesehatan Sumber",
    ])

    with tab_dash:
        dashboard.render(df)

    with tab_review:
        st.subheader("Verifikasi Analis (Human-in-the-Loop)")
        all_codes = sorted(category_names(include_thematic=True).keys())

        # Filter controls so >100 articles are easy to navigate
        rf1, rf2, rf3 = st.columns([1, 1, 2])
        with rf1:
            rev_status_filter = st.selectbox(
                "Filter Status",
                ["Semua", "pending", "approved", "corrected", "irrelevant"],
                index=0,
            )
        with rf2:
            rev_sources = ["Semua"] + sorted(df["source"].dropna().unique().tolist())
            rev_src_filter = st.selectbox("Filter Sumber", rev_sources)
        with rf3:
            rev_query = st.text_input("Cari judul artikel", placeholder="Ketik kata kunci judul…")

        rev_df = df.copy()
        if rev_status_filter != "Semua" and "analyst_status" in rev_df.columns:
            rev_df = rev_df[rev_df["analyst_status"].fillna("pending") == rev_status_filter]
        if rev_src_filter != "Semua":
            rev_df = rev_df[rev_df["source"] == rev_src_filter]
        if rev_query.strip():
            rev_df = rev_df[rev_df["title"].str.contains(rev_query.strip(), case=False, na=False)]

        if rev_df.empty:
            st.info("Tidak ada artikel yang cocok dengan filter.")
        else:
            page_size = 25
            total_rev = len(rev_df)
            total_pages = max(1, (total_rev + page_size - 1) // page_size)
            pg_col1, pg_col2 = st.columns([1, 3])
            with pg_col1:
                page_num = st.number_input(
                    f"Halaman (dari {total_pages})", min_value=1, max_value=total_pages, value=1, step=1
                )
            with pg_col2:
                st.caption(f"Menampilkan {total_rev} artikel (maks {page_size} per halaman).")

            start_idx = (int(page_num) - 1) * page_size
            page_df = rev_df.iloc[start_idx:start_idx + page_size]
            selected_title = st.selectbox("Pilih artikel untuk ditinjau", page_df["title"].tolist())
            row = page_df[page_df["title"] == selected_title].iloc[0]

            meta_col, link_col = st.columns([3, 1])
            with meta_col:
                st.write(f"**Sumber:** {row.get('source', '')} | **Tanggal:** {row.get('date', '')}")
                st.write(
                    f"**Prediksi Model:** `{row.get('kbli_code', '?')}` — {row.get('kbli_name', '')} "
                    f"(Sekunder: `{row.get('kbli_secondary', '') or '-'}`)"
                )
                st.write(
                    f"**Sentimen Model:** `{row.get('sentiment', 'Netral')}` "
                    f"(skor: {float(row.get('sentiment_score', 0.0) or 0.0):+.2f})"
                )
            with link_col:
                if row.get("url"):
                    st.link_button("Buka Berita Asli", row["url"], width="stretch")

            if row.get("body"):
                st.caption(row["body"])

            c_stat, c_code, c_sent, c_note = st.columns([1, 1, 1, 2])
            with c_stat:
                status_val = st.selectbox(
                    "Keputusan Analis",
                    ["approved", "corrected", "irrelevant", "pending"],
                    index=0,
                )
            with c_code:
                default_idx = all_codes.index(row["kbli_code"]) if row.get("kbli_code") in all_codes else 0
                corr_code = st.selectbox("Kode KBLI / Tema (jika koreksi)", all_codes, index=default_idx)
            with c_sent:
                sent_opts = ["Positif", "Netral", "Negatif"]
                cur_sent = row.get("analyst_sentiment") or row.get("sentiment") or "Netral"
                sent_idx = sent_opts.index(cur_sent) if cur_sent in sent_opts else 1
                corr_sent = st.selectbox("Sentimen Analis", sent_opts, index=sent_idx)
            with c_note:
                note_val = st.text_input("Catatan analis", value=str(row.get("analyst_note", "") or ""))

            if st.button("Simpan Verifikasi Analis", type="primary"):
                save_analyst_review(
                    url=row["url"],
                    status=status_val,
                    analyst_code=corr_code if status_val == "corrected" else row.get("kbli_code", ""),
                    analyst_sentiment=corr_sent,
                    analyst_note=note_val,
                )
                st.session_state.df = load_articles_df(limit=1000)
                st.success("Verifikasi analis tersimpan ke database.")
                st.rerun()

        st.divider()
        st.subheader("Metrik Kualitas Klasifikasi")
        summary_m, per_class_df, cm_df = compute_classification_metrics(df)
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Artikel Ditinjau", summary_m["n_reviewed"])
        m2.metric("Akurasi", f"{summary_m['accuracy']:.1%}")
        m3.metric("Macro-F1", f"{summary_m['macro_f1']:.3f}")
        m4.metric("Tidak Relevan", summary_m["n_irrelevant"])

        if not per_class_df.empty:
            st.dataframe(per_class_df, width="stretch", hide_index=True)
            with st.expander("Confusion Matrix (Aktual vs Prediksi)"):
                st.dataframe(cm_df, width="stretch")
        else:
            st.caption("Tinjau minimal 1 artikel di atas untuk menghitung akurasi, F1, dan confusion matrix.")

    with tab_intel:
        st.subheader("Fenomena Ekonomi & Klaster Peristiwa")

        f1, f2, f3, f4 = st.columns(4)
        with f1:
            kbli_opts = sorted(df["kbli_code"].dropna().unique().tolist())
            sel_kbli = st.multiselect("Filter Sektor / Tema", kbli_opts)
        with f2:
            dir_opts = sorted(df["phenomenon_direction"].dropna().unique().tolist()) if "phenomenon_direction" in df.columns else []
            sel_dir = st.multiselect("Filter Arah Fenomena", dir_opts)
        with f3:
            loc_opts = sorted(df["geo_location"].dropna().unique().tolist()) if "geo_location" in df.columns else []
            sel_loc = st.multiselect("Filter Lokasi", loc_opts)
        with f4:
            phen_q = st.text_input("Cari fenomena / judul", placeholder="Kata kunci…")

        intel_df = df.copy()
        if sel_kbli:
            intel_df = intel_df[intel_df["kbli_code"].isin(sel_kbli)]
        if sel_dir and "phenomenon_direction" in intel_df.columns:
            intel_df = intel_df[intel_df["phenomenon_direction"].isin(sel_dir)]
        if sel_loc and "geo_location" in intel_df.columns:
            intel_df = intel_df[intel_df["geo_location"].isin(sel_loc)]
        if phen_q.strip():
            mask = intel_df["title"].str.contains(phen_q.strip(), case=False, na=False)
            if "phenomenon" in intel_df.columns:
                mask = mask | intel_df["phenomenon"].str.contains(phen_q.strip(), case=False, na=False)
            intel_df = intel_df[mask]

        st.caption(f"Menampilkan {len(intel_df)} dari {len(df)} artikel.")
        intel_cols = [c for c in [
            "cluster_id", "cluster_size", "title", "kbli_code", "kbli_secondary",
            "phenomenon", "phenomenon_direction", "geo_location", "sentiment", "source", "date"
        ] if c in intel_df.columns]
        st.dataframe(intel_df[intel_cols], width="stretch", hide_index=True)

        st.divider()
        st.subheader("Perbandingan dengan Indikator Resmi BPS Kabupaten Berau")
        st.dataframe(BPS_BERAU_INDICATORS, width="stretch", hide_index=True)
        uploaded_bps = st.file_uploader("Unggah data indikator BPS tambahan (CSV)", type=["csv"])
        if uploaded_bps is not None:
            bps_custom = pd.read_csv(uploaded_bps)
            st.dataframe(bps_custom, width="stretch", hide_index=True)

        st.divider()
        st.subheader("Briefing Mingguan Otomatis")
        briefing_md = generate_weekly_briefing(intel_df if not intel_df.empty else df)
        st.markdown(briefing_md)
        st.download_button(
            "Unduh Briefing (Markdown)",
            briefing_md.encode("utf-8"),
            "briefing_festa_berau.md",
            "text/markdown",
        )

    with tab_data:
        show_cols = [c for c in [
            "title", "kbli_code", "kbli_name", "kbli_secondary", "kbli_confidence",
            "sentiment", "sentiment_score", "geo_location", "cluster_id",
            "portal_category", "date", "source", "url"
        ] if c in df.columns]
        st.dataframe(
            df[show_cols], width="stretch", hide_index=True,
            column_config={"url": st.column_config.LinkColumn("url")})

        col1, col2 = st.columns(2)
        with col1:
            st.download_button(
                "Download CSV", df.to_csv(index=False).encode("utf-8"),
                "festa_berau_kbli.csv", "text/csv", width="stretch")
        with col2:
            st.download_button(
                "Download JSON", df.to_json(orient="records", indent=2, force_ascii=False),
                "festa_berau_kbli.json", "application/json", width="stretch")

        st.divider()
        st.subheader("Kesehatan Sumber Berita (Source Health)")
        health_df = load_health_df(limit=50)
        if not health_df.empty:
            st.dataframe(health_df, width="stretch", hide_index=True)
        else:
            st.caption("Belum ada catatan health check scraper.")

with st.expander("Cara Penggunaan"):
    st.markdown("""
1. Pilih rentang tanggal dan sumber berita (hingga 6 portal: Berau Terkini, Benuanta, Detik, Prokal, Kaltim Post, Antara Kaltim).
2. Pilih **mesin analisis**: *Local (offline)* atau *Gemini (zero-shot)* dengan API key Anda sendiri.
3. Pilih tingkat klasifikasi: *Kategori (A-V)*, *Golongan Pokok (2 digit, 87 Golongan)*, *Tematik (Kemiskinan dan Tenaga Kerja)*, atau *Semua*.
4. Klik **Scrape & Analisis**. Hasil otomatis disimpan ke database lokal (`SQLite`), diklasterkan per peristiwa, dan dipetakan ke lokasi Kabupaten Berau.
5. Gunakan tab **Verifikasi Analis & Kualitas** untuk menyetujui/mengoreksi prediksi dan memantau akurasi serta Macro-F1.
6. Gunakan tab **Fenomena Ekonomi & BPS** untuk memfilter fenomena, membandingkan sinyal berita dengan indikator resmi BPS, dan mengunduh briefing mingguan.
""")

st.caption("Copyright (c) 2024–2026 BPS Kabupaten Berau")
