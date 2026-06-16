# Scrapling Stealth Scraper Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A single standalone Python script (`scrape.py`) that uses Scrapling's `StealthySession` to fetch any website behind Cloudflare/bot detectors. User edits `TARGET_URL` at the top and runs `conda activate scrapling && python scrape.py`. Saves all four formats (txt, md, html, json) to `output/`.

**Architecture:** Single file (~180 lines). Config block at the top (lines 1-20), then helper functions, then `main()`. Uses `StealthySession` context manager with `solve_cloudflare=True`. No classes, no external config files, no CLI argument parsing.

**Tech Stack:** Python 3.11, Scrapling (local clone at `/media/emrebora/data/OMIM/Scrapling/`), Playwright Chromium, conda

---

### Task 1: Create conda environment and install Scrapling

**Files:**
- Create: None (environment setup)

- [ ] **Step 1: Create conda environment**

```bash
conda create -n scrapling python=3.11 -y
```

Expected: Environment created at `/home/emrebora/anaconda3/envs/scrapling`

- [ ] **Step 2: Activate and install Scrapling from local clone**

```bash
conda activate scrapling
pip install "/media/emrebora/data/OMIM/Scrapling/[all]"
```

Expected: Scrapling and all dependencies installed (playwright, hrequests, etc.)

- [ ] **Step 3: Install browser binaries**

```bash
conda activate scrapling
scrapling install --force
```

Expected: Chromium browser downloaded (~150 MB, one-time). Output ends with "Installation complete" or similar.

- [ ] **Step 4: Verify installation**

```bash
conda activate scrapling
python -c "from scrapling.fetchers import StealthyFetcher, StealthySession; print('OK')"
```

Expected: Prints `OK` with no errors.

---

### Task 2: Write helper functions with unit tests

**Files:**
- Create: `scrape.py`

- [ ] **Step 1: Write the failing tests for safe_filename and clean_text**

```bash
mkdir -p /media/emrebora/data/OMIM/tests
```

Create `/media/emrebora/data/OMIM/tests/test_scrape.py`:

```python
"""Unit tests for scrape.py helper functions."""
import re
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

import pytest

# Ensure we can import the helpers from scrape.py
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def test_safe_filename_basic():
    """Filename from a simple URL."""
    from scrape import safe_filename

    result = safe_filename("https://example.com/page", "txt")
    assert result.startswith("example.com_page_")
    assert result.endswith(".txt")
    # Timestamp in the middle: example.com_page_YYYYMMDD_HHMMSS.txt
    parts = result.split("_")
    assert len(parts) >= 4  # domain + path + date + time.ext


def test_safe_filename_no_path():
    """Filename when URL has no path — uses 'home'."""
    from scrape import safe_filename

    result = safe_filename("https://example.com", "md")
    assert "example.com_home_" in result
    assert result.endswith(".md")


def test_safe_filename_special_chars():
    """Special characters in URL are sanitized."""
    from scrape import safe_filename

    result = safe_filename("https://example.com/path/with spaces&special=chars", "html")
    assert " " not in result
    assert "&" not in result
    assert result.endswith(".html")


def test_clean_text_basic():
    """Normalize whitespace and remove duplicate consecutive lines."""
    from scrape import clean_text

    raw = "Hello   world\n\n\nHello   world\nGoodbye"
    result = clean_text(raw)
    # First "Hello world" kept, second (identical) removed
    assert result == "Hello world\nGoodbye"


def test_clean_text_empty():
    """Empty input returns empty string."""
    from scrape import clean_text

    assert clean_text("") == ""
    assert clean_text("\n\n\n") == ""


def test_clean_text_all_unique():
    """All unique lines are preserved."""
    from scrape import clean_text

    raw = "line one\nline two\nline three"
    result = clean_text(raw)
    assert result == "line one\nline two\nline three"
```

- [ ] **Step 2: Run tests — verify they FAIL**

