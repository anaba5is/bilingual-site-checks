# Bilingual site checks

Check an English and Punjabi static site before publishing it. A page can have perfect search metadata while its language switch sends visitors back to the same page. This tool checks both, using only Python 3.9+ and local HTML files.

```sh
python3 check_site.py
# PASS: 2 pages, 10 checks.
```

The [English](demo/en/index.html) and [Punjabi](demo/pa/index.html) demo pages use invented content. No network access is needed.

## Check a build

For pages published at `https://pages.example/garden/en/` and `https://pages.example/garden/pa/`, run

```sh
python3 check_site.py path/to/output --base-url https://pages.example/garden/
```

The checker reads `en/index.html` and `pa/index.html` under the output directory. The base URL defaults to `https://orientation.example/`. Include any deployment prefix and omit credentials, queries and fragments.

Each page must meet five conventions.

1. Declare the directory language in a single `<html lang="…">` tag.
2. Set one absolute canonical URL in the head for its own page.
3. List both canonical URLs once each as head alternates with the matching `hreflang`.
4. Make the first body anchor the sole `.skip-link`. Its fragment must point to the only `<main>` on the same page, with a unique ID and `tabindex="-1"`.
5. Include a body link to the other language. Every anchor declaring that target with `hreflang` must also set the corresponding `lang` and resolve to the other page. For example, the English page can use `<a href="../pa/" lang="pa" hreflang="pa">ਪੰਜਾਬੀ</a>`.

Relative links resolve against the published page URL, accounting for the first head `<base href>`. Content inside templates is ignored. These checks cover the static HTML conventions above. They cannot verify translation quality, CSS visibility, JavaScript behavior or full accessibility.

A successful check exits with 0. A failed rule exits with 1 and identifies the page. Invalid arguments and unreadable files exit with 2.

## Run the regression tests

```sh
python3 -m unittest discover -s tests -v
```
