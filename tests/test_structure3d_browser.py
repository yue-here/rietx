"""WP-1462: the structure viewer's WebGL2 renderer, read in chromium.

jsdom has no WebGL, so ``gui/src/next/Structure.test.ts`` asserts the viewer
over a stand-in that records each scene and view (``gui/src/test-gl3d.ts``).
This file asks the browser what it painted, by comparing pictures and counting
inks — never by hashing a screenshot, since a WebGL re-render may differ by a
pixel. It opened the first page's Model tab until the swap, and the Structure
graph since (WP-2378).

Driven through playwright, which is not a dependency, so the module skips where
the package or a cached chromium is missing, as its siblings do.
Headless chromium draws with SwiftShader, a CPU rasteriser.
"""

from __future__ import annotations

import io
import re
import time
from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx.crystallography.cif import structure_from_cif
from rietx.gui import GuiSession
from tests.test_gui_server import _start

playwright = pytest.importorskip("playwright")
imread = pytest.importorskip("matplotlib.image").imread
from playwright.sync_api import sync_playwright  # noqa: E402

from tests.test_gui_layout_browser import _choose  # noqa: E402
from tests.test_watch_browser import _chromium  # noqa: E402

DATA = Path(__file__).parent / "data"

#: the project and the browser are module fixtures every test here shares
pytestmark = pytest.mark.xdist_group("structure3d-browser")


def _serve(tmp_path_factory, cif: str | None, aniso: bool, structure=None):
    """A GUI over one CIF and any pattern: the viewer draws the model and
    never reads the data."""
    from tests.test_project import _write_xye
    from tests.test_refine_synthetic import perturbed_models, synthesize

    data = _write_xye(tmp_path_factory.mktemp("viewer-data") / "synth.xye", synthesize())
    _, instrument = perturbed_models()
    if structure is None:
        structure = structure_from_cif(str(DATA / cif), aniso=aniso)
    project = rx.Project.create(tmp_path_factory.mktemp("viewer") / "phase.rex",
                                pattern=data, instrument=instrument,
                                structure=structure, plan="mccusker_default")
    session = GuiSession(project, state_dir=tmp_path_factory.mktemp("viewer-state"))
    httpd = _start(session)
    try:
        yield httpd.link
    finally:
        httpd.shutdown()


@pytest.fixture(scope="module")
def gui(tmp_path_factory):
    """NAC with the file's anisotropic tensors."""
    yield from _serve(tmp_path_factory, "cod_1000236.cif", aniso=True)


@pytest.fixture(scope="module")
def acridine_gui(tmp_path_factory):
    """Acridine (COD 2242872), whose one-cell drawing closes eight planar
    rings (WP-1548): NAC closes none."""
    yield from _serve(tmp_path_factory, "cod_2242872.cif", aniso=False)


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
    page = browser.new_page(viewport={"width": 1400, "height": 900}, accept_downloads=True)
    errors: list[str] = []
    asked: list[str] = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("request", lambda r: asked.append(r.url))
    page.goto(url)
    page.locator("section.graphs .tabs").get_by_role("tab", name="Structure", exact=True).click()
    # the choice is folded into its menu button where a phase has no atoms
    page.wait_for_selector(".structgraph .choice button:enabled:visible")
    _first_drawing(page)
    page.asked = asked
    yield page
    page.close()
    assert not errors, errors


@pytest.fixture
def page(browser, gui):
    yield from _open(browser, gui)


@pytest.fixture
def acridine_page(browser, acridine_gui):
    yield from _open(browser, acridine_gui)


#: The Structure graph's canvas.
CANVAS = ".structgraph .view canvas"


def _view_menu(page, item: str) -> None:
    """Choose ``item`` from the graph's View menu, opened by a real click on its button."""
    page.locator("[data-structview]").click()
    page.locator('[role=menu][aria-label="View"] [role^=menuitem]', has_text=item).click()


def _mode(page, name: str) -> None:
    """Draw the atoms as ``Balls`` or ``Ellipsoids``. Beside a wide atom table the
    choice is folded into its menu button."""
    _choose(page, "Draw atoms as", name)


