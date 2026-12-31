"""The Peaks graph, whose windows a person chooses (WP-2436).

Real clicks on a mixture whose corundum is 1.15 % by weight, so the
strongest peak in each sixth of the pattern leaves a phase out.

The second half pins, chooses and removes windows as a person does, on a copy of
the fitted project of its own, since a pin is kept in the project. The last part
zooms the overview above the windows, drags its numbers and types the angles.
"""

from __future__ import annotations

import json
import os
import re
import shutil
from types import SimpleNamespace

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
    return [" ".join([f.locator(".at").input_value(), *f.inner_text().split()])
            for f in page.locator(".peaksgraph figcaption").all()]


def _choose(page, label: str) -> None:
    page.locator(".peaksgraph .how button.mbtn").click()
    _item(page, label).click()
    page.locator(f'.peaksgraph .how button.mbtn[aria-label="Show: {label}"]').wait_for()


def test_each_choice_shows_its_peaks_and_its_tooltip_says_how(browser, mixture):  # noqa: F811
    page = _open(browser, mixture["fitted"], width=1400)
    _graph(page, "Peaks")
    page.wait_for_selector(".peaksgraph figure")
    menu = page.locator(".peaksgraph .how button.mbtn")

    def said() -> str:
        """How the windows were chosen, as a person reads it: the closed menu's tooltip."""
        page.mouse.move(5, 5)
        menu.hover()
        tip = page.locator("[role=tooltip]")
        tip.wait_for()
        return tip.inner_text().splitlines()[-1]

    across = _captions(page)
    assert len(across) == 6
    assert {p for p in PHASES if any(p in c for c in across)} == PHASES, across
    # fluorite's two tallest peaks are the pattern's, and its two lowest gave way
    assert [re.search(r"(\d+)\.\d+°", c)[1] for c in across if "fluorite" in c][:2] == ["28", "47"], across
    assert said() == "Show the strongest peak in each sixth of the pattern"
    if os.environ.get("RIETX_SHOTS"):
        page.screenshot(path=os.path.join(os.environ["RIETX_SHOTS"], "peaks-across.png"))

    page.locator(".peaksgraph .how button.mbtn").click()
    rows = page.locator("[role=menu] [role=menuitemradio]")
    assert [t.strip() for t in rows.all_inner_texts()] == \
        ["Peaks across the pattern", "Worst fitted peaks", "Strongest peaks"]
    assert [r.get_attribute("aria-checked") for r in rows.all()] == ["true", "false", "false"]
    page.keyboard.press("Escape")

    _choose(page, "Worst fitted peaks")
    assert said() == "Show the peaks that add most to χ²"
    worst = _captions(page)
    assert worst != across

    _choose(page, "Strongest peaks")
    assert said() == "Show the tallest peaks in the fit"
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
    """gui/STYLE.md principle 4, for `Unpin all` too, whose place is kept while nothing is pinned."""
    page = _open(browser, mixture["fitted"], width=width)
    _graph(page, "Peaks")
    page.wait_for_selector(".peaksgraph figure")
    places = []
    for label in ("Peaks across the pattern", "Worst fitted peaks", "Strongest peaks"):
        _choose(page, label)
        _frames(page)
        places.append([page.locator(f".peaksgraph {q}").bounding_box() for q in (".how .letgo", ".overview", ".wins")])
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
    page.locator(".peaksgraph .toast", has_text=re.compile("Run a fit first")).wait_for()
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
        out.append(f"{star}{f.locator('.at').input_value()} {f.locator('.sub').inner_text().strip()}")
    return out


def _angles(page) -> list[str]:
    return [w.split("°")[0] for w in _windows(page)]


def _over(page, two_theta: float) -> tuple[float, float]:
    """The pixel of an angle on the overview's pattern, between the ends it shows."""
    box = page.locator(".peaksgraph .overview").bounding_box()
    lo, hi = _ends(page)
    return box["x"] + box["width"] * (two_theta - lo) / (hi - lo), box["y"] + 46


def _ends(page) -> tuple[float, float]:
    """The range typed under the overview."""
    lo, hi = (page.get_by_role("textbox", name=f"{end} of the range shown").input_value().rstrip("°")
              for end in ("Start", "End"))
    return float(lo), float(hi)


