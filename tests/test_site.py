import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from check_site import ROOT, check_page


class SiteChecksTest(unittest.TestCase):
    def setUp(self):
        self.english = (ROOT / "demo/en/index.html").read_text(encoding="utf-8")
        self.punjabi = (ROOT / "demo/pa/index.html").read_text(encoding="utf-8")

    def outcomes(self, page, locale):
        return tuple(passed for passed, _ in check_page(page, locale))

    def test_both_invented_pages_pass(self):
        self.assertEqual(self.outcomes(self.english, "en"), (True, True, True, True, True))
        self.assertEqual(self.outcomes(self.punjabi, "pa"), (True, True, True, True, True))

    def test_wrong_document_language_fails(self):
        changed = self.punjabi.replace('<html lang="pa">', '<html lang="en">')
        self.assertEqual(self.outcomes(changed, "pa"), (False, True, True, True, True))

    def test_wrong_or_misplaced_canonical_fails(self):
        line = '  <link rel="canonical" href="https://orientation.example/en/">'
        wrong = self.english.replace(line, line.replace("/en/", "/pa/"))
        misplaced = self.english.replace(line + "\n", "").replace("<body>", "<body>\n" + line)
        for changed in (wrong, misplaced):
            with self.subTest(page=changed):
                self.assertEqual(self.outcomes(changed, "en"), (True, False, True, True, True))

    def test_missing_or_wrong_reciprocal_alternate_fails(self):
        line = '  <link rel="alternate" hreflang="en" href="https://orientation.example/en/">'
        missing = self.punjabi.replace(line, "")
        wrong = self.punjabi.replace(line, line.replace("/en/", "/pa/"))
        for changed in (missing, wrong):
            with self.subTest(page=changed):
                self.assertEqual(self.outcomes(changed, "pa"), (True, True, False, True, True))

    def test_broken_duplicate_or_unfocusable_skip_target_fails(self):
        broken = self.english.replace('href="#main-content"', 'href="#missing"')
        duplicate = self.english.replace("<h1>", '<h1 id="main-content">')
        unfocusable = self.english.replace(' tabindex="-1"', "")
        for changed in (broken, duplicate, unfocusable):
            with self.subTest(page=changed):
                self.assertEqual(self.outcomes(changed, "en"), (True, True, True, False, True))

    def test_a_skip_link_after_navigation_fails(self):
        changed = self.punjabi.replace("<body>", '<body>\n<a href="../en/">English</a>')
        self.assertEqual(self.outcomes(changed, "pa"), (True, True, True, False, True))

    def test_cli_reports_page_and_exits_with_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            site = Path(directory) / "demo"
            shutil.copytree(ROOT / "demo", site)
            (site / "pa/index.html").write_text(
                self.punjabi.replace('href="#main-content"', 'href="#missing"'), encoding="utf-8"
            )
            result = self.run_cli(site)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("pa/index.html: Expected the first anchor", result.stdout)
        self.assertIn("FAIL: 1 of 10 checks failed.", result.stdout)

    def test_switch_requires_the_target_language_and_correct_destination(self):
        switch = '<a href="../pa/" lang="pa" hreflang="pa">ਪੰਜਾਬੀ</a>'
        for replacement in (
            "",
            switch.replace('../pa/', '../en/'),
            switch.replace('lang="pa"', 'lang="en"', 1),
            switch.replace(' hreflang="pa"', ''),
            switch.replace('../pa/', 'https://[invalid'),
            switch + switch.replace('../pa/', 'https://other.example/pa/'),
            '<template>' + switch + '</template>',
        ):
            with self.subTest(replacement=replacement):
                page = self.english.replace(switch, replacement)
                self.assertEqual(self.outcomes(page, "en"), (True, True, True, True, False))

    def test_switch_allows_absolute_or_root_relative_urls(self):
        for href in ("/en/", "https://orientation.example/en/"):
            page = self.punjabi.replace("../en/", href)
            self.assertTrue(all(self.outcomes(page, "pa")))

    def test_base_can_redirect_fragment_and_switch(self):
        page = self.english.replace("<head>", '<head><base href="https://other.example/">')
        self.assertEqual(self.outcomes(page, "en"), (True, True, True, False, False))

    def test_only_one_live_main_is_allowed(self):
        extra = "<main>More content</main>"
        page = self.english.replace("</body>", extra + "</body>")
        self.assertEqual(self.outcomes(page, "en"), (True, True, True, False, True))
        inert = page.replace(extra, "<template><template>" + extra + "</template></template>")
        self.assertTrue(all(self.outcomes(inert, "en")))

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, str(ROOT / "check_site.py"), *args],
            text=True, capture_output=True, check=False,
        )

    def test_published_subdirectory_with_and_without_trailing_slash(self):
        with tempfile.TemporaryDirectory() as directory:
            site = Path(directory) / "build"
            shutil.copytree(ROOT / "demo", site)
            root = "https://pages.example:8443/garden"
            for page in site.glob("*/index.html"):
                html = page.read_text(encoding="utf-8").replace("https://orientation.example", root)
                page.write_text(html, encoding="utf-8")
            for base in (root, root + "/"):
                result = self.run_cli(site, "--base-url", base)
                self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
                self.assertIn("PASS: 2 pages, 10 checks.", result.stdout)
            page = site / "en/index.html"
            page.write_text(page.read_text(encoding="utf-8").replace("../pa/", "/pa/"), encoding="utf-8")
            result = self.run_cli(site, "--base-url", root)
            self.assertEqual(result.returncode, 1)
            self.assertIn("en/index.html: Expected a language link", result.stdout)
            self.assertIn(root + "/pa/", result.stdout)

    def test_invalid_roots_and_missing_fixtures_are_usage_errors(self):
        for base in ("relative/", "file:///tmp", "https://", "https://example.org:bad/",
                     "https://example.org/?q", "https://example.org/#en", "https://x@example.org"):
            with self.subTest(base=base):
                result = self.run_cli("--base-url", base)
                self.assertEqual(result.returncode, 2)
                self.assertIn("--base-url", result.stderr)
                self.assertNotIn("Traceback", result.stderr)
        with tempfile.TemporaryDirectory() as directory:
            result = self.run_cli(directory)
            self.assertEqual(result.returncode, 2)
            self.assertIn("Could not read", result.stderr)