def _drawing(page):
    """The Drawing pop-up, opened from the View menu."""
    _view_menu(page, "Drawing…")
    pop = page.get_by_role("dialog", name="Drawing")
    pop.wait_for()
    return pop


def _save_png(page, *, transparent: bool = False):
    """Save the picture through View › Save image…, as a person does."""
    _view_menu(page, "Save image…")
    pop = page.get_by_role("dialog", name="Save image")
    box = pop.get_by_label("Transparent background")
    if box.is_checked() != transparent:
        box.click()
    with page.expect_download() as download:
        pop.get_by_role("button", name="Save", exact=True).click()
    return download.value


def _settle(page, frames: int = 4) -> None:
    """Wait a few animation frames, which is when a paint has happened."""
    page.evaluate("n => new Promise(r => { const f = k => k ? requestAnimationFrame(() => f(k - 1)) : r(); f(n); })",
                  frames)


#: a runaway guard, never a timer (``tests/CLAUDE.md`` § Budgets in tests):
#: the canvas is drawn at the first look on a quiet machine, in 0.2 s
FIRST_DRAWING_GUARD_S = 30.0


def _first_drawing(page) -> None:
    """Wait until the canvas shows a drawing.

    The key is in the page before the GPU process has put the first frame on
    screen, and four animation frames were not always enough on a loaded
    machine: the first row read a blank canvas in ten or more runs and passed
    alone (WP-2413).  A viewer that never draws runs out the guard, and
    ``test_the_viewer_draws_the_structure...`` says so.
    """
    _settle(page)
    stop = time.monotonic() + FIRST_DRAWING_GUARD_S
    while _drawn(_picture(page)) <= DRAWN_FRACTION and time.monotonic() < stop:
        page.wait_for_timeout(100)


def _centre(page) -> tuple[float, float]:
    """The canvas's centre in the viewport, scrolled into view first: in a
    narrow window the model pane stacks and the viewer sits below the fold,
    where a screenshot still finds it and the mouse does not."""
    canvas = page.locator(CANVAS)
    canvas.scroll_into_view_if_needed()
    box = canvas.bounding_box()
    return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2


def _picture(page) -> np.ndarray:
    """The canvas as the page shows it, RGB floats in 0..1."""
    png = page.locator(CANVAS).screenshot()
    return np.asarray(imread(io.BytesIO(png)), dtype=float)[..., :3]


#: the share of the canvas a drawn structure covers at least; NAC covers 0.155
DRAWN_FRACTION = 0.05


def _drawn(picture: np.ndarray) -> float:
    """The fraction of the canvas that is not its background (the corner pixel)."""
    return float((np.abs(picture - picture[0, 0]).sum(axis=2) > 0.06).mean())


def _dark_green(picture: np.ndarray) -> int:
    """Pixels in the ring ink a fluorine wears: green-dominant and dark."""
    r, g, b = picture[..., 0], picture[..., 1], picture[..., 2]
    return int(((g < 0.30) & (g > 1.6 * r) & (g > 1.6 * b)).sum())


def test_the_viewer_draws_the_structure_and_asks_for_no_plotly(page):
    assert _drawn(_picture(page)) > DRAWN_FRACTION
    assert not [url for url in page.asked if "plotly" in url]


def test_a_redraw_keeps_the_view_the_user_rotated_to(page):
    x, y = _centre(page)
    page.mouse.move(x, y)
    page.mouse.down()
    for k in range(1, 16):
        page.mouse.move(x + 6 * k, y + 2 * k)
    page.mouse.up()
    _settle(page)
    rotated = _picture(page)
    # a round trip through the other mode rebuilds the scene twice
    _mode(page, "Ellipsoids")
    _settle(page)
    _mode(page, "Balls")
    _settle(page)
    back = _picture(page)
    assert np.abs(back - rotated).mean() < 0.002
    # …and the drag did move the picture, or the comparison proves nothing
    _view_menu(page, "Reset view")
    _settle(page)
    assert np.abs(_picture(page) - rotated).mean() > 0.01


