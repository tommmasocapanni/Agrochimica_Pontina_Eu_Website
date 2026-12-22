#!/usr/bin/env python3
"""Test di regressione per build_pages.py: SEO anteprima e produzione.

Solo libreria standard Python 3:
    python3 -m unittest tools/test_build_pages.py -v
"""
from __future__ import annotations

import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "tools" / "build_pages.py"
SITE = ROOT / "site"
ORIGINAL_ORIGIN = "https://www.agrochimicapontina.eu"
PREVIEW_BASE_PATH = "/Agrochimica_Pontina_Eu_Website"
PREVIEW_BASE_URL = f"https://tommasocapanni.github.io{PREVIEW_BASE_PATH}"

ROBOTS_META_RE = re.compile(r'<meta\b[^>]*\bname=["\']robots["\'][^>]*>', re.I)
ROBOTS_CONTENT_RE = re.compile(r'\bcontent=["\']([^"\']*)["\']', re.I)
DISALLOW_RE = re.compile(r"(?im)^\s*Disallow\s*:")
SITEMAP_LOC_RE = re.compile(r"<loc>([^<]+)</loc>")


def run_build(source: Path, output: Path, base_path: str, base_url: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            str(BUILD),
            "--source",
            str(source),
            "--output",
            str(output),
            "--base-path",
            base_path,
            "--base-url",
            base_url,
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


class BuildPagesSeoTests(unittest.TestCase):
    def build_ok(self, source: Path, output: Path, base_path: str, base_url: str) -> None:
        result = run_build(source, output, base_path, base_url)
        self.assertEqual(
            result.returncode,
            0,
            f"build fallita per {base_url}:\nstdout: {result.stdout}\nstderr: {result.stderr}",
        )

    def test_preview_noindex_meta_and_crawlable_robots(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "preview"
            self.build_ok(SITE, output, PREVIEW_BASE_PATH, PREVIEW_BASE_URL)

            expected_pages = len(list(SITE.rglob("*.html")))
            html_files = sorted(output.rglob("*.html"))
            self.assertEqual(len(html_files), expected_pages)
            self.assertGreater(expected_pages, 0)
            for path in html_files:
                text = path.read_text(encoding="utf-8")
                metas = ROBOTS_META_RE.findall(text)
                self.assertEqual(len(metas), 1, f"{path}: atteso un solo meta robots")
                content_match = ROBOTS_CONTENT_RE.search(metas[0])
                self.assertIsNotNone(content_match, f"{path}: meta robots senza content")
                content = content_match.group(1).lower()
                self.assertIn("noindex", content, f"{path}: noindex mancante")
                self.assertIn("nofollow", content, f"{path}: nofollow mancante")
                self.assertNotIn(ORIGINAL_ORIGIN, text, f"{path}: dominio originale in anteprima")

            robots = (output / "robots.txt").read_text(encoding="utf-8")
            self.assertIsNone(DISALLOW_RE.search(robots), "anteprima: robots.txt non deve contenere Disallow")
            self.assertIn(f"Sitemap: {PREVIEW_BASE_URL}/sitemap.xml", robots)
            self.assertNotIn(ORIGINAL_ORIGIN, robots)
            self.assertTrue((output / ".nojekyll").is_file())

            locations = SITEMAP_LOC_RE.findall((output / "sitemap.xml").read_text(encoding="utf-8"))
            self.assertEqual(len(locations), 21)
            for loc in locations:
                self.assertTrue(loc.startswith(f"{PREVIEW_BASE_URL}/"), loc)
                self.assertTrue(loc.endswith("/"), loc)

    def test_production_custom_domain_remains_indexable(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "production"
            self.build_ok(SITE, output, "", ORIGINAL_ORIGIN)

            html_files = sorted(output.rglob("*.html"))
            self.assertEqual(len(html_files), len(list(SITE.rglob("*.html"))))
            for path in html_files:
                text = path.read_text(encoding="utf-8")
                for meta in ROBOTS_META_RE.findall(text):
                    content_match = ROBOTS_CONTENT_RE.search(meta)
                    content = content_match.group(1).lower() if content_match else ""
                    self.assertNotIn("noindex", content, f"{path}: noindex in produzione")
                    self.assertNotIn("nofollow", content, f"{path}: nofollow in produzione")

            robots = (output / "robots.txt").read_text(encoding="utf-8")
            self.assertNotIn("disallow", robots.lower(), "produzione: robots.txt non deve bloccare la scansione")
            self.assertIn(f"Sitemap: {ORIGINAL_ORIGIN}/sitemap.xml", robots)
            self.assertTrue((output / ".nojekyll").is_file())

            locations = SITEMAP_LOC_RE.findall((output / "sitemap.xml").read_text(encoding="utf-8"))
            self.assertEqual(len(locations), 21)
            for loc in locations:
                self.assertTrue(loc.startswith(f"{ORIGINAL_ORIGIN}/"), loc)
                self.assertTrue(loc.endswith("/"), loc)

    def test_preview_rejects_disallow_in_robots(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "src"
            source.mkdir()
            (source / "index.html").write_text(
                "<!doctype html><html><head><title>Test</title></head><body>ok</body></html>",
                encoding="utf-8",
            )
            (source / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
            result = run_build(source, Path(tmp) / "out", "", "https://utente.github.io")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Disallow presente in anteprima", result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
