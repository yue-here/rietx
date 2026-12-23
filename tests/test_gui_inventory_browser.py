"""WP-2378: every row of WP-2214's inventory is reached on the rebuilt page.

WP-2214 lists every feature the first GUI had, 254 rows, each with its home in
the rebuilt page (``/next`` until the swap, then ``/``). The swap waits on a
browser pass that walks the inventory (the milestone's acceptance row 13).
This file is that pass. Each row whose home is not "removed" has a probe: a
few real clicks, keys or pointer moves from a freshly loaded page, ending at
the element that is the row's home. A probe raises when the home is not there.

Every row ends in one of three outcomes, and each test pins its section's
outcomes both ways:

* ``reached``: the probe found the home;
* ``gap``: the probe ran and the home is not there. Each such row is in
  ``GAPS`` with the WP-2378 task that builds it, so a gap that closes fails
  here until its line is deleted;
* ``state``: the home exists only in a state these fixtures do not produce
  (a failed fetch, no WebGL2, a refused band). Each is in ``STATES`` with the
  reason, and with the test that reaches it where one does.

The record of the walk is written to ``tests/output/gui-inventory/``, one JSON
file per section, for the swap's PR.

Driven through playwright, which is not a dependency, so the module skips where
the package or a cached chromium is missing. That includes CI.
"""

from __future__ import annotations

import copy
import json
import re
from collections.abc import Callable
from pathlib import Path

import pytest

from rietx.gui import GuiSession
from rietx.gui.textdoc import TICKED_WORD
from tests.test_gui_server import Client, _project, _start, _wait_idle

playwright = pytest.importorskip("playwright")
from playwright.sync_api import sync_playwright  # noqa: E402

from tests.test_watch_browser import _chromium  # noqa: E402

pytestmark = pytest.mark.xdist_group("gui-inventory")

#: The page under walk. The swap makes it "" (the site root).
PAGE = ""

OUTPUT = Path(__file__).parent / "output" / "gui-inventory"

#: Rows whose home is "removed" or "dropped" (WP-2214 § The inventory, and
#: WP-2243 Q13 for 189 and 190). Nothing to reach. Row 213, the start screen's
#: lockup and version, came back on Yue's word of 2026-12-17. Row 210, the mark on
#: the gate's pick, went on his ruling of 2026-12-22 (WP-2007).
REMOVED = {3, 7, 8, 9, 24, 52, 118, 119, 120, 132, 137, 146, 157, 160, 162, 175, 189,
           190, 210, 211, 247}

#: Rows the probe ran on and did not reach, each with the WP-2378 task that
#: builds its home. Delete a line when its row is reached.
GAPS: dict[int, str] = {}

#: Rows whose home exists only in a state these fixtures do not make, with the
#: reason. A Skip raised by a probe lands here; one not listed fails.
STATES: dict[int, str] = {
    14: "a Le Bail alternation verdict needs a Le Bail fit that stops alternating",
    28: "'Not a fit yet' needs a fit the report calls immature",
    29: "a refused preview needs a slider value the preview route refuses",
    34: "a curve the result carries and cannot draw (`CurveToggle.absent`); a raw project "
        "lists Observed alone",
    58: "a failed or loading fetch of the curves",
    68: "a refused band, or the band waiting for a run",
    82: "no WebGL2, or a structure that fails to load",
    95: "a value at or near one of its limits",
    103: "a project with no value that can be moved by hand",
    115: "a row freed by hand that the plan holds",
    136: "S/L and H/L set so they trip the warning",
    142: "a stale Text buffer, which needs a second writer",
    150: "a console ring that overflowed",
    159: "a project always holds its creation node, so History is never empty",
    164: "a report whose Layer 1 abstained",
    144: "a Text-tab notice, which shows only over a stale or refused buffer",
    165: "a report that suggests an action; the walk's fits suggest none",
    168: "a report that suggests an action, so a predicted Δχ² to bound",
    170: "an unmatched peak in the report; the walk's fits have none",
    214: "the rebuilt page draws the start screen only with no project open, so there is "
         "no project for Back to go to",
    218: "an open the server refuses",
}

#: The palette's commands row 242 names, each in its new words, and a row of
#: each menu that joins it. "Save" became Save a copy…: work saves itself and
#: there is no Save command (`gui/STYLE.md` § Interaction).
PALETTE = ["Refine", "Run the stage", "Undo", "Redo",
           "Stop the run", "Free the filtered parameters", "Fix the filtered parameters",
           "Filter the parameters", "Workflow: Peaks and indexing", "Run indexing",
           "Workflow: Series", "Show the report", "Show the history", "Show the Text tab",
           "Edit the instrument…", "Change space group", "Hide the graphs",
           "Hide the model", "Refine together", "File: Open…", "Theme: Dark",
           "File: Save a copy…", "Pattern graph: Show only the data",
           "Pattern graph: Copy image"]


class Skip(Exception):  # noqa: N818 - a probe's outcome, not an error
    """The state this row's home appears in was not produced here."""


# -- fixtures -------------------------------------------------------------------

def _serve(tmp_path_factory, name: str, *, phases: int = 2, fit: dict | None = None,
           region: bool = True):
    """A project served as ``rietx gui`` serves it: two phases, an excluded region,
    and a fit, as `browser-driving-the-gui` asks of a pass that should find things."""
    from tests.test_project import _write_xye
    from tests.test_refine_synthetic import perturbed_models, synthesize

    structure, ins = perturbed_models()
    if phases == 2:
        second = copy.deepcopy(structure.phases[0])
        second.name = "second"
        for k in ("a", "b", "c"):
            getattr(second.cell, k).value = 4.33
        structure.phases.append(second)
    data = _write_xye(tmp_path_factory.mktemp(f"{name}-data") / "synth.xye",
                      synthesize(extra_phases=[copy.deepcopy(p) for p in structure.phases[1:]]))
    project = _project(tmp_path_factory.mktemp(name) / "sample.rex", data, structure=structure)
    session = GuiSession(project, state_dir=tmp_path_factory.mktemp(f"{name}-state"))
    httpd = _start(session)
    client = Client(httpd.server_address[1], httpd.key.value)
    if region:
        status, out = client.post("/api/project", {"excluded_regions": [[10.0, 10.5]]})
        assert status == 200, out
    if fit is not None:
        status, out = client.post("/api/run", fit)
        assert status == 200, out
        _wait_idle(client, timeout=300)
    return httpd, client


@pytest.fixture(scope="module")
def fitted(tmp_path_factory):
    """Two phases, an excluded region, the default staged plan run once."""
    httpd, client = _serve(tmp_path_factory, "inv-fitted", fit={"kind": "fit"})
    try:
        yield httpd.link, client
    finally:
        httpd.shutdown()


@pytest.fixture(scope="module")
def fresh(tmp_path_factory):
    """One phase, never fitted: the empty states."""
    httpd, client = _serve(tmp_path_factory, "inv-fresh", phases=1, region=False)
    try:
        yield httpd.link, client
    finally:
        httpd.shutdown()


@pytest.fixture(scope="module")
def indexing(tmp_path_factory):
    """One phase, one fitted stage, for the peaks-and-indexing workflow."""
    httpd, client = _serve(tmp_path_factory, "inv-index", phases=1, region=False, fit={
        "kind": "stage", "stage": {"name": "scale", "turn_on": ["phases.*.scale"], "max_iter": 5}})
    # a small search, as `browser-driving-the-gui` advises for a pass about drawing a candidate
    status, out = client.post("/api/project", {"indexing": {"search": {
        "systems": ["cubic"], "total_budget_seconds": 40, "budget_seconds": 15,
        "max_candidates": 4}, "validate_candidates": False}})
    assert status == 200, out
    try:
        yield httpd.link, client
    finally:
        httpd.shutdown()


@pytest.fixture(scope="module")
def bare(tmp_path_factory):
    """A project with a pattern and no phase (WP-1207)."""
    from tests.test_project import _write_xye
    from tests.test_refine_synthetic import synthesize

    data = _write_xye(tmp_path_factory.mktemp("inv-bare-data") / "synth.xye", synthesize())
    project = _project(tmp_path_factory.mktemp("inv-bare") / "sample.rex", data, structure=None)
    httpd = _start(GuiSession(project, state_dir=tmp_path_factory.mktemp("inv-bare-state")))
    try:
        yield httpd.link, None
    finally:
        httpd.shutdown()


@pytest.fixture(scope="module")
def start(tmp_path_factory):
    """A session with no project, whose recent list holds one."""
    from tests.test_project import _write_xye
    from tests.test_refine_synthetic import synthesize

    data = _write_xye(tmp_path_factory.mktemp("inv-start-data") / "synth.xye", synthesize())
    project = _project(tmp_path_factory.mktemp("inv-start") / "sample.rex", data)
    state = tmp_path_factory.mktemp("inv-start-state")
    first = _start(GuiSession(state_dir=state))
    try:
        status, _ = Client(first.server_address[1], first.key.value).post(
            "/api/project/open", {"path": str(project.path)})
        assert status == 200
    finally:
        first.shutdown()
    httpd = _start(GuiSession(state_dir=state))
    try:
        yield httpd.link
    finally:
        httpd.shutdown()


@pytest.fixture(scope="module")
def series(tmp_path_factory):
    """Three patterns of a cell ramp as files, and a project on the first."""
    from tests.test_project import _write_xye
    from tests.test_sequential import A0, RAMP, _simulate

    root = tmp_path_factory.mktemp("inv-series")
    files = [_write_xye(root / f"ramp{i}.xye", _simulate(A0 * (1 + RAMP * i), seed=300 + i))
             for i in range(3)]
    project = _project(tmp_path_factory.mktemp("inv-series-proj") / "ramp.rex", files[0])
    session = GuiSession(project, state_dir=tmp_path_factory.mktemp("inv-series-state"))
    httpd = _start(session)
    try:
        yield httpd.link, files
    finally:
        session.close()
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


# -- the walk -------------------------------------------------------------------

def _frames(page, n: int = 3) -> None:
    page.evaluate("n => new Promise(r => { const f = k => k ? requestAnimationFrame(() => f(k - 1)) : r(); f(n); })", n)


def _open(browser, url: str, *, width: int = 1440, keep_recovery: bool = False,
          ready: str = "section.graphs .tabs button"):
    page = browser.new_page(viewport={"width": width, "height": 900}, accept_downloads=True)
    page.errors = []
    page.on("pageerror", lambda exc: page.errors.append(str(exc)))
    page.on("dialog", lambda dialog: dialog.dismiss())
    if not keep_recovery:
        # a recovery copy another probe left would hold every click behind its offer
        page.route("**/api/recovery", lambda route: route.fulfill(
            status=200, content_type="application/json", body='{"draft": null}'))
    page.goto(url + PAGE)
    page.wait_for_selector(ready)
    page.evaluate("document.fonts.ready")
    _frames(page)
    return page


def _see(locator, timeout: float = 5000) -> None:
    locator.first.wait_for(state="visible", timeout=timeout)


def _btn(scope, name: str):
    return scope.get_by_role("button", name=name, exact=True)


def _item(page, label: str):
    """A menu item whose words start with ``label``: a menu, a submenu or a checkbox item."""
    return page.locator("[role=menu] [role^=menuitem]").filter(
        has_text=re.compile(r"^\s*" + re.escape(label)))


def _graph(page, name: str) -> None:
    page.locator("section.graphs .tabs [role=tab]").filter(
        has_text=re.compile(rf"^{re.escape(name)}")).first.click()
    _frames(page)


#: The Plan tab's stages, by the box each is named in.
STAGE_NAMES = "section[aria-label=plan] input[aria-label^='Name of stage']"


def _plan(page) -> None:
    """The Plan tab with its stages read: its last group is drawn before they are."""
    _model(page, "Plan")
    _see(page.locator(STAGE_NAMES))


def _model(page, name: str) -> None:
    page.locator("section.model .tabs [role=tab]").filter(
        has_text=re.compile(rf"^{re.escape(name)}")).first.click()
    _frames(page)


