"""KABITA-style dashboard: news volume per KBLI sector, over time and by source."""
import pandas as pd
import streamlit as st

from .kbli import category_names


def category_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Count articles per KBLI category, labelled, sorted descending."""
    names = category_names()
    counts = (df["kbli_code"].fillna("?").value_counts().rename_axis("code")
              .reset_index(name="jumlah"))
    counts["kategori"] = counts["code"].map(lambda c: names.get(c, "Tidak terklasifikasi"))
    counts["label"] = counts["code"] + " — " + counts["kategori"]
    return counts


def _parse_dates(df: pd.DataFrame) -> pd.Series:
    return pd.to_datetime(df.get("date"), errors="coerce", dayfirst=False)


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

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total berita", total)
    c2.metric("Terklasifikasi", classified)
    c3.metric("Rata-rata confidence", f"{avg_conf:.0%}" if classified else "—")
    c4.metric("Sektor KBLI aktif", df.loc[df['kbli_code'] != '?', 'kbli_code'].nunique())

    summary = category_summary(df)

    st.subheader("Jumlah berita per sektor KBLI")
    chart_df = summary.set_index("label")["jumlah"]
    st.bar_chart(chart_df, horizontal=True)

    # Trend over time (monthly) for the top sectors
    dates = _parse_dates(df)
    if dates.notna().any():
        trend = df.assign(_month=dates.dt.to_period("M").astype(str))
        trend = trend[trend["kbli_code"] != "?"]
        top_codes = summary[summary["code"] != "?"]["code"].head(5).tolist()
        trend = trend[trend["kbli_code"].isin(top_codes)]
        if not trend.empty:
            pivot = (trend.groupby(["_month", "kbli_code"]).size()
                     .unstack(fill_value=0).sort_index())
            st.subheader("Tren bulanan (5 sektor teratas)")
            st.line_chart(pivot)

    with st.expander("Rincian jumlah per sektor"):
        st.dataframe(summary[["code", "kategori", "jumlah"]],
                     use_container_width=True, hide_index=True)