def _strip(page, two_theta: float) -> None:
    """A click on the overview."""
    page.mouse.click(*_over(page, two_theta))
    page.mouse.move(5, 5)
    _frames(page)


def _window(page, two_theta: str):
    return page.locator(".peaksgraph figure").filter(has=page.get_by_role("button", name=f"Pin {two_theta}°", exact=True))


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
    # one column of three is taller than what 900 px leaves under the overview
    if width == 1400:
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
    # a double-click asked for the whole pattern, so its first click says nothing
    page.wait_for_timeout(400)
    page.mouse.dblclick(*_over(page, 68.7))
    assert _toast(page).inner_text() == ""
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
        ".includes('(1 0 4) corundum') && f.querySelector('.at').value !== '35.16°')", timeout=20_000)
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
    for _ in range(9):
        order.append(focus())
        page.keyboard.press("Tab")
    # an end of the list greys its arrow, which Tab passes over
    assert [o for o in order if o not in ("Previous peak", "Next peak")][:6] == [
        "Whole pattern, showing 5.00° to 150.00°", "Start of the range shown", "End of the range shown",
        "2θ of window 1", "Pin 28.28°", "Remove 28.28°"], order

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
        _type_in(page, 1, "50")
        assert _angles(page)[1] == "*50.00"
        _drag(page, _over(page, 20), _over(page, 60))
        assert _near(_ends(page), (20, 60))
        _btn(page, "Show whole pattern").click()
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


# ---- the overview: its zoom, its numbers and the typed angles ----


def _drag(page, a: tuple[float, float], b: tuple[float, float], *, drop: bool = True) -> None:
    """Press at ``a`` and pull to ``b`` in steps, as a hand does."""
    page.mouse.move(*a)
    page.mouse.down()
    for k in range(1, 5):
        page.mouse.move(a[0] + (b[0] - a[0]) * k / 4, a[1] + (b[1] - a[1]) * k / 4)
    if drop:
        page.mouse.up()
    _frames(page)


def _near(got: tuple[float, float], want: tuple[float, float], within: float = 0.5) -> bool:
    """A pixel of the strip is up to 0.4° wide."""
    return all(abs(g - w) <= within for g, w in zip(got, want, strict=True))


def _type_in(page, slot: int, text: str, key: str = "Enter") -> None:
    """Click a window's 2θ, type over it, and press ``key``."""
    page.locator(".peaksgraph figure .at").nth(slot).click()
    page.keyboard.press("ControlOrMeta+a")
    page.keyboard.type(text)
    page.keyboard.press(key)
    _frames(page)


def _numbers(page) -> dict[int, dict]:
    """Where each window's number stands on the overview."""
    return {int(n.inner_text()): n.bounding_box() for n in page.locator(".peaksgraph .overview .winno").all()}