def test_an_anisotropic_site_shows_its_principal_ellipses(page):
    # four times the 50 % surface and zoomed in, so a ring is pixels wide
    _mode(page, "Ellipsoids")
    pop = _drawing(page)
    size = pop.locator('input[type="range"][max="4"]')
    size.evaluate("el => { el.value = '4'; el.dispatchEvent(new Event('input', { bubbles: true })); }")
    pop.get_by_role("button", name="Done", exact=True).click()
    page.mouse.move(*_centre(page))
    page.mouse.wheel(0, -600)
    _settle(page)
    rings = _dark_green(_picture(page))
    # the same picture in ball mode wears no ring ink
    _mode(page, "Balls")
    _settle(page)
    # measured 18 104 against 675 in headless chromium (SwiftShader)
    assert rings > 2000
    assert _dark_green(_picture(page)) < rings / 10


def test_the_polyhedra_are_painted_and_give_way_to_their_switch(page, tmp_path):
    """WP-1466: NAC's AlF₆ octahedra are drawn by default in ball mode.

    jsdom sees only the scene the viewer hands over, so a face pass that
    painted nothing would pass every vitest.  The screen cannot tell either:
    the switch also moves the edges and the sticks the faces replace, and
    with the faces' alpha forced to 0 the picture still changed by 1.42
    levels against 2.86.  What only a face makes is a **translucent** pixel
    in the transparent export, where the background is nothing: the switch
    added 61 347 of them (1.15 % of 5.3 Mpx) and, faces broken, 1 400.
    """
    # a checkbox after the species since round 3's note 8 (#2370)
    switch = page.get_by_role("group", name="Polyhedra").get_by_role(
        "checkbox", name="Polyhedra", exact=True)

    def translucent(name: str) -> tuple[int, int]:
        _save_png(page, transparent=True).save_as(tmp_path / name)
        alpha = np.asarray(imread(tmp_path / name), dtype=float)[..., 3]
        return int(((alpha > 0.3) & (alpha < 0.9)).sum()), alpha.size

    drawn = _picture(page)
    faces, size = translucent("on.png")
    switch.click()
    _settle(page)
    bare, _ = translucent("off.png")
    switch.click()
    _settle(page)
    assert faces - bare > 0.003 * size
    # and the switch gives the picture back as it was
    assert float(np.abs(drawn - _picture(page)).mean() * 255) < 0.5


def test_the_atoms_switch_off_and_the_polyhedra_stay(page, tmp_path):
    """Yue, 2026-12-18: "structure viewer: are the atoms toggle-able? aside
    from balls or ellipsoids, we should also be able to switch them on/off."
    An Atoms box heads the species in the key. Clearing it takes the balls
    away, so the picture changes, and leaves NAC's AlF₆ faces painted: the
    transparent export keeps at least the translucent pixels it had, since
    no ball covers a face any more."""
    switch = page.get_by_role("group", name="Atoms").get_by_role(
        "checkbox", name="Atoms", exact=True)
    assert switch.is_checked()

    def translucent(name: str) -> int:
        _save_png(page, transparent=True).save_as(tmp_path / name)
        alpha = np.asarray(imread(tmp_path / name), dtype=float)[..., 3]
        return int(((alpha > 0.3) & (alpha < 0.9)).sum())

    drawn = _picture(page)
    faces = translucent("on.png")
    switch.click()
    _settle(page)
    assert not switch.is_checked()
    bare = _picture(page)
    kept = translucent("off.png")
    switch.click()
    _settle(page)
    assert float(np.abs(drawn - bare).mean() * 255) > 2.0
    assert kept >= faces
    assert float(np.abs(drawn - _picture(page)).mean() * 255) < 0.5


#: The mean difference, in 8-bit levels, between the viewer's canvas and the
#: Python renderer's picture of the same scene and view (WP-1470).  Measured
#: 1.06 in three runs (headless chromium, SwiftShader, 507 × 300 canvas), 86 %
#: of it on edges; a one-row misalignment of the two scored 4.49.  The bar is
#: about twice the measurement, which that misalignment fails.
PARITY_LEVELS = 2.0


