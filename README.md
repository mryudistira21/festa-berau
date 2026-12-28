# Festa Berau

**Fenomena Statistik Kabupaten Berau** — scrapes Berau-related news from local
and national portals and classifies each article into a **KBLI 2025** economic
sector (kategori A–V), turning news into a big-data input for official
statistics (in the spirit of BPS's *Kanal Big Data* / KABITA).

Live app: https://festa-berau.streamlit.app/

## What's new in v2

- **KBLI 2025 classification** of every scraped article (category level A–V).
- **Sentiment** (Positif / Netral / Negatif) per article — local Indonesian
  lexicon offline, or from Gemini in the same call (no extra cost).
- **Two classifier backends**, selectable in the UI:
  - **Local (offline)** — keyword/rule-based. No model download, runs on
    Streamlit Cloud's free tier. *Default.*
  - **Gemini (zero-shot)** — higher accuracy; uses your own Gemini API key
    (sidebar field, or `st.secrets["GEMINI_API_KEY"]`). Supports the 2-digit
    *golongan pokok* level too.
- **Lead-paragraph fetch** for more accurate classification than titles alone.
- **Dashboard** — article volume per KBLI sector, monthly trend, and confidence,
  plus the familiar data table with CSV/JSON export.
- Scraper code refactored into a clean, extensible package.

## Project layout

```
streamlit_app.py            # Streamlit UI (entry point)
festa/
  config.py                 # sources, defaults, request + classifier settings
  model.py                  # article schema helpers
  scrapers/                 # one module per source + registry (scrape_news)
    base.py  berau_terkini.py  benuanta.py  detik.py  prokal.py
  enrich.py                 # fetch each article's lead paragraph
  classify/
    base.py                 # BaseClassifier + Classification
    keyword.py              # local offline backend (default)
    embedding.py            # local sentence-transformers backend (optional)
    gemini.py               # Gemini zero-shot backend
  kbli/
    kbli_reference.json     # 22 categories A–V (authoritative, from KBLI 2025 book)
    golongan_pokok.json     # 2-digit divisions (AUTO-EXTRACTED — see note)
  dashboard.py              # charts
requirements.txt            # core deps (public deploy)
requirements-local.txt      # + sentence-transformers for the local embedding backend
```

## Running

```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
```

Optional local embedding backend (better offline accuracy, needs a GPU ideally):

```bash
pip install -r requirements-local.txt
```

Then enable it in code via `get_classifier("embedding")` (left off the public UI
on purpose — too heavy for Streamlit Cloud's free tier).

## Festa for Windows (full results)

Some portals (Berau Terkini, Prokal) block cloud data centres, so the public
Streamlit Cloud app only gets part of the news. The Windows versions run Festa on
the user's own PC, so scraping goes through their own connection and returns full
results. Download both from the
[latest Release](https://github.com/mryudistira21/festa-berau/releases/latest):

| Option | What users do | Notes |
|---|---|---|
| `FestaBerau-Windows.zip` | Extract → run `FestaBerau.exe` | Opens in its own window; no install, no Python needed; ~100+ MB |
| `Jalankan-Festa.bat` | Double-click | Tiny; first run downloads Python + packages (needs internet); always runs the latest `main` |

Both are **portable**: the database and log live in a `data\` folder next to
`FestaBerau.exe`, and the `.bat` keeps everything (Python, code, data) in a
`FestaBerau\` folder next to itself. Deleting the folder uninstalls everything.
If that folder is read-only (e.g. under Program Files), they fall back to
`%LOCALAPPDATA%\FestaBerau`. To update the `.exe`, extract the new zip over the old
folder (the zip has no `data\` folder, so the database is kept).
Windows SmartScreen warns about unsigned apps: **More info → Run anyway**.

**Publishing a new version:** push a tag and GitHub Actions builds the `.exe`,
smoke-tests it on Windows, and creates the Release with both files:

```bash
git tag v2.1.0
git push origin v2.1.0
```

Files: `desktop/festa_desktop.py` (launcher), `desktop/FestaBerau.spec`
(PyInstaller), `launcher/Jalankan-Festa.bat`, `.github/workflows/desktop.yml`.
Local build: `pip install -r desktop/requirements-desktop.txt && pyinstaller desktop/FestaBerau.spec`.

## Classifier backends

| Backend | Deps | Levels | Notes |
|---|---|---|---|
| `local` (keyword) | none extra | kategori | Default. Transparent, instant, tune keywords in `kbli_reference.json`. |
| `embedding` | sentence-transformers | kategori, golongan pokok | Local semantic match; run on your own machine. |
| `gemini` | google-generativeai + API key | kategori, golongan pokok | Best accuracy; batched to control cost. |

## KBLI data

- `kbli_reference.json` — the **22 categories (A–V)** of KBLI 2025 (ISIC Rev. 5),
  with official names, a short scope, and curated Indonesian keywords. Verified
  against the BPS KBLI 2025 book (Katalog 1302017).
- `golongan_pokok.json` — the **2-digit** list is **auto-extracted from the book
  and `needs_verification: true`** (~68 of ~88 divisions, possible OCR noise).
  **Verify and complete it before relying on 2-digit results.** Category-level
  classification does not depend on this file.

## Scraper strategy (Dec 2026)

Portals change; the scrapers now prefer stable data sources over CSS classes:

- **Berau Terkini** — redesigned (still WordPress). Scrapes the server-rendered
  `/indeks/?hal=N` index: `article.bt-news-card-row` cards (title, ISO
  `time[datetime]`, `bt-cat-pill` category, `bt-news-card-excerpt` lead). Pages
  newest-first and stops at the start date.
- **Benuanta** — server-rendered WordPress; HTML scraping still works.
- **Prokal** — Laravel + Inertia.js SSR; the article list is parsed from the
  `<script data-page type="application/json">` JSON at `props.news.data`
  (see `festa/scrapers/_inertia.py`). URLs are `/{category}/{article_id}/{slug}`.
- **Detik** — HTML search results.

Berau Terkini and Prokal already return a lead excerpt, so the extra
lead-paragraph fetch only runs for articles that lack one.

> **Note:** some portals block datacenter IPs. If a source returns 0 from
> Streamlit Cloud but works when you run Festa locally, that's IP blocking, not a
> selector bug — route through a proxy or run locally.

## Notes

- If a site changes again, update the matching module in `festa/scrapers/`.
- Keyword tuning: edit the `keywords` array of a category in
  `kbli_reference.json` — no code change needed.
