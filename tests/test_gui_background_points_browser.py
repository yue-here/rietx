"""Editing and zooming the Background graph with a real mouse (WP-2431).

An edit takes some tens of milliseconds to land and its band a compile, and a
person goes on working meanwhile. So every click counts, in order; ⌘Z takes back
the edit it follows, however soon it is pressed and wherever in the window the
edit was made; and the curve is drawn before its band. No test here times
anything: each asserts an order, or what stands at the end.

Every click is a mouse click and every key a keyboard press
(gui-checks-use-real-clicks). Skips where playwright or a chromium is missing.
"""

from __future__ import annotations

import pytest

pytest.importorskip("playwright")

from tests.test_gui_edit_in_flight_browser import (  # noqa: E402
    BISO,
    Held,
    _apply,
    _rows,
    _type,
)
from tests.test_gui_inventory_browser import (  # noqa: E402
    _open,
    _serve,
    _wait_idle,
    browser,  # noqa: F401 - the shared fixture
)
from tests.test_gui_layout_browser import _choose  # noqa: E402

pytestmark = pytest.mark.xdist_group("gui-background-points")

#: what the graph's canvas drew last: points (`n`), ghosts (`g`), whether a band
#: was filled, and the curve, as the 2θ-weighted sum of its line's heights
PAINT = """
window.frames_ = [];
const C = CanvasRenderingContext2D.prototype;
const mine = (c) => c.canvas.getAttribute?.('aria-label')?.startsWith('The background curve');
const wrap = (name, note) => {
  const was = C[name];
  C[name] = function (...a) { if (mine(this)) note(this, a); return was.apply(this, a); };
};
wrap('clearRect', () => window.frames_.push({ n: 0, g: 0, line: 0, fills: 0 }));
wrap('arc', (c, a) => { if (a[2] === 5) window.frames_.at(-1)[c.getLineDash().length ? 'g' : 'n']++; });
wrap('lineTo', (c, a) => { if (window.frames_.length) window.frames_.at(-1).line += a[1] * (1 + a[0] / 1000); });
"""


@pytest.fixture(scope="module")
def served(tmp_path_factory):
    httpd, client = _serve(tmp_path_factory, "background-points", phases=1, region=False,
                           fit={"kind": "fit"})
    try:
        yield httpd.link, client
    finally:
        httpd.shutdown()


@pytest.fixture
def page(browser, served):  # noqa: F811
    link, client = served
    page = _open(browser, link)
    page.asked = []
    page.on("request", lambda q: "/api/" in q.url and "/api/events" not in q.url
            and page.asked.append(q.url))
    for done in ("requestfinished", "requestfailed"):
        page.on(done, lambda q: q.url in page.asked and page.asked.remove(q.url))
    page.add_init_script(PAINT)
    page.reload()
    page.wait_for_selector(".legend .gut")
    page.locator("section.graphs .tabs").get_by_role("tab", name="Background", exact=True).click()
    page.wait_for_selector('.bggraph .gctl [aria-label^="Type"]', state="attached")
    if not _points(client):
        with page.expect_response(lambda r: r.url.endswith("/api/background")):
            _choose(page, "Type", "Manual")
    page.wait_for_selector('[aria-label="Curve"]')
    _quiet(page)
    yield page
    page.unroute_all(behavior="ignoreErrors")
    errors = page.errors
    page.close()
    _wait_idle(client)
    assert not errors, errors


def _points(client) -> list[float]:
    return client.get("/api/instrument")[1]["instrument"]["background"].get("two_theta", [])


def _head(client) -> str:
    return client.get("/api/history")[1]["head"]


def _quiet(page) -> None:
    """No request on its way for half a second, so what each brought is drawn."""
    still = 0
    for _ in range(300):
        page.wait_for_timeout(100)
        still = 0 if page.asked else still + 1
        if still == 5:
            return
    raise AssertionError(f"still waiting for {page.asked}")


def _drawn(page) -> dict:
    return page.evaluate("window.frames_.at(-1)")


def _at(page, fx: float, fy: float) -> tuple[float, float]:
    box = page.locator(".bggraph .plot").bounding_box()
    return box["x"] + 52 + fx * (box["width"] - 62), box["y"] + 8 + fy * (box["height"] - 30)


def _click(page, fx: float, fy: float) -> None:
    page.mouse.move(*_at(page, fx, fy))
    page.mouse.down()
    page.mouse.up()


def _undo(page) -> None:
    page.keyboard.press("ControlOrMeta+z")


def test_six_quick_clicks_place_six_points(page, served):
    before = _points(served[1])
    for k in range(6):
        _click(page, 0.09 + 0.125 * k, 0.4)  # clear of the points it starts with
    _quiet(page)
    after = _points(served[1])
    assert len(after) == len(before) + 6 and set(before) <= set(after)
    assert after == sorted(after)
    assert _drawn(page)["n"] == len(after)