@pytest.mark.parametrize("case", ["plain", "depth-cued", "planar-rings", "occluded"])
def test_the_python_renderer_draws_the_viewers_picture(request, case):
    """WP-1470: one scene and one view drawn by both renderers, and WP-1548's
    depth cue and filled planar rings drawn by both, ticked in the drawer and
    asked of ``draw``.  The rings are acridine's, NAC closing none.  WP-1538's
    ambient occlusion too: the GUI's depth maps against ``occlusion_maps``.

    The Python side takes the GUI's framing (``gui_frame``: its zoom-1 fit
    and centre) and the canvas's clear colour, and the DOM letters are hidden
    on the page, since their font is the browser's.  What is left differs
    where the two antialias: 4 samples a pixel here against MSAA with
    alpha-to-coverage there, and a ring's smoothstep against a threshold.
    """
    from rietx.gui import structure3d as s3
    from rietx.viz.figure3d import raster, rings
    from rietx.viz.figure3d import scene as sc
    from rietx.viz.figure3d.render import _png, gui_frame

    depth_cue, planar = case == "depth-cued", case == "planar-rings"
    occluded = case == "occluded"
    page = request.getfixturevalue("acridine_page" if planar else "page")
    cif, aniso = ("cod_2242872.cif", False) if planar else ("cod_1000236.cif", True)
    page.add_style_tag(content=".structgraph .letters { display: none; }")
    if depth_cue or planar or occluded:
        pop = _drawing(page)
        pop.get_by_label("Depth cue" if depth_cue else "Fill planar rings" if planar
                         else "Ambient occlusion").check()
        # the pop-up sits over the canvas; close it again
        pop.get_by_role("button", name="Done", exact=True).click()
    page.mouse.move(0, 0)
    _settle(page)
    css_w, css_h, width, height = page.locator(CANVAS).evaluate(
        "c => [c.clientWidth, c.clientHeight, c.width, c.height]")
    # the canvas's box can sit at a fractional CSS position, where the
    # element's screenshot gains a row on the side the canvas is not painted;
    # chromium paints it at the rounded position, so clip exactly that
    canvas = page.locator(CANVAS)
    canvas.scroll_into_view_if_needed()
    box = canvas.bounding_box()
    png = page.screenshot(clip={"x": round(box["x"]), "y": round(box["y"]),
                                "width": width, "height": height})
    shown = np.asarray(imread(io.BytesIO(png)), dtype=float)[..., :3]
    accent = page.evaluate("getComputedStyle(document.body).getPropertyValue('--accent').trim()")
    geometry = s3.build(structure_from_cif(str(DATA / cif), aniso=aniso))
    fills = rings.ring_fills(geometry) if planar else ()
    scene = sc.build_scene(geometry, "ball", polyhedra=sc.shown_polyhedra(geometry, True),
                           cell=accent, fills=fills)
    rotation = np.asarray(sc.opening_view()).reshape(3, 3)
    frame = gui_frame(scene, rotation, width, height, css_w)
    ground = tuple(float(v) for v in shown[0, 0])
    fog = None
    if depth_cue:
        span = sc.fog_span(scene, sc.opening_view())
        shift = float(rotation[2] @ np.asarray(scene["center"]))
        fog = (span[0] + shift, span[1] + shift, sc.LOOK["fog_max"], ground)
    maps = raster.occlusion_maps(scene) if occluded else None
    ours = raster.draw(scene, rotation, frame, supersample=4, background=ground, fog=fog,
                       occlusion=maps)
    out = Path(__file__).parent / "output" / "figure3d"
    out.mkdir(parents=True, exist_ok=True)
    tag = {"plain": "", "depth-cued": "_cued", "planar-rings": "_rings",
           "occluded": "_occluded"}[case]
    _png(out / f"parity_python{tag}.png", ours, None)
    theirs = np.concatenate([np.round(shown * 255), np.full(shown.shape[:2] + (1,), 255)],
                            axis=-1).astype(np.uint8)
    _png(out / f"parity_gui{tag}.png", theirs, None)
    assert shown.shape[:2] == (height, width) == (css_h, css_w)
    levels = float(np.abs(ours[..., :3] / 255 - shown).mean() * 255)
    print(f"parity{tag}: canvas {css_w}x{css_h} css px, mean |Δ| {levels:.2f} levels")
    assert levels < PARITY_LEVELS
    if depth_cue:
        # the fog moves the whole canvas by less than the bar above, most of it
        # being background, so ask also that the viewer fogged: over the drawn
        # pixels it is nearer Python's fogged picture than its plain one
        # (measured 5.9 against 13.8 levels, WP-1548)
        plain = raster.draw(scene, rotation, frame, supersample=4, background=ground)
        ink = np.abs(plain[..., :3] / 255 - plain[0, 0, :3] / 255).sum(axis=2) > 0.06
        near = float(np.abs(ours[..., :3] / 255 - shown)[ink].mean() * 255)
        far = float(np.abs(plain[..., :3] / 255 - shown)[ink].mean() * 255)
        assert near < 0.5 * far, (near, far)
    if occluded:
        # likewise the occlusion, away from the edges the two antialias
        # differently (where the plain pictures already differ): where it
        # moved Python's picture the viewer is nearer the occluded picture,
        # and darkened as much.  Measured 1.5 against 11.6 levels, and 11.97
        # levels of darkening on both sides (WP-1538)
        pop = _drawing(page)
        pop.get_by_label("Ambient occlusion").uncheck()
        pop.get_by_role("button", name="Done", exact=True).click()
        page.mouse.move(0, 0)
        _settle(page)
        canvas.scroll_into_view_if_needed()
        box = canvas.bounding_box()
        bare_png = page.screenshot(clip={"x": round(box["x"]), "y": round(box["y"]),
                                         "width": width, "height": height})
        bare_shown = np.asarray(imread(io.BytesIO(bare_png)), dtype=float)[..., :3]
        plain = raster.draw(scene, rotation, frame, supersample=4, background=ground)
        plain = plain[..., :3] / 255
        moved = np.abs(ours[..., :3] / 255 - plain).sum(axis=2) > 0.06
        moved &= np.abs(bare_shown - plain).sum(axis=2) <= 0.06
        assert moved.sum() > 1000
        near = float(np.abs(ours[..., :3] / 255 - shown)[moved].mean() * 255)
        far = float(np.abs(plain - shown)[moved].mean() * 255)
        ours_dark = float((plain - ours[..., :3] / 255)[moved].mean() * 255)
        theirs_dark = float((bare_shown - shown)[moved].mean() * 255)
        print(f"parity{tag}: over the occluded pixels {near:.1f} against {far:.1f} levels; "
              f"darkened {ours_dark:.2f} here, {theirs_dark:.2f} there")
        assert near < 0.3 * far, (near, far)
        assert abs(theirs_dark - ours_dark) < 0.1 * ours_dark, (ours_dark, theirs_dark)
    if planar:
        # likewise the rings: where filling them moved Python's picture, the
        # viewer is nearer the filled picture than the bare one
        bare = raster.draw({**scene, "faces": [f for f in scene["faces"]
                                               if f["kind"] == "polyhedron"]},
                           rotation, frame, supersample=4, background=ground)
        moved = np.abs(ours[..., :3] / 255 - bare[..., :3] / 255).sum(axis=2) > 0.06
        assert moved.sum() > 100
        near = float(np.abs(ours[..., :3] / 255 - shown)[moved].mean() * 255)
        far = float(np.abs(bare[..., :3] / 255 - shown)[moved].mean() * 255)
        print(f"parity{tag}: over the fills {near:.1f} against {far:.1f} levels")
        assert near < 0.5 * far, (near, far)


