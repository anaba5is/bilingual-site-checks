"""Check language metadata, language switches and skip links on a static site."""

import argparse
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

ROOT = Path(__file__).resolve().parent
DEFAULT_BASE = "https://orientation.example/"
OTHER_LANGUAGE = {"en": "pa", "pa": "en"}


def site_base(value):
    try:
        parts = urlsplit(value)
        # Accessing port also checks for invalid port numbers.
        _ = parts.port
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from error
    if (
        parts.scheme not in ("http", "https") or not parts.hostname
        or parts.username is not None or any(c.isspace() for c in value)
        or any(c in value for c in "?#\\")
    ):
        raise argparse.ArgumentTypeError("expected an HTTP(S) site root without credentials, query or fragment")
    return value.rstrip("/") + "/"


def resolve(base, href):
    if not base or not href:
        return None
    try:
        return urljoin(base, href)
    except ValueError:
        return None


class PageMarkup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.languages = []
        self.canonicals = []
        self.alternates = []
        self.body_anchors = []
        self.body_targets = {}
        self.main_count = 0
        self.base_href = None
        self.template_depth = 0
        self.in_head = False
        self.in_body = False

    def handle_starttag(self, tag, attributes):
        if tag == "template":
            self.template_depth += 1
        if self.template_depth:
            return
        attrs = {key: value or "" for key, value in attributes}
        if tag == "html":
            self.languages.append(attrs.get("lang"))
        if tag == "head":
            self.in_head = True
        if tag == "body":
            self.in_body = True
            self.in_head = False
        if self.in_head and tag == "base" and self.base_href is None:
            self.base_href = attrs.get("href")
        if self.in_head and tag == "link":
            relations = attrs.get("rel", "").lower().split()
            if "canonical" in relations:
                self.canonicals.append(attrs.get("href"))
            if "alternate" in relations:
                self.alternates.append((attrs.get("hreflang"), attrs.get("href")))
        if self.in_body and tag == "a":
            self.body_anchors.append(attrs)
        if self.in_body and tag == "main":
            self.main_count += 1
        if self.in_body and attrs.get("id"):
            self.body_targets.setdefault(attrs["id"], []).append((tag, attrs.get("tabindex")))

    def handle_endtag(self, tag):
        if self.template_depth:
            if tag == "template":
                self.template_depth -= 1
            return
        if tag == "head":
            self.in_head = False
        if tag == "body":
            self.in_body = False


def check_page(html, locale, base_url=DEFAULT_BASE):
    markup = PageMarkup()
    markup.feed(html)
    markup.close()
    urls = {lang: urljoin(base_url, lang + "/") for lang in OTHER_LANGUAGE}
    document_url = urls[locale]
    link_base = resolve(document_url, markup.base_href) if markup.base_href else document_url
    other = OTHER_LANGUAGE[locale]
    switches = [a for a in markup.body_anchors if a.get("hreflang") == other]
    valid_switch = bool(switches) and all(
        a.get("lang") == other and resolve(link_base, a.get("href")) == urls[other]
        for a in switches
    )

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
        and resolve(link_base, href) == document_url + href
        and markup.main_count == 1
        and markup.body_targets.get(href[1:]) == [("main", "-1")]
    )

    return (
        (markup.languages == [locale], f"Expected exactly one <html lang=\"{locale}\">."),
        (markup.canonicals == [document_url], f"Expected canonical {document_url}."),
        (
            Counter(markup.alternates) == Counter(urls.items()),
            "Expected one en and one pa alternate with the correct URLs.",
        ),
        (
            valid_skip,
            "Expected the first anchor to be the sole skip link to a unique <main tabindex=\"-1\">.",
        ),
        (
            valid_switch,
            f'Expected a language link with lang="{other}" and hreflang="{other}" to {urls[other]}.',
        ),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "site_dir", type=Path, nargs="?", default=ROOT / "demo", help="directory containing en/ and pa/"
    )
    parser.add_argument(
        "--base-url", type=site_base, default=DEFAULT_BASE,
        help="published site root including any path prefix (default: %(default)s)",
    )
    args = parser.parse_args()

    failures = 0
    total = 0
    for locale in OTHER_LANGUAGE:
        page = args.site_dir / locale / "index.html"
        try:
            html = page.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as error:
            parser.exit(2, f"Could not read {page}: {error}\n")

        for passed, message in check_page(html, locale, args.base_url):
            total += 1
            if not passed:
                failures += 1
                print(f"{locale}/index.html: {message}")

    if failures:
        print(f"FAIL: {failures} of {total} checks failed.")
        return 1
    print(f"PASS: {len(OTHER_LANGUAGE)} pages, {total} checks.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