def _bottom(page, name: str) -> None:
    if not page.locator("section.bottom").count() or not page.locator("section.bottom").is_visible():
        _btn(page, "Show the console").click()
    page.locator("section.bottom .tabs [role=tab]").filter(
        has_text=re.compile(rf"^{re.escape(name)}")).first.click()
    _frames(page)


def _workflow(page, name: str) -> None:
    page.locator("button.mbtn.wf").click()
    page.get_by_role("menuitemradio", name=name, exact=True).click()
    _frames(page)


def _step(page, name: str) -> None:
    page.locator("nav.steps button.step").filter(has_text=name).click()
    _frames(page)


def _over(page):
    """The Pattern graph's pointer surface, and its box."""
    over = page.locator(".pattern .host .u-over").first
    return over, over.bounding_box()


def _picture(page, selector: str) -> bytes:
    return page.locator(selector).first.screenshot()


#: Fewer pixels than this changing by more than a few grey levels is rendering
#: noise, never a drawn change. Row 55's first check passed on three corner
#: pixels one grey level apart while nothing was wired (WP-2378). The rows below
#: measured 5245 (a candidate's dashed lines), 69019 (a pan) and 150104 (a
#: rotation) pixels on 2026-12-17 (chromium, 1440 x 900).
CHANGED_PIXELS = 200


def _changed(before: bytes, after: bytes) -> int:
    """How many pixels two screenshots of one element differ in, past a few grey levels."""
    from io import BytesIO

    from PIL import Image, ImageChops

    a, b = (Image.open(BytesIO(x)).convert("RGB") for x in (before, after))
    if a.size != b.size:
        return a.size[0] * a.size[1]
    return sum(1 for v in ImageChops.difference(a, b).convert("L").getdata() if v > 8)


def _mod(page) -> str:
    """The modifier the page writes a shortcut with: ⌘ on a Mac, "Ctrl+" on Windows
    and Linux, read from the page as ``lib/statusbar.ts``'s ``modifier`` reads it (WP-2385)."""
    return "⌘" if page.evaluate("/Mac|iPhone|iPad/.test(navigator.platform)") else "Ctrl+"


def _tidy(page) -> None:
    """Back out of whatever a probe left open, as a person would: Esc."""
    for _ in range(2):
        page.keyboard.press("Escape")
    page.mouse.move(2, 2)
    _frames(page)


def _why(exc: Exception) -> str:
    """The failure's first line, and the locator it waited for where it names one."""
    lines = [line.strip() for line in str(exc).strip().splitlines() if line.strip()]
    waited = [line for line in lines if line.startswith("- waiting for")]
    return " ".join(lines[:1] + waited[:1])[:240]


def _walk(page, probes: list[tuple[int, Callable]], ready: str) -> dict[int, str]:
    """Run each probe on a freshly loaded page, once for all the rows it serves."""
    got: dict[int, str] = {}
    done: dict[int, str] = {}
    for row, probe in probes:
        if id(probe) not in done:
            page.reload()
            page.wait_for_selector(ready)
            _frames(page)
            try:
                probe(page)
                done[id(probe)] = "reached"
            except Skip as exc:
                done[id(probe)] = f"state: {exc}"
            except Exception as exc:  # noqa: BLE001 - every failure is the row's outcome
                done[id(probe)] = "gap: " + _why(exc)
            _tidy(page)
        got[row] = done[id(probe)]
    return got


def _expected(row: int) -> str:
    return "gap" if row in GAPS else "state" if row in STATES else "reached"


def _judge(section: str, got: dict[int, str], errors: list[str]) -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / f"{section}.json").write_text(json.dumps(
        {str(k): v for k, v in sorted(got.items())}, indent=1), encoding="utf-8")
    wrong = [f"row {row}: expected {_expected(row)}, got {out}"
             for row, out in sorted(got.items()) if not out.startswith(_expected(row))]
    assert not errors, errors
    assert not wrong, "\n".join(wrong)


# -- the probes, section by section -----------------------------------------------

def _run_answered(page):
    """A block that ends once the server has answered the run its press asks for.
    The page says ``Refining…`` from the press, before the server has the run, so
    ``_wait_idle`` after the words alone can read the idle state from before it."""
    return page.expect_response(lambda r: r.url.endswith("/api/run")
                                and r.request.method == "POST")


def _wait_refining(page) -> None:
    """Until the page says a refinement is in flight.  The status bar's words
    cannot say so: they carry the last run's line when none is (WP-2389).  The
    button says so from the click, before the server has the run, so this waits
    for Stop too: a ⌘. pressed earlier stops nothing."""
    page.wait_for_function(
        "document.querySelector('.actions button.refine')?.textContent.trim() === 'Refining…'"
        " && document.querySelector('footer .stopslot button')?.matches(':enabled')",
        timeout=10_000)


def _run_and_stop(page):
    """Rows 11, 12, 254: a run says its state in the status bar, takes the
    controls, and ⌘. stops it."""
    _btn(page, "Refine").click()
    _wait_refining(page)
    assert page.locator("footer.statusbar .run").inner_text().strip()
    assert page.locator(".actions button.refine").is_disabled()
    assert page.locator("footer .stopslot button").first.is_enabled()
    page.keyboard.press("ControlOrMeta+Period")
    page.wait_for_function("!document.querySelector('footer .stopslot button')?.matches(':enabled')"
                           " || document.querySelector('footer .stopslot button.gone')",
                           timeout=60_000)


def _edit_a_value(page, text: str = "2"):
    _model(page, "Parameters")
    page.locator("section.model button.ink[data-path]").first.click()
    editor = page.get_by_role("textbox", name="value")
    _see(editor)
    editor.fill(text)
    editor.press("Enter")
    _frames(page)


def _revert(page):
    revert = _btn(page.locator(".actions"), "Revert")
    if revert.count() and revert.is_enabled():
        revert.click()
        _frames(page)


def frame_probes(state):
    url, client = state

    def r1(p):
        _btn(p, "Hide the graphs").click()
        _see(_btn(p, "Show the graphs"))
        p.keyboard.press("ControlOrMeta+b")
        _see(_btn(p, "Hide the graphs"))

    def r2(p):
        _btn(p, "Hide the model").click()
        _see(_btn(p, "Show the model"))
        p.keyboard.press("ControlOrMeta+Alt+b")
        _see(_btn(p, "Hide the model"))

    def r4(p):
        _btn(p, "Settings").click()
        about = p.locator("[role=dialog] .about")
        _see(about)
        assert "rietx" in about.inner_text()

    def r5(p):
        p.locator("header .fm-name").click()
        _see(p.locator('[role=menu][aria-label="File"]'))

    def r6(p):
        tip = p.locator("header .fm-name").get_attribute("title") or ""
        assert "synth.xye" in tip and re.search(r"\d+ points", tip), f"tooltip {tip!r}"

    def r10(p):
        _btn(p, "Settings").click()
        for name in ("Match system", "Light", "Dark"):
            _see(p.get_by_role("radio", name=name, exact=True))

    def r13(p):
        p.keyboard.press("ControlOrMeta+k")
        _see(p.locator('input[placeholder="what would you like to do?"]'))
        p.keyboard.press("Escape")
        _btn(p, "About the Pattern graph").click()
        box = p.locator(".helpbox").first
        _see(box)
        key = f"{_mod(p)}K"  # Ctrl+K off a Mac (WP-2385)
        assert key in box.inner_text(), f"the ? box does not name {key}"

    def r14(p):
        p.locator("footer.statusbar button.findings").click()
        _see(p.locator("section.bottom .tabs [role=tab][aria-selected=true]", has_text="Report"))
        if not p.get_by_text("LEBAIL_ALTERNATION", exact=False).count():
            raise Skip(STATES[14])

    def r15(p):
        p.locator("button.mbtn.wf").click()
        for name in ("Refinement", "Peaks and indexing", "Series"):
            _see(p.get_by_role("menuitemradio", name=name, exact=True))

    def r16(p):
        p.keyboard.press("ControlOrMeta+Comma")
        _see(p.get_by_role("dialog", name="Settings"))
        p.keyboard.press("Escape")
        _btn(p, "Settings").click()
        _see(p.get_by_role("dialog", name="Settings"))

    def r17(p):
        if _btn(p, "Hide the console").count():
            _btn(p, "Hide the console").click()
        p.keyboard.press("ControlOrMeta+j")
        _see(p.locator("section.bottom"))
        _btn(p, "Hide the console").click()
        _see(_btn(p, "Show the console"))

    def r18(p):
        group = p.get_by_role("group", name="Refine")
        _see(_btn(group, TICKED_WORD))
        _see(group.get_by_role("button", name=re.compile(r"^Staged")))

    def r19_21(p):
        _edit_a_value(p)
        _see(p.locator(".actions .pending", has_text="1 pending"))
        assert _btn(p.locator(".actions"), "Apply").is_enabled()
        assert _btn(p.locator(".actions"), "Revert").is_enabled()
        _see(_btn(p.locator(".actions"), "Apply and refine"))
        _revert(p)

    def r22(p):
        _see(p.locator(".actions button.refine", has_text="Refine"))

    def r23(p):
        _btn(p, "Hide the graphs").click()
        _see(p.locator(".actions .stat", has_text="Rwp"))
        _btn(p, "Show the graphs").click()

    return url, [(1, r1), (2, r2), (4, r4), (5, r5), (6, r6), (10, r10), (13, r13), (14, r14),
                 (15, r15), (16, r16), (17, r17), (18, r18), (19, r19_21), (20, r19_21),
                 (21, r19_21), (22, r22), (23, r23), (11, _run_and_stop),
                 (12, _run_and_stop), (254, _run_and_stop)]


