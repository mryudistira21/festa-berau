"""Festa Berau dashboard: KBLI + thematic volume, WITA daily/monthly trends, sentiment, & geo map."""
import pandas as pd
import plotly.express as px
import streamlit as st

from .config import SENTIMENT_LABELS
from .kbli import category_names

_SENTIMENT_ORDER = SENTIMENT_LABELS  # Positif, Netral, Negatif
_SENTIMENT_COLORS = {
    "Positif": "#2563EB",   # Blue
    "Netral": "#9CA3AF",    # Grey
    "Negatif": "#EF4444",   # Red
}


def category_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Count articles per KBLI/thematic category, labelled, sorted descending."""
    names = category_names(include_thematic=True)
    counts = (df["kbli_code"].fillna("?").value_counts().rename_axis("code")
              .reset_index(name="jumlah"))
    counts["kategori"] = counts["code"].map(lambda c: names.get(c, "Tidak terklasifikasi"))
    counts["label"] = counts["code"] + " — " + counts["kategori"]
    return counts


def render(df: pd.DataFrame) -> None:
    """Render the dashboard section into the current Streamlit page."""
    if df is None or df.empty or "kbli_code" not in df.columns:
        st.info("Belum ada data untuk ditampilkan.")
        return

    st.info(
        "Catatan metodologis: Jumlah berita mengukur **intensitas liputan media**, "
        "bukan pengukuran langsung produksi atau pertumbuhan ekonomi resmi BPS.",
        icon="ℹ️",
    )

    total = len(df)
    classified = int((df["kbli_code"] != "?").sum())
    unclassified = total - classified
    n_clusters = int(df["cluster_id"].nunique()) if "cluster_id" in df.columns else total
    try:
        avg_score = float(df.loc[df["kbli_code"] != "?", "kbli_confidence"].mean())
    except Exception:
        avg_score = 0.0

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Total berita", total)
    c2.metric("Klaster peristiwa", n_clusters)
    c3.metric("Terklasifikasi", classified)
    c4.metric(
        "Rata-rata skor klasifikasi",
        f"{avg_score:.0%}" if classified else "—",
        help="Skor heuristik kesesuaian kata kunci/model (bukan probabilitas statistik).",
    )
    c5.metric("Sektor/Tema aktif", df.loc[df["kbli_code"] != "?", "kbli_code"].nunique())

    if "classification_error" in df.columns:
        errs = df[df["classification_error"].fillna("") != ""]
        if not errs.empty:
            st.warning(
                f"{len(errs)} artikel mengalami kendala klasifikasi "
                f"(contoh: `{errs['classification_error'].iloc[0]}`)."
            )

    # Sentiment overview
    if "sentiment" in df.columns:
        counts = df["sentiment"].value_counts()
        s1, s2, s3 = st.columns(3)
        s1.metric("Positif", int(counts.get("Positif", 0)))
        s2.metric("Netral", int(counts.get("Netral", 0)))
        s3.metric("Negatif", int(counts.get("Negatif", 0)))

    summary = category_summary(df)
    classified_summary = summary[summary["code"] != "?"]

    st.subheader("Jumlah berita per sektor KBLI 2025 & kategori tematik")
    if not classified_summary.empty:
        st.bar_chart(classified_summary.set_index("label")["jumlah"], horizontal=True)
    else:
        st.caption("Belum ada berita yang berhasil diklasifikasikan.")

    if unclassified > 0:
        st.info(
            f"Catatan: **{unclassified} berita** belum terklasifikasi "
            f"(`? — Tidak terklasifikasi`) dan tidak ditampilkan pada grafik di atas.",
            icon="📝",
        )

    # Trend over time (Daily and Monthly) in Asia/Makassar (WITA)
    raw_dates = pd.to_datetime(df.get("date"), errors="coerce", format="mixed")
    if raw_dates.notna().any():
        if getattr(raw_dates.dt, "tz", None) is not None:
            wita_dates = raw_dates.dt.tz_convert("Asia/Makassar").dt.tz_localize(None)
        else:
            wita_dates = raw_dates

        st.subheader("Tren Berita (WITA, 5 kategori teratas)")
        freq = st.radio(
            "Granularitas tren",
            ["Harian", "Bulanan"],
            horizontal=True,
            key="trend_granularity",
        )
        period_col = (
            wita_dates.dt.strftime("%Y-%m-%d")
            if freq == "Harian"
            else wita_dates.dt.to_period("M").astype(str)
        )
        trend = df.assign(_period=period_col)
        trend = trend[trend["kbli_code"] != "?"]
        top_codes = classified_summary["code"].head(5).tolist()
        trend = trend[trend["kbli_code"].isin(top_codes)]
        if not trend.empty:
            pivot = (trend.groupby(["_period", "kbli_code"]).size()
                     .unstack(fill_value=0).sort_index())
            st.line_chart(pivot)

    # Geographic phenomenon map
    if "geo_lat" in df.columns and "geo_lon" in df.columns:
        geo_df = df.dropna(subset=["geo_lat", "geo_lon"])
        if not geo_df.empty:
            st.subheader("Peta sebaran liputan ekonomi Kabupaten Berau")
            st.map(geo_df[["geo_lat", "geo_lon"]].rename(
                columns={"geo_lat": "lat", "geo_lon": "lon"}
            ))

    # Sentiment by sector (Red=Negatif, Blue=Positif, Grey=Netral)
    if "sentiment" in df.columns:
        with st.expander("Sentimen per sektor & tema", expanded=True):
            sent_df = df[df["kbli_code"] != "?"]
            if not sent_df.empty:
                grouped = (
                    sent_df.groupby(["kbli_code", "sentiment"])
                    .size()
                    .reset_index(name="jumlah")
                )
                fig = px.bar(
                    grouped,
                    x="kbli_code",
                    y="jumlah",
                    color="sentiment",
                    color_discrete_map=_SENTIMENT_COLORS,
                    category_orders={"sentiment": _SENTIMENT_ORDER},
                    barmode="stack",
                    labels={"kbli_code": "Kode KBLI / Tema", "jumlah": "Jumlah Berita", "sentiment": "Sentimen"},
                )
                st.plotly_chart(fig, width="stretch")

    with st.expander("Rincian jumlah per sektor & tema"):
        st.dataframe(summary[["code", "kategori", "jumlah"]],
                     width="stretch", hide_index=True)
