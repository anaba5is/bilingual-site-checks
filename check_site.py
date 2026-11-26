"""Check language metadata and skip links in an invented static site."""

import argparse
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PAGE_URLS = {
    "en": "https://orientation.example/en/",
    "pa": "https://orientation.example/pa/",
}


class PageMarkup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.languages = []
        self.canonicals = []
        self.alternates = []
        self.body_anchors = []
        self.body_targets = {}
        self.in_head = False
        self.in_body = False

    def handle_starttag(self, tag, attributes):
        attrs = {key: value or "" for key, value in attributes}
        if tag == "html":
            self.languages.append(attrs.get("lang"))
        if tag == "head":
            self.in_head = True
        if tag == "body":
            self.in_body = True
            self.in_head = False
        if self.in_head and tag == "link":
            relations = attrs.get("rel", "").lower().split()
            if "canonical" in relations:
                self.canonicals.append(attrs.get("href"))
            if "alternate" in relations:
                self.alternates.append((attrs.get("hreflang"), attrs.get("href")))
        if self.in_body and tag == "a":
            self.body_anchors.append(attrs)
        if self.in_body and attrs.get("id"):
            self.body_targets.setdefault(attrs["id"], []).append((tag, attrs.get("tabindex")))

    def handle_endtag(self, tag):
        if tag == "head":
            self.in_head = False
        if tag == "body":
            self.in_body = False


def check_page(html, locale):
    markup = PageMarkup()
    markup.feed(html)
    markup.close()

    # The local convention is that the skip link is the first anchor, and its
    # fragment resolves to one main element that can receive programmatic focus.
    first_anchor = markup.body_anchors[0] if markup.body_anchors else {}
    href = first_anchor.get("href", "")
    skip_anchors = [
        attrs for attrs in markup.body_anchors if "skip-link" in attrs.get("class", "").split()
    ]
    valid_skip = (
        skip_anchors == [first_anchor]
        and href.startswith("#")
        and markup.body_targets.get(href[1:]) == [("main", "-1")]
    )

    return (
        (markup.languages == [locale], f"Expected exactly one <html lang=\"{locale}\">."),
        (markup.canonicals == [PAGE_URLS[locale]], f"Expected canonical {PAGE_URLS[locale]}."),
        (
            Counter(markup.alternates) == Counter(PAGE_URLS.items()),
            "Expected one en and one pa alternate with the correct URLs.",
        ),
        (
            valid_skip,
            "Expected the first anchor to be the sole skip link to a unique <main tabindex=\"-1\">.",
        ),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "site_dir", type=Path, nargs="?", default=ROOT / "demo", help="directory containing en/ and pa/"
    )
    args = parser.parse_args()

    failures = 0
    total = 0
    for locale in PAGE_URLS:
        page = args.site_dir / locale / "index.html"
        try:
            html = page.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as error:
            parser.exit(2, f"Could not read {page}: {error}\n")

        for passed, message in check_page(html, locale):
            total += 1
            if not passed:
                failures += 1
                print(f"{locale}/index.html: {message}")

    if failures:
        print(f"FAIL: {failures} of {total} checks failed.")
        return 1
    print(f"PASS: {len(PAGE_URLS)} pages, {total} checks.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