def pattern_probes(state):
    url, client = state

    def view(p, item):
        _btn(p.locator(".pattern .gctl"), "View").click()
        _item(p, item).first.click()
        _frames(p)

    def r25(p):
        tabs = p.locator("section.graphs .tabs [role=tab]").all_inner_texts()
        assert [t.strip() for t in tabs] == ["Pattern", "Peaks", "Background", "Structure"], tabs

    def r26(p):
        _see(p.locator(".pattern .gtitle b"))

    def r27(p):
        _see(p.locator(".pattern .gtitle", has_text="Rwp"))

    def r30(p):
        _see(p.locator(".pattern .host canvas"))

    def axis(name, choices):
        def probe(p):
            _btn(p, name).click()
            for c in choices:
                _see(p.get_by_role("menuitemradio", name=c, exact=True))
        return probe

    def r33(p):
        legend = p.locator(".legend .key button.gut")
        for name in ("Observed", "Last fit", "Background", "Difference"):
            _see(legend.filter(has_text=name))
        b = legend.filter(has_text="Background")
        b.click()
        assert b.get_attribute("aria-pressed") == "false"
        b.click()

    def r35(p):
        _btn(p.locator(".pattern .gctl"), "View").click()
        _see(_item(p, "Show only the data"))

    def plot_menu(p):
        over, box = _over(p)
        p.mouse.click(box["x"] + box["width"] * 0.6, box["y"] + box["height"] * 0.3, button="right")
        _see(p.locator('[role=menu][aria-label="Plot"]'))

    def r36(p):
        plot_menu(p)
        for item in ("Copy image", "Copy data", "Save as PNG", "Save as SVG"):
            _see(_item(p, item))
        p.keyboard.press("Escape")
        # from another graph: the item brings the Pattern graph forward to save it
        _graph(p, "Peaks")
        p.locator("header .fm-name").click()
        _item(p, "Export").first.hover()
        with p.expect_download(timeout=15_000) as got:
            _item(p, "Pattern plot").first.click()
        assert got.value.suggested_filename == "pattern.png", got.value.suggested_filename
        _see(p.locator("section.graphs .tabs [role=tab][aria-selected=true]", has_text="Pattern"))

    def drag(p, f0, f1):
        over, box = _over(p)
        y = box["y"] + box["height"] * 0.4
        p.mouse.move(box["x"] + box["width"] * f0, y)
        p.mouse.down()
        p.mouse.move(box["x"] + box["width"] * f1, y, steps=12)
        p.mouse.up()
        _frames(p)

    def select(p, f, name):
        """Click the object at ``f`` of the plot's width until its bar shows: the
        page learns of a new range or region from the verb's answer, a moment
        after the drag (as `test_a_region_is_drawn_selected_and_deleted_in_place`)."""
        over, box = _over(p)
        bar = p.get_by_role("toolbar", name=name)
        for _ in range(30):
            p.mouse.click(box["x"] + box["width"] * f, box["y"] + box["height"] * 0.5)
            _frames(p)
            if bar.count():
                return bar
        raise AssertionError(f"no {name} bar after a click on the plot at {f:.3f} of its width")

    def whole(p):
        p.keyboard.press("Escape")
        if client.get("/api/project")[1]["doc"].get("two_theta_limits"):
            view(p, "Fit the whole pattern")

    def set_range(p):
        view(p, "Set the fitted range…")
        _see(p.locator(".armnote"))
        before = client.get("/api/project")[1]["doc"].get("two_theta_limits")
        drag(p, 0.1, 0.9)
        for _ in range(60):
            if client.get("/api/project")[1]["doc"].get("two_theta_limits") != before:
                break
            _frames(p)
        bar = p.get_by_role("toolbar", name="Fitted range")
        if bar.count():
            return bar
        # outside the range is the range's own object (`objectAt`)
        return select(p, 0.04, "Fitted range")

    def r39_43(p):
        try:
            bar = set_range(p)
            _see(bar.get_by_role("textbox", name="From"))
            assert re.search(r"\d+ of \d+ channels|\d+ channels", bar.inner_text()), bar.inner_text()
            _see(p.locator(".pattern .gtitle", has_text="fitted over other channels"))
        finally:
            whole(p)

    def r45(p):
        try:
            box = set_range(p).get_by_role("textbox", name="From")
            box.fill("999")
            box.press("Enter")
            _see(p.locator(".pattern .toast"))
        finally:
            whole(p)

    def r41_42(p):
        view(p, "Exclude a region…")
        _see(p.locator(".armnote", has_text="exclude"))
        n = len(client.get("/api/project")[1]["doc"].get("excluded_regions") or [])
        drag(p, 0.70, 0.76)
        for _ in range(60):
            if len(client.get("/api/project")[1]["doc"].get("excluded_regions") or []) > n:
                break
            _frames(p)
        bar = select(p, 0.73, "Excluded region")
        _see(_btn(bar, "Delete the region"))
        p.keyboard.press("Delete")
        for _ in range(60):
            if len(client.get("/api/project")[1]["doc"].get("excluded_regions") or []) == n:
                break
            _frames(p)
        assert len(client.get("/api/project")[1]["doc"].get("excluded_regions") or []) == n

    def r46_47(p):
        over, box = _over(p)
        p.mouse.move(box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 0.5)
        p.mouse.move(box["x"] + box["width"] * 0.52, box["y"] + box["height"] * 0.5)
        _see(p.locator("footer.statusbar .right .ro"))
        _see(p.locator(".pattern .u-cursor-x"))

    def r48_50(p):
        show_all = _btn(p.locator(".pattern .gctl"), "Show all")
        assert show_all.is_disabled()
        drag(p, 0.3, 0.5)
        assert show_all.is_enabled(), "a drag did not zoom"
        over, box = _over(p)
        p.mouse.dblclick(box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 0.5)
        _frames(p)
        assert show_all.is_disabled(), "a double-click did not show everything"
        p.mouse.move(box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 0.5)
        p.mouse.wheel(0, -300)
        _frames(p)
        assert show_all.is_enabled(), "the wheel did not zoom"
        show_all.click()

    def r49(p):
        left, right = (_btn(p.locator(".pattern"), f"Scroll {d}") for d in ("left", "right"))
        assert not left.is_visible() and not right.is_visible(), "‹ › shown over the whole pattern"
        over, box = _over(p)
        p.mouse.move(box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 0.5)
        p.mouse.wheel(0, -300)
        _frames(p)
        try:
            _see(left, timeout=1500)
            p.mouse.move(2, 2)
            _frames(p)
            before = _picture(p, ".pattern .host")
            right.click()
            _frames(p, 4)
            assert _changed(before, _picture(p, ".pattern .host")) >= CHANGED_PIXELS, "› moved nothing"
        finally:
            _btn(p.locator(".pattern .gctl"), "Show all").click()
        _frames(p)
        assert not left.is_visible() and not right.is_visible(), "‹ › stayed after Show all"

    def r53(p):
        view(p, "Exclude a region…")
        _see(p.locator(".armnote"))
        cursor = p.evaluate("getComputedStyle(document.querySelector('.pattern .u-over')).cursor")
        assert cursor == "col-resize", cursor
        p.keyboard.press("Escape")
        _frames(p)
        assert not p.locator(".armnote").count(), "Esc left the drag armed"

    def r57(p):
        from tests.test_gui_layout_browser import _drag

        _model(p, "Interactive")
        track = p.locator('section.model .interactive input[type="range"]').first
        _see(track)
        value = int(track.input_value()) / 1000
        _drag(p, track, value, min(1.0, value + 0.3))
        try:
            _see(p.locator(".legend .key button.gut", has_text="Preview"))
        finally:
            _revert(p)

    return url, [(25, r25), (26, r26), (27, r27), (30, r30),
                 (31, axis("Difference axis", ("Difference in esd (Δ/σ)", "Difference in counts (Δ)",
                                                "Cumulative χ²"))),
                 (32, axis("Intensity scale", ("Linear", "Square root", "Log"))),
                 (33, r33), (35, r35), (36, r36), (39, r39_43), (40, r39_43), (43, r39_43),
                 (37, r39_43), (44, r39_43), (45, r45), (41, r41_42), (42, r41_42),
                 (46, r46_47), (47, r46_47), (48, r48_50), (50, r48_50), (49, r49), (53, r53),
                 (57, r57), (28, _skip(28)), (29, _skip(29)), (58, _skip(58))]


def _skip(row: int):
    def probe(_p):
        raise Skip(STATES[row])
    return probe


def graphs_probes(state):
    url, client = state

    def r59_61(p):
        _graph(p, "Peaks")
        _see(p.locator(".peaksgraph .wins figure"))
        _see(p.locator(".peaksgraph figcaption"))
        _see(_btn(p, "Next peak"))
        _btn(p, "Next peak").first.click()

    def r63_67(p):
        _graph(p, "Background")
        _see(p.locator(".bggraph canvas"))
        _see(p.get_by_role("group", name="Hold at last fit").get_by_role("button"))
        _see(p.get_by_role("group", name="Band", exact=True))
        _see(p.get_by_role("group", name="Type"))
        _see(p.get_by_role("slider", name="Terms"))

    def r65(p):
        _graph(p, "Background")
        _btn(p.get_by_role("group", name="Type"), "P-spline").click()
        _see(p.get_by_role("slider", name="Stiffness"))
        _revert(p)

    def structure(p):
        _graph(p, "Structure")
        _see(p.locator(".structgraph canvas"), timeout=15_000)

    def over_something(p):
        """Points of the canvas where the status bar reads an atom or a bond."""
        _see(p.locator(".structgraph .letters span"))  # hidden until the cell is drawn
        box = p.locator(".structgraph canvas").bounding_box()
        for fx in (0.5, 0.4, 0.6, 0.3, 0.7):
            for fy in (0.5, 0.4, 0.6, 0.3, 0.7):
                at = box["x"] + box["width"] * fx, box["y"] + box["height"] * fy
                p.mouse.move(*at)
                _frames(p)
                if p.locator("footer.statusbar .right .ro").count():
                    yield at

    def r69_71(p):
        structure(p)
        _see(p.get_by_role("group", name="Draw atoms as"))
        _see(p.get_by_role("combobox", name="Phase"))

    def r72(p):
        structure(p)
        before = _picture(p, ".structgraph canvas")
        box = p.locator(".structgraph canvas").bounding_box()
        p.mouse.move(box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 0.5)
        p.mouse.down()
        p.mouse.move(box["x"] + box["width"] * 0.6, box["y"] + box["height"] * 0.55, steps=8)
        p.mouse.up()
        _frames(p, 6)
        assert _changed(before, _picture(p, ".structgraph canvas")) >= CHANGED_PIXELS, \
            "a drag did not rotate the view"

    def r73(p):
        structure(p)
        # a menu opened off every atom has no such row, and the drag above turned the cell
        for at in over_something(p):
            p.mouse.click(*at, button="right")
            _see(p.locator('[role=menu][aria-label="Structure"]'))
            if _item(p, "Show coordination").count():
                return
            p.keyboard.press("Escape")
        raise AssertionError("no atom under the pointer offered its coordination")

    def r74(p):
        structure(p)
        assert next(over_something(p), None), "no atom or bond under the pointer was read in the status bar"

    def r75(p):
        structure(p)
        _see(p.locator(".structgraph .letters span"))

    def r76_77(p):
        structure(p)
        key = p.get_by_role("group", name="Colour key")
        # the polyhedra are a group of their own, switched by a box (round 3)
        _see(key.get_by_role("group", name="Polyhedra").get_by_role(
            "checkbox", name="Polyhedra", exact=True))
        entries = key.locator("button")
        assert entries.count() >= 3, entries.all_inner_texts()

    def r78(p):
        structure(p)
        for k in "abc":
            _see(_btn(p.locator("section.graphs"), k))
        _btn(p.locator("section.graphs"), "View").click()
        _see(_item(p, "Reset view"))

    def r79(p):
        structure(p)
        box = p.locator(".structgraph canvas").bounding_box()
        p.mouse.click(box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 0.5, button="right")
        _see(_item(p, "Save image"))
        p.keyboard.press("Escape")
        # from another graph: the item brings the Structure graph forward and
        # opens its Save image choices, as its own View menu does
        _graph(p, "Pattern")
        p.locator("header .fm-name").click()
        _item(p, "Export").first.hover()
        _item(p, "Structure image").first.click()
        _see(p.get_by_role("dialog", name="Save image"), timeout=15_000)

    def r80(p):
        structure(p)
        _btn(p.locator("section.graphs"), "View").click()
        _item(p, "Drawing").first.click()
        _see(p.get_by_role("dialog", name="Drawing"))

    def r81(p):
        structure(p)
        _btn(p.get_by_role("group", name="Draw atoms as"), "Ellipsoids").click()
        _see(p.locator(".structgraph .gtitle", has_text="%"))
        _btn(p.get_by_role("group", name="Draw atoms as"), "Balls").click()

    return url, [(59, r59_61), (60, r59_61), (61, r59_61), (63, r63_67), (64, r63_67),
                 (66, r63_67), (67, r63_67), (65, r65), (69, r69_71), (70, r69_71),
                 (71, r69_71), (72, r72), (73, r73), (74, r74), (75, r75), (76, r76_77),
                 (77, r76_77), (78, r78), (79, r79), (80, r80), (81, r81),
                 (68, _skip(68)), (82, _skip(82))]


