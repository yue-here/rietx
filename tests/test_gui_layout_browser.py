"""WP-2123: no click moves the GUI's layout unless the click asks it to.

The maintainer's interaction rule, ruled 2026-11-07, is that pressing a control
may change what a region shows and never where the regions are. A collapse
button asks for a move, so it is the one exception. jsdom has no layout, so
this file asks chromium: it clicks every other shell control on a fresh page,
with a real mouse click, and compares the boxes of the shell's landmarks
before and after. A landmark that moved by more than a pixel fails, named by
its selector and the control that moved it.

Two starting states are swept: a wide window with the two sides beside each
other, and a narrow one below the one-column threshold, where they stack.

Driven through playwright, which is not a dependency, so the module skips where
the package or a cached chromium is missing, as its siblings do. That includes
CI.
"""

from __future__ import annotations

import re

import pytest

from rietx.gui import GuiSession
from tests.test_gui_server import Client, _project, _start, _wait_idle

playwright = pytest.importorskip("playwright")
from playwright.sync_api import sync_playwright  # noqa: E402

from tests.test_watch_browser import _chromium  # noqa: E402

#: The shell's regions and the controls that stay put inside them. A panel's
#: own content is not here: a tab click is meant to change it.
LANDMARKS = [
    "#app > header", "#app > header > button.toggle", "#app > header > .bar",
    "#app > header .controls > *",
    ".plotcol", ".plotcol > nav.tabs", ".gtitle", ".side", ".side > nav.tabs",
    ".actions", ".actions .segmented", ".actions .go > *", ".console",
]

#: Every landmark's box, keyed by its selector and its place among the matches.
SNAP = """(selectors) => {
  const out = {};
  selectors.forEach((sel) => {
    [...document.querySelectorAll(sel)].forEach((e, i) => {
      if (!e.getClientRects().length) return;
      const r = e.getBoundingClientRect();
      out[`${sel} #${i}`] = [r.x, r.y, r.width, r.height];
    });
  });
  return out;
}"""

#: The controls the sweep presses, each with a label the failure can name.
#: A collapse button asks for the layout to change; Refine runs a fit and has a
#: test of its own; Cancel is disabled while idle.
CONTROLS = """() => [...document.querySelectorAll(
    "#app > header .bar button, .plotcol > nav.tabs button, .side > nav.tabs button, .actions button")]
  .filter((b) => b.getClientRects().length && !b.disabled && !b.classList.contains("refine"))
  .map((b) => (b.getAttribute("aria-label") || b.textContent || "").trim())"""

WIDTHS = {"wide": 1300, "stacked": 700}


def _serve(tmp_path_factory, name: str):
    from tests.test_project import _write_xye
    from tests.test_refine_synthetic import synthesize

    data = _write_xye(tmp_path_factory.mktemp(f"{name}-data") / "synth.xye", synthesize())
    project = _project(tmp_path_factory.mktemp(name) / "sample.rex", data)
    session = GuiSession(project, state_dir=tmp_path_factory.mktemp(f"{name}-state"))
    httpd = _start(session)
    client = Client(httpd.server_address[1])
    status, run = client.post("/api/run", {"kind": "stage", "stage": {
        "name": "scale", "turn_on": ["phases.*.scale"], "max_iter": 5}})
    assert status == 200, run
    _wait_idle(client)
    return httpd, client


@pytest.fixture(scope="module")
def gui(tmp_path_factory):
    """A project with one fitted stage, served as ``rietx gui`` serves it."""
    httpd, client = _serve(tmp_path_factory, "layout")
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


def _open(browser, url: str, width: int):
    page = browser.new_page(viewport={"width": width, "height": 900})
    page.errors = []
    page.on("pageerror", lambda exc: page.errors.append(str(exc)))
    # a dialog left open would hold every later click; none is expected here
    page.on("dialog", lambda dialog: dialog.dismiss())
    _keep_no_edits(page)
    page.goto(url)
    page.wait_for_selector(".actions button.refine")
    page.evaluate("document.fonts.ready")
    _frames(page)
    return page


def _keep_no_edits(page) -> None:
    """Answer the recovery route in the page, so no test inherits another's pending edit.

    A fixture here serves one session to many tests, and a test that leaves an
    edit pending leaves a recovery copy (WP-2209). The next page would offer it
    in a modal dialog over every control. Clearing the copy before each page
    races the closing page's own last write, so the route never reaches the
    server. Recovery is tested in ``tests/test_gui_recovery_browser.py``.
    """
    page.route("**/api/recovery", lambda route: route.fulfill(
        status=200, content_type="application/json", body='{"draft": null}'))


def _frames(page, n: int = 3) -> None:
    """Wait ``n`` animation frames, which is when a paint has happened, never a timer."""
    page.evaluate("n => new Promise(r => { const f = k => k ? requestAnimationFrame(() => f(k - 1)) : r(); f(n); })", n)


def _moved(before: dict, after: dict) -> list[str]:
    out = []
    for key, box in before.items():
        if key not in after:
            continue
        delta = [b - a for a, b in zip(box, after[key])]
        if any(abs(d) > 1 for d in delta):
            out.append(f"{key} dx={delta[0]:.0f} dy={delta[1]:.0f} "
                       f"dw={delta[2]:.0f} dh={delta[3]:.0f}")
    return out


def _press(page, label: str) -> None:
    """A real mouse click on the control carrying ``label``, never a scripted one."""
    candidates = page.locator(
        "#app > header .bar button, .plotcol > nav.tabs button, .side > nav.tabs button, .actions button")
    for i in range(candidates.count()):
        button = candidates.nth(i)
        name = (button.get_attribute("aria-label") or button.text_content() or "").strip()
        if name == label and button.is_visible() and button.is_enabled():
            button.click()
            return
    raise AssertionError(f"no enabled control named {label!r}")


@pytest.mark.parametrize("state", list(WIDTHS))
def test_no_shell_control_moves_the_layout(browser, gui, state):
    url, _ = gui
    page = _open(browser, url, WIDTHS[state])
    labels = page.evaluate(CONTROLS)
    page.close()
    assert len(labels) > 15, labels

    failures = []
    for label in labels:
        page = _open(browser, url, WIDTHS[state])
        before = page.evaluate(SNAP, LANDMARKS)
        _press(page, label)
        _frames(page)
        moved = _moved(before, page.evaluate(SNAP, LANDMARKS))
        if moved:
            failures.append(f"{label!r}: " + "; ".join(moved[:4]))
        # the palette is an overlay over a still layout; close it the way a person does
        page.keyboard.press("Escape")
        assert not page.errors, page.errors
        page.close()
    assert not failures, "\n".join(failures)


@pytest.mark.parametrize("state", list(WIDTHS))
def test_a_pending_edit_moves_nothing_in_the_action_bar(browser, gui, state):
    """The first edit adds the pending count and turns Refine into "Apply and
    refine". Both have reserved widths, so neither pushes a neighbour."""
    url, _ = gui
    page = _open(browser, url, WIDTHS[state])
    value = page.locator(".params .row button.ink").first
    before = page.evaluate(SNAP, LANDMARKS)
    value.click()
    # a leading digit changes any value: the editor opens on the full value,
    # where a trailing one can sit past the double's last digit (WP-2223)
    page.keyboard.press("Home")
    page.keyboard.type("1")
    page.keyboard.press("Enter")
    _frames(page)
    assert "pending" in page.locator(".actions .pending").text_content()
    assert "Apply and refine" in page.locator(".actions button.refine").text_content()
    moved = _moved(before, page.evaluate(SNAP, LANDMARKS))
    page.locator(".actions button", has_text="Revert").click()
    _frames(page)
    assert not page.errors, page.errors
    page.close()
    assert not moved, moved


#: The pending slot's width against its messages' ink, in the slot's own font:
#: what it shows now, and the longest count it can show, "99 pending edits".
SLOT_ROOM = """() => {
  const slot = document.querySelector(".actions .pending");
  const ctx = document.createElement("canvas").getContext("2d");
  ctx.font = getComputedStyle(slot).font;
  const ink = (text) => ctx.measureText(text).width;
  return {room: slot.clientWidth, shown: slot.textContent.trim(),
          ink: ink(slot.textContent.trim()), longest: ink("99 pending edits"),
          title: slot.getAttribute("title") || ""};
}"""


@pytest.mark.parametrize("state", list(WIDTHS))
def test_an_invalid_edit_is_said_in_full_and_moves_nothing(browser, gui, state):
    """The slot says an edit is invalid in words it has room for, the reason
    rides in its tooltip, and nothing in the shell moves to say either."""
    url, _ = gui
    page = _open(browser, url, WIDTHS[state])
    value = page.locator(".params .row button.ink").first
    before = page.evaluate(SNAP, LANDMARKS)
    value.click()
    page.keyboard.press("ControlOrMeta+a")
    page.keyboard.type("abc")
    page.keyboard.press("Enter")
    _frames(page)
    slot = page.evaluate(SLOT_ROOM)
    moved = _moved(before, page.evaluate(SNAP, LANDMARKS))
    page.locator(".actions button", has_text="Revert").click()
    _frames(page)
    assert not page.errors, page.errors
    page.close()
    assert slot["shown"] == "invalid edit", slot
    assert "not a number" in slot["title"], slot
    assert slot["ink"] <= slot["room"] and slot["longest"] <= slot["room"], slot
    assert not moved, moved


#: The Parameters panel's own pieces (WP-2126). A press on a box, a number or a
#: padlock changes what a row shows and never where any row is.
PANEL_LANDMARKS = [
    ".params > header", ".params .band", ".params .head", ".params .row",
    ".params .fold", ".params .atomtab tr", ".params .ink", ".params .slot",
]

#: Each panel landmark's box in the scroller's content coordinates, so that
#: the scroll a click into view makes is not read as a move.
PANEL_SNAP = """(selectors) => {
  const pane = document.querySelector(".params .scroller");
  const origin = pane.getBoundingClientRect();
  const out = {};
  selectors.forEach((sel) => {
    [...document.querySelectorAll(sel)].forEach((e, i) => {
      if (!e.getClientRects().length) return;
      const r = e.getBoundingClientRect();
      const inside = pane.contains(e);
      const x = inside ? r.x - origin.x + pane.scrollLeft : r.x;
      const y = inside ? r.y - origin.y + pane.scrollTop : r.y;
      out[`${sel} #${i}`] = [x, y, r.width, r.height];
    });
  });
  return out;
}"""

#: The panel's controls. A band, a group heading and a fold line open and
#: close what is under them, so they ask for a move; the rest may not make one.
PANEL_CONTROLS = {
    "box": ".params input[type=checkbox]",
    "number": ".params button.ink",
    "padlock": ".params button.lock",
}
PANEL_DISCLOSURES = {
    "band": ".params .band button.bt",
    "group": ".params .head button.ht",
    "fold": ".params button.fold",
}


@pytest.mark.parametrize("state", list(WIDTHS))
def test_no_parameters_control_moves_the_layout(browser, gui, state):
    """The prototype's layout-shift check, ported: every box, number and
    padlock in the Parameters panel is pressed once, with a real click on a
    fresh page, and no landmark of the shell or the panel may move. A
    disclosure moves what is under it, by request, so only the shell and the
    control itself are held still for it."""
    url, _ = gui
    page = _open(browser, url, WIDTHS[state])
    counts = {name: page.locator(sel).count()
              for name, sel in {**PANEL_CONTROLS, **PANEL_DISCLOSURES}.items()}
    page.close()
    assert counts["box"] >= 5 and counts["number"] >= 5 and counts["group"] >= 3, counts

    failures = []
    for kind, selector in {**PANEL_CONTROLS, **PANEL_DISCLOSURES}.items():
        asked = kind in PANEL_DISCLOSURES
        for i in range(counts[kind]):
            page = _open(browser, url, WIDTHS[state])
            control = page.locator(selector).nth(i)
            if not control.is_visible() or not control.is_enabled():
                page.close()
                continue
            control.scroll_into_view_if_needed()
            _frames(page)
            shell = page.evaluate(SNAP, LANDMARKS)
            panel = page.evaluate(PANEL_SNAP, [f"{selector}"] if asked else PANEL_LANDMARKS)
            control.click()
            _frames(page)
            moved = _moved(shell, page.evaluate(SNAP, LANDMARKS))
            panel_after = page.evaluate(PANEL_SNAP, [f"{selector}"] if asked else PANEL_LANDMARKS)
            moved += _moved({k: v for k, v in panel.items() if not asked or k == f"{selector} #{i}"},
                            panel_after)
            if moved:
                failures.append(f"{kind} {i}: " + "; ".join(moved[:4]))
            # a number's press opens the editor, which floats; close it the
            # way a person does, and the closing may not move anything either
            if kind == "number":
                page.keyboard.press("Escape")
                _frames(page)
                again = _moved(panel, page.evaluate(PANEL_SNAP, PANEL_LANDMARKS))
                if again:
                    failures.append(f"{kind} {i} closed: " + "; ".join(again[:4]))
            assert not page.errors, page.errors
            page.close()
    assert not failures, "\n".join(failures)


@pytest.mark.parametrize("state", list(WIDTHS))
def test_a_collapse_button_stays_where_it_was(browser, gui, state):
    """Each side's button sits at its own end of the header, and pressing one
    moves the regions as asked while neither button moves."""
    url, _ = gui
    page = _open(browser, url, WIDTHS[state])
    toggles = "#app > header > button.toggle"
    for index in (0, 1):
        before = page.evaluate(SNAP, [toggles])
        page.locator(toggles).nth(index).click()
        _frames(page)
        assert not _moved(before, page.evaluate(SNAP, [toggles])), index
        page.locator(toggles).nth(index).click()
        _frames(page)
        assert not _moved(before, page.evaluate(SNAP, [toggles])), index
    assert not page.errors, page.errors
    page.close()


@pytest.mark.parametrize("state", list(WIDTHS))
def test_refine_stays_on_screen_with_either_side_hidden(browser, gui, state):
    """The action bar ends the model panel, and goes to the foot of the graphs
    while that panel is hidden, so a fit never needs a hidden button."""
    url, _ = gui
    page = _open(browser, url, WIDTHS[state])
    toggles = page.locator("#app > header > button.toggle")
    refine = page.locator(".actions button.refine")
    seen = []
    for index in (0, 1):
        toggles.nth(index).click()
        _frames(page)
        box = refine.bounding_box() if refine.count() == 1 and refine.is_visible() else None
        seen.append(box is not None and box["y"] + box["height"] <= 900
                    and box["x"] + box["width"] <= WIDTHS[state])
        toggles.nth(index).click()
        _frames(page)
    assert not page.errors, page.errors
    page.close()
    assert seen == [True, True], seen


def test_a_phone_width_window_never_scrolls_sideways(browser, gui):
    """Below the threshold the sides stack, so nothing needs a wider window."""
    url, _ = gui
    page = _open(browser, url, 420)
    assert page.locator(".panes.stacked").count() == 1
    overflow = page.evaluate(
        "document.documentElement.scrollWidth - document.documentElement.clientWidth")
    assert not page.errors, page.errors
    page.close()
    assert overflow <= 0, f"{overflow} px of horizontal scroll at 420 px"


def test_a_refine_moves_nothing_while_it_runs_or_after(browser, tmp_path_factory):
    """Refine starts a run, which changes the pill, the title line and the
    statistics. Each has its place, so the layout holds through the run."""
    httpd, client = _serve(tmp_path_factory, "layout-refine")
    url = f"http://127.0.0.1:{httpd.server_address[1]}/"
    try:
        page = _open(browser, url, WIDTHS["wide"])
        page.locator(".actions button", has_text="As ticked").click()
        _frames(page)
        before = page.evaluate(SNAP, LANDMARKS)
        page.locator(".actions button.refine").click()
        # The fixture already fitted a stage, so "Last fit" and an idle server
        # are both true before the click. Wait for the console's echo, which
        # the page writes once the server has taken the run, and only then for
        # the run to end, or the test passes without a run having happened.
        page.wait_for_function(
            "document.querySelector('.console')?.textContent"
            ".includes('ref.run_stage(Stage(\"cycle\"')")
        _wait_idle(client)
        page.wait_for_selector('.pill[data-state="idle"]')
        page.wait_for_function("document.querySelector('.gtitle .what').textContent === 'Last fit'")
        _frames(page)
        moved = _moved(before, page.evaluate(SNAP, LANDMARKS))
        assert not page.errors, page.errors
        page.close()
    finally:
        httpd.shutdown()
    assert not moved, moved


#: The Background tab's own controls, beside the shell's landmarks (WP-2129).
BACKGROUND_LANDMARKS = LANDMARKS + [
    "section[aria-label=background] .host", "section[aria-label=background] .knobs",
    "section[aria-label=background] .knobs > *", ".term",
]


def test_the_background_tab_holds_still_under_a_hold_and_a_band_press(
        browser, tmp_path_factory):
    """WP-2129. Holding a term moves the head and refetches the band; pressing
    ×5 redraws it. Neither asks for a layout change, so no landmark moves, the
    tab's own controls included. A project of its own: the hold is written."""
    from pathlib import Path

    httpd, client = _serve(tmp_path_factory, "layout-background")
    url = f"http://127.0.0.1:{httpd.server_address[1]}/"
    try:
        # the fixture's stage freed the scale alone; free the terms, or no band
        status, body = client.patch("/api/params", {"vary": {"instrument.background.*": True}})
        assert status == 200, body
        page = _open(browser, url, WIDTHS["wide"])
        page.locator(".plotcol > nav.tabs").get_by_role("button", name="Background", exact=True).click()
        page.wait_for_selector(".term input:not([disabled])")
        page.wait_for_function(
            "document.querySelector('.gtitle .what').textContent === 'Background at the current values'")
        page.wait_for_selector(".band .segmented button:not([disabled])")
        _frames(page)
        out = Path(__file__).parent / "output"
        out.mkdir(exist_ok=True)
        page.screenshot(path=str(out / "gui_background_tab.png"))
        before = page.evaluate(SNAP, BACKGROUND_LANDMARKS)

        head = client.get("/api/project")[1]["head"]
        page.locator(".term", has_text="c1").locator("input").click()
        page.wait_for_function(
            "document.querySelector('.console')?.textContent"
            ".includes('ref.hold(\"instrument.background.c1\")')")
        page.wait_for_selector(".term input:checked:not([disabled])")
        _frames(page)
        assert client.get("/api/project")[1]["head"] != head
        held = page.evaluate(SNAP, BACKGROUND_LANDMARKS)

        page.locator(".band .segmented button", has_text="×5").click()
        _frames(page)
        page.screenshot(path=str(out / "gui_background_tab_x5.png"))
        pressed = page.evaluate(SNAP, BACKGROUND_LANDMARKS)
        assert not page.errors, page.errors
        page.close()
    finally:
        httpd.shutdown()
    assert not _moved(before, held), _moved(before, held)
    assert not _moved(before, pressed), _moved(before, pressed)


#: The Interactive tab's own rows (WP-2128): a drag or a typed value changes a
#: number and a thumb, and never where a row sits.
SLIDER_ROWS = [".side .panel:not(.hidden) .slider", ".side .panel:not(.hidden) .slider .line > *"]

#: Every `rx-preview-redraw` entry's duration, in ms: from the moment a slider's
#: values were set to the second frame after the preview was drawn.
REDRAWS = """() => performance.getEntriesByName("rx-preview-redraw").map((e) => e.duration)"""


def _drag(page, track, frac_from: float, frac_to: float, steps: int = 24) -> None:
    """A real pointer drag along a range input, from one track fraction to another."""
    box = track.bounding_box()
    # the thumb's centre runs from 8 px to 8 px short of the box's ends
    x = lambda f: box["x"] + 8 + (box["width"] - 16) * f  # noqa: E731
    y = box["y"] + box["height"] / 2
    page.mouse.move(x(frac_from), y)
    page.mouse.down()
    for k in range(1, steps + 1):
        page.mouse.move(x(frac_from + (frac_to - frac_from) * k / steps), y)
        _frames(page, 1)
    page.mouse.up()


