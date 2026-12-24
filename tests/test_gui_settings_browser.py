"""WP-2378: Settings' Density and Numbers, and a placeholder's face, in a real browser.

Yue's notes of 2026-12-17 on the review page asked for three things this file
checks where jsdom cannot see them (it has no layout and no ``::placeholder``):

- Settings' Density moves the words' size and the bars, and its default stop
  is the page as it was. Numbers turns the Parameters panel's powers of ten
  off. Both are kept with the person's settings, as the theme is.
- A placeholder is a word, so it takes the words' face even in a number box,
  whose value is set in mono.

Each control is pressed with a real click (`gui/STYLE.md` § Interaction).
Driven through playwright, which is not a dependency, so the module skips where
the package or a cached chromium is missing, as its siblings do. That includes
CI.
"""

from __future__ import annotations

import pytest

from tests.test_gui_server import Client, _project, _start, _wait_idle

playwright = pytest.importorskip("playwright")
from playwright.sync_api import sync_playwright  # noqa: E402

from tests.test_watch_browser import _chromium  # noqa: E402

pytestmark = pytest.mark.xdist_group("gui-settings")

#: What density moves, read off the page: the words' size, the top bar, the
#: status bar, and how many Parameters values carry a power of ten.
LOOK = """() => ({
  text: getComputedStyle(document.body).fontSize,
  top: document.querySelector('header.topbar').getBoundingClientRect().height,
  status: document.querySelector('footer.statusbar').getBoundingClientRect().height,
  powers: [...document.querySelectorAll('[data-path]')]
    .filter((e) => e.textContent.includes('×10')).length,
})"""


@pytest.fixture(scope="module")
def gui(tmp_path_factory):
    """A project with one fitted stage, its settings in a state dir of its own."""
    from rietx.gui import GuiSession
    from tests.test_project import _write_xye
    from tests.test_refine_synthetic import synthesize

    data = _write_xye(tmp_path_factory.mktemp("settings-data") / "synth.xye", synthesize())
    project = _project(tmp_path_factory.mktemp("settings") / "sample.rex", data)
    session = GuiSession(project, state_dir=tmp_path_factory.mktemp("settings-state"))
    httpd = _start(session)
    client = Client(httpd.server_address[1], httpd.key.value)
    status, run = client.post("/api/run", {"kind": "stage", "stage": {
        "name": "scale", "turn_on": ["phases.*.scale"], "max_iter": 5}})
    assert status == 200, run
    _wait_idle(client)
    try:
        yield httpd.link, client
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


def _open(browser, url: str):
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.errors = []
    page.on("pageerror", lambda exc: page.errors.append(str(exc)))
    page.goto(url)
    page.wait_for_selector("section.graphs .tabs button")
    page.evaluate("document.fonts.ready")
    page.wait_for_selector("[data-path]")  # the Parameters rows come with their answer
    page.wait_for_timeout(300)
    return page


def _choose(page, group: str, option: str) -> None:
    page.get_by_role("radiogroup", name=group).get_by_role("radio", name=option, exact=True).click()
    page.wait_for_timeout(100)