def params_probes(state):
    url, client = state

    def band(p, name):
        return p.locator("section.model .band").filter(has_text=name).first

    def open_band(p, name):
        b = band(p, name).locator("button.bt").first
        if b.get_attribute("aria-expanded") != "true":
            b.click()
            _frames(p)

    def r83(p):
        _model(p, "Plan")
        p.mouse.click(5, 450)
        p.keyboard.press("/")
        _frames(p)
        assert p.evaluate("document.activeElement?.id") == "param-filter", "/ did not focus the filter"

    def r84(p):
        _see(p.locator(".params .count", has_text="free of"))

    def r85(p):
        f = p.locator("#param-filter")
        f.fill("biso")
        _frames(p)
        _btn(p, "Free or fix").click()
        _see(_item(p, "Free"))
        p.keyboard.press("Escape")
        p.mouse.click(5, 450)
        before = p.locator(".params .count").inner_text()
        with p.expect_response("**/api/params"):
            p.keyboard.press("f")
        _frames(p)
        assert p.locator(".params .count").inner_text() != before, "f freed nothing"
        with p.expect_response("**/api/params"):
            p.keyboard.press("x")
        _frames(p)
        f.fill("")

    def r86_88(p):
        _see(p.locator("section.model .band[data-section] button.bt[aria-expanded]"))
        open_band(p, "LaB6")
        # a group's box shows as ticked; the staged plan puts its badge there (row 97)
        p.get_by_role("group", name="Refine").get_by_role("button", name=TICKED_WORD).click()
        _see(p.get_by_role("checkbox", name=re.compile(r"^refine the .* group$")))
        _see(p.locator("section.model .row[data-row] .label"))

    def r89(p):
        open_band(p, "LaB6")
        _see(p.locator("section.model button.fold"))

    def r90_91(p):
        open_band(p, "LaB6")
        _see(p.locator("table.atomtab tr[data-atom]"))
        _see(p.locator("table.atomtab button.lock"))

    def r92(p):
        p.locator("section.model button.ink[data-path]").first.click()
        _see(p.get_by_role("textbox", name="value"))

    def r93(p):
        inks = p.locator("section.model button.ink[data-path]")
        inks.nth(0).click()
        p.keyboard.press("Escape")
        inks.nth(1).click(modifiers=["ControlOrMeta"])
        _see(p.locator("section.model button.ink.picked"))

    def r94(p):
        """The popover's limits and its `=`: tie a value to a new user
        variable, see it tied, untie it, and leave the model as found."""
        p.locator("section.model button.ink[data-path]").first.click()
        pop = p.locator("#value-popover")
        _see(pop)
        _see(pop.get_by_role("spinbutton", name="lower limit").or_(
            pop.get_by_role("textbox", name="lower limit")))
        p.keyboard.press("Escape")
        apply = _btn(p.locator(".actions"), "Apply")

        def applied():
            apply.click()
            # landed: nothing is pending, so Apply is disabled again
            p.wait_for_function("[...document.querySelectorAll('.actions button')]"
                                ".every((b) => b.textContent.trim() !== 'Apply' || b.disabled)",
                                timeout=15_000)
            _frames(p)

        # a user variable at La Biso's own value, so the walk leaves the
        # model as it found it, from the section's own line
        start = next(r for r in client.get("/api/params")[1]["parameters"]
                     if r["path"] == "phases.0.atoms.0.biso")["value"]
        add = _btn(p.locator("section.model"), "Add user variable")
        add.scroll_into_view_if_needed()
        p.wait_for_timeout(900)
        add.click()
        p.get_by_role("textbox", name="variable name").fill("Bm")
        p.get_by_role("textbox", name="variable value").fill(repr(start))
        _btn(p.locator("section.model"), "Add").click()
        _see(p.locator("section.model .row[data-row='vars.Bm']"))
        # La's Biso follows it: the = button, the variable's name, Enter
        open_band(p, "LaB6")
        biso = p.locator("section.model button.ink[data-path='phases.0.atoms.0.biso']")
        biso.scroll_into_view_if_needed()
        p.wait_for_timeout(900)
        biso.click()
        _btn(p.locator("#value-popover"), "Use a formula").click()
        editor = p.get_by_role("textbox", name="value")
        assert editor.input_value().strip() == "="
        # the name list shows every name right after the =; typing filters
        # it, and Tab inserts the highlighted one
        names = p.locator("#formula-names .name .nm")
        _see(names.first)
        assert "Bm" in names.all_inner_texts()
        # the list is wide enough that no line's name or words are cut with
        # two phases' full paths (the maintainer, 2026-12-17: "You can widen
        # the popover"), and the popover stays inside the window
        cut = p.locator("#formula-names").evaluate("""(list) => [...list.querySelectorAll('.nm, .what')]
          .filter((e) => e.scrollWidth > e.clientWidth + 0.5).map((e) => e.textContent)""")
        assert not cut, cut
        assert any(t.startswith("phases.1.") for t in names.all_inner_texts())
        # the popover sizes to its list, then places itself by that size
        _frames(p)
        box = p.locator("#value-popover").bounding_box()
        assert 0 <= box["x"] and box["x"] + box["width"] <= p.viewport_size["width"], box
        assert 0 <= box["y"] and box["y"] + box["height"] <= p.viewport_size["height"], box
        # ...and no wider: the words' column is as wide as its longest words,
        # so a value stands right after them (the maintainer, round 3,
        # 2026-12-18: "Can we auto-scale the width up to a maximum?")
        slack = p.locator("#formula-names").evaluate("""(list) => {
          const ink = (e) => { const r = document.createRange(); r.selectNodeContents(e);
                               return r.getBoundingClientRect().width; };
          const words = [...list.querySelectorAll('.sizer > span:nth-child(2)')].map(ink);
          return list.querySelector('.name .what').getBoundingClientRect().width - Math.max(...words);
        }""")
        assert -0.5 <= slack <= 1, slack
        p.keyboard.type("B")
        # typing narrows the list and never the popover
        assert p.locator("#value-popover").bounding_box()["width"] == box["width"]
        assert names.first.inner_text() == "Bm", names.all_inner_texts()
        p.keyboard.press("Tab")
        assert editor.input_value() == "= Bm"
        p.keyboard.press("Enter")
        p.wait_for_function("!document.querySelector('#value-popover')", timeout=10_000)
        applied()
        tie = next(r for r in client.get("/api/params")[1]["parameters"]
                   if r["path"] == "phases.0.atoms.0.biso")["tie"]
        assert tie and tie["user"] and tie["terms"] == [["vars.Bm", 1.0]], tie
        _formula_editor(p, applied, start)
        # shown as tied: it opens as its formula, with Untie beside the =
        biso.scroll_into_view_if_needed()
        p.wait_for_timeout(900)
        biso.click()
        _see(p.locator("#value-popover"))
        assert editor.input_value() == "= Bm"
        assert _btn(p.locator("#value-popover"), "Back to a plain value").get_attribute(
            "aria-pressed") == "true"
        box = p.locator("#value-popover").bounding_box()
        assert box["x"] + box["width"] <= p.viewport_size["width"], box   # inside the window
        _btn(p.locator("#value-popover"), "Untie").click()
        applied()
        tie = next(r for r in client.get("/api/params")[1]["parameters"]
                   if r["path"] == "phases.0.atoms.0.biso")["tie"]
        assert tie is None, tie
        # the variable goes too, from its own popover
        var = p.locator("section.model button.ink[data-path='vars.Bm']")
        var.scroll_into_view_if_needed()
        p.wait_for_timeout(900)
        var.click()
        _btn(p.locator("#value-popover"), "Delete variable").click()
        applied()
        rows = {r["path"]: r for r in client.get("/api/params")[1]["parameters"]}
        assert "vars.Bm" not in rows
        assert rows["phases.0.atoms.0.biso"]["value"] == pytest.approx(start)

    def _formula_editor(p, applied, start):
        """Row 94's rest (the prototype's rounds 10 and 10b), with La Biso
        following Bm: "used by" and "Followed by", Bm's limits, a click on
        a value inserting its name with the named values outlined, the two
        offers a refusal makes, and Make equal. Each leaves the model as it
        found it."""
        pop = p.locator("#value-popover")
        editor = p.get_by_role("textbox", name="value")
        rows = lambda: {r["path"]: r for r in client.get("/api/params")[1]["parameters"]}  # noqa: E731

        def click_value(path):
            ink = p.locator(f"section.model button.ink[data-path='{path}']")
            ink.scroll_into_view_if_needed()
            p.wait_for_timeout(900)
            ink.click()
            return ink

        # the variable's row says how many follow it, its popover which
        assert p.locator("section.model .row[data-row='vars.Bm'] .why").inner_text() == "used by 1"
        click_value("vars.Bm")
        _see(pop.get_by_text("Followed by La Biso"))
        # its limits, through a removal and a declaration the server makes
        pop.get_by_role("textbox", name="lower limit").fill("0")
        pop.get_by_role("textbox", name="upper limit").click()
        pop.get_by_role("textbox", name="upper limit").fill("10")
        p.keyboard.press("Tab")
        p.keyboard.press("Escape")
        applied()
        now = rows()
        assert (now["vars.Bm"]["lo"], now["vars.Bm"]["hi"]) == (0.0, 10.0), now["vars.Bm"]
        assert now["phases.0.atoms.0.biso"]["tie"]["terms"] == [["vars.Bm", 1.0]]
        assert now["phases.0.atoms.0.biso"]["value"] == pytest.approx(start)

        # point mode: a click on another value inserts its name, and the
        # values the formula names are outlined
        click_value("phases.0.atoms.1.biso")
        _btn(pop, "Use a formula").click()
        p.keyboard.type("2*")
        # the pane scrolls to the value, and the formula stays open
        scale = click_value("phases.1.scale")
        assert editor.input_value() == "= 2*phases.1.scale", editor.input_value()
        assert "ref" in (scale.get_attribute("class") or "")
        p.keyboard.press("Escape")
        p.keyboard.press("Escape")
        _frames(p)
        assert not p.locator("section.model button.ink.ref").count()

        # Create on a name nothing defines: it is declared, pending
        click_value("phases.0.atoms.1.biso")
        _btn(pop, "Use a formula").click()
        p.keyboard.type("Bq")
        p.keyboard.press("Enter")
        _btn(pop, "Create Bq").click()
        p.wait_for_function("!document.querySelector('#value-popover')", timeout=10_000)
        _see(p.locator("section.model .row[data-row='vars.Bq']"))
        _revert(p)
        assert not p.locator("section.model .row[data-row='vars.Bq']").count()

        # a parameter in a formula that is not linear: made a
        # user variable, tied, and the formula reads the variable
        click_value("phases.0.atoms.1.biso")
        _btn(pop, "Use a formula").click()
        p.keyboard.type("exp(phases.0.scale)")
        p.keyboard.press("Enter")
        _btn(pop, "Make phases.0.scale a user variable").click()
        p.wait_for_function("!document.querySelector('#value-popover')", timeout=10_000)
        _see(p.locator("section.model .row[data-row='vars.phases_0_scale']"))
        _revert(p)

        # Make equal: two values picked with ⌘, one popover, one tie_equal
        follower = "phases.1.atoms.1.biso"
        was = rows()[follower]["value"]
        for path in ("phases.0.atoms.1.biso", follower):
            ink = p.locator(f"section.model button.ink[data-path='{path}']")
            ink.scroll_into_view_if_needed()
            p.wait_for_timeout(900)
            ink.click(modifiers=["ControlOrMeta"])  # Ctrl off a Mac (WP-2385)
        click_value(follower)
        _see(pop.get_by_text("2 values"))
        _btn(pop, "Make equal").click()
        applied()
        assert rows()[follower]["tie"]["terms"] == [["phases.0.atoms.1.biso", 1.0]]
        # a number typed over the tie unties it and puts the value back
        click_value(follower)
        editor.fill(repr(was))
        p.keyboard.press("Enter")
        applied()
        assert rows()[follower]["tie"] is None
        assert rows()[follower]["value"] == pytest.approx(was)

        # a Biso twice another atom's is a tie (the maintainer asked whether
        # one could be, 2026-12-17): the hint says a linear formula may name
        # parameters, with an example, and the formula it gives is a tie
        click_value(follower)
        _btn(pop, "Use a formula").click()
        hint = pop.locator(".fxhint")
        _see(hint)
        assert hint.inner_text().startswith("A linear formula may name parameters, such as 2*"), \
            hint.inner_text()
        assert "Any other formula may name user variables only." in hint.inner_text()
        p.keyboard.type("2*phases.0.atoms.1.biso")
        p.keyboard.press("Enter")
        p.wait_for_function("!document.querySelector('#value-popover')", timeout=10_000)
        applied()
        tie = rows()[follower]["tie"]
        assert tie and tie["user"] and tie["terms"] == [["phases.0.atoms.1.biso", 2.0]], tie
        click_value(follower)
        editor.fill(repr(was))
        p.keyboard.press("Enter")
        applied()
        assert rows()[follower]["tie"] is None

    def r95(p):
        if not p.locator("section.model button.ink.cue-lo, section.model button.ink.cue-hi").count():
            raise Skip(STATES[95])

    def r96(p):
        p.locator("#param-filter").fill("zzzzqq")
        _see(p.locator(".params p", has_text="Nothing matches"))
        p.locator("#param-filter").fill("")

    def r97(p):
        p.get_by_role("group", name="Refine").get_by_role(
            "button", name=re.compile(r"^Staged")).click()
        open_band(p, "LaB6")
        badge = p.locator("section.model button.badge[data-stage-badge]").first
        _see(badge, timeout=5000)
        n = int(badge.inner_text())
        # the badge jumps to its stage in the Plan tab
        badge.scroll_into_view_if_needed()
        badge.click()
        _see(p.locator(f"section[aria-label=plan] .stg.selected[data-stage='{n - 1}']"))
        # as ticked, the group's box is back
        _model(p, "Parameters")
        p.get_by_role("group", name="Refine").get_by_role("button", name=TICKED_WORD).click()
        _see(p.get_by_role("checkbox", name=re.compile(r"^refine the .* group$")))
        assert not p.locator("section.model [data-stage-badge]").count()

    def phase_menu(p, item):
        _btn(p, "LaB6 actions").click()
        _item(p, item).first.click()
        _frames(p)

    def r121(p):
        _btn(p, "LaB6 actions").click()
        _see(_item(p, "Replace from CIF"))

    def r123_127(p):
        _see(band(p, "LaB6"))
        _see(band(p, "second"))
        _see(band(p, "LaB6").locator(".run"))

    def r124(p):
        phase_menu(p, "Rename")
        _see(p.locator('form[aria-label="Rename the phase"]'))

    def r125(p):
        band(p, "LaB6").locator("button.sgb").click()
        _frames(p)
        dialog = p.get_by_role("dialog", name=re.compile(r"^Change the space group"))
        _see(dialog)
        # the list's columns are headed (round 3, 2026-12-18), and the heads
        # stay at its top while it scrolls, covering no row a click is aimed at
        field = dialog.get_by_role("combobox", name="Space group")
        field.fill("P")
        listing = dialog.locator("#sg-list")
        head = listing.locator(".head")
        _see(head)
        assert head.inner_text().split() == ["No.", "Symbol", "Crystal", "system"], head.inner_text()
        listing.evaluate("(l) => { l.scrollTop = 400; }")
        p.wait_for_timeout(300)
        assert abs(head.bounding_box()["y"] - listing.bounding_box()["y"]) < 1
        below = listing.evaluate("""(l) => {
          const edge = l.querySelector('.head').getBoundingClientRect().bottom;
          return [...l.querySelectorAll('[role=option]')]
            .findIndex((o) => o.getBoundingClientRect().top >= edge - 0.5); }""")
        option = listing.locator("[role=option]").nth(below)
        number = option.locator(".num").inner_text()
        option.click()
        p.wait_for_function("(f) => f.value !== 'P'", arg=field.element_handle())
        from rietx.gui.symmetry import space_group_table
        numbers = {r["xhm"]: str(r["number"]) for r in space_group_table()}
        assert numbers[field.input_value()] == number, (field.input_value(), number)
        # a row the arrow keys walk to above the view lands clear of the heads
        field.fill("P")
        field.focus()
        for key in ["ArrowDown"] * 20 + ["ArrowUp"] * 8:
            p.keyboard.press(key)
        _frames(p)
        hidden = listing.evaluate("""(l) => {
          const edge = l.querySelector('.head').getBoundingClientRect().bottom;
          return l.querySelector('[role=option][aria-selected=true]').getBoundingClientRect().top
            - edge; }""")
        assert hidden >= -0.5, hidden
        # the filters and a typed crystal system narrow the list (WP-2399)
        options = listing.locator("[role=option]")
        field.fill("")
        dialog.get_by_label("Centring").select_option("R")
        assert options.count() == 14
        dialog.get_by_label("Crystal system").select_option("cubic")
        dialog.get_by_label("Centring").select_option("F")
        assert options.count() == 14
        dialog.get_by_label("Crystal system").select_option("")
        dialog.get_by_label("Centring").select_option("")
        field.fill("cubic F")
        assert options.count() == 14

    def atom_menu(p):
        open_band(p, "LaB6")
        p.locator("table.atomtab tr[data-atom]").first.click(button="right")
        _see(p.locator('[role=menu][aria-label="Atom"]'))

    def r128(p):
        # typed in the row since WP-2388, where the menu held both
        open_band(p, "LaB6")
        for field, text in (("label", "La"), ("species", "La")):
            p.locator(f'.atomtab [data-path="phases.0.atoms.0.{field}"]').click()
            editor = p.locator("input.editor")
            _see(editor)
            assert editor.get_attribute("aria-label") == field
            assert editor.input_value().startswith(text)
            p.keyboard.press("Escape")

    def r130(p):
        atom_menu(p)
        _item(p, "Anisotropic ADPs").first.click()
        _frames(p)
        try:
            # the matrix (the maintainer's ruling of 2026-12-17): La on its
            # cubic site has one free element, and the rest name it or read 0
            matrix = p.locator("table.atomtab tr.uij")
            _see(matrix.first.locator('[data-u="U₁₁"] button.ink'), timeout=5000)
            _see(matrix.nth(1).locator('[data-u="U₂₂"] .rel').filter(has_text="= U₁₁"))
            _see(matrix.first.locator('[data-u="U₁₂"] .rel').filter(has_text="0"))
            _matrix_round_2(p, matrix)
        finally:
            # back to isotropic, through the menu that turned it on
            atom_menu(p)
            _item(p, "Anisotropic ADPs").first.click()
            p.wait_for_function("!document.querySelector('table.atomtab tr.uij')", timeout=5000)
            _wait_idle(client)
            _refit(client)

    def _matrix_round_2(p, matrix):
        """The maintainer's answers of 2026-12-17: x, y and z head their
        columns; each U^ij element is named; one box frees the whole tensor
        and the matrix's own ⋯ frees one element; and the row's ⋯ sits
        clickable inside its gutter, clear of the name, no taller than the
        row (each measured with a real click)."""
        heads = p.locator("table.atomtab thead").first
        assert [t.strip() for t in heads.locator("th.axis").all_inner_texts()] == ["x", "y", "z"]
        assert heads.locator("tr.group th[colspan='3']").inner_text().strip().endswith("Position")
        assert matrix.first.locator('[data-u="U₁₁"] .ul').inner_text() == "U₁₁"
        assert matrix.nth(2).locator('[data-u="U₃₃"] .ul').inner_text() == "U₃₃"
        # one box, the whole tensor: La's one ADP DOF goes free in one Apply.
        # A fresh page refines by the staged plan, and the box is there too,
        # as an atom's other boxes are (WP-2388)
        tensor = p.get_by_role("checkbox", name="refine La's whole Uij", exact=True)
        tensor.click()
        _btn(p.locator(".actions"), "Apply").click()
        p.wait_for_function("[...document.querySelectorAll('.actions button')]"
                            ".every((b) => b.textContent.trim() !== 'Apply' || b.disabled)",
                            timeout=15_000)
        _wait_idle(client)
        free = {r["path"]: r["vary"] for r in client.get("/api/params")[1]["parameters"]
                if r["path"].startswith("phases.0.atoms.0.adp.")}
        assert free and all(free.values()), free
        # the matrix's ⋯ lists the free element; unticking it fixes the tensor
        more = _btn(p, "La Uij actions")
        matrix.first.hover()
        more.click()
        item = p.get_by_role("menuitemcheckbox", name="Refine U₁₁", exact=True)
        assert item.get_attribute("aria-checked") == "true"
        item.click()
        assert item.get_attribute("aria-checked") == "false"
        p.keyboard.press("Escape")
        assert not tensor.is_checked()
        _revert(p)
        # the row's ⋯: both edges take a real click, inside the panel and its
        # row, clear of the name's box
        row = p.locator("table.atomtab tr[data-atom]").first
        row.hover()
        dots = _btn(row, "La actions")
        box, rbox = dots.bounding_box(), row.bounding_box()
        # the name's whole box, which is the click target beside the ⋯
        name = row.locator("td.aname .ink.name").bounding_box()
        panel = p.locator("section.model").bounding_box()
        assert box["x"] >= panel["x"] + 4 and box["height"] <= rbox["height"], (box, rbox, panel)
        assert box["x"] + box["width"] <= name["x"], (box, name)
        for x in (box["x"] + 0.5, box["x"] + box["width"] - 0.5):
            p.mouse.click(x, box["y"] + box["height"] / 2)
            _see(p.locator('[role=menu][aria-label="Atom"]'))
            p.keyboard.press("Escape")
            row.hover()

    def r131(p):
        atom_menu(p)
        _see(_item(p, "Delete"))
        p.keyboard.press("Escape")
        phase_menu(p, "Add atom")
        _see(p.locator('form[aria-label="Add an atom"]'))
        p.keyboard.press("Escape")
        # Delete on a selected row deletes the atom at once, as the menu's
        # Delete does; History's Restore brings it back, here a checkout
        status, before = client.get("/api/params")
        assert status == 200, before
        atoms = p.locator("table.atomtab tr[data-atom]")
        n = atoms.count()
        # the Wyckoff letter: the label and species cells open their editors
        atoms.first.locator("td:nth-child(3)").click()
        _see(p.locator("table.atomtab tr[data-atom].sel"), timeout=1500)
        p.keyboard.press("Delete")
        try:
            p.wait_for_function(
                f"document.querySelectorAll('table.atomtab tr[data-atom]').length === {n - 1}",
                timeout=5000)
        finally:
            _wait_idle(client)
            status, out = client.post("/api/history/checkout", {"node_id": before["head"]})
            assert status == 200, out
            _refit(client)

    def instrument(p):
        _btn(p, "Instrument actions").click()
        _item(p, "Source and geometry").first.click()
        dialog = p.get_by_role("dialog", name="Instrument")
        _see(dialog)
        return dialog

    def r133(p):
        dialog = instrument(p)
        _see(dialog.get_by_text("Load an instrument profile"))
        p.keyboard.press("Escape")
        p.locator("header .fm-name").click()
        _item(p, "Export").first.hover()
        _see(_item(p, "Instrument profile"))

    def r134(p):
        dialog = instrument(p)
        _see(dialog.get_by_role("combobox", name="Geometry"))

    def r135(p):
        _see(band(p, "Instrument"))

    def r138(p):
        p.locator("section.model button.ink[data-path]").first.click()
        editor = p.get_by_role("textbox", name="value")
        editor.fill("abc")
        editor.press("Enter")
        _frames(p)
        _see(p.locator(".params p.bad, .actions .pending", has_text=re.compile("invalid|not a number|number")))
        p.keyboard.press("Escape")
        _revert(p)

    return url, [(84, r84), (86, r86_88), (87, r86_88), (88, r86_88), (89, r89), (90, r90_91),
                 (91, r90_91), (92, r92), (93, r93), (94, r94), (95, r95), (96, r96),
                 (121, r121), (123, r123_127), (126, r123_127),
                 (127, r123_127), (129, r90_91), (124, r124), (125, r125), (128, r128),
                 (130, r130), (131, r131), (133, r133), (134, r134), (135, r135), (138, r138),
                 (83, r83), (234, r83), (85, r85), (233, r85), (97, r97), (136, _skip(136))]


