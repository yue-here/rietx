"""Refine ticked, Run plan, In stages, and what a run leaves on screen (WP-2389,
WP-2341).

Real clicks and key presses, as a person makes them
(`gui-checks-use-real-clicks`). The slot's words are logged as they change,
since the defect was a word gone before anyone could read it.
"""

from __future__ import annotations

import re
import time

import pytest

playwright = pytest.importorskip("playwright")

from tests.test_gui_inventory_browser import (  # noqa: E402
    _btn,
    _edit_a_value,
    _frames,
    _open,
    _run_answered,
    _saved,
    _serve,
    _wait_idle,
    browser,  # noqa: F401 - the shared fixture
)

pytestmark = pytest.mark.xdist_group("gui-refine")

#: as long as `named_plans.NAME_MAX` lets a name be
LONG = "Capillary, low background, long count, spinner on, beam knife out (second try)"

#: Logs what the run slot, Run plan and Refine ticked say from the next press on,
#: each change as the page makes it, with the time since the press. Not frame by
#: frame: a frame drawn late cut the measured hold short of the page's own.
WATCH = """() => {
  const on = ['footer.statusbar .run', '.actions .plan', '.actions .refine'].map(s => document.querySelector(s));
  const says = () => on.map(el => el.textContent.trim());
  const log = window.__said = []; let t0 = null, last = says().join();
  document.addEventListener('click', () => { t0 ??= performance.now(); }, {capture: true, once: true});
  new MutationObserver(() => {
    const now = says();
    if (now.join() !== last) { log.push([performance.now() - t0, ...now]); last = now.join(); }
  }).observe(document.body, {childList: true, characterData: true, subtree: true});
}"""


@pytest.fixture
def served(tmp_path_factory):
    """One phase, the default plan run once. Each test has its own, since the
    In stages box is kept with the project."""
    httpd, client = _serve(tmp_path_factory, "refine", phases=1, region=False,
                           fit={"kind": "fit"})
    try:
        yield httpd.link, client
    finally:
        httpd.shutdown()


def _slot(page) -> str:
    return page.locator("footer.statusbar .run").inner_text().strip()


def _wait_slot(page, pattern: str, timeout: int = 60_000) -> str:
    page.wait_for_function(
        "p => new RegExp(p).test(document.querySelector('footer.statusbar .run').textContent)",
        arg=pattern, timeout=timeout)
    return _slot(page)


def _plan_named(page, name: str = "Standard (profile only)") -> None:
    """Run plan names its plan once the server has listed them, after the page opens."""
    playwright.sync_api.expect(page.locator(".actions .plan .name")).to_have_text(name)


def _boxes(page) -> dict:
    """Where the bar's parts stand. Run plan's own width is its name's."""
    return {name: page.locator(sel).bounding_box() for name, sel in (
        ("edits", ".actions .go button:visible >> nth=0"), ("refine", ".actions .refine"))}


@pytest.mark.parametrize("width", [1440, 1024])
def test_a_long_plan_name_is_cut_inside_its_button_and_moves_nothing(
        browser, served, width):  # noqa: F811
    url, client = served
    page = _open(browser, url, width=width)
    try:
        button = page.locator(".actions button.plan")
        playwright.sync_api.expect(button).to_have_text(re.compile(r"^Run plan:\sStandard"))
        before = _boxes(page)
        # the plan becomes one saved under a long name, as Save as new plan does
        plan = client.get("/api/plan")[1]["plan"]
        plan["stages"] = plan["stages"][:2]
        assert client.put("/api/plan", {"plan": plan})[0] == 200
        assert client.post("/api/plans/saved", {"name": LONG, "plan": plan})[0] == 200
        page.reload()
        page.wait_for_selector(".actions .plan .name")
        page.wait_for_function("document.querySelector('.actions .plan .name').textContent"
                               ".startsWith('Capillary')")
        _frames(page)
        assert _boxes(page) == before
        name = button.locator(".name")
        assert name.evaluate("el => el.scrollWidth > el.clientWidth"), "the name is not cut"
        # the whole name on hover and for a screen reader
        assert LONG in button.get_attribute("title")
        assert "second try" in button.text_content()
        assert not page.errors, page.errors
    finally:
        page.close()


