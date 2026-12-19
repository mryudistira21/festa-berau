"""Shared scraper helpers: HTTP fetch, WITA date normalization, Indonesian date translation."""
import re
import time
from datetime import date, datetime, timedelta
from typing import Optional, Tuple
from zoneinfo import ZoneInfo

import pandas as pd
import requests

from ..config import HEADERS, REQUEST_DELAY, REQUEST_RETRIES, REQUEST_TIMEOUT, TIMEZONE

WITA = ZoneInfo(TIMEZONE)
WIB = ZoneInfo("Asia/Jakarta")
WIT = ZoneInfo("Asia/Jayapura")

_DAY = {
    "Senin": "Monday", "Selasa": "Tuesday", "Rabu": "Wednesday",
    "Kamis": "Thursday", "Jumat": "Friday", "Sabtu": "Saturday", "Minggu": "Sunday",
}
_MONTH = {
    "Januari": "January", "Februari": "February", "Maret": "March", "April": "April",
    "Mei": "May", "Juni": "June", "Juli": "July", "Agustus": "August",
    "September": "September", "Oktober": "October", "November": "November",
    "Desember": "December",
    "Jan": "Jan", "Feb": "Feb", "Mar": "Mar", "Apr": "Apr",
    "Jun": "Jun", "Jul": "Jul", "Agu": "Aug", "Ags": "Aug",
    "Sep": "Sep", "Okt": "Oct", "Nov": "Nov", "Des": "Dec",
}
_REL_RE = re.compile(r"(\d+)\s*(detik|menit|jam|hari|minggu)\s+lalu", re.I)


def fetch_page_status(url: str, retries: int = REQUEST_RETRIES,
                      delay: float = REQUEST_DELAY) -> Tuple[Optional[requests.Response], str]:
    """GET a URL with retries. Returns (Response, '') or (None, error_reason)."""
    last_err = "unknown error"
    for attempt in range(max(1, retries)):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
            if resp.status_code in (403, 429):
                last_err = f"HTTP {resp.status_code} (blocked/rate-limited)"
            elif resp.status_code >= 400:
                last_err = f"HTTP {resp.status_code}"
            resp.raise_for_status()
            return resp, ""
        except requests.exceptions.Timeout:
            last_err = "timeout"
        except requests.exceptions.ConnectionError:
            last_err = "connection error"
        except requests.exceptions.RequestException as exc:
            if last_err == "unknown error":
                last_err = str(exc)
        if attempt + 1 < retries:
            time.sleep(delay)
    return None, last_err


def fetch_page(url: str, retries: int = REQUEST_RETRIES, delay: float = REQUEST_DELAY):
    """GET a URL with retries. Returns a Response or None."""
    resp, _ = fetch_page_status(url, retries=retries, delay=delay)
    return resp


def get_date_range(start_date, end_date):
    """List of 'YYYY/MM/DD' strings between two dates (inclusive)."""
    return pd.date_range(start=start_date, end=end_date).strftime("%Y/%m/%d").tolist()


def translate_date(raw_date: str) -> str:
    """Translate Indonesian day/month names to English for parsing."""
    for indo, eng in _DAY.items():
        raw_date = re.sub(rf"\b{indo}\b", eng, raw_date, flags=re.I)
    for indo, eng in _MONTH.items():
        raw_date = re.sub(rf"\b{indo}\b", eng, raw_date, flags=re.I)
    return raw_date


def normalize_to_wita(raw, now: Optional[datetime] = None) -> Optional[datetime]:
    """Parse a date/timestamp string into a naive datetime in Asia/Makassar (WITA).

    Handles ISO timestamps (with offsets), WIB/WITA/WIT suffixes, Indonesian month
    names, and relative strings ('23 jam lalu'). Returns None if unparseable.
    """
    if raw is None or (isinstance(raw, float) and pd.isna(raw)):
        return None
    if isinstance(raw, datetime):
        dt = raw
        if dt.tzinfo is not None:
            return dt.astimezone(WITA).replace(tzinfo=None)
        return dt

    text = str(raw).strip()
    if not text:
        return None

    ref_now = now or datetime.now(WITA).replace(tzinfo=None)
    low = text.lower()
    if "baru saja" in low or "barusan" in low:
        return ref_now
    if "kemarin" in low:
        return ref_now - timedelta(days=1)
    m_rel = _REL_RE.search(low)
    if m_rel:
        val = int(m_rel.group(1))
        unit = m_rel.group(2).lower()
        if unit == "detik":
            return ref_now - timedelta(seconds=val)
        if unit == "menit":
            return ref_now - timedelta(minutes=val)
        if unit == "jam":
            return ref_now - timedelta(hours=val)
        if unit == "hari":
            return ref_now - timedelta(days=val)
        if unit == "minggu":
            return ref_now - timedelta(weeks=val)

    src_tz = None
    if re.search(r"\bWIB\b", text, re.I):
        src_tz = WIB
        text = re.sub(r"\bWIB\b", "", text, flags=re.I)
    elif re.search(r"\bWITA\b", text, re.I):
        src_tz = WITA
        text = re.sub(r"\bWITA\b", "", text, flags=re.I)
    elif re.search(r"\bWIT\b", text, re.I):
        src_tz = WIT
        text = re.sub(r"\bWIT\b", "", text, flags=re.I)

    cleaned = translate_date(text.replace("|", " ").strip())
    # Strip leading weekday if present (e.g. "Tuesday, 24 Nov 2026 19:52")
    cleaned = re.sub(r"^[A-Za-z]+,\s*", "", cleaned)

    iso_like = bool(re.match(r"^\d{4}-\d{2}-\d{2}", cleaned))
    ts = pd.to_datetime(cleaned, errors="coerce", dayfirst=not iso_like)
    if pd.isna(ts):
        ts = pd.to_datetime(cleaned, errors="coerce")
    if pd.isna(ts):
        return None

    dt = ts.to_pydatetime()
    if dt.tzinfo is not None:
        return dt.astimezone(WITA).replace(tzinfo=None)
    if src_tz is not None:
        return dt.replace(tzinfo=src_tz).astimezone(WITA).replace(tzinfo=None)
    return dt


def day_bounds(start_date: date, end_date: date):
    """Datetime bounds spanning the full first and last day in WITA."""
    return (datetime.combine(start_date, datetime.min.time()),
            datetime.combine(end_date, datetime.max.time()))
