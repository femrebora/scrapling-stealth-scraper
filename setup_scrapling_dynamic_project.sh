#!/usr/bin/env bash
set -Eeuo pipefail

# ============================================================
# Scrapling Dynamic Scraper Project Setup
# Creates:
#   - a project folder
#   - a conda environment inside the project folder
#   - a dynamic JavaScript-capable Scrapling scraper
#   - urls.txt for website links
#   - output/ for scraped files
#
# Usage:
#   bash setup_scrapling_dynamic_project.sh
#
# Optional custom project folder:
#   bash setup_scrapling_dynamic_project.sh my_scraper_project
#
# After setup:
#   cd scrapling_dynamic_project
#   conda activate ./.conda
#   python scripts/scrape_dynamic.py
# ============================================================

PROJECT_DIR="${1:-scrapling_dynamic_project}"
PYTHON_VERSION="${PYTHON_VERSION:-3.11}"

echo "Creating project folder: ${PROJECT_DIR}"

mkdir -p "${PROJECT_DIR}/scripts"
mkdir -p "${PROJECT_DIR}/output"
mkdir -p "${PROJECT_DIR}/logs"

cd "${PROJECT_DIR}"

# ------------------------------------------------------------
# Check conda
# ------------------------------------------------------------
if ! command -v conda >/dev/null 2>&1; then
    echo "ERROR: conda was not found."
    echo "Install Miniconda/Anaconda first, then run this script again."
    exit 1
fi

# Make conda available inside non-interactive shell sessions
CONDA_BASE="$(conda info --base)"
# shellcheck source=/dev/null
source "${CONDA_BASE}/etc/profile.d/conda.sh"

# ------------------------------------------------------------
# Create local conda environment inside project folder
# ------------------------------------------------------------
if [ ! -d ".conda" ]; then
    echo "Creating local conda environment at: ${PWD}/.conda"
    conda create --prefix ./.conda "python=${PYTHON_VERSION}" -y
else
    echo "Conda environment already exists: ${PWD}/.conda"
fi

conda activate ./.conda

echo "Python version:"
python --version

# ------------------------------------------------------------
# Install Scrapling
# ------------------------------------------------------------
echo "Installing Scrapling with fetcher/browser dependencies..."
python -m pip install --upgrade pip

# fetchers is enough for DynamicFetcher/DynamicSession.
# all gives CLI and optional extras too.
pip install "scrapling[all]"

# ------------------------------------------------------------
# Install browsers used by browser-based fetchers
# ------------------------------------------------------------
echo "Installing Scrapling browser dependencies..."
scrapling install --force

# ------------------------------------------------------------
# Save requirements
# ------------------------------------------------------------
pip freeze > requirements.txt

# ------------------------------------------------------------
# Create starter urls.txt
# ------------------------------------------------------------
if [ ! -f "urls.txt" ]; then
cat > urls.txt <<'EOF'
# Put one website URL per line.
# Lines starting with # are ignored.

https://quotes.toscrape.com/js-delayed/
https://example.com/
EOF
fi

