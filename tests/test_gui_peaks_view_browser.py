"""The Peaks graph says how its windows were chosen (WP-2436).

Yue, 2026-12-29: the graph "shows 6 peaks chosen by the software and does not
say how". Real clicks on a mixture whose corundum is 1.15 % by weight, so the
strongest peak in each sixth of the pattern leaves a phase out.

The second half pins, chooses and removes windows as a person does, on a copy of
the fitted project of its own, since a pin is kept in the project.
"""

from __future__ import annotations

import json
import os
import re
import shutil

import pytest

import rietx as rx
from rietx.gui import GuiSession
from rietx.gui.watching import WatchSession
from rietx.viz import compare
from tests.test_gui_server import Client, _start, _wait_idle

playwright = pytest.importorskip("playwright")

from tests.test_gui_inventory_browser import (  # noqa: E402
    _btn,
    _edit_a_value,
    _frames,
    _graph,
    _item,
    _open,
    browser,  # noqa: F401 - the shared fixture
)

pytestmark = pytest.mark.xdist_group("gui-peaks-view")

PHASES = {"corundum", "zincite", "fluorite"}


@pytest.fixture(scope="module")
def mixture(tmp_path_factory):
    """Corundum, zincite and fluorite, fitted, and the same project before its fit."""
    root = tmp_path_factory.mktemp("mixture")
    setup = compare.STANDARD_BY_KEY["corundum"].build(compare.default_data_dir())
    pattern = compare.default_data_dir() / "qarr" / "cpd-1a.prn"
    data = rx.read_pattern(pattern)
    structure = rx.Structure(phases=[compare.corundum_phase(), compare.zincite_phase(), compare.fluorite_phase()])
    compare._seed_scales(structure, setup.instrument, data)
    links, servers = {}, []
    for name in ("unfitted", "fitted"):
        project = rx.Project.create(root / f"{name}.rex", pattern=pattern, structure=structure,
                                    instrument=setup.instrument)
        if name == "fitted":
            project.fit(plan=compare.qpa_plan())
        session = GuiSession(project, state_dir=root / f"state-{name}")
        servers.append(_start(session))
        links[name] = servers[-1].link
    links["root"] = root / "fitted.rex"
    yield links
    for httpd in servers:
        httpd.shutdown()


def _captions(page) -> list[str]:
    _frames(page)
    return [" ".join(t.split()) for t in page.locator(".peaksgraph figcaption").all_inner_texts()]


def _choose(page, label: str) -> None:
    page.locator(".peaksgraph .how button.mbtn").click()
    _item(page, label).click()
    page.locator(f'.peaksgraph .how button.mbtn[aria-label="Show: {label}"]').wait_for()


def test_each_choice_shows_its_peaks_and_says_how(browser, mixture):  # noqa: F811
    page = _open(browser, mixture["fitted"], width=1400)
    _graph(page, "Peaks")
    page.wait_for_selector(".peaksgraph figure")
    said = page.locator(".peaksgraph .how .said")
    across = _captions(page)
    assert len(across) == 6
    assert {p for p in PHASES if any(p in c for c in across)} == PHASES, across
    # fluorite's two tallest peaks are the pattern's, and its two lowest gave way
    assert [re.search(r"(\d+)\.\d+°", c)[1] for c in across if "fluorite" in c][:2] == ["28", "47"], across
    assert said.inner_text() == \
        "The strongest peak in each sixth of the pattern. 2 peaks gave way to show every phase."
    if os.environ.get("RIETX_SHOTS"):
        page.screenshot(path=os.path.join(os.environ["RIETX_SHOTS"], "peaks-across.png"))

    page.locator(".peaksgraph .how button.mbtn").click()
    rows = page.locator("[role=menu] [role=menuitemradio]")
    assert [t.strip() for t in rows.all_inner_texts()] == \
        ["Peaks across the pattern", "Worst fitted peaks", "Strongest peaks"]
    assert [r.get_attribute("aria-checked") for r in rows.all()] == ["true", "false", "false"]
    page.keyboard.press("Escape")

    _choose(page, "Worst fitted peaks")
    assert said.inner_text() == "The peaks that add most to χ²."
    worst = _captions(page)
    assert worst != across

    _choose(page, "Strongest peaks")
    assert said.inner_text() == "The tallest peaks in the fit."
    strongest = _captions(page)
    assert strongest not in (across, worst)
    assert "fluorite" in strongest[0]

    # an arrow moves one window and pins it, and the choice made again brings
    # back what it moved once it is unpinned
    _btn(page.locator(".peaksgraph figure").first, "Next peak").click()
    stepped = _captions(page)
    assert stepped[0] != strongest[0] and stepped[1:] == strongest[1:]
    page.locator(".peaksgraph .how button.letgo").click()
    _choose(page, "Strongest peaks")
    assert _captions(page) == strongest
    page.wait_for_timeout(500)  # the project keeps no pin for the next test

    # the grid shows whole windows, or scrolls to them
    page.locator(".peaksgraph figure").last.scroll_into_view_if_needed()
    assert not page.errors, page.errors
    page.close()