def interactive_probes(state):
    url, client = state

    def enter(p):
        _model(p, "Interactive")
        _see(p.locator("section.model .interactive h3"))

    def r98_101(p):
        enter(p)
        name = p.locator("section.model .interactive button.pname").first
        name.click()
        dialog = p.get_by_role("dialog", name=re.compile(r"^Scale for"))
        _see(dialog)
        _see(dialog.get_by_role("group", name="Scale"))
        _see(_btn(dialog, "Default"))
        p.keyboard.press("Escape")
        typed = p.locator("section.model .interactive button[aria-label^='Type a value for']").first
        typed.click()
        _see(p.locator("section.model .interactive input.typed"))
        p.keyboard.press("Escape")
        from tests.test_gui_layout_browser import _drag

        track = p.locator('section.model .interactive input[type="range"]').first
        value = int(track.input_value()) / 1000
        _drag(p, track, value, min(1.0, value + 0.3))
        back = p.locator("section.model .interactive button[aria-label^='Back to the last fit']")
        _see(back)
        back.first.click()
        _see(p.locator("section.model .interactive .track .mark"))

    return url, [(98, r98_101), (99, r98_101), (100, r98_101), (101, r98_101),
                 (102, r98_101), (103, _skip(103))]


def plan_probes(state):
    url, client = state

    def enter(p):
        _plan(p)

    def r104(p):
        # Save as new plan…, kept in the state directory (the maintainer's
        # ruling of 2026-12-17): save an edited plan under a name, load it,
        # delete it, then put the preset the project held back
        enter(p)
        name = p.locator("section[aria-label=plan] header button.mbtn").first
        preset = name.inner_text().strip()
        name.click()
        _see(_item(p, "Plan settings"))
        _see(_item(p, "Revert to"))
        # two groups (the maintainer, 2026-12-18): "Saved plans" only once one is saved
        menu = p.get_by_role("menu")
        _see(menu.get_by_role("group", name="Built-in plans", exact=True).get_by_role("menuitemradio").first)
        assert menu.get_by_role("group", name="Saved plans", exact=True).count() == 0
        p.keyboard.press("Escape")
        _btn(p, "+ Stage").click()
        name.click()
        _item(p, "Save as new plan").first.click()
        form = p.locator('form[aria-label="Save as new plan"]')
        box = form.get_by_role("textbox", name="Name")
        box.fill("Walk plan")
        box.press("Enter")
        form.wait_for(state="hidden")
        _revert(p)
        name.click()
        _see(p.get_by_role("menu").get_by_role("group", name="Saved plans", exact=True)
             .get_by_role("menuitemradio", name="Walk plan"))
        _item(p, "Walk plan").first.click()
        p.wait_for_function(
            "[...document.querySelectorAll('section[aria-label=plan] header button.mbtn')]"
            ".some((b) => b.textContent.includes('Walk plan'))", timeout=10_000)
        name.click()
        _item(p, "Delete this plan").first.click()
        p.wait_for_function(
            "[...document.querySelectorAll('section[aria-label=plan] header button.mbtn')]"
            ".some((b) => b.textContent.includes(\"This project's plan\"))", timeout=10_000)
        name.click()
        _item(p, preset).first.click()
        _frames(p)

    def r105_108(p):
        enter(p)
        _see(_btn(p, "+ Stage"))
        _see(_btn(p, "Move stage 1"))
        _see(_btn(p, "Delete stage 1"))
        _btn(p, "Stage 1 actions").click()
        _see(_item(p, "Run this stage"))
        p.keyboard.press("Escape")
        p.locator("section[aria-label=plan] .stg[data-stage]").first.click(button="right")
        _see(p.locator('[role=menu][aria-label="Stage"]'))

    def r109(p):
        enter(p)
        _btn(p, "+ Add").first.click()
        _see(p.get_by_role("dialog", name=re.compile(r"^Add to stage")))
        _see(p.get_by_role("textbox", name="Search parameters"))

    def r110(p):
        # the default plan fixes nothing, so give stage 2 a fix through the
        # Free row's picker, then reach the Fix row's own + Add
        enter(p)
        _btn(p, "+ Add").nth(1).click()
        picker = p.get_by_role("dialog", name="Add to stage 2")
        picker.get_by_role("radio", name="Fix").click()
        picker.locator("button.op:enabled").first.click()
        p.keyboard.press("Escape")
        _frames(p)
        try:
            fix = p.locator("section[aria-label=plan] .stg[data-stage='1'] .stg2").filter(has_text="Fix")
            add = fix.get_by_role("button", name="+ Add", exact=True)
            _see(add, timeout=1500)
            add.click()
            _see(p.get_by_role("dialog", name="Add to stage 2").get_by_role(
                "radio", name="Fix", checked=True))
            p.keyboard.press("Escape")
        finally:
            _revert(p)

    def r111(p):
        enter(p)
        facts = p.locator("section[aria-label=plan] button.facts").first
        facts.click()
        _see(p.locator("section[aria-label=plan] .lists"))

    def r112(p):
        enter(p)
        _btn(p, "+ Stage").click()
        _see(p.locator("section[aria-label=plan]").get_by_text("not applied"))
        _revert(p)

    def r113(p):
        enter(p)
        _btn(p, "Stage 1 actions").click()
        _item(p, "Stage settings").first.click()
        _see(p.locator('[aria-label="Stage 1 settings"]'))

    def r114(p):
        enter(p)
        _see(p.locator("section[aria-label=plan] .stg.out"))
        _see(p.locator("section[aria-label=plan]").get_by_text("Never freed"))

    def r116(p):
        enter(p)
        p.locator("section[aria-label=plan] header button.mbtn").first.click()
        _item(p, "Plan settings").first.click()
        _see(p.locator("#plan-guard"))

    def r117(p):
        enter(p)
        names = p.locator(STAGE_NAMES).count
        n = names()
        _btn(p, "+ Stage").click()
        _frames(p)
        assert names() == n + 1
        p.locator("section[aria-label=plan] header").click()
        p.keyboard.press("ControlOrMeta+z")
        _frames(p)
        assert names() == n, "⌘Z did not undo the plan edit"
        p.keyboard.press("ControlOrMeta+Shift+z")
        _frames(p)
        assert names() == n + 1, "⇧⌘Z did not redo it"
        _revert(p)
        # every edit in the window: a value edit is undone by ⌘Z too
        _edit_a_value(p)
        p.mouse.click(5, 450)
        p.keyboard.press("ControlOrMeta+z")
        _frames(p)
        pending = p.locator(".actions .pending").inner_text().strip()
        _revert(p)
        assert pending == "", "⌘Z did not undo a value edit"

    def r107_232(p):
        enter(p)
        p.locator("section[aria-label=plan] .stg[data-stage]").first.click()
        p.mouse.click(5, 450)
        p.keyboard.press(".")
        _wait_refining(p)
        p.keyboard.press("ControlOrMeta+Period")
        _frames(p)

    return url, [(104, r104), (105, r105_108), (106, r105_108), (107, r105_108),
                 (108, r105_108), (109, r109), (110, r110), (111, r111), (112, r112),
                 (113, r113), (114, r114), (116, r116), (117, r117), (232, r107_232),
                 (115, _skip(115))]