@pytest.mark.parametrize("width", [1000, 1400])
def test_the_overview_zooms_as_every_chart_does(browser, own, width):  # noqa: F811
    page = _peaks(browser, own.link, width)
    opened, whole = _windows(page), _ends(page)
    place = page.locator(".peaksgraph .wins").bounding_box()
    still = lambda: page.locator(".peaksgraph .wins").bounding_box() == place  # noqa: E731
    assert whole == (5.0, 150.0) and len(_numbers(page)) == 6
    button = _btn(page, "Show whole pattern")
    assert button.count() == 0

    # a drag zooms to what it crossed, and pins nothing
    a, b = _over(page, 25), _over(page, 62)
    _drag(page, a, b, drop=False)
    assert re.fullmatch(r"2[45]\.\d\d° to 6[12]\.\d\d°", page.locator(".peaksgraph .read").inner_text())
    page.mouse.up()
    page.mouse.move(5, 5)
    _frames(page)
    assert _near(_ends(page), (25, 62)) and _windows(page) == opened and still()
    # a window outside the range has no number on the pattern, and keeps its own
    assert sorted(_numbers(page)) == [1, 2, 3, 4, 5]
    assert page.locator(".peaksgraph figure .winno").all_inner_texts() == list("123456")
    # a click in the zoomed range reads its angle there
    _strip(page, 31.8)
    assert any(w.startswith("*31.7") for w in _windows(page)), _windows(page)
    page.locator(".peaksgraph .how button.letgo").click()
    _choose(page, "Peaks across the pattern")
    assert _windows(page) == opened and _near(_ends(page), (25, 62))
    button.click()
    assert _ends(page) == whole and button.count() == 0 and still()
    # the button has gone, and the keyboard is on what it was about
    assert page.evaluate("document.activeElement.className").startswith("overview")

    # Esc backs out of a drag, and the release that follows does nothing
    _drag(page, a, b, drop=False)
    page.keyboard.press("Escape")
    page.mouse.up()
    assert _ends(page) == whole and _windows(page) == opened

    # a press pulled off the strip, or made to pan, chooses nothing
    _drag(page, _over(page, 31.8), (_over(page, 31.8)[0] + 3, 600))
    page.keyboard.down("Alt")
    page.mouse.click(*_over(page, 31.8))
    page.keyboard.up("Alt")
    assert _ends(page) == whole and _windows(page) == opened

    # a double-click shows everything, and leaves no pin from its first click
    _drag(page, a, b)
    page.mouse.dblclick(*_over(page, 31.8))
    page.mouse.move(5, 5)
    _frames(page)
    assert _ends(page) == whole and _windows(page) == opened
    page.wait_for_timeout(500)
    assert not own.pins()

    # Option-drag pans, held at the pattern's end
    _drag(page, a, b)
    lo, hi = _ends(page)
    page.keyboard.down("Alt")
    _drag(page, _over(page, 50), _over(page, 40))
    page.keyboard.up("Alt")
    assert _near(_ends(page), (lo + 10, hi + 10))
    # and Esc puts it back with Option still down
    was = _ends(page)
    page.keyboard.down("Alt")
    _drag(page, _over(page, 50), _over(page, 45), drop=False)
    assert _ends(page) != was
    page.keyboard.press("Escape")
    page.mouse.up()
    page.keyboard.up("Alt")
    assert _ends(page) == was
    page.keyboard.down("Alt")
    _drag(page, _over(page, 40), _over(page, 70))
    page.keyboard.up("Alt")
    assert _near(_ends(page), (5, 5 + hi - lo))
    assert _windows(page) == opened and still()
    _finish(page)


def test_a_scroll_over_the_overview_zooms_it_and_never_holds_the_page(browser, own):  # noqa: F811
    page = _peaks(browser, own.link)
    page.evaluate("""() => { window.kept = [];
        addEventListener('wheel', (e) => window.kept.push(e.defaultPrevented)); }""")

    def wheel(dx: float, dy: float) -> bool:
        """Turn the wheel, and say whether the strip kept the turn for itself."""
        page.evaluate("window.kept.length = 0")
        page.mouse.wheel(dx, dy)
        page.wait_for_function("window.kept.length > 0")
        _frames(page)
        return page.evaluate("window.kept[0]")

    x, y = _over(page, 47)
    page.mouse.move(x, y)
    # down, on the whole pattern: there is no more to show, so the page has the turn
    assert not wheel(0, 200) and _ends(page) == (5.0, 150.0)
    # sideways there is no more either, and the browser would take it for Back
    assert wheel(200, 0) and _ends(page) == (5.0, 150.0)
    # up: closer, about the pointer
    assert wheel(0, -500)
    lo, hi = _ends(page)
    assert hi - lo == pytest.approx(145 * 2.718281828 ** -1, abs=0.1)
    assert (47 - lo) / (hi - lo) == pytest.approx(42 / 145, abs=0.01)
    # sideways, and with Shift, along it
    assert wheel(100, 0) and _ends(page)[0] == pytest.approx(lo + (hi - lo) / 10, abs=0.02)
    page.keyboard.down("Shift")
    assert wheel(0, -100)
    page.keyboard.up("Shift")
    assert _near(_ends(page), (lo, hi), 0.02)
    # and out again, until the whole pattern shows and the page has the wheel back
    assert wheel(0, 300) and wheel(0, 300)
    assert _ends(page) == (5.0, 150.0) and not wheel(0, 300)
    # a pinch out arrives as a Ctrl-wheel, which would shrink the whole page
    page.keyboard.down("Control")
    assert wheel(0, 100)
    page.keyboard.up("Control")
    _finish(page)