@pytest.mark.parametrize("state", list(WIDTHS))
def test_a_slider_drag_previews_and_moves_nothing(browser, gui, state):
    """WP-2128: a drag, a typed value, the range pop-up and a peak window's step
    each change what is drawn and never where anything sits. The drag is a real
    pointer drag, so its redraws are what a person would wait for, and their
    latencies are printed as a range."""
    url, _ = gui
    page = _open(browser, url, WIDTHS[state])
    _press(page, "Interactive")
    page.wait_for_selector(".side .panel:not(.hidden) .slider")
    _frames(page)
    marks = LANDMARKS + SLIDER_ROWS
    before = page.evaluate(SNAP, marks)
    failures = []

    track = page.locator('.side .panel:not(.hidden) input[type="range"]').first
    value = int(track.input_value()) / 1000
    _drag(page, track, value, min(1.0, value + 0.3))
    page.wait_for_function(
        "document.querySelector('.gtitle .what').textContent === 'Preview, not refined'")
    _frames(page)
    failures += [f"drag: {m}" for m in _moved(before, page.evaluate(SNAP, marks))]
    assert "pending" in page.locator(".actions .pending").text_content()

    # a typed value: the number is a button, and typing opens over it. The
    # first row's, because a click on a row out of view scrolls the panel, and
    # a scroll moves every row without moving the layout
    page.locator(".side .panel:not(.hidden) button.num").first.click()
    page.wait_for_selector(".side .panel:not(.hidden) input.typed")
    page.wait_for_function("document.activeElement?.classList.contains('typed')")
    # ArrowRight to the end of the selected text. End is a scroll key in a mac
    # text field, and it scrolled the panel 47 px with the caret unmoved
    page.keyboard.press("ArrowRight")
    page.keyboard.type("1")
    page.keyboard.press("Enter")
    _frames(page)
    failures += [f"typed: {m}" for m in _moved(before, page.evaluate(SNAP, marks))]

    # the range pop-up from the parameter's name, closed the way a person does
    page.locator(".side .panel:not(.hidden) button.pname").first.click()
    page.wait_for_selector(".rangepop")
    _frames(page)
    failures += [f"pop-up: {m}" for m in _moved(before, page.evaluate(SNAP, marks))]
    page.keyboard.press("Escape")

    # the Single peaks graph, stepped once while the preview is drawn
    _press(page, "Single peaks")
    page.wait_for_selector(".peakwins canvas")
    page.locator('.peakwins button[aria-label="Next peak"]').first.click()
    _frames(page)
    failures += [f"single peaks: {m}" for m in _moved(before, page.evaluate(SNAP, LANDMARKS))]

    redraws = page.evaluate(REDRAWS)
    page.locator(".actions button", has_text="Revert").click()
    page.wait_for_function("document.querySelector('.gtitle .what').textContent === 'Last fit'")
    assert not page.errors, page.errors
    page.close()
    assert redraws, "no preview was drawn"
    # a runaway guard on one redraw, never a timer: the route answers in tens
    # of ms on this synthetic pattern
    assert max(redraws) < 5000, redraws
    print(f"\n[{state}] {len(redraws)} preview redraws, drag to redraw "
          f"{min(redraws):.0f}-{max(redraws):.0f} ms")
    assert not failures, "\n".join(failures)


# ---------------------------------------------------------------------------
# WP-2127: the Plan tab
# ---------------------------------------------------------------------------

#: The plan bar and every stage row, beside the shell's landmarks.
PLAN_BAR = ["section[aria-label=plan] > header", "section[aria-label=plan] > header > *"]
PLAN_LANDMARKS = LANDMARKS + PLAN_BAR + ["section[aria-label=plan] li.stage"]

#: The Plan tab's controls, each with a label the failure can name and whether
#: pressing it asks for the layout to change. Adding or removing a stage or a
#: glob, opening a stage's path list and opening its fix row (`+ Fix`, WP-2208)
#: ask; the rest move nothing. A stage's
#: run button starts a fit, which the shell's refine test already covers.
PLAN_CONTROLS = """() => {
  const plan = document.querySelector("section[aria-label=plan]");
  const out = [];
  plan.querySelectorAll("button, [data-handle], summary, input, select").forEach((e, i) => {
    if (!e.getClientRects().length || e.disabled) return;
    const text = (e.getAttribute("aria-label") || e.textContent || e.tagName).trim();
    if (text === "Run this stage") return;
    const asks = e.tagName === "SUMMARY" || text === "+ Stage" || text === "+ Fix"
      || /^Remove /.test(text);
    out.push({index: i, text, asks});
  });
  return out;
}"""

#: Mark one control so a locator can find it, after scrolling it clear of the
#: sticky plan bar: the click itself is playwright's, a real one.
PLAN_MARK = """(index) => {
  const plan = document.querySelector("section[aria-label=plan]");
  const e = plan.querySelectorAll("button, [data-handle], summary, input, select")[index];
  e.scrollIntoView({block: "center"});
  e.setAttribute("data-press", "1");
  return null;
}"""


def _open_plan(browser, url: str, width: int):
    page = _open(browser, url, width)
    page.locator(".side > nav.tabs").get_by_role("button", name="Plan", exact=True).click()
    page.wait_for_selector("section[aria-label=plan] li.stage .rung summary")
    _frames(page)
    return page


@pytest.mark.parametrize("state", list(WIDTHS))
def test_no_plan_control_moves_the_layout_unless_it_asks(browser, gui, state):
    """Every Plan control clicked with a real mouse on a fresh page. None may
    move the shell or the plan bar; one that does not ask for a change may not
    move a stage row either."""
    url, _ = gui
    page = _open_plan(browser, url, WIDTHS[state])
    controls = page.evaluate(PLAN_CONTROLS)
    page.close()
    assert len(controls) > 10, controls

    failures = []
    for control in controls:
        page = _open_plan(browser, url, WIDTHS[state])
        page.evaluate(PLAN_MARK, control["index"])
        # Hovering first lets playwright scroll the control clear of the sticky
        # plan bar, as it does before a click, so the boxes are read after any
        # scroll the harness makes and before anything the page does. Stacked,
        # the panel shows little more than one stage, and that scroll measured
        # 20-24 px.
        target = page.locator("[data-press]")
        target.hover()
        _frames(page)
        watched = LANDMARKS + PLAN_BAR if control["asks"] else PLAN_LANDMARKS
        before = page.evaluate(SNAP, watched)
        target.click()
        _frames(page)
        moved = _moved(before, page.evaluate(SNAP, watched))
        if moved:
            failures.append(f"{control['text']!r}: " + "; ".join(moved[:4]))
        page.keyboard.press("Escape")
        assert not page.errors, page.errors
        page.close()
    assert not failures, "\n".join(failures)


def _names(page) -> list[str]:
    return page.locator("section[aria-label=plan] li.stage input.name").evaluate_all(
        "els => els.map(e => e.value)")


def test_a_drag_on_the_handle_reorders_the_stages(browser, gui):
    """A real pointer drag on the three-line handle lifts a stage and drops it
    where its centre crossed; the edit is one pending edit in the action bar,
    and the bar's Revert puts the plan back. A press with no drag moves nothing."""
    url, _ = gui
    page = _open_plan(browser, url, WIDTHS["wide"])
    # The module's project is shared, and the disclosure mode is saved in it:
    # the shell sweep presses Advanced, which shows every stage field, and that
    # pushes the third handle under the action bar, where a drag presses a
    # button instead. The test is about reordering, so it sets the default
    # mode itself rather than inherit the last one pressed.
    _press(page, "Simple")
    _frames(page)
    names = _names(page)
    assert len(names) >= 3, names

    box = page.locator('[data-handle="2"]').bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    before = page.evaluate(SNAP, PLAN_LANDMARKS)
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.up()
    _frames(page)
    assert _names(page) == names
    assert not _moved(before, page.evaluate(SNAP, PLAN_LANDMARKS))

    top = page.locator('[data-handle="0"]').bounding_box()
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x, top["y"] - 12, steps=8)
    page.mouse.up()
    _frames(page)
    assert _names(page) == [names[2], names[0], names[1], *names[3:]]
    assert page.locator(".actions .pending").text_content() == "1 pending edit"

    # the arrow keys move the focused handle, and ⌘Z takes the move back
    page.locator('[data-handle="0"]').focus()
    page.keyboard.press("ArrowDown")
    _frames(page)
    assert _names(page)[:2] == [names[0], names[2]]
    page.keyboard.press("ControlOrMeta+z")
    _frames(page)
    assert _names(page)[:3] == [names[2], names[0], names[1]]

    page.locator(".actions button", has_text="Revert").click()
    _frames(page)
    assert _names(page) == names
    assert page.locator(".actions .pending").text_content() == ""
    assert not page.errors, page.errors
    page.close()


@pytest.mark.parametrize("state", list(WIDTHS))
def test_a_plan_edit_moves_nothing(browser, gui, state):
    """Typing a stage's name is an edit: the bar counts it and turns Refine into
    "Apply and refine" in reserved slots, and no row or landmark moves."""
    url, _ = gui
    page = _open_plan(browser, url, WIDTHS[state])
    name = page.locator("section[aria-label=plan] li.stage input.name").first
    # the click is the sweep's question; this one is about the typing after it
    name.click()
    _frames(page)
    before = page.evaluate(SNAP, PLAN_LANDMARKS)
    # no End key: on macOS it scrolls the scroller rather than moving the caret
    page.keyboard.type("x")
    _frames(page)
    assert page.locator(".actions .pending").text_content() == "1 pending edit"
    assert "Apply and refine" in page.locator(".actions button.refine").text_content()
    moved = _moved(before, page.evaluate(SNAP, PLAN_LANDMARKS))
    page.locator(".actions button", has_text="Revert").click()
    _frames(page)
    assert not page.errors, page.errors
    page.close()
    assert not moved, moved


def test_a_fix_typed_into_a_stage_lands_in_its_own_row(browser, gui):
    """WP-2208: `+ Fix` opens a stage's fix row with the cursor in its field;
    a glob typed there and entered becomes a chip in that row, the frees row
    keeps its chips, the edit is one pending edit, and nothing above the stage
    moves."""
    url, _ = gui
    page = _open_plan(browser, url, WIDTHS["wide"])
    stage = page.locator("section[aria-label=plan] li.stage").nth(1)
    frees = stage.locator(".frees:not(.fixing) .chip").all_text_contents()
    assert stage.locator(".fixing").count() == 0
    above = ["section[aria-label=plan] li.stage:first-child", *LANDMARKS, *PLAN_BAR]
    before = page.evaluate(SNAP, above)
    stage.get_by_role("button", name="+ Fix", exact=True).click()
    _frames(page)
    assert page.evaluate("document.activeElement.matches('input.add.fix')")
    page.keyboard.type("instrument.zero_shift")
    page.keyboard.press("Enter")
    _frames(page)
    assert stage.locator(".fixing .chip").all_text_contents() == ["instrument.zero_shift"]
    assert stage.locator(".frees:not(.fixing) .chip").all_text_contents() == frees
    assert page.locator(".actions .pending").text_content() == "1 pending edit"
    moved = _moved(before, page.evaluate(SNAP, above))
    page.locator(".actions button", has_text="Revert").click()
    _frames(page)
    assert stage.locator(".fixing").count() == 0
    assert not page.errors, page.errors
    page.close()
    assert not moved, moved


# -- WP-2131: the start screen and the New project dialog ---------------------

#: The start screen's own landmarks: its two columns, their headings and rows.
START_LANDMARKS = [".start .left > *", ".start .right h2", ".start li", ".start .row"]

#: The dialog's rows and their label column.
DIALOG_LANDMARKS = ['[role="dialog"]', ".nrow", ".nlabel"]

#: Each instrument-form label's ink, its column's width, and the gap from the
#: ink to its control.
LABEL_ROOM = """() => [...document.querySelectorAll(".iform .fld")]
  .filter((f) => f.getClientRects().length)
  .map((f) => {
    const label = f.firstElementChild, control = f.lastElementChild;
    const range = document.createRange();
    range.selectNodeContents(label);
    const ink = range.getBoundingClientRect();
    return {label: label.textContent.trim(), room: label.getBoundingClientRect().width,
            ink: ink.width, gap: control.getBoundingClientRect().left - ink.right};
  })"""


@pytest.fixture(scope="module")
def start(tmp_path_factory):
    """A session with no project whose recent list holds one, and a pattern file."""
    from tests.test_project import _write_xye
    from tests.test_refine_synthetic import synthesize

    data = _write_xye(tmp_path_factory.mktemp("start-data") / "synth.xye", synthesize())
    project = _project(tmp_path_factory.mktemp("start") / "sample.rex", data)
    state = tmp_path_factory.mktemp("start-state")
    # one session opens it, which is what writes the recent list
    first = _start(GuiSession(state_dir=state))
    try:
        status, _ = Client(first.server_address[1]).post(
            "/api/project/open", {"path": str(project.path)})
        assert status == 200
    finally:
        first.shutdown()
    httpd = _start(GuiSession(state_dir=state))
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}/", data
    finally:
        httpd.shutdown()


def _open_start(browser, url: str, width: int):
    page = browser.new_page(viewport={"width": width, "height": 900})
    page.errors = []
    page.on("pageerror", lambda exc: page.errors.append(str(exc)))
    page.goto(url)
    page.wait_for_selector(".start .row")
    page.evaluate("document.fonts.ready")
    _frames(page)
    return page


@pytest.mark.parametrize("state", list(WIDTHS))
def test_the_start_screen_holds_still_under_its_menus(browser, start, state):
    """A row's ⋯ appears on hover and opens a menu over the list, so neither
    the hover nor the menu moves a row (WP-2131)."""
    url, _ = start
    page = _open_start(browser, url, WIDTHS[state])
    assert page.locator(".start h2").all_text_contents() == ["Recent", "Examples"]
    before = page.evaluate(SNAP, START_LANDMARKS)
    row = page.locator(".start li").first
    row.hover()
    _frames(page)
    row.locator("button.more").click()
    _frames(page)
    items = row.locator('[role="menuitem"]').all_text_contents()
    moved = _moved(before, page.evaluate(SNAP, START_LANDMARKS))
    page.keyboard.press("Escape")
    _frames(page)
    closed = row.locator('[role="menu"]').count() == 0
    assert not page.errors, page.errors
    page.close()
    assert items == ["Open", "Remove from list"], items
    assert closed
    assert not moved, moved


def test_the_new_project_dialog_holds_still_and_its_labels_fit(browser, start):
    """The dialog keeps its width as a file loads (asked 2026-12-09), its rows
    stay put as its menu opens, and each instrument-form label has room beside
    its control (round 9's Wavelength fix: a 6.5em label column)."""
    url, data = start
    page = _open_start(browser, url, WIDTHS["wide"])
    page.get_by_role("button", name="New project…").click()
    page.wait_for_selector('[role="dialog"]')
    _frames(page)
    sides = ("() => { const r = document.querySelector('[role=dialog]').getBoundingClientRect();"
             " return [r.left, r.right]; }")
    empty = page.evaluate(sides)
    page.locator('.slot input[type="file"]').set_input_files(str(data))
    page.wait_for_selector(".spark path")
    _frames(page)
    loaded = page.evaluate(sides)
    before = page.evaluate(SNAP, DIALOG_LANDMARKS)
    page.get_by_role("button", name="Add phase").click()
    _frames(page)
    items = page.locator('[role="menuitem"]').count()
    moved = _moved(before, page.evaluate(SNAP, DIALOG_LANDMARKS))
    page.keyboard.press("Escape")
    _frames(page)
    still_open = page.locator('[role="dialog"]').count() == 1   # Escape closed the menu only

    page.get_by_role("button", name="Change…").click()
    _frames(page)
    page.locator(".iform select").first.select_option("debye_scherrer")
    _frames(page)
    rows = page.evaluate(LABEL_ROOM)
    assert not page.errors, page.errors
    page.close()
    assert loaded == empty
    assert items == 2 and still_open
    assert not moved, moved
    assert {"Geometry", "wavelength (Å)", "radius (mm)"} <= {r["label"] for r in rows}, rows
    for r in rows:
        assert r["ink"] <= r["room"] + 0.5 and r["gap"] > 0, r


#: How far each label's baseline sits from the first line of what it labels.
#: A zero-size inline-block sits on its line's baseline, so it reads one.
BASELINE_GAPS = """() => {
  const at = (el, where) => {
    const mark = document.createElement("span");
    mark.style.cssText = "display:inline-block;width:0;height:0";
    el.insertAdjacentElement(where, mark);
    const y = mark.getBoundingClientRect().bottom;
    mark.remove();
    return y;
  };
  return [...document.querySelectorAll(".nrow")].map((row) => {
    const first = row.querySelector(
      ".nbody .fname, .nbody .slot > span, .nbody .file span, .nbody p, .nbody .line > span, .nbody .fld > span");
    return {row: row.getAttribute("aria-label"),
            gap: at(row.querySelector(".nlabel"), "afterbegin") - at(first, "afterbegin")};
  });
}"""


def test_the_new_project_rows_share_a_baseline(browser, start):
    """Each row's label and the first line of its body sit on one baseline,
    whether that line holds a file name in mono, plain text or an input
    (WP-2006): centred, the four rows sat at three different heights."""
    url, data = start
    page = _open_start(browser, url, WIDTHS["wide"])
    page.get_by_role("button", name="New project…").click()
    page.wait_for_selector('[role="dialog"]')
    _frames(page)
    empty = page.evaluate(BASELINE_GAPS)
    page.locator('.slot input[type="file"]').set_input_files(str(data))
    page.wait_for_selector(".spark path")
    _frames(page)
    staged = page.evaluate(BASELINE_GAPS)
    assert not page.errors, page.errors
    page.close()
    assert [r["row"] for r in staged] == ["Pattern", "Phases", "Instrument", "Project"]
    for r in empty + staged:
        assert abs(r["gap"]) <= 1, r


def test_the_start_screen_and_dialog_never_scroll_sideways(browser, start):
    """At phone width the start screen stacks its columns and the dialog takes
    the window less its gutter, so neither needs a wider window."""
    url, _ = start
    page = _open_start(browser, url, 420)
    overflow = "document.documentElement.scrollWidth - document.documentElement.clientWidth"
    on_start = page.evaluate(overflow)
    page.get_by_role("button", name="New project…").click()
    page.wait_for_selector('[role="dialog"]')
    _frames(page)
    on_dialog = page.evaluate(overflow)
    width = page.locator('[role="dialog"]').bounding_box()["width"]
    assert not page.errors, page.errors
    page.close()
    assert on_start <= 0 and on_dialog <= 0, (on_start, on_dialog)
    assert width <= 420 - 32 + 1, width


@pytest.fixture
def filemenu(tmp_path_factory):
    """A project of its own, since this test renames its folder."""
    httpd, client = _serve(tmp_path_factory, "filemenu")
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}/", client
    finally:
        httpd.shutdown()


@pytest.mark.parametrize("state", list(WIDTHS))
def test_the_file_menu_moves_nothing(browser, filemenu, state):
    """The File menu on the project name (WP-2133): the menu, both submenus,
    the Save a copy dialog and the rename box are overlays, so walking through
    them with the mouse moves no landmark, and a rename lands in place."""
    url, client = filemenu
    page = _open(browser, url, WIDTHS[state])
    before = page.evaluate(SNAP, LANDMARKS)
    moved: dict[str, list[str]] = {}

    def look(step: str) -> None:
        _frames(page)
        hit = _moved(before, page.evaluate(SNAP, LANDMARKS))
        if hit:
            moved[step] = hit[:4]

    name = page.locator("header .fm-name")
    name.click()
    look("open the menu")
    menu = page.locator(".fm-menu").first
    labels = menu.locator("button.item .label").all_text_contents()
    menu.get_by_role("menuitem", name="Open recent").hover()
    look("hover Open recent")
    menu.get_by_role("menuitem", name="Export").hover()
    look("hover Export")
    kinds = page.locator(".fm-sub button.item .label").all_text_contents()
    menu.get_by_role("menuitem", name="Save a copy…").click()
    page.wait_for_selector('[aria-labelledby="fm-title"]')
    look("Save a copy dialog")
    fields = page.locator('[aria-labelledby="fm-title"] input').evaluate_all(
        "els => els.map((e) => e.value)")
    page.locator('[aria-labelledby="fm-title"]').get_by_role("button", name="Cancel").click()
    look("cancel the dialog")

    name.click()
    page.locator(".fm-menu").get_by_role("menuitem", name="Rename…").click()
    box = page.locator("header input.fm-rename")
    box.wait_for()
    look("rename box")
    box.fill("sample2")
    box.press("Enter")
    page.wait_for_selector("header .fm-name:text('sample2')")
    look("renamed")
    status, doc = client.get("/api/project")
    assert not page.errors, page.errors
    page.close()

    # the reveal row names the platform's file manager (`lib/filemenu.ts:revealLabel`)
    assert labels[6] in ("Show in Finder", "Show in File Explorer", "Open containing folder"), labels
    assert labels[:6] + labels[7:] == ["New project…", "Open…", "Open recent", "Save a copy…",
                                       "Rename…", "Move to…", "Export", "Close project"], labels
    # the series table joined (WP-2243 task 12), and one row opens the dialog for
    # another program's input (WP-2378, PR #2347)
    assert kinds == ["Refined structure (CIF)…", "Reflections (CSV)…", "Phase fractions (CSV)…",
                     "Fit report (HTML)…", "Result (JSON)…", "Instrument profile (JSON)…",
                     "Series table (CSV)…", "For another program…"], kinds
    assert fields[0] == "sample copy", fields
    assert status == 200 and doc["path"].endswith("sample2.rex"), doc
    assert not moved, moved


