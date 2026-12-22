"""WP-1461: the inks the GUI's Pattern graph paints, read in chromium.

jsdom has no canvas, so the component tests assert the chart over a stand-in
that records what each pane was asked to show (``gui/src/test-uplot.ts``).
This file asks the browser instead. It drove the first page's pattern panel
until the swap, and the Pattern graph since (WP-2378). An init script
records the style of every stroke and fill on each canvas at the moment it is
made, which is the ink on the canvas rather than the ink a series was handed:
under plotly a tick row declared one colour and painted another (WP-1438). The
script is ``test_watch_browser.py``'s, which reads the watcher's picture the
same way.

Driven through playwright, which is not a dependency, so the module skips where
the package or a cached chromium is missing, as its two siblings do. That
includes CI.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from rietx.gui import GuiSession
from tests.test_gui_server import Client, _project, _start, _wait_idle

playwright = pytest.importorskip("playwright")
from playwright.sync_api import sync_playwright  # noqa: E402

# every stroke and fill on every canvas, with the style it was made in
from tests.test_watch_browser import RECORD, _chromium  # noqa: E402

#: The panel's plot tokens, each normalised the way a canvas normalises a
#: colour it is given, so a token and a recorded style compare as strings.
TOKENS = """() => {
  const ctx = document.createElement("canvas").getContext("2d"), style = getComputedStyle(document.body);
  const out = {};
  for (const name of ["obs", "calc", "bkg", "diff", "zero", "mask", "peak", "peakfit"]) {
    ctx.fillStyle = "#000000";
    ctx.fillStyle = style.getPropertyValue(`--plot-${name}`).trim();
    out[name] = ctx.fillStyle;
  }
  ctx.fillStyle = style.getPropertyValue("--muted").trim();
  out.edge = ctx.fillStyle;
  return out;
}"""

#: What each of the Pattern graph's three panes painted since the record was
#: last cleared, as sets of [op, style, dashed, alpha]. The panes stand top to
#: bottom: the pattern, the residual, the reflection ticks.
PANES = """() => {
  const panes = [...document.querySelectorAll(".plot canvas")].map((c) => window.__canvasId(c));
  return panes.map((id) => window.__ink.filter((m) => m.canvas === id)
    .map((m) => [m.op, m.style, m.dash, m.alpha]));
}"""


@pytest.fixture(scope="module")
def gui(tmp_path_factory):
    """A project fitted over a 3° exclusion, served as ``rietx gui`` serves it."""
    from tests.test_project import _write_xye
    from tests.test_refine_synthetic import synthesize

    data = _write_xye(tmp_path_factory.mktemp("gui-browser-data") / "synth.xye", synthesize())
    project = _project(tmp_path_factory.mktemp("gui-browser") / "sample.rex", data)
    session = GuiSession(project, state_dir=tmp_path_factory.mktemp("gui-browser-state"))
    httpd = _start(session)
    client = Client(httpd.server_address[1])
    assert client.post("/api/project", {"excluded_regions": [[13.0, 16.0]]})[0] == 200
    status, run = client.post("/api/run", {"kind": "stage", "stage": {
        "name": "scale", "turn_on": ["phases.*.scale"], "max_iter": 5}})
    assert status == 200, run
    _wait_idle(client)
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}/", client
    finally:
        httpd.shutdown()


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        try:
            handle = p.chromium.launch(executable_path=_chromium() or None)
        except Exception as exc:  # noqa: BLE001 - any launch failure is a skip
            pytest.skip(f"no chromium to drive: {exc}")
        yield handle
        handle.close()


@pytest.fixture
def page(browser, gui):
    url, _ = gui
    page = browser.new_page(viewport={"width": 1300, "height": 900})
    errors: list[str] = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.add_init_script(RECORD)
    page.goto(url)
    page.wait_for_function("document.querySelectorAll('.plot canvas').length >= 3")
    _frames(page)
    yield page
    page.close()
    assert not errors, errors


def _frames(page, n: int = 3) -> None:
    """Wait ``n`` animation frames, which is when a paint has happened, never a timer."""
    page.evaluate("n => new Promise(r => { const f = k => k ? requestAnimationFrame(() => f(k - 1)) : r(); f(n); })", n)


def _has(marks, op, style, *, dash=None, alpha=None) -> bool:
    return any(m[0] == op and m[1] == style and (dash is None or m[2] == dash)
               and (alpha is None or abs(m[3] - alpha) < 1e-6) for m in marks)


def test_each_curve_is_painted_in_its_own_token(page):
    """The observed points, the model, the background, the residual and its zero
    line, the masked channels and the protocol's shading, each in the token the
    theme gives it. A series handed one colour and painted in another is the
    WP-1438 defect, and only the canvas can show it."""
    ink = page.evaluate(TOKENS)
    main, resid, ticks = page.evaluate(PANES)

    # the observed pattern, the model and the background are stroked lines
    assert _has(main, "stroke", ink["obs"], dash=False, alpha=1)
    assert _has(main, "stroke", ink["calc"], dash=False)
    assert _has(main, "stroke", ink["bkg"], dash=True)
    # the masked channels are the edge's ink, recessive
    assert _has(main, "stroke", ink["edge"], alpha=0.45)
    assert _has(resid, "stroke", ink["diff"], dash=False)
    assert _has(resid, "stroke", ink["zero"])
    # one phase takes the observed points' neutral, not the first phase colour
    assert _has(ticks, "fill", ink["obs"])
    # the exclusion: a wash and its two dotted edges, in every pane
    for pane in (main, ticks, resid):
        assert _has(pane, "fillRect", ink["mask"])
        assert _has(pane, "stroke", ink["edge"], dash=True)


def test_the_pointers_line_is_solid_in_the_pages_ink(page):
    """The line under the pointer carries no quantity, so it is chrome (WP-1213).
    uPlot draws it dashed in #607d8b, which is the dotted edge an excluded region
    leaves, near enough that the pointer drew a protocol boundary."""
    main = page.locator(".plot .u-over").first.bounding_box()
    page.mouse.move(main["x"] + main["width"] / 2, main["y"] + main["height"] / 2)
    _frames(page)
    line = page.evaluate("""() => {
      const probe = document.createElement("i");
      probe.style.color = getComputedStyle(document.body).getPropertyValue("--fg");
      document.body.appendChild(probe);
      const fg = getComputedStyle(probe).color;
      probe.remove();
      return [...document.querySelectorAll(".plot .u-cursor-x")].map((el) => {
        const s = getComputedStyle(el);
        return [s.borderRightStyle, s.borderRightColor === fg, s.display];
      });
    }""")
    # one per pane, all three shown at the pointer by the cursor sync
    assert line == [["solid", True, "block"]] * 3


def test_the_peak_layer_is_painted_in_its_own_ink_while_the_workflow_is_up(page, gui):
    """The markers of the picked lines (WP-1210), which the Pattern graph draws
    while the peaks-and-indexing workflow is up and at no other time (R6,
    WP-2240)."""
    _, client = gui
    assert client.post("/api/peaks", {})[0] == 200
    page.reload()
    page.wait_for_function("document.querySelectorAll('.plot canvas').length >= 3")
    _frames(page)
    ink = page.evaluate(TOKENS)
    main, _, _ = page.evaluate(PANES)
    assert not _has(main, "fill", ink["peak"])

    page.evaluate("window.__ink.length = 0")
    page.locator("button.mbtn.wf").click()
    page.get_by_role("menuitemradio", name="Peaks and indexing", exact=True).click()
    page.wait_for_function(PEAK_INK, arg=ink["peak"])
    main, _, _ = page.evaluate(PANES)
    assert _has(main, "fill", ink["peak"])


#: Whether the pattern pane has painted a fill in ``style`` since the record was cleared.
PEAK_INK = """(style) => {
  const id = window.__canvasId(document.querySelector(".plot canvas"));
  return window.__ink.some((m) => m.canvas === id && m.op === "fill" && m.style === style);
}"""


def _plot_menu(page):
    """The Pattern graph's context menu, opened by a real right-click on the plot."""
    box = page.locator(".plot .u-over").first.bounding_box()
    page.mouse.click(box["x"] + box["width"] * 0.6, box["y"] + box["height"] * 0.3, button="right")
    menu = page.locator('[role=menu][aria-label="Plot"]')
    menu.wait_for()
    return menu


