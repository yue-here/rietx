"""The key to a window's server (WP-2403).

Any program on the machine can reach 127.0.0.1, whoever runs it, so every route
asks for a key.  The person's browser gets it from the link ``rietx gui``
prints, and a cookie remembers it.  A script gets it from the private record
:func:`rietx.gui.attach` reads.  Jupyter Server and marimo work the same way
(``docs/practice.md`` § The key to a local server).

A key is made at each start and kept nowhere else, so a leaked one dies with
its window.

**What it does not stop.**  A program the same person runs can read the record,
which is how ``attach`` works.  And a cookie belongs to a host and never to a
port (RFC 6265 § 8.5), so the browser also shows it to any other server the
person opens on 127.0.0.1.
"""

from __future__ import annotations

import base64
import hmac
import secrets
import threading
from collections.abc import Mapping
from html import escape
from pathlib import Path
from urllib.parse import urlencode, urlparse

from ..viz import theme

#: The query parameter of the link, and its form's field.
PARAMETER = "key"

#: 128 bits, marimo's length and a UUID's order.
_BYTES = 16

#: Seconds a browser remembers the key: 30 days, Jupyter's and VS Code's
#: ``serve-web``'s, begun again at each page load.
_REMEMBER = 30 * 24 * 3600


class AccessKey:
    """One server's key, and who holds it.  Its repr does not show it."""

    def __init__(self, port: int) -> None:
        self.value = secrets.token_urlsafe(_BYTES)
        # a cookie ignores the port, so its name carries it, or two windows
        # would each forget the other's
        self._cookie = f"rietx-key-{port}"
        self._lock = threading.Lock()
        self._once: str | None = None

    def link(self, url: str) -> str:
        """The address that opens the window at ``url``."""
        return f"{url}?{urlencode({PARAMETER: self.value})}"

    def link_once(self, url: str) -> str:
        """The same for one opening, and for a browser this process starts.

        A browser is started with its address on a command line, which on Linux
        every account can read.  Jupyter opens a private file that redirects
        instead, and a browser installed as a snap cannot read that file
        (Launchpad bug 1959417).
        """
        with self._lock:
            self._once = secrets.token_urlsafe(_BYTES)
            return f"{url}?{urlencode({PARAMETER: self._once})}"

    def _is(self, given: str) -> bool:
        return hmac.compare_digest(given.encode("utf-8", "replace"),
                                   self.value.encode("ascii"))

    def opens(self, given: str) -> bool:
        """Whether what a link or the form carried is the key, or this start's
        one opening.  A whole link pasted into the form counts as its key."""
        given = given.strip().rpartition(f"{PARAMETER}=")[2]
        if self._is(given):
            return True
        with self._lock:
            if self._once is None or not hmac.compare_digest(
                    given.encode("utf-8", "replace"), self._once.encode("ascii")):
                return False
            self._once = None
            return True

    def held_by(self, headers: Mapping) -> bool:
        """Whether a request carries the key: a browser's cookie, or a
        script's ``Authorization: Bearer`` (RFC 6750)."""
        scheme, _, given = (headers.get("Authorization") or "").partition(" ")
        if scheme.lower() == "bearer" and self._is(given.strip()):
            return True
        # split by hand: `http.cookies` gives up at the first cookie it cannot
        # read, and other programs' cookies come along
        for pair in (headers.get("Cookie") or "").split(";"):
            name, _, given = pair.strip().partition("=")
            if name == self._cookie and self._is(given):
                return True
        return False

    def remember(self) -> tuple[str, str]:
        """The header that has the browser remember the key."""
        return ("Set-Cookie", f"{self._cookie}={self.value}; Path=/; HttpOnly; "
                              f"SameSite=Strict; Max-Age={_REMEMBER}")


def own_origin(headers: Mapping) -> bool:
    """Whether a request that names its page's origin names this server's.

    A page another local program serves is the same *site* to a browser, so its
    requests bring the cookie.  Compared with ``Host``, which has been checked
    as a local name, so a forwarded port still works.
    """
    origin = headers.get("Origin")
    return not origin or urlparse(origin).netloc.lower() == (headers.get("Host") or "").lower()


def from_another_page(headers: Mapping) -> bool:
    """Whether a browser says that a page of another origin sent this.

    A plain ``GET`` carries no ``Origin``, and every current browser says so in
    ``Sec-Fetch-Site`` instead.  A link to the window's own address is asked
    from elsewhere too, so the page's address is not held to this.
    """
    return headers.get("Sec-Fetch-Site") in ("same-site", "cross-site")


