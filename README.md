# Stealth Web Scraper

A single-file web scraper that bypasses Cloudflare Turnstile and other bot detectors using [Scrapling](https://github.com/D4Vinci/Scrapling)'s `StealthySession`.

## Quick Start

```bash
# 1. Create conda environment (one-time)
conda create -n scrapling python=3.11 -y
conda activate scrapling
pip install scrapling[all]
scrapling install

# 2. Scrape
nano scrape.py          # Change TARGET_URL at the top
python scrape.py        # Results in output/
```

## Configuration

Edit the config block at the top of `scrape.py`:

```python
TARGET_URL = "https://example.com"     # <-- CHANGE THIS
HEADLESS = True                         # True = invisible browser
NETWORK_IDLE = True                     # Wait for all network requests
WAIT_MS = 3000                          # Extra wait after load (ms)
TIMEOUT_MS = 60000                      # Max request time (ms)
DISABLE_RESOURCES = False               # Block images/fonts for speed
OUTPUT_DIR = "./output"                 # Output directory

SAVE_TXT = True
SAVE_MD = True
SAVE_HTML = True
SAVE_JSON = True
```

## Output

All four formats saved to `output/`:

| Format | Content |
|--------|---------|
| `.txt` | Clean extracted text |
| `.md` | Markdown with metadata header |
| `.html` | Full rendered page source |
| `.json` | Structured data with metadata |

## Features

- Bypasses Cloudflare Turnstile/Interstitial automatically
- Real Chromium browser with fingerprint randomization
- Headless mode with evasion patches
- JavaScript-rendered content support
- All four output formats from a single fetch

## Debugging

If a page blocks you, set `HEADLESS = False` to see the browser window:

```bash
nano scrape.py  # HEADLESS = False
python scrape.py
```

## Requirements

- Python 3.11+
- Conda (or venv)
- [Scrapling](https://github.com/D4Vinci/Scrapling) ≥ 0.4.9
