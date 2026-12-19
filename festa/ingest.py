"""Scheduled/CLI ingestion job: scrape -> enrich -> classify -> cluster -> intelligence -> SQLite."""
import argparse
from datetime import date, timedelta

from .classify import classify_articles, get_classifier
from .clustering import cluster_articles
from .config import NEWS_SOURCES
from .enrich import enrich_bodies
from .intelligence import enrich_intelligence
from .scrapers import scrape_news_with_health
from .storage import save_articles, save_health_records


def run_ingestion(days: int = 7, sources=None, fetch_body: bool = True, db_path=None):
    end_d = date.today()
    start_d = end_d - timedelta(days=days)
    selected = sources or NEWS_SOURCES

    articles, health = scrape_news_with_health(start_d, end_d, selected)
    save_health_records(health, db_path=db_path)

    if not articles:
        return 0, health

    if fetch_body:
        enrich_bodies(articles)

    classifier = get_classifier("local")
    classify_articles(articles, classifier)
    cluster_articles(articles)
    enrich_intelligence(articles)
    saved = save_articles(articles, db_path=db_path)
    return saved, health


def main():
    parser = argparse.ArgumentParser(description="Festa Berau scheduled news ingestion")
    parser.add_argument("--days", type=int, default=7, help="Lookback days")
    parser.add_argument("--no-body", action="store_true", help="Skip lead paragraph fetch")
    args = parser.parse_args()

    saved, health = run_ingestion(days=args.days, fetch_body=not args.no_body)
    print(f"Saved {saved} articles.")
    for h in health:
        print(f"  - {h['source']}: {h['status']} ({h['count']} items, {h['latency_sec']}s) {h['error']}")


if __name__ == "__main__":
    main()