@pytest.mark.parametrize("width", [1200, 1400])
def test_a_choice_moves_no_window(browser, mixture, width):  # noqa: F811
    """gui/STYLE.md principle 4: the line that says how wraps at these widths."""
    page = _open(browser, mixture["fitted"], width=width)
    _graph(page, "Peaks")
    page.wait_for_selector(".peaksgraph figure")
    places = []
    for label in ("Peaks across the pattern", "Worst fitted peaks", "Strongest peaks"):
        _choose(page, label)
        _frames(page)
        places.append([page.locator(f".peaksgraph {q}").bounding_box() for q in (".how .said", ".overview", ".wins")])
    assert places[0] == places[1] == places[2]
    assert not page.errors, page.errors
    page.close()


def test_worst_fitted_waits_for_a_fit(browser, mixture):  # noqa: F811
    page = _open(browser, mixture["unfitted"], width=1400)
    _graph(page, "Peaks")
    page.locator(".peaksgraph .empty", has_text="No fitted peaks").wait_for()
    page.locator(".peaksgraph .how button.mbtn").click()
    row = _item(page, "Worst fitted peaks")
    assert row.get_attribute("aria-disabled") == "true"
    assert row.get_attribute("title") == "Run a fit first, since this ranks by χ²"
    # playwright refuses a greyed row, and a person's mouse does not
    box = row.bounding_box()
    page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.locator(".peaksgraph .how [role=status]", has_text=re.compile("Run a fit first")).wait_for()
    assert "Peaks across the pattern" in page.locator(".peaksgraph .how button.mbtn").inner_text()
    assert not page.errors, page.errors
    page.close()


# ----------------------------------------------------------------------
# pinning, choosing and removing windows
# ----------------------------------------------------------------------
class Own:
    """A copy of the fitted mixture, served, that a test may write to."""

    def __init__(self, source, root) -> None:
        self.root = root / "own.rex"
        shutil.copytree(source, self.root, ignore=shutil.ignore_patterns("live"))
        self.state = root / "state"
        self.httpd = None
        self.serve()

    def serve(self) -> None:
        self.session = GuiSession(rx.Project.open(self.root), state_dir=self.state)
        head = self.session.project_doc()["head"]
        self.session.history_checkout({"node_id": head})  # draws the fit again
        self.httpd = _start(self.session)
        self.client = Client(self.httpd.server_address[1], self.httpd.key.value)

    def close(self) -> None:
        self.session.close()
        self.httpd.shutdown()

    @property
    def link(self) -> str:
        return self.httpd.link

    @property
    def head(self) -> str:
        return self.client.get("/api/project")[1]["head"]

    def pins(self) -> list | None:
        """The pins in the project's own file."""
        kept = json.loads((self.root / "project.json").read_text(encoding="utf-8"))["ui"].get("peak_pins")
        return kept and kept["pins"]

    def fit(self, change=None) -> None:
        """A fit from the script's side, after ``change`` on the structure."""
        if change:
            structure = self.client.get("/api/structure")[1]["structure"]
            structure["phases"] = change(structure["phases"])
            assert self.client.patch("/api/structure", {"structure": structure})[0] == 200
        status, answer = self.client.post("/api/run", {"kind": "fit"})
        assert status == 200, answer
        _wait_idle(self.client)


@pytest.fixture
def own(mixture, tmp_path):
    gui = Own(mixture["root"], tmp_path)
    yield gui
    gui.close()


def _peaks(browser, link: str, width: int = 1400):  # noqa: F811
    page = _open(browser, link, width=width)
    _graph(page, "Peaks")
    page.wait_for_selector(".peaksgraph figure")
    _frames(page)
    return page


