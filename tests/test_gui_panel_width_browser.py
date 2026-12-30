"""WP-2378: the model panel opens at the width the project's atom table needs.

The model panel opened at a fixed 785 px. On the fluorapatite example at 1440 x 900 the
atom table's Biso column then ran past the panel's edge at the Reading density, and further
with an atom's U^ij matrix open. The maintainer, 2026-12-18: "uij is going to be quite
rare, factor that in and make your decision." Settled by Claude under that instruction:
the panel opens at the width this project's atom table needs as it first draws, never
narrower than 785 px, and never leaving the graphs less than their floor. A U^ij matrix
counts only where an atom has one, since only there is it drawn. A width the person
dragged, kept in the project, wins.

WP-2388 (the maintainer, 2026-12-19: "default open the parameters panel to a size where
horizontal scrolling is not required if possible") holds the table inside that width
through a page's work: anisotropic atoms on general positions, then a refinement whose
esds widen the numbers.

Each check reads ink against room: the Biso column's text against the right edge of its
scroll box, never ``scrollWidth``. Driven through playwright, which is not a dependency,
so the module skips where the package or a cached chromium is missing, as its siblings
do.
"""

from __future__ import annotations

import pytest

from rietx.gui import GuiSession
from tests.test_gui_layout_browser import _floors_by_density, _frames, _keep_no_edits
from tests.test_gui_server import Client, _start

playwright = pytest.importorskip("playwright")
from playwright.sync_api import sync_playwright  # noqa: E402

from tests.test_watch_browser import _chromium  # noqa: E402

DENSITIES = ["reading", "default", "compact"]
#: The frame's default opening width, `next/Frame.svelte:MODEL_DEFAULT`.
MODEL_DEFAULT = 785
ATOM_ROW = "section.model table.atomtab tbody tr[data-atom]"

#: Each painted frame's model width and whether the atom table was in it,
#: recorded from before the page's first script runs.
FRAMES = """
window.__frames = [];
const tick = () => {
  const m = document.querySelector('section.model');
  const t = document.querySelector('section.model table.atomtab tbody tr[data-atom]');
  window.__frames.push([m ? m.getBoundingClientRect().width : null, !!t,
                        t ? t.querySelector('td.aname').textContent.trim() : null]);
  if (window.__frames.length < 1200) requestAnimationFrame(tick);
};
requestAnimationFrame(tick);
"""

#: The Biso column's ink against its scroll box and the panel, the graphs'
#: width, and whether an atom's U^ij matrix is drawn.
MEASURE = """() => {
  const model = document.querySelector('section.model');
  const box = model.querySelector('.atomsw');
  let ink = -Infinity;
  for (const tr of box.querySelectorAll('table.atomtab tbody tr[data-atom]')) {
    const r = document.createRange();
    r.selectNodeContents(tr.lastElementChild);
    for (const q of r.getClientRects()) ink = Math.max(ink, q.right);
  }
  return {ink, box: box.getBoundingClientRect().right,
          panel: model.getBoundingClientRect().right,
          model: model.getBoundingClientRect().width,
          graphs: document.querySelector('section.graphs').getBoundingClientRect().width,
          matrix: box.querySelectorAll('tr.uij').length};
}"""


def _serve(tmp_path_factory, name: str, *, aniso: bool):
    session = GuiSession(None, state_dir=tmp_path_factory.mktemp(f"{name}-state"))
    httpd = _start(session)
    client = Client(httpd.server_address[1], httpd.key.value)
    status, doc = client.post("/api/examples/open", {"name": "fap"})
    assert status == 200, doc
    if aniso:
        status, out = client.post("/api/structure/aniso", {"path": "phases.0.atoms.CA1", "on": True})
        assert status == 200, out
    return httpd, client


@pytest.fixture(scope="module", params=["plain", "aniso"])
def fap(request, tmp_path_factory):
    """The fluorapatite example, as built, and a copy with one atom made anisotropic."""
    httpd, client = _serve(tmp_path_factory, f"width-{request.param}",
                           aniso=request.param == "aniso")
    try:
        yield request.param, httpd.link, client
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


def _page(browser):
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.errors = []
    page.on("pageerror", lambda exc: page.errors.append(str(exc)))
    page.on("dialog", lambda dialog: dialog.dismiss())
    _keep_no_edits(page)
    page.add_init_script(FRAMES)
    return page


def _open(browser, url: str):
    page = _page(browser)
    page.goto(url)
    page.wait_for_selector(ATOM_ROW)
    page.evaluate("document.fonts.ready")
    _frames(page)
    return page


