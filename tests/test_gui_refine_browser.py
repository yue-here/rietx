"""The Refine choice, the plan block that follows it, and what a run leaves on
screen (WP-2389).

Real clicks and key presses, as a person makes them
(`gui-checks-use-real-clicks`). The slot's words are logged frame by frame,
since the defect was a word gone before anyone could read it.
"""

from __future__ import annotations

import re
import time

import pytest

playwright = pytest.importorskip("playwright")

from rietx.gui.textdoc import TICKED_WORD  # noqa: E402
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
    Refine choice is kept with the project."""
    httpd, client = _serve(tmp_path_factory, "refine", phases=1, region=False,
                           fit={"kind": "fit"})
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}/", client
    finally:
        httpd.shutdown()


def _choice(page, name: str):
    return page.get_by_role("group", name="Refine").get_by_role(
        "button", name=re.compile(rf"^{name}"))


def _slot(page) -> str:
    return page.locator("footer.statusbar .run").inner_text().strip()


def _wait_slot(page, pattern: str, timeout: int = 60_000) -> str:
    page.wait_for_function(
        "p => new RegExp(p).test(document.querySelector('footer.statusbar .run').textContent)",
        arg=pattern, timeout=timeout)
    return _slot(page)


def _pressed(page, name: str) -> None:
    playwright.sync_api.expect(_choice(page, name)).to_have_attribute("aria-pressed", "true")


def _text(page) -> str:
    return "\n".join(page.locator(".cm-line").all_inner_texts())


def _text_tab(page) -> None:
    page.get_by_role("tab", name="Text", exact=True).click()
    page.wait_for_selector(".cm-line")


def _boxes(page) -> dict:
    """Where the bar's fixed parts stand."""
    return {name: page.locator(sel).bounding_box() for name, sel in (
        ("first", ".actions .segmented button:first-child"),
        ("revert", ".actions .go button:first-of-type"), ("refine", ".actions .refine"))}


@pytest.mark.parametrize("width", [1440, 1024])
def test_a_long_plan_name_is_cut_inside_its_brackets_and_moves_nothing(
        browser, served, width):  # noqa: F811
    url, client = served
    page = _open(browser, url, width=width)
    try:
        staged = _choice(page, "Staged")
        playwright.sync_api.expect(staged).to_have_text("Staged (Standard, profile only)")
        before = _boxes(page)
        # the plan becomes one saved under a long name, as Save as new plan does
        plan = client.get("/api/plan")[1]["plan"]
        plan["stages"] = plan["stages"][:2]
        assert client.put("/api/plan", {"plan": plan})[0] == 200
        assert client.post("/api/plans/saved", {"name": LONG, "plan": plan})[0] == 200
        page.reload()
        page.wait_for_selector(".actions .staged .name")
        page.wait_for_function("document.querySelector('.actions .staged .name').textContent"
                               ".startsWith('Capillary')")
        _frames(page)
        assert _boxes(page) == before
        name = staged.locator(".name")
        assert name.evaluate("el => el.scrollWidth > el.clientWidth"), "the name is not cut"
        # the closing bracket is drawn whole, inside the button
        bracket = staged.locator("span").last
        assert bracket.inner_text() == ")"
        b, s = bracket.bounding_box(), staged.bounding_box()
        assert b["width"] > 0 and b["x"] + b["width"] <= s["x"] + s["width"]
        # the whole name on hover and for a screen reader
        assert LONG in staged.get_attribute("title")
        assert "second try" in staged.text_content()
        assert not page.errors, page.errors
    finally:
        page.close()


def test_the_choice_and_the_text_never_disagree(browser, served):  # noqa: F811
    url, client = served
    page = _open(browser, url)
    try:
        _text_tab(page)
        assert "plan none" not in _text(page)
        _choice(page, TICKED_WORD).click()
        page.locator(".cm-line", has_text="plan none").wait_for()
        assert "# plan mccusker_default" in _text(page)
        assert client.get("/api/project")[1]["doc"]["ui"]["refine"] == "ticked"

        # the choice is kept with the project
        page.reload()
        page.wait_for_selector(".actions .segmented")
        _pressed(page, TICKED_WORD)
        _text_tab(page)

        # the text alone: the plan's lines uncommented with the editor's own key
        page.locator(".cm-line", has_text="# plan mccusker_default").click()
        page.keyboard.press("Home")
        n = sum(line.startswith("# ") for line in _text(page).splitlines()) - 2
        for _ in range(n):
            page.keyboard.press("Shift+ArrowDown")
        page.keyboard.press("Shift+End")
        page.keyboard.press("ControlOrMeta+/")
        _pressed(page, "Staged")
        assert "will not survive" not in page.locator("section.model").inner_text()
        # a typed choice pressed back is taken out of the text
        _choice(page, TICKED_WORD).click()
        page.locator(".cm-line", has_text="# plan mccusker_default").wait_for()
        _pressed(page, TICKED_WORD)
        playwright.sync_api.expect(page.locator(".actions .pending")).to_have_text("")

        # typed and applied: the project's choice moves
        page.locator(".cm-line", has_text=re.compile("^plan none")).click()
        page.keyboard.press("End")
        page.keyboard.press("Shift+Home")
        page.keyboard.type("plan mccusker_default")
        _pressed(page, "Staged")
        _btn(page.locator(".actions"), "Apply").click()
        playwright.sync_api.expect(page.locator(".actions .pending")).to_have_text("")
        _pressed(page, "Staged")
        assert client.get("/api/project")[1]["doc"]["ui"]["refine"] == "staged"
        assert not page.errors, page.errors
    finally:
        page.close()


