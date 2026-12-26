#!/usr/bin/env python3
"""Tests for the CVF-V20 Science Bulletins refresh."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import update_bulletins  # noqa: E402

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "sciencebulletins.html"


class ParseBulletinsTest(unittest.TestCase):
    def test_parses_three_newest_science_bulletins_and_ignores_recent_articles(self):
        html = FIXTURE.read_text(encoding="utf-8")
        items = update_bulletins.parse_bulletins(html)
        self.assertGreaterEqual(len(items), 3)
        newest = items[:3]
        self.assertEqual(
            newest[0]["title"],
            "NOAA now gives a 1-in-4 chance this El Niño becomes the strongest on record",
        )
        self.assertEqual(newest[0]["date"], "2026-12-12")
        self.assertEqual(
            newest[0]["url"],
            "https://cvfv20.org/noaa-now-gives-a-1-in-4-chance-this-el-nino-becomes-the-strongest-on-record/",
        )
        self.assertEqual(newest[1]["date"], "2026-12-03")
        self.assertEqual(newest[2]["date"], "2026-10-23")
        titles = [item["title"] for item in items]
        self.assertNotIn(
            "CVF-V20 and Four Regional Risk Pools Unite to Expand Climate and Disaster Risk Protection",
            titles,
        )
        for item in items:
            self.assertNotIn("author", item)
            self.assertEqual(item["label"], "CVF-V20 Science Bulletins")

    def test_unrecognised_markup_returns_empty_list(self):
        self.assertEqual(update_bulletins.parse_bulletins("<html><p>no bulletins here</p></html>"), [])

    def test_ignores_heading_words_in_meta_description(self):
        html = (
            '<meta property="og:description" content="SCIENCE BULLETINS RECENT ARTICLES" />'
            + FIXTURE.read_text(encoding="utf-8")
        )
        items = update_bulletins.parse_bulletins(html)
        self.assertGreaterEqual(len(items), 3)
        self.assertEqual(items[0]["date"], "2026-12-12")


class RefreshFailSafeTest(unittest.TestCase):
    def test_unreachable_page_leaves_existing_file_and_exits_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bulletins.yml"
            original = (
                "source: https://cvfv20.org/sciencebulletins/\n"
                "bulletins:\n"
                "  - title: Existing bulletin\n"
                "    date: '2026-12-12'\n"
                "    url: https://cvfv20.org/existing/\n"
                "    label: CVF-V20 Science Bulletins\n"
            )
            path.write_text(original, encoding="utf-8")
            code = update_bulletins.refresh(
                output_path=path,
                fetch=lambda url: (_ for _ in ()).throw(OSError("offline")),
            )
            self.assertEqual(code, 0)
            self.assertEqual(path.read_text(encoding="utf-8"), original)


if __name__ == "__main__":
    unittest.main()