def text_probes(state):
    url, client = state

    def enter(p):
        _model(p, "Text")
        _see(p.locator("section[aria-label=text] .cm-editor"), timeout=15_000)

    def r139_140(p):
        enter(p)
        _see(p.locator("section[aria-label=text] .file", has_text=".rxt"))
        _see(p.locator("section[aria-label=text] .sync"))

    def r141_145(p):
        enter(p)
        p.locator("section[aria-label=text] .cm-content").click()
        p.keyboard.press("ControlOrMeta+End")
        p.keyboard.type("\nnonsense words here\n")
        _see(p.locator(".actions .pending", has_text="pending"), timeout=8000)
        _see(p.get_by_role("list", name="Problems").get_by_role("button"), timeout=8000)
        _revert(p)

    def r144(p):
        enter(p)
        if not p.locator("section[aria-label=text] .notice").count():
            raise Skip(STATES[144])

    def r229(p):
        # ⌘⏎ in the editor is its Apply, never a Refine (WP-2231 settled call 14)
        enter(p)
        p.locator("section[aria-label=text] .cm-content").click()
        said = p.locator("footer.statusbar .run").inner_text()
        p.keyboard.press("ControlOrMeta+Enter")
        _frames(p)
        assert p.locator("footer.statusbar .run").inner_text() == said
        assert p.locator(".actions button.refine").inner_text().strip() != "Refining…"
        p.mouse.click(5, 450)
        p.keyboard.press("ControlOrMeta+Enter")
        _wait_refining(p)
        p.keyboard.press("ControlOrMeta+Period")

    return url, [(139, r139_140), (140, r139_140), (143, r139_140), (141, r141_145),
                 (145, r141_145), (144, r144), (229, r229), (142, _skip(142))]


def bottom_probes(state):
    url, client = state

    def r147_151(p):
        _bottom(p, "Console")
        _see(p.locator("section[aria-label=console] .log .entry"))
        _see(_btn(p.locator("section.bottom"), "Copy"))
        _see(p.locator("section.bottom > .grip"))

    def history(p):
        _bottom(p, "History")
        _btn(p.get_by_role("group", name="History view"), "Table").click()
        _see(p.locator("table.hist tbody tr[data-node]"))

    def r152_156(p):
        history(p)
        _see(p.locator("section.bottom .tabs [role=tab]", has_text=re.compile(r"^History\s*\d")))
        row = p.locator("table.hist tbody tr[data-node]").nth(1)
        # read before the pointer is on it: the window's tooltip then holds the words
        assert row.get_attribute("title"), "a row carries no API call in its tooltip"
        row.click()
        _see(p.locator('aside[aria-label="Node details"]'))
        _see(row.get_by_role("button", name="Compare"))
        row.click(button="right")
        for item in ("Compare values", "Make current", "Branch from here", "Name", "Note"):
            _see(_item(p, item))
        _item(p, "Compare values").first.click()
        aside = p.locator('aside[aria-label="Compare values"]')
        _see(aside)
        _see(aside.get_by_role("textbox", name="Filter parameters"))

    def r156_restore(p):
        history(p)
        _see(p.locator("table.hist tbody tr[data-node]").nth(1).get_by_role("button", name="Restore"))

    def report(p):
        _bottom(p, "Report")
        _see(p.locator("section.bottom p.summary"), timeout=30_000)

    def r161(p):
        p.locator("footer.statusbar button.findings").click()
        _see(p.locator("section.bottom .tabs [role=tab][aria-selected=true]", has_text="Report"))
        _see(p.locator("section.bottom .head", has_text="Rwp"))

    def r163_168(p):
        report(p)
        _see(p.locator("section.bottom h3", has_text="Fit diagnostics"))
        _see(p.locator("section.bottom h3", has_text="Suggestions"))

    def r165(p):
        report(p)
        apply = _btn(p.locator("section.bottom"), "Apply")
        if not apply.count():
            raise Skip(STATES[165])
        apply.first.click()
        _see(p.locator("section.bottom .toast", has_text="Applied"), timeout=60_000)
        _see(_btn(p.locator("section.bottom .toast"), "Undo"))

    def r168(p):
        report(p)
        if not p.locator("section.bottom").get_by_text("Predicted Δχ²").count():
            raise Skip(STATES[168])

    def r169_253(p):
        report(p)
        rows = p.locator("section.bottom table.regions tbody tr")
        if not rows.count():
            raise Skip("no worst region on this fit")
        rows.first.click()
        _frames(p)
        assert _btn(p.locator(".pattern .gctl"), "Show all").is_enabled(), "a region did not zoom the plot"

    def r170(p):
        report(p)
        rows = p.locator("section.bottom table.peaks tbody tr")
        if not rows.count():
            raise Skip(STATES[170])
        rows.first.click()

    def r171(p):
        report(p)
        p.locator("section.bottom details.advanced > summary").click()
        _see(p.locator("section.bottom details.advanced[open]"))

    def r172(p):
        report(p)
        if not p.locator("section.bottom").get_by_text("Nothing suggested").count():
            raise Skip("this fit has suggestions, so the empty state is not drawn")

    def r173(p):
        p.mouse.click(5, 450)
        p.keyboard.press("Shift+?")
        _see(p.get_by_role("dialog", name="Keyboard shortcuts"))

    return url, [(147, r147_151), (148, r147_151), (149, r147_151), (151, r147_151),
                 (152, r152_156), (153, r152_156), (154, r152_156), (155, r152_156),
                 (156, r156_restore), (158, r152_156), (161, r161), (163, r163_168),
                 (166, r163_168), (167, r163_168), (168, r168), (169, r169_253),
                 (253, r169_253), (170, r170), (171, r171), (172, r172), (173, r173),
                 (165, r165), (150, _skip(150)), (164, _skip(164))]


