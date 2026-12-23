"""Persistent SQLite storage for scraped articles, analyst reviews, and source health."""
import os
import sqlite3
from datetime import datetime
from typing import Dict, List, Optional
from zoneinfo import ZoneInfo

import pandas as pd

from .config import TIMEZONE

_DEFAULT_DB = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data",
    "festa_berau.db",
)

ARTICLE_COLUMNS = [
    "url", "title", "portal_category", "date", "source", "body",
    "kbli_code", "kbli_name", "kbli_confidence", "kbli_level", "kbli_method",
    "kbli_secondary", "classification_error",
    "sentiment", "sentiment_score",
    "cluster_id", "cluster_size",
    "geo_location", "geo_lat", "geo_lon",
    "phenomenon", "phenomenon_direction", "phenomenon_activity", "phenomenon_entity",
    "analyst_status", "analyst_code", "analyst_secondary", "analyst_sentiment",
    "analyst_note", "reviewed_at",
    "updated_at",
]


def _now_wita() -> str:
    return datetime.now(ZoneInfo(TIMEZONE)).strftime("%Y-%m-%d %H:%M:%S")


def get_db_path(db_path: Optional[str] = None) -> str:
    path = db_path or os.environ.get("FESTA_DB_PATH") or _DEFAULT_DB
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return path


def _connect(db_path: Optional[str] = None) -> sqlite3.Connection:
    conn = sqlite3.connect(get_db_path(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Optional[str] = None) -> None:
    with _connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS articles (
                url TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                portal_category TEXT DEFAULT '',
                date TEXT DEFAULT '',
                source TEXT DEFAULT '',
                body TEXT DEFAULT '',
                kbli_code TEXT DEFAULT '?',
                kbli_name TEXT DEFAULT '',
                kbli_confidence REAL DEFAULT 0.0,
                kbli_level TEXT DEFAULT 'kategori',
                kbli_method TEXT DEFAULT '',
                kbli_secondary TEXT DEFAULT '',
                classification_error TEXT DEFAULT '',
                sentiment TEXT DEFAULT 'Netral',
                sentiment_score REAL DEFAULT 0.0,
                cluster_id TEXT DEFAULT '',
                cluster_size INTEGER DEFAULT 1,
                geo_location TEXT DEFAULT '',
                geo_lat REAL,
                geo_lon REAL,
                phenomenon TEXT DEFAULT '',
                phenomenon_direction TEXT DEFAULT '',
                phenomenon_activity TEXT DEFAULT '',
                phenomenon_entity TEXT DEFAULT '',
                analyst_status TEXT DEFAULT 'pending',
                analyst_code TEXT DEFAULT '',
                analyst_secondary TEXT DEFAULT '',
                analyst_sentiment TEXT DEFAULT '',
                analyst_note TEXT DEFAULT '',
                reviewed_at TEXT DEFAULT '',
                updated_at TEXT DEFAULT ''
            )
        """)
        # Migrate existing DBs that predate analyst_sentiment
        cols = {r[1] for r in conn.execute("PRAGMA table_info(articles)").fetchall()}
        if "analyst_sentiment" not in cols:
            conn.execute("ALTER TABLE articles ADD COLUMN analyst_sentiment TEXT DEFAULT ''")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS scrape_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_at TEXT NOT NULL,
                source TEXT NOT NULL,
                status TEXT NOT NULL,
                count INTEGER DEFAULT 0,
                latency_sec REAL DEFAULT 0.0,
                error TEXT DEFAULT ''
            )
        """)


