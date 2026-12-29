"""WP-2253: a canvas on the page draws its text again once a web font arrives.

The page sets its words in Instrument Sans and its numbers in IBM Plex Mono,
both served by the app. A canvas names its face in ``ctx.font``, and a face
still loading draws in a fallback. Nothing repaints a canvas when the face
arrives, so on a fresh load the pattern's axis numbers stayed in a narrower
fallback monospace until a resize redrew them.

This file holds every font file back, opens the page, and waits for a canvas
to draw its text while its face is held. It then lets the fonts through and
asks whether every text left on that canvas was drawn after its face arrived.
What stands on a canvas is read off the context itself: each ``fillText``
records the context's font at the call, and clearing the whole canvas drops
what was recorded on it. Each ``loadingdone`` event records the faces it
finished, so a text is in its face when a load of its first family ended before
it was drawn. ``document.fonts.check`` cannot say this: chromium answered true
for a held Instrument Sans.

A server's answer can land between the release and the load, and its draw is in
the fallback too. The next draw clears it, so it is not judged.

Driven through playwright, with a real click for the Background tab. Skips
without playwright, as every browser file does.
"""
from __future__ import annotations

import pytest

pytest.importorskip("playwright")

from tests.test_gui_layout_browser import (  # noqa: E402, F401
    _frames,
    _keep_no_edits,
    _serve,
    browser,
)

#: Every text standing on a 2D canvas, with the context's font, its first family
#: and when it was drawn, and every finished font load with its families and
#: when. A ``clearRect`` over the whole canvas takes its texts off. ``where``
#: names the canvas: ``chart`` for the pattern's uPlot panes, else the canvas's
#: label.
RECORD = """() => {
  window.__drawn = [];
  window.__loaded = [];
  document.fonts.addEventListener("loadingdone", (e) => window.__loaded.push(
    { t: performance.now(), families: e.fontfaces.map((f) => f.family.replace(/["']/g, "")) }));
  const clear = CanvasRenderingContext2D.prototype.clearRect;
  CanvasRenderingContext2D.prototype.clearRect = function (x, y, w, h) {
    const cv = this.canvas;
    if (x <= 0 && y <= 0 && w >= cv.clientWidth && h >= cv.clientHeight)
      window.__drawn = window.__drawn.filter((d) => d.cv !== cv);
    return clear.call(this, x, y, w, h);
  };
  const fill = CanvasRenderingContext2D.prototype.fillText;
  CanvasRenderingContext2D.prototype.fillText = function (text, ...rest) {
    const cv = this.canvas;
    const where = cv.closest?.(".uplot") ? "chart" : cv.getAttribute?.("aria-label") || "";
    const family = this.font.replace(/^.*?px\\s+/, "").split(",")[0].replace(/["']/g, "").trim();
    if (String(text).trim()) window.__drawn.push({ cv, where, font: this.font, family, text: String(text), t: performance.now() });
    return fill.call(this, text, ...rest);
  };
}"""

#: Each text standing on canvas ``w``, with ``inFace`` true where a load of its
#: family had finished before it was drawn.
STANDING = """(w) => window.__drawn.filter((d) => d.where === w && d.cv.isConnected).map(({ cv, ...d }) => ({ ...d,
  inFace: window.__loaded.some((l) => l.t <= d.t && l.families.includes(d.family)) }))"""

FONTS = "**/fonts/*.woff2"


@pytest.fixture(scope="module")
def gui(tmp_path_factory):
    """A project with one fitted stage, served as ``rietx gui`` serves it."""
    httpd, client = _serve(tmp_path_factory, "fonts")
    try:
        yield httpd.link, client
    finally:
        httpd.shutdown()


def _held_page(chromium, url: str):
    """A fresh page whose font requests wait in a list until released."""
    page = chromium.new_page(viewport={"width": 1440, "height": 900})
    page.errors = []
    page.on("pageerror", lambda exc: page.errors.append(str(exc)))
    _keep_no_edits(page)
    page.add_init_script(f"({RECORD})()")
    held = []
    page.route(FONTS, held.append)
    # a held font delays the load event, so wait for the document alone
    page.goto(url, wait_until="domcontentloaded")
    page.wait_for_selector(".actions button.refine")
    return page, held


def _standing(page, where: str) -> list[dict]:
    return page.evaluate(STANDING, where)


def _release(page, held: list) -> None:
    """Let every held font through and wait until the page has them."""
    page.unroute(FONTS)
    for route in held:
        route.continue_()
    page.wait_for_function("document.fonts.status === 'loaded'")
    page.evaluate("document.fonts.ready.then(() => null)")
    _frames(page, 4)


def _check(page, held, where: str) -> None:
    """Canvas ``where`` drew while its face was held, and all it shows is in its face once released."""
    first = _standing(page, where)
    assert held, "no font file was requested, so nothing was held back"
    assert first and not any(d["inFace"] for d in first), first[:3]
    _release(page, held)
    after = _standing(page, where)
    assert after, f"{where!r} shows no text once its face arrived"
    stale = [d for d in after if not d["inFace"]]
    assert not stale, f"{where!r} still shows text drawn before its face arrived: {stale[:3]}"
    assert page.errors == []


def test_the_patterns_axis_numbers_are_drawn_again_in_plex_mono(browser, gui):  # noqa: F811
    url, _client = gui
    page, held = _held_page(browser, url)
    try:
        page.wait_for_function(
            "window.__drawn.some(d => d.where === 'chart' && d.family === 'IBM Plex Mono')")
        _check(page, held, "chart")
    finally:
        page.close()


def test_the_background_canvas_draws_its_numbers_again_in_the_pages_face(browser, gui):  # noqa: F811
    url, _client = gui
    page, held = _held_page(browser, url)
    try:
        # the curve comes first and its band after it, and each draws the canvas.
        # The band is waited for, or its draw could stand in for the font's
        with page.expect_response(lambda r: r.url.endswith("/api/background")) as band:
            page.locator("section.graphs .tabs").get_by_role("tab", name="Background", exact=True).click()
        band.value.finished()
        _frames(page, 4)
        label = page.locator("section.graphs canvas[aria-label^='The background curve']").get_attribute("aria-label")
        page.wait_for_function("w => window.__drawn.some(d => d.where === w)", arg=label)
        _check(page, held, label)
    finally:
        page.close()