#: The rebuilt page's frame (WP-2215): its bars, its two columns and their tab
#: strips. A pane's own content is not here: a later piece fills it.
NEXT_LANDMARKS = [
    "header.topbar", "header.topbar > *", "section.graphs", "section.graphs > .tabs",
    "section.model", "section.model > .tabs", "footer.statusbar", "footer.statusbar > *",
]


def _open_next(browser, url: str, width: int, height: int = 900):
    page = browser.new_page(viewport={"width": width, "height": height})
    page.errors = []
    page.on("pageerror", lambda exc: page.errors.append(str(exc)))
    # /next mounts Parameters and its recovery offer (WP-2216), so a copy another
    # test left would hold every click behind the offer's backdrop
    _keep_no_edits(page)
    page.goto(url + "next")
    page.wait_for_selector("section.graphs .tabs button")
    page.evaluate("document.fonts.ready")
    _frames(page)
    return page


def test_no_frame_control_moves_the_rebuilt_layout(browser, gui):
    """Every tab, menu and dialog of the rebuilt frame, pressed with a real click (WP-2215).

    Choosing a workflow that is not built yet swaps the model panel's tab strip for its
    steps, so it is pressed too: the strip must keep its height. The workflow
    button is as wide as the workflow's name, as the prototype's is, so a new
    workflow moves the project name beside it and only the bars are held there.
    """
    url, _ = gui
    failures = []

    def pressing(label, act, close=None, landmarks=NEXT_LANDMARKS):
        page = _open_next(browser, url, 1300)
        before = page.evaluate(SNAP, landmarks)
        act(page)
        _frames(page)
        moved = _moved(before, page.evaluate(SNAP, landmarks))
        if moved:
            failures.append(f"{label!r}: " + "; ".join(moved[:4]))
        if close:
            close(page)
        assert not page.errors, page.errors
        page.close()

    page = _open_next(browser, url, 1300)
    tabs = page.locator("section .tabs [role=tab]").all_text_contents()
    page.close()
    assert len(tabs) == 8, tabs
    for name in tabs:
        pressing(name, lambda p, n=name: p.locator("section .tabs [role=tab]", has_text=n).first.click())

    def escape(p):
        p.keyboard.press("Escape")

    # each strip's ? box floats over the page (the maintainer's look, 2026-11-21, item 6)
    for strip, label in (("graphs", "About the Pattern graph"), ("model", "About the Parameters tab")):
        pressing(f"{strip} ? box", lambda p, n=label: p.get_by_role("button", name=n, exact=True).click(),
                 escape)

    def workflow(name):
        def choose(p):
            p.locator("button.mbtn.wf").click()
            p.get_by_role("menuitemradio", name=name, exact=True).click()
        return choose

    pressing("workflow menu", lambda p: p.locator("button.mbtn.wf").click(), escape)
    pressing("File menu", lambda p: p.locator("header .fm-name").click(), escape)
    pressing("Settings", lambda p: p.get_by_role("button", name="Settings", exact=True).click(),
             escape)
    # a workflow not built yet, and the series workflow, built (WP-2243)
    for label, name in (("Structure solution workflow", "Structure solution (not built yet)"),
                        ("Series workflow", "Series")):
        pressing(label, workflow(name), landmarks=[
            s for s in NEXT_LANDMARKS if s != "header.topbar > *"] + [
            "header.topbar > button.ib"])
    assert not failures, "\n".join(failures)


def test_a_frame_toggle_stays_where_it_was(browser, gui):
    """A collapse toggle asks for a move, and is itself never moved by it (WP-2215)."""
    url, _ = gui
    page = _open_next(browser, url, 1300)
    toggles = {"graphs": "header.topbar > button.ib >> nth=0",
               "model": "header.topbar > button.ib >> nth=-1",
               "console": "footer.statusbar > button.console"}
    boxes = {k: page.locator(sel).bounding_box() for k, sel in toggles.items()}
    moved = []
    for press in ("graphs", "graphs", "model", "model", "console", "console"):
        page.locator(toggles[press]).click()
        _frames(page)
        for k, sel in toggles.items():
            box = page.locator(sel).bounding_box()
            if any(abs(box[c] - boxes[k][c]) > 1 for c in ("x", "y", "width", "height")):
                moved.append(f"{k} after pressing {press}: {box} from {boxes[k]}")
    assert not page.errors, page.errors
    page.close()
    assert not moved, moved


#: Each control on the graph strip that lies outside the strip or the window.
STRIP_OVERRUN = """() => {
  const strip = document.querySelector('section.graphs > .tabs');
  const s = strip.getBoundingClientRect();
  return [...strip.children].filter((k) => k.getClientRects().length).flatMap((k) => {
    const r = k.getBoundingClientRect();
    const name = (k.getAttribute('aria-label') || k.textContent).trim();
    return r.left < s.left - 0.5 || r.right > s.right + 0.5 || r.right > innerWidth + 0.5
      ? [`${name}: ${Math.round(r.left)}-${Math.round(r.right)} past ${Math.round(s.left)}-${Math.round(s.right)}`]
      : [];
  });
}"""


def test_a_narrow_window_keeps_every_graph_tab_on_its_strip(browser, gui):
    """At 1000 x 640 the graph strip's tabs and ``?`` box stay on the strip (WP-2231).

    The model panel opened at its 785 px default whatever the window, so the
    graphs got 215 px and Background, Structure and the ``?`` box ran off the
    strip's right edge, unclickable. The model now gives the width up first. The
    series workflow swaps the graph tabs, so it is swept too. The grip follows a
    real drag at once: it starts from the width the model is drawn at, not the
    wider one it was opened with.
    """
    url, _ = gui
    page = _open_next(browser, url, 1000, 640)
    model = page.locator("section.model")
    grip = page.locator("section.model > .grip")
    width = model.bounding_box()["width"]
    assert width < 785 - 100, width
    box = grip.bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 20, y, steps=4)
    page.mouse.move(x + 40, y, steps=4)
    page.mouse.up()
    _frames(page)
    assert abs(model.bounding_box()["width"] - (width - 40)) <= 1, (width, model.bounding_box())

    for workflow in ("Refinement", "Series"):
        if workflow != "Refinement":
            page.locator("button.mbtn.wf").click()
            page.get_by_role("menuitemradio", name=workflow, exact=True).click()
            _frames(page)
        assert page.evaluate(STRIP_OVERRUN) == [], workflow
        # the row itself, since `#app` clips: the document never scrolls
        assert page.evaluate(
            "(() => { const a = document.querySelector('.app');"
            " return a.scrollWidth - a.clientWidth; })()") <= 0, workflow
        tabs = page.locator("section.graphs > .tabs [role=tab]")
        names = tabs.all_text_contents()
        assert len(names) >= 3, names
        for name in names:
            tab = page.get_by_role("tab", name=name, exact=True)
            tab.click()
            _frames(page)
            assert tab.get_attribute("aria-selected") == "true", (workflow, name)
            assert page.evaluate(STRIP_OVERRUN) == [], (workflow, name)
        help_button = page.locator("section.graphs > .tabs button.help")
        help_button.click()
        assert page.locator(".helpbox[role=dialog]").is_visible(), workflow
        page.keyboard.press("Escape")
        _frames(page)
    assert not page.errors, page.errors
    page.close()


def _frame_min() -> dict[str, int]:
    """The rebuilt frame's floors as ``lib/resize.ts`` states them, read rather than restated."""
    from pathlib import Path

    text = (Path(__file__).resolve().parents[1] / "gui/src/lib/resize.ts").read_text(encoding="utf-8")
    m = re.search(r"FRAME_MIN = \{ graphs: (\d+), model: (\d+) \}", text)
    assert m, "FRAME_MIN moved in lib/resize.ts"
    return {"graphs": int(m[1]), "model": int(m[2])}


#: The graph strip's min-content width, the floor `.graphs` holds in CSS.
STRIP_MIN = """() => { const s = document.querySelector('section.graphs > .tabs');
  const w = s.style.width; s.style.width = 'min-content';
  const m = s.getBoundingClientRect().width; s.style.width = w; return m; }"""


def _box(page, sel: str) -> dict:
    return page.locator(sel).bounding_box()