def _calls(page) -> str:
    return page.locator("section.console").inner_text()


def test_each_button_is_one_python_call(browser, served):  # noqa: F811
    """What a click refines is in its words and in the call the Console shows,
    and it never depends on what was pressed before (WP-2341)."""
    url, client = served
    # as set_vary writes them, so `p.fit()` alone is the ticked run
    rows = client.get("/api/params")[1]["parameters"]
    vary = {r["path"]: r["path"].startswith(("instrument.background.", "phases.0.cell.a"))
            or r["path"].endswith(".scale") for r in rows if r["refinable"]}
    assert client.patch("/api/params", {"vary": vary})[0] == 200
    want = {p for p, v in vary.items() if v}
    page = _open(browser, url)
    try:
        _btn(page, "Show the console").click()
        _btn(page, "Refine ticked").click()
        _wait_slot(page, "^Refined ticked: ")
        page.wait_for_function(
            "document.querySelector('section.console').textContent.includes('p.fit()')")
        nodes = client.get("/api/history")[1]["nodes"]
        assert len([n for n in nodes if n["name"] in ("final", "cell")]) >= 1

        # all at once, kept with the project over a reload
        with _saved(page):
            page.locator(".actions .stages input").click()
        page.reload()
        page.wait_for_selector(".actions .stages input")
        playwright.sync_api.expect(page.locator(".actions .stages input")).not_to_be_checked()
        assert client.get("/api/project")[1]["doc"]["ui"]["in_stages"] is False
        if not page.locator("section.console").count():
            _btn(page, "Show the console").click()
        _btn(page, "Refine ticked").click()
        _wait_slot(page, "^Refined ticked, all at once: ")
        page.wait_for_function(
            "document.querySelector('section.console').textContent.includes('p.fit(staged=False)')")
        assert client.get("/api/run/state")[1]["run"]["completed_stages"] == ["all_at_once"]
        free = {r["path"] for r in client.get("/api/params")[1]["parameters"] if r["vary"]}
        assert want <= free

        # the plan, whatever the box says: its own stages, and its own call
        # a ticked cell is in its stages, so it runs
        page.locator(".actions button.plan").click()
        _wait_slot(page, "^Ran plan")
        assert "p.fit(plan=p.doc.plan)" in _calls(page)
        assert not page.errors, page.errors
    finally:
        page.close()


def test_a_run_too_fast_to_see_is_held_and_then_answered(browser, served):  # noqa: F811
    url, client = served
    page = _open(browser, url)
    try:
        refine = page.locator("button.refine")
        for _ in range(5):  # until the model is at rest
            refine.click()
            playwright.sync_api.expect(refine).to_have_text("Refine ticked")
            if "no value changed" in _wait_slot(page, "^Refined ticked: "):
                break
        _plan_named(page)
        page.evaluate(WATCH)
        refine.click()
        playwright.sync_api.expect(refine).to_have_text("Refining…")
        playwright.sync_api.expect(refine).to_have_text("Refine ticked")
        line = _wait_slot(page, "^Refined ticked: ")
        assert re.fullmatch(r"Refined ticked: no value changed\. The fit had already converged\. "
                            r"Rwp \d+\.\d\d %, \d+\.\d\d s", line), line
        # one change at the press and one at the end, half a second apart
        log = page.evaluate("window.__said")
        plan = page.locator(".actions .plan").text_content().strip()
        assert [said for _t, *said in log] == [
            ["Refining the ticked parameters", plan, "Refining…"], [line, plan, "Refine ticked"]]
        assert log[1][0] >= 499, log  # MIN_RUN_MS, and a timer's rounding
        # it stays, over a reload too, and an edit leaves it
        page.wait_for_timeout(1500)
        assert _slot(page) == line
        page.reload()
        assert _wait_slot(page, "^Refined ticked: ") == line
        _edit_a_value(page)
        assert _slot(page) == line
        # the next run answers with what moved
        refine.click()
        moved = _wait_slot(page, "^Refined ticked: .*→")
        assert re.fullmatch(r"Refined ticked: Rwp [\d.]+ → [\d.]+ %, largest shift .* esd, "
                            r"\d+ cycles?, [\d.]+ s", moved), moved
        title = page.locator("footer.statusbar .run").get_attribute("title")
        assert "The largest shift is " in title
        # ⌘Z leaves the model that line describes
        page.mouse.click(5, 450)
        page.keyboard.press("ControlOrMeta+z")
        page.wait_for_function(
            "document.querySelector('footer.statusbar .run').textContent.trim() === ''")
        assert not page.errors, page.errors
    finally:
        page.close()


