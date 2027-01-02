"""The axes hold every fit drawn over the last one (WP-2434).

The maintainer, 2026-12-28: "Compare mode should scale to both patterns—currently
both pattern and residual are cut off sometimes".  Each test compares a step whose
scale is 1.6 times the last fit's, so its peaks and its residual stood outside both
axes before.  What is measured is the ink: each stroke in the compared fit's colour,
against the plot area it is clipped to.

Skips without playwright, as every browser file does, so CI never runs it.
"""

from __future__ import annotations

import contextlib
import threading

import pytest

from rietx.gui import attach
from rietx.schemas.plan import PlanSpec, StageSpec

pytest.importorskip("playwright")

from playwright.sync_api import expect  # noqa: E402

from tests.test_gui_agent_browser import _fit_on_screen, _tab, window  # noqa: E402, F401
from tests.test_gui_agent_modes import fitted  # noqa: E402, F401
from tests.test_gui_history_browser import _view  # noqa: E402
from tests.test_gui_layout_browser import _drag, _frames, _until, browser  # noqa: E402, F401

pytestmark = pytest.mark.xdist_group("gui-agent")
SCALE = "phases.0.scale"

#: Records each stroke in the compared fit's ink with the area it is clipped to,
#: and each canvas's tick labels at its last draw, which say what its axes cover.
RECORD = """() => {
  const P = CanvasRenderingContext2D.prototype;
  const pen = document.createElement('canvas').getContext('2d');
  pen.strokeStyle = getComputedStyle(document.body).getPropertyValue('--plot-compare').trim();
  const ink = pen.strokeStyle;
  const wrap = (name, f) => { const was = P[name];
    P[name] = function (...a) { f(this, a); return was.apply(this, a); }; };
  window.__over = []; window.__labels = [];
  const pane = (c) => [...document.querySelectorAll('section.graphs canvas')].indexOf(c.canvas);
  wrap('rect', (c, a) => { c.__box = a; });
  wrap('beginPath', (c) => { c.__ys = []; });
  for (const n of ['moveTo', 'lineTo']) wrap(n, (c, a) => { (c.__ys ??= []).push(a[1]); });
  wrap('stroke', (c) => { if (c.strokeStyle === ink && c.__ys?.length && c.__box)
    window.__over.push({pane: pane(c), top: c.__box[1], bottom: c.__box[1] + c.__box[3],
                        high: Math.min(...c.__ys), low: Math.max(...c.__ys)}); });
  wrap('clearRect', (c) => { window.__labels = window.__labels.filter((l) => l[0] !== pane(c)); });
  wrap('fillText', (c, a) => window.__labels.push([pane(c), a[0]]));
}"""


def _taller(session, page) -> str:
    """A last fit on screen, and the node of a step 1.6 times as tall."""
    ref = session.project.refinement
    was = next(row.value for row in ref.parameters() if row.path == SCALE)
    ref.set_values({SCALE: 1.6 * was})
    node = session.project.history.head
    ref.set_values({SCALE: was})
    _fit_on_screen(session, page)
    page.evaluate(RECORD)
    return node


def _forget(page) -> None:
    page.evaluate("() => { __over.length = __labels.length = 0; }")


def _compare(page, node: str, on: bool = True) -> None:
    _tab(page)
    _view(page, "Table")
    button = page.locator(f'tr[data-node="{node}"]').get_by_role("button", name="Compare", exact=True)
    _forget(page)
    button.click()
    expect(button).to_have_attribute("aria-pressed", str(on).lower())
    _frames(page, 5)


def _graph(page, name: str) -> None:
    page.locator("section.graphs .tabs").get_by_role("tab", name=name, exact=True).click()


def _held(page, areas: int) -> None:
    """The other fit is in ``areas`` plot areas, and whole in each at its last stroke."""
    def last() -> list[dict]:
        return list({(s["pane"], s["top"]): s for s in page.evaluate("__over")}.values())
    _until(page, lambda: len(last()) >= areas, f"the other fit is in {areas} plot areas")
    _frames(page, 3)
    cut = [s for s in last() if s["high"] < s["top"] - 0.5 or s["low"] > s["bottom"] + 0.5]
    assert not cut, cut


def _labels(page, *panes: int) -> list[list[str]]:
    """What those panes' axes read, drawn since the last `_forget`."""
    got = [page.evaluate("p => [...new Set(__labels.filter((l) => l[0] === p).map((l) => l[1]))]", p)
           for p in panes]
    assert all(got), got
    return got


