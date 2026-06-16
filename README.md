# Stealth Web Scraper

A single-file Python script that fetches JavaScript-rendered websites and bypasses
Cloudflare Turnstile, Cloudflare Interstitial, and other bot-detection systems. Uses
[Scrapling](https://github.com/D4Vinci/Scrapling)'s `StealthySession` — a real Chromium
browser with fingerprint randomization.

## Requirements

| Dependency | Version | Why |
|------------|---------|-----|
| Python | ≥ 3.11 | Required by Scrapling |
| Conda or venv | — | Isolated environment |
| Scrapling | ≥ 0.4.9 | Stealth browser engine |
| Chromium | (auto-installed) | Real browser for JS rendering |

System dependencies for Chromium (Ubuntu/Debian):
```bash
sudo apt install -y libnss3 libnspr4 libatk-bridge2.0-0 libdrm2 libxkbcommon0 \
  libxcomposite1 libxdamage1 libxfixes3 libxrandr2 libgbm1 libpango-1.0-0 \
  libcairo2 libasound2t64
```

## Quick Start

### One-time setup

```bash
# 1. Create and activate environment
conda create -n scrapling python=3.11 -y
conda activate scrapling

# 2. Install Scrapling and browser
pip install scrapling[all]
scrapling install --force

# 3. Verify installation
python -c "from scrapling.fetchers import StealthySession; print('Ready')"
```

### Every use

```bash
conda activate scrapling
nano scrape.py          # Change TARGET_URL at the top
python scrape.py        # Output saved to output/
```

**Example session:**
```
$ python scrape.py
Scraping: https://quotes.toscrape.com/js/
  Status: 200
  Final URL: https://quotes.toscrape.com/js/
  Title: Quotes to Scrape
  Elapsed: 4.2s

  Saved: output/quotes.toscrape.com_js_20260616_143022.txt
  Saved: output/quotes.toscrape.com_js_20260616_143022.md
  Saved: output/quotes.toscrape.com_js_20260616_143022.html
  Saved: output/quotes.toscrape.com_js_20260616_143022.json

Done.
```

## Configuration

Edit the config block at the top of `scrape.py` — no CLI arguments, no config files:

```python
# ── Change this before each run ────────────────────────────────
TARGET_URL = "https://example.com"     # <-- CHANGE THIS

# ── Browser behavior ───────────────────────────────────────────
HEADLESS = True                         # True = invisible, False = show browser
NETWORK_IDLE = True                     # Wait for all network requests to settle
WAIT_MS = 3000                          # Extra wait after page load (ms)
TIMEOUT_MS = 60000                      # Max total request time (ms)
DISABLE_RESOURCES = False               # Block images/fonts for speed

# ── Output ─────────────────────────────────────────────────────
OUTPUT_DIR = "./output"                 # Where files are saved

# ── Output formats (set to False to skip) ──────────────────────
SAVE_TXT = True
SAVE_MD = True
SAVE_HTML = True
SAVE_JSON = True
```

### Common tweaks

| Scenario | Setting |
|----------|---------|
| Site blocking the headless browser | `HEADLESS = False` |
| Page loads forever (infinite spinners) | `NETWORK_IDLE = False` |
| Site is slow to render | Increase `WAIT_MS` to 5000–10000 |
| Large page, slow connection | Increase `TIMEOUT_MS` to 120000 |
| Want only structured data | Set all `SAVE_*` to `False` except `SAVE_JSON` |
| Faster scraping (may break rendering) | `DISABLE_RESOURCES = True` |

## Output Formats

All four formats are produced from a single page fetch. Files are named
`{domain}_{path}_{YYYYMMDD}_{HHMMSS}.{ext}` and saved to `OUTPUT_DIR/`.

| Format | File | Contains |
|--------|------|----------|
| **TXT** | `…txt` | Clean readable text. Whitespace normalized, consecutive duplicate lines removed. Header with URL, status, and title. |
| **MD** | `…md` | Markdown with title as H1, metadata table, then clean text content. |
| **HTML** | `…html` | Full rendered page source after JavaScript execution. |
| **JSON** | `…json` | Structured object: `source_url`, `final_url`, `status`, `title`, `scraped_at`, `elapsed_seconds`, `content_length`, `text`. |

## Testing

Unit tests cover the helper functions (filename generation, text cleaning):

```bash
conda activate scrapling
python -m pytest tests/test_scrape.py -v
```

Expected output: **11 passed**.

### Manual integration test

To verify the scraper works end-to-end against a Cloudflare-protected page:

```bash
# Edit TARGET_URL in scrape.py to: https://nopecha.com/demo/cloudflare
python scrape.py

# Verify the output contains real page content, not a Cloudflare challenge page
grep -i "protected\|nopecha\|cloudflare" output/nopecha.com_demo_cloudflare_*.txt
```

If you see real page content (not "Just a moment…"), Cloudflare bypass is working.

## Troubleshooting

| Error | Likely cause | Fix |
|-------|-------------|-----|
| `ModuleNotFoundError: No module named 'scrapling'` | Environment not activated or Scrapling not installed | `conda activate scrapling && pip install scrapling[all]` |
| `ERROR: Set TARGET_URL at the top` | Still using placeholder URL | Edit `scrape.py`, change `TARGET_URL` |
| `Chromium: executable not found` | Browser not installed | `scrapling install --force` |
| Page times out | Site is slow or blocked | Increase `TIMEOUT_MS`, try `HEADLESS = False` |
| Output is empty or missing content | JS didn't render in time | Increase `WAIT_MS`, disable `NETWORK_IDLE` |
| `ConnectionError` / DNS failure | Network issue or URL typo | Check the URL in a browser first |
| `OSError` writing output | Disk full or permissions | Check `OUTPUT_DIR` is writable |

### Debugging with visible browser

When a page blocks the headless browser, set `HEADLESS = False` to watch what
happens:

```bash
sed -i 's/HEADLESS = True/HEADLESS = False/' scrape.py
python scrape.py
# A Chromium window opens — watch for CAPTCHAs, redirects, or errors
```

## How It Works

```
scrape.py
├── Config block        ← You edit TARGET_URL and settings here
├── safe_filename()     ← Sanitizes URL into a safe filename
├── clean_text()        ← Normalizes whitespace, removes duplicate lines
├── extract_text()      ← CSS selector → clean readable text
├── extract_html()      ← CSS selector → full rendered HTML
├── _save_*() helpers   ← One writer per output format
└── main()              ← Orchestrates: validate → fetch → extract → save
```

1. **Validate** — checks `TARGET_URL` is set and Scrapling is installed
2. **Fetch** — `StealthySession` launches a real Chromium browser, navigates to the URL, waits for JS to render, and returns the page
3. **Extract** — CSS selectors pull text and HTML from the rendered DOM
4. **Save** — each enabled format writes to `OUTPUT_DIR/`

### Anti-bot detection bypass

`StealthySession` avoids detection through:

- **Real Chromium browser** — passes browser fingerprint checks
- **`solve_cloudflare=True`** — automatically solves Turnstile and Interstitial challenges
- **Headless evasion patches** — hides `navigator.webdriver`, fakes WebGL vendor, patches other leaky APIs
- **Fingerprint randomization** — varies browser properties across sessions

## File Structure

```
scrapling-stealth-scraper/
├── scrape.py                            # The scraper (edit & run this)
├── setup_scrapling_dynamic_project.sh   # Alternative: creates a multi-URL batch scraper
├── tests/
│   └── test_scrape.py                   # Unit tests for helper functions
└── output/                              # Created on first run; holds scraped files
```

## Important

Respect website terms of service, `robots.txt`, rate limits, copyright, and privacy
regulations. This tool is for legitimate data collection where you have permission.
Do not use for unauthorized scraping, credential testing, or denial-of-service.
