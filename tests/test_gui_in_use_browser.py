"""WP-2397: two windows on one project, each its own server process, by real clicks.

The second window asks before it opens, the first one says when it has lost the
project, and neither loses a step. Skips where playwright or a cached chromium
is missing, which includes CI.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
from pathlib import Path

import pytest

from tests.test_gui_server import _project
from tests.test_one_writer import Other, Window, ids
from tests.test_project import _write_xye
from tests.test_refine_synthetic import synthesize

playwright = pytest.importorskip("playwright")
from playwright.sync_api import expect, sync_playwright  # noqa: E402

from tests.test_watch_browser import _chromium  # noqa: E402

expect.set_options(timeout=15_000)
SIZES = [(1280, 800), (1440, 900)]
#: Whether this computer can tell a program that has a project from one that is gone:
#: by a lock, which Windows has no POSIX call for, so there the window says it cannot
#: tell and always offers Take over (WP-2397 § The design, its Windows row).
SURE = importlib.util.find_spec("fcntl") is not None
CANNOT_TELL = "This computer cannot tell whether it is still open there."


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        try:
            handle = p.chromium.launch(executable_path=_chromium() or None)
        except Exception as exc:  # a missing binary, the CI case
            pytest.skip(f"no chromium to drive: {exc}")
        yield handle
        handle.close()


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    root = tmp_path_factory.mktemp("in-use")
    return _project(root / "made.rex", _write_xye(root / "synth.xye", synthesize())).path


@pytest.fixture
def rex(made, tmp_path):
    shutil.copytree(made, tmp_path / "LaB6.rex")
    return tmp_path / "LaB6.rex"


@pytest.fixture
def start(browser, rex, tmp_path):
    """``start(size)`` is a window on the project and the page showing it.

    The pages are tabs of one browser, as a person's are, so each window's key
    is known in every tab (WP-2403).
    """
    running, pages = [], []
    person = browser.new_context()

    def go(size=SIZES[0]):
        running.append(Window(rex, tmp_path / "state"))
        page = person.new_page()
        page.set_viewport_size({"width": size[0], "height": size[1]})
        page.errors = []
        page.on("pageerror", lambda e: page.errors.append(str(e)))
        page.goto(running[-1].link)
        pages.append(page)
        return running[-1], page

    yield go
    errors = [e for page in pages for e in page.errors]
    person.close()
    for w in running:
        w.p.kill()
        w.p.wait()
        w.p.stdout.close()
    assert errors == []


def button(page, name):
    return page.get_by_role("button", name=name, exact=True)


def one_row(dialog):
    tops = {round(x.bounding_box()["y"]) for x in dialog.get_by_role("button").all()}
    assert len(tops) == 1


@pytest.mark.parametrize("size", SIZES)
def test_take_over_and_take_back(start, rex, size):
    first, a = start(size)
    a.locator("section.graphs").wait_for()
    second, b = start(size)
    asked = b.get_by_role("dialog")
    expect(asked).to_contain_text("LaB6 is open in another window" if SURE else "LaB6 is in use")
    expect(asked.get_by_text(CANNOT_TELL)).to_have_count(0 if SURE else 1)
    one_row(asked)                                 # and the safe button has the keyboard
    expect(button(b, "Go to that window")).to_be_focused()

    b.keyboard.press("Escape")                     # nothing chosen, nothing opened
    expect(asked).to_have_count(0)
    row = b.locator('.start li[data-key^="r:"]').first
    expect(row).to_contain_text("In use")
    row.locator("button.row").click()
    button(b, "Take over").click()
    b.locator("section.graphs").wait_for()

    lost = a.get_by_role("dialog")
    expect(lost).to_contain_text("Another window took over LaB6")
    one_row(lost)
    a.keyboard.press("Escape")
    expect(a.locator("section.graphs")).to_be_visible()      # its fit is still there to read
    button(a, "Refine ticked").click()                     # refused, and said where it was asked
    expect(lost).to_contain_text("Another window took over LaB6")
    a.keyboard.press("Escape")
    expect(lost).to_have_count(0)
    assert first.set(0.5)["code"] == "PROJECT_IN_USE"
    assert second.set(0.01)["head"] == "n0001"

    button(a, "Not saving").click()
    button(a, "Take over").click()
    expect(lost).to_have_count(0)
    expect(button(a, "Not saving")).to_have_count(0)
    expect(b.get_by_role("dialog")).to_contain_text("Another window took over LaB6")
    assert first.set(0.02)["head"] == "n0002"
    button(b, "Close project").click()
    b.locator(".start").wait_for()
    assert ids(rex) == ["n0000", "n0001", "n0002"]


def test_a_project_lost_again_before_take_over_answers_is_said(start, rex):
    """The answer came late and closed the newer question, so the window said
    "Not saving" and nothing else."""
    first, a = start()
    a.locator("section.graphs").wait_for()
    second, _ = start()
    take = {"path": str(rex), "take_over": True}
    second("POST", "api/project/open", take)
    lost = a.get_by_role("dialog")
    expect(lost).to_contain_text("Another window took over LaB6")
    a.evaluate("""() => {
      const real = window.fetch, held = new Promise((go) => { window.letGo = go; });
      window.fetch = async (url, how) => {
        const answer = await real(url, how);
        if (String(url).endsWith("/api/project/open")) { window.answered = true; await held; }
        return answer;
      };
    }""")
    button(a, "Take over").click()
    a.wait_for_function("window.answered")
    expect(lost).to_have_count(0)                  # the stream has said it is ours
    second("POST", "api/project/open", take)
    expect(lost).to_contain_text("Another window took over LaB6")
    a.evaluate("window.letGo()")
    a.wait_for_timeout(1000)                       # time for the late answer to act
    expect(lost).to_contain_text("Another window took over LaB6", timeout=1000)
    button(a, "Take over").click()
    expect(lost).to_have_count(0)
    expect(button(a, "Not saving")).to_have_count(0)
    assert first.set(0.01)["head"] == "n0001"


def test_a_working_copy_leaves_the_project_to_its_window(start, rex):
    first, a = start()
    a.locator("section.graphs").wait_for()
    second, b = start()
    button(b, "Open a working copy").click()
    b.locator("section.graphs").wait_for()
    assert second.set(0.5)["head"] == "n0001"
    assert first.set(0.01)["head"] == "n0001"
    assert ids(rex) == ["n0000", "n0001"]
    expect(button(a, "Not saving")).to_have_count(0)


def test_go_to_that_window(start):
    first, a = start()
    a.locator("section.graphs").wait_for()
    _, b = start()
    button(b, "Go to that window").click()
    b.locator("section.graphs").wait_for()
    assert b.url == first.url


def test_a_script_that_wrote_unseen_is_said_and_opened_again(start, rex):
    """What an older rietx or a synced folder does: the log grew, with no claim."""
    live, page = start()
    page.locator("section.graphs").wait_for()
    log = Path(rex) / "history.jsonl"
    last = json.loads(log.read_text(encoding="utf-8").splitlines()[-1])
    last["node"].update(id="n0001", parents=["n0000"])
    with log.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(last) + "\n")
    expect(page.get_by_role("dialog")).to_contain_text("LaB6 was changed outside this window")
    button(page, "Open again").click()
    expect(button(page, "Not saving")).to_have_count(0)
    assert live.set(0.02)["head"] == "n0002"


def test_a_fit_in_a_script_offers_a_take_over_only_where_it_may_be_gone(start, rex):
    script = Other(rex)
    try:
        assert script("c = _writer.hold(path, program='ramp.py')") == "ok"
        _, page = start()
        asked = page.get_by_role("dialog")
        expect(asked).to_contain_text("A script is refining LaB6" if SURE else "LaB6 is in use")
        expect(asked.get_by_text(CANNOT_TELL)).to_have_count(0 if SURE else 1)
        expect(button(page, "Take over")).to_have_count(0 if SURE else 1)
        button(page, "Cancel").click()
    finally:
        script.kill()
        script.p.stdin.close()
        script.p.stdout.close()
    page.locator('.start li[data-key^="r:"] button.row').first.click()
    page.locator("section.graphs").wait_for()