def _picture(page) -> bytes:
    """The main pane, with no pointer over it."""
    page.mouse.move(2, 2)
    _frames(page, 5)
    return page.locator("section.graphs .u-over").first.screenshot()


def test_the_pattern_graph_holds_the_compared_fit_and_its_residual(window):  # noqa: F811
    session, _, page = window
    node = _taller(session, page)
    _tab(page)
    _view(page, "Table")
    before = _picture(page)
    _compare(page, node)
    _held(page, 2)
    # its key takes it off the graph, and the axes go back with it
    key = page.locator(".legend button", has_text=node)
    _forget(page)
    key.click()
    _frames(page, 3)
    alone = _labels(page, 0, 1)
    _forget(page)
    key.click()
    _frames(page, 3)
    assert _labels(page, 0, 1) != alone
    _held(page, 2)
    _compare(page, node, on=False)
    assert _labels(page, 0, 1) == alone
    assert _picture(page) == before


def test_a_range_the_person_zoomed_is_kept(window):  # noqa: F811
    session, _, page = window
    node = _taller(session, page)
    over = page.locator("section.graphs .u-over").first.bounding_box()
    page.mouse.move(over["x"] + 0.3 * over["width"], over["y"] + 0.4 * over["height"])
    page.mouse.down()
    _forget(page)
    page.mouse.move(over["x"] + 0.5 * over["width"], over["y"] + 0.8 * over["height"], steps=8)
    page.mouse.up()
    _frames(page, 5)
    # the intensity a person zoomed to, and the 2θ at the foot
    zoomed = _labels(page, 0, 2)
    _compare(page, node)
    assert _labels(page, 0, 2) == zoomed
    _compare(page, node, on=False)
    assert _labels(page, 0, 2) == zoomed


def test_the_peaks_graph_holds_the_compared_fit_and_its_residual(window):  # noqa: F811
    session, _, page = window
    node = _taller(session, page)
    _graph(page, "Peaks")
    page.wait_for_selector(".peaksgraph figure")
    _compare(page, node)
    _held(page, 2 * page.locator(".peaksgraph figure").count())


def test_peak_shape_alone_holds_the_compared_fit(window):  # noqa: F811
    """It drew the last fit alone, and nothing said the other was left out (WP-2378)."""
    session, _, page = window
    node = _taller(session, page)
    _graph(page, "Peaks")
    page.wait_for_selector(".peaksgraph figure")
    page.locator(".peaksgraph").get_by_role("button", name="Peak shape alone", exact=True).click()
    _compare(page, node)
    _held(page, page.locator(".peaksgraph figure").count())


@pytest.mark.parametrize("compare", [False, True])
def test_a_preview_moves_neither_axis(window, compare):  # noqa: F811
    session, _, page = window
    node = _taller(session, page)
    _compare(page, node)
    if not compare:
        _compare(page, node, on=False)
    was = _labels(page, 0, 1)
    page.locator("section.model").get_by_role("tab", name="Interactive", exact=True).click()
    slider = page.locator("section.model .interactive .slider").filter(
        has=page.locator(f'button.pname[data-pop="{SCALE}"]'))
    _forget(page)
    _drag(page, slider.locator("input[type=range]"), 0.5, 0.9)
    expect(page.locator("section.graphs .gtitle").first).to_contain_text("Preview")
    _frames(page, 5)
    assert _labels(page, 0, 1) == was


@contextlib.contextmanager
def _agent_fitting(page, state, node: str):
    """An agent's copy that keeps fitting from ``node``, once its curve is on screen."""
    copy = attach(state_dir=state).copy_project()
    # it starts from the taller step, and frees nothing that brings it down
    copy.refinement.checkout(node)
    plan = PlanSpec(stages=[StageSpec(name="zero", turn_on=["instrument.zero_shift"])])
    done = threading.Event()

    def work():
        while not done.is_set():  # one fit is over before both graphs are read
            copy.refinement.set_values({"instrument.zero_shift": 0.05})
            copy.fit(plan=plan)

    fit = threading.Thread(target=work)
    fit.start()
    try:
        expect(page.locator(".legend")).to_contain_text("Agent's fit", timeout=60000)
        yield
    finally:
        done.set()
        fit.join(120)


def test_a_running_fit_is_held_on_both_graphs(window, monkeypatch):  # noqa: F811
    monkeypatch.setenv("RIETX_TELEMETRY", "1")
    session, state, page = window
    node = _taller(session, page)
    _tab(page)
    with _agent_fitting(page, state, node):
        _held(page, 2)
        _forget(page)
        _graph(page, "Peaks")
        page.wait_for_selector(".peaksgraph figure")
        figures = page.locator(".peaksgraph figure").count()
        _held(page, 2 * figures)
        page.locator(".peaksgraph").get_by_role("button", name="Peak shape alone", exact=True).click()
        _frames(page, 5)
        _forget(page)  # what the other view drew; the next curve to arrive draws again
        _held(page, figures)