@pytest.mark.parametrize("wait", [0, 20, 50])
def test_an_undo_right_after_a_click_takes_that_point_back(page, served, wait):
    """The press reaches the page while the point is on its way. It used to
    take back the step before it."""
    client = served[1]
    before, head, shown = _points(client), _head(client), _drawn(page)["n"]
    _click(page, 0.31 + wait / 1000, 0.6)
    page.wait_for_timeout(wait)
    _undo(page)
    _quiet(page)
    assert (_points(client), _head(client)) == (before, head)
    assert _drawn(page)["n"] == shown and _drawn(page)["g"] == 0


def test_two_clicks_and_two_undos_pressed_ahead_cancel(page, served):
    client = served[1]
    before, head = _points(client), _head(client)
    _click(page, 0.33, 0.6)
    _click(page, 0.47, 0.6)
    _undo(page)
    _undo(page)
    _quiet(page)
    assert (_points(client), _head(client)) == (before, head)


def test_an_undo_waits_for_an_apply_too(page, served):
    """The same wait, for an edit made in another panel: a value applied in
    Parameters, its answer held back while ⌘Z is pressed."""
    client = served[1]
    was, head = _rows(client)[BISO]["value"], _head(client)
    _type(page, BISO, "0.77")
    held = Held(page, "**/api/params", "PATCH", answered=True)
    _apply(page)
    held.wait()
    assert _rows(client)[BISO]["value"] == 0.77
    _undo(page)
    page.wait_for_timeout(200)
    held.release()
    _quiet(page)
    assert (_rows(client)[BISO]["value"], _head(client)) == (was, head)


def test_the_curve_is_drawn_before_its_band_and_never_with_an_old_one(page, served):
    """The request for the band is held, so what is on screen meanwhile is the
    curve alone: moved, its point drawn, and no band of the curve before it."""
    band = page.locator('.bggraph [aria-label="Band"], .mbtn[aria-label^="Band"]').first
    assert band.count()
    before = _drawn(page)
    held = Held(page, "**/api/background*", "GET", answered=False,
                only=lambda r: "band=0" not in r.url)
    _click(page, 0.4, 0.3)
    held.wait()
    alone = _drawn(page)
    assert alone["n"] == before["n"] + 1 and alone["line"] != before["line"]
    held.release()
    _quiet(page)
    whole = _drawn(page)
    # the band is two more lines across the plot
    assert whole["n"] == alone["n"] and whole["line"] != alone["line"]
    _undo(page)
    _quiet(page)


def test_a_point_shows_on_the_press_before_any_request(page, served):
    before = _drawn(page)["n"]
    page.mouse.move(*_at(page, 0.36, 0.5))
    page.mouse.down()
    page.wait_for_timeout(100)
    assert _drawn(page)["n"] == before + 1
    # Esc backs out of the press, and nothing is placed
    page.keyboard.press("Escape")
    page.mouse.up()
    _quiet(page)
    assert _drawn(page)["n"] == before


def test_a_click_on_the_graph_takes_the_focus_from_a_text_field(page, served):
    client = served[1]
    before, head = _points(client), _head(client)
    page.locator("#param-filter").click()
    assert page.evaluate("document.activeElement.id") == "param-filter"
    _click(page, 0.62, 0.6)
    assert page.evaluate("document.activeElement.id") != "param-filter"
    _undo(page)
    _quiet(page)
    assert (_points(client), _head(client)) == (before, head)


def _ticks(page) -> str:
    """The view, read off the point marks: a zoom moves them."""
    return page.evaluate("JSON.stringify(window.frames_.at(-1))")


def test_a_drag_zooms_and_the_zoom_outlives_an_edit(page, served):
    client = served[1]
    show = page.locator(".bggraph").get_by_role("button", name="Show all")
    before, head = _points(client), _head(client)
    assert not show.count()
    page.mouse.move(*_at(page, 0.3, 0.55))
    page.mouse.down()
    page.mouse.move(*_at(page, 0.4, 0.7), steps=4)
    page.mouse.move(*_at(page, 0.55, 0.95), steps=4)
    page.mouse.up()
    _quiet(page)
    # a drag from empty space places nothing
    assert _points(client) == before and show.is_visible()
    lo, hi = before[0], before[-1]
    _click(page, 0.5, 0.5)
    _quiet(page)
    placed = [t for t in _points(client) if t not in before]
    # the middle of the view is the middle of the box, 0.425 of the pattern
    assert len(placed) == 1
    assert placed[0] == pytest.approx(lo + 0.425 * (hi - lo), abs=0.01 * (hi - lo))
    assert show.is_visible()
    _undo(page)
    _quiet(page)
    assert (_points(client), _head(client)) == (before, head) and show.is_visible()
    # the wheel zooms 2θ about the pointer, and Shift-wheel pans
    zoomed = _ticks(page)
    page.mouse.wheel(0, -300)
    page.wait_for_timeout(200)
    closer = _ticks(page)
    assert closer != zoomed
    page.keyboard.down("Shift")
    page.mouse.wheel(0, 200)
    page.keyboard.up("Shift")
    page.wait_for_timeout(200)
    assert _ticks(page) != closer
    show.click()
    assert not show.count() and _points(client) == before