def test_a_run_whose_answer_is_late_never_shows_the_run_before(browser, served):  # noqa: F811
    """The last run was the plan's. Until the server answers, the page said that
    run's line again after half a second, and Run plan said it was running."""
    url, _client = served
    page = _open(browser, url)
    try:
        before = _wait_slot(page, "^Ran plan")
        page.route("**/api/run", lambda route: (time.sleep(1.2), route.continue_()))
        _plan_named(page)
        page.evaluate(WATCH)
        page.locator("button.refine").click()
        line = _wait_slot(page, "^Refined ticked: ")
        log = page.evaluate("window.__said")
        assert [words for _t, words, *_ in log] == ["Refining the ticked parameters", line], (before, log)
        assert {plan for _t, _words, plan, _refine in log} == {
            page.locator(".actions .plan").text_content().strip()}
        assert log[1][0] > 1200, log
        assert not page.errors, page.errors
    finally:
        page.close()


def test_the_next_run_need_not_wait_for_the_words(browser, served):  # noqa: F811
    url, client = served
    page = _open(browser, url)
    try:
        refine = page.locator("button.refine")
        with _run_answered(page):
            refine.click()
        _wait_idle(client)
        # idle and perhaps still saying Refining…: the button takes a press
        playwright.sync_api.expect(refine).to_be_enabled(timeout=400)
        assert not page.errors, page.errors
    finally:
        page.close()


def test_a_stopped_run_says_what_the_model_keeps(browser, served, monkeypatch):  # noqa: F811
    url, client = served
    from rietx.project import Project

    real = Project.fit

    def slow(self, **kw):
        while not kw["cancel"].is_set():
            time.sleep(0.02)
        return real(self, **kw)

    monkeypatch.setattr(Project, "fit", slow)
    page = _open(browser, url)
    try:
        page.locator("button.refine").click()
        _wait_slot(page, "^Refining the ticked parameters")
        # the box waits for the run, since the project keeps nothing meanwhile
        assert page.locator(".actions .stages input").is_disabled()
        _btn(page, "Stop").click()
        assert re.fullmatch(r"Stopped after [\d.]+ s\. The model is as it was before the run\.",
                            _wait_slot(page, "^Stopped"))
        assert not page.errors, page.errors
    finally:
        page.close()


def test_a_failed_run_gives_its_reason_until_the_next(browser, served, monkeypatch):  # noqa: F811
    url, _client = served
    from rietx.project import Project

    def broken(self, **kw):
        raise ValueError("no reflection in range")

    page = _open(browser, url)
    try:
        with monkeypatch.context() as patch:
            patch.setattr(Project, "fit", broken)
            page.locator("button.refine").click()
            # it fails before the run route has answered, so the frame that says
            # so reaches the page first, and the answer must not undo it
            line = _wait_slot(page, "^Refine ticked failed")
        assert re.fullmatch(r"Refine ticked failed after [\d.]+ s: no reflection in range", line), line
        assert "bad" in page.locator("footer.statusbar .run").get_attribute("class")
        page.locator("button.refine").click()
        _wait_slot(page, "^Refined ticked: ")
        assert "bad" not in page.locator("footer.statusbar .run").get_attribute("class")
        assert not page.errors, page.errors
    finally:
        page.close()