@pytest.mark.parametrize("density", DENSITIES)
def test_the_atom_table_opens_whole_and_the_graphs_keep_their_floor(browser, fap, density):
    """At first open the Biso column's ink is inside the panel, at every density, with
    and without a U^ij matrix, and the graphs keep at least their floor."""
    variant, url, client = fap
    floors = _floors_by_density()[density]
    status, out = client.post("/api/settings", {"ui": {"density": density}})
    assert status == 200, out
    try:
        page = _open(browser, url)
        assert page.evaluate("document.documentElement.dataset.density") == density
        got = page.evaluate(MEASURE)
        assert (got["matrix"] > 0) == (variant == "aniso"), got
        assert got["ink"] <= got["box"] + 0.5, got
        assert got["ink"] <= got["panel"] + 0.5, got
        assert got["model"] >= MODEL_DEFAULT - 0.5, got
        assert got["graphs"] >= floors["graphs"] - 0.5, (got, floors)
        # the panel took its width in the frame the table first drew in, so
        # no frame showed the table at another width
        frames = page.evaluate("window.__frames")
        drawn = [w for w, table, _ in frames if table]
        assert drawn and max(drawn) - min(drawn) <= 0.5, sorted(set(drawn))
        assert not page.errors, page.errors
        page.close()
    finally:
        client.post("/api/settings", {"ui": {"density": None}})


def _one_width(page) -> float:
    """The panel's width now, having been the only one the atom table was drawn at."""
    _frames(page, 10)
    drawn = [w for w, table, _ in page.evaluate("window.__frames") if table]
    assert drawn and max(drawn) - min(drawn) <= 0.5, sorted(set(drawn))
    return page.evaluate(MEASURE)["model"]


def test_late_fonts_open_the_panel_at_the_same_width(browser, fap):
    """The panel's one measurement waits for the faces the atom table is set in.

    Before, the table was measured in a fallback face whenever it drew first: the
    fluorapatite panel then opened at 804 px instead of 843, and nothing measured it
    again (WP-2378)."""
    _, url, _ = fap
    page = _open(browser, url)
    loaded = _one_width(page)
    page.close()

    page = _page(browser)
    held = []
    page.route("**/fonts/*", lambda route: held.append(route))
    page.goto(url, wait_until="commit")  # a face in flight holds the load event
    page.wait_for_timeout(1500)
    # asked for both the words' face and the numbers', and drew no table without them
    names = " ".join(route.request.url for route in held)
    assert "instrument-sans-latin-wght-normal" in names, names
    assert "ibm-plex-mono-latin-400-normal" in names, names
    assert not any(table for _, table, _ in page.evaluate("window.__frames"))
    page.unroute("**/fonts/*")
    for route in held:
        route.continue_()
    page.wait_for_selector(ATOM_ROW)
    assert _one_width(page) == loaded
    assert not page.errors, page.errors
    page.close()


@pytest.mark.parametrize("fate", ["refused", "hanging"])
def test_a_font_that_never_comes_does_not_keep_the_table_away(browser, fap, fate):
    """A face that fails to load, or whose answer never comes, costs the measurement
    in that face and not the page (WP-2378)."""
    _, url, _ = fap
    page = _page(browser)
    held = []
    page.route("**/fonts/*", (lambda route: route.abort()) if fate == "refused"
               else (lambda route: held.append(route)))
    page.goto(url, wait_until="commit")
    page.wait_for_selector(ATOM_ROW, timeout=15_000)
    _one_width(page)
    assert not page.errors, page.errors
    for route in held:
        route.abort()
    page.close()


def test_the_table_stays_whole_through_anisotropic_atoms_and_a_refinement(
        browser, tmp_path_factory):
    """Every atom made anisotropic, then every position and U^ij refined, on one page:
    the table never needs more than the panel opened with. Before, one atom on a general
    position ran it 480 px over, a round-off U₁₃ of −7e-19 being written with 24 decimal
    places."""
    httpd, client = _serve(tmp_path_factory, "width-aniso", aniso=False)
    need = """() => { const box = document.querySelector('section.model .atomsw');
      return [box.scrollWidth, box.clientWidth]; }"""
    try:
        page = _open(browser, httpd.link)
        opened = page.evaluate(MEASURE)["model"]
        atoms = client.get("/api/structure")[1]["structure"]["phases"][0]["atoms"]
        for atom in atoms:
            assert client.post("/api/structure/aniso",
                               {"path": f"phases.0.atoms.{atom['label']}", "on": True})[0] == 200
        page.wait_for_function(
            "(n) => document.querySelectorAll('tr.uij').length === 3 * n", arg=len(atoms))
        _frames(page)
        wide, room = page.evaluate(need)
        assert wide <= room, (wide, room)
        status, out = client.post("/api/run", {"kind": "stage", "stage": {
            "name": "structure", "turn_on": ["phases.*.scale", "phases.*.atoms.*.dof.*",
                                             "phases.*.atoms.*.adp.*"]}})
        assert status == 200, out
        page.wait_for_function(
            "() => [...document.querySelectorAll('td.pos .tail')].some((t) => t.textContent)",
            timeout=120_000)
        _frames(page)
        wide, room = page.evaluate(need)
        assert wide <= room, (wide, room)
        assert page.evaluate(MEASURE)["model"] == opened
        assert not page.errors, page.errors
        page.close()
    finally:
        httpd.shutdown()