def _windows(page) -> list[str]:
    """Each window's 2θ and what it says stands there, a pinned one with a star."""
    _frames(page)
    out = []
    for f in page.locator(".peaksgraph figure").all():
        star = "*" if f.locator("button.pin").get_attribute("aria-pressed") == "true" else ""
        out.append(f"{star}{f.locator('.at').inner_text()} {f.locator('.sub').inner_text().strip()}")
    return out


def _angles(page) -> list[str]:
    return [w.split("°")[0] for w in _windows(page)]


def _strip(page, two_theta: float) -> None:
    """A click on the overview, whose ends are the pattern's."""
    box = page.locator(".peaksgraph .overview").bounding_box()
    page.mouse.click(box["x"] + box["width"] * (two_theta - 5.0) / 145.0, box["y"] + 18)
    page.mouse.move(5, 5)
    _frames(page)


def _window(page, two_theta: str):
    return page.locator(".peaksgraph figure").filter(has=page.get_by_text(f"{two_theta}°", exact=True))


def _pin(page, two_theta: str) -> None:
    _btn(page, f"Pin {two_theta}°").click()


def _remove(page, two_theta: str) -> None:
    _window(page, two_theta).hover()
    _btn(page, f"Remove {two_theta}°").click()


def _toast(page):
    return page.locator(".peaksgraph .toast")


def _shot(page, name: str) -> None:
    if os.environ.get("RIETX_SHOTS"):
        page.wait_for_timeout(300)
        page.screenshot(path=os.path.join(os.environ["RIETX_SHOTS"], f"{name}.png"))


def _finish(page) -> None:
    assert not page.errors, page.errors
    page.close()


@pytest.mark.parametrize("width", [1000, 1400])
def test_pins_hold_through_show_and_a_removed_window_comes_back(browser, own, width):  # noqa: F811
    page = _peaks(browser, own.link, width)
    unpin = page.locator(".peaksgraph .how button.letgo")
    assert not unpin.is_visible()
    opened = _angles(page)
    assert opened == ["28.28", "35.16", "36.27", "47.02", "55.77", "87.38"]

    # neither a pin nor the button it brings moves a window
    place = page.locator(".peaksgraph .wins").bounding_box()
    _pin(page, "36.27")
    assert _angles(page) == ["28.28", "35.16", "*36.27", "47.02", "55.77", "87.38"]
    assert unpin.inner_text() == "Unpin all (1)"
    assert page.locator(".peaksgraph .wins").bounding_box() == place

    # a click on the overview shows a peak in the nearest unpinned window
    _strip(page, 68.7)
    seen = _windows(page)
    assert [w for w in seen if w.startswith("*")][-1].startswith("*68."), seen
    assert "55.77" not in "".join(seen) and len(seen) == 6
    assert page.locator(".peaksgraph figure.chosen").count() == 1
    chosen = next(a for a in _angles(page) if a.startswith("*68."))
    pins = {"*36.27", chosen}

    for label in ("Worst fitted peaks", "Strongest peaks", "Peaks across the pattern"):
        _choose(page, label)
        now = _angles(page)
        assert pins <= set(now) and len(now) == 6, (label, now)
        assert page.locator(".peaksgraph .wins").bounding_box() == place
        if label == "Worst fitted peaks":
            _shot(page, f"pins-{width}")

    # × is unseen until its window is under the pointer
    first = _angles(page)[0]
    gone = _btn(page, f"Remove {first}°")
    page.mouse.move(5, 5)
    assert gone.evaluate("e => getComputedStyle(e).opacity") == "0"
    _window(page, first).hover()
    assert gone.evaluate("e => getComputedStyle(e).opacity") == "1"
    before = _angles(page)
    _remove(page, first)
    assert _angles(page) == before[1:]
    assert _toast(page).inner_text().split("\n")[0] == f"Removed {first}°."
    _shot(page, f"removed-{width}")
    _btn(_toast(page), "Undo").click()
    assert _angles(page) == before
    assert _toast(page).inner_text() == ""

    # ⌘Z and ⇧⌘Z do the same, a pinned one too
    _remove(page, "36.27")
    assert unpin.inner_text() == "Unpin all (1)"
    page.keyboard.press("ControlOrMeta+z")
    page.wait_for_function("n => document.querySelectorAll('.peaksgraph figure').length === n", arg=6)
    assert _angles(page) == before
    page.keyboard.press("ControlOrMeta+Shift+z")
    page.wait_for_function("n => document.querySelectorAll('.peaksgraph figure').length === n", arg=5)
    page.keyboard.press("ControlOrMeta+z")
    page.wait_for_function("n => document.querySelectorAll('.peaksgraph figure').length === n", arg=6)
    assert _angles(page) == before

    # the windows grow at three
    def area() -> float:
        box = page.locator(".peaksgraph figure").first.bounding_box()
        return box["width"] * box["height"]

    six = area()
    for angle in before[:3]:
        _remove(page, angle.lstrip("*"))
    assert len(_angles(page)) == 3
    three = area()
    assert three > six
    assert page.locator(".peaksgraph .wins").evaluate("e => e.scrollHeight <= e.clientHeight")
    # and the last window has no ×
    _remove(page, before[3].lstrip("*"))
    assert area() > 1.3 * three
    _remove(page, before[4].lstrip("*"))
    assert page.locator(".peaksgraph figure .remove").count() == 0
    # Show chosen again brings its windows back, and ⌘Z has nothing left of these
    _choose(page, "Peaks across the pattern")
    assert len(_angles(page)) == 6
    _finish(page)


