"""Central configuration: news sources, defaults, request settings."""

# News sources the user can choose from. Keep keys stable — they are stored in
# the scraped data and referenced by the scraper registry.
NEWS_SOURCES = [
    "Berau Terkini",
    "Benuanta",
    "Detik",
    "Prokal",
    "Kaltim Post",
    "Antara Kaltim",
]
DEFAULT_SOURCES = ["Berau Terkini", "Kaltim Post"]

# Default scrape window (days back from today) — keeps the first run fast.
DEFAULT_LOOKBACK_DAYS = 14

# Timezone for Kabupaten Berau (WITA, UTC+8)
TIMEZONE = "Asia/Makassar"

# HTTP
REQUEST_TIMEOUT = 12        # seconds per request
REQUEST_RETRIES = 3
REQUEST_DELAY = 1.5         # seconds between retries
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7",
}

# Scraper safety limits
MAX_PAGES = 10             # cap pages per paginated source (per-source overrides exist)

# Classification
CLASSIFIER_BACKENDS = ["Local (offline)", "Gemini (zero-shot)"]
DEFAULT_BACKEND = "Local (offline)"
GEMINI_DEFAULT_MODEL = "gemini-2.5-flash"
GEMINI_BATCH_SIZE = 20     # titles per Gemini request (cost/latency control)

# Columns added to each article dict after analysis
KBLI_COLUMNS = [
    "kbli_code", "kbli_name", "kbli_confidence", "kbli_level",
    "kbli_method", "kbli_secondary",
]
SENTIMENT_COLUMNS = ["sentiment", "sentiment_score"]
SENTIMENT_LABELS = ["Positif", "Netral", "Negatif"]
