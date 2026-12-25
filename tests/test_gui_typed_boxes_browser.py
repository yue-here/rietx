"""What is typed in a box is kept or dropped as the person asked (GUI hunt 3).

Enter keeps it, Escape drops it, a click elsewhere keeps it, in every box that is
taken as it is left. Enter in the value popover used to close it before the box's
`change`, so a typed limit, target or σ was lost and nothing said so. The presses
here are a person's: mouse clicks, and keys one at a time.

Driven through playwright, so the module skips where it or a chromium is missing.
That includes CI, where `gui/src/next/popoverBoxes.test.ts` holds the popover.
"""

from __future__ import annotations

import numpy as np
import pytest

from rietx.gui.session import GuiSession

playwright = pytest.importorskip("playwright")

from tests.test_gui_inventory_browser import (  # noqa: E402
    _btn,
    _frames,
    _graph,
    _item,
    _model,
    _open,
    _revert,
    _see,
    _serve,
    _wait_idle,
    browser,  # noqa: F401 - the shared fixture
)

pytestmark = pytest.mark.xdist_group("gui-typed-boxes")

BISO = "phases.0.atoms.B.biso"
#: the synthetic pattern's ends, in degrees 2θ
LO, HI = 3.0, 24.0


@pytest.fixture(scope="module")
def served(tmp_path_factory):
    httpd, client = _serve(tmp_path_factory, "typed-boxes", phases=1, region=False,
                           fit={"kind": "fit"})
    try:
        yield httpd.link, client
    finally:
        httpd.shutdown()


@pytest.fixture
def page(browser, served):  # noqa: F811
    page = _open(browser, served[0])
    yield page
    errors = page.errors
    page.close()
    assert not errors, errors


def _value(page, path: str = BISO):
    """Open the editor on a value, and give its popover."""
    ink = page.locator(f'.params button.ink[data-path="{path}"]').first
    ink.evaluate("e => e.scrollIntoView({block: 'center'})")
    ink.click()
    page.locator("input.editor").wait_for()
    return page.locator("#value-popover")


def _box(page, name: str):
    return page.locator("#value-popover").get_by_role("textbox", name=name, exact=True)


def _type(page, name: str, text: str, key: str | None = None) -> None:
    """Click a box of the popover, type over it, and press ``key``."""
    _box(page, name).click()
    page.keyboard.press("ControlOrMeta+a")
    page.keyboard.press("Delete")
    page.keyboard.type(text)
    if key:
        page.keyboard.press(key)
    _frames(page)


def _apply(page) -> None:
    _btn(page.locator(".actions"), "Apply").click()
    page.wait_for_function("() => !document.querySelector('.actions').textContent.includes('pending')",
                           timeout=15_000)
    _frames(page)


def _row(client, path: str = BISO) -> dict:
    return next(r for r in client.get("/api/params")[1]["parameters"] if r["path"] == path)


def _restraint(client) -> dict | None:
    phase = client.get("/api/structure")[1]["structure"]["phases"][0]
    return next((r for r in phase.get("restraints") or [] if r.get("path") == BISO), None)


def _open_popover(page) -> bool:
    return page.locator("#value-popover").count() > 0


def test_a_limit_typed_and_entered_is_applied(page, served):
    _, client = served
    _value(page)
    _type(page, "lower limit", "0.01", "Enter")
    assert not _open_popover(page)
    _apply(page)
    assert float(_row(client)["lo"]) == 0.01

    # Escape drops the box it is pressed in, and what Tab left before it stays
    _value(page)
    _type(page, "lower limit", "0.02", "Tab")
    page.keyboard.type("7")
    page.keyboard.press("Escape")
    _frames(page)
    assert not _open_popover(page)
    _apply(page)
    row = _row(client)
    assert (float(row["lo"]), row["hi"]) == (0.02, "Infinity"), row

    # a click on empty ground keeps the limit and closes the popover
    _value(page)
    _type(page, "upper limit", "9")
    page.locator(".topbar").click(position={"x": 700, "y": 4})
    _frames(page)
    assert not _open_popover(page)
    _apply(page)
    assert float(_row(client)["hi"]) == 9.0


