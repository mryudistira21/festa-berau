"""KABITA-style dashboard: news volume per KBLI sector, trend, and sentiment."""
import pandas as pd
import streamlit as st

from .config import SENTIMENT_LABELS
from .kbli import category_names

_SENTIMENT_ORDER = SENTIMENT_LABELS  # Positif, Netral, Negatif


def category_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Count articles per KBLI category, labelled, sorted descending."""
    names = category_names()
    counts = (df["kbli_code"].fillna("?").value_counts().rename_axis("code")
              .reset_index(name="jumlah"))
    counts["kategori"] = counts["code"].map(lambda c: names.get(c, "Tidak terklasifikasi"))
    counts["label"] = counts["code"] + " — " + counts["kategori"]
    return counts


def render(df: pd.DataFrame) -> None:
    """Render the dashboard section into the current Streamlit page."""
    if df is None or df.empty or "kbli_code" not in df.columns:
        return

    total = len(df)
    classified = int((df["kbli_code"] != "?").sum())
    try:
        avg_conf = float(df.loc[df["kbli_code"] != "?", "kbli_confidence"].mean())
    except Exception:
        avg_conf = 0.0

    pct = (classified / total) if total else 0
    st.caption(f"**{total}** berita terkumpul dalam rentang ini — "
               f"**{classified}** terkait sektor KBLI ({pct:.0%}), "
               f"{total - classified} tidak terklasifikasi.")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Berita dalam rentang", total)
    c2.metric("Terkait KBLI", classified, delta=f"{pct:.0%}", delta_color="off")
    c3.metric("Rata-rata confidence", f"{avg_conf:.0%}" if classified else "—")
    c4.metric("Sektor KBLI aktif", df.loc[df['kbli_code'] != '?', 'kbli_code'].nunique())

    # Sentiment overview
    if "sentiment" in df.columns:
        counts = df["sentiment"].value_counts()
        s1, s2, s3 = st.columns(3)
        s1.metric("😊 Positif", int(counts.get("Positif", 0)))
        s2.metric("😐 Netral", int(counts.get("Netral", 0)))
        s3.metric("☹️ Negatif", int(counts.get("Negatif", 0)))

    summary = category_summary(df)
    st.subheader("Jumlah berita per sektor KBLI")
    st.bar_chart(summary.set_index("label")["jumlah"], horizontal=True)

    # Trend over time (monthly) for the top sectors
    dates = pd.to_datetime(df.get("date"), errors="coerce", utc=True)
    if dates.notna().any():
        trend = df.assign(_month=dates.dt.tz_localize(None).dt.to_period("M").astype(str))
        trend = trend[trend["kbli_code"] != "?"]
        top_codes = summary[summary["code"] != "?"]["code"].head(5).tolist()
        trend = trend[trend["kbli_code"].isin(top_codes)]
        if not trend.empty:
            pivot = (trend.groupby(["_month", "kbli_code"]).size()
                     .unstack(fill_value=0).sort_index())
            st.subheader("Tren bulanan (5 sektor teratas)")
            st.line_chart(pivot)

    # Sentiment by sector
    if "sentiment" in df.columns:
        with st.expander("Sentimen per sektor"):
            pivot = (df[df["kbli_code"] != "?"]
                     .pivot_table(index="kbli_code", columns="sentiment",
                                  aggfunc="size", fill_value=0))
            for col in _SENTIMENT_ORDER:
                if col not in pivot.columns:
                    pivot[col] = 0
            st.bar_chart(pivot[_SENTIMENT_ORDER])

    with st.expander("Rincian jumlah per sektor"):
        st.dataframe(summary[["code", "kategori", "jumlah"]],
                     use_container_width=True, hide_index=True)