#: Each canvas's strokes since it was last cleared, in order: the ink's token, and
#: whether it was dashed. An ink of no curve is left out.
ORDER = """() => {
  const P = CanvasRenderingContext2D.prototype;
  const pen = document.createElement('canvas').getContext('2d'), names = {};
  for (const name of ['obs', 'calc', 'diff', 'compare']) {
    pen.strokeStyle = getComputedStyle(document.body).getPropertyValue('--plot-' + name).trim();
    names[pen.strokeStyle] = name;
  }
  const clear = P.clearRect, stroke = P.stroke;
  P.clearRect = function (...a) { this.canvas.__strokes = []; return clear.apply(this, a); };
  P.stroke = function (...a) {
    const name = names[this.strokeStyle], all = (this.canvas.__strokes ??= []);
    const said = name + (name === 'compare' && this.getLineDash().length ? ' dashed' : '');
    if (name && all.at(-1) !== said) all.push(said);
    return stroke.apply(this, a);
  };
}"""


def test_a_running_fit_lies_under_the_last_fit_and_a_compared_step_over_it(window, monkeypatch):  # noqa: F811
    """`gui/STYLE.md` § Plots. Both views of the Peaks graph drew the running fit
    over the last one, where the Pattern graph drew it under (WP-2378)."""
    monkeypatch.setenv("RIETX_TELEMETRY", "1")
    session, state, page = window
    node = _taller(session, page)
    _compare(page, node)
    page.evaluate(ORDER)

    def drawn(where: str, *want: list[str]) -> None:
        def got() -> list[list[str]]:
            strokes = page.evaluate("s => [...document.querySelectorAll(s)].map((c) => c.__strokes ?? [])",
                                    f"section.graphs {where}")
            # another light-theme mark on the Pattern graph is drawn in the difference's grey
            return [[s for s in got if s in of] for got, of in zip(strokes, want, strict=False)]
        # the canvases are drawn again when the next curve arrives
        _until(page, lambda: all("compare dashed" in s for s in got()), f"the running fit is on {where}", timeout=60)
        assert got() == list(want)

    with _agent_fitting(page, state, node):
        # the main pane, then the residual pane
        drawn("canvas", ["compare dashed", "obs", "calc", "compare"], ["compare dashed", "diff", "compare"])
        _graph(page, "Peaks")
        page.wait_for_selector(".peaksgraph figure")
        figures = page.locator(".peaksgraph figure").count()
        drawn("figure canvas", *[["compare dashed", "obs", "calc", "compare",
                                              "compare dashed", "diff", "compare"]] * figures)
        page.locator(".peaksgraph").get_by_role("button", name="Peak shape alone", exact=True).click()
        _until(page, lambda: not page.evaluate(
            "() => [...document.querySelectorAll('.peaksgraph figure canvas')].some((c) => c.__strokes.includes('obs'))"),
            "the other view is drawn")
        drawn("figure canvas", *[["compare dashed", "calc", "compare"]] * figures)


def test_two_quick_clicks_add_two_peaks(window):  # noqa: F811
    """A second click inside the first one's 300 ms used to take its place."""
    session, _, page = window
    page.locator("button.mbtn.wf").click()
    page.get_by_role("menuitemradio", name="Peaks and indexing", exact=True).click()
    page.locator(".foot").get_by_role("button", name="Pick peaks", exact=True).click()
    page.wait_for_selector("table.lines tbody tr", timeout=180_000)
    _graph(page, "Pattern")
    _frames(page, 5)
    found = sorted(p["two_theta"] for p in session.peaks()["peaks"])
    tt = session.project.data.two_theta
    box = page.locator("section.graphs .u-over").first.bounding_box()
    # the middles of the two widest gaps, so neither click lands on a line
    gaps = sorted(zip(found, found[1:], strict=False), key=lambda g: g[0] - g[1])[:2]
    for a, b in gaps:
        at = ((a + b) / 2 - tt[0]) / (tt[-1] - tt[0])
        page.mouse.click(box["x"] + at * box["width"], box["y"] + box["height"] / 2)
    page.wait_for_timeout(500)  # past the wait a lone click has
    _until(page, lambda: len(session.peaks()["peaks"]) >= len(found) + 2, "both lines are in the list", timeout=20)