```bash
conda activate scrapling
cd /media/emrebora/data/OMIM && python -m pytest tests/test_scrape.py -v
```

Expected: All 6 tests FAIL with `ModuleNotFoundError: No module named 'scrape'`

- [ ] **Step 3: Write the helper functions**

Create `/media/emrebora/data/OMIM/scrape.py`:

```python
#!/usr/bin/env python3
"""
Stealth web scraper using Scrapling's StealthySession.
Bypasses Cloudflare and other bot detectors.

Usage:
    conda activate scrapling
    nano scrape.py          # Change TARGET_URL at top
    python scrape.py
    # Results in output/
"""

from __future__ import annotations

import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from scrapling.fetchers import StealthySession


# ============================================================
# CONFIG — Edit these before running
# ============================================================

TARGET_URL = "https://example.com"     # <-- CHANGE THIS
HEADLESS = True                         # True = invisible browser
NETWORK_IDLE = True                     # Wait for all network requests to settle
WAIT_MS = 3000                          # Extra wait after page load (ms)
TIMEOUT_MS = 60000                      # Max request time (ms)
DISABLE_RESOURCES = False               # Block images/fonts for speed
OUTPUT_DIR = "./output"                 # Output directory

# Output formats — set to False to skip any
SAVE_TXT = True
SAVE_MD = True
SAVE_HTML = True
SAVE_JSON = True


# ============================================================
# Helpers
# ============================================================

def safe_filename(url: str, extension: str) -> str:
    """Generate a safe filename from a URL.

    Example: 'https://example.com/foo/bar' -> 'example.com_foo_bar_20260616_143022.txt'
    """
    parsed = urlparse(url)
    domain = parsed.netloc.replace("www.", "") or "unknown-domain"
    path = parsed.path.strip("/") or "home"
    query = parsed.query

    raw = f"{domain}_{path}"
    if query:
        raw += f"_{query}"

    raw = raw.lower()
    raw = re.sub(r"[^a-z0-9._-]+", "_", raw).strip("_")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"{raw}_{timestamp}.{extension}"


def clean_text(raw: str) -> str:
    """Clean extracted text: normalize whitespace, remove consecutive duplicates."""
    lines: list[str] = []
    prev = ""

    for line in raw.splitlines():
        line = re.sub(r"\s+", " ", line).strip()
        if not line or line == prev:
            continue
        lines.append(line)
        prev = line

    return "\n".join(lines)
```

- [ ] **Step 4: Run tests — verify they PASS**

```bash
conda activate scrapling
cd /media/emrebora/data/OMIM && python -m pytest tests/test_scrape.py -v
```

Expected: All 6 tests PASS.

- [ ] **Step 5: Commit**

```bash
cd /media/emrebora/data/OMIM
git add scrape.py tests/test_scrape.py
git commit -m "feat: add helper functions safe_filename and clean_text with tests"
```

---

### Task 3: Write extraction functions

**Files:**
- Modify: `scrape.py` (append after helpers)

- [ ] **Step 1: Append extraction functions to scrape.py**

Append after the `clean_text` function in `scrape.py`:

```python
def extract_text(page) -> str:
    """Extract clean readable text from a Scrapling page object."""
    lines = page.css("body ::text").getall()
    if not lines:
        lines = page.css("body::text").getall()
    return clean_text("\n".join(lines))


def extract_html(page) -> str:
    """Extract full rendered HTML from a Scrapling page object."""
    html = page.css("html").get()
    if html:
        return html.strip()
    # Fallback: use raw content
    try:
        return getattr(page, "content", str(page))
    except Exception:
        return str(page)
```

- [ ] **Step 2: Verify syntax**

```bash
conda activate scrapling
cd /media/emrebora/data/OMIM && python -c "import ast; ast.parse(open('scrape.py').read()); print('Syntax OK')"
```

Expected: `Syntax OK`

- [ ] **Step 3: Commit**

```bash
cd /media/emrebora/data/OMIM
git add scrape.py
git commit -m "feat: add extract_text and extract_html functions"
```

