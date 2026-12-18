"""WP-2253: a canvas at ``/next`` draws its text again once a web font arrives.

The page sets its words in Instrument Sans and its numbers in IBM Plex Mono,
both served by the app. A canvas names its face in ``ctx.font``, and a face
still loading draws in a fallback. Nothing repaints a canvas when the face
arrives, so on a fresh load the pattern's axis numbers stayed in a narrower
fallback monospace until a resize redrew them.

This file holds every font file back, opens the page, and waits for a canvas
to draw its text while its face is held. It then lets the fonts through and
asks whether that canvas drew its text again after its face arrived. What was
drawn is read off the context itself: each ``fillText`` records the context's
font at the call, and each ``loadingdone`` event the faces it finished, so a
draw is in its face when a load of its first family ended before it.
``document.fonts.check`` cannot say this: chromium answered true for a held
Instrument Sans.

Driven through playwright, with a real click for the Background tab. Skips
without playwright, as every browser file does, so CI never runs it.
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

#: Every ``fillText`` of some text on a 2D canvas, with the context's font, its
#: first family and when, and every finished font load with its families and
#: when. ``where`` names the canvas: ``chart`` for the pattern's uPlot panes,
#: else the canvas's label.
RECORD = """() => {
  window.__drawn = [];
  window.__loaded = [];
  document.fonts.addEventListener("loadingdone", (e) => window.__loaded.push(
    { t: performance.now(), families: e.fontfaces.map((f) => f.family.replace(/["']/g, "")) }));
  const fill = CanvasRenderingContext2D.prototype.fillText;
  CanvasRenderingContext2D.prototype.fillText = function (text, ...rest) {
    const cv = this.canvas;
    const where = cv.closest?.(".uplot") ? "chart" : cv.getAttribute?.("aria-label") || "";
    const family = this.font.replace(/^.*?px\\s+/, "").split(",")[0].replace(/["']/g, "").trim();
    if (String(text).trim()) window.__drawn.push({ where, font: this.font, family, text: String(text), t: performance.now() });
    return fill.call(this, text, ...rest);
  };
}"""

#: Each draw on canvas ``w`` from index ``n`` on, with ``inFace`` true where a
#: load of its family had finished before it.
DRAWN = """([n, w]) => window.__drawn.slice(n).filter((d) => d.where === w).map((d) => ({ ...d,
  inFace: window.__loaded.some((l) => l.t <= d.t && l.families.includes(d.family)) }))"""

FONTS = "**/fonts/*.woff2"


@pytest.fixture(scope="module")
def gui(tmp_path_factory):
    """A project with one fitted stage, served as ``rietx gui`` serves it."""
    httpd, client = _serve(tmp_path_factory, "fonts")
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}/next", client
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


def _drawn(page, where: str, since: int = 0) -> list[dict]:
    return page.evaluate(DRAWN, [since, where])


def _release(page, held: list) -> int:
    """Let every held font through, wait until the page has them, and return how many draws came before."""
    before = page.evaluate("window.__drawn.length")
    page.unroute(FONTS)
    for route in held:
        route.continue_()
    page.wait_for_function("document.fonts.status === 'loaded'")
    page.evaluate("document.fonts.ready.then(() => null)")
    _frames(page, 4)
    return before


def _check(page, held, where: str) -> None:
    """Canvas ``where`` drew while its face was held, then again in its face once released."""
    first = _drawn(page, where)
    assert held, "no font file was requested, so nothing was held back"
    assert first and not any(d["inFace"] for d in first), first[:3]
    before = _release(page, held)
    after = _drawn(page, where, before)
    assert after, f"{where!r} drew nothing once its face arrived, so its text stays in the fallback"
    assert all(d["inFace"] for d in after), [d for d in after if not d["inFace"]][:3]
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
        page.locator("section.graphs .tabs").get_by_role("tab", name="Background", exact=True).click()
        label = page.locator("section.graphs canvas[aria-label^='The background curve']").get_attribute("aria-label")
        page.wait_for_function("w => window.__drawn.some(d => d.where === w)", arg=label)
        _check(page, held, label)
    finally:
        page.close()