def test_a_plan_that_leaves_a_tick_out_says_so_where_the_answer_goes(browser, served):  # noqa: F811
    """The refusal takes the last run's line, whose numbers would read as this
    one's, and Refine ticked is the way out it names (WP-2341)."""
    url, client = served
    path = "phases.0.atoms.La.occ"
    assert client.patch("/api/params", {"vary": {path: True}})[0] == 200
    page = _open(browser, url)
    try:
        head = client.get("/api/project")[1]["head"]
        page.locator("button.plan").click()
        line = _wait_slot(page, "^Not refined")
        # the bar shows the ways out whole, and its tooltip the name it may cut
        slot = page.locator("footer.statusbar .run")
        assert slot.get_attribute("title") == line and line.endswith(f"untick it: {path}.")
        assert slot.evaluate("""(e, said) => { const g = document.createRange(), t = e.firstChild;
          g.setStart(t, 0); g.setEnd(t, t.data.indexOf(said) + said.length);
          return g.getBoundingClientRect().right <= e.getBoundingClientRect().right; }""", "or untick it")
        assert client.get("/api/project")[1]["head"] == head
        # a run from elsewhere is the newer answer
        assert client.post("/api/run", {"kind": "fit", "ticked": True})[0] == 200
        _wait_slot(page, "^Refined ticked: ")
        head = client.get("/api/project")[1]["head"]
        page.locator("button.refine").click()
        _wait_slot(page, "^Refined ticked: ")
        assert client.get("/api/project")[1]["head"] != head
        assert not page.errors, page.errors
    finally:
        page.close()


def test_the_filled_run_is_the_one_with_something_to_do(browser, served):  # noqa: F811
    """Run plan while nothing is ticked, Refine ticked from the first tick on, a
    pending tick among them, and nothing moves as the fill does (WP-2341)."""
    url, client = served
    rows = client.get("/api/params")[1]["parameters"]
    assert client.patch("/api/params", {"vary": {
        r["path"]: False for r in rows if r["refinable"]}})[0] == 200
    page = _open(browser, url)
    fill = """() => ['.plan', '.arrow', '.refine'].map((s) =>
      getComputedStyle(document.querySelector('.actions ' + s)).backgroundColor)"""
    try:
        box = page.locator("section.model input.vary").first
        box.wait_for()
        plan, arrow, refine = page.evaluate(fill)
        assert plan == arrow != refine
        solid, tint, before = plan, refine, _boxes(page)
        box.click()
        page.mouse.move(700, 300)
        assert page.evaluate(fill) == [tint, tint, solid]
        # the edits button shows on a narrow bar alone, so the widths hold too
        assert _boxes(page)["refine"] == before["refine"]
        box.click()
        page.mouse.move(700, 300)
        assert page.evaluate(fill) == [solid, solid, tint]
        # a plan ticks what it freed, so it moves the fill as a hand does
        page.locator(".actions .plan").click()
        page.mouse.move(700, 300)  # off the button, whose hover is a deeper tint
        page.wait_for_function("document.querySelector('.actions .plan').matches('.pale')")
        assert page.evaluate(fill) == [tint, tint, solid]
        assert not page.errors, page.errors
    finally:
        page.close()


def test_the_arrow_beside_run_plan_chooses_a_plan_and_runs_nothing(browser, served):  # noqa: F811
    """A plan is chosen where it is run, from any tab (the maintainer,
    2026-12-22), and a slip in the list starts no refinement."""
    url, client = served
    page = _open(browser, url, width=1100)
    before = client.get("/api/history")[1]
    _plan_named(page)
    arrow = _btn(page.locator(".actions"), "Choose a plan")
    arrow.click()
    menu = page.get_by_role("menu", name="Plan", exact=True)
    menu.wait_for()
    box, bar = menu.bounding_box(), page.locator(".actions .plan").bounding_box()
    assert box["y"] >= 0 and box["y"] + box["height"] <= bar["y"], (box, bar)
    assert menu.get_by_role("menuitemradio", checked=True).all_inner_texts() == ["Standard (profile only)"]
    arrow.click()  # a second press closes it
    menu.wait_for(state="detached")
    arrow.click()
    menu.get_by_role("menuitemradio", name="Standard + structure", exact=True).click()
    _plan_named(page, "Standard + structure")
    assert client.get("/api/plan")[1]["preset"] == "mccusker_structural"
    assert client.get("/api/history")[1] == before, "choosing a plan ran something"
    assert page.get_by_role("tab", name="Parameters").get_attribute("aria-selected") == "true"
    # one undo step, which comes back as a pending edit, as the Plan tab's pick does
    page.keyboard.press("ControlOrMeta+z")
    page.wait_for_function("document.querySelector('.actions .edits').textContent.trim() === '1 edit'")
    # a plan this project cannot use: the Plan tab comes forward with the reason
    arrow.click()
    menu.get_by_role("menuitemradio", name="Series: refine each specimen", exact=True).click(force=True)
    page.locator("section[aria-label=plan] p.bad", has_text="Stage two patterns").wait_for()
    page.get_by_role("tab", name="Parameters").click()
    arrow.click()
    menu.get_by_role("menuitem", name="Edit this plan…").click()
    page.locator("section[aria-label=plan] .stages").wait_for()
    assert not page.errors, page.errors
    page.close()


