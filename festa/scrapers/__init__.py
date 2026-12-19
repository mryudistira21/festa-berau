"""Scraper registry, unified entry point, and source health tracking."""
import time
from typing import Dict, List, Tuple

from . import antara_kaltim, benuanta, berau_terkini, detik, kaltim_post, prokal

# Map source name -> callable(start_date, end_date) -> list[article dict]
REGISTRY = {
    berau_terkini.SOURCE: berau_terkini.scrape,
    benuanta.SOURCE: benuanta.scrape,
    detik.SOURCE: detik.scrape,
    prokal.SOURCE: prokal.scrape,
    kaltim_post.SOURCE: kaltim_post.scrape,
    antara_kaltim.SOURCE: antara_kaltim.scrape,
}


def scrape_news_with_health(
    start_date, end_date, selected_sources, progress=None
) -> Tuple[List[dict], List[Dict]]:
    """Run selected scrapers and return (articles, health_records)."""
    all_articles: List[dict] = []
    health: List[Dict] = []

    for source in selected_sources:
        scraper = REGISTRY.get(source)
        if not scraper:
            health.append({
                "source": source, "status": "unknown_source",
                "count": 0, "latency_sec": 0.0, "error": "Scraper tidak terdaftar",
            })
            continue
        t0 = time.perf_counter()
        try:
            found = scraper(start_date, end_date)
            dt = round(time.perf_counter() - t0, 2)
            status = "ok" if found else "empty"
            health.append({
                "source": source, "status": status,
                "count": len(found), "latency_sec": dt, "error": "",
            })
            all_articles.extend(found)
            if progress:
                progress(source, len(found))
        except Exception as exc:
            dt = round(time.perf_counter() - t0, 2)
            health.append({
                "source": source, "status": "error",
                "count": 0, "latency_sec": dt, "error": str(exc),
            })
            if progress:
                progress(f"{source} (error: {exc})", 0)

    return all_articles, health


def scrape_news(start_date, end_date, selected_sources, progress=None):
    """Run the selected scrapers and return a combined list of article dicts."""
    articles, _ = scrape_news_with_health(
        start_date, end_date, selected_sources, progress=progress
    )
    return articles