def test_density_and_numbers_move_the_page_and_are_kept(browser, gui):
    url, client = gui
    client.post("/api/settings", {"ui": {"density": None, "numbers": None}})
    page = _open(browser, url)
    before = page.evaluate(LOOK)
    # the default stop: the prototype's default density, with a taller status bar (WP-2387)
    assert before["text"] == "14px" and before["top"] == 36 and before["status"] == 28, before
    assert before["powers"] > 0, "the fixture's Parameters show no power of ten to turn off"

    page.get_by_role("button", name="Settings", exact=True).click()
    _choose(page, "Density", "Compact")
    compact = page.evaluate(LOOK)
    assert (compact["text"], compact["top"], compact["status"]) == ("13px", 32, 24), compact
    _choose(page, "Density", "Reading")
    reading = page.evaluate(LOOK)
    assert (reading["text"], reading["top"], reading["status"]) == ("15px", 40, 32), reading
    _choose(page, "Numbers", "Plain")
    assert page.evaluate(LOOK)["powers"] == 0
    # each choice is drawn at once and saved behind it
    kept = lambda: client.get("/api/settings")[1]["ui"]  # noqa: E731
    for _ in range(100):
        if kept() == {"density": "reading", "numbers": "plain"}:
            break
        page.wait_for_timeout(50)
    assert kept() == {"density": "reading", "numbers": "plain"}

    # a new page starts from what was chosen
    page.close()
    page = _open(browser, url)
    again = page.evaluate(LOOK)
    assert (again["text"], again["powers"]) == ("15px", 0), again
    page.get_by_role("button", name="Settings", exact=True).click()
    _choose(page, "Density", "Default")
    _choose(page, "Numbers", "Scientific when small or large")
    assert page.evaluate(LOOK) == before
    assert not page.errors, page.errors
    page.close()


#: The two panels side by side: each box, whether the frame stacked, and
#: whether the page scrolls sideways.
PANELS = """() => {
  const box = (s) => document.querySelector(s).getBoundingClientRect();
  const g = box('section.graphs'), m = box('section[aria-label="Model"]');
  return {stacked: !!document.querySelector('.app.stacked'), graphsRight: g.right,
          modelLeft: m.left, modelRight: m.right, strip: document.querySelector(
            'section.graphs .tabs')?.scrollWidth ?? 0, stripBox: g.width,
          sideways: document.documentElement.scrollWidth > document.documentElement.clientWidth};
}"""


def test_reading_density_moves_the_frames_floor_with_its_words(browser, gui):
    """Reading's larger words widen the graph strip, so the frame stacks at a
    wider window than the default's, and nothing spills past the window."""
    url, client = gui
    client.post("/api/settings", {"ui": {"density": None, "numbers": None}})
    page = _open(browser, url)
    page.get_by_role("button", name="Settings", exact=True).click()
    _choose(page, "Density", "Reading")
    page.keyboard.press("Escape")
    # Reading's floors sum to 890 px (lib/resize.ts: graphs 398, model 492)
    for width, stacks in ((894, False), (884, True)):
        page.set_viewport_size({"width": width, "height": 900})
        page.wait_for_timeout(400)
        look = page.evaluate(PANELS)
        assert look["stacked"] is stacks, (width, look)
        assert not look["sideways"], (width, look)
        assert look["strip"] <= look["stripBox"] + 1, (width, look)
        if not stacks:
            assert look["graphsRight"] <= look["modelLeft"] + 1, (width, look)
            assert look["modelRight"] <= width + 1, (width, look)
    client.post("/api/settings", {"ui": {"density": None}})
    assert not page.errors, page.errors
    page.close()


def test_a_placeholder_is_set_in_the_words_face_in_a_number_box(browser, gui):
    url, _ = gui
    page = _open(browser, url)
    page.locator("section .tabs [role=tab]", has_text="Plan").first.click()
    page.get_by_role("button", name="Stage 1 actions", exact=True).click()
    page.get_by_role("menuitem", name="Stage settings…").click()
    page.locator("form.float.settings").wait_for()
    faces = page.evaluate("""() => [...document.querySelectorAll(
        'form.float.settings input[placeholder]')].filter((e) => e.placeholder)
      .map((e) => [e.placeholder, getComputedStyle(e).fontFamily,
                   getComputedStyle(e, '::placeholder').fontFamily])""")
    assert faces, "the stage settings hold no box with a placeholder"
    for word, box, placeholder in faces:
        assert "Plex Mono" in box, f"the {word!r} box is not a number box: {box}"
        assert placeholder.startswith('"Instrument Sans"'), (word, placeholder)
    assert not page.errors, page.errors
    page.close()