#: The real bar laid out at every fourth width from the model's floor: a row
#: that breaks, a part past the edge, two parts that overlap, or Run plan's two
#: halves apart
ROWS = """(floor) => { const a = document.querySelector('.actions'), out = [];
  a.style.boxSizing = 'border-box'; a.style.position = 'fixed'; a.style.left = a.style.top = '0';
  const box = e => e.getBoundingClientRect();
  for (let w = floor; w <= 1300; w += 4) {
    a.style.width = w + 'px';
    const seen = [...a.querySelectorAll('button, .stages, .stat, .judge')].filter(e => box(e).width > 0);
    const past = Math.max(...seen.map(e => box(e).right)) > w - 11.4;
    const rows = new Set(seen.filter(e => e.tagName === 'BUTTON').map(e => Math.round(box(e).top))).size;
    const over = box(a.querySelector('.arrow')).right > box(a.querySelector('.go')).left;
    const cut = box(a.querySelector('.verb')).right > box(a.querySelector('.plan')).right - 8;
    const apart = box(a.querySelector('.arrow')).left - box(a.querySelector('.plan')).right > 0.1;
    if (past || rows > 1 || over || cut || apart) out.push([w, past, rows, over, cut, apart]);
  }
  a.removeAttribute('style'); return out; }"""


@pytest.mark.parametrize("density", ["reading", "default", "compact"])
def test_the_action_bar_is_one_row_at_every_width(browser, served, density):  # noqa: F811
    from tests.test_gui_layout_browser import _floors_by_density

    url, client = served
    status, out = client.post("/api/settings", {"ui": {"density": density}})
    assert status == 200, out
    page = _open(browser, url, width=1500)
    assert page.evaluate("document.documentElement.dataset.density") == density
    # the panel's border takes one pixel of its floor
    floor = _floors_by_density()[density]["model"] - 1
    assert page.evaluate(ROWS, floor) == []
    _btn(page, "Hide the graphs").click()
    page.locator(".actions .stat").first.wait_for()
    assert page.evaluate(ROWS, floor) == []
    page.close()


def test_a_narrow_bar_folds_revert_and_apply_into_one_menu(browser, served):  # noqa: F811
    url, _client = served
    page = _open(browser, url, width=1000)
    bar = page.locator(".actions")
    fold = bar.locator("button.edits")
    assert fold.inner_text().strip() == "No edits" and fold.is_disabled()
    assert not _btn(bar, "Apply").count() and not _btn(bar, "Revert").count()
    where = fold.bounding_box()
    _edit_a_value(page)
    page.wait_for_function("document.querySelector('.actions .edits').textContent.trim() === '1 edit'")
    assert fold.bounding_box() == where, "the first edit moved the button"
    fold.click()
    page.get_by_role("menuitem", name="Revert", exact=True).click()
    page.wait_for_function("document.querySelector('.actions .edits').textContent.trim() === 'No edits'")
    _edit_a_value(page)
    fold.click()
    page.get_by_role("menuitem", name="Apply", exact=True).click()
    page.wait_for_function("document.querySelector('.actions .edits').textContent.trim() === 'No edits'")
    assert not page.errors, page.errors
    page.close()