def test_a_restraint_typed_and_entered_is_applied(page, served):
    _, client = served
    popover = _value(page)
    popover.get_by_role("checkbox").click()
    _type(page, "restraint target", "0.4")
    _type(page, "restraint sigma", "0.05", "Enter")
    assert not _open_popover(page)
    _apply(page)
    kept = _restraint(client)
    assert (kept["target"], kept["sigma"]) == (0.4, 0.05), kept

    # an emptied target is refused where it stands, and never a target of 0
    popover = _value(page)
    _type(page, "restraint target", "", "Enter")
    _see(popover.get_by_text("A target is a number."))
    page.locator(".topbar").click(position={"x": 700, "y": 4})
    _frames(page)
    assert _open_popover(page)
    page.keyboard.press("Escape")
    _frames(page)
    assert not _open_popover(page)
    assert "pending" not in page.locator(".actions").text_content()
    assert _restraint(client)["target"] == 0.4


def test_a_click_on_the_word_restrain_ticks_its_box(page):
    popover = _value(page, "phases.0.atoms.La.biso")
    box = popover.get_by_role("checkbox")
    assert not box.is_checked()
    word = popover.locator("label.pl").bounding_box()
    for ticked in (True, False):
        page.mouse.click(word["x"] + word["width"] - 6, word["y"] + word["height"] / 2)
        _frames(page)
        assert _open_popover(page) and box.is_checked() is ticked
    page.keyboard.press("Escape")
    _frames(page)
    assert not _open_popover(page)


def test_a_variables_limits_are_read_together(page, served):
    _, client = served
    panel = page.locator("section.model")
    add = _btn(panel, "Add user variable")
    add.evaluate("e => e.scrollIntoView({block: 'center'})")
    add.click()
    page.keyboard.type("Bm")
    page.keyboard.press("Tab")
    page.keyboard.type("0.5")
    page.keyboard.press("Enter")
    _apply(page)
    _value(page, "vars.Bm")
    _type(page, "upper limit", "1", "Enter")
    _apply(page)
    # a new range above the old one: the lower limit waits for the upper
    _value(page, "vars.Bm")
    _type(page, "upper limit", "4")
    _type(page, "lower limit", "0.25", "Enter")
    assert not _open_popover(page)
    _apply(page)
    row = _row(client, "vars.Bm")
    assert (row["lo"], row["hi"]) == (0.25, 4.0), row


def test_a_formula_reads_a_name_that_waits_for_apply(page, served):
    _, client = served
    _value(page, "phases.0.atoms.La.label")
    page.keyboard.press("ControlOrMeta+a")
    page.keyboard.type("La9")
    page.keyboard.press("Enter")
    _frames(page, 20)
    _value(page)
    page.keyboard.press("ControlOrMeta+a")
    page.keyboard.type("= 2*La9.biso")
    page.keyboard.press("Enter")
    page.locator("#value-popover").wait_for(state="detached", timeout=10_000)
    _apply(page)
    try:
        tie = _row(client)["tie"]
        assert [list(term) for term in tie["terms"]] == [["phases.0.atoms.La9.biso", 2.0]], tie
    finally:
        assert client.patch("/api/params", {"ties": {BISO: None}})[0] == 200
        assert client.patch("/api/params",
                            {"atoms": {"phases.0.atoms.La9": {"label": "La"}}})[0] == 200


def test_a_sliders_typed_number_is_kept_by_a_click_elsewhere(page):
    _model(page, "Interactive")
    number = page.locator("button[aria-label^='Type a value for']").first
    _see(number)
    was = number.inner_text()
    number.click()
    page.keyboard.press("ControlOrMeta+a")
    page.keyboard.type("1.25e-4")
    page.locator(".interactive h3").first.click()
    _frames(page)
    now = number.inner_text()
    assert now != was and now.replace("\n", "").startswith("12.5"), (was, now)
    _revert(page)
    number.click()
    page.keyboard.press("ControlOrMeta+a")
    page.keyboard.type("1.5e-4")
    page.keyboard.press("Escape")
    _frames(page)
    assert number.inner_text() == was


