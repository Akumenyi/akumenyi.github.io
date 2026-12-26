#!/usr/bin/env python3
"""Tests for the staging-only media-mention watch."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import watch_media_mentions  # noqa: E402

RSS = Path(__file__).resolve().parent / "fixtures" / "google-news.xml"


class MediaWatchTest(unittest.TestCase):
    def test_appends_only_new_named_mentions(self):
        rss = RSS.read_text(encoding="utf-8")
        media_md = (
            '- [Dr. Kwesi Quagraine warns: ‘Africa must be at the table in climate engineering decisions’]'
            '(https://www.graphic.com.gh/news/general-news/dr-kwesi-quagraine-warns-africa-must-be-at-the-table-in-climate-engineering-decisions.html)'
            ' — Graphic Online, November 5, 2025.\n'
        )
        existing = []
        found = watch_media_mentions.collect_candidates(
            rss_xml=rss,
            media_markdown=media_md,
            existing_candidates=existing,
        )
        titles = [item["title"] for item in found]
        self.assertEqual(len(found), 1)
        self.assertIn("Kwesi Quagraine discusses regional climate evidence", titles[0])
        self.assertEqual(found[0]["status"], "unreviewed")
        self.assertTrue(found[0]["url"].startswith("https://news.google.com/"))

    def test_does_not_duplicate_existing_candidates(self):
        rss = RSS.read_text(encoding="utf-8")
        existing = [
            {
                "title": "Kwesi Quagraine discusses regional climate evidence - Example News",
                "url": "https://news.google.com/rss/articles/NEWITEM",
                "status": "unreviewed",
            }
        ]
        media_md = (
            '- [Dr. Kwesi Quagraine warns: ‘Africa must be at the table in climate engineering decisions’]'
            '(https://www.graphic.com.gh/news/general-news/dr-kwesi-quagraine-warns-africa-must-be-at-the-table-in-climate-engineering-decisions.html)'
            ' — Graphic Online, November 5, 2025.\n'
        )
        found = watch_media_mentions.collect_candidates(
            rss_xml=rss,
            media_markdown=media_md,
            existing_candidates=existing,
        )
        self.assertEqual(found, [])

    def test_unreachable_feed_leaves_queue_untouched_and_exits_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "media_candidates.yml"
            original = "candidates: []\n"
            path.write_text(original, encoding="utf-8")
            code = watch_media_mentions.refresh(
                output_path=path,
                media_path=Path(tmp) / "media.md",
                fetch=lambda url: (_ for _ in ()).throw(OSError("offline")),
            )
            self.assertEqual(code, 0)
            self.assertEqual(path.read_text(encoding="utf-8"), original)


if __name__ == "__main__":
    unittest.main()
