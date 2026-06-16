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
from typing import Any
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

    The slug is truncated to avoid exceeding filesystem limits (target: safe for
    most filesystems with ≤255 byte names).
    """
    parsed = urlparse(url)
    domain = (
        re.sub(r"^(www\.)+", "", parsed.hostname)
        if parsed.hostname
        else "unknown-domain"
    )
    path = parsed.path.strip("/") or "home"
    query = parsed.query

    raw = f"{domain}_{path}"
    if query:
        raw += f"_{query}"

    raw = raw.lower()
    raw = re.sub(r"[^a-z0-9._-]+", "_", raw).strip("_")

    # Truncate slug so timestamp + dot + extension still fit comfortably
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    max_slug_len = 200 - len(timestamp) - len(extension) - 2  # _ and . separators
    if len(raw) > max_slug_len:
        raw = raw[:max_slug_len].rstrip("_-.")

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


def extract_text(page: Any) -> str:
    """Extract clean readable text from a Scrapling page object."""
    lines = page.css("body ::text").getall()
    if not lines:
        lines = page.css("body::text").getall()
    return clean_text("\n".join(lines))


def extract_html(page: Any) -> str:
    """Extract full rendered HTML from a Scrapling page object."""
    html = page.css("html").get()
    if html:
        return html.strip()
    # Fallback: raw bytes content
    content = getattr(page, "content", None)
    if content is not None:
        return content.decode("utf-8") if isinstance(content, bytes) else str(content)
    return ""


def _save_text(
    output_dir: Path,
    url: str,
    final_url: str,
    status: int | None,
    title: str,
    text: str,
) -> None:
    """Save extracted text to a .txt file."""
    path = output_dir / safe_filename(url, "txt")
    try:
        path.write_text(
            f"URL: {url}\nFINAL_URL: {final_url}\nSTATUS: {status}\nTITLE: {title}\n\n{text}",
            encoding="utf-8",
        )
        print(f"  Saved: {path}")
    except OSError as exc:
        print(f"  ERROR writing {path}: {exc}", file=sys.stderr)


def _save_markdown(
    output_dir: Path,
    url: str,
    final_url: str,
    status: int | None,
    title: str,
    text: str,
    metadata: dict[str, Any],
    elapsed: float,
) -> None:
    """Save content as Markdown with metadata header."""
    path = output_dir / safe_filename(url, "md")
    md = [
        f"# {title or url}",
        "",
        "| Key | Value |",
        "|-----|-------|",
        f"| Source URL | {url} |",
        f"| Final URL | {final_url} |",
        f"| Status | {status} |",
        f"| Scraped at | {metadata['scraped_at']} |",
        f"| Elapsed | {elapsed:.1f}s |",
        "",
        "## Content",
        "",
        text,
    ]
    try:
        path.write_text("\n".join(md), encoding="utf-8")
        print(f"  Saved: {path}")
    except OSError as exc:
        print(f"  ERROR writing {path}: {exc}", file=sys.stderr)


def _save_html(output_dir: Path, url: str, html: str) -> None:
    """Save full rendered HTML."""
    path = output_dir / safe_filename(url, "html")
    try:
        path.write_text(html, encoding="utf-8")
        print(f"  Saved: {path}")
    except OSError as exc:
        print(f"  ERROR writing {path}: {exc}", file=sys.stderr)


def _save_json(output_dir: Path, url: str, text: str, metadata: dict[str, Any]) -> None:
    """Save structured data as JSON."""
    path = output_dir / safe_filename(url, "json")
    payload: dict = {**metadata, "text": text}
    try:
        path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"  Saved: {path}")
    except OSError as exc:
        print(f"  ERROR writing {path}: {exc}", file=sys.stderr)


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

    scraped_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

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
    if page is None:
        elapsed = time.time() - started
        print(
            f"\nFAILED after {elapsed:.1f}s: fetch returned None — request may have been blocked.",
            file=sys.stderr,
        )
        return 1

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

    # Warn on non-success status codes
    if status is not None and status >= 400:
        print(
            f"  WARNING: HTTP {status} — page may be blocked or unavailable.",
            file=sys.stderr,
        )

    # ---- Metadata ----
    metadata = {
        "source_url": TARGET_URL,
        "final_url": final_url,
        "status": status,
        "title": title,
        "scraped_at": scraped_at,
        "elapsed_seconds": round(elapsed, 2),
        "content_length": len(text_content),
    }

    # ---- Save TXT ----
    if SAVE_TXT:
        _save_text(output_dir, TARGET_URL, final_url, status, title, text_content)

    # ---- Save MD ----
    if SAVE_MD:
        _save_markdown(output_dir, TARGET_URL, final_url, status, title,
                       text_content, metadata, elapsed)

    # ---- Save HTML ----
    if SAVE_HTML:
        _save_html(output_dir, TARGET_URL, html_content)

    # ---- Save JSON ----
    if SAVE_JSON:
        _save_json(output_dir, TARGET_URL, text_content, metadata)

    print("\nDone.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
