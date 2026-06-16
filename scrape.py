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
