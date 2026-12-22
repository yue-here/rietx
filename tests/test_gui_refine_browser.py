"""Refine ticked, Run plan, In stages, and what a run leaves on screen (WP-2389,
WP-2341).

Real clicks and key presses, as a person makes them
(`gui-checks-use-real-clicks`). The slot's words are logged frame by frame,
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
    _serve,
    _wait_idle,
    browser,  # noqa: F401 - the shared fixture
)

pytestmark = pytest.mark.xdist_group("gui-refine")

#: as long as `named_plans.NAME_MAX` lets a name be
LONG = "Capillary, low background, long count, spinner on, beam knife out (second try)"

#: logs each change of the run slot, with the time since the last press
WATCH = """() => {
  const el = document.querySelector('footer.statusbar .run');
  const t0 = performance.now(); const log = window.__slot = []; let last = null;
  const id = window.__slotId = (window.__slotId ?? 0) + 1;
  const look = () => {
    if (window.__slotId !== id) return;
    const t = el.textContent.trim();
    if (t !== last) { log.push([performance.now() - t0, t]); last = t; }
    requestAnimationFrame(look);
  };
  look();
}"""


@pytest.fixture
def served(tmp_path_factory):
    """One phase, the default plan run once. Each test has its own, since the
    In stages box is kept with the project."""
    httpd, client = _serve(tmp_path_factory, "refine", phases=1, region=False,
                           fit={"kind": "fit"})
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}/", client
    finally:
        httpd.shutdown()


def _slot(page) -> str:
    return page.locator("footer.statusbar .run").inner_text().strip()


def _wait_slot(page, pattern: str, timeout: int = 60_000) -> str:
    page.wait_for_function(
        "p => new RegExp(p).test(document.querySelector('footer.statusbar .run').textContent)",
        arg=pattern, timeout=timeout)
    return _slot(page)


def _boxes(page) -> dict:
    """Where the bar's parts stand. Run plan's own width is its name's."""
    return {name: page.locator(sel).bounding_box() for name, sel in (
        ("revert", ".actions .go button:first-of-type"), ("refine", ".actions .refine"))}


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
        page.evaluate(WATCH)
        refine.click()
        playwright.sync_api.expect(refine).to_have_text("Refining…")
        playwright.sync_api.expect(refine).to_have_text("Refine ticked")
        line = _wait_slot(page, "^Refined ticked: ")
        assert re.fullmatch(r"Refined ticked: no value changed\. The fit had already converged\. "
                            r"Rwp \d+\.\d\d %, \d+\.\d\d s", line), line
        log = page.evaluate("window.__slot")
        running = next(t for t, words in log if words == "Refining the ticked parameters")
        ended = next(t for t, words in log if t > running)
        assert ended - running >= 480, log  # 500 ms less a frame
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
    path = "phases.0.atoms.0.occ"
    assert client.patch("/api/params", {"vary": {path: True}})[0] == 200
    page = _open(browser, url)
    try:
        head = client.get("/api/project")[1]["head"]
        page.locator("button.plan").click()
        line = _wait_slot(page, "^Not refined")
        assert path in line and "Press Refine ticked" in line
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
