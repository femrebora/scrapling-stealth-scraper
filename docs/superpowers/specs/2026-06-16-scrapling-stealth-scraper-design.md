# Design Spec: Single-File Stealth Web Scraper with Scrapling

**Date:** 2026-06-16
**Status:** Approved

## Overview

A single standalone Python script (`scrape.py`) that uses Scrapling's `StealthySession` to fetch websites behind Cloudflare and other bot detectors. The user edits the URL at the top of the script and runs it with `conda activate scrapling && python scrape.py`. All four output formats (txt, md, html, json) are saved to an `output/` directory.

## Architecture

```
scrape.py                    # The only file the user touches
├── Config block (lines 1-15)    # TARGET_URL, toggles — edit this
├── Output helpers               # Filename generation, text cleaning, format writers
├── Scraper core                 # StealthySession fetch + extraction
└── main()                       # Entry point, error handling, result reporting
```

Single linear flow. No classes needed — just functions.

## Config Block

All user-editable settings at the very top of `scrape.py`:

```python
TARGET_URL = "https://example.com"     # <-- CHANGE THIS
HEADLESS = True                         # True = invisible, False = show browser
NETWORK_IDLE = True                     # Wait for all network requests to settle
WAIT_MS = 3000                          # Extra wait after page load (ms)
TIMEOUT_MS = 60000                      # Max time for the whole request (ms)
DISABLE_RESOURCES = False               # Block images/fonts for speed
OUTPUT_DIR = "./output"                 # Where scraped files are saved

SAVE_TXT = True
SAVE_MD = True
SAVE_HTML = True
SAVE_JSON = True
```

## Anti-Bot Engine

Uses `scrapling.fetchers.StealthySession` with:

| Setting | Purpose |
|---------|---------|
| `solve_cloudflare=True` | Auto-solves Cloudflare Turnstile & Interstitial |
| Real Chromium browser | Full JS execution + browser fingerprint |
| Headless evasion | Patches `navigator.webdriver`, WebGL, other leaky APIs |
| `google_search=False` | Direct navigation, no Google redirect |
| `wait` + `wait_until` | Ensures JS content has rendered before extraction |
| `disable_resources` | Optional — blocks images/fonts/media for faster loads |
| `timeout` | Prevents hung pages from blocking forever |

## Output Formats

All formats produced from a single page fetch. Auto-generated filenames:

**Pattern:** `{domain}_{path}_{timestamp}.{ext}`

- **`.txt`** — Clean readable text. Whitespace normalized, consecutive duplicate lines removed.
- **`.md`** — Markdown with title as H1, metadata table, then clean text content.
- **`.html`** — Full rendered page source after JavaScript execution.
- **`.json`** — Structured object: `{source_url, final_url, status, title, scraped_at, elapsed_seconds, content_length, text}`.

All saved to `OUTPUT_DIR/` (created if missing).

## Error Handling

- Timeout → message to stderr, exit code 1
- Blocked/detected → message to stderr suggesting `HEADLESS=False` for debugging, exit code 1
- Network failure → message to stderr, exit code 1
- Missing URL → message to stderr, exit code 1

All errors include the failing URL and a human-readable reason.

## Dependencies

- Python 3.11+ (conda environment: `scrapling`)
- `scrapling[all]` (installed from local `Scrapling/` source)
- Chromium browser (installed once via `scrapling install`)

## Setup (one-time)

```bash
conda create -n scrapling python=3.11 -y
conda activate scrapling
pip install /media/emrebora/data/OMIM/Scrapling/[all]
scrapling install --force
```

## Daily Usage

```bash
conda activate scrapling
nano scrape.py          # change TARGET_URL
python scrape.py
# Results in output/
```

## Design Decisions

1. **Browser-first, not HTTP-first** — Sites with bot detectors require JS execution. Trying HTTP first wastes time and may flag the IP.
2. **Single file, not multi-file project** — User explicitly wants "edit URL at top of script and run." No config files, no urls.txt.
3. **All four formats by default** — User said "can you do all of them." Togglable per format.
4. **StealthySession over DynamicSession** — DynamicSession is general browser automation; StealthySession adds fingerprint spoofing and Cloudflare solving.
5. **No CLI arguments** — The URL is edited in-script for simplicity. Config lives at the top, not in argparse.
