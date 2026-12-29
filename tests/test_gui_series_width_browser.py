"""WP-2411: the width a series' graphs open with, and their words at the floor.

The Series workflow opened its graphs at 443 px in a 1228 px window, because the
model panel took the width the Parameters table asked for. The Map needs 668.
Every press is a real click, and a cut is ink outside the box that clips it.

Driven through playwright, which is not a dependency, so the module skips where
the package or a cached chromium is missing.
"""

from __future__ import annotations

import pytest

from rietx.gui import GuiSession
from tests.test_gui_server import Client, _project, _start, _wait_idle

playwright = pytest.importorskip("playwright")
from playwright.sync_api import sync_playwright  # noqa: E402

from tests.test_gui_layout_browser import CUT, FORMS, _frames, _open_next  # noqa: E402
from tests.test_watch_browser import _chromium  # noqa: E402

pytestmark = pytest.mark.xdist_group("series-width")

#: The widths of WP-2411's table: the graphs' need, and the run table's least and whole.
WIDTHS = {"reading": (696, 546, 790), "default": (668, 516, 745), "compact": (640, 487, 701)}

#: The last numbers written under each canvas, by its x axis's centred text.
TEXTS = """(() => {
  const C = CanvasRenderingContext2D.prototype, write = C.fillText, clear = C.clearRect;
  C.clearRect = function (...a) { this.canvas.__x = []; return clear.apply(this, a); };
  C.fillText = function (t, ...a) {
    if (this.textAlign === 'center') (this.canvas.__x ??= []).push(t);
    return write.call(this, t, ...a);
  };
})()"""

#: Each word of the shown graph's titles and axis name that a box clips. A graph's
#: title may give way with an ellipsis after its name, and says the whole on hover
#: (`gui/STYLE.md`, Yue 2026-11-09).
CLIPPED = """() => {
  const out = [], pane = document.querySelector('section.graphs');
  const words = document.createTreeWalker(pane, NodeFilter.SHOW_TEXT);
  while (words.nextNode()) {
    const n = words.currentNode, el = n.parentElement;
    if (!n.data.trim() || !el.checkVisibility() || !el.closest('.gtitle, figcaption, .xlabel')) continue;
    const title = el.closest('.gtitle');
    if (title && el.tagName !== 'B' && getComputedStyle(title).textOverflow === 'ellipsis'
        && title.title.includes(n.data.trim())) continue;
    const r = document.createRange();
    r.selectNodeContents(n);
    const ink = r.getBoundingClientRect();
    for (let b = el; b && b !== document.body; b = b.parentElement) {
      if (getComputedStyle(b).overflowX === 'visible') continue;
      const box = b.getBoundingClientRect();
      if (ink.left < box.left - 0.5 || ink.right > box.right + 0.5) { out.push(n.data.trim()); break; }
    }
  }
  return out;
}"""


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        try:
            handle = p.chromium.launch(executable_path=_chromium() or None)
        except Exception as exc:  # noqa: BLE001 - any launch failure is a skip
            pytest.skip(f"no chromium to drive: {exc}")
        yield handle
        handle.close()


@pytest.fixture(scope="module")
def ramp(tmp_path_factory):
    """Three patterns of a temperature ramp, walked both ways."""
    from tests.test_gui_series_store import SERIES_PLAN
    from tests.test_project import _write_xye
    from tests.test_sequential import A0, RAMP, _simulate

    root = tmp_path_factory.mktemp("series-width")
    files = [_write_xye(root / f"fap_{t:03d}C.xye", _simulate(A0 * (1 + RAMP * i), seed=300 + i))
             for i, t in enumerate((25, 350, 700))]
    session = GuiSession(_project(root / "ramp.rex", files[0]), state_dir=root / "state")
    httpd = _start(session)
    try:
        client = Client(httpd.server_address[1], httpd.key.value)
        patterns = []
        for path, t in zip(files, (25.0, 350.0, 700.0), strict=True):
            status, staged = client.upload("pattern", path.read_bytes(), filename=path.name)
            assert status == 200, staged
            patterns.append({"upload": staged["upload"], "x": t, "label": path.stem})
        status, setup = client.put("/api/series", {
            "patterns": patterns, "x_label": "Temperature (°C)", "direction": "both"})
        assert status == 200, setup
        status, run = client.post("/api/series/run", {"plan": SERIES_PLAN})
        assert status == 200, run
        _wait_idle(client)
        yield httpd.link, session
    finally:
        session.close()
        httpd.shutdown()