def test_escape_in_a_bound_drops_it_and_a_click_elsewhere_keeps_it(page, served):
    _, client = served
    assert client.post("/api/project", {"excluded_regions": [[15.0, 16.0]]})[0] == 200
    page.reload()
    page.locator(".pattern .host .u-over").first.wait_for()
    regions = lambda: client.get("/api/project")[1]["doc"]["excluded_regions"]  # noqa: E731
    try:
        bar = _select(page, 15.6, "Excluded region")
        # 1° of 0.005° steps. Drawn after a fit, each channel was counted twice
        assert "\n200 channels" in bar.inner_text()
        box = bar.get_by_role("textbox", name="From")
        box.click()
        page.keyboard.press("ControlOrMeta+a")
        page.keyboard.type("9")
        page.keyboard.press("Escape")
        _frames(page)
        assert box.input_value() == "15.000"
        _btn(bar, "Close").click()
        _frames(page, 20)
        assert regions() == [[15.0, 16.0]]

        bar = _select(page, 15.6, "Excluded region")
        bar.get_by_role("textbox", name="From").click()
        page.keyboard.press("ControlOrMeta+a")
        page.keyboard.type("15.25")
        page.locator(".topbar").click(position={"x": 700, "y": 4})
        for _ in range(60):
            if regions() == [[15.25, 16.0]]:
                break
            _frames(page)
        assert regions() == [[15.25, 16.0]]
    finally:
        assert client.post("/api/project", {"excluded_regions": []})[0] == 200


def _presses(page, slider, key: str = "ArrowRight", n: int = 3) -> list[str]:
    """Focus a slider and press ``key`` ``n`` times, half a second apart, reading
    its value after each. Nothing puts the focus back between them."""
    slider.evaluate("e => { e.scrollIntoView({block: 'center'}); e.focus(); }")
    seen = [slider.input_value()]
    for _ in range(n):
        page.keyboard.press(key)
        page.wait_for_timeout(500)
        seen.append(slider.input_value())
    return seen


def test_every_slider_takes_one_arrow_press_after_another(page, served):
    _, client = served
    background = lambda: client.get("/api/instrument")[1]["instrument"]["background"]  # noqa: E731
    before = client.get("/api/instrument")[1]["instrument"]
    try:
        _graph(page, "Background")
        terms = page.get_by_role("slider", name="Terms", exact=True)
        _see(terms)
        n = len(background()["coefficients"])
        assert _presses(page, terms) == [str(n + k) for k in range(4)]
        assert len(background()["coefficients"]) == n + 3
        # faster than an edit lands: the last value is the one kept
        for _ in range(3):
            page.keyboard.press("ArrowLeft")
        page.wait_for_timeout(1500)
        assert (terms.input_value(), len(background()["coefficients"])) == (str(n), n)

        # a Type chosen by key keeps its button for the next key
        spline = _btn(page.get_by_role("group", name="Type"), "P-spline")
        spline.focus()
        page.keyboard.press("Enter")
        stiffness = page.get_by_role("slider", name="Stiffness", exact=True)
        _see(stiffness)
        assert page.evaluate("document.activeElement.textContent") == "P-spline"
        stops = [int(v) for v in _presses(page, stiffness)]
        assert stops == [stops[0] + k for k in range(4)]

        _graph(page, "Structure")
        view = page.locator("[data-structview]").first
        _see(view)
        page.wait_for_timeout(1500)  # the atoms arrive, and enable the menu's items
        view.click()
        _item(page, "Drawing").first.click()
        for slider in page.locator('.structpop input[type="range"]').all():
            assert len(set(_presses(page, slider))) == 4
        page.keyboard.press("Escape")

        _model(page, "Interactive")
        value = page.locator('.interactive input[type="range"]').first
        assert len(set(_presses(page, value))) == 4
        _revert(page)
    finally:
        assert client.patch("/api/instrument", {"instrument": before})[0] == 200


def _save(page, what: str, path):
    """Save the plot through its right-click menu, to ``path``."""
    box = page.locator(".pattern .host .u-over").first.bounding_box()
    page.mouse.click(box["x"] + box["width"] * 0.6, box["y"] + box["height"] * 0.3, button="right")
    with page.expect_download(timeout=15_000) as got:
        _item(page, what).first.click()
    got.value.save_as(path)
    return path