def test_refused_occlusion_maps_are_said_and_asked_for_again(page):
    """WP-1538: a GPU with no room for the 64 MB of depth maps leaves the
    picture as it was and says so, and ticking the box again asks again.  The
    refusal is planted: ``texStorage3D`` allocates nothing and ``getError``
    answers ``OUT_OF_MEMORY``.

    Ticking the box draws the scene again, and a redraw rounds a few pixels the
    other way: up to 105 of 400 000 by 1 level of 255 on Windows, with no refusal
    planted too.  The occlusion itself moves 47 000 pixels by up to 65."""
    canvas = page.locator(CANVAS)

    def picture() -> np.ndarray:
        return np.asarray(imread(io.BytesIO(canvas.screenshot())), dtype=float)[..., :3]

    def tick(on: bool) -> np.ndarray:
        pop = _drawing(page)
        pop.get_by_label("Ambient occlusion").set_checked(on)
        pop.get_by_role("button", name="Done", exact=True).click()
        page.mouse.move(0, 0)
        _settle(page)
        return picture()

    canvas.evaluate("""c => {
        const gl = c.getContext("webgl2");
        let refused = false;
        gl.texStorage3D = () => { refused = true; };
        gl.getError = () => {
            if (refused) { refused = false; return gl.OUT_OF_MEMORY; }
            return WebGL2RenderingContext.prototype.getError.call(gl);
        };
    }""")
    plain = picture()
    refused = tick(True)
    assert np.abs(refused - plain).max() < 2.5 / 255
    page.get_by_role("button", name="Show the console", exact=True).click()
    said = page.get_by_text("drawn without ambient occlusion")
    said.first.wait_for()
    assert said.count() == 1
    page.get_by_role("button", name="Hide the console", exact=True).click()
    _settle(page)
    canvas.evaluate("""c => {
        const gl = c.getContext("webgl2");
        delete gl.texStorage3D;
        delete gl.getError;
    }""")
    tick(False)
    shaded = tick(True)
    assert (plain - shaded).mean() > 0.002                 # the retry drew it