# ------------------------------------------------------------
# Create dynamic scraper script
# ------------------------------------------------------------
cat > scripts/scrape_dynamic.py <<'PY'
#!/usr/bin/env python3
"""
Dynamic JavaScript-capable scraper using Scrapling.

Default usage:
    python scripts/scrape_dynamic.py

Add your websites to:
    urls.txt

Useful examples:
    python scripts/scrape_dynamic.py --selector ".quote" --wait-selector ".quote"
    python scripts/scrape_dynamic.py --format json
    python scripts/scrape_dynamic.py --format html
    python scripts/scrape_dynamic.py --headful
    python scripts/scrape_dynamic.py --urls urls.txt --output output
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Iterable
from urllib.parse import urlparse

from scrapling.fetchers import DynamicSession


BASE_DIR = Path(__file__).resolve().parents[1]
DEFAULT_URLS_FILE = BASE_DIR / "urls.txt"
DEFAULT_OUTPUT_DIR = BASE_DIR / "output"
DEFAULT_LOG_DIR = BASE_DIR / "logs"


def read_urls(path: Path) -> list[str]:
    if not path.exists():
        raise FileNotFoundError(f"URLs file not found: {path}")

    urls: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        urls.append(line)

    if not urls:
        raise ValueError(f"No URLs found in: {path}")

    return urls


def safe_filename(url: str, suffix: str, extension: str) -> str:
    parsed = urlparse(url)

    domain = (
        re.sub(r"^(www\.)+", "", parsed.hostname)
        if parsed.hostname
        else "unknown-domain"
    )

    path = parsed.path.strip("/")
    if not path:
        path = "home"

    query = parsed.query
    raw = f"{domain}_{path}"
    if query:
        raw += "_" + query

    raw = raw.lower()
    raw = re.sub(r"[^a-z0-9._-]+", "_", raw)
    raw = raw.strip("_")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    # Truncate slug so timestamp + suffix + dot + extension fit
    max_slug_len = 200 - len(timestamp) - len(suffix) - len(extension) - 4
    if len(raw) > max_slug_len:
        raw = raw[:max_slug_len].rstrip("_-.")

    return f"{raw}_{suffix}_{timestamp}.{extension}"


def clean_text(lines: Iterable[str]) -> str:
    cleaned: list[str] = []
    previous = ""

    for line in lines:
        line = re.sub(r"\s+", " ", line).strip()
        if not line:
            continue

        # Avoid repeated identical neighboring lines.
        if line == previous:
            continue

        cleaned.append(line)
        previous = line

    return "\n".join(cleaned)


def extract_text(page, selector: str | None) -> str:
    if selector:
        # Extract all visible text inside the selected region(s)
        lines = page.css(f"{selector} ::text").getall()

        # Some elements may hold text directly, so try selector::text too.
        direct_lines = page.css(f"{selector}::text").getall()
        lines = direct_lines + lines
    else:
        lines = page.css("body ::text").getall()
        if not lines:
            lines = page.css("body::text").getall()

    return clean_text(lines)


def extract_html(page, selector: str | None) -> str:
    if selector:
        html_parts = page.css(selector).getall()
        return "\n\n".join(part.strip() for part in html_parts if part and part.strip())

    html = page.css("html").get()
    if html:
        return html

    # Fallback if selector extraction fails.
    try:
        return page.text
    except Exception:
        return str(page)


def scrape_one(
    session: DynamicSession,
    url: str,
    output_dir: Path,
    selector: str | None,
    output_format: str,
    wait_selector: str | None,
    wait_selector_state: str,
    wait_ms: int,
    timeout_ms: int,
) -> dict:
    started = time.time()

    print(f"\nScraping: {url}")

    page = session.fetch(
        url,
        wait_selector=wait_selector,
        wait_selector_state=wait_selector_state,
        wait=wait_ms,
        timeout=timeout_ms,
    )

    title = page.css("title::text").get()
    title = title.strip() if title else ""

    status = getattr(page, "status", None)
    final_url = getattr(page, "url", url)

    if output_format == "html":
        content = extract_html(page, selector)
        extension = "html"
    else:
        content = extract_text(page, selector)
        extension = "txt"

    elapsed = round(time.time() - started, 2)

    metadata = {
        "source_url": url,
        "final_url": final_url,
        "status": status,
        "title": title,
        "selector": selector,
        "scraped_at": datetime.now().isoformat(timespec="seconds"),
        "elapsed_seconds": elapsed,
    }

    if output_format == "json":
        filename = safe_filename(url, "scraped", "json")
        output_path = output_dir / filename
        payload = {
            **metadata,
            "text": content,
        }
        output_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    elif output_format == "md":
        filename = safe_filename(url, "scraped", "md")
        output_path = output_dir / filename
        markdown = [
            f"# {title or url}",
            "",
            f"- Source URL: {url}",
            f"- Final URL: {final_url}",
            f"- Status: {status}",
            f"- Scraped at: {metadata['scraped_at']}",
            f"- Selector: {selector or 'body text'}",
            "",
            "## Content",
            "",
            content,
            "",
        ]
        output_path.write_text("\n".join(markdown), encoding="utf-8")

    elif output_format == "html":
        filename = safe_filename(url, "scraped", "html")
        output_path = output_dir / filename
        output_path.write_text(content, encoding="utf-8")

    else:
        filename = safe_filename(url, "scraped", "txt")
        output_path = output_dir / filename
        text = [
            f"URL: {url}",
            f"FINAL_URL: {final_url}",
            f"STATUS: {status}",
            f"TITLE: {title}",
            f"SCRAPED_AT: {metadata['scraped_at']}",
            f"SELECTOR: {selector or 'body text'}",
            "",
            content,
            "",
        ]
        output_path.write_text("\n".join(text), encoding="utf-8")

    print(f"Saved: {output_path}")
    print(f"Elapsed: {elapsed}s")

    metadata["output_file"] = str(output_path)
    metadata["content_length"] = len(content)

    return metadata


def write_run_log(log_dir: Path, rows: list[dict]) -> Path:
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f"scrape_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    fieldnames = [
        "source_url",
        "final_url",
        "status",
        "title",
        "selector",
        "scraped_at",
        "elapsed_seconds",
        "content_length",
        "output_file",
        "error",
    ]

    with log_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            safe_row = {key: row.get(key, "") for key in fieldnames}
            writer.writerow(safe_row)

    return log_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Scrape JavaScript-heavy websites with Scrapling DynamicSession."
    )

    parser.add_argument(
        "--urls",
        type=Path,
        default=DEFAULT_URLS_FILE,
        help=f"Path to urls.txt file. Default: {DEFAULT_URLS_FILE}",
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help=f"Output directory. Default: {DEFAULT_OUTPUT_DIR}",
    )

    parser.add_argument(
        "--selector",
        default=None,
        help='Optional CSS selector to extract only part of the page, e.g. ".quote" or "main".',
    )

    parser.add_argument(
        "--wait-selector",
        default=None,
        help='Optional CSS selector to wait for before extraction, e.g. ".quote" or "main".',
    )

    parser.add_argument(
        "--wait-selector-state",
        default="visible",
        choices=["attached", "detached", "visible", "hidden"],
        help="State for --wait-selector. Default: visible",
    )

    parser.add_argument(
        "--format",
        default="txt",
        choices=["txt", "md", "html", "json"],
        help="Output format. Default: txt",
    )

    parser.add_argument(
        "--wait-ms",
        type=int,
        default=2500,
        help="Extra wait after page load, in milliseconds. Default: 2500",
    )

    parser.add_argument(
        "--timeout-ms",
        type=int,
        default=45000,
        help="Browser/page timeout in milliseconds. Default: 45000",
    )

    parser.add_argument(
        "--headful",
        action="store_true",
        help="Show browser window instead of headless mode. Useful for debugging.",
    )

    parser.add_argument(
        "--no-network-idle",
        action="store_true",
        help="Do not wait for network idle. Useful if a website never becomes idle.",
    )

    parser.add_argument(
        "--disable-resources",
        action="store_true",
        help="Block images/fonts/media/stylesheets for speed. If page breaks, do not use this.",
    )

    parser.add_argument(
        "--real-chrome",
        action="store_true",
        help="Use your installed Google Chrome instead of bundled Chromium, if available.",
    )

    parser.add_argument(
        "--capture-xhr",
        default=None,
        help=r'Optional regex to capture XHR/fetch URLs, e.g. "api|graphql".',
    )

    return parser.parse_args()


def main() -> int:
    args = parse_args()

    urls_file = args.urls.resolve()
    output_dir = args.output.resolve()
    log_dir = DEFAULT_LOG_DIR.resolve()

    output_dir.mkdir(parents=True, exist_ok=True)
    log_dir.mkdir(parents=True, exist_ok=True)

    try:
        urls = read_urls(urls_file)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(f"URLs file: {urls_file}")
    print(f"Output directory: {output_dir}")
    print(f"Number of URLs: {len(urls)}")
    print(f"Format: {args.format}")
    print(f"Selector: {args.selector or 'body text'}")

    results: list[dict] = []

    session_kwargs = {
        "headless": not args.headful,
        "network_idle": not args.no_network_idle,
        "disable_resources": args.disable_resources,
        "real_chrome": args.real_chrome,
        "capture_xhr": args.capture_xhr,
        "timeout": args.timeout_ms,
    }

    try:
        with DynamicSession(**session_kwargs) as session:
            for url in urls:
                try:
                    result = scrape_one(
                        session=session,
                        url=url,
                        output_dir=output_dir,
                        selector=args.selector,
                        output_format=args.format,
                        wait_selector=args.wait_selector,
                        wait_selector_state=args.wait_selector_state,
                        wait_ms=args.wait_ms,
                        timeout_ms=args.timeout_ms,
                    )
                    results.append(result)
                except Exception as exc:
                    print(f"FAILED: {url}")
                    print(f"Reason: {exc}", file=sys.stderr)
                    results.append(
                        {
                            "source_url": url,
                            "scraped_at": datetime.now().isoformat(timespec="seconds"),
                            "error": repr(exc),
                        }
                    )

    finally:
        log_path = write_run_log(log_dir, results)
        print(f"\nRun log saved: {log_path}")

    print("\nDone.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
PY

chmod +x scripts/scrape_dynamic.py

# ------------------------------------------------------------
# Create helper README
# ------------------------------------------------------------
cat > README.md <<'MD'
# Scrapling Dynamic Scraper

This project uses Scrapling's browser-based dynamic fetcher for JavaScript-heavy websites.

## Activate environment

```bash
conda activate ./.conda
```

## Add websites

Edit `urls.txt`:

```bash
nano urls.txt
```

Put one URL per line.

## Basic run

```bash
python scripts/scrape_dynamic.py
```

## Save Markdown instead of txt

```bash
python scripts/scrape_dynamic.py --format md
```

## Save rendered HTML

```bash
python scripts/scrape_dynamic.py --format html
```

## Extract only one part of page

Example for quotes:

```bash
python scripts/scrape_dynamic.py --selector ".quote" --wait-selector ".quote"
```

Example for main content:

```bash
python scripts/scrape_dynamic.py --selector "main" --wait-selector "main"
```

## Debug with visible browser

```bash
python scripts/scrape_dynamic.py --headful
```

## If the website never finishes loading

```bash
python scripts/scrape_dynamic.py --no-network-idle
```

## Faster mode

```bash
python scripts/scrape_dynamic.py --disable-resources
```

If the page breaks or output is empty, run again without `--disable-resources`.

## Output

Scraped files are saved inside:

```text
output/
```

Logs are saved inside:

```text
logs/
```

## Important

Respect website terms of service, robots.txt, rate limits, copyright, and privacy rules.
MD

echo ""
echo "Setup completed successfully."
echo ""
echo "Next commands:"
echo "  cd ${PROJECT_DIR}"
echo "  conda activate ./.conda"
echo "  nano urls.txt"
echo "  python scripts/scrape_dynamic.py"
echo ""
echo "Useful examples:"
echo "  python scripts/scrape_dynamic.py --format md"
echo "  python scripts/scrape_dynamic.py --selector \"main\" --wait-selector \"main\""
echo "  python scripts/scrape_dynamic.py --headful"
