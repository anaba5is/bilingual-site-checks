from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from check_site import ROOT, check_page


class SiteChecksTest(unittest.TestCase):
    def setUp(self):
        self.english = (ROOT / "demo/en/index.html").read_text(encoding="utf-8")
        self.punjabi = (ROOT / "demo/pa/index.html").read_text(encoding="utf-8")

    def outcomes(self, page, locale):
        return tuple(passed for passed, _ in check_page(page, locale))

    def test_both_invented_pages_pass(self):
        self.assertEqual(self.outcomes(self.english, "en"), (True, True, True, True))
        self.assertEqual(self.outcomes(self.punjabi, "pa"), (True, True, True, True))

    def test_wrong_document_language_fails(self):
        changed = self.punjabi.replace('<html lang="pa">', '<html lang="en">')
        self.assertEqual(self.outcomes(changed, "pa"), (False, True, True, True))

    def test_wrong_or_misplaced_canonical_fails(self):
        line = '  <link rel="canonical" href="https://orientation.example/en/">'
        wrong = self.english.replace(line, line.replace("/en/", "/pa/"))
        misplaced = self.english.replace(line + "\n", "").replace("<body>", "<body>\n" + line)
        for changed in (wrong, misplaced):
            with self.subTest(page=changed):
                self.assertEqual(self.outcomes(changed, "en"), (True, False, True, True))

    def test_missing_or_wrong_reciprocal_alternate_fails(self):
        line = '  <link rel="alternate" hreflang="en" href="https://orientation.example/en/">'
        missing = self.punjabi.replace(line, "")
        wrong = self.punjabi.replace(line, line.replace("/en/", "/pa/"))
        for changed in (missing, wrong):
            with self.subTest(page=changed):
                self.assertEqual(self.outcomes(changed, "pa"), (True, True, False, True))

    def test_broken_duplicate_or_unfocusable_skip_target_fails(self):
        broken = self.english.replace('href="#main-content"', 'href="#missing"')
        duplicate = self.english.replace("<h1>", '<h1 id="main-content">')
        unfocusable = self.english.replace(' tabindex="-1"', "")
        for changed in (broken, duplicate, unfocusable):
            with self.subTest(page=changed):
                self.assertEqual(self.outcomes(changed, "en"), (True, True, True, False))

    def test_a_skip_link_after_navigation_fails(self):
        changed = self.punjabi.replace("<body>", '<body>\n<a href="../en/">English</a>')
        self.assertEqual(self.outcomes(changed, "pa"), (True, True, True, False))

    def test_cli_reports_page_and_exits_with_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            site = Path(directory) / "demo"
            shutil.copytree(ROOT / "demo", site)
            (site / "pa/index.html").write_text(
                self.punjabi.replace('href="#main-content"', 'href="#missing"'), encoding="utf-8"
            )
            result = subprocess.run(
                [sys.executable, str(ROOT / "check_site.py"), str(site)],
                text=True,
                capture_output=True,
                check=False,
            )
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("pa/index.html: Expected the first anchor", result.stdout)
        self.assertIn("FAIL: 1 of 8 checks failed.", result.stdout)