def test_a_finger_zooms_across_and_scrolls_down(browser, own):  # noqa: F811
    touching = SimpleNamespace(new_page=lambda **kw: browser.new_page(has_touch=True, **kw))
    page = _peaks(touching, own.link, width=1000)
    touch = page.context.new_cdp_session(page)

    def swipe(a, b) -> None:
        at = lambda p: [{"x": p[0], "y": p[1]}]  # noqa: E731
        touch.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": at(a)})
        for k in range(1, 9):
            touch.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": at(
                (a[0] + (b[0] - a[0]) * k / 8, a[1] + (b[1] - a[1]) * k / 8))})
        touch.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        _frames(page)

    opened = _windows(page)
    x, y = _over(page, 40)
    # down the strip is the page's: it zooms nothing and pins nothing
    swipe((x, y - 30), (x + 4, y + 150))
    assert _ends(page) == (5.0, 150.0) and _windows(page) == opened
    swipe(_over(page, 25), _over(page, 62))
    assert _near(_ends(page), (25, 62), 1.0) and _windows(page) == opened
    # a tap chooses, as a click does
    page.touchscreen.tap(*_over(page, 31.8))
    assert any(w.startswith("*31.7") for w in _windows(page)), _windows(page)
    _finish(page)


@pytest.mark.parametrize("width", [1000, 1400])
def test_the_numbers_fan_out_and_move_their_windows(browser, own, width):  # noqa: F811
    page = _peaks(browser, own.link, width)
    opened = _windows(page)
    strip = page.locator(".peaksgraph .overview").bounding_box()

    def apart() -> None:
        at = sorted(_numbers(page).values(), key=lambda b: b["x"])
        assert at[0]["x"] >= strip["x"] - 0.5
        assert at[-1]["x"] + at[-1]["width"] <= strip["x"] + strip["width"] + 0.5
        for a, b in zip(at, at[1:], strict=False):
            assert b["x"] >= a["x"] + a["width"], at

    # 35.16° and 36.27° are nearer than a number is wide
    apart()
    # and at the pattern's end the row stays inside the strip
    for slot, angle in enumerate(["149.9", "149.7", "149.5"]):
        _type_in(page, 5 - slot, angle)
    apart()
    page.locator(".peaksgraph .how button.letgo").click()
    _choose(page, "Peaks across the pattern")
    assert _windows(page) == opened

    def number(n: int) -> tuple[float, float]:
        box = _numbers(page)[n]
        return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2

    # a click on a number rings its window and brings it into view
    page.mouse.click(*number(6))
    _frames(page)
    chosen = page.locator(".peaksgraph figure.chosen")
    assert chosen.locator(".winno").inner_text() == "6" and _windows(page) == opened
    box, room = chosen.bounding_box(), page.locator(".peaksgraph .wins").bounding_box()
    assert box["y"] + box["height"] <= room["y"] + room["height"] + 1

    # dragged, it takes its window along, and Esc puts both back
    _drag(page, number(6), (_over(page, 68.7)[0], number(6)[1]), drop=False)
    moved = _windows(page)
    assert moved[:5] == opened[:5] and moved[5].startswith("68.67°"), moved
    assert _numbers(page)[6]["x"] + 9 == pytest.approx(_over(page, 68.7)[0], abs=1.5)
    _shot(page, f"number-dragged-{width}")
    page.keyboard.press("Escape")
    page.mouse.up()
    _frames(page)
    assert _windows(page) == opened

    # ⌘Z with a number in hand puts it back too, and the drag is over
    _remove(page, "28.28")
    five = _windows(page)
    _drag(page, number(5), (_over(page, 68.7)[0], number(5)[1]), drop=False)
    assert _windows(page) != five
    page.keyboard.press("ControlOrMeta+z")
    page.wait_for_function("() => document.querySelectorAll('.peaksgraph figure').length === 6")
    page.mouse.move(_over(page, 100)[0], number(5)[1])
    page.mouse.up()
    _frames(page)
    assert _windows(page) == opened

    # let go, it is pinned there. Over a peak another window shows it stays
    # at the last one it could have
    _drag(page, number(6), (_over(page, 68.7)[0], number(6)[1]))
    page.mouse.move(5, 5)
    assert _windows(page) == [*opened[:5], "*68.67° (4 0 0) fluorite"]
    _drag(page, number(6), (_over(page, 55.77)[0], number(6)[1]))
    page.mouse.move(5, 5)
    now = _windows(page)
    assert now[:5] == opened[:5] and now[5].startswith("*") and len({w.split("°")[0] for w in now}) == 6, now
    page.wait_for_timeout(500)
    assert len(own.pins()) == 1
    _finish(page)