def fresh_probes(state):
    url, client = state

    def r54(p):
        # a project with a pattern always draws it, so the state the line is
        # for is made here: the curves route answers that there is no result
        body = json.dumps({"error": {"code": "NO_RESULT", "message": "no result"}})
        route = "**/api/result/curves*"
        p.route(route, lambda r: r.fulfill(status=409, content_type="application/json", body=body))
        try:
            _graph(p, "Peaks")
            _graph(p, "Pattern")
            empty = p.locator(".pattern p.empty")
            _see(empty, timeout=5000)
            refine = _btn(empty, "Refine")
            _see(refine, timeout=1500)
            assert refine.is_enabled(), "the empty state's Refine is refused"
        finally:
            p.unroute(route)

    def r34(p):
        _see(p.locator(".legend .key button.gut"))
        absent = p.locator(".legend .key button.gut[disabled]")
        if not absent.count():
            raise Skip(STATES[34])
        assert absent.first.get_attribute("title"), "an absent curve gives no reason"

    def r62(p):
        _graph(p, "Peaks")
        _see(p.locator(".peaksgraph .empty, .peaksgraph p", has_text="No fitted peaks"))

    def r159(p):
        _bottom(p, "History")
        tab = p.locator("section.bottom .tabs [role=tab]", has_text=re.compile(r"^History"))
        count = re.sub(r"\D", "", tab.inner_text())
        if count and int(count) > 0:
            raise Skip(STATES[159])
        _see(p.locator("section.bottom").get_by_text("No history"))

    return url, [(54, r54), (34, r34), (62, r62), (159, r159)]


def keys_probes(state):
    url, client = state

    def palette(p):
        p.mouse.click(5, 450)
        p.keyboard.press("ControlOrMeta+k")
        _see(p.locator('input[placeholder="what would you like to do?"]'))
        return [t.strip() for t in p.locator(".backdrop .panel li .label").all_inner_texts()]

    def r228_241(p):
        labels = palette(p)
        assert labels, "the palette lists no command"
        _see(p.locator(".backdrop .panel li kbd"))
        _see(p.locator(".backdrop .panel li .echo:not(:empty)"))
        p.keyboard.press("ArrowDown")
        _see(p.locator(".backdrop .panel li.on"))

    def r242(p):
        # a phase's command is named from the structure, which Parameters
        # reads after the page draws; a person opens the palette later than this.
        # Two phases name one command each ("Change space group of second…").
        _see(p.locator("section.model button.ink[data-path]").first)
        # "Run the stage" is named from the plan's selected stage, which on a
        # Windows machine loaded about a second after Parameters drew; wait
        # for the (hidden) Plan tab to hold a stage row (WP-2385)
        p.wait_for_function("document.querySelector('.stg[data-stage]') !== null")
        labels = palette(p)
        missing = [c for c in PALETTE if not any(label.startswith(c) for label in labels)]
        assert not missing, f"the palette lacks {missing}"

    def r231(p):
        p.mouse.click(5, 450)
        p.keyboard.press("r")
        _wait_refining(p)
        p.keyboard.press("ControlOrMeta+Period")

    def r235(p):
        p.mouse.click(5, 450)
        p.keyboard.press("ControlOrMeta+s")
        _see(p.locator(".fm-toast", has_text="Saved"))
        p.keyboard.press("ControlOrMeta+o")
        _see(p.get_by_role("dialog", name="browse the filesystem"))
        p.keyboard.press("Escape")
        p.keyboard.press("ControlOrMeta+Shift+s")
        _see(p.get_by_role("dialog", name=re.compile("Save a copy")).or_(
            p.locator('[aria-label="Save a copy"]')))

    def r237(p):
        _btn(p.locator(".pattern .gctl"), "View").click()
        _item(p, "Set the fitted range").first.click()
        _see(p.locator(".armnote"))
        p.keyboard.press("Escape")
        _frames(p)
        assert not p.locator(".armnote").count()

    def r238_240(p):
        p.mouse.click(5, 450)
        p.keyboard.press("Shift+?")
        dialog = p.get_by_role("dialog", name="Keyboard shortcuts")
        _see(dialog)
        text = dialog.inner_text()
        mod = _mod(p)  # the list writes Ctrl+ off a Mac (WP-2385)
        for k in ("B", "J", ",", "K", "."):
            assert mod + k in text, f"{mod}{k} is not in the list of keys"

    def r239(p):
        p.mouse.click(5, 450)
        p.keyboard.press("ControlOrMeta+j")
        _see(p.locator("section.bottom"))

    def r243(p):
        term = p.locator("section.model span.help[role=button]").first
        term.click()
        _see(p.get_by_role("dialog").get_by_role("link", name=re.compile("manual")))

    def r244(p):
        _model(p, "Parameters")
        held = p.locator("section.model .params .mark [role=button]").first
        _see(held)
        # a scroll closes an explanation, and under load the click's own scroll
        # was reported after the click
        held.scroll_into_view_if_needed()
        _frames(p)
        held.click()
        _see(p.get_by_role("dialog"))

    def r245(p):
        tip = _btn(p, "Hide the graphs").get_attribute("title") or ""
        assert "\n" in tip and f"{_mod(p)}B" in tip, tip  # Ctrl+B off a Mac (WP-2385)

    def r246(p):
        for tab, label in (("Pattern", "About the Pattern graph"), ("Peaks", "About the Peaks graph"),
                           ("Background", "About the Background graph"),
                           ("Structure", "About the Structure graph")):
            _graph(p, tab)
            _see(_btn(p, label))
        for tab in ("Parameters", "Interactive", "Plan", "Text"):
            _model(p, tab)
            _see(_btn(p, f"About the {tab} tab"))
        _bottom(p, "History")
        _see(_btn(p, "About the History tab"))

    def r249(p):
        for name in ("Graphs", "Model", "Console, history and report"):
            if name.startswith("Console"):
                _bottom(p, "Console")
            _see(p.get_by_role("tablist", name=name))

    def r250(p):
        p.set_viewport_size({"width": 700, "height": 900})
        _frames(p, 6)
        try:
            _see(p.locator(".app.stacked"))
        finally:
            p.set_viewport_size({"width": 1440, "height": 900})
            _frames(p, 6)

    def r251(p):
        grip = p.locator("section.model > .grip").first
        before = p.locator("section.model").bounding_box()["width"]
        box = grip.bounding_box()
        x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        p.mouse.move(x, y)
        p.mouse.down()
        p.mouse.move(x - 80, y, steps=10)
        p.mouse.up()
        _frames(p)
        moved = p.locator("section.model").bounding_box()["width"]
        assert abs(moved - before) > 40, "the sash did not move"
        p.reload()
        p.wait_for_selector("section.graphs .tabs button")
        _frames(p, 6)
        kept = p.locator("section.model").bounding_box()["width"]
        assert abs(kept - moved) < 2, f"width {moved:.0f} came back as {kept:.0f} after a reload"

    def r252(p):
        _see(p.locator("section.model .band .run").filter(has=p.locator("sub, sup, i, em, span")))

    def r248(p):
        _btn(p, "Settings").click()
        _see(p.locator("[role=dialog] .about"))

    return url, [(228, r228_241), (241, r228_241), (242, r242), (231, r231), (235, r235),
                 (237, r237), (238, r238_240), (240, r238_240), (230, r237), (239, r239),
                 (243, r243), (244, r244), (245, r245), (246, r246), (249, r249), (250, r250),
                 (252, r252), (248, r248), (236, _undo_everything), (251, r251)]


def _undo_everything(p):
    """Rows 117 and 236: ⌘Z takes back every edit in the window, the newest
    first whichever panel made it, and ⇧⌘Z makes it again."""
    def pending():
        return p.locator(".actions .pending").inner_text().strip()

    def stages():
        return p.locator(STAGE_NAMES).count()

    try:
        _edit_a_value(p)
        assert pending(), "the value edit is not pending"
        _plan(p)
        n = stages()
        _btn(p, "+ Stage").click()
        _frames(p)
        assert stages() == n + 1
        p.mouse.click(5, 450)
        p.keyboard.press("ControlOrMeta+z")
        _frames(p)
        assert stages() == n, "⌘Z did not take back the newest edit, the plan's"
        assert pending(), "⌘Z took back the value edit with the plan's"
        p.keyboard.press("ControlOrMeta+z")
        _frames(p)
        assert pending() == "", "⌘Z did not undo a value edit"
        p.keyboard.press("ControlOrMeta+Shift+z")
        _frames(p)
        assert pending(), "⇧⌘Z did not make the value edit again"
    finally:
        _revert(p)


def bare_probes(state):
    url, client = state

    def r122(p):
        _see(p.locator(".params p", has_text="No phase yet"))
        _see(p.locator(".params").get_by_role("button", name=re.compile(r"^Add")))

    return url, [(122, r122)]


def indexing_probes(state):
    url, client = state

    def enter(p):
        _workflow(p, "Peaks and indexing")
        _see(p.locator("nav.steps button.step"))

    def picked(p):
        enter(p)
        # the list arrives after the steps are drawn, and only an unpicked
        # pattern has the button: wait for one of the two before choosing
        rows = p.locator("table.lines tbody tr")
        pick = p.locator(".foot").get_by_role("button", name="Pick peaks", exact=True)
        rows.or_(pick).first.wait_for(state="attached", timeout=30_000)
        if not rows.count():
            pick.click()
        _see(rows, timeout=60_000)

    def r199(p):
        enter(p)
        _see(p.locator(".foot").get_by_role("button", name="Pick peaks", exact=True))

    def r193_203(p):
        picked(p)
        _see(p.get_by_role("textbox", name="Add a line at 2θ"))
        _see(p.get_by_role("group", name="Show"))
        _see(p.locator(".steppane:not(.gone) summary", has_text="Notes from the picker"))
        _see(p.locator("table.lines input[type=checkbox]"))
        p.locator(".steppane:not(.gone) summary", has_text="Picking settings").click()
        _see(p.locator(".steppane:not(.gone)").get_by_role("button", name="Pick peaks"))

    def r202_fit(p):
        picked(p)
        _step(p, "Fit peaks")
        p.get_by_role("group", name="Groups shown").get_by_role(
            "button", name=re.compile("^All groups")).click()
        _graph(p, "Peaks")
        _see(p.locator(".peakfits button.refit"), timeout=60_000)

    def r51(p):
        picked(p)
        _graph(p, "Pattern")
        rows = p.locator("table.lines tbody tr")
        n = rows.count()
        over, box = _over(p)
        p.mouse.click(box["x"] + box["width"] * 0.47, box["y"] + box["height"] * 0.3)
        _frames(p)
        bar = p.get_by_role("toolbar", name="Peak line")
        if not bar.count():
            p.wait_for_function(f"document.querySelectorAll('table.lines tbody tr').length > {n}",
                                timeout=20_000)
            rows.first.click()
            _frames(p)
        lens = p.get_by_role("toolbar", name="Peak line")
        _see(lens)
        _see(_btn(lens, "Delete the line"))

    def r55(p):
        # the highlight itself, read off the DOM: a pixel comparison passed here
        # while nothing was wired, on three corner pixels one grey level apart
        picked(p)
        _graph(p, "Pattern")
        lit = p.locator(".pattern .lensmark.lit, .pattern .litline")
        assert not lit.count(), "a line is lit before any hover"
        # a used line, so it has a lens; the chosen line has its own ring
        row = p.locator("table.lines tbody tr:not(.off):not(.sel)").nth(1)
        row.hover()
        _frames(p, 2)
        _see(lit, timeout=1500)
        assert "lit" in (row.get_attribute("class") or ""), "the hovered row is not lit"
        # a used line at the whole view has a lens, so its ring is the mark
        ring = p.locator(".pattern .lensmark.lit")
        assert ring.count() == 1, "the hovered line's lens has no ring"
        # and back: the pointer on that lens lights its row
        box = ring.first.bounding_box()
        p.mouse.move(2, 2)
        _frames(p, 2)
        assert not lit.count(), "the ring stayed after the pointer left the row"
        p.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, steps=4)
        _frames(p, 2)
        assert p.locator("table.lines tbody tr.lit").count() == 1, "hovering a lens lights no row"
        _see(ring, timeout=1500)
        p.mouse.move(2, 2)

    def searched(p):
        picked(p)
        _step(p, "Index")
        if not p.locator("table.cands tbody tr").count():
            p.locator(".steppane:not(.gone) .foot").get_by_role(
                "button", name=re.compile(r"^Index")).first.click()
            _see(p.locator(".steppane:not(.gone) h3", has_text=re.compile("Searching|Found so far")),
                 timeout=30_000)
            _see(p.locator(".steppane:not(.gone) .foot").get_by_role("button", name="Stop"))
        _see(p.locator("table.cands tbody tr"), timeout=180_000)

    def r195_206(p):
        searched(p)
        _see(p.get_by_role("group", name="Crystal systems"))
        _see(p.get_by_role("textbox", name="Largest cell volume"))
        _see(p.get_by_role("group", name="Time limit"))
        # what the search covered: the shortlist's own line, and the coverage
        # line only where something went unsearched (`Candidates.svelte`)
        _see(p.locator(".steppane:not(.gone) h3", has_text=re.compile("Found|candidates", re.I)))
        _see(p.locator(".steppane:not(.gone) summary", has_text="Notes from the search"))

    def r38(p):
        searched(p)
        p.locator("table.cands tbody tr").first.click()
        _frames(p)
        _see(p.locator(".legend .gut", has_text=re.compile(r"#\d")), timeout=1500)

    def r56(p):
        searched(p)
        _graph(p, "Pattern")
        before = _picture(p, ".pattern .host")
        p.locator("table.cands tbody tr").nth(1).hover()
        _frames(p, 4)
        assert _changed(before, _picture(p, ".pattern .host")) >= CHANGED_PIXELS, \
            "hovering a candidate draws no lines"

    def r207_209(p):
        searched(p)
        foot = p.locator(".steppane:not(.gone) .foot")
        p.locator("table.cands tbody tr").first.click()
        foot.get_by_role("button", name=re.compile(r"^Judge #1")).click()
        _see(p.locator(".steppane:not(.gone) h3", has_text="Grade"))
        _btn(p, "Screen extinctions").click()
        _see(p.locator("table.classes tbody tr"), timeout=180_000)
        _see(p.get_by_role("group", name="Space group"))
        _see(foot.get_by_role("button", name="Adopt as a Pawley start"))

    return url, [(199, r199), (193, r193_203), (194, r193_203), (200, r193_203),
                 (201, r193_203), (203, r193_203), (202, r202_fit), (51, r51), (55, r55),
                 (195, r195_206), (196, r195_206), (197, r195_206), (198, r195_206),
                 (204, r195_206), (205, r195_206), (206, r195_206), (38, r38), (56, r56),
                 (207, r207_209), (208, r207_209), (209, r207_209)]


