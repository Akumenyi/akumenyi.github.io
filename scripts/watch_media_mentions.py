#!/usr/bin/env python3
"""Stage new Google News mentions of Kwesi Quagraine for manual review.

Queries the public Google News RSS feed, drops items already listed on
`/media/` or already present in `_data/media_candidates.yml`, and appends
only new unreviewed candidates. The candidates file is never rendered on
the live site. A failed fetch leaves the queue untouched and exits 0.
"""

from __future__ import annotations

import html
import re
import sys
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Callable
from urllib.error import URLError
from urllib.parse import quote_plus
from urllib.request import Request, urlopen
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parent))

import yaml  # noqa: E402

from common import REPO_ROOT, log, normalise_title, now_iso  # noqa: E402

QUERY = '"Kwesi Quagraine"'
FEED_URL = (
    "https://news.google.com/rss/search?q="
    + quote_plus(QUERY)
    + "&hl=en-US&gl=US&ceid=US:en"
)
OUTPUT_PATH = REPO_ROOT / "_data" / "media_candidates.yml"
MEDIA_PATH = REPO_ROOT / "media.md"
TIMEOUT = 45
USER_AGENT = "akumenyi.github.io media watch (https://akumenyi.github.io)"
NAME_RE = re.compile(r"kwesi\s+(?:a\.?\s+)?quagraine", re.I)
HREF_RE = re.compile(r"\((https?://[^)\s]+)\)")
MD_TITLE_RE = re.compile(r"\[([^\]]+)\]\(https?://")


def fetch_url(url: str) -> str:
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=TIMEOUT) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        return response.read().decode(charset, errors="replace")


def _strip_source_suffix(title: str) -> str:
    return re.sub(r"\s+[-–—]\s+[^-–—]+$", "", title or "").strip()


def _published_iso(value: str | None) -> str | None:
    if not value:
        return None
    try:
        parsed = parsedate_to_datetime(value)
    except (TypeError, ValueError, IndexError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.date().isoformat()


def parse_rss(rss_xml: str) -> list[dict]:
    try:
        root = ElementTree.fromstring(rss_xml)
    except ElementTree.ParseError:
        return []

    items = []
    for node in root.findall("./channel/item"):
        title = html.unescape((node.findtext("title") or "").strip())
        url = (node.findtext("link") or "").strip()
        description = html.unescape(re.sub(r"<[^>]+>", " ", node.findtext("description") or ""))
        source_el = node.find("source")
        source = (source_el.text or "").strip() if source_el is not None else ""
        haystack = f"{title} {description}"
        if not title or not url or not NAME_RE.search(haystack):
            continue
        items.append(
            {
                "title": title,
                "url": url,
                "source": source,
                "published": _published_iso(node.findtext("pubDate")),
            }
        )
    return items


def known_keys(media_markdown: str, existing_candidates: list[dict]) -> tuple[set[str], set[str]]:
    urls = set(HREF_RE.findall(media_markdown or ""))
    titles = {normalise_title(_strip_source_suffix(t)) for t in MD_TITLE_RE.findall(media_markdown or "")}
    for item in existing_candidates or []:
        if item.get("url"):
            urls.add(str(item["url"]).strip())
        if item.get("title"):
            titles.add(normalise_title(_strip_source_suffix(str(item["title"]))))
    titles.discard("")
    return urls, titles


def collect_candidates(
    rss_xml: str,
    media_markdown: str,
    existing_candidates: list[dict],
) -> list[dict]:
    urls, titles = known_keys(media_markdown, existing_candidates)
    found = []
    seen_urls = set(urls)
    seen_titles = set(titles)
    discovered = now_iso()
    for item in parse_rss(rss_xml):
        title_key = normalise_title(_strip_source_suffix(item["title"]))
        if item["url"] in seen_urls or (title_key and title_key in seen_titles):
            continue
        seen_urls.add(item["url"])
        if title_key:
            seen_titles.add(title_key)
        found.append(
            {
                "title": item["title"],
                "url": item["url"],
                "source": item["source"],
                "published": item["published"],
                "discovered_at": discovered,
                "status": "unreviewed",
            }
        )
    return found


def _load_candidates(path: Path) -> list[dict]:
    if not path.exists():
        return []
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError:
        return []
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        return list(data.get("candidates") or [])
    return []


def refresh(
    output_path: Path = OUTPUT_PATH,
    media_path: Path = MEDIA_PATH,
    fetch: Callable[[str], str] = fetch_url,
    feed_url: str = FEED_URL,
) -> int:
    try:
        rss_xml = fetch(feed_url)
    except (OSError, URLError, TimeoutError, ValueError) as exc:
        log(f"media watch: fetch failed ({exc}); leaving {output_path.name} unchanged")
        return 0

    media_markdown = media_path.read_text(encoding="utf-8") if media_path.exists() else ""
    existing = _load_candidates(output_path)
    new_items = collect_candidates(rss_xml, media_markdown, existing)
    if not new_items:
        if not output_path.exists():
            output_path.write_text(
                yaml.safe_dump({"candidates": []}, sort_keys=False, allow_unicode=True),
                encoding="utf-8",
            )
        log("media watch: no new candidates")
        return 0

    payload = {
        "updated_at": now_iso(),
        "candidates": existing + new_items,
    }
    header = (
        "# Staging queue for manual review. Not rendered on the live site.\n"
        "# New Google News hits for \"Kwesi Quagraine\" are appended here only.\n"
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        header + yaml.safe_dump(payload, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )
    log(f"media watch: appended {len(new_items)} candidate(s)")
    return 0


def main() -> int:
    return refresh()


if __name__ == "__main__":
    raise SystemExit(main())