---

### Task 4: Write main() entry point

**Files:**
- Modify: `scrape.py` (append after extraction functions)

- [ ] **Step 1: Append main() to scrape.py**

Append after the `extract_html` function in `scrape.py`:

```python
# ============================================================
# Main
# ============================================================

def main() -> int:
    """Scrape TARGET_URL and save output in all enabled formats."""
    # Validate URL
    if not TARGET_URL or TARGET_URL == "https://example.com":
        print("ERROR: Set TARGET_URL at the top of the script.", file=sys.stderr)
        return 1

    output_dir = Path(OUTPUT_DIR)
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"Scraping: {TARGET_URL}")
    started = time.time()

    # ---- Fetch ----
    try:
        with StealthySession(
            headless=HEADLESS,
            solve_cloudflare=True,
        ) as session:
            page = session.fetch(
                TARGET_URL,
                google_search=False,
                wait=WAIT_MS,
                network_idle=NETWORK_IDLE,
                timeout=TIMEOUT_MS,
                disable_resources=DISABLE_RESOURCES,
            )
    except Exception as exc:
        elapsed = time.time() - started
        print(f"\nFAILED after {elapsed:.1f}s: {exc}", file=sys.stderr)
        if HEADLESS:
            print(
                "Tip: Set HEADLESS=False to see what's happening in the browser.",
                file=sys.stderr,
            )
        return 1

    # ---- Extract ----
    elapsed = time.time() - started
    status = getattr(page, "status", None)
    final_url = getattr(page, "url", TARGET_URL)
    title = (page.css("title::text").get() or "").strip()
    text_content = extract_text(page)
    html_content = extract_html(page)

    print(f"  Status: {status}")
    print(f"  Final URL: {final_url}")
    print(f"  Title: {title or '(none)'}")
    print(f"  Elapsed: {elapsed:.1f}s")
    print()

    # ---- Metadata ----
    metadata = {
        "source_url": TARGET_URL,
        "final_url": final_url,
        "status": status,
        "title": title,
        "scraped_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "elapsed_seconds": round(elapsed, 2),
        "content_length": len(text_content),
    }

    # ---- Save TXT ----
    if SAVE_TXT:
        path = output_dir / safe_filename(TARGET_URL, "txt")
        path.write_text(
            f"URL: {TARGET_URL}\nFINAL_URL: {final_url}\nSTATUS: {status}\nTITLE: {title}\n\n{text_content}",
            encoding="utf-8",
        )
        print(f"  Saved: {path}")

    # ---- Save MD ----
    if SAVE_MD:
        path = output_dir / safe_filename(TARGET_URL, "md")
        md = [
            f"# {title or TARGET_URL}",
            "",
            "| Key | Value |",
            "|-----|-------|",
            f"| Source URL | {TARGET_URL} |",
            f"| Final URL | {final_url} |",
            f"| Status | {status} |",
            f"| Scraped at | {metadata['scraped_at']} |",
            f"| Elapsed | {elapsed:.1f}s |",
            "",
            "## Content",
            "",
            text_content,
        ]
        path.write_text("\n".join(md), encoding="utf-8")
        print(f"  Saved: {path}")

    # ---- Save HTML ----
    if SAVE_HTML:
        path = output_dir / safe_filename(TARGET_URL, "html")
        path.write_text(html_content, encoding="utf-8")
        print(f"  Saved: {path}")

    # ---- Save JSON ----
    if SAVE_JSON:
        path = output_dir / safe_filename(TARGET_URL, "json")
        payload: dict = {**metadata, "text": text_content}
        path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"  Saved: {path}")

    print("\nDone.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 2: Verify syntax and imports**

```bash
conda activate scrapling
cd /media/emrebora/data/OMIM && python -c "import ast; ast.parse(open('scrape.py').read()); print('Syntax OK')"
```

Expected: `Syntax OK`

- [ ] **Step 3: Commit**

```bash
cd /media/emrebora/data/OMIM
git add scrape.py
git commit -m "feat: add main() entry point with all output formats"
```

---

### Task 5: Integration test — safe URL (no bot protection)

**Files:**
- Modify: `scrape.py` (temporarily change TARGET_URL)

- [ ] **Step 1: Test against a simple JavaScript-rendered site**

```bash
conda activate scrapling
cd /media/emrebora/data/OMIM