def series_probes(state):
    url, files = state

    def enter(p):
        _workflow(p, "Series")
        _see(p.locator("nav.steps button.step"))

    def r179(p):
        enter(p)
        _see(p.locator(".wfsteps").get_by_text("No patterns yet"))
        _see(_btn(p, "Add files…"))

    def r192(p):
        enter(p)
        _step(p, "Results")
        _see(p.locator(".wfsteps").get_by_text("Not run yet"))

    def loaded(p):
        enter(p)
        if not p.locator("table.rows tbody tr").count():
            with p.expect_file_chooser() as chooser:
                _btn(p, "Add files…").click()
            chooser.value.set_files([str(f) for f in files])
            p.wait_for_function("document.querySelectorAll('table.rows tbody tr').length === 3")

    def r176_181(p):
        loaded(p)
        _see(p.get_by_role("button", name=re.compile(r"^Sort by")))
        _see(p.get_by_role("group", name="Order"))
        _see(_btn(p, "Run series").or_(p.locator(".foot button", has_text="Run")))
        p.locator(".wfsteps summary", has_text="More settings").click()
        _see(p.get_by_role("textbox", name="Parameters carried from one pattern to the next"))

    def r178(p):
        loaded(p)
        heads = " ".join(p.locator("table.rows thead th").all_inner_texts())
        assert "σ" in heads and "2θ" in heads, f"the table's columns are {heads!r}"

    def run(p):
        loaded(p)
        if p.locator(".wfsteps").get_by_text("Not run yet").count() or not _results_ready(p):
            _step(p, "Run")
            p.locator(".steppane:not(.gone) .foot, .wfsteps .foot").get_by_role(
                "button", name=re.compile(r"^Run")).first.click()
            p.wait_for_function("!document.querySelector('footer .stopslot button:enabled')",
                                timeout=300_000)
            _frames(p)
        _step(p, "Results")
        _see(p.locator(".wfsteps").get_by_text("Largest walk gap").or_(
            p.locator(".wfsteps dt")), timeout=60_000)

    def r174_191(p):
        run(p)
        _see(p.locator(".wfsteps summary", has_text="Largest steps"))
        _see(_btn(p, "Save table…"))
        p.locator(".wfsteps table tbody tr").first.click()
        _see(p.locator(".wfsteps table tbody tr.sel"))

    def r182_186(p):
        run(p)
        _graph(p, "Trends")
        _btn(p.locator("section.graphs"), "Plot").click()
        _see(p.locator('[role=menu][aria-label="Plot"]'))
        p.keyboard.press("Escape")
        _see(p.locator('.gutter[aria-label="Walks"] button.gut').or_(
            p.locator("section.graphs .gut")))
        canvas = p.locator("section.graphs canvas").first
        box = canvas.bounding_box()
        p.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, button="right")
        _see(_item(p, "Save image"))

    def r188(p):
        run(p)
        _step(p, "First fit")
        _see(_btn(p, "Open in Refinement"))

    def r191(p):
        run(p)
        if not p.locator(".wfsteps summary", has_text="Warnings across the series").count():
            raise Skip("this series fires no fence")

    return url, [(179, r179), (192, r192), (176, r176_181), (177, r176_181), (180, r176_181),
                 (181, r176_181), (178, r178), (174, r174_191), (187, r174_191),
                 (185, r182_186), (182, r182_186), (183, r182_186), (184, r182_186),
                 (186, r182_186), (188, r188), (191, r191)]


def _results_ready(p) -> bool:
    _step(p, "Results")
    return not p.locator(".wfsteps").get_by_text("Not run yet").count()


def start_probes(url):

    def r212_217(p):
        _see(p.locator('section[aria-label="Start"]'))
        _see(_btn(p, "New project…"))
        _see(_btn(p, "Open…"))
        _see(p.get_by_role("link", name="Manual"))
        _see(p.get_by_role("link", name="Tutorials"))
        p.get_by_role("button", name=re.compile(r"^More for ")).first.click()
        _see(_item(p, "Open"))
        p.keyboard.press("Escape")
        more = p.get_by_role("button", name=re.compile(r"^More for the .* example"))
        _see(more)
        more.first.click()
        _see(_item(p, "Open a fresh copy"))

    def r213(p):
        start = p.locator('section[aria-label="Start"]')
        _see(start.get_by_role("img", name="rietx"))
        _see(start.get_by_text(re.compile(r"^Version \S+$")))

    def r219_220(p):
        _btn(p, "New project…").click()
        dialog = p.get_by_role("dialog", name="New project")
        _see(dialog)
        _see(dialog.get_by_role("button", name=re.compile(r"^Add phase")))
        _see(dialog.get_by_role("button", name=re.compile(r"^Create")))

    def r224(p):
        _btn(p, "Open…").click()
        _see(p.get_by_role("dialog", name="browse the filesystem"))

    return url, [(212, r212_217), (213, r213), (215, r212_217), (216, r212_217),
                 (217, r212_217), (219, r219_220), (220, r219_220), (224, r224),
                 (218, _skip(218)), (214, _skip(214))]


def file_probes(state):
    url, client = state

    def file_menu(p):
        p.locator("header .fm-name").click()
        _see(p.locator('[role=menu][aria-label="File"]'))

    def r221(p):
        file_menu(p)
        for item in ("New project", "Open", "Open recent", "Save a copy", "Rename", "Move to",
                     "Export", "Close project"):
            _see(_item(p, item))

    def r222_226(p):
        file_menu(p)
        _item(p, "Export").first.hover()
        for item in ("Refined structure (CIF)", "Reflections (CSV)", "Phase fractions (CSV)",
                     "Fit report (HTML)", "Result (JSON)", "Instrument profile (JSON)",
                     "Console as a Python script"):
            _see(_item(p, item))
        _item(p, "Result (JSON)").first.click()
        dialog = p.get_by_role("dialog", name=re.compile(r"^Export"))
        _see(dialog)
        _see(_btn(dialog, "Export"))

    def r223(p):
        p.mouse.click(5, 450)
        p.keyboard.press("ControlOrMeta+s")
        _see(p.locator(".fm-toast", has_text="Saved"))

    def r227(p):
        page2 = _open(p.context.browser, url, keep_recovery=True)
        try:
            _edit_a_value(page2)
            _see(page2.locator(".actions .pending", has_text="pending"))
            page2.wait_for_timeout(1500)  # the recovery copy is written on a debounce
            page2.reload()
            dialog = page2.get_by_role("dialog", name="Unapplied edits")
            _see(dialog, timeout=10_000)
            _btn(dialog, "Discard").click()
        finally:
            page2.close()

    return url, [(221, r221), (222, r222_226), (225, r222_226), (226, r222_226),
                 (223, r223), (227, r227)]


# -- the tests ---------------------------------------------------------------------

#: Each section's probes, the fixture it runs on, and a row list it must cover.
SECTIONS = {
    "frame": (frame_probes, "fitted"),
    "pattern": (pattern_probes, "fitted"),
    "graphs": (graphs_probes, "fitted"),
    "params": (params_probes, "fitted"),
    "interactive": (interactive_probes, "fitted"),
    "plan": (plan_probes, "fitted"),
    "text": (text_probes, "fitted"),
    "bottom": (bottom_probes, "fitted"),
    "fresh": (fresh_probes, "fresh"),
    "bare": (bare_probes, "bare"),
    "keys": (keys_probes, "fitted"),
    "file": (file_probes, "fitted"),
    "start": (start_probes, "start"),
    "indexing": (indexing_probes, "indexing"),
    "series": (series_probes, "series"),
}


def test_the_walk_covers_every_row_once():
    """Every inventory row is either removed or walked by a section, none by two
    sections, and every gap or state names a walked row."""
    walked: dict[int, str] = {}
    twice = []
    for section, (build, _) in SECTIONS.items():
        _, probes = build("" if section == "start" else ("", None))
        for row in {r for r, _ in probes} - {0}:
            if row in walked:
                twice.append(f"row {row} in {walked[row]} and {section}")
            walked[row] = section
    assert not twice, twice
    assert not set(walked) & REMOVED, sorted(set(walked) & REMOVED)
    assert set(walked) | REMOVED == set(range(1, 255)), sorted(
        set(range(1, 255)) - set(walked) - REMOVED)
    assert set(GAPS) <= set(walked) and set(STATES) <= set(walked)
    assert not set(GAPS) & set(STATES)


def _refit(client) -> None:
    """Run the staged plan again where an earlier section left the shared project
    without a fit of its own: a stopped run (row 231) clears it, and a checkout
    (History) leaves one drawn from its node (WP-2406). The exports wait on one."""
    _wait_idle(client, timeout=300)
    status, answer = client.get("/api/result")
    if status == 200 and not answer["result"]["redrawn"]:
        return
    status, answer = client.post("/api/run", {"kind": "fit"})
    assert status == 200, answer
    _wait_idle(client, timeout=300)


@pytest.mark.parametrize("section", list(SECTIONS))
def test_every_row_of_the_section_is_reached(browser, request, section):
    """Walk one section of the inventory on a fresh page and pin what it found."""
    build, fixture = SECTIONS[section]
    state = request.getfixturevalue(fixture)
    if fixture == "fitted":
        _refit(state[1])
    url, probes = build(state)
    ready = 'section[aria-label="Start"]' if section == "start" else "section.graphs .tabs button"
    page = _open(browser, url, ready=ready)
    try:
        got = _walk(page, probes, ready)
        got.pop(0, None)
        _judge(section, got, page.errors)
    finally:
        page.close()
