"""Scraper registry and unified entry point."""
from . import benuanta, berau_terkini, detik, prokal

# Map source name -> callable(start_date, end_date) -> list[article dict]
REGISTRY = {
    berau_terkini.SOURCE: berau_terkini.scrape,
    benuanta.SOURCE: benuanta.scrape,
    detik.SOURCE: detik.scrape,
    prokal.SOURCE: prokal.scrape,
}


def scrape_news(start_date, end_date, selected_sources, progress=None):
    """Run the selected scrapers and return a combined list of article dicts.

    `progress(source, count)` is an optional callback after each source.
    """
    all_articles = []
    for source in selected_sources:
        scraper = REGISTRY.get(source)
        if not scraper:
            continue
        try:
            found = scraper(start_date, end_date)
        except Exception as exc:  # one broken source shouldn't kill the run
            found = []
            if progress:
                progress(f"{source} (error: {exc})", 0)
            continue
        all_articles.extend(found)
        if progress:
            progress(source, len(found))
    return all_articles
