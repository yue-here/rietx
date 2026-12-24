"""WP-2403: the page a browser without the key meets, by real clicks.

Driven through playwright, which is not a dependency, so the module skips where
the package or a cached chromium is missing. That includes CI.
"""

from __future__ import annotations

import http.server
import threading

import pytest

from rietx._http import LocalServer
from rietx.gui import GuiSession
from tests.test_gui_server import _start

playwright = pytest.importorskip("playwright")
from playwright.sync_api import sync_playwright  # noqa: E402

from tests.test_watch_browser import _chromium  # noqa: E402

ASKS = "This window needs its key"


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        try:
            handle = p.chromium.launch(executable_path=_chromium() or None)
        except Exception as exc:  # a missing binary, the CI case
            pytest.skip(f"no chromium to drive: {exc}")
        yield handle
        handle.close()


@pytest.fixture
def start(tmp_path):
    running = []

    def go():
        session = GuiSession(state_dir=tmp_path / f"state{len(running)}")
        running.append((session, _start(session)))
        return running[-1][1]

    yield go
    for session, httpd in running:
        session.close()
        httpd.shutdown()
        httpd.server_close()


@pytest.fixture
def page(browser, start):
    """A tab in a browser that holds no cookie.

    It asks for ``start`` so that it closes before the servers do: a window whose
    server has gone reports a failed request.
    """
    context = browser.new_context()
    page = context.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    yield page
    context.close()
    assert not errors, errors


def _opened(page, server):
    page.wait_for_selector(".start")
    assert page.url == server.url


def test_pasting_the_key_opens_the_window_and_the_browser_remembers(page, start):
    server = start()
    page.goto(server.url)
    assert page.get_by_role("heading", name=ASKS).is_visible()
    field = page.get_by_label("Key")
    assert field.evaluate("el => el === document.activeElement")
    page.keyboard.type("not-the-key")
    page.get_by_role("button", name="Open").click()
    page.get_by_role("alert").wait_for()
    assert page.url == server.url  # what was typed has left the address
    page.get_by_label("Key").fill(server.link)  # a person copies the whole link as often
    page.get_by_role("button", name="Open").click()
    _opened(page, server)
    assert page.evaluate("document.cookie") == ""  # no script on a page can read it
    page.goto("about:blank")
    page.goto(server.url)
    _opened(page, server)


def test_the_printed_link_leaves_no_key_behind(page, start):
    server = start()
    asked = []
    page.on("request", lambda r: asked.append((r.url, r.headers.get("referer", ""))))
    page.goto(server.link)
    _opened(page, server)
    assert [url for url, _ in asked if server.key.value in url] == [server.link]
    assert not [r for _, r in asked if server.key.value in r]
    page.go_back()
    assert server.key.value not in page.url


def test_two_windows_in_one_browser_keep_their_own_keys(page, start):
    first, second = start(), start()
    for server in (first, second):
        page.goto(server.link)
        _opened(page, server)
    for server in (first, second):
        page.goto(server.url)
        _opened(page, server)


def test_a_link_on_another_sites_page_opens_the_window(page, start):
    """A notebook at localhost is another site to a browser, so the first
    request after the click arrives without the cookie."""
    server = start()

    class Notebook(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802 - stdlib API
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(f'<a href="{server.link}">link</a> <a href="{server.url}">bare</a>'
                             .encode())

        def log_message(self, *args):
            pass

    other = LocalServer(("127.0.0.1", 0), Notebook)
    threading.Thread(target=other.serve_forever, daemon=True).start()
    try:
        for name in ("link", "bare"):
            page.goto(f"http://localhost:{other.server_address[1]}/")
            page.get_by_role("link", name=name).click()
            _opened(page, server)
    finally:
        other.shutdown()
        other.server_close()


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_the_page_is_set_in_the_windows_own_face_and_fits(page, start, scheme):
    server = start()
    page.emulate_media(color_scheme=scheme)
    for width in (1440, 420):
        page.set_viewport_size({"width": width, "height": 800})
        page.goto(server.url)
        page.evaluate("document.fonts.ready")
        assert page.evaluate("document.fonts.check('14px \"Instrument Sans\"') && "
                             "[...document.fonts].some(f => f.status === 'loaded')")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        panel, ink = page.evaluate(
            "[...'01'].map(i => getComputedStyle(document.body)[['backgroundColor','color'][i]])")
        assert panel != ink
