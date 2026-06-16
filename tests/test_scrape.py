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