def test_a_saved_pattern_keeps_its_axis_titles(browser, served, monkeypatch, tmp_path):  # noqa: F811
    Image = pytest.importorskip("PIL.Image")
    curves = GuiSession.result_curves

    def assumed(self):
        out = curves(self)
        out.header["weighted"] = False  # the longest title: its σ is not the file's
        return out

    # the tests above edit the model, which leaves no fit to draw
    assert served[1].post("/api/run", {"kind": "fit"})[0] == 200
    _wait_idle(served[1], timeout=300)
    monkeypatch.setattr(GuiSession, "result_curves", assumed)
    page = _open(browser, served[0])
    try:
        svg = _save(page, "Save as SVG", tmp_path / "plot.svg").read_text(encoding="utf-8")
        png = np.asarray(Image.open(_save(page, "Save as PNG", tmp_path / "plot.png")).convert("L"))
    finally:
        page.close()
    assert "(obs−calc)/σ (Poisson σ)" in svg
    # the strip left of the tick labels holds the two y titles and nothing else
    # over the reflection ticks
    rows = np.flatnonzero((png[:-70, :18] < 140).any(axis=1))
    runs = np.split(rows, np.flatnonzero(np.diff(rows) > 15) + 1)
    assert len(runs) == 2, [(r[0], r[-1]) for r in runs]
    intensity, residual = (run[-1] - run[0] for run in runs)
    assert intensity > 70 and residual > 145, (intensity, residual)
    # and the 2θ title sits under the tick labels
    assert (png[-20:, png.shape[1] // 3:] < 140).any()


def test_a_saved_pattern_names_the_phases_beside_their_ticks(  # noqa: F811
        browser, served, monkeypatch, tmp_path):
    Image = pytest.importorskip("PIL.Image")
    long = "aluminium oxide hydroxide <boehmite> & water, 298 K"
    names = {"phases": ["corundum", long, "Si"]}
    curves = GuiSession.result_curves

    def phases(self):
        out = curves(self)
        [ticks] = out.header["ticks"].values()
        [hkl] = out.header["tick_hkl"].values()
        out.header["ticks"] = {n: ticks for n in names["phases"]}
        out.header["tick_hkl"] = {n: hkl for n in names["phases"]}
        return out

    assert served[1].post("/api/run", {"kind": "fit"})[0] == 200
    _wait_idle(served[1], timeout=300)
    monkeypatch.setattr(GuiSession, "result_curves", phases)

    def pictures(page):
        svg = _save(page, "Save as SVG", tmp_path / "plot.svg").read_text(encoding="utf-8")
        said = page.evaluate("""(text) => {
          const svg = new DOMParser().parseFromString(text, "image/svg+xml").documentElement;
          document.body.append(svg);
          const left = svg.getBoundingClientRect().left;
          const out = [...svg.querySelectorAll('[text-anchor="end"] > text')].map((t) => {
            const b = t.getBoundingClientRect();
            return { name: t.textContent, left: b.left - left, y: b.top + b.height / 2 };
          });
          svg.remove();
          return out; }""", svg)
        return said, Image.open(_save(page, "Save as PNG", tmp_path / "plot.png")).size[0]

    page = _open(browser, served[0])
    try:
        row = page.locator(".gut.row")
        row.nth(1).wait_for()
        screen = page.locator(".pattern .host").bounding_box()["width"]
        said, width = pictures(page)
        assert [n["name"] for n in said] == names["phases"]
        # each name whole, one under the other; the long one widens the picture
        assert min(n["left"] for n in said) >= 0
        assert said[0]["y"] < said[1]["y"] < said[2]["y"]
        assert width > screen + 100
        # a hidden row leaves no name, and the picture is the window's size again
        row.nth(1).click()
        said, width = pictures(page)
        assert [n["name"] for n in said] == ["corundum", "Si"]
        assert width == pytest.approx(screen, abs=1)
        row.nth(1).click()
    finally:
        page.close()


def _select(page, two_theta: float, name: str):
    """Click the plot at ``two_theta`` until the object there shows its bar."""
    over = page.locator(".pattern .host .u-over").first
    bar = page.get_by_role("toolbar", name=name)
    for _ in range(60):
        box = over.bounding_box()
        page.mouse.click(box["x"] + box["width"] * (two_theta - LO) / (HI - LO),
                         box["y"] + box["height"] * 0.5)
        _frames(page)
        if bar.count():
            return bar
    raise AssertionError(f"no {name} bar after a click at {two_theta}")