# ----------------------------------------------------------------------
# the two pages
# ----------------------------------------------------------------------
#: What a link with the key answers.  It puts the clean address in its place,
#: so the key leaves the address bar and the tab's history.  A page and not a
#: redirect, because a browser withholds a ``SameSite=Strict`` cookie from a
#: redirect when another site's page started it.
OPENING_PAGE = b"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>rietx</title>
<noscript><meta http-equiv="refresh" content="0;url=/"></noscript>
<script>location.replace("/")</script></head></html>
"""

#: On every answer that has a key in its address: the browser then names the
#: address to nobody.
NO_REFERRER = ("Referrer-Policy", "no-referrer")

_KEY_PAGE = """<!DOCTYPE html>
<html lang="en"{theme}><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>rietx</title>
<style>
{fonts}
{tokens}
body {{ margin: 0; background: var(--bg); color: var(--fg);
  font: 14px/1.45 "Instrument Sans", system-ui, sans-serif; }}
main {{ box-sizing: border-box; max-width: 480px; margin: 0 auto;
  padding: clamp(24px, 18vh, 180px) 32px 48px; }}
.lockup {{ --mark-unit: calc(0.51em / 12.5); display: flex; align-items: baseline;
  gap: calc(0.51em - 1.5 * var(--mark-unit) - 0.0667em);
  font-size: 30px; font-weight: 600; letter-spacing: -0.015em; line-height: 1.1; }}
.lockup svg {{ flex: none; position: relative; top: calc(6.5 * var(--mark-unit));
  width: calc(32 * var(--mark-unit)); height: calc(32 * var(--mark-unit)); fill: var(--accent); }}
h1 {{ margin: 28px 0 8px; font-size: 17px; font-weight: 600; }}
p {{ margin: 0 0 16px; }}
code, input {{ font-family: "IBM Plex Mono", ui-monospace, monospace; font-size: 13px; }}
form {{ display: flex; align-items: center; gap: 8px; }}
label {{ flex: none; }}
input {{ flex: 1; min-width: 0; box-sizing: border-box; height: 30px; padding: 0 10px;
  border: 1px solid var(--line-strong); border-radius: 8px;
  background: var(--panel); color: var(--fg); }}
button {{ height: 30px; padding: 0 12px; border: 1px solid var(--accent-ink); border-radius: 8px;
  background: var(--accent-ink); color: var(--panel); font: inherit; font-weight: 500; }}
:focus-visible {{ outline: 2px solid var(--accent); outline-offset: 1px; }}
.bad {{ margin: 8px 0 0; color: var(--bad); }}
</style></head><body><main>
<div class="lockup" role="img" aria-label="rietx"><svg viewBox="0 0 32 32" aria-hidden="true"><path d="M2 26 C7 26 9 23 11.5 3.5 C14 23 16 26 21 26 Z"/><path d="M17 26 C20 26 21.5 24 23 13 C24.5 24 26 26 29 26 Z"/><rect x="1.5" y="25.5" width="29" height="3.1"/></svg><span aria-hidden="true">rietx</span></div>
<h1>This window needs its key</h1>
<p>Open the link that <code>rietx gui</code> printed in the terminal, or paste the key from the end of it.</p>
<form action="/" method="get" autocomplete="off">
<label for="key">Key</label>
<input id="key" name="{parameter}" type="password" autocomplete="off" required autofocus{described}>
<button title="Open the window with this key">Open</button>
</form>{wrong}
</main>
<script>
history.replaceState(null, "", "/");
// a link in another site's page arrives without the cookie, and this asks again
fetch("/api/version").then((answer) => {{ if (answer.ok) location.replace("/"); }})
  .catch(() => {{}});  // the page was left first
</script>
</body></html>
"""

_WRONG = ('\n<p class="bad" id="wrong" role="alert">That key does not open this window. '
          "Each start of <code>rietx gui</code> makes a new one.</p>")

#: The faces the page is set in, as the built app ships them.  They go inside
#: the page, because a file of its own would need the key too.
_FONTS = (("Instrument Sans", "400 700", "instrument-sans-latin-wght-normal.woff2"),
          ("IBM Plex Mono", "400", "ibm-plex-mono-latin-400-normal.woff2"))


def key_page(static: Path, choice: str = "system", *, wrong: bool = False) -> bytes:
    """What a browser without the key sees at the window's address.

    ``choice`` is the person's theme, and ``wrong`` says that a key was given
    and is not this window's.
    """
    fonts = []
    for family, weight, name in _FONTS:
        try:
            data = base64.b64encode((static / "fonts" / name).read_bytes()).decode("ascii")
        except OSError:
            continue  # a frontend that is not built: the fallback faces
        fonts.append(f'@font-face {{ font-family: "{family}"; font-weight: {weight}; '
                     f'src: url("data:font/woff2;base64,{data}") format("woff2"); }}')
    return _KEY_PAGE.format(
        theme=f' data-theme="{escape(choice)}"' if choice in theme.THEMES else "",
        fonts="\n".join(fonts), tokens=theme.tokens_css(), parameter=PARAMETER,
        described=' aria-describedby="wrong" aria-invalid="true"' if wrong else "",
        wrong=_WRONG if wrong else "").encode("utf-8")