def _item(menu, label: str):
    """A menu row whose words start with ``label``; a row may carry its key after."""
    return menu.locator("[role^=menuitem]").filter(has_text=re.compile(r"^\s*" + re.escape(label)))


def test_the_pattern_exports_as_drawn_and_fetches_svgcanvas_only_then(page):
    """D6 on the Pattern graph. svgcanvas is a chunk of its own, fetched on the
    first SVG and not at boot, and the table copied is the fit's channels in
    view with the residual the graph is drawing."""
    asked: list[str] = []
    page.on("request", lambda r: asked.append(r.url))
    page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    assert not [u for u in asked if "svgcanvas" in u]
    menu = _plot_menu(page)
    with page.expect_download() as download:
        _item(menu, "Save as SVG").click()
    assert download.value.suggested_filename == "pattern.svg"
    assert [u for u in asked if u.endswith("/assets/vendor-svgcanvas.js")]
    svg = Path(download.value.path()).read_text(encoding="utf-8")
    assert svg.count("<svg") >= 1
    _item(_plot_menu(page), "Copy data").click()
    page.wait_for_function("navigator.clipboard.readText().then((t) => t.length > 0)")
    head = page.evaluate("navigator.clipboard.readText()").splitlines()[0]  # \r\n on Windows
    assert head.split("\t")[:3] == ["two_theta", "y_obs", "excluded"]