def test_a_narrow_window_stacks_the_graphs_over_the_model(browser, gui):
    """Below the two floors side by side, the graphs sit above the model (WP-2231).

    The maintainer, 2026-12-02: "we'll also have to build the single column mode".
    At 700 px the model was drawn at 319 px, under its 360 px floor, and its
    strip's ``?`` box left the window. Stacked, both panels take the window's
    width, the grip turns to the model's top edge and follows a real drag, and
    every tab on both strips takes a real click without moving either panel. The
    two arrangements keep their own sizes across a resize. The threshold is
    the sum of the floors in ``lib/resize.ts``, and the graphs' floor is crossed
    against the strip's measured min-content here, the one place it can be.
    """
    url, _ = gui
    floor = _frame_min()
    page = _open_next(browser, url, 700)
    assert page.locator(".app.stacked").count() == 1
    graphs, model = _box(page, "section.graphs"), _box(page, "section.model")
    assert graphs["y"] + graphs["height"] <= model["y"] + 1, (graphs, model)
    assert abs(graphs["width"] - 700) <= 1 and abs(model["width"] - 700) <= 1, (graphs, model)
    assert model["height"] >= 200, model
    assert page.evaluate(STRIP_OVERRUN) == []
    assert page.evaluate("(() => { const a = document.querySelector('.app');"
                         " return a.scrollWidth - a.clientWidth; })()") <= 0
    assert page.evaluate(STRIP_MIN) <= floor["graphs"]

    # the turned grip follows a real drag upward, one pixel for one
    grip = _box(page, "section.model > .grip")
    assert abs(grip["width"] - 700) <= 1, grip
    x, y = grip["x"] + grip["width"] / 2, grip["y"] + grip["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x, y - 40, steps=4)
    page.mouse.move(x, y - 80, steps=4)
    page.mouse.up()
    _frames(page)
    tall = _box(page, "section.model")
    assert abs(tall["height"] - (model["height"] + 80)) <= 1, (model, tall)

    # every tab on both strips, and both ? boxes, by real clicks: nothing moves
    panels = {"graphs": _box(page, "section.graphs"), "model": tall}
    for strip in ("graphs", "model"):
        for name in page.locator(f"section.{strip} > .tabs [role=tab]").all_text_contents():
            tab = page.locator(f"section.{strip} > .tabs").get_by_role("tab", name=name.strip(), exact=True)
            tab.click()
            _frames(page)
            assert tab.get_attribute("aria-selected") == "true", (strip, name)
            for k, sel in (("graphs", "section.graphs"), ("model", "section.model")):
                box = _box(page, sel)
                assert all(abs(box[c] - panels[k][c]) <= 1 for c in box), (strip, name, k, box)
        page.locator(f"section.{strip} > .tabs button.help").click()
        assert page.locator(".helpbox[role=dialog]").is_visible(), strip
        page.keyboard.press("Escape")
        _frames(page)

    # one size per arrangement: widening restores the width, narrowing the height
    page.set_viewport_size({"width": 1300, "height": 900})
    _frames(page)
    assert page.locator(".app.stacked").count() == 0
    side = _box(page, "section.model")
    assert abs(side["y"] - _box(page, "section.graphs")["y"]) <= 1, side
    page.set_viewport_size({"width": 700, "height": 900})
    _frames(page)
    assert abs(_box(page, "section.model")["height"] - tall["height"]) <= 1

    # a dragged height never squeezes the graphs under their floor afterwards:
    # drag the grip to the top bar, open the Console, shorten the window
    grip = _box(page, "section.model > .grip")
    x, y = grip["x"] + grip["width"] / 2, grip["y"] + grip["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x, 40, steps=8)
    page.mouse.up()
    page.locator("footer.statusbar > button.console").click()
    page.set_viewport_size({"width": 700, "height": 650})
    _frames(page)
    assert _box(page, "section.graphs")["height"] >= 199, _box(page, "section.graphs")
    page.locator("footer.statusbar > button.console").click()
    page.set_viewport_size({"width": 700, "height": 900})
    _frames(page)

    # the threshold is the floors' sum: one pixel under it stacks, at it the
    # model keeps its floor and the graph strip keeps every tab
    page.set_viewport_size({"width": floor["graphs"] + floor["model"] - 1, "height": 900})
    _frames(page)
    assert page.locator(".app.stacked").count() == 1
    page.set_viewport_size({"width": floor["graphs"] + floor["model"], "height": 900})
    _frames(page)
    assert page.locator(".app.stacked").count() == 0
    assert _box(page, "section.model")["width"] >= floor["model"] - 1
    assert page.evaluate(STRIP_OVERRUN) == []
    assert not page.errors, page.errors
    page.close()


def _floors_by_density() -> dict[str, dict[str, int]]:
    """Each Settings density's two floors as ``lib/resize.ts`` states them."""
    from pathlib import Path

    text = (Path(__file__).resolve().parents[1] / "gui/src/lib/resize.ts").read_text(encoding="utf-8")
    base = _frame_min()
    out: dict[str, dict[str, int]] = {}
    for panel, name in (("graphs", "GRAPHS_MIN_BY_DENSITY"), ("model", "MODEL_MIN_BY_DENSITY")):
        m = re.search(name + r" = \{\s*reading: (\d+), default: FRAME_MIN\.\w+, compact: (\d+),", text)
        assert m, f"{name} moved in lib/resize.ts"
        for stop, value in (("reading", int(m[1])), ("default", base[panel]), ("compact", int(m[2]))):
            out.setdefault(stop, {})[panel] = value
    return out


#: Every element of the model's tab strip and action bar that crosses the
#: panel's right edge, by its words.
MODEL_OVERRUN = """() => { const m = document.querySelector('section.model'), R = m.getBoundingClientRect().right;
  return [...m.querySelectorAll(':scope > .tabs *, .actions *')].filter(e => {
    const r = e.getBoundingClientRect(); return r.width > 0 && r.right > R + 0.5; })
    .map(e => (e.getAttribute('aria-label') || e.textContent || e.tagName).trim().slice(0, 30)); }"""


@pytest.mark.parametrize("density", ["reading", "default", "compact"])
def test_the_model_at_its_floor_keeps_its_tabs_and_refine_whole(browser, gui, density):
    """At a window of the two floors' sum, the model panel keeps every tab, its ``?`` box and
    the action bar's buttons inside its edge, at every Settings density (WP-2378).

    The floor was the grip's 360 px. At 360 the Refine button sat 62 px past the panel's
    edge at the default density, and at Reading the strip's ``?`` box sat 2 px past it too.
    The floor is now measured per density in ``lib/resize.ts`` and read here.
    """
    url, client = gui
    floors = _floors_by_density()[density]
    status, out = client.post("/api/settings", {"ui": {"density": density}})
    assert status == 200, out
    try:
        page = _open_next(browser, url, floors["graphs"] + floors["model"])
        assert page.evaluate("document.documentElement.dataset.density") == density
        assert page.locator(".app.stacked").count() == 0
        assert abs(_box(page, "section.model")["width"] - floors["model"]) <= 1
        assert page.evaluate(MODEL_OVERRUN) == []
        assert page.locator(".actions .refine").is_visible()
        assert not page.errors, page.errors
        page.close()
    finally:
        client.post("/api/settings", {"ui": {"density": None}})


def test_a_window_under_the_graphs_floor_scrolls_to_the_help_box(browser, gui):
    """At 360 px the page keeps the graph strip's floor and scrolls sideways (WP-2231).

    The maintainer, 2026-12-02: "minimum window width". The strip clipped at
    its floor, so its ``?`` box sat past the window's edge and no click reached
    it. The frame now refuses to lay out narrower than ``FRAME_MIN.graphs``, and
    a person scrolls to the box and clicks it.
    """
    url, _ = gui
    floor = _frame_min()
    page = _open_next(browser, url, 360)
    root = page.evaluate("document.getElementById('app').getBoundingClientRect().width")
    assert abs(root - floor["graphs"]) <= 1, root
    assert page.evaluate(STRIP_MIN) <= floor["graphs"]
    help_button = page.locator("section.graphs > .tabs button.help")
    box = help_button.bounding_box()
    assert box["x"] + box["width"] > 360, box  # past the window's edge at rest
    page.mouse.move(180, 450)
    page.mouse.wheel(floor["graphs"], 0)
    # a wheel's scroll can animate past a few frames under load: wait on the offset
    page.wait_for_function("n => scrollX >= n", arg=floor["graphs"] - 360 - 1)
    _frames(page)
    box = help_button.bounding_box()
    assert box["x"] + box["width"] <= 360 + 0.5, box
    page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    assert page.locator(".helpbox[role=dialog]").is_visible()
    page.keyboard.press("Escape")
    assert not page.errors, page.errors
    page.close()


#: Whether the open help popover is the topmost thing at its own centre, so a
#: click there reaches it rather than a panel or a layer under it.
POPOVER_ON_TOP = """() => {
  const pop = document.querySelector('.popover[role=dialog]');
  if (!pop) return false;
  const r = pop.getBoundingClientRect();
  return !!document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2)?.closest('.popover');
}"""


#: How far each typeset space group's baseline sits below its neighbours', in px,
#: and how far its subscript drops below it. An empty inline-block's bottom edge
#: sits on the baseline of the run it is dropped into, so two such probes compare
#: baselines exactly, which no element box can.
SG_BASELINES = """() => {
  const at = (host, before) => {
    const p = document.createElement('span');
    p.style.cssText = 'display:inline-block;width:0;height:0;padding:0;margin:0;border:0';
    host.insertBefore(p, before ?? host.firstChild);
    const y = p.getBoundingClientRect().bottom;
    p.remove();
    return y;
  };
  return [...document.querySelectorAll('.sg')].filter((sg) => sg.getClientRects().length)
    .map((sg) => {
      const base = at(sg);
      const par = sg.parentElement;
      const near = /flex|grid/.test(getComputedStyle(par).display)
        ? [sg.previousElementSibling, sg.nextElementSibling]
          .filter((s) => s && s.getClientRects().length && s.textContent.trim())
          .map((s) => base - at(s))
        : [base - at(par, sg)];
      const sub = sg.querySelector('sub');
      return {symbol: sg.getAttribute('aria-label') || sg.textContent, near,
              drop: sub ? at(sub, null) - base : null};
    });
}"""


def test_a_space_group_sits_on_its_neighbours_baseline(browser, gui):
    """The phase band's symbol shares the name's baseline (the maintainer, 2026-12-02).

    The phase name, the symbol and the crystal system were three flex items, each
    centred on its own box, and the serif symbol sat about 3 px above the words.
    Both pages' Parameters panels are read: the symbol's baseline is the words', and
    a subscript, where the symbol has one, drops below it as in print.
    """
    url, _ = gui
    for name, page in (("/next", _open_next(browser, url, 1300)), ("today", _open(browser, url, 1300))):
        page.wait_for_selector(".sg")
        rows = page.evaluate(SG_BASELINES)
        assert rows, name
        for row in rows:
            assert row["near"] and all(abs(d) <= 0.5 for d in row["near"]), (name, row)
            assert row["drop"] is None or row["drop"] > 1, (name, row)
        assert not page.errors, page.errors
        page.close()


def test_a_help_term_at_next_opens_its_explanation(browser, gui):
    """A parameter's name at /next opens its help popover (WP-2244).

    Until this WP only today's page mounted the popover, so every help term at
    /next did nothing when clicked. The click is a real one; the popover must be
    on top, inside the window and holding focus, and Esc hands focus back."""
    url, _ = gui
    page = _open_next(browser, url, 1300)
    term = page.locator("[data-row] .label .help").first
    term.scroll_into_view_if_needed()
    name = term.text_content().strip()
    assert page.locator(".popover").count() == 0
    term.click()
    _frames(page)
    popover = page.locator(".popover[role=dialog]")
    assert popover.count() == 1, f"clicking {name!r} opened nothing"
    title = popover.locator("h2").text_content().strip()
    assert title and title == popover.get_attribute("aria-label")
    assert "Not described yet" not in popover.text_content(), title
    assert popover.locator("a", has_text="in the manual").count() == 1
    assert term.get_attribute("aria-expanded") == "true"
    assert page.evaluate(POPOVER_ON_TOP)
    box = popover.bounding_box()
    assert box["x"] >= 0 and box["y"] >= 0
    assert box["x"] + box["width"] <= 1300 and box["y"] + box["height"] <= 900, box
    assert page.evaluate("document.activeElement.matches('.popover')")
    page.keyboard.press("Escape")
    _frames(page)
    assert popover.count() == 0
    assert page.evaluate("document.activeElement.matches('[data-row] .label .help')")
    assert not page.errors, page.errors
    page.close()


def test_a_help_term_in_the_stage_settings_leaves_them_open(browser, gui):
    """The stage settings' labels are help terms, and their popover floats outside
    the settings layer (WP-2244). A click in the popover is not a click away from
    the layer, and the Esc that closes the popover closes nothing else."""
    url, _ = gui
    page = _open_next(browser, url, 1300)
    page.locator("section .tabs [role=tab]", has_text="Plan").first.click()
    page.get_by_role("button", name="Stage 1 actions", exact=True).click()
    page.get_by_role("menuitem", name="Stage settings…").click()
    layer = page.locator("form.float.settings")
    layer.wait_for()
    layer.locator(".help").first.click()
    _frames(page)
    popover = page.locator(".popover[role=dialog]")
    assert popover.count() == 1
    assert page.evaluate(POPOVER_ON_TOP)
    box = popover.bounding_box()
    page.mouse.click(box["x"] + 12, box["y"] + 8)
    _frames(page)
    assert layer.count() == 1, "a click in the popover closed the stage settings"
    assert popover.count() == 1
    page.keyboard.press("Escape")
    _frames(page)
    assert popover.count() == 0
    assert layer.count() == 1, "the popover's Esc closed the stage settings too"
    page.keyboard.press("Escape")
    _frames(page)
    assert layer.count() == 0
    assert not page.errors, page.errors
    page.close()


#: The refinement window's own places (WP-2216): the graph's title line and its
#: controls, the plot, the legend on it, the action bar and the status bar.
WINDOW_LANDMARKS = NEXT_LANDMARKS + [
    ".ghead", ".gctl", ".gctl > *", ".plot", ".plot .host", ".legend",
    ".actions", ".actions .segmented", ".actions .go > *", "footer.statusbar .right",
]


def _open_window(browser, url: str):
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.errors = []
    page.on("pageerror", lambda exc: page.errors.append(str(exc)))
    _keep_no_edits(page)
    page.goto(url + "next")
    page.wait_for_selector(".legend .gut")
    page.evaluate("document.fonts.ready")
    _frames(page)
    return page


def _regions(client) -> list:
    return client.get("/api/project")[1]["doc"].get("excluded_regions") or []


def test_no_pattern_control_moves_the_refinement_window(browser, gui):
    """The view menu, a legend label and each axis's menu and choices, each
    pressed with a real click, move no place in the window (WP-2216)."""
    url, _ = gui
    page = _open_window(browser, url)
    before = page.evaluate(SNAP, WINDOW_LANDMARKS)
    failures = []

    def check(label):
        _frames(page)
        moved = _moved(before, page.evaluate(SNAP, WINDOW_LANDMARKS))
        if moved:
            failures.append(f"{label!r}: " + "; ".join(moved[:4]))

    page.get_by_role("button", name="View", exact=True).click()
    check("view menu")
    page.keyboard.press("Escape")
    background = page.locator(".legend .gut", has_text="Background")
    background.click()
    check("a legend label")
    assert background.get_attribute("aria-pressed") == "false"
    background.click()
    for axis, choices in (("Intensity scale", ("Linear", "Log", "Square root")),
                          ("Difference axis", ("Difference in counts (Δ)", "Cumulative χ²",
                                               "Difference in esd (Δ/σ)"))):
        page.get_by_role("button", name=axis, exact=True).click()
        check(f"{axis} menu")
        page.keyboard.press("Escape")
        _frames(page)
        assert not page.locator(".rx-menu").count(), f"Esc left the {axis} menu open"
        for choice in choices:
            page.get_by_role("button", name=axis, exact=True).click()
            page.get_by_role("menuitemradio", name=choice, exact=True).click()
            check(choice)
    assert not page.errors, page.errors
    page.close()
    assert not failures, "\n".join(failures)


#: The ink a canvas region holds: how many of its pixels anything painted.
_INK = """([i, x0, x1, y0, y1]) => {
    const u = document.querySelectorAll('.host .uplot')[i], c = u.querySelector('canvas');
    const r = c.getBoundingClientRect(), s = c.width / r.width;
    const img = c.getContext('2d').getImageData(Math.round((x0 - r.left) * s), Math.round((y0 - r.top) * s),
        Math.round((x1 - x0) * s), Math.round((y1 - y0) * s)).data;
    let n = 0;
    for (let k = 3; k < img.length; k += 4) if (img[k] > 0) n++;
    return n;
}"""


def test_the_legend_lies_on_the_plot_and_an_empty_pane_labels_nothing(browser, tmp_path_factory):
    """WP-2245, on a project that has never been fitted. The legend lies on the
    plot (question 1, ruled 2026-12-01), so the plot spans the card: its right
    edge sits uPlot's own 25 px padding from the host's, where a 112 px gutter
    stood beside it, and the key sits inside the main pane's plot area. The
    difference pane draws nothing before a fit, so its axis prints nothing: it
    read 100 and 0, the range uPlot gives a pane with no data."""
    from tests.test_project import _write_xye
    from tests.test_refine_synthetic import synthesize

    data = _write_xye(tmp_path_factory.mktemp("prefit-data") / "synth.xye", synthesize())
    project = _project(tmp_path_factory.mktemp("prefit") / "sample.rex", data)
    httpd = _start(GuiSession(project, state_dir=tmp_path_factory.mktemp("prefit-state")))
    try:
        page = _open_window(browser, f"http://127.0.0.1:{httpd.server_address[1]}/")
        boxes = page.evaluate("""() => {
            const r = (e) => { const b = e.getBoundingClientRect(); return [b.left, b.top, b.right, b.bottom]; };
            return { over: [...document.querySelectorAll('.host .u-over')].map(r),
                     uplot: [...document.querySelectorAll('.host .uplot')].map(r),
                     host: r(document.querySelector('.plot .host')),
                     key: r(document.querySelector('.legend .key')) }; }""")
        for over in boxes["over"]:
            assert boxes["host"][2] - over[2] <= 26, (over, boxes["host"])
        main, key = boxes["over"][0], boxes["key"]
        assert main[0] <= key[0] and key[2] <= main[2] and main[1] <= key[1] < main[3], (main, key)
        assert [t.strip() for t in page.locator(".legend .gut").all_text_contents()] == ["Observed"]
        # the tick-label column left of each plot area: the intensity's holds
        # its labels, the empty difference pane's holds no ink at all
        main, resid = boxes["over"][0], boxes["over"][1]
        assert page.evaluate(_INK, [0, boxes["uplot"][0][0], main[0] - 1, main[1], main[3]]) > 0
        assert page.evaluate(_INK, [1, boxes["uplot"][1][0], resid[0] - 1, boxes["uplot"][1][1], resid[3]]) == 0
        assert not page.errors, page.errors
        page.close()
    finally:
        httpd.shutdown()


#: The phase labels and the tick band they label, as boxes in the viewport.
_ROWS = """() => {
    const r = (e) => { const b = e.getBoundingClientRect(); return [b.left, b.top, b.right, b.bottom]; };
    const over = [...document.querySelectorAll('.host .u-over')].map(r);
    const roots = [...document.querySelectorAll('.host .uplot')].map(r);
    return { over, root: roots[roots.length - 1],
             rows: [...document.querySelectorAll('.legend .gut.row')].map(r),
             names: [...document.querySelectorAll('.legend .gut.row')].map((b) => b.textContent.trim()),
             cut: [...document.querySelectorAll('.legend .gut.row .t')].map((t) => t.scrollWidth > t.clientWidth),
             key: r(document.querySelector('.legend .key')),
             words: [...document.querySelectorAll('.legend .key .gut')].map((b) => b.textContent.trim()) }; }"""


def _phase_labels_in_the_margin(page) -> dict:
    """Each phase's label sits in the left margin at the height of its own row
    of reflection ticks (WP-2245, question 3, ruled 2026-12-02): inside the
    pane, wholly left of the plot area, so it covers no tick, and inside its
    own row, so three labels do not overlap. The curves stay in the key."""
    got = page.evaluate(_ROWS)
    ticks = max(got["over"], key=lambda o: o[1])   # the band at the foot
    main = got["over"][0]
    assert got["rows"], "no phase label"
    row = (ticks[3] - ticks[1]) / len(got["rows"])
    for k, box in enumerate(got["rows"]):
        assert got["root"][0] <= box[0] and box[2] <= ticks[0], (box, ticks)
        assert ticks[1] + k * row - 0.5 <= box[1] and box[3] <= ticks[1] + (k + 1) * row + 0.5, (k, box, ticks)
    assert main[2] - 8 <= got["key"][2] <= main[2] and got["key"][1] <= main[1] + 8, (got["key"], main)
    assert "Difference" in got["words"], got["words"]
    return got


def test_each_phase_label_sits_in_the_margin_by_its_row_of_ticks(browser, gui):
    """One phase under a short name: its label sits in the margin by its row
    and is drawn whole."""
    url, _ = gui
    page = _open_window(browser, url)
    got = _phase_labels_in_the_margin(page)
    assert got["names"] == ["LaB6"] and got["cut"] == [False], got
    assert not page.errors, page.errors
    page.close()


#: Three phases under names longer than the margin holds.
LONG_NAMES = ["Lanthanum hexaboride (SRM 660c)", "Cerium dioxide, cubic fluorite", "Silicon (SRM 640f)"]


def _tip(page):
    return page.evaluate("document.querySelector('#row-tip')?.textContent ?? null")


def test_a_long_phase_name_is_cut_to_the_margin_and_shown_whole_on_hover_and_focus(
        browser, tmp_path_factory):
    """Three phases under long names (WP-2245, question 3, ruled 2026-12-02).
    Each label is cut with an ellipsis to the margin's width, and holds its
    whole name. Hovering one, or reaching one with Tab, shows the whole name
    in a tip, which leaves with the pointer or the focus. A real click on a
    label still hides its ticks."""
    import copy

    from tests.test_project import _write_xye
    from tests.test_refine_synthetic import perturbed_models, synthesize

    structure, ins = perturbed_models()
    structure.phases[0].name = LONG_NAMES[0]
    for name, a in zip(LONG_NAMES[1:], (4.33, 4.52)):
        phase = copy.deepcopy(structure.phases[0])
        phase.name = name
        for k in ("a", "b", "c"):
            getattr(phase.cell, k).value = a
        structure.phases.append(phase)
    data = _write_xye(tmp_path_factory.mktemp("phases-data") / "synth.xye",
                      synthesize(extra_phases=[copy.deepcopy(p) for p in structure.phases[1:]]))
    project = _project(tmp_path_factory.mktemp("phases") / "sample.rex", data, structure=structure)
    httpd = _start(GuiSession(project, state_dir=tmp_path_factory.mktemp("phases-state")))
    try:
        client = Client(httpd.server_address[1])
        status, run = client.post("/api/run", {"kind": "stage", "stage": {
            "name": "scale", "turn_on": ["phases.*.scale"], "max_iter": 5}})
        assert status == 200, run
        _wait_idle(client)
        page = _open_window(browser, f"http://127.0.0.1:{httpd.server_address[1]}/")
        got = _phase_labels_in_the_margin(page)
        assert got["names"] == LONG_NAMES and got["cut"] == [True] * 3, got
        labels = page.locator(".legend .gut.row")
        box = labels.nth(0).bounding_box()
        page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        page.wait_for_function("document.querySelector('#row-tip') !== null")
        assert LONG_NAMES[0] in _tip(page), _tip(page)
        assert labels.nth(0).get_attribute("aria-describedby") == "row-tip"
        page.mouse.move(2, 2)
        _frames(page)
        assert _tip(page) is None
        # the keyboard reaches the second label and gets the same tip
        for _ in range(120):
            page.keyboard.press("Tab")
            if page.evaluate("document.activeElement === document.querySelectorAll('.legend .gut.row')[1]"):
                break
        else:
            raise AssertionError("Tab never reached the second phase label")
        _frames(page)
        assert LONG_NAMES[1] in _tip(page), _tip(page)
        page.keyboard.press("Escape")   # a tip is dismissed without moving the focus
        _frames(page)
        assert _tip(page) is None
        page.keyboard.press("Tab")
        _frames(page)
        assert LONG_NAMES[1] not in (_tip(page) or "")
        box = labels.nth(2).bounding_box()
        page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        _frames(page)
        assert labels.nth(2).get_attribute("aria-pressed") == "false"
        assert not page.errors, page.errors
        page.close()
    finally:
        httpd.shutdown()


def test_a_region_is_drawn_selected_and_deleted_in_place(browser, gui):
    """An excluded region is an object on the plot (WP-2216): armed from the
    context menu, dragged, selected with a click, deleted with a key. The
    selection bar floats over the plot, so the window does not move."""
    url, client = gui
    page = _open_window(browser, url)
    before = page.evaluate(SNAP, WINDOW_LANDMARKS)
    box = page.locator(".plot .host .u-over").first.bounding_box()
    page.mouse.click(box["x"] + box["width"] * 0.5, box["y"] + 40, button="right")
    page.get_by_role("menuitem", name="Exclude a region…").click()
    x0, x1 = box["x"] + box["width"] * 0.70, box["x"] + box["width"] * 0.76
    y = box["y"] + box["height"] * 0.5
    page.mouse.move(x0, y)
    page.mouse.down()
    for k in range(1, 13):
        page.mouse.move(x0 + (x1 - x0) * k / 12, y)
    page.mouse.up()
    for _ in range(60):
        if _regions(client):
            break
        _frames(page)
    assert len(_regions(client)) == 1, _regions(client)
    # the page learns of the region from the verb's answer, a moment after
    # the server holds it, so the select click is repeated until it lands
    for _ in range(20):
        page.mouse.click((x0 + x1) / 2, y)
        _frames(page)
        if page.locator(".selbar").count():
            break
    assert "channels" in page.locator(".selbar").inner_text()
    moved = _moved(before, page.evaluate(SNAP, WINDOW_LANDMARKS))
    page.keyboard.press("Delete")
    for _ in range(60):
        if not _regions(client):
            break
        _frames(page)
    assert not page.errors, page.errors
    page.close()
    assert _regions(client) == []
    assert not moved, moved


def test_the_hover_readout_takes_the_status_bar_and_gives_it_back(browser, gui):
    """The status bar's right half reads the pointer while it is over the plot
    and the findings count at rest (Yue's ruling, WP-2216), moving nothing."""
    url, _ = gui
    page = _open_window(browser, url)
    right = page.locator("footer.statusbar .right")
    rest = right.inner_text().strip()
    assert rest.endswith(("finding", "findings")), rest
    before = page.evaluate(SNAP, WINDOW_LANDMARKS)
    box = page.locator(".plot .host .u-over").first.bounding_box()
    page.mouse.move(box["x"] + box["width"] * 0.4, box["y"] + box["height"] * 0.5)
    _frames(page)
    reading = right.inner_text()
    # the legend's words, as ruled on 2026-11-11 ("try b")
    assert "°" in reading and "Observed" in reading and "Last fit" in reading, reading
    moved = _moved(before, page.evaluate(SNAP, WINDOW_LANDMARKS))
    page.mouse.move(box["x"] + box["width"] * 0.4, 5)
    _frames(page)
    assert right.inner_text().strip() == rest
    assert not page.errors, page.errors
    page.close()
    assert not moved, moved


def test_a_pending_edit_moves_nothing_in_the_rebuilt_action_bar(browser, gui):
    """The first Parameters edit fills the pending slot and renames Refine,
    both reserved, so nothing moves (WP-2216, today's rule on the new bar)."""
    url, _ = gui
    page = _open_window(browser, url)
    page.locator("section.model .tabs button", has_text="Parameters").first.click()
    _frames(page)
    before = page.evaluate(SNAP, WINDOW_LANDMARKS)
    page.locator(".params .row button.ink").first.click()
    # a leading digit changes any value: the editor opens on the full value,
    # where a trailing one can sit past the double's last digit (WP-2223)
    page.keyboard.press("Home")
    page.keyboard.type("1")
    page.keyboard.press("Enter")
    _frames(page)
    assert "pending" in page.locator(".actions .pending").text_content()
    assert "Apply and refine" in page.locator(".actions button.refine").text_content()
    moved = _moved(before, page.evaluate(SNAP, WINDOW_LANDMARKS))
    page.locator(".actions button", has_text="Revert").click()
    _frames(page)
    assert not page.errors, page.errors
    page.close()
    assert not moved, moved


def test_the_structural_menus_and_axis_hints_move_nothing(browser, gui):
    """The filter row's ⋯, a phase band's ⋯, an atom row's context menu and a
    hover on the σ hint each float over the window (WP-2216, ruling 1 on
    #1529 and the axis ruling of 2026-11-11): nothing moves, and Esc closes
    each menu."""
    url, _ = gui
    page = _open_window(browser, url)
    page.locator("section.model .tabs button", has_text="Parameters").first.click()
    page.wait_for_selector("tr[data-atom]")
    _frames(page)
    before = page.evaluate(SNAP, WINDOW_LANDMARKS)
    failures = []

    def check(label):
        _frames(page)
        moved = _moved(before, page.evaluate(SNAP, WINDOW_LANDMARKS))
        if moved:
            failures.append(f"{label!r}: " + "; ".join(moved[:4]))

    def closes(label):
        page.keyboard.press("Escape")
        _frames(page)
        if page.locator(".rx-menu").count():
            failures.append(f"Esc left the {label} open")

    def items():
        return [i.strip() for i in page.locator(".rx-menu [role^=menuitem]").all_text_contents()]

    page.get_by_role("button", name="Free or fix", exact=True).click()
    assert [i.split()[0] for i in items()] == ["Free", "Fix"], items()
    check("filter menu")
    closes("filter menu")
    page.locator(".band button.ib").first.click()
    assert items() == ["Rename…", "Change space group…", "Add atom…", "Replace from CIF…"], items()
    check("phase menu")
    closes("phase menu")
    page.locator("tr[data-atom]").first.click(button="right")
    assert items() == ["Rename…", "Change species…", "Anisotropic ADPs", "Delete"], items()
    check("atom menu")
    closes("atom menu")
    # the clue a one-button trackpad needs (the maintainer's question of
    # 2026-12-17): a ⋯ that shows while the row is hovered opens the same
    # menu, and showing it moves nothing
    row = page.locator("tr[data-atom]").first
    more = row.locator("td.aname button.more")
    page.mouse.move(2, 2)   # the right-click above left the pointer on the row
    _frames(page)
    assert more.evaluate("e => getComputedStyle(e).opacity") == "0"
    row.locator("td.aname").hover()
    _frames(page)
    assert more.evaluate("e => getComputedStyle(e).opacity") == "1"
    check("atom row hovered")
    more.click()
    assert items() == ["Rename…", "Change species…", "Anisotropic ADPs", "Delete"], items()
    check("atom menu from its ⋯")
    closes("atom menu from its ⋯")
    # Control-click is the Mac's secondary click, on the name and on a value
    # alike; on a value it picks nothing, since ⌘ is the Mac's add-to-selection
    if page.evaluate("/Mac/.test(navigator.platform)"):
        for cell in ("td:nth-child(2)", "button.ink"):
            row.locator(cell).first.click(modifiers=["Control"])
            assert items() == ["Rename…", "Change species…", "Anisotropic ADPs", "Delete"], (cell, items())
            assert page.locator(".atomtab button.ink.picked").count() == 0, cell
            closes(f"atom menu from a Control-click on {cell}")
    page.get_by_role("button", name="Difference axis", exact=True).hover()
    page.wait_for_selector("#axis-tip")
    assert "σ from the file." in page.locator("#axis-tip").inner_text()
    check("σ hint hover")
    assert not page.errors, page.errors
    page.close()
    assert not failures, "\n".join(failures)


#: The rebuilt Interactive tab's rows (WP-2218).
NEXT_SLIDERS = ["section.model .interactive .slider", "section.model .interactive .slider .line > *"]


def test_a_slider_drag_previews_in_the_rebuilt_window_and_moves_nothing(browser, gui):
    """WP-2218: a real drag on the rebuilt Interactive tab draws a preview the
    title line names, adds the Preview label at the key's foot (WP-2245 task
    5), fills the action bar's pending slot, and moves no place in the window. The range pop-up
    floats over it. Revert brings the title back to the last fit."""
    url, _ = gui
    page = _open_window(browser, url)
    page.locator("section.model .tabs button", has_text="Interactive").first.click()
    page.wait_for_selector("section.model .interactive .slider")
    _frames(page)
    # the key's labels too: the Show choice arriving under them moves none (WP-2245)
    marks = WINDOW_LANDMARKS + NEXT_SLIDERS + [".legend .key .gut"]
    words = lambda: [w.strip() for w in page.locator(".legend .key .gut").all_text_contents()]  # noqa: E731
    # no preview, no Preview row: the key keeps no blank slot (WP-2245 task 5)
    assert "Preview" not in words(), words()
    before = page.evaluate(SNAP, marks)
    failures = []

    track = page.locator('section.model .interactive input[type="range"]').first
    value = int(track.input_value()) / 1000
    _drag(page, track, value, min(1.0, value + 0.3))
    page.wait_for_function(
        "document.querySelector('.gtitle b.pv')?.textContent === 'Preview, not refined'")
    _frames(page)
    failures += [f"drag: {m}" for m in _moved(before, page.evaluate(SNAP, marks))]
    assert "pending" in page.locator(".actions .pending").text_content()
    assert page.locator(".legend .gut", has_text="Preview").is_visible()
    assert words()[-1] == "Preview", words()

    page.locator("section.model .interactive button.pname").first.click()
    page.wait_for_selector(".rangepop")
    _frames(page)
    failures += [f"pop-up: {m}" for m in _moved(before, page.evaluate(SNAP, marks))]
    page.keyboard.press("Escape")
    # the ends beside each track read in a few figures, never at full
    # precision (WP-2218), and a typed one moves nothing (Yue, 2026-12-17)
    ends = page.locator("section.model .interactive input.end")
    for text in ends.evaluate_all("(es) => es.map((e) => e.value)"):
        assert len(text) <= 11, f"an end reads {text!r}"
    high = page.locator("section.model .interactive input.end.hi").first
    text = high.input_value()
    mantissa, _, power = text.partition("×10")
    power = power.translate(str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")) or "0"
    high.click()
    # the field selects its text on focus, so typing replaces it
    page.keyboard.type(f"{2 * abs(float(mantissa)) + 1:g}e{power}")
    page.keyboard.press("Enter")
    _frames(page)
    assert high.input_value() != text, high.input_value()
    failures += [f"end field: {m}" for m in _moved(before, page.evaluate(SNAP, marks))]

    redraws = page.evaluate(REDRAWS)
    page.locator(".actions button", has_text="Revert").click()
    page.wait_for_function("document.querySelector('.gtitle b')?.textContent === 'Last fit'")
    assert not page.locator(".legend .gut", has_text="Preview").is_visible()
    assert not page.errors, page.errors
    page.close()
    assert redraws, "no preview was drawn"
    # a runaway guard on one redraw, never a timer
    assert max(redraws) < 5000, redraws
    print(f"\n[next] {len(redraws)} preview redraws, drag to redraw "
          f"{min(redraws):.0f}-{max(redraws):.0f} ms")
    assert not failures, "\n".join(failures)


def test_a_clicked_value_opens_on_its_full_value_and_enter_on_it_is_no_edit(browser, gui):
    """WP-2223, the spreadsheet model: a value drawn as ×10ⁿ opens on its
    stored value to the last digit, and Enter on that text records nothing,
    in the Interactive tab's box and in the Parameters panel's editor. A
    ×10ⁿ value typed into the box is a pending edit at that value."""
    url, client = gui
    stored = {r["path"]: r["value"] for r in client.get("/api/params")[1]["parameters"]}
    page = _open_window(browser, url)
    pending = page.locator(".actions .pending")

    page.locator("section.model .tabs").get_by_role("tab", name="Interactive", exact=True).click()
    page.wait_for_selector("section.model .interactive .slider")
    # a nonzero value drawn as ×10ⁿ: a digit from 1 to 9 before the ×
    shown = re.compile(r"^[^×]*[1-9][^×]*×10")
    slider = page.locator("section.model .interactive .slider").filter(
        has=page.locator("button.num", has_text=shown)).first
    path = slider.locator("button.pname").get_attribute("data-pop")
    box = slider.locator("button.num")
    drawn = box.text_content()
    box.click()
    typed = page.locator("section.model .interactive input.typed")
    typed.wait_for()
    text = typed.input_value()
    # the full value as typed text: it reads back as the stored double exactly
    assert "×" not in text and float(text) == stored[path], (path, text, drawn, stored[path])
    page.keyboard.press("Enter")
    _frames(page)
    assert not typed.count()
    assert pending.text_content().strip() == "", pending.text_content()

    # typed as the range fields read it
    box.click()
    typed.wait_for()
    page.keyboard.type("1.5×10⁻³")
    page.keyboard.press("Enter")
    _frames(page)
    assert pending.text_content().strip() == "1 pending", pending.text_content()
    box.click()
    typed.wait_for()
    assert typed.input_value() == "0.0015", typed.input_value()
    page.keyboard.press("Escape")
    page.locator(".actions button", has_text="Revert").click()
    _frames(page)

    page.locator("section.model .tabs").get_by_role("tab", name="Parameters", exact=True).click()
    cell = page.locator(".params .row button.ink", has_text=shown).first
    cell.wait_for()
    path = cell.get_attribute("data-path")
    cell.click()
    editor = page.locator("input.editor")
    editor.wait_for()
    assert float(editor.input_value()) == stored[path], (path, editor.input_value(), stored[path])
    page.keyboard.press("Enter")
    _frames(page)
    assert not editor.count()
    assert pending.text_content().strip() == "", pending.text_content()
    assert not page.errors, page.errors
    page.close()


#: The rebuilt Peaks and Background graphs' own places (WP-2218): the title
#: line, the windows, the plot and the block under it.
NEXT_GRAPHS = NEXT_LANDMARKS + [
    ".ghead", ".gctl", ".gctl > *", ".overview", "section.graphs figure", "section.graphs canvas",
    "section.graphs .plot", ".bgctls", ".bgctl > *", ".chips .term",
    ".actions", ".actions .go > *",
]

#: How many pixels of each 2D canvas in the graphs column carry paint.
PAINTED = """() => [...document.querySelectorAll("section.graphs canvas")].map((c) => {
  const d = c.getContext("2d").getImageData(0, 0, c.width, c.height).data;
  let n = 0;
  for (let i = 3; i < d.length; i += 4) if (d[i]) n++;
  return n;
})"""


def test_the_rebuilt_peaks_and_background_graphs_move_nothing(browser, tmp_path_factory):
    """WP-2218 rows 59-68. The Peaks graph fills its grid with painted windows
    of the last fit under an overview of the pattern that shades each window's
    range, and its Show choice and a window's › repaint them in place. On the Background
    graph a term chip is a pending hold: the action bar counts it, the title
    says "Background preview", the head stays where it was, and the band is
    refetched for it. Neither the chip nor "Band" moves a place, and
    Revert brings the title back. Every press is a real click. A project of its
    own, since the call that frees the background terms is written."""
    httpd, client = _serve(tmp_path_factory, "next-graphs")
    url = f"http://127.0.0.1:{httpd.server_address[1]}/"
    try:
        # the fixture's stage freed the scale alone; free the terms, or no band
        status, body = client.patch("/api/params", {"vary": {"instrument.background.*": True}})
        assert status == 200, body
        page = _open_window(browser, url)
        failures = []

        page.locator("section.graphs .tabs").get_by_role("tab", name="Peaks", exact=True).click()
        page.wait_for_selector("section.graphs figure canvas")
        page.wait_for_function("document.querySelector('.gtitle b')?.textContent === 'Last fit'")
        _frames(page, 4)
        windows = page.locator("section.graphs figure").count()
        assert windows >= 1, windows
        assert page.locator(".overview .band").count() == windows
        painted = page.evaluate(PAINTED)
        # the overview's canvas, then one per window
        assert len(painted) == windows + 1 and min(painted) > 0, painted
        before = page.evaluate(SNAP, NEXT_GRAPHS)
        bands = page.locator(".overview .band").evaluate_all("bs => bs.map((b) => b.style.left)")
        step = page.locator('section.graphs button[aria-label="Next peak"]:not([disabled])').first
        step.click()
        _frames(page, 4)
        assert page.locator(".overview .band").evaluate_all("bs => bs.map((b) => b.style.left)") != bands
        failures += [f"Next peak: {m}" for m in _moved(before, page.evaluate(SNAP, NEXT_GRAPHS))]
        before = page.evaluate(SNAP, NEXT_GRAPHS)
        page.locator('[aria-label="Show"] button', has_text="Peak shape alone").click()
        _frames(page, 4)
        assert page.locator('[aria-label="Show"] button[aria-pressed="true"]').text_content() \
            == "Peak shape alone"
        failures += [f"Peak shape alone: {m}" for m in _moved(before, page.evaluate(SNAP, NEXT_GRAPHS))]
        assert min(page.evaluate(PAINTED)) > 0

        page.locator("section.graphs .tabs").get_by_role("tab", name="Background", exact=True).click()
        page.wait_for_selector(".chips .term:not([disabled])")
        page.wait_for_function(
            "document.querySelector('.gtitle b')?.textContent === 'Background (±3 esd)'")
        page.wait_for_selector('[aria-label="Band"] button:not([disabled])')
        _frames(page, 4)
        before = page.evaluate(SNAP, NEXT_GRAPHS)
        head = client.get("/api/project")[1]["head"]
        page.get_by_role("button", name="Hold term 1", exact=True).click()
        page.wait_for_function(
            "document.querySelector('.gtitle b.pv')?.textContent === 'Background preview'")
        page.wait_for_function(
            "document.querySelector('.actions .pending')?.textContent === '1 pending'")
        _frames(page, 4)
        assert page.get_by_role("button", name="Hold term 1", exact=True).get_attribute(
            "aria-pressed") == "true"
        # pending, so nothing is written
        assert client.get("/api/project")[1]["head"] == head
        failures += [f"hold chip: {m}" for m in _moved(before, page.evaluate(SNAP, NEXT_GRAPHS))]
        page.get_by_role("group", name="Band", exact=True).get_by_role("button", name="±15", exact=True).click()
        _frames(page)
        failures += [f"Band ±15: {m}" for m in _moved(before, page.evaluate(SNAP, NEXT_GRAPHS))]
        assert page.evaluate(PAINTED)[0] > 0

        page.locator(".actions button", has_text="Revert").click()
        # the title follows the band as drawn, still at ×5 (Yue, 2026-12-17)
        page.wait_for_function(
            "document.querySelector('.gtitle b')?.textContent === 'Background (±15 esd)'")

        # A preview up while the Pattern graph is built again draws, at the
        # last fit's view: a graph tab's trip once left it empty.
        page.locator("section.graphs .tabs").get_by_role("tab", name="Pattern", exact=True).click()
        page.wait_for_selector("section.graphs .legend .gut")
        page.wait_for_timeout(500)
        _frames(page, 4)
        rest = page.evaluate(PAINTED)
        page.locator("section.model .tabs").get_by_role("tab", name="Interactive", exact=True).click()
        page.wait_for_selector("section.model .interactive .slider")
        track = page.locator('section.model .interactive input[type="range"]').first
        value = int(track.input_value()) / 1000
        _drag(page, track, value, min(1.0, value + 0.3))
        page.wait_for_function("document.querySelector('.gtitle b.pv')?.textContent === 'Preview, not refined'")
        page.locator("section.graphs .tabs").get_by_role("tab", name="Peaks", exact=True).click()
        page.wait_for_selector("section.graphs figure canvas")
        page.locator("section.graphs .tabs").get_by_role("tab", name="Pattern", exact=True).click()
        page.wait_for_function("document.querySelector('.gtitle b.pv')?.textContent === 'Preview, not refined'")
        page.wait_for_timeout(500)
        _frames(page, 4)
        back = page.evaluate(PAINTED)
        # the main pane's canvas carries the curves: at least half its paint at rest
        assert len(back) == len(rest) and back[0] > rest[0] / 2, (rest, back)
        page.locator(".actions button", has_text="Revert").click()
        assert not page.errors, page.errors
        page.close()
    finally:
        httpd.shutdown()
    assert not failures, "\n".join(failures)


def _background_points(client) -> list[float]:
    return client.get("/api/instrument")[1]["instrument"]["background"].get("two_theta", [])


def _redrawn(page):
    """The graph's next answer: an edit's points are drawn once it lands, and a
    press before then is not taken."""
    return page.expect_response(lambda r: "/api/background" in r.url, timeout=60000)


def _settle_points(page, client, n: int) -> list[float]:
    """Wait for the server to hold ``n`` points and the graph to have drawn them."""
    for _ in range(100):
        at = _background_points(client)
        if len(at) == n:
            break
        page.wait_for_timeout(100)
    assert len(at) == n, at
    page.wait_for_function(
        "!document.querySelector('[aria-label=\"Curve\"] button[disabled]')")
    page.wait_for_timeout(300)
    _frames(page, 4)
    return at


def test_a_manual_background_is_edited_on_the_plot_and_moves_nothing(browser, tmp_path_factory):
    """WP-2382: the Background graph's manual background, every gesture a real
    pointer event. Type › Manual seeds refined points on the curve; a click on
    empty space adds one; a drag moves it; its bar holds it (a pending hold);
    the Curve row switches to straight lines; Option-click deletes a point.
    None of it moves a place in the graph's chrome, and the hold lands on the
    point it was pressed on although adds and deletes renumber its path."""
    httpd, client = _serve(tmp_path_factory, "next-manual-background")
    url = f"http://127.0.0.1:{httpd.server_address[1]}/"
    try:
        status, body = client.patch("/api/params", {"vary": {"instrument.background.*": True}})
        assert status == 200, body
        page = _open_window(browser, url)
        failures = []
        page.locator("section.graphs .tabs").get_by_role("tab", name="Background", exact=True).click()
        page.wait_for_selector('[aria-label="Type"] button:not([disabled])')
        _frames(page, 4)
        before = page.evaluate(SNAP, NEXT_GRAPHS)
        with _redrawn(page):
            page.locator('[aria-label="Type"] button', has_text="Manual").click()
        page.wait_for_selector('[aria-label="Curve"]')
        for _ in range(100):
            if _background_points(client):
                break
            page.wait_for_timeout(100)
        seeded = _settle_points(page, client, len(_background_points(client)))
        assert len(seeded) >= 5, seeded
        # the block under the plot holds each type's own controls, so a Type
        # choice changes what is in its rows and moves no row (principle 4)
        outside = [sel for sel in NEXT_GRAPHS if sel not in (".bgctl > *", ".chips .term")]
        failures += [f"Type: {m}" for m in _moved(
            {k: v for k, v in before.items() if k.split(" #")[0] in outside},
            page.evaluate(SNAP, outside))]

        box = page.locator("section.graphs .plot").bounding_box()
        x = box["x"] + 52 + (box["width"] - 62) * 0.31
        y = box["y"] + box["height"] * 0.55
        page.mouse.move(x, y)
        with _redrawn(page):
            page.mouse.click(x, y)
        added = _settle_points(page, client, len(seeded) + 1)
        k = next(i for i, t in enumerate(added) if t not in seeded)
        # a drag from where the point was placed: real moves, not a set value
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(x + 3, y + 3, steps=3)
        page.mouse.move(x + 6, y + 8, steps=3)
        with _redrawn(page):
            page.mouse.up()
        for _ in range(100):
            moved = _background_points(client)
            if moved[k] != added[k]:
                break
            page.wait_for_timeout(100)
        assert moved[k] > added[k] and len(moved) == len(added), (added, moved)
        page.wait_for_selector('[aria-label="Background point"]')
        _frames(page, 4)
        page.locator('[aria-label="Background point"] button', has_text="Held").click()
        page.wait_for_function(
            "document.querySelector('.actions .pending')?.textContent === '1 pending'")
        before = page.evaluate(SNAP, NEXT_GRAPHS)
        with _redrawn(page):
            page.locator('[aria-label="Curve"] button', has_text="Straight lines").click()
        for _ in range(100):
            if client.get("/api/instrument")[1]["instrument"]["background"]["curve"] == "linear":
                break
            page.wait_for_timeout(100)
        _settle_points(page, client, len(added))
        failures += [f"Curve: {m}" for m in _moved(before, page.evaluate(SNAP, NEXT_GRAPHS))]

        # Option-click the first inner point before the held one: a delete
        # that renumbers the held point, whose pending hold follows it
        page.keyboard.press("Escape")
        held_at = moved[k]
        victim = 1 if k > 1 else None
        if victim is not None:
            # the victim's place on the plot: its 2θ gives x, and hovering
            # down that column finds where the canvas drew it
            tt0, tt1 = seeded[0], seeded[-1]
            vx = box["x"] + 52 + (box["width"] - 62) * (moved[victim] - tt0) / (tt1 - tt0)
            hit = None
            for dy in range(0, int(box["height"]) - 30, 4):
                page.mouse.move(vx, box["y"] + 8 + dy)
                if page.evaluate("document.querySelector('section.graphs .plot').classList.contains('onmark')"):
                    hit = box["y"] + 8 + dy
                    break
            assert hit is not None, "no point found under the pointer"
            page.keyboard.down("Alt")
            with _redrawn(page):
                page.mouse.click(vx, hit)
            page.keyboard.up("Alt")
            after = _settle_points(page, client, len(moved) - 1)
            assert held_at in after and after.index(held_at) == k - 1, (after, held_at)
        page.locator(".actions button", has_text="Apply").first.click()
        page.wait_for_function("!document.querySelector('.actions .pending')?.textContent")
        held = [r for r in client.get("/api/params")[1]["parameters"]
                if r["path"].startswith("instrument.background.h") and r["held"]]
        index = _background_points(client).index(held_at)
        assert [r["path"] for r in held] == [f"instrument.background.h{index}"], held
        assert not page.errors, page.errors
        page.close()
    finally:
        httpd.shutdown()
    assert not failures, "\n".join(failures)


def _colours(page, selector: str) -> int:
    """Distinct colours in a screenshot of one element: a WebGL canvas cannot
    be read back, so the picture is what is measured (browser-driving note)."""
    import io

    import numpy as np
    from PIL import Image

    png = page.locator(selector).screenshot()
    # through numpy, which reads every Pillow; Pillow's own pixel list is
    # `get_flattened_data` only on a recent release
    pixels = np.asarray(Image.open(io.BytesIO(png)).convert("RGB").resize((160, 100)))
    return len(np.unique(pixels.reshape(-1, 3), axis=0))


def test_the_rebuilt_structure_graph_draws_a_preview_and_moves_nothing(browser, tmp_path_factory):
    """WP-2218 rows 69-82. The Structure graph draws the working model and says
    so; Look down, the draw mode and a colour-key switch move no place; a drag
    turns the picture; a click on an atom opens its selection bar; and a
    Lattice parameter a slider drawn in the Interactive tab redraws it as
    "Preview, not refined" without writing, until Revert. Every press is real."""
    httpd, client = _serve(tmp_path_factory, "next-structure")
    url = f"http://127.0.0.1:{httpd.server_address[1]}/"
    try:
        page = _open_window(browser, url)
        failures = []
        page.locator("section.graphs .tabs").get_by_role("tab", name="Structure", exact=True).click()
        page.wait_for_selector(".structgraph .key .entry")
        page.wait_for_function(
            "document.querySelector('.gtitle b')?.textContent === 'Structure at the current values'")
        page.wait_for_timeout(300)
        _frames(page, 4)
        rest = _colours(page, ".structgraph canvas")
        assert rest > 20, rest
        landmarks = NEXT_GRAPHS + [".key", ".key .entry", ".structgraph .view"]
        before = page.evaluate(SNAP, landmarks)
        for axis in ("a", "b", "c"):
            page.locator(".structgraph .gctl button.axis", has_text=axis).click()
            _frames(page, 2)
        failures += [f"Look down: {m}" for m in _moved(before, page.evaluate(SNAP, landmarks))]
        page.locator('[aria-label="Draw atoms as"] button', has_text="Ellipsoids").click()
        _frames(page, 3)
        assert "Ellipsoids at 50 %" in page.locator(".gtitle").inner_text()
        failures += [f"Ellipsoids: {m}" for m in _moved(before, page.evaluate(SNAP, landmarks))]
        entry = page.locator(".structgraph .key .entry").first
        entry.click()
        _frames(page, 2)
        assert entry.get_attribute("aria-pressed") == "false"
        failures += [f"key switch: {m}" for m in _moved(before, page.evaluate(SNAP, landmarks))]
        entry.click()
        page.locator('[aria-label="Draw atoms as"] button', has_text="Balls").click()
        _frames(page, 3)

        # a real drag turns the picture
        shot = page.locator(".structgraph canvas").screenshot()
        box = page.locator(".structgraph canvas").bounding_box()
        cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        page.mouse.move(cx, cy)
        page.mouse.down()
        for k in range(1, 11):
            page.mouse.move(cx + 8 * k, cy + 4 * k)
            _frames(page, 1)
        page.mouse.up()
        _frames(page, 3)
        assert page.locator(".structgraph canvas").screenshot() != shot

        # a click on an atom selects it: hunt for one by hovering, as a person would
        hit = None
        for dx in range(-150, 151, 10):
            for dy in range(-100, 101, 10):
                page.mouse.move(cx + dx, cy + dy)
                text = page.locator(".statusbar .right").inner_text()
                if "(" in text and "Å" not in text:
                    hit = (cx + dx, cy + dy)
                    break
            if hit:
                break
        assert hit, "no atom under any hovered point"
        page.mouse.click(*hit)
        page.wait_for_selector(".structgraph .selbar")
        assert "Show coordination" in page.locator(".structgraph .selbar").inner_text()
        page.keyboard.press("Escape")
        page.wait_for_selector(".structgraph .selbar", state="detached")

        # a structural slider value is drawn as a preview, and writes nothing
        head = client.get("/api/project")[1]["head"]
        page.locator("section.model .tabs").get_by_role("tab", name="Interactive", exact=True).click()
        page.wait_for_selector("section.model .interactive .slider")
        row = page.locator("section.model .slider",
                           has=page.locator("button.pname", has_text="Lattice parameter a")).first
        track = row.locator('input[type="range"]')
        track.scroll_into_view_if_needed()
        value = int(track.input_value()) / 1000
        _drag(page, track, value, min(1.0, value + 0.3))
        page.wait_for_function("document.querySelector('.gtitle b.pv')?.textContent === 'Preview, not refined'")
        assert client.get("/api/project")[1]["head"] == head
        page.locator(".actions button", has_text="Revert").click()
        page.wait_for_function(
            "document.querySelector('.gtitle b')?.textContent === 'Structure at the current values'")
        assert not page.errors, page.errors
        page.close()
    finally:
        httpd.shutdown()
    assert not failures, "\n".join(failures)


def _open_instrument(page) -> None:
    page.get_by_role("button", name="Instrument actions", exact=True).click()
    page.get_by_role("menuitem", name="Source and geometry…", exact=True).click()
    page.wait_for_selector('[role="dialog"] [data-field="geometry.axial_sl"]')
    _frames(page)


def test_the_instrument_dialog_applies_what_it_shows_and_moves_nothing(browser, tmp_path_factory):
    """WP-2218 rows 133-136. The Instrument band's ⋯ opens the Instrument
    dialog over the window, which moves nothing. S/L typed equal to H/L shows
    the warning beside the pair. The profile's shape waits under the Peak shape
    row's Advanced, closed. Apply sends the wavelength and the shape in the
    model and S/L through the table, then closes. Cancel writes nothing. Loading a
    profile replaces the instrument at once. A project of its own, since
    Apply writes."""
    httpd, client = _serve(tmp_path_factory, "next-instrument")
    url = f"http://127.0.0.1:{httpd.server_address[1]}/"
    try:
        status, saved = client.post("/api/export/instrument_profile", {})
        assert status == 200, saved
        page = _open_window(browser, url)
        page.locator("section.model .tabs button", has_text="Parameters").first.click()
        page.wait_for_selector("tr[data-atom]")
        before = page.evaluate(SNAP, WINDOW_LANDMARKS)
        _open_instrument(page)
        failures = [f"open: {m}" for m in _moved(before, page.evaluate(SNAP, WINDOW_LANDMARKS))]
        assert page.locator('[role="dialog"] h2').inner_text() == "Instrument"

        dialog = page.locator('[role="dialog"]')
        dialog.locator('[data-field="geometry.axial_sl"]').fill("0.02")
        dialog.locator('[data-field="geometry.axial_hl"]').fill("0.02")
        _frames(page)
        assert "S/L = H/L = 0.02" in dialog.locator(".warn").inner_text()
        dialog.locator('[data-field="geometry.axial_sl"]').fill("0.015")
        dialog.locator('[data-field="source.lines.0.wavelength"]').fill("0.4140")
        _frames(page)
        assert dialog.locator(".warn").count() == 0
        # the shape under the Peak shape row's Advanced, closed until asked
        row = dialog.locator(".nrow", has=page.locator(".nl", has_text="Peak shape"))
        shape = row.locator('[data-field="profile.shape"]')
        assert not shape.is_visible()
        row.locator("summary", has_text="Advanced").click()
        _frames(page)
        assert shape.input_value() == "tchz_pv"
        assert shape.locator("option").all_inner_texts() == ["TCHZ pseudo-Voigt", "Voigt"]
        shape.select_option("voigt")
        _frames(page)
        head = client.get("/api/project")[1]["head"]
        dialog.get_by_role("button", name="Apply", exact=True).click()
        page.wait_for_selector('[role="dialog"]', state="detached")
        ins = client.get("/api/instrument")[1]["instrument"]
        assert ins["source"]["lines"][0]["wavelength"]["value"] == 0.414
        assert ins["geometry"]["axial_sl"]["value"] == 0.015
        assert ins["geometry"]["axial_hl"]["value"] == 0.02
        assert ins["profile"]["shape"] == "voigt"
        assert client.get("/api/project")[1]["head"] != head

        # an anode choice, then Cancel: nothing is written
        head = client.get("/api/project")[1]["head"]
        _open_instrument(page)
        dialog.locator("select").first.select_option("MoKa1")
        _frames(page)
        assert dialog.locator('[data-field="source.lines.0.wavelength"]').input_value().startswith("0.709")
        dialog.get_by_role("button", name="Cancel", exact=True).click()
        page.wait_for_selector('[role="dialog"]', state="detached")
        assert client.get("/api/project")[1]["head"] == head

        # a saved profile replaces the instrument at once, one node
        _open_instrument(page)
        dialog.locator('input[type="file"]').set_input_files(saved["path"])
        page.wait_for_function(
            "document.querySelector('[role=dialog] .reason')?.textContent.startsWith('Loaded')")
        ins = client.get("/api/instrument")[1]["instrument"]
        assert ins["source"]["lines"][0]["wavelength"]["value"] == 0.4139
        assert dialog.locator('[data-field="source.lines.0.wavelength"]').input_value() == "0.4139"
        page.keyboard.press("Escape")
        page.wait_for_selector('[role="dialog"]', state="detached")
        failures += [f"closed: {m}" for m in _moved(before, page.evaluate(SNAP, WINDOW_LANDMARKS))]
        assert not page.errors, page.errors
        page.close()
    finally:
        httpd.shutdown()
    assert not failures, "\n".join(failures)


def _set_terms(page, n: int) -> None:
    """Click the Terms slider where it reads ``n``, a real pointer press, and
    wait for the edit to land: the slider is offered again at ``n``."""
    track = page.locator('input[aria-label="Terms"]')
    lo, hi = int(track.get_attribute("min")), int(track.get_attribute("max"))
    box = track.bounding_box()
    # the thumb's centre runs from half a thumb in from each end
    x = box["x"] + 8 + (box["width"] - 16) * (n - lo) / (hi - lo)
    page.mouse.click(x, box["y"] + box["height"] / 2)
    page.wait_for_function(
        f"document.querySelectorAll('.chips .term').length === {n}"
        " && !document.querySelector('input[aria-label=\"Terms\"]').disabled")
    _frames(page, 4)


def test_the_background_graph_s_edits_leave_no_stale_hold_or_pending_edit(browser, tmp_path_factory):
    """WP-2218 review, the two behaviour fixes. Terms grown frees the terms
    they add. A Terms cut releases the committed hold on a term it removes, so
    the term comes back free when the Terms grow again, and the Parameters
    panel drops its pending edit on a removed term, so nothing is left for
    Apply to refuse. A Type switch releases the Chebyshev's holds and starts
    every new coefficient free. Every press is a real click. A project of its
    own, since the edits are written."""
    httpd, client = _serve(tmp_path_factory, "next-bg-edits")
    url = f"http://127.0.0.1:{httpd.server_address[1]}/"
    try:
        status, body = client.patch("/api/params", {"vary": {"instrument.background.*": True}})
        assert status == 200, body
        status, body = client.patch("/api/params", {"hold": {"instrument.background.c1": True}})
        assert status == 200, body
        page = _open_window(browser, url)

        def rows():
            return {r["path"]: r for r in client.get("/api/params")[1]["parameters"]
                    if r["path"].startswith("instrument.background.c")}

        def pending() -> str:
            note = page.locator(".actions .pending")
            return note.text_content() if note.count() else ""

        page.locator("section.graphs .tabs").get_by_role("tab", name="Background", exact=True).click()
        page.wait_for_selector('input[aria-label="Terms"]:not([disabled])')
        _set_terms(page, 6)
        grown = rows()
        assert sorted(grown) == [f"instrument.background.c{k}" for k in range(6)]
        assert all(grown[f"instrument.background.c{k}"]["vary"] for k in (3, 4, 5)), grown
        assert grown["instrument.background.c1"]["held"]

        # hold c5 by its chip and apply it: a committed hold on a term a cut removes
        page.get_by_role("button", name="Hold term 5", exact=True).click()
        page.wait_for_function(
            "document.querySelector('.actions .pending')?.textContent === '1 pending'")
        page.locator(".actions").get_by_role("button", name="Apply", exact=True).click()
        page.wait_for_function(
            "document.querySelector('.actions .pending')?.textContent !== '1 pending'")
        assert rows()["instrument.background.c5"]["held"]

        # pending flags on the free terms, c4 among them, by the Parameters
        # panel's Background group box (its terms are drawn on the graph)
        page.locator("section.model .tabs").get_by_role("tab", name="Parameters", exact=True).click()
        # a group's box shows as ticked; under the staged plan its stage's
        # badge stands in its place (WP-2378, inventory row 97)
        page.get_by_role("group", name="Refine").get_by_role(
            "button", name="As ticked", exact=True).click()
        page.locator('section.model input[aria-label="refine the background group"]').click()
        page.wait_for_function(
            "document.querySelector('.actions .pending')?.textContent === '4 pending'")

        _set_terms(page, 4)
        assert sorted(rows()) == [f"instrument.background.c{k}" for k in range(4)]
        # the pending flag on c4 went with c4, and Apply sends the other three
        page.wait_for_function(
            "document.querySelector('.actions .pending')?.textContent === '3 pending'")
        page.locator(".actions").get_by_role("button", name="Apply", exact=True).click()
        page.wait_for_function(
            "(document.querySelector('.actions .pending')?.textContent ?? '') === ''")
        cut = rows()
        assert [cut[f"instrument.background.c{k}"]["vary"] for k in (0, 2, 3)] == [False] * 3, cut
        # free them again by the same box, for what follows
        page.locator('section.model input[aria-label="refine the background group"]').click()
        page.locator(".actions").get_by_role("button", name="Apply", exact=True).click()
        page.wait_for_function(
            "(document.querySelector('.actions .pending')?.textContent ?? '') === ''")
        page.locator("section.graphs .tabs").get_by_role("tab", name="Background", exact=True).click()
        page.wait_for_selector('input[aria-label="Terms"]:not([disabled])')

        _set_terms(page, 6)
        back = rows()
        assert not back["instrument.background.c5"]["held"], back["instrument.background.c5"]
        assert back["instrument.background.c5"]["vary"] and back["instrument.background.c4"]["vary"]
        assert back["instrument.background.c1"]["held"]

        page.locator('[aria-label="Type"] button', has_text="P-spline").click()
        page.wait_for_selector('input[aria-label="Stiffness"]')
        _frames(page, 4)
        spline = rows()
        assert len(spline) > 6
        assert all(r["vary"] and not r["held"] for r in spline.values()), \
            [p for p, r in spline.items() if r["held"] or not r["vary"]]
        assert not page.errors, page.errors
        page.close()
    finally:
        httpd.shutdown()


def test_today_s_terms_box_leaves_no_stale_hold(browser, tmp_path_factory):
    """WP-2229 case 1, on today's page: its Model tab's Terms box sends the
    instrument alone, and the server releases the hold on a term the cut
    removes and frees the terms the extension adds. Before, the box sent no
    arms and built an added term fixed, so the hold came back with the term.
    Typed and committed with the keyboard, as a person does. A project of its
    own, since the edits are written."""
    httpd, client = _serve(tmp_path_factory, "today-terms")
    url = f"http://127.0.0.1:{httpd.server_address[1]}/"
    try:
        status, body = client.patch("/api/params", {"vary": {"instrument.background.*": True}})
        assert status == 200, body
        status, body = client.patch("/api/params", {"hold": {"instrument.background.c2": True}})
        assert status == 200, body
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        errors: list[str] = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.goto(url)
        page.locator("nav.tabs").get_by_role("button", name="Model", exact=True).click()

        def rows():
            return {r["path"]: r for r in client.get("/api/params")[1]["parameters"]
                    if r["path"].startswith("instrument.background.c")}

        def terms(n: int) -> None:
            box = page.locator("label.inline", has_text="terms").locator("input")
            box.click()
            page.keyboard.press("ControlOrMeta+A")
            page.keyboard.type(str(n))
            # wait for the answer: the edit's node lands before the free arm's
            # set_vary in one request, so a row count alone can read between
            with page.expect_response(lambda r: r.url.endswith("/api/instrument")
                                      and r.request.method == "PATCH"):
                page.keyboard.press("Enter")
            for _ in range(100):
                if len(rows()) == n:
                    return
                page.wait_for_timeout(50)
            raise AssertionError(f"the background never reached {n} terms: {sorted(rows())}")

        before = len(rows())
        assert rows()["instrument.background.c2"]["held"]
        terms(2)
        assert sorted(rows()) == ["instrument.background.c0", "instrument.background.c1"]
        terms(before + 1)
        back = rows()
        assert not back["instrument.background.c2"]["held"], back["instrument.background.c2"]
        assert all(back[f"instrument.background.c{k}"]["vary"]
                   for k in range(2, before + 1)), back
        assert not errors, errors
        page.close()
    finally:
        httpd.shutdown()


#: A five-stage plan, as acceptance row 8 asks, on the synthetic project.
FIVE_STAGES = [
    {"name": "scale", "turn_on": ["phases.*.scale"], "max_iter": 5},
    {"name": "background", "turn_on": ["instrument.background.*"], "max_iter": 5},
    {"name": "cell", "turn_on": ["phases.*.cell.*"], "max_iter": 5},
    {"name": "zero", "turn_on": ["instrument.zero_shift"], "max_iter": 5},
    {"name": "biso", "turn_on": ["phases.*.atoms.*.biso"], "max_iter": 5},
]


@pytest.fixture(scope="module")
def next_plan(tmp_path_factory):
    """A project whose stored plan has five stages, served as ``rietx gui`` serves it."""
    httpd, client = _serve(tmp_path_factory, "next-plan")
    status, body = client.put("/api/plan", {"plan": {"stages": FIVE_STAGES}})
    assert status == 200, body
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}/", client
    finally:
        httpd.shutdown()


def _open_next_plan(browser, url: str):
    page = _open_window(browser, url)
    page.locator("section.model .tabs").get_by_role("tab", name="Plan", exact=True).click()
    page.wait_for_selector("section[aria-label=plan] .stg .badge")
    _frames(page)
    return page


def _next_names(page) -> list[str]:
    return page.locator("section[aria-label=plan] input.sn").evaluate_all(
        "els => els.map(e => e.value)")


def test_the_rebuilt_plan_reorders_by_a_real_drag_and_moves_nothing_else(browser, next_plan):
    """WP-2231 on a five-stage plan. A press on the grip with no drag moves
    nothing. A real drag drops the stage where its centre crossed and is one
    pending edit in the action bar, whose slot is reserved, so no landmark
    moves. ⌘Z takes it back, ⇧⌘Z redoes it, and the bar's Revert restores
    the stored plan."""
    url, _ = next_plan
    page = _open_next_plan(browser, url)
    names = _next_names(page)
    assert names == [s["name"] for s in FIVE_STAGES]

    box = page.locator('[data-handle="2"]').bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    before = page.evaluate(SNAP, WINDOW_LANDMARKS)
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.up()
    _frames(page)
    assert _next_names(page) == names
    assert not _moved(before, page.evaluate(SNAP, WINDOW_LANDMARKS))

    top = page.locator('[data-handle="0"]').bounding_box()
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x, top["y"] - 12, steps=8)
    page.mouse.up()
    _frames(page)
    assert _next_names(page) == [names[2], names[0], names[1], *names[3:]]
    assert page.locator(".actions .pending").text_content().strip() == "1 pending"
    moved = _moved(before, page.evaluate(SNAP, WINDOW_LANDMARKS))

    page.keyboard.press("ControlOrMeta+z")
    _frames(page)
    assert _next_names(page) == names
    page.keyboard.press("ControlOrMeta+Shift+z")
    _frames(page)
    assert _next_names(page)[0] == names[2]
    page.get_by_role("button", name="Revert", exact=True).click()
    _frames(page)
    assert _next_names(page) == names
    assert page.locator(".actions .pending").text_content().strip() == ""
    assert not page.errors, page.errors
    page.close()
    assert not moved, moved


def test_the_rebuilt_plan_picker_adds_a_chip_and_moves_nothing(browser, next_plan):
    """`+ Add` opens the grouped picker. The stage's own glob is offered
    disabled, and a glob another stage frees says it moves from there. The
    chosen one becomes a chip in the stage's Free row, one pending edit, and
    neither the picker nor the chip moves a landmark."""
    url, _ = next_plan
    page = _open_next_plan(browser, url)
    before = page.evaluate(SNAP, WINDOW_LANDMARKS)
    zero = page.locator('section[aria-label=plan] .stg[data-stage="3"]')
    zero.get_by_role("button", name="+ Add", exact=True).click()
    dialog = page.get_by_role("dialog", name="Add to stage 4", exact=True)
    dialog.get_by_role("textbox", name="Search parameters", exact=True).fill("zero")
    own = dialog.locator('button.op[title="instrument.zero_shift"]')
    assert own.is_disabled() and "in this stage" in own.text_content()
    page.keyboard.press("Escape")
    _frames(page)
    assert not dialog.count()

    stage = page.locator('section[aria-label=plan] .stg[data-stage="2"]')
    stage.get_by_role("button", name="+ Add", exact=True).click()
    dialog = page.get_by_role("dialog", name="Add to stage 3", exact=True)
    dialog.get_by_role("textbox", name="Search parameters", exact=True).fill("zero")
    choice = dialog.locator('button.op[title="instrument.zero_shift"]')
    assert "moves from stage 4" in choice.text_content()
    choice.click()
    _frames(page)
    free = stage.locator(".stg2").first.locator(".pt")
    assert free.evaluate_all("els => els.map(e => e.title)") == [
        "phases.*.cell.*", "instrument.zero_shift"]
    assert page.locator(".actions .pending").text_content().strip() == "1 pending"

    # the picker stays open after a choice, so a glob no group names is
    # typed into it and entered as itself
    assert dialog.count()
    search = dialog.get_by_role("textbox", name="Search parameters", exact=True)
    search.fill("phases.*.atoms.0.*")
    search.press("Enter")
    _frames(page)
    assert free.evaluate_all("els => els.map(e => e.title)") == [
        "phases.*.cell.*", "instrument.zero_shift", "phases.*.atoms.0.*"]
    page.keyboard.press("Escape")
    _frames(page)
    moved = _moved(before, page.evaluate(SNAP, WINDOW_LANDMARKS))
    page.get_by_role("button", name="Revert", exact=True).click()
    _frames(page)
    assert not page.errors, page.errors
    page.close()
    assert not moved, moved


def _biso(client) -> float:
    rows = client.get("/api/params")[1]["parameters"]
    return next(r["value"] for r in rows if r["path"] == "phases.0.atoms.0.biso")


def _retype_line(page, line, text: str) -> None:
    """A real click on the line, then Home, Shift+End and typing over it."""
    line.scroll_into_view_if_needed()
    line.click()
    page.keyboard.press("Home")
    page.keyboard.press("Shift+End")
    page.keyboard.type(text)


def test_the_rebuilt_text_tab_applies_a_typed_value_from_the_bar(browser, tmp_path_factory):
    """WP-2231 rows 139-146. The Text tab names the file and its sync word. A
    value typed into the editor marks its line, is one pending edit in the
    action bar and moves no place; the bar's Apply stores it. ⌘⏎ inside the
    editor applies a second value and starts no run. A project of its own,
    since both applies are written."""
    httpd, client = _serve(tmp_path_factory, "next-text")
    url = f"http://127.0.0.1:{httpd.server_address[1]}/"
    try:
        page = _open_window(browser, url)
        runs = []
        page.on("request", lambda r: runs.append(r.url) if "/api/run" in r.url else None)
        page.locator("section.model .tabs").get_by_role("tab", name="Text", exact=True).click()
        text = page.locator("section[aria-label=text]")
        page.wait_for_function(
            "() => document.querySelector('section[aria-label=text] .sync')?.textContent === 'in sync'")
        page.wait_for_selector("section[aria-label=text] .cm-content")
        _frames(page)
        assert text.locator(".bar .file").text_content() == "sample.rxt"
        assert not text.get_by_role("button").count()
        # ⌘⏎ in the editor is its Apply, so with nothing typed it refines nothing
        text.locator(".cm-line", has_text="atoms.0.biso").click()
        page.keyboard.press("ControlOrMeta+Enter")
        _frames(page)
        assert not runs, runs
        before = page.evaluate(SNAP, WINDOW_LANDMARKS)

        line = text.locator(".cm-line", has_text="atoms.0.biso")
        _retype_line(page, line, "atoms.0.biso 0.7")
        page.wait_for_function(
            "() => document.querySelector('section[aria-label=text] .sync')?.textContent === 'edited'")
        _frames(page)
        assert page.locator(".actions .pending").text_content().strip() == "1 pending"
        assert "atoms.0.biso 0.7" in text.locator(".cm-edited").all_text_contents()[0]
        moved = _moved(before, page.evaluate(SNAP, WINDOW_LANDMARKS))

        page.get_by_role("button", name="Apply", exact=True).click()
        page.wait_for_function(
            "() => document.querySelector('section[aria-label=text] .sync')?.textContent === 'in sync'")
        _frames(page)
        assert _biso(client) == pytest.approx(0.7)
        assert page.locator(".actions .pending").text_content().strip() == ""
        assert not text.locator(".cm-edited").count()

        _retype_line(page, text.locator(".cm-line", has_text="atoms.0.biso"), "atoms.0.biso 0.8")
        page.wait_for_function(
            "() => document.querySelector('section[aria-label=text] .sync')?.textContent === 'edited'")
        page.keyboard.press("ControlOrMeta+Enter")
        page.wait_for_function(
            "() => document.querySelector('section[aria-label=text] .sync')?.textContent === 'in sync'")
        _frames(page)
        assert _biso(client) == pytest.approx(0.8)
        assert not runs, runs
        assert not page.errors, page.errors
        page.close()
        assert not moved, moved
    finally:
        httpd.shutdown()


# -- the History tab (WP-2211) --------------------------------------------------

#: The History tab's own places, beside the window's: the tab strip, its view
#: choice and every row with its two buttons.
HISTORY_LANDMARKS = WINDOW_LANDMARKS + [
    "section.bottom", "section.bottom > .tabs", "section.bottom > .tabs > *",
    "table.hist tr", "table.hist button", ".legend .key .gut", ".legend .gut.row",
]


def _history_window(browser, tmp_path_factory):
    """A project with two fitted stages, its window open on the History table."""
    httpd, client = _serve(tmp_path_factory, "history")
    status, run = client.post("/api/run", {"kind": "stage", "stage": {
        "name": "bkg", "turn_on": ["phases.*.scale", "instrument.background.*"], "max_iter": 5}})
    assert status == 200, run
    _wait_idle(client)
    url = f"http://127.0.0.1:{httpd.server_address[1]}/"
    page = _open_window(browser, url)
    page.get_by_role("button", name="Show the console", exact=True).click()
    page.get_by_role("tab", name=re.compile(r"^History")).click()
    page.locator('[aria-label="History view"] button', has_text="Table").click()
    page.wait_for_selector("table.hist tbody tr")
    _frames(page)
    return httpd, client, page


def _row(page, step: str):
    return page.locator("table.hist tbody tr", has=page.locator("td.what", has_text=step))


#: The candidate table's heads whose ink centre lies outside the ink of the
#: values under them, as `[label, centre, left, right]` (WP-2240, the third
#: look). Ink is a `Range` over the text, never a box: a head over white space
#: sits inside its own cell. A head spanning several columns is read against
#: the values of all of them.
_HEADS_OVER_VALUES = r"""() => {
  const t = document.querySelector('table.cands');
  const ink = (el) => {
    const r = document.createRange(); r.selectNodeContents(el);
    const q = [...r.getClientRects()].filter((x) => x.width > 0.5);
    return q.length ? [Math.min(...q.map((x) => x.left)), Math.max(...q.map((x) => x.right))] : null;
  };
  const grid = []; const heads = [];
  [...t.tHead.rows].forEach((tr, ri) => {
    grid[ri] = grid[ri] || []; let c = 0;
    for (const th of tr.cells) {
      while (grid[ri][c]) c++;
      for (let dr = 0; dr < th.rowSpan; dr++) for (let dc = 0; dc < th.colSpan; dc++) {
        grid[ri + dr] = grid[ri + dr] || []; grid[ri + dr][c + dc] = th; }
      heads.push([th, c, th.colSpan]); c += th.colSpan;
    }
  });
  const off = [];
  for (const [th, first, n] of heads) {
    const h = ink(th); if (!h) continue;
    let l = Infinity, r = -Infinity;
    for (const tr of t.tBodies[0].rows) {
      let c = 0;
      for (const td of tr.cells) {
        const v = c >= first && c < first + n ? ink(td) : null;
        if (v) { l = Math.min(l, v[0]); r = Math.max(r, v[1]); }
        c += td.colSpan;
      }
    }
    const mid = (h[0] + h[1]) / 2;
    if (r > l && (mid < l || mid > r)) off.push([th.innerText, mid, l, r]);
  }
  return off;
}"""


def _ink_pixels(page, hex_colour: str) -> int:
    """Pixels of the plot within a small distance of one colour: what the
    canvas painted, never the option it was handed."""
    import io

    import numpy as np
    from PIL import Image

    png = page.locator(".plot").screenshot()
    pixels = np.asarray(Image.open(io.BytesIO(png)).convert("RGB")).astype(int)
    want = np.array([int(hex_colour[i:i + 2], 16) for i in (1, 3, 5)])
    return int((np.abs(pixels - want).sum(axis=-1) < 24).sum())


def test_compare_draws_the_node_s_curve_and_moves_nothing(browser, tmp_path_factory):
    """Compare overlays an earlier node's fit, dashed in its own ink, and names it
    in the legend; a second press takes it off. Neither press moves a place."""
    from rietx.viz.theme import TOKENS

    httpd, client, page = _history_window(browser, tmp_path_factory)
    try:
        theme = page.evaluate("document.documentElement.dataset.theme")
        ink = {**TOKENS["light"], **TOKENS[theme]}["--plot-compare"]
        before = page.evaluate(SNAP, HISTORY_LANDMARKS)
        drawn_before = _ink_pixels(page, ink)
        row = _row(page, "scale")
        compare = row.get_by_role("button", name="Compare", exact=True)
        compare.click()
        page.wait_for_selector(".legend .gut:has-text('scale')")
        _frames(page)
        assert compare.get_attribute("aria-pressed") == "true"
        moved = _moved(before, page.evaluate(SNAP, HISTORY_LANDMARKS))
        drawn = _ink_pixels(page, ink)
        assert drawn > drawn_before + 50, (drawn_before, drawn)
        compare.click()
        page.wait_for_function("() => ![...document.querySelectorAll('.legend .gut')]"
                               ".some((b) => b.textContent.trim() === 'scale')")
        _frames(page)
        moved += _moved(before, page.evaluate(SNAP, HISTORY_LANDMARKS))
        # off again: back near where it started (the observed crosses'
        # antialiased edges land a few pixels either way)
        off = _ink_pixels(page, ink)
        assert off - drawn_before < (drawn - drawn_before) / 4, (drawn_before, drawn, off)
        assert not page.errors, page.errors
        assert not moved, moved
    finally:
        page.close()
        httpd.shutdown()


PENDING = "() => /\\d+ pending/.test(document.querySelector('.actions .pending')?.textContent ?? '')"
NONE_PENDING = "() => (document.querySelector('.actions .pending')?.textContent ?? '').trim() === ''"


def test_restore_then_apply_reaches_the_node_and_revert_changes_nothing(
        browser, tmp_path_factory):
    """Restore loads an earlier node's values as pending edits, moving nothing;
    Revert drops them and the head stays; Restore then Apply lands the node's
    values, every one, on a new head."""
    httpd, client, page = _history_window(browser, tmp_path_factory)
    try:
        nodes = client.get("/api/history")[1]
        head = nodes["head"]
        scale = next(n["id"] for n in nodes["nodes"] if n["name"] == "scale")
        assert client.get(f"/api/history/diff?a={scale}&b={head}")[1]["diff"]

        before = page.evaluate(SNAP, HISTORY_LANDMARKS)
        _row(page, "scale").get_by_role("button", name="Restore", exact=True).click()
        page.wait_for_function(PENDING)
        _frames(page)
        moved = _moved(before, page.evaluate(SNAP, HISTORY_LANDMARKS))
        page.get_by_role("button", name="Revert", exact=True).click()
        page.wait_for_function(NONE_PENDING)
        assert client.get("/api/history")[1]["head"] == head

        _row(page, "scale").get_by_role("button", name="Restore", exact=True).click()
        page.wait_for_function(PENDING)
        page.get_by_role("button", name="Apply", exact=True).click()
        page.wait_for_function(NONE_PENDING)
        after = client.get("/api/history")[1]["head"]
        assert after != head
        assert client.get(f"/api/history/diff?a={scale}&b={after}")[1]["diff"] == {}
        assert not page.errors, page.errors
        assert not moved, moved
    finally:
        page.close()
        httpd.shutdown()


def test_no_history_control_moves_the_window(browser, tmp_path_factory):
    """The view choice asks for the panel to change; every other press of the
    History tab moves no place: a row's menu, the ? box, Esc out of each."""
    httpd, client, page = _history_window(browser, tmp_path_factory)
    try:
        before = page.evaluate(SNAP, HISTORY_LANDMARKS)
        failures = []

        def check(label):
            _frames(page)
            moved = _moved(before, page.evaluate(SNAP, HISTORY_LANDMARKS))
            if moved:
                failures.append(f"{label!r}: " + "; ".join(moved[:4]))

        _row(page, "scale").click(button="right")
        page.wait_for_selector(".rx-menu")
        names = page.locator(".rx-menu [role^=menuitem]").all_text_contents()
        assert [n.strip() for n in names] == [
            "Compare values…", "Make current", "Branch from here…", "Name…", "Note…"]
        menu = page.locator(".rx-menu").bounding_box()
        assert menu["y"] >= 0 and menu["y"] + menu["height"] <= 900, menu
        check("a row's menu")
        page.keyboard.press("Escape")
        # a row's click shows its details in the pane already there (row 155)
        _row(page, "scale").locator("td.what").click()
        page.wait_for_selector('aside[aria-label="Node details"] .dth:has-text("scale")')
        check("a row's click")
        page.get_by_role("button", name="About the History tab", exact=True).click()
        page.wait_for_selector(".helpbox")
        box = page.locator(".helpbox").bounding_box()
        assert box["y"] + box["height"] <= 900, box
        check("the ? box")
        page.keyboard.press("Escape")
        check("Esc")
        assert not page.errors, page.errors
        assert not failures, "\n".join(failures)
    finally:
        page.close()
        httpd.shutdown()


def test_the_history_panes_hold_their_widths_and_move_no_row(browser, tmp_path_factory):
    """A node's details sit in a 440 px pane at the History tab's right, and
    Compare values… swaps it for the value diff at 640 px (WP-2211, questions 6
    and 7, ruled 2026-12-01). Opening the diff narrows the list as ruled and
    moves no row up or down, nor any place outside the tab; × puts every place
    back."""
    httpd, client, page = _history_window(browser, tmp_path_factory)
    try:
        side = page.locator("aside.side")
        assert round(side.bounding_box()["width"]) == 440
        head = client.get("/api/history")[1]["head"]
        assert page.locator('aside[aria-label="Node details"] .facts').text_content().startswith(f"Node{head}")
        before = page.evaluate(SNAP, HISTORY_LANDMARKS)
        window_before = page.evaluate(SNAP, WINDOW_LANDMARKS)
        _row(page, "scale").locator("td.what").click(button="right")
        page.get_by_role("menuitem", name="Compare values…", exact=True).click()
        page.wait_for_selector('aside[aria-label="Compare values"] .dtab tbody tr')
        _frames(page)
        assert round(side.bounding_box()["width"]) == 640
        assert page.evaluate("document.documentElement.scrollWidth") <= 1440
        assert page.locator(".dtab thead th").all_text_contents()[3:] == ["Δ", "Δ %"]
        moved = _moved(window_before, page.evaluate(SNAP, WINDOW_LANDMARKS))
        assert not moved, moved
        after = page.evaluate(SNAP, HISTORY_LANDMARKS)
        rows = [k for k in before if k.startswith("table.hist tr")]
        shifted = [k for k in rows if k in after and (abs(after[k][1] - before[k][1]) > 1
                                                       or abs(after[k][3] - before[k][3]) > 1)]
        assert not shifted, shifted
        side.get_by_role("button", name="Close", exact=True).click()
        page.wait_for_selector('aside[aria-label="Node details"] .dth:has-text("scale")')
        _frames(page)
        assert round(side.bounding_box()["width"]) == 440
        moved = _moved(before, page.evaluate(SNAP, HISTORY_LANDMARKS))
        assert not moved, moved
        assert not page.errors, page.errors
    finally:
        page.close()
        httpd.shutdown()


_LIST_WIDTHS = """() => { const h = document.querySelector('.history');
  return h && h.offsetParent ? [h.scrollWidth, h.clientWidth] : null; }"""


def test_a_narrow_window_keeps_the_history_rows_whole(browser, tmp_path_factory):
    """The list keeps the width its rows need (the maintainer, 2026-12-02: at
    1000 px the list beside the diff was "completely pointless"). Where a pane
    cannot sit beside that floor, the details fold away and the diff, which
    was asked for, takes the list's place; × brings the list back (WP-2211,
    ruled 2026-12-01). The window never scrolls sideways."""
    httpd, client, page = _history_window(browser, tmp_path_factory)
    try:
        page.set_viewport_size({"width": 1000, "height": 900})
        _frames(page)
        scroll, client_w = page.evaluate(_LIST_WIDTHS)
        assert scroll <= client_w, (scroll, client_w)
        assert page.locator('aside[aria-label="Node details"]').count() == 0
        _row(page, "scale").locator("td.what").click(button="right")
        page.get_by_role("menuitem", name="Compare values…", exact=True).click()
        page.wait_for_selector('aside[aria-label="Compare values"] .dtab tbody tr')
        _frames(page)
        assert page.evaluate(_LIST_WIDTHS) is None
        side = page.locator('aside[aria-label="Compare values"]').bounding_box()
        assert side["x"] == 0 and round(side["width"]) == 1000, side
        assert page.evaluate("document.documentElement.scrollWidth") <= 1000
        page.locator("aside.side").get_by_role("button", name="Close", exact=True).click()
        page.wait_for_selector("table.hist tbody tr")
        _frames(page)
        scroll, client_w = page.evaluate(_LIST_WIDTHS)
        assert scroll <= client_w, (scroll, client_w)
        # wide again: the details return beside the list at their width
        page.set_viewport_size({"width": 1440, "height": 900})
        page.wait_for_selector('aside[aria-label="Node details"]')
        _frames(page)
        assert round(page.locator("aside.side").bounding_box()["width"]) == 440
        assert not page.errors, page.errors
    finally:
        page.close()
        httpd.shutdown()


def test_the_pick_step_picks_frames_a_line_and_a_tick_moves_nothing(browser, tmp_path_factory):
    """The peaks-and-indexing workflow's Pick step at ``/next``, by real clicks (WP-2240).

    Choosing the workflow from the menu shows its four steps and the two graph
    tabs it draws; Pick peaks in the step's foot fills the table; a tickbox
    leaves a line out without moving the table or the frame (round 11b call 22,
    `gui/STYLE.md` principle 4); a row's click frames its line, so the Pattern
    graph is zoomed and Show all is offered.
    """
    httpd, _client = _serve(tmp_path_factory, "next-index")
    url = f"http://127.0.0.1:{httpd.server_address[1]}/"
    page = _open_next(browser, url, 1440)
    try:
        page.locator("button.mbtn.wf").click()
        page.get_by_role("menuitemradio", name="Peaks and indexing", exact=True).click()
        page.wait_for_selector("nav.steps button.step")
        assert page.locator("nav.steps button.step .sname").all_text_contents() == [
            "Pick peaks", "Fit peaks", "Index", "Judge"]
        assert page.locator("section.graphs .tabs [role=tab]").all_text_contents() == [
            "Pattern", "Peaks"]
        assert page.locator(".actions").count() == 0
        page.locator(".foot").get_by_role("button", name="Pick peaks", exact=True).click()
        page.wait_for_selector("table.lines tbody tr")
        _frames(page)
        n = page.locator("table.lines tbody tr").count()
        assert n > 3, n
        landmarks = NEXT_LANDMARKS + ["nav.steps", "nav.steps > *", ".segmented", "table.lines",
                                      "table.lines thead th"]
        before = page.evaluate(SNAP, landmarks)
        first = page.locator("table.lines tbody tr").first
        first.locator("input[type=checkbox]").scroll_into_view_if_needed()
        with page.expect_response("**/api/peaks/flag"):
            first.locator("input[type=checkbox]").click()
        _frames(page)
        assert "off" in (first.get_attribute("class") or "")
        moved = _moved(before, page.evaluate(SNAP, landmarks))
        assert not moved, moved
        assert page.locator("table.lines tbody tr").count() == n
        show_all = page.get_by_role("button", name="Show all", exact=True)
        assert show_all.is_disabled()
        page.locator("table.lines tbody tr").nth(1).locator("td.num").first.click()
        _frames(page)
        assert "sel" in (page.locator("table.lines tbody tr").nth(1).get_attribute("class") or "")
        assert show_all.is_enabled()
        assert not page.errors, page.errors
    finally:
        page.close()
        httpd.shutdown()


def test_an_overrule_note_is_read_off_the_stored_list(browser, tmp_path_factory):
    """A line ticked over rietx's flag says so, and still says so after a reload (WP-2329).

    The Pick step's "used by you over …" note was a per-session map, so a
    reload lost it while the server kept the overrule.  Now the page reads
    each row's served ``overruled``.  The flag is put on through the route a
    ``.rxt`` flag edit takes, since the synthetic pattern's picker flags none
    of its lines; the tick is a real click.
    """
    httpd, client = _serve(tmp_path_factory, "next-overrule")
    url = f"http://127.0.0.1:{httpd.server_address[1]}/"
    status, picked = client.post("/api/peaks", {})
    assert status == 200, picked
    status, flagged = client.post("/api/peaks/flag", {"index": 2, "flags": ["duplicate_line"]})
    assert status == 200 and not flagged["peaks"][2]["usable"], flagged

    def open_pick(page):
        if page.locator("nav.steps button.step").count() == 0:
            page.locator("button.mbtn.wf").click()
            page.get_by_role("menuitemradio", name="Peaks and indexing", exact=True).click()
        page.wait_for_selector("table.lines tbody tr")
        _frames(page)

    def note(page) -> str:
        return page.locator("table.lines tbody tr[data-row='2'] td.note").inner_text()

    page = _open_next(browser, url, 1440)
    try:
        open_pick(page)
        row = page.locator("table.lines tbody tr[data-row='2']")
        assert "used by you over" not in note(page)
        box = row.locator("input[type=checkbox]")
        box.scroll_into_view_if_needed()
        with page.expect_response("**/api/peaks/flag"):
            box.click()
        _frames(page)
        assert box.is_checked()
        assert "used by you over" in note(page), note(page)
        page.reload()
        page.wait_for_selector("section.graphs .tabs button")
        open_pick(page)
        assert "used by you over" in note(page), note(page)
        assert not page.errors, page.errors
    finally:
        page.close()
        httpd.shutdown()


def _find_lens(page, x: float, top: float, bottom: float):
    """Sweep the pointer down a column of the plot and return the middle of
    the band where the page says a lens is under it (`.host.onmark`): the
    lenses are canvas ink, so a person's pointer is the one way to find one."""
    y, hits = top, []
    while y < bottom:
        page.mouse.move(x, y)
        on = page.locator(".plot .host.onmark").count() > 0
        if on:
            hits.append(y)
        elif hits:
            break
        y += 2
    return (hits[0] + hits[-1]) / 2 if hits else None


def test_the_peak_lines_on_the_pattern_answer_the_object_grammar(browser, tmp_path_factory):
    """The Pattern graph is the peak list's editing surface while the workflow
    is up (WP-2240 task 5, interaction rules 1 to 12), by real pointer events.

    A framed line's lens is found under the pointer; a click on it opens its
    bar; a drag moves it with the mark under the pointer, and Esc right after
    takes the move back with the line still chosen (call 35); a click on empty
    space shows where it lands and adds a line; ⌘Z takes the add back;
    right-click opens the line's menu; Option-click removes the line.
    """
    httpd, _client = _serve(tmp_path_factory, "next-gestures")
    url = f"http://127.0.0.1:{httpd.server_address[1]}/"
    page = _open_next(browser, url, 1440)
    try:
        page.locator("button.mbtn.wf").click()
        page.get_by_role("menuitemradio", name="Peaks and indexing", exact=True).click()
        page.locator(".foot").get_by_role("button", name="Pick peaks", exact=True).click()
        page.wait_for_selector("table.lines tbody tr")
        rows = page.locator("table.lines tbody tr")
        n = rows.count()
        used = [i for i in range(n) if "off" not in (rows.nth(i).get_attribute("class") or "")]
        target = used[len(used) // 2]
        start = rows.nth(target).locator("td.num").first.inner_text()
        rows.nth(target).locator("td.num").first.click()
        _frames(page)
        page.keyboard.press("Escape")
        over = page.locator(".plot .u-over").first.bounding_box()
        cx = over["x"] + over["width"] / 2
        y = _find_lens(page, cx, over["y"] + 4, over["y"] + over["height"] * 0.8)
        assert y is not None, "no lens under the framed line"
        page.mouse.move(cx, y)
        assert page.locator(".plot .host.onmark").count() == 1

        # a click on the lens chooses it and opens its bar
        page.mouse.click(cx, y)
        _frames(page)
        bar = page.locator(".peakbar")
        assert bar.count() == 1 and "° 2θ" in bar.inner_text()
        assert "sel" in (rows.nth(target).get_attribute("class") or "")
        page.keyboard.press("Escape")
        _frames(page)
        assert bar.count() == 0

        # a drag moves the line, its mark under the pointer the whole way
        page.mouse.move(cx, y)
        page.mouse.down()
        for k in range(1, 9):
            page.mouse.move(cx + 5 * k, y)
        _frames(page)
        assert page.locator(".lensmark.moving").count() == 1
        with page.expect_response("**/api/peaks/move"):
            page.mouse.up()
        _frames(page)
        chosen = page.locator("table.lines tbody tr.sel td.num").first
        assert chosen.inner_text() != start
        assert bar.count() == 1
        # Esc right after the drag takes it back, and the line stays chosen
        with page.expect_response("**/api/peaks/undo"):
            page.keyboard.press("Escape")
        _frames(page)
        assert chosen.inner_text() == start
        assert bar.count() == 1
        page.keyboard.press("Escape")
        _frames(page)
        assert bar.count() == 0

        # hover shows where a click lands; the click adds a line after its
        # wait for a double-click, and ⌘Z takes it back
        ex = over["x"] + over["width"] * 0.15
        page.mouse.move(ex, over["y"] + over["height"] * 0.5)
        _frames(page)
        assert page.locator(".lensmark.ghost").count() == 1
        with page.expect_response("**/api/peaks/add"):
            page.mouse.click(ex, over["y"] + over["height"] * 0.5)
        _frames(page)
        assert rows.count() == n + 1
        with page.expect_response("**/api/peaks/undo"):
            page.keyboard.press("ControlOrMeta+z")
        _frames(page)
        assert rows.count() == n

        # right-click on the lens opens the line's menu
        page.mouse.click(over["x"] + over["width"] * 0.9, over["y"] + 2)
        rows.nth(target).locator("td.num").first.click()
        _frames(page)
        page.keyboard.press("Escape")
        y = _find_lens(page, cx, over["y"] + 4, over["y"] + over["height"] * 0.8)
        page.mouse.click(cx, y, button="right")
        page.wait_for_selector(".rx-menu")
        names = [t.strip() for t in page.locator(".rx-menu [role^=menuitem]").all_text_contents()]
        assert names[:2] == ["Leave out of the search", "Delete the line"], names
        page.keyboard.press("Escape")
        _frames(page)

        # Option-click removes the line at once
        page.keyboard.down("Alt")
        page.mouse.move(cx, y)
        _frames(page)
        assert page.locator(".lensmark.danger").count() == 1
        with page.expect_response("**/api/peaks/remove") as gone:
            page.mouse.click(cx, y)
        page.keyboard.up("Alt")
        _frames(page)
        assert gone.value.request.post_data_json == {"index": target}
        positions = page.evaluate(
            "[...document.querySelectorAll('table.lines tbody tr')]"
            ".map((tr) => tr.querySelectorAll('td')[1].innerText.trim())")
        assert len(positions) >= n - 1 and start not in positions, (start, positions)
        assert not page.errors, page.errors
    finally:
        page.close()
        httpd.shutdown()


def test_the_fit_index_and_judge_steps_run_to_an_adopted_cell(browser, tmp_path_factory):
    """The workflow's last three steps at ``/next``, by real clicks (WP-2240 tasks 6 to 8).

    Fit peaks lists the groups and draws their windows in the Peaks graph, and a
    window's Refit is one undo step. Index searches the systems the form leaves
    on, lists the cells, and a row's click draws its lines on the Pattern graph.
    Judge screens the chosen cell's extinctions, and Adopt waits for Apply,
    which lands a Pawley start (the maintainer, 2026-11-23) and hands the
    window to Refinement.
    """
    httpd, client = _serve(tmp_path_factory, "next-judge")
    url = f"http://127.0.0.1:{httpd.server_address[1]}/"
    page = _open_next(browser, url, 1440)
    steps = page.locator("nav.steps button.step")
    try:
        page.locator("button.mbtn.wf").click()
        page.get_by_role("menuitemradio", name="Peaks and indexing", exact=True).click()
        page.locator(".foot").get_by_role("button", name="Pick peaks", exact=True).click()
        page.wait_for_selector("table.lines tbody tr")

        # Fit peaks: the groups, their windows, and a Refit as one undo step
        steps.filter(has_text="Fit peaks").click()
        page.locator(".segmented button", has_text="All groups").click()
        page.wait_for_selector("table.groups tbody tr")
        page.get_by_role("tab", name="Peaks", exact=True).click()
        page.wait_for_selector(".peakfits canvas")
        assert page.locator(".peakfits canvas").count() >= 1
        before = client.get("/api/peaks")[1]["undo"]
        with page.expect_response("**/api/peaks/refit"):
            page.locator(".peakfits button.refit").first.click()
        _frames(page)
        assert client.get("/api/peaks")[1]["undo"] == before + 1

        # Index: leave cubic alone on, search, choose the first cell
        steps.filter(has_text="Index").click()
        page.get_by_role("tab", name="Pattern", exact=True).click()
        systems = page.locator('[aria-label="Crystal systems"] button')
        for name in systems.all_text_contents():
            if name != "cubic":
                with page.expect_response("**/api/project"):
                    systems.filter(has_text=name).click()
        assert client.get("/api/project")[1]["doc"]["indexing"]["search"]["systems"] == ["cubic"]
        # a chosen cell's lines are the strong rule's grey at /next (Yue, 2026-11-23)
        candidate = page.evaluate(
            "getComputedStyle(document.body).getPropertyValue('--line-strong')").strip()
        drawn = _ink_pixels(page, candidate)
        page.locator(".steppane:not(.gone) .foot").get_by_role(
            "button", name="Index", exact=True).click()
        page.wait_for_selector("table.cands tbody tr", timeout=180_000)
        rows = page.locator("table.cands tbody tr")
        assert "cubic" in rows.first.inner_text()
        rows.first.click()
        _frames(page)
        assert "sel" in (rows.first.get_attribute("class") or "")
        assert _ink_pixels(page, candidate) > drawn + 50
        # every head is centred over its column's values, never over white
        # space beside them (Yue, the third look, 2026-11-23)
        off = page.evaluate(_HEADS_OVER_VALUES)
        assert off == [], off

        # Judge: screen the extinctions, choose a group, Adopt, then Apply
        foot = page.locator(".steppane:not(.gone) .foot")
        foot.get_by_role("button", name=re.compile(r"^Judge #1")).click()
        assert "Å" in page.locator(".cellline").inner_text()
        # caveats and engines print rietx.help's words, never the code's
        # names (WP-2249): "trial and error", not "trial_error"
        judged = page.locator(".steppane:not(.gone)").inner_text()
        assert "trial and error" in judged, judged
        assert "_" not in judged, judged
        assert "_" not in foot.locator(".why").inner_text()
        assert page.locator('[aria-label="Engines"] button').all_text_contents() == [
            "dichotomy", "SVD", "trial and error"]
        page.get_by_role("button", name="Screen extinctions", exact=True).click()
        page.wait_for_selector("table.classes tbody tr", timeout=180_000)
        assert page.locator("table.classes .mark").count() == 1
        groups = page.locator(".sgs button")
        assert groups.first.get_attribute("aria-pressed") == "true"
        foot.get_by_role("button", name="Adopt as a Pawley start", exact=True).click()
        assert client.get("/api/project")[1]["doc"]["mode"] != "pawley"
        assert foot.get_by_role("button", name="Revert", exact=True).count() == 1
        with page.expect_response("**/api/index/adopt"):
            foot.get_by_role("button", name="Apply", exact=True).click()
        page.wait_for_function(
            "document.querySelector('button.mbtn.wf').innerText.includes('Refinement')")
        assert client.get("/api/project")[1]["doc"]["mode"] == "pawley"
        assert not page.errors, page.errors
    finally:
        page.close()
        httpd.shutdown()


# -- the Report tab (WP-2247) ---------------------------------------------------

#: The Report tab's places, beside the window's: the bottom panel and its strip.
REPORT_LANDMARKS = WINDOW_LANDMARKS + [
    "section.bottom", "section.bottom > .tabs", "section.bottom > .tabs > *",
]


def _report_window(browser, tmp_path_factory):
    """A fitted project's window, its Report tab opened from the status bar's
    count of findings by a real click."""
    httpd, client = _serve(tmp_path_factory, "report")
    url = f"http://127.0.0.1:{httpd.server_address[1]}/"
    page = _open_window(browser, url)
    count = page.locator("footer.statusbar button.findings")
    assert re.fullmatch(r"(No|\d+) findings?", count.inner_text().strip()), count.inner_text()
    count.click()
    page.wait_for_selector(".report .summary")
    _frames(page)
    return httpd, client, page


def _plot_centre_two_theta(page) -> float:
    """The 2θ the status bar reads with the pointer at the plot's centre."""
    box = page.locator(".plot .host .u-over").first.bounding_box()
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    _frames(page)
    text = page.locator('footer.statusbar .ro[data-id="pos"] .v').inner_text()
    page.mouse.move(box["x"] + box["width"] / 2, 5)
    return float(text.replace("°", "").replace("−", "-"))


def test_the_findings_count_opens_the_report_and_a_region_frames_the_plot(
        browser, tmp_path_factory):
    """The count opens the Report tab, which leads with the summary; a worst
    region's 2θ, clicked, frames that window on the Pattern graph; the count,
    clicked again, closes the panel."""
    httpd, client, page = _report_window(browser, tmp_path_factory)
    try:
        tab = page.locator("section.bottom > .tabs").get_by_role("tab", name="Report", exact=True)
        assert tab.get_attribute("aria-selected") == "true"
        summary = client.get("/api/report")[1]["report"]["summary"]
        assert page.locator(".report .summary").inner_text().strip() == summary.strip()
        region = client.get("/api/report")[1]["report"]["regions"][0]
        page.locator(".report table.regions tbody tr").first.get_by_role("button").click()
        _frames(page, 6)
        at = _plot_centre_two_theta(page)
        assert region["two_theta_lo"] <= at <= region["two_theta_hi"], (at, region)
        page.locator("footer.statusbar button.findings").click()
        _frames(page)
        assert page.locator("section.bottom").count() == 0
        assert not page.errors, page.errors
    finally:
        page.close()
        httpd.shutdown()


def test_no_report_control_moves_the_window(browser, tmp_path_factory):
    """Inside the Report tab, the ? box, the Advanced disclosure and a
    diagnostic's disclosure move no place of the window or the panel's strip."""
    httpd, client, page = _report_window(browser, tmp_path_factory)
    try:
        before = page.evaluate(SNAP, REPORT_LANDMARKS)
        failures = []

        def check(label):
            _frames(page)
            moved = _moved(before, page.evaluate(SNAP, REPORT_LANDMARKS))
            if moved:
                failures.append(f"{label!r}: " + "; ".join(moved[:4]))

        page.get_by_role("button", name="About the Report tab", exact=True).click()
        page.wait_for_selector(".helpbox")
        box = page.locator(".helpbox").bounding_box()
        assert box["y"] + box["height"] <= 900, box
        check("the ? box")
        page.keyboard.press("Escape")
        check("Esc")
        summary = page.locator(".report details.advanced > summary")
        summary.scroll_into_view_if_needed()
        summary.click()
        check("Advanced, opened")
        summary.click()
        check("Advanced, closed")
        diag = page.locator(".report details.fitdiag > summary").first
        diag.scroll_into_view_if_needed()
        diag.click()
        check("a diagnostic's disclosure")
        assert not page.errors, page.errors
        assert not failures, "\n".join(failures)
    finally:
        page.close()
        httpd.shutdown()


# -- every control on the rebuilt page (WP-2378, the milestone's row 1) -----------

#: The places no click may move, on every pane of the rebuilt page: the frame,
#: the Pattern graph's head and plot, the action bar and the status bar.
SWEEP_LANDMARKS = WINDOW_LANDMARKS + ["section.bottom", "section.bottom > .tabs"]

#: Each starting state: its label, how a fresh page reaches it, and the region
#: whose controls are pressed there. A control is pressed in one state only.
SWEEP_STATES = [
    ("frame", [], "header.topbar, footer.statusbar"),
    ("Pattern graph", [("graph", "Pattern")], "section.graphs"),
    ("Peaks graph", [("graph", "Peaks")], "section.graphs"),
    ("Background graph", [("graph", "Background")], "section.graphs"),
    ("Structure graph", [("graph", "Structure")], "section.graphs"),
    ("Parameters tab", [("model", "Parameters")], "section.model"),
    ("Interactive tab", [("model", "Interactive")], "section.model"),
    ("Plan tab", [("model", "Plan")], "section.model"),
    ("Text tab", [("model", "Text")], "section.model"),
    ("Console", [("bottom", "Console")], "section.bottom"),
    ("History", [("bottom", "History")], "section.bottom"),
    ("Report", [("bottom", "Report")], "section.bottom"),
]

#: Controls a sweep does not press, each with why. A collapse toggle and the
#: findings count open or close a panel, which asks for the move (row 1's own
#: exception). A control that starts a run has its own test of what a run moves
#: (`test_a_refine_moves_nothing_while_it_runs_or_after`). One that moves the
#: project's head (a checkout, an apply) would change every later state's page.
SWEEP_SKIP = re.compile(
    r"^(Hide the graphs|Show the graphs|Hide the model|Show the model|Hide the console|"
    r"Show the console|No findings|\d+ findings?|Stop|Refine.*|Apply.*|Run.*|Pick.*|"
    r"Refit.*|Index.*|Check out.*|Restore.*|Branch.*|Adopt.*)$")

#: Every pressable control in a region, visible and enabled, with an index into
#: one query a playwright locator repeats, and a signature: a table's repeated
#: rows (every value, every refine box) share one, and two of each are pressed.
SWEEP_CONTROLS = """(root) => {
  const q = 'button, [role=tab], [role=button], input[type=checkbox], input[type=radio], select, summary';
  const all = [...document.querySelectorAll(root)].flatMap((r) => [...r.querySelectorAll(q)]);
  return all.map((e, i) => {
    const name = (e.getAttribute('aria-label') || e.textContent || '').trim().replace(/\\s+/g, ' ');
    const shown = e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden';
    const sig = e.tagName + '.' + [...e.classList].sort().join('.') + ':' + name.replace(/[\\d.,−+×-]+/g, '#');
    return { i, name: name.slice(0, 60), sig, tab: e.getAttribute('role') === 'tab',
             ok: !!shown && !e.disabled && !e.closest('[inert]') };
  });
}"""

SWEEP_QUERY = ("button, [role=tab], [role=button], input[type=checkbox], input[type=radio], "
               "select, summary")


def _sweep_find(page, root: str, sig: str, nth: int):
    """The index of the ``nth`` control carrying ``sig`` on this page, once the
    page has drawn it: a panel fills in after its fetch, so an index read on
    one page names another control on the next."""
    for _ in range(30):
        same = [c for c in page.evaluate(SWEEP_CONTROLS, root) if c["sig"] == sig]
        if len(same) > nth and same[nth]["ok"]:
            return same[nth]["i"]
        _frames(page, 6)
    return None


def _sweep_open(browser, url: str, steps, width: int = 1440):
    page = _open_window(browser, url) if width == 1440 else _open_next(browser, url, width)
    for kind, name in steps:
        if kind == "bottom":
            page.get_by_role("button", name="Show the console", exact=True).click()
            page.locator("section.bottom .tabs [role=tab]").filter(
                has_text=re.compile(rf"^{name}")).first.click()
        else:
            section = "section.graphs" if kind == "graph" else "section.model"
            page.locator(f"{section} .tabs [role=tab]").filter(
                has_text=re.compile(rf"^{name}")).first.click()
        _frames(page, 6)
    return page


@pytest.mark.parametrize("width", [1440, 700])
def test_no_control_on_the_rebuilt_page_moves_the_layout(browser, tmp_path_factory, width):
    """Every control of the rebuilt page, pressed with a real click on a fresh
    page in each starting state, moves no place in the window (WP-2378; the
    milestone's acceptance row 1 for the swap). At 700 px the window is one
    column, the stacked layout (row 250)."""
    httpd, client = _serve(tmp_path_factory, f"sweep-{width}")
    head = lambda: client.get("/api/project")[1]["head"]  # noqa: E731
    start = head()
    url = f"http://127.0.0.1:{httpd.server_address[1]}/"
    failures, pressed, seen = [], 0, {}
    try:
        for label, steps, root in SWEEP_STATES:
            page = _sweep_open(browser, url, steps, width)
            controls = page.evaluate(SWEEP_CONTROLS, root)
            page.close()
            occurrence: dict[str, int] = {}
            for c in controls:
                nth = occurrence.get(c["sig"], 0)
                occurrence[c["sig"]] = nth + 1
                if not c["ok"] or SWEEP_SKIP.match(c["name"]) or seen.get(c["sig"], 0) >= 2:
                    continue
                seen[c["sig"]] = seen.get(c["sig"], 0) + 1
                # a tab asks for its own pane to change, so only the frame is held
                marks = NEXT_LANDMARKS if c["tab"] else SWEEP_LANDMARKS
                page = _sweep_open(browser, url, steps, width)
                try:
                    i = _sweep_find(page, root, c["sig"], nth)
                    assert i is not None, "not drawn on a fresh page"
                    target = page.locator(root).locator(SWEEP_QUERY).nth(i)
                    target.scroll_into_view_if_needed(timeout=3000)
                    _frames(page)
                    before = page.evaluate(SNAP, marks)
                    target.click(timeout=3000)
                    _frames(page, 4)
                    moved = _moved(before, page.evaluate(SNAP, marks))
                    pressed += 1
                    if moved:
                        failures.append(f"{label} › {c['name']!r}: " + "; ".join(moved[:3]))
                    if page.errors:
                        failures.append(f"{label} › {c['name']!r}: page error {page.errors[0]}")
                except Exception as exc:  # noqa: BLE001 - a control a person cannot press is a finding
                    failures.append(f"{label} › {c['name']!r}: not pressable: "
                                    + str(exc).strip().splitlines()[0][:120])
                finally:
                    page.close()
                    # a press that edits the model (a background family, a vary
                    # box) is put back, so every later state starts where this one did
                    _wait_idle(client)
                    if head() != start:
                        status, answer = client.post("/api/history/checkout", {"node_id": start})
                        assert status == 200, answer
                        # a checkout clears the result, so the fit is run again
                        status, answer = client.post("/api/run", {"kind": "stage", "stage": {
                            "name": "scale", "turn_on": ["phases.*.scale"], "max_iter": 5}})
                        assert status == 200, answer
                        _wait_idle(client)
                        start = head()
    finally:
        httpd.shutdown()
    print(f"pressed {pressed} controls in {len(SWEEP_STATES)} states at {width} px")
    assert pressed > 100, pressed
    assert not failures, "\n".join(failures)