def save_articles(articles: List[Dict], db_path: Optional[str] = None) -> int:
    """Upsert articles while preserving existing analyst_status/corrections."""
    if not articles:
        return 0
    init_db(db_path)
    now = _now_wita()
    saved = 0
    with _connect(db_path) as conn:
        for art in articles:
            url = (art.get("url") or "").strip()
            if not url:
                continue
            conn.execute("""
                INSERT INTO articles (
                    url, title, portal_category, date, source, body,
                    kbli_code, kbli_name, kbli_confidence, kbli_level, kbli_method,
                    kbli_secondary, classification_error,
                    sentiment, sentiment_score,
                    cluster_id, cluster_size,
                    geo_location, geo_lat, geo_lon,
                    phenomenon, phenomenon_direction, phenomenon_activity, phenomenon_entity,
                    updated_at
                ) VALUES (
                    ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?,
                    ?, ?,
                    ?, ?,
                    ?, ?,
                    ?, ?, ?,
                    ?, ?, ?, ?,
                    ?
                )
                ON CONFLICT(url) DO UPDATE SET
                    title = excluded.title,
                    portal_category = excluded.portal_category,
                    date = excluded.date,
                    source = excluded.source,
                    body = CASE WHEN excluded.body != '' THEN excluded.body ELSE articles.body END,
                    kbli_code = excluded.kbli_code,
                    kbli_name = excluded.kbli_name,
                    kbli_confidence = excluded.kbli_confidence,
                    kbli_level = excluded.kbli_level,
                    kbli_method = excluded.kbli_method,
                    kbli_secondary = excluded.kbli_secondary,
                    classification_error = excluded.classification_error,
                    sentiment = excluded.sentiment,
                    sentiment_score = excluded.sentiment_score,
                    cluster_id = excluded.cluster_id,
                    cluster_size = excluded.cluster_size,
                    geo_location = excluded.geo_location,
                    geo_lat = excluded.geo_lat,
                    geo_lon = excluded.geo_lon,
                    phenomenon = excluded.phenomenon,
                    phenomenon_direction = excluded.phenomenon_direction,
                    phenomenon_activity = excluded.phenomenon_activity,
                    phenomenon_entity = excluded.phenomenon_entity,
                    updated_at = excluded.updated_at
            """, (
                url,
                art.get("title", ""),
                art.get("portal_category", ""),
                art.get("date", ""),
                art.get("source", ""),
                art.get("body", ""),
                art.get("kbli_code", "?"),
                art.get("kbli_name", ""),
                float(art.get("kbli_confidence", 0.0) or 0.0),
                art.get("kbli_level", "kategori"),
                art.get("kbli_method", ""),
                art.get("kbli_secondary", ""),
                art.get("classification_error", ""),
                art.get("sentiment", "Netral"),
                float(art.get("sentiment_score", 0.0) or 0.0),
                art.get("cluster_id", ""),
                int(art.get("cluster_size", 1) or 1),
                art.get("geo_location", ""),
                art.get("geo_lat"),
                art.get("geo_lon"),
                art.get("phenomenon", ""),
                art.get("phenomenon_direction", ""),
                art.get("phenomenon_activity", ""),
                art.get("phenomenon_entity", ""),
                now,
            ))
            saved += 1
    return saved


def save_health_records(health: List[Dict], db_path: Optional[str] = None) -> None:
    if not health:
        return
    init_db(db_path)
    now = _now_wita()
    with _connect(db_path) as conn:
        for h in health:
            conn.execute("""
                INSERT INTO scrape_runs (run_at, source, status, count, latency_sec, error)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                now,
                h.get("source", ""),
                h.get("status", "unknown"),
                int(h.get("count", 0) or 0),
                float(h.get("latency_sec", 0.0) or 0.0),
                h.get("error", ""),
            ))


def filter_articles_df(df: pd.DataFrame, start_date=None, end_date=None,
                       sources: Optional[List[str]] = None) -> pd.DataFrame:
    """Filter an articles DataFrame by WITA date range and selected sources."""
    if df is None or df.empty:
        return df
    out = df.copy()
    if sources and "source" in out.columns:
        out = out[out["source"].isin(sources)]
    if (start_date is not None or end_date is not None) and "date" in out.columns:
        parsed = pd.to_datetime(out["date"], errors="coerce", format="mixed")
        if getattr(parsed.dt, "tz", None) is not None:
            parsed = parsed.dt.tz_convert(TIMEZONE).dt.tz_localize(None)
        days = parsed.dt.date
        if start_date is not None:
            out = out[days >= start_date]
            days = days.loc[out.index]
        if end_date is not None:
            out = out[days <= end_date]
    return out


def load_articles_df(db_path: Optional[str] = None, limit: int = 2000) -> pd.DataFrame:
    init_db(db_path)
    with _connect(db_path) as conn:
        df = pd.read_sql_query(
            "SELECT * FROM articles ORDER BY date DESC, updated_at DESC LIMIT ?",
            conn,
            params=(limit,),
        )
    return df


def load_health_df(db_path: Optional[str] = None, limit: int = 100) -> pd.DataFrame:
    init_db(db_path)
    with _connect(db_path) as conn:
        return pd.read_sql_query(
            "SELECT run_at, source, status, count, latency_sec, error "
            "FROM scrape_runs ORDER BY id DESC LIMIT ?",
            conn,
            params=(limit,),
        )


def save_analyst_review(url: str, status: str, analyst_code: str = "",
                        analyst_secondary: str = "", analyst_sentiment: str = "",
                        analyst_note: str = "",
                        db_path: Optional[str] = None) -> None:
    init_db(db_path)
    now = _now_wita()
    with _connect(db_path) as conn:
        conn.execute("""
            UPDATE articles
            SET analyst_status = ?,
                analyst_code = ?,
                analyst_secondary = ?,
                analyst_sentiment = ?,
                analyst_note = ?,
                reviewed_at = ?
            WHERE url = ?
        """, (status, analyst_code, analyst_secondary, analyst_sentiment, analyst_note, now, url))