def test_a_typed_angle_moves_a_window_and_a_typed_range_zooms(browser, own):  # noqa: F811
    page = _peaks(browser, own.link)
    opened = _windows(page)
    box = page.locator(".peaksgraph figure .at").nth(1)

    # the angle is chosen whole, so typing takes its place
    box.click()
    page.keyboard.type("20")
    page.keyboard.press("Enter")
    assert _windows(page)[1] == "*20.00° No calculated peak"
    # near a peak it is the peak, and the pin is that reflection's
    _type_in(page, 1, "68.7°")
    assert _windows(page)[1] == "*68.67° (4 0 0) fluorite"
    page.wait_for_timeout(500)
    assert [p["hkl"] for p in own.pins()] == [[4, 0, 0]]
    held = _windows(page)
    for text, why in [("", "Type a number of degrees."), ("fluorite", "Type a number of degrees."),
                      ("-3", "The pattern runs from 5.00° to 150.00°."),
                      ("200", "The pattern runs from 5.00° to 150.00°."),
                      ("47.02", "Window 4 already shows 47.02°.")]:
        box.click()
        page.keyboard.press("ControlOrMeta+a")
        page.keyboard.press("Delete")
        page.keyboard.type(text)
        page.keyboard.press("Enter")
        _frames(page)
        assert box.get_attribute("aria-invalid") == "true", text
        assert _toast(page).inner_text() == why
        # the text stays to be put right, and leaves with the keyboard
        assert box.input_value() == text
        page.keyboard.press("Tab")
        _frames(page)
        assert _windows(page) == held and box.get_attribute("aria-invalid") == "false"
    _type_in(page, 1, "50", "Escape")
    assert _windows(page) == held
    # left with a click elsewhere, it is taken
    box.click()
    page.keyboard.type("20")
    page.mouse.click(5, 450)
    _frames(page)
    assert _windows(page)[1] == "*20.00° No calculated peak"

    # ⌘Z in the box is the text's own, and moves the project nowhere
    head = own.head
    box.click()
    page.keyboard.type("9")
    page.keyboard.press("ControlOrMeta+z")
    page.wait_for_timeout(500)
    page.keyboard.press("Escape")
    assert own.head == head and _windows(page)[1].startswith("*20.00°")

    lo = page.get_by_role("textbox", name="Start of the range shown")
    hi = page.get_by_role("textbox", name="End of the range shown")

    def end(at, text: str) -> str:
        at.click()
        page.keyboard.press("ControlOrMeta+a")
        page.keyboard.press("Delete")
        page.keyboard.type(text)
        page.keyboard.press("Enter")
        _frames(page)
        return _toast(page).inner_text() if at.get_attribute("aria-invalid") == "true" else ""

    assert end(lo, "30") == "" and _ends(page) == (30.0, 150.0)
    assert end(hi, "60°") == "" and _ends(page) == (30.0, 60.0)
    assert end(lo, "70") == "The start must be below 60.00°."
    page.keyboard.press("Escape")
    assert end(hi, "10") == "The end must be above 30.00°."
    page.keyboard.press("Escape")
    assert end(hi, "") == "Type a number of degrees."
    page.keyboard.press("Escape")
    assert end(lo, "0") == "The pattern runs from 5.00° to 150.00°."
    page.keyboard.press("Escape")
    assert end(lo, "59.999") == "No points lie in that range."
    page.keyboard.press("Escape")
    assert _ends(page) == (30.0, 60.0)
    assert end(lo, "5") == "" and end(hi, "150") == ""
    assert _btn(page, "Show whole pattern").count() == 0
    assert opened[2:] == _windows(page)[2:]
    _finish(page)


