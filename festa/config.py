"""Central configuration: news sources, defaults, request settings."""

# News sources the user can choose from. Keep keys stable — they are stored in
# the scraped data and referenced by the scraper registry.
NEWS_SOURCES = ["Berau Terkini", "Benuanta", "Detik", "Prokal"]
DEFAULT_SOURCES = ["Berau Terkini"]

# Default scrape window (days back from today) — keeps the first run fast.
DEFAULT_LOOKBACK_DAYS = 30

# HTTP
REQUEST_TIMEOUT = 10        # seconds per request
REQUEST_RETRIES = 3
REQUEST_DELAY = 2           # seconds between retries
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0 Safari/537.36 FestaBerau/2.0"
)
HEADERS = {"User-Agent": USER_AGENT}

# Scraper safety limits
MAX_PAGES = 10             # cap pages per paginated source (per-source overrides exist)

# Classification
CLASSIFIER_BACKENDS = ["Local (offline)", "Gemini (zero-shot)"]
DEFAULT_BACKEND = "Local (offline)"
GEMINI_DEFAULT_MODEL = "gemini-2.0-flash"
GEMINI_BATCH_SIZE = 20     # titles per Gemini request (cost/latency control)

# Columns added to each article dict after analysis
KBLI_COLUMNS = ["kbli_code", "kbli_name", "kbli_confidence", "kbli_level", "kbli_method"]
SENTIMENT_COLUMNS = ["sentiment", "sentiment_score"]
SENTIMENT_LABELS = ["Positif", "Netral", "Negatif"]