def test_every_window_pinned_asks_to_unpin_one(browser, own):  # noqa: F811
    page = _peaks(browser, own.link)
    for angle in _angles(page):
        _pin(page, angle)
    full = _angles(page)
    assert all(a.startswith("*") for a in full)
    _strip(page, 68.7)
    assert _toast(page).inner_text() == "Every window is pinned. Unpin or remove one first."
    _shot(page, "all-pinned-1400")
    assert _angles(page) == full
    page.locator(".peaksgraph .how button.letgo").click()
    assert _angles(page) == [a.lstrip("*") for a in full]
    assert "Unpinned 6 windows." in _toast(page).inner_text()
    # the button has gone, and the keyboard is on the menu beside it
    assert page.evaluate("document.activeElement.getAttribute('aria-label')") == "Show: Peaks across the pattern"
    page.keyboard.press("ControlOrMeta+z")
    page.locator(".peaksgraph .how button.letgo", has_text="(6)").wait_for()
    assert _angles(page) == full
    _finish(page)


def test_a_pin_stays_on_its_reflection_across_a_fit_and_a_reopened_project(browser, own):  # noqa: F811
    page = _peaks(browser, own.link)
    # an arrow chooses the next peak, and pins it
    figure = page.locator(".peaksgraph figure").nth(3)
    _btn(figure, "Next peak").click()
    stepped = _windows(page)[3]
    assert stepped.startswith("*") and stepped != "*47.02° (2 2 0) fluorite"
    _pin(page, "35.16")
    _strip(page, 14.0)
    place = next(w for w in _windows(page) if "No calculated peak" in w)
    page.wait_for_timeout(500)
    pins = own.pins()
    assert [p["phase"] for p in pins] == [stepped.split()[-1], "corundum", ""]
    assert pins[1]["hkl"] == [1, 0, 4] and pins[2]["hkl"] is None
    _shot(page, "angle-1400")

    # corundum's cell is changed, so its reflections move, and fitted again
    def swell(phases):
        phases[0]["cell"]["c"].update(value=phases[0]["cell"]["c"]["value"] * 1.004, vary=False)
        phases[0]["cell"]["a"].update(vary=False)
        return phases

    structure = own.client.get("/api/structure")[1]["structure"]
    structure["phases"] = swell(structure["phases"])
    assert own.client.patch("/api/structure", {"structure": structure})[0] == 200
    assert own.client.post("/api/run", {"kind": "fit", "ticked": True})[0] == 200
    _wait_idle(own.client)
    page.wait_for_function(
        "() => [...document.querySelectorAll('.peaksgraph figure')].some(f => f.querySelector('.sub').textContent"
        ".includes('(1 0 4) corundum') && f.querySelector('.at').textContent !== '35.16°')", timeout=20_000)
    after = _windows(page)
    assert sum(w.startswith("*") for w in after) == 3
    assert any(w.startswith("*3") and w.endswith("(1 0 4) corundum") for w in after), after
    assert place in after and stepped.split("° ")[1] in "".join(after)
    _finish(page)

    # another day, another window size
    own.close()
    own.serve()
    page = _peaks(browser, own.link, width=1000)
    assert [w for w in _windows(page) if w.startswith("*")] == [w for w in after if w.startswith("*")]
    page.wait_for_timeout(500)
    # opening wrote nothing about them
    assert own.pins() == pins
    _finish(page)