def test_the_overview_answers_the_keyboard(browser, own):  # noqa: F811
    page = _peaks(browser, own.link)
    strip = page.get_by_role("application", name="Whole pattern")
    strip.focus()
    page.keyboard.press("ArrowRight")
    assert _ends(page) == (5.0, 150.0)
    page.keyboard.press("+")
    lo, hi = _ends(page)
    assert (lo, hi) == (41.25, 113.75)
    assert strip.get_attribute("aria-label") == "Whole pattern, showing 41.25° to 113.75°"
    page.keyboard.press("ArrowLeft")
    assert _ends(page) == (5.0, 77.5)
    page.keyboard.press("ArrowRight")
    assert _ends(page) == (41.25, 113.75)
    page.keyboard.press("-")
    assert _ends(page) == (5.0, 150.0)
    # with the pointer at rest on the strip, its mark leaves with the angle under it
    page.mouse.move(*_over(page, 68.7))
    _frames(page)
    said = page.locator(".peaksgraph .read").text_content()
    assert re.fullmatch(r"\d+\.\d\d° \(\S+ \S+ \S+\) \w+, [\d.]+ % of χ²", said), said
    page.mouse.move(*_over(page, 20))
    _frames(page)
    assert page.locator(".peaksgraph .aim").count() == 1
    page.keyboard.press("+")
    _frames(page)
    assert page.locator(".peaksgraph .aim").count() == 0
    assert _btn(page, "Show whole pattern").is_visible()
    _finish(page)


def test_a_fit_keeps_the_zoom_and_ends_a_drag(browser, own):  # noqa: F811
    page = _peaks(browser, own.link)
    _drag(page, _over(page, 25), _over(page, 62))
    ends, opened = _ends(page), _windows(page)

    def fitted(factor: float) -> None:
        """A fit with corundum's c changed, so its peak shows that it landed."""
        was = page.locator(".peaksgraph figure .at").nth(1).input_value()
        structure = own.client.get("/api/structure")[1]["structure"]
        cell = structure["phases"][0]["cell"]
        cell["a"].update(vary=False)
        cell["c"].update(value=cell["c"]["value"] * factor, vary=False)
        assert own.client.patch("/api/structure", {"structure": structure})[0] == 200
        status, answer = own.client.post("/api/run", {"kind": "fit", "ticked": True})
        assert status == 200, answer
        _wait_idle(own.client)
        page.wait_for_function("v => document.querySelectorAll('.peaksgraph figure .at')[1].value !== v",
                               arg=was, timeout=20_000)

    fitted(1.004)
    assert _ends(page) == ends and _windows(page) != opened
    # with a number in hand, the new fit's windows come up and the drag is over
    box = _numbers(page)[4]
    at = box["x"] + 9, box["y"] + 9
    _drag(page, at, (at[0] + 60, at[1]), drop=False)
    assert _windows(page)[3] != opened[3]
    fitted(0.996)
    landed = _windows(page)
    page.mouse.move(at[0] + 90, at[1])
    page.mouse.up()
    page.mouse.move(5, 5)
    assert _windows(page) == landed and not any(w.startswith("*") for w in landed)
    assert _ends(page) == ends
    # an angle typed for a window goes nowhere once a fit has put another there
    _strip(page, 36.27)
    for _ in range(4):
        _btn(page.locator(".peaksgraph figure").first, "Next peak").click()
    before = _windows(page)
    page.locator(".peaksgraph figure .at").nth(1).click()
    page.keyboard.type("50")
    fitted(1.004)
    after = _windows(page)
    assert after[1].split("° ")[1] != before[1].split("° ")[1], (before, after)
    page.mouse.click(5, 450)
    _frames(page)
    assert _windows(page) == after
    _finish(page)