def _series(browser, url, width):
    page = _open_next(browser, url, width, script=TEXTS)
    page.locator("button.mbtn.wf").click()
    page.get_by_role("menuitemradio", name="Series", exact=True).click()
    page.locator("nav.steps button.step", has_text="Results").click()
    page.get_by_role("tab", name="Trends", exact=True).click()
    page.wait_for_selector(".trends figure canvas")
    _frames(page)
    return page


def _split(page) -> tuple[float, float]:
    return tuple(page.locator(f"section.{s}").bounding_box()["width"] for s in ("graphs", "model"))


def _cut(page) -> dict:
    """What each of the three graphs cuts, each opened by a click."""
    out = {}
    for name in ("Pattern", "Trends", "Map"):
        page.get_by_role("tab", name=name, exact=True).click()
        page.wait_for_function(
            "() => [...document.querySelectorAll('section.graphs .gtitle')]"
            ".some((e) => e.checkVisibility() && e.textContent.includes('fap_'))")
        _frames(page, 5)
        found = page.evaluate(CLIPPED) + page.evaluate(CUT)
        if found:
            out[name] = found
    return out


@pytest.mark.parametrize("density", list(WIDTHS))
@pytest.mark.parametrize("width", [1228, 1512])
def test_the_graphs_open_with_the_width_they_need(browser, ramp, width, density):
    """The graphs first, and the table the rest between its least and its whole."""
    url, session = ramp
    session.settings_patch({"ui": {"density": density}})
    need, least, whole = WIDTHS[density]
    page = _series(browser, url, width)
    graphs, model = _split(page)
    assert model == pytest.approx(min(max(width - need, least), whole), abs=1.5), (graphs, model)
    if width - need >= least:
        assert graphs >= need - 1
        assert _cut(page) == {}
        # the Map is up, and neither of its choices has folded into a menu
        assert set(page.evaluate(FORMS).values()) == {"buttons"}
    # another workflow opens as it did, and Series again as here
    for name, back in (("Refinement", False), ("Series", True)):
        page.locator("button.mbtn.wf").click()
        page.get_by_role("menuitemradio", name=name, exact=True).click()
        _frames(page)
        assert (_split(page)[1] == pytest.approx(model, abs=1.5)) == back, name
    assert not page.errors, page.errors
    page.close()


def test_the_split_follows_the_window_until_a_drag(browser, ramp):
    """A width a person dragged wins, and is kept for the next page."""
    url, session = ramp
    session.settings_patch({"ui": {"density": "default"}})
    page = _series(browser, url, 1512)
    page.set_viewport_size({"width": 1228, "height": 900})
    _frames(page)
    assert _split(page)[1] == pytest.approx(560, abs=1.5)
    try:
        grip = page.locator("section.model > .grip").first.bounding_box()
        x, y = grip["x"] + grip["width"] / 2, grip["y"] + 300
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(x - 60, y, steps=4)
        page.mouse.move(x - 120, y, steps=4)
        with page.expect_response(lambda r: r.url.endswith("/api/project")):
            page.mouse.up()
        dragged = _split(page)[1]
        assert dragged == pytest.approx(680, abs=4)
        page.set_viewport_size({"width": 1512, "height": 900})
        _frames(page)
        assert _split(page)[1] == pytest.approx(dragged, abs=1.5)
        page.close()
        page = _series(browser, url, 1512)
        assert _split(page)[1] == pytest.approx(dragged, abs=1.5)
    finally:
        session.project_patch({"ui": {"side_width": None}})
    assert not page.errors, page.errors
    page.close()


@pytest.mark.parametrize("density", list(WIDTHS))
def test_nothing_is_cut_in_the_narrowest_window(browser, ramp, density):
    """382 px: a title was clipped mid-letter, and the axis had one number."""
    url, session = ramp
    session.settings_patch({"ui": {"density": density}})
    page = _series(browser, url, 382)
    assert _cut(page) == {}
    page.get_by_role("tab", name="Trends", exact=True).click()
    _frames(page, 5)
    numbers = page.locator(".trends figure.last canvas").evaluate("(cv) => cv.__x")
    assert len(numbers) >= 2, numbers
    # a title on several lines leaves its panel the plot it had
    heights = page.locator(".trends canvas").evaluate_all("els => els.map((e) => e.clientHeight)")
    assert min(heights) >= 102, heights
    assert not page.errors, page.errors
    page.close()