def test_a_second_tab_takes_up_the_pins_and_never_drops_them(browser, own):  # noqa: F811
    here, there = _peaks(browser, own.link), _peaks(browser, own.link)
    # the second tab pinned one itself, before the first did
    _pin(there, "28.28")
    there.wait_for_timeout(500)
    _pin(here, "35.16")
    here.wait_for_timeout(500)
    pins = own.pins()
    assert [p["phase"] for p in pins] == ["corundum"]
    for _ in range(2):
        own.fit()
        here.wait_for_timeout(2500)
        assert [p["hkl"] for p in own.pins()] == [pins[0]["hkl"]]
        for page in (here, there):
            assert [a for a in _angles(page) if a.startswith("*")] == ["*35.16"]
    _finish(here)
    _finish(there)


def test_undo_takes_the_model_edit_made_after_a_window_was_removed(browser, own):  # noqa: F811
    page = _peaks(browser, own.link)
    before, head = _angles(page), own.head
    _remove(page, before[0])
    five = _angles(page)
    _edit_a_value(page)
    _btn(page.locator(".actions"), "Apply").click()
    page.wait_for_function(
        "() => (document.querySelector('.actions .pending')?.textContent ?? '').trim() === ''", timeout=20_000)
    page.wait_for_timeout(2000)
    assert own.head != head

    # the edit was the last act, so ⌘Z takes it back and leaves the windows
    page.mouse.click(5, 450)
    page.keyboard.press("ControlOrMeta+z")
    page.wait_for_timeout(2000)
    assert own.head == head and _angles(page) == five
    # pressed again it brings the window back, and moves the project nowhere
    page.keyboard.press("ControlOrMeta+z")
    page.wait_for_timeout(1000)
    assert own.head == head and _angles(page) == before

    # with another graph up, ⌘Z is the project's: no window is taken back unseen
    _remove(page, before[0])
    _graph(page, "Pattern")
    page.keyboard.press("ControlOrMeta+z")
    page.wait_for_timeout(2000)
    assert own.head != head
    page.keyboard.press("ControlOrMeta+Shift+z")
    page.wait_for_timeout(2000)
    assert own.head == head
    # and the graph comes back as it was left
    _graph(page, "Peaks")
    page.wait_for_selector(".peaksgraph figure")
    assert _angles(page) == five
    _finish(page)


def test_a_pinned_phase_is_renamed_moved_and_deleted(browser, own):  # noqa: F811
    page = _peaks(browser, own.link)
    _pin(page, "35.16")
    page.wait_for_timeout(500)
    said = lambda: [w for w in _windows(page) if w.startswith("*")]  # noqa: E731

    def drawn(words: str) -> None:
        page.wait_for_function(
            "w => [...document.querySelectorAll('.peaksgraph .sub')].some(s => s.textContent.trim() === w)",
            arg=words, timeout=20_000)

    own.fit(lambda phases: [{**phases[0], "name": "alumina"}, *phases[1:]])
    drawn("(1 0 4) alumina")
    assert len(said()) == 1 and said()[0].endswith("(1 0 4) alumina")
    page.wait_for_timeout(500)
    assert own.pins()[0]["phase"] == "alumina"

    own.fit(lambda phases: [*phases[1:], phases[0]])
    page.wait_for_timeout(1500)
    assert len(said()) == 1 and said()[0].endswith("(1 0 4) alumina")

    own.fit(lambda phases: phases[:-1])
    drawn("(1 0 4) alumina, no calculated peak")
    assert len(said()) == 1 and len(_windows(page)) == 6
    _shot(page, "phase-gone-1400")
    page.locator(".peaksgraph .how button.letgo").click()
    # a choice in Show then has the window back
    _choose(page, "Peaks across the pattern")
    assert "alumina" not in "".join(_windows(page))
    _finish(page)