def test_refine_runs_the_choice_the_text_was_just_given(browser, served):  # noqa: F811
    """⌘Enter before the typed text was checked still runs what it says."""
    url, client = served
    page = _open(browser, url)
    try:
        _text_tab(page)
        page.locator(".cm-line", has_text=re.compile("^plan mccusker_default")).click()
        page.keyboard.press("End")
        page.keyboard.press("Shift+Home")
        page.keyboard.type("plan none")
        page.locator("button.refine").click()
        _wait_slot(page, "^Refined together: ")
        _pressed(page, TICKED_WORD)
        assert client.get("/api/run/state")[1]["run"]["name"] == "cycle"
        assert not page.errors, page.errors
    finally:
        page.close()


def test_a_run_too_fast_to_see_is_held_and_then_answered(browser, served):  # noqa: F811
    url, client = served
    page = _open(browser, url)
    try:
        _choice(page, TICKED_WORD).click()
        refine = page.locator("button.refine")
        for _ in range(5):  # until the model is at rest
            refine.click()
            playwright.sync_api.expect(refine).to_have_text("Refine")
            if "no value changed" in _wait_slot(page, "^Refined together: "):
                break
        page.evaluate(WATCH)
        refine.click()
        playwright.sync_api.expect(refine).to_have_text("Refining…")
        playwright.sync_api.expect(refine).to_have_text("Refine")
        line = _wait_slot(page, "^Refined together: ")
        assert re.fullmatch(r"Refined together: no value changed\. The fit had already converged\. "
                            r"Rwp \d+\.\d\d %, \d+\.\d\d s", line), line
        log = page.evaluate("window.__slot")
        running = next(t for t, words in log if words == "Refining the ticked parameters")
        ended = next(t for t, words in log if t > running)
        assert ended - running >= 480, log  # 500 ms less a frame
        # it stays, over a reload too, and an edit leaves it
        page.wait_for_timeout(1500)
        assert _slot(page) == line
        page.reload()
        assert _wait_slot(page, "^Refined together: ") == line
        _edit_a_value(page)
        assert _slot(page) == line
        # the next run answers with what moved
        refine.click()
        moved = _wait_slot(page, "^Refined together: .*→")
        assert re.fullmatch(r"Refined together: Rwp [\d.]+ → [\d.]+ %, largest shift .* esd, "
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
        _choice(page, TICKED_WORD).click()
        page.locator("button.refine").click()
        _wait_slot(page, "^Refining the ticked parameters")
        # a choice made while it runs is kept with the project once it ends
        _choice(page, "Staged").click()
        _btn(page, "Stop").click()
        assert re.fullmatch(r"Stopped after [\d.]+ s\. The model is as it was before the run\.",
                            _wait_slot(page, "^Stopped"))
        _pressed(page, "Staged")
        end = time.monotonic() + 10
        while time.monotonic() < end:
            if client.get("/api/project")[1]["doc"]["ui"].get("refine") == "staged":
                break
            time.sleep(0.1)
        assert client.get("/api/project")[1]["doc"]["ui"]["refine"] == "staged"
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
            _choice(page, TICKED_WORD).click()
            page.locator("button.refine").click()
            # it fails before the run route has answered, so the frame that says
            # so reaches the page first, and the answer must not undo it
            line = _wait_slot(page, "^Refining together failed")
        assert re.fullmatch(r"Refining together failed after [\d.]+ s: no reflection in range", line), line
        assert "bad" in page.locator("footer.statusbar .run").get_attribute("class")
        page.locator("button.refine").click()
        _wait_slot(page, "^Refined together: ")
        assert "bad" not in page.locator("footer.statusbar .run").get_attribute("class")
        assert not page.errors, page.errors
    finally:
        page.close()


def test_a_plan_that_leaves_a_tick_out_says_so_where_the_answer_goes(browser, served):  # noqa: F811
    """The refusal takes the last run's line, whose numbers would read as this
    one's, and Together is the way out it names (WP-2341)."""
    url, client = served
    path = "phases.0.atoms.0.occ"
    assert client.patch("/api/params", {"vary": {path: True}})[0] == 200
    page = _open(browser, url)
    try:
        head = client.get("/api/project")[1]["head"]
        page.locator("button.refine").click()
        line = _wait_slot(page, "^Not refined")
        assert path in line and "Choose Together" in line
        assert client.get("/api/project")[1]["head"] == head
        # a run from elsewhere is the newer answer
        assert client.post("/api/run", {"kind": "fit", "ticked": True})[0] == 200
        _wait_slot(page, "^Refined together: ")
        head = client.get("/api/project")[1]["head"]
        _choice(page, TICKED_WORD).click()
        page.locator("button.refine").click()
        _wait_slot(page, "^Refined together: ")
        assert client.get("/api/project")[1]["head"] != head
        assert not page.errors, page.errors
    finally:
        page.close()
