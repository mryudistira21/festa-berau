"""Shared scraper helpers: HTTP fetch, date range, Indonesian date translation."""
import time
from datetime import date, datetime

import pandas as pd
import requests

from ..config import HEADERS, REQUEST_DELAY, REQUEST_RETRIES, REQUEST_TIMEOUT

_DAY = {
    "Senin": "Monday", "Selasa": "Tuesday", "Rabu": "Wednesday",
    "Kamis": "Thursday", "Jumat": "Friday", "Sabtu": "Saturday", "Minggu": "Sunday",
}
_MONTH = {
    "Januari": "January", "Februari": "February", "Maret": "March", "April": "April",
    "Mei": "May", "Juni": "June", "Juli": "July", "Agustus": "August",
    "September": "September", "Oktober": "October", "November": "November",
    "Desember": "December",
}


def fetch_page(url, retries=REQUEST_RETRIES, delay=REQUEST_DELAY):
    """GET a URL with retries. Returns a Response or None."""
    for _ in range(retries):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
            return resp
        except requests.exceptions.RequestException:
            time.sleep(delay)
    return None


def get_date_range(start_date, end_date):
    """List of 'YYYY/MM/DD' strings between two dates (inclusive)."""
    return pd.date_range(start=start_date, end=end_date).strftime("%Y/%m/%d").tolist()


def translate_date(raw_date: str) -> str:
    """Translate Indonesian day/month names to English for parsing."""
    for indo, eng in _DAY.items():
        raw_date = raw_date.replace(indo, eng)
    for indo, eng in _MONTH.items():
        raw_date = raw_date.replace(indo, eng)
    return raw_date


def day_bounds(start_date: date, end_date: date):
    """Datetime bounds spanning the full first and last day."""
    return (datetime.combine(start_date, datetime.min.time()),
            datetime.combine(end_date, datetime.max.time()))