def test_a_declared_peak_is_chosen_and_followed(browser, own):  # noqa: F811
    instrument = own.client.get("/api/instrument")[1]["instrument"]
    peak = {"kind": "peak", "center": {"value": 41.0, "vary": False, "min": 40.5, "max": 41.5},
            "area": {"value": 60.0, "vary": False, "min": 0.0},
            "fwhm": {"value": 0.15, "vary": False, "min": 0.05, "max": 1.0}}
    status, answer = own.client.patch("/api/instrument", {"instrument": {**instrument, "extra_components": [peak]}})
    assert status == 200, answer
    own.fit()
    page = _peaks(browser, own.link)
    # no choice in Show picks it, and an arrow reaches it
    assert "(extra)" not in "".join(_windows(page))
    slot = [a for a in _angles(page)].index("36.27")
    for _ in range(12):
        if "(extra)" in _windows(page)[slot]:
            break
        _btn(page.locator(".peaksgraph figure").nth(slot), "Next peak").click()
    assert _windows(page)[slot] == "*41.00° (extra)"
    page.wait_for_timeout(500)
    assert own.pins() == [{"phase": "(extra)", "hkl": None, "at": 41.0}]
    _finish(page)


def test_the_keyboard_pins_removes_and_unpins(browser, own):  # noqa: F811
    page = _peaks(browser, own.link)
    focus = lambda: page.evaluate("document.activeElement.getAttribute('aria-label')")  # noqa: E731
    page.locator(".peaksgraph .how button.mbtn").focus()
    page.keyboard.press("Tab")
    order = []
    for _ in range(6):
        order.append(focus())
        page.keyboard.press("Tab")
    # an end of the list greys its arrow, which Tab passes over
    assert [o for o in order if o not in ("Previous peak", "Next peak")][:2] == ["Pin 28.28°", "Remove 28.28°"], order

    pin = _btn(page, "Pin 28.28°")
    pin.focus()
    page.keyboard.press("Space")
    assert pin.get_attribute("aria-pressed") == "true"
    page.keyboard.press("Tab")
    assert focus() == "Remove 28.28°"
    # seen while it has the keyboard, wherever the pointer is
    assert _btn(page, "Remove 28.28°").evaluate("e => getComputedStyle(e).opacity") == "1"
    page.keyboard.press("Enter")
    _frames(page)
    # the next window's × has the keyboard, and the status says what went
    assert focus() == "Remove 35.16°"
    assert "Removed 28.28°." in page.get_by_role("status").filter(has_text="Removed").inner_text()
    page.keyboard.press("ControlOrMeta+z")
    page.wait_for_function("() => document.querySelectorAll('.peaksgraph figure').length === 6")
    page.locator(".peaksgraph .how button.letgo").focus()
    page.keyboard.press("Enter")
    _frames(page)
    assert focus() == "Show: Peaks across the pattern"
    assert not any(a.startswith("*") for a in _angles(page))
    _finish(page)


def test_a_watching_window_shows_the_pins_and_keeps_none(browser, own):  # noqa: F811
    page = _peaks(browser, own.link)
    _pin(page, "35.16")
    page.wait_for_timeout(500)
    kept = own.pins()
    assert kept
    _finish(page)
    own.session.close()
    bytes_ = (own.root / "project.json").read_bytes()
    session = WatchSession(own.root, state_dir=own.state, poll=0.1)
    httpd = _start(session)
    try:
        page = _peaks(browser, httpd.link)
        assert [a for a in _angles(page) if a.startswith("*")] == ["*35.16"]
        # the person may look as they like
        _pin(page, "47.02")
        _remove(page, "28.28")
        assert len(_angles(page)) == 5
        page.keyboard.press("ControlOrMeta+z")
        page.wait_for_function("() => document.querySelectorAll('.peaksgraph figure').length === 6")
        page.wait_for_timeout(500)
        _finish(page)
    finally:
        session.close()
        httpd.shutdown()
    assert (own.root / "project.json").read_bytes() == bytes_


def test_dark(browser, own):  # noqa: F811
    """A pressed pin and the ring are drawn in the theme's accent."""
    own.client.post("/api/settings", {"ui": {"theme": "dark"}})
    for width in (1000, 1400):
        page = _peaks(browser, own.link, width)
        _pin(page, "36.27")
        ink = page.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--accent-ink').trim()")
        drawn = _btn(page, "Pin 36.27°").evaluate("e => getComputedStyle(e).color")
        rgb = tuple(int(ink[i:i + 2], 16) for i in (1, 3, 5))
        assert drawn == f"rgb({rgb[0]}, {rgb[1]}, {rgb[2]})"
        _strip(page, 68.7)
        _shot(page, f"pins-dark-{width}")
        _remove(page, "87.38")
        _shot(page, f"removed-dark-{width}")
        page.locator(".peaksgraph .how button.letgo").click()
        page.wait_for_timeout(500)
        _finish(page)