def test_a_double_click_shows_everything_and_leaves_no_point(page, served):
    client = served[1]
    show = page.locator(".bggraph").get_by_role("button", name="Show all")
    before, head = _points(client), _head(client)
    page.mouse.move(*_at(page, 0.5, 0.5))
    page.mouse.wheel(0, -600)
    page.wait_for_timeout(200)
    assert show.is_visible()
    page.mouse.dblclick(*_at(page, 0.45, 0.45))
    _quiet(page)
    assert not show.count()
    assert (_points(client), _head(client)) == (before, head)


def test_a_drag_on_a_point_moves_it_while_zoomed(page, served):
    client = served[1]
    _click(page, 0.5, 0.5)
    _quiet(page)
    before = _points(client)
    x, y = _at(page, 0.5, 0.5)
    page.mouse.move(x, y)
    page.mouse.wheel(0, -500)
    page.wait_for_timeout(200)
    # 2θ zooms about the pointer and the height is framed again, so the point
    # is still in this column, higher or lower
    for down in range(0, 700, 4):
        y = _at(page, 0.5, 0)[1] + down
        page.mouse.move(x, y)
        if page.evaluate("document.querySelector('.bggraph .plot').classList.contains('onmark')"):
            break
    page.mouse.down()
    page.mouse.move(x + 30, y + 12, steps=5)
    page.mouse.up()
    _quiet(page)
    after = _points(client)
    assert len(after) == len(before) and sum(a != b for a, b in zip(before, after, strict=True)) == 1
    assert page.locator(".bggraph").get_by_role("button", name="Show all").is_visible()


def test_a_double_click_whose_first_click_was_refused_takes_nothing_back(page, served):
    """Two points cannot share a 2θ, so a click above one places nothing. The
    double-click must not then take back the edit before it."""
    client = served[1]
    _click(page, 0.56, 0.7)
    _quiet(page)
    before, head = _points(client), _head(client)
    _click(page, 0.56, 0.2)
    page.wait_for_timeout(150)  # the refusal is back, and the two are still a double-click
    _click(page, 0.56, 0.2)
    _quiet(page)
    assert (_points(client), _head(client)) == (before, head)


def test_points_placed_just_before_a_refine_are_steps_of_their_own(page, served):
    """Refine waits for the points on their way. ⌘Z then takes the run back and
    leaves the points, and the next one takes a single point."""
    client = served[1]
    before = _points(client)
    # a slow server, so all three are still on their way at the press
    page.evaluate("""() => { const was = window.fetch;
      window.fetch = async (path, init) => {
        if (path === '/api/instrument') await new Promise((done) => setTimeout(done, 250));
        return was(path, init);
      }; }""")
    for fx in (0.31, 0.43, 0.67):
        _click(page, fx, 0.5)
    with page.expect_response(lambda r: r.url.endswith("/api/run"), timeout=60000):
        page.get_by_role("button", name="Refine ticked", exact=True).click()
    _wait_idle(client)
    _quiet(page)
    placed = _points(client)
    assert len(placed) == len(before) + 3
    _undo(page)
    _quiet(page)
    assert _points(client) == placed
    _undo(page)
    _quiet(page)
    assert len(_points(client)) == len(before) + 2


def test_a_drag_that_comes_back_to_its_start_zooms_nothing(page, served):
    before = _points(served[1])
    page.mouse.move(*_at(page, 0.6, 0.2))
    page.mouse.down()
    page.mouse.move(*_at(page, 0.7, 0.4), steps=4)
    page.mouse.move(*_at(page, 0.6, 0.2), steps=4)
    page.mouse.up()
    _quiet(page)
    assert not page.locator(".bggraph").get_by_role("button", name="Show all").count()
    assert _points(served[1]) == before


def test_a_height_is_held_only_once_the_points_on_their_way_are_numbered(page, served):
    """A hold names a point by its place in the list, and a point placed to its
    left moves it one place along."""
    client = served[1]
    at = len(_points(client))
    _click(page, 0.95, 0.3)
    _quiet(page)
    held = page.locator(".bggraph .selbar").get_by_role("button", name="Held", exact=True)
    edit = Held(page, "**/api/instrument", "PATCH", answered=False)
    _click(page, 0.22, 0.6)
    edit.wait()
    _click(page, 0.95, 0.3)
    assert held.is_visible() and held.is_disabled()
    edit.release()
    _quiet(page)
    assert held.is_enabled() and len(_points(client)) == at + 2