# Temporarily change TARGET_URL via sed and run
sed -i 's|^TARGET_URL = .*|TARGET_URL = "https://quotes.toscrape.com/js/"|' scrape.py
python scrape.py
```

Expected output:
```
Scraping: https://quotes.toscrape.com/js/
  Status: 200
  ...
  Saved: output/quotes.toscrape.com_js_....txt
  Saved: output/quotes.toscrape.com_js_....md
  Saved: output/quotes.toscrape.com_js_....html
  Saved: output/quotes.toscrape.com_js_....json
Done.
```

- [ ] **Step 2: Verify output files exist and have content**

```bash
ls -la output/quotes.toscrape.com_js_*.txt
ls -la output/quotes.toscrape.com_js_*.json
head -5 output/quotes.toscrape.com_js_*.txt
python -c "import json; d=json.load(open('$(ls output/quotes.toscrape.com_js_*.json | head -1)')); print('Title:', d['title']); print('Status:', d['status']); print('Content length:', d['content_length'])"
```

Expected: Files exist, text file has quote content, JSON has correct metadata.

- [ ] **Step 3: Restore placeholder URL**

```bash
sed -i 's|^TARGET_URL = .*|TARGET_URL = "https://example.com"|' scrape.py
```

- [ ] **Step 4: Commit**

```bash
# (no code changes to commit unless fixes were needed)
```

---

### Task 6: Integration test — Cloudflare-protected URL

**Files:**
- No permanent changes (manual test)

- [ ] **Step 1: Test against a known Cloudflare-protected page**

```bash
conda activate scrapling
cd /media/emrebora/data/OMIM

sed -i 's|^TARGET_URL = .*|TARGET_URL = "https://nopecha.com/demo/cloudflare"|' scrape.py
python scrape.py
```

Expected: Page loads successfully (Cloudflare Turnstile is solved). Status 200. The `#padded_content a` links are visible in the extracted text.

- [ ] **Step 2: Verify Cloudflare was bypassed**

```bash
grep -i "protected\|nopecha\|cloudflare\|turnstile" output/nopecha.com_demo_cloudflare_*.txt || echo "CONTENT FOUND (not a blocked page)"
```

Expected: The output contains real page content, not a Cloudflare challenge page. The file size should be meaningful (not a "Just a moment..." interstitial page).

- [ ] **Step 3: Restore placeholder URL**

```bash
sed -i 's|^TARGET_URL = .*|TARGET_URL = "https://example.com"|' scrape.py
```

- [ ] **Step 4: Run existing unit tests (ensure nothing broke)**

```bash
conda activate scrapling
cd /media/emrebora/data/OMIM && python -m pytest tests/test_scrape.py -v
```

Expected: All 6 tests still PASS.

---

### Task 7: Final verification and cleanup

**Files:**
- No permanent changes

- [ ] **Step 1: Verify complete file structure**

```bash
ls -la /media/emrebora/data/OMIM/scrape.py
ls -la /media/emrebora/data/OMIM/tests/test_scrape.py
wc -l /media/emrebora/data/OMIM/scrape.py
```

Expected: `scrape.py` is ~180 lines. `test_scrape.py` exists.

- [ ] **Step 2: Verify the script shows the config block first**

```bash
head -25 /media/emrebora/data/OMIM/scrape.py
```

Expected: First lines are the shebang, docstring, then the `TARGET_URL` config block.

- [ ] **Step 3: Final commit (if any cleanup was done)**

```bash
cd /media/emrebora/data/OMIM
git add -A
git status
```
