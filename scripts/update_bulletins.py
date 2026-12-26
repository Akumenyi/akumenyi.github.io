#!/usr/bin/env python3
"""Refresh the three newest CVF-V20 Science Bulletins.

Reads https://cvfv20.org/sciencebulletins/ and writes `_data/bulletins.yml`.
A failed fetch or a markup change leaves the committed file untouched and
exits 0 so the daily workflow can continue.
"""

from __future__ import annotations

import html
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Callable
from urllib.error import URLError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent))

import yaml  # noqa: E402

from common import REPO_ROOT, log, now_iso  # noqa: E402

SOURCE_URL = "https://cvfv20.org/sciencebulletins/"
OUTPUT_PATH = REPO_ROOT / "_data" / "bulletins.yml"
LABEL = "CVF-V20 Science Bulletins"
KEEP = 3
TIMEOUT = 45
USER_AGENT = "akumenyi.github.io bulletin refresh (https://akumenyi.github.io)"

HEADING_BULLETINS = re.compile(
    r"<h2\b[^>]*>\s*SCIENCE BULLETINS\s*</h2>",
    re.I,
)
HEADING_RECENT = re.compile(
    r"<h2\b[^>]*>\s*RECENT ARTICLES\s*</h2>",
    re.I,
)
ARTICLE_RE = re.compile(
    r'<article\b[^>]*class="[^"]*elementor-post[^"]*"[^>]*>(.*?)</article>',
    re.I | re.S,
)
TITLE_RE = re.compile(
    r'elementor-post__title[^>]*>\s*<a[^>]+href="([^"]+)"[^>]*>\s*(.*?)\s*</a>',
    re.I | re.S,
)
DATE_RE = re.compile(
    r'elementor-post-date[^>]*>\s*([^<]+?)\s*<',
    re.I | re.S,
)


def fetch_url(url: str) -> str:
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=TIMEOUT) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        return response.read().decode(charset, errors="replace")


def _clean_text(value: str) -> str:
    text = html.unescape(re.sub(r"<[^>]+>", "", value or ""))
    return re.sub(r"\s+", " ", text).strip()


def _parse_date(value: str) -> str | None:
    text = _clean_text(value)
    for fmt in ("%B %d, %Y", "%b %d, %Y", "%d %B %Y"):
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def _bulletin_slice(page_html: str) -> str:
    start = HEADING_BULLETINS.search(page_html)
    if not start:
        return ""
    rest = page_html[start.end() :]
    end = HEADING_RECENT.search(rest)
    return rest[: end.start()] if end else rest


def parse_bulletins(page_html: str) -> list[dict]:
    """Return unique Science Bulletins, newest first. Recent Articles are ignored."""
    section = _bulletin_slice(page_html)
    if not section:
        return []

    items: list[dict] = []
    seen: set[str] = set()
    for block in ARTICLE_RE.findall(section):
        title_match = TITLE_RE.search(block)
        date_match = DATE_RE.search(block)
        if not title_match or not date_match:
            continue
        url = html.unescape(title_match.group(1).strip())
        title = _clean_text(title_match.group(2))
        date = _parse_date(date_match.group(1))
        if not url or not title or not date:
            continue
        if url in seen:
            continue
        seen.add(url)
        items.append(
            {
                "title": title,
                "date": date,
                "url": url,
                "label": LABEL,
            }
        )

    items.sort(key=lambda item: item["date"], reverse=True)
    return items


def _dump(payload: dict) -> str:
    return yaml.safe_dump(payload, sort_keys=False, allow_unicode=True)


def refresh(
    output_path: Path = OUTPUT_PATH,
    fetch: Callable[[str], str] = fetch_url,
    source_url: str = SOURCE_URL,
) -> int:
    previous = output_path.read_text(encoding="utf-8") if output_path.exists() else ""
    try:
        page_html = fetch(source_url)
        parsed = parse_bulletins(page_html)
    except (OSError, URLError, TimeoutError, ValueError) as exc:
        log(f"bulletins: fetch failed ({exc}); leaving {output_path.name} unchanged")
        return 0

    if len(parsed) < KEEP:
        log(
            f"bulletins: found {len(parsed)} item(s); leaving {output_path.name} unchanged"
        )
        return 0

    payload = {
        "source": source_url,
        "updated_at": now_iso(),
        "bulletins": parsed[:KEEP],
    }
    rendered = _dump(payload)
    comparable_new = {k: v for k, v in payload.items() if k != "updated_at"}
    try:
        previous_data = yaml.safe_load(previous) or {}
    except yaml.YAMLError:
        previous_data = {}
    comparable_old = {
        k: v for k, v in previous_data.items() if k != "updated_at"
    } if isinstance(previous_data, dict) else {}
    if comparable_old == comparable_new:
        log("bulletins: no substantive change, leaving file untouched")
        return 0

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(rendered, encoding="utf-8")
    log(f"bulletins: wrote {KEEP} newest items to {output_path.name}")
    return 0


def main() -> int:
    return refresh()


if __name__ == "__main__":
    raise SystemExit(main())
