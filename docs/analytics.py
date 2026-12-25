"""Add the visit counter to every page of the built site.

    python docs/analytics.py site

`pages.yml` runs this last, on the assembled site, so one step reaches the
landing page, `main`'s manual, the kept releases' manuals (built at their own
tags) and the browser tutorials.  No build carries the script itself, so a
manual built or installed on somebody's machine reports nothing.

The counter is Cloudflare Web Analytics, loaded by the visitor's browser.  The
site is not proxied through Cloudflare.  A proxied name resolves to Cloudflare
rather than to GitHub Pages, and GitHub's renewal of the certificate is then
reported to fail
(https://community.letsencrypt.org/t/fyi-for-github-pages-or-vercel-netlify-with-cloudflare/231054).
"""

import sys
from pathlib import Path

#: As the Cloudflare dashboard gives it.  The token is public: every page shows it.
SNIPPET = (
    "<!-- Cloudflare Web Analytics --><script type='module' "
    "src='https://static.cloudflareinsights.com/beacon.min.js' "
    """data-cf-beacon='{"token": "7a5335251aea480592a922ab0995dab7"}'></script>"""
    "<!-- End Cloudflare Web Analytics -->")


def is_page(path: Path, html: str) -> bool:
    """Whether a reader visits this file: not a theme's template under
    `_static/`, and not a redirect stub, whose visit its target counts."""
    return ("_static" not in path.parts and "</body>" in html
            and 'http-equiv="refresh"' not in html)


def add(site: Path) -> int:
    """Write the snippet before each page's closing body tag; return the count."""
    count = 0
    for path in sorted(site.rglob("*.html")):
        html = path.read_text(encoding="utf-8")
        if SNIPPET in html or not is_page(path.relative_to(site), html):
            continue
        head, tail = html.rsplit("</body>", 1)
        path.write_text(f"{head}{SNIPPET}\n</body>{tail}", encoding="utf-8", newline="\n")
        count += 1
    return count


if __name__ == "__main__":
    added = add(Path(sys.argv[1]))
    if not added:
        raise SystemExit(f"no page under {sys.argv[1]} took the visit counter")
    print(f"visit counter added to {added} pages")