def _rasterised(browser, path: Path) -> np.ndarray:
    """An SVG file as chromium draws it, one CSS pixel to one of its units, 8-bit
    RGB.  A figure states its size in inches at 300 dpi, so a copy in pixels is
    what is drawn; a bare scene is already in pixels."""
    text = path.read_text(encoding="utf-8")
    w, h = (int(v) for v in re.search(r'viewBox="0 0 (\d+) (\d+)"', text).groups())
    text = re.sub(r'width="[\d.]+in" height="[\d.]+in"', f'width="{w}" height="{h}"', text,
                  count=1)
    path = path.with_name("in_pixels.svg")
    path.write_text(text, encoding="utf-8")
    page = browser.new_page(viewport={"width": w, "height": h})
    try:
        page.goto(path.resolve().as_uri())
        return np.round(np.asarray(imread(io.BytesIO(page.screenshot())))[..., :3] * 255)
    finally:
        page.close()


#: The mean difference in 8-bit levels between the SVG as chromium draws it
#: and the PNG at 16 samples a pixel, worst of the corpus's 21 phases, 500 px
#: (WP-1536, chromium 1259, macOS): balls 1.64 (median 0.86), with polyhedra
#: 1.30 (0.80), ellipsoids 2.28 (0.98), all three grossular.  The PNG at its
#: default 4 samples is 1.48, 1.02 and 2.06 from the same pictures, so what is
#: left is mostly how edges antialias.  Before issue #1614's repairs the
#: three scored 4.05, 3.84 and 2.61, and each bar is set to fail that.
SVG_PARITY_LEVELS = {"ball": 2.2, "polyhedra": 1.8, "ellipsoid": 2.5}


