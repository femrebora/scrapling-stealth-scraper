"""Unit tests for scrape.py helper functions."""
import sys
from pathlib import Path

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


# ----------------------------------------------------------------
# Edge-case tests for safe_filename (bug fixes)
# ----------------------------------------------------------------

def test_safe_filename_www_prefix_only():
    """www. is stripped only when it is a prefix, not mid-domain."""
    from scrape import safe_filename

    result = safe_filename("https://www.example.com/page", "txt")
    assert "www.example.com" not in result
    assert "example.com_page_" in result

    # www. in the middle of the domain must be preserved
    result2 = safe_filename("https://mywww.example.com/page", "txt")
    assert "mywww" in result2


def test_safe_filename_double_www_prefix():
    """Multiple www. prefixes (www.www.example.com) are all stripped."""
    from scrape import safe_filename

    result = safe_filename("https://www.www.example.com/page", "txt")
    assert "www." not in result.split("_")[0]


def test_safe_filename_port_stripped():
    """Port numbers are stripped from the domain."""
    from scrape import safe_filename

    result = safe_filename("https://example.com:8080/page", "txt")
    assert ":8080" not in result
    assert "example.com_page_" in result


def test_safe_filename_long_url_truncated():
    """Very long URLs produce filenames that don't exceed safe limits."""
    from scrape import safe_filename

    long_path = "a" * 350
    result = safe_filename(f"https://example.com/{long_path}", "txt")
    # timestamp(17) + dot(1) + ext(3) = 21; 200-21 = 179 max slug
    assert len(result) <= 200, f"Filename too long: {len(result)} chars"


def test_safe_filename_no_scheme():
    """URLs without a scheme produce a usable filename."""
    from scrape import safe_filename

    result = safe_filename("example.com/page", "txt")
    assert result.startswith("unknown-domain_example.com_page_")
    assert result.endswith(".txt")


def test_clean_text_none_input():
    """None input produces empty string."""
    from scrape import clean_text

    assert clean_text(None) == ""