def test_a_dragged_width_wins_over_the_measured_one(browser, tmp_path_factory):
    """A width the person dragged is kept with the project and opens the next page,
    narrower than the table needs or not (gui/CLAUDE.md § Shell and layout)."""
    httpd, client = _serve(tmp_path_factory, "width-dragged", aniso=False)
    url = httpd.link
    client.post("/api/settings", {"ui": {"density": "reading"}})
    try:
        page = _open(browser, url)
        measured = page.evaluate(MEASURE)["model"]
        assert measured > MODEL_DEFAULT, measured
        grip = page.locator("section.model > .grip").bounding_box()
        x, y = grip["x"] + grip["width"] / 2, grip["y"] + grip["height"] / 2
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(x + 50, y, steps=4)
        page.mouse.move(x + 100, y, steps=4)
        page.mouse.up()
        _frames(page)
        dragged = page.evaluate(MEASURE)["model"]
        assert abs(dragged - (measured - 100)) <= 1, (measured, dragged)
        for _ in range(50):
            if client.get("/api/project")[1].get("doc", {}).get("ui", {}).get("side_width"):
                break
            page.wait_for_timeout(100)
        page.close()

        page = _open(browser, url)
        again = page.evaluate(MEASURE)
        assert abs(again["model"] - dragged) <= 1, (dragged, again)
        # the table scrolls sideways under its sticky name column: the person's choice
        assert again["ink"] > again["box"], again

        # a double-click on the grip forgets the kept width and opens at the table's again
        grip = page.locator("section.model > .grip")
        grip.dblclick()
        _frames(page)
        assert abs(page.evaluate(MEASURE)["model"] - measured) <= 1
        assert not page.errors, page.errors
        page.close()
    finally:
        client.post("/api/settings", {"ui": {"density": None}})
        httpd.shutdown()


def test_a_second_project_opens_at_its_own_table_width(browser, tmp_path):
    """Opened from the File menu, the next project's atom table sets the width (WP-2378).

    The run frame named the last project's head until the server's next frame, so
    Parameters loaded the new project at the old head and the shell refused that
    report. The panel stayed at 785 px with fluorapatite's Biso column cut at Reading.
    Here the first project stands past its root node, so the two heads differ.
    """
    from tests.test_gui_server import _project, _wait_idle
    from tests.test_project import _write_xye
    from tests.test_refine_synthetic import synthesize

    session = GuiSession(state_dir=tmp_path / "state")
    session.example_open({"name": "fap"})
    data = _write_xye(tmp_path / "synth.xye", synthesize())
    first = _project(tmp_path / "first.rex", data).path
    session.project_open({"path": str(first)})
    httpd = _start(session)
    client = Client(httpd.server_address[1], httpd.key.value)
    status, run = client.post("/api/run", {"kind": "stage", "stage": {
        "name": "scale", "turn_on": ["phases.*.scale"], "max_iter": 5}})
    assert status == 200, run
    _wait_idle(client)
    assert client.get("/api/history")[1]["head"] != "n0000"
    client.post("/api/settings", {"ui": {"density": "reading"}})
    try:
        page = _open(browser, httpd.link)
        page.locator("header .proj button").first.click()
        page.get_by_role("menuitem", name="Open recent").click()
        page.get_by_role("menuitem", name="fap", exact=True).click()
        page.locator("section.model table.atomtab tbody tr[data-atom]").filter(
            has_text="CA1").first.wait_for()
        _frames(page, 10)
        got = page.evaluate(MEASURE)
        # fluorapatite's table drew at one width only: the shell took its report
        drawn = [w for w, _, name in page.evaluate("window.__frames") if name == "CA1"]
        assert drawn and max(drawn) - min(drawn) <= 0.5, sorted(set(drawn))
        assert got["model"] > MODEL_DEFAULT, got
        assert got["ink"] <= got["box"] + 0.5, got
        assert not page.errors, page.errors
        page.close()
    finally:
        session.close()
        httpd.shutdown()
        httpd.server_close()
