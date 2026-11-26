# Bilingual site checks

A release smoke test for two static English and Punjabi pages. It reads rendered HTML from disk and reports regressions that can hide in a visual review, such as a canonical pointing to the wrong language or a skip link pointing to a missing target.

```sh
python3 check_site.py
```

Requires Python 3.9 or later and uses only the standard library. The bundled [English page](demo/en/index.html) and [Punjabi page](demo/pa/index.html) pass all eight checks. The site and its content were invented for this example. The `.example` URLs are checked as strings and require no network access.

Each page must declare its own language, use its own canonical URL, and list both languages with matching alternate URLs. The first body link must skip to a unique main region marked `tabindex="-1"`. This checks the fixture’s HTML conventions. The demo does not assess translation quality, rendering, or full accessibility.

The regression tests introduce malformed markup and check which rules catch it.

```sh
python3 -m unittest discover -s tests -v
```

Run `python3 check_site.py path/to/output` to check another build with the same directory and URL contract. The command exits with 1 for a failed check and 2 for an unreadable fixture.