@pytest.mark.parametrize("name", list(SVG_PARITY_LEVELS))
def test_the_svg_is_the_pngs_picture_on_every_measured_phase(browser, tmp_path, name):
    """The 21 phases of ``polyhedra_phases.json``, the vector file against the
    picture; the three furthest apart are written side by side, the PNG on the
    left and three times the difference on the right."""
    from rietx.viz import render_structure
    from rietx.viz.figure3d.render import _png
    from tests.test_structure3d import MEASURED, measured

    kw = {"mode": "ellipsoid"} if name == "ellipsoid" else {"polyhedra": name == "polyhedra"}
    rows = []
    for row in MEASURED:
        path = tmp_path / "phase.svg"
        fig = render_structure(measured(row), size=500, supersample=4, path=path, **kw)
        png, svg = fig.image[..., :3].astype(float), _rasterised(browser, path)
        assert svg.shape == png.shape
        off = np.abs(svg - png)
        rows.append((float(off.mean()), row["name"], np.concatenate(
            [png, svg, 255 - np.clip(3 * off, 0, 255)], axis=1)))
    rows.sort(key=lambda r: -r[0])
    out = Path(__file__).parent / "output" / "figure3d"
    out.mkdir(parents=True, exist_ok=True)
    for k, (_, _, picture) in enumerate(rows[:3]):
        rgba = np.concatenate([picture, np.full(picture.shape[:2] + (1,), 255.0)], axis=-1)
        _png(out / f"svg_parity_{name}_{k + 1}.png", rgba.astype(np.uint8), None)
    print(f"svg parity {name}: " + ", ".join(f"{n} {v:.2f}" for v, n, _ in rows))
    assert rows[0][0] < SVG_PARITY_LEVELS[name]


@pytest.mark.parametrize("sign", [1.0, -1.0], ids=["behind", "in-front"])
def test_a_bond_crossing_a_ball_is_drawn_on_its_own_side(browser, tmp_path, sign):
    """WP-1470's crossing fault, read off the pixels: where the red bond
    passes the grey ball it is hidden behind it, or drawn over it."""
    from rietx.viz.figure3d import raster, vector
    from tests.test_render_structure import _crossing

    scene, geo = _crossing(sign)
    frame = raster.Frame(width=300, height=300, x0=-3.0, y0=3.0, ppa=50.0, px_scale=1.0)
    items = vector.joined(vector.display_list(scene, geo, np.eye(3), frame))
    path = tmp_path / "crossing.svg"
    path.write_text(vector.svg(items, frame, background=(1.0, 1.0, 1.0)), encoding="utf-8")
    shown = _rasterised(browser, path)
    # along the bond's axis, over the ball's 30 px radius and clear of its rim
    across = shown[149:151, 124:176]
    red = (across[..., 0] > 2.0 * across[..., 1]).mean()
    assert red == (0.0 if sign > 0 else 1.0)
    beside = shown[149:151, 200:230]
    assert (beside[..., 0] > 2.0 * beside[..., 1]).all()


def test_the_png_is_rendered_again_at_3000_pixels(page, tmp_path):
    path = tmp_path / "structure.png"
    _save_png(page).save_as(path)
    image = np.asarray(imread(path), dtype=float)[..., :3]
    assert max(image.shape[:2]) == 3000
    assert _drawn(image) > 0.02


@pytest.fixture(scope="module")
def cell_only_gui(tmp_path_factory):
    """A cell typed with no atoms, whose one stored atom is a placeholder."""
    from rietx.schemas.structure import lebail_scaffold

    yield from _serve(tmp_path_factory, None, aniso=False, structure=lebail_scaffold(
        "R -3 c", (4.7591, 4.7591, 12.9918, 90, 90, 120), name="corundum"))


def test_a_cell_only_phase_is_the_bare_cell(browser, cell_only_gui):
    """The frame alone is drawn, the title line says why, and the view still
    turns and still takes ellipsoids (WP-2004)."""
    opened = _open(browser, cell_only_gui)
    page = next(opened)
    title = page.locator(".structgraph .gtitle")
    note = title.get_by_text("No atoms", exact=True)
    inside = """(e) => { const t = e.closest('.gtitle').getBoundingClientRect(), n = e.getBoundingClientRect();
      return n.left >= t.left && n.right <= t.right + 0.5; }"""
    assert note.evaluate(inside)
    assert page.locator(".structgraph .key").count() == 0
    first = _picture(page)
    assert (first < 0.9).any()
    page.get_by_title("Look straight down c").click()
    _settle(page)
    assert (_picture(page) != first).any()
    _mode(page, "Ellipsoids")
    _settle(page)
    with pytest.raises(StopIteration):
        next(opened)