#: A colour laid over another, and the other, as relative luminances (WCAG 2.x).
_LUMINANCE = """
([over, under]) => {
  const rgba = (css) => {
    const c = document.createElement("canvas").getContext("2d");
    c.fillStyle = "#000"; c.fillStyle = css;               // the browser parses it
    c.fillRect(0, 0, 1, 1);
    const d = c.getImageData(0, 0, 1, 1).data;
    return [d[0], d[1], d[2], d[3] / 255];
  };
  const lin = (v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
  const lum = ([r, g, b]) => 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b);
  const top = rgba(over), bottom = rgba(under);
  const laid = bottom.slice(0, 3).map((b, i) => top[i] * top[3] + b * (1 - top[3]));
  return [lum(laid), lum(bottom)];
}
"""


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_a_drag_shows_its_box_on_either_theme(browser, gui, scheme):
    """uPlot fills the box black at 7 %, which a dark plot hides (found 2026-12-20).

    The box is held mid-drag and its fill laid over the plot's own background,
    as a WCAG contrast ratio.  The old fill gave 1.17 on light, which people
    saw, and 1.02 on dark, which they did not; the new one gives about 1.24 and
    1.30 (measured 2026-12-20).
    """
    url, _ = gui
    page = browser.new_page(viewport={"width": 1300, "height": 900}, color_scheme=scheme)
    try:
        page.goto(url)
        page.wait_for_function("document.querySelectorAll('.plot canvas').length >= 3")
        _frames(page)
        over = page.locator(".plot .u-over").first.bounding_box()
        y = over["y"] + over["height"] / 2
        page.mouse.move(over["x"] + over["width"] * 0.3, y)
        page.mouse.down()
        page.mouse.move(over["x"] + over["width"] * 0.6, y, steps=5)
        _frames(page)
        fill, under = page.evaluate("""() => {
          const s = [...document.querySelectorAll('.plot .u-select')]
            .find(e => e.getBoundingClientRect().width > 0);
          let e = s.parentElement, bg = 'rgba(0, 0, 0, 0)';
          while (e && /rgba\\(0, 0, 0, 0\\)|transparent/.test(bg)) {
            bg = getComputedStyle(e).backgroundColor; e = e.parentElement; }
          return [getComputedStyle(s).backgroundColor, bg];
        }""")
        page.mouse.up()
        laid, bottom = page.evaluate(_LUMINANCE, [fill, under])
        laid, bottom = max(laid, bottom), min(laid, bottom)
        assert (laid + 0.05) / (bottom + 0.05) > 1.1, (scheme, fill, under)
    finally:
        page.close()
