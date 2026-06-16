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

try:
    from scrapling.fetchers import StealthySession
except ImportError:  # pragma: no cover — scrapling not installed in dev
    StealthySession = None  # type: ignore[assignment]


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
    domain = parsed.hostname.replace("www.", "") if parsed.hostname else "unknown-domain"
    path = parsed.path.strip("/") or "home"
    query = parsed.query

    raw = f"{domain}_{path}"
    if query:
        raw += f"_{query}"

    raw = raw.lower()
    raw = re.sub(r"[^a-z0-9._-]+", "_", raw).strip("_")
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    return f"{raw}_{timestamp}.{extension}"


def clean_text(raw: str) -> str:
    """Clean extracted text: normalize whitespace, remove consecutive duplicates."""
    if raw is None:
        return ""
    lines: list[str] = []
    prev = ""

    for line in raw.splitlines():
        line = re.sub(r"\s+", " ", line).strip()
        if not line or line == prev:
            continue
        lines.append(line)
        prev = line

    return "\n".join(lines)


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


# ============================================================
# Main
# ============================================================

def main() -> int:
    """Scrape TARGET_URL and save output in all enabled formats."""
    # Validate environment
    if StealthySession is None:
        print(
            "ERROR: scrapling is not installed. Run: pip install scrapling[all]",
            file=sys.stderr,
        )
        return 1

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
