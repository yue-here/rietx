"""WP-2378, round-3 review (shell): four of Yue's notes of 2026-12-18, read with real clicks.

- 2, New project: "Choose a pattern file button is a button within a box. Do we
  need both? Also, choose a pattern file is written twice ... are the text
  fields for project consistent with our other text field formats?"
- 7, Background: "The total reads ± 3 ESD, but band drawn is indicated at X1.
  What does that mean? Can the user adjust the ESD?"
- 30, Plan menu and History: "It's almost impossible to see the difference
  between the heading and the actual plans. Can we use structural elements
  instead to separate them out? In the history graph view, I don't like how
  the orange line highlight touches the graph node."
- 47, export dialog: "I don't like how the program selection bar extends far
  beyond the text ... Instead of not exported, should we say cannot be
  exported? The text blocks below is still quite difficult to parse."

Each check measures what the page drew, since jsdom has no layout. Driven
through playwright, which is not a dependency, so the module skips where the
package or a cached chromium is missing, as its siblings do.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from rietx.gui import GuiSession
from tests.test_gui_layout_browser import _keep_choosers, _keep_no_edits
from tests.test_gui_server import Client, _start, pattern_file  # noqa: F401 - a fixture

playwright = pytest.importorskip("playwright")
from playwright.sync_api import sync_playwright  # noqa: E402

from tests.test_watch_browser import _chromium  # noqa: E402


@pytest.fixture(scope="module")
def served(tmp_path_factory):
    """fap, opened, never fitted, with one saved plan so the Plan menu has two groups."""
    session = GuiSession(state_dir=tmp_path_factory.mktemp("shell-marks"))
    session.example_open({"name": "fap"})
    httpd = _start(session)
    client = Client(httpd.server_address[1], httpd.key.value)
    plan = client.get("/api/plan")[1]["plan"]
    status, _ = client.post("/api/plans/saved", {"name": "My plan", "plan": plan})
    assert status == 200
    # an unfitted project ticks nothing (WP-2341), and the band is a ticked background's
    status, _ = client.patch("/api/params", {"vary": {"instrument.background.*": True}})
    assert status == 200
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(executable_path=_chromium() or None)
        except Exception as exc:  # noqa: BLE001 - any launch failure is a skip
            pytest.skip(f"no chromium to drive: {exc}")
        yield browser, httpd
        browser.close()
    httpd.shutdown()
    session.close()


@pytest.fixture
def page(served):
    browser, httpd = served
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    errors: list[str] = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("dialog", lambda dialog: dialog.dismiss())
    _keep_no_edits(page)
    _keep_choosers(page)
    page.goto(httpd.link)
    page.wait_for_selector("section.model .tabs button")
    yield page
    page.close()
    assert not errors, errors


def _file_menu(page):
    page.locator("header.topbar button", has_text="fap").first.click()


def _box(locator) -> dict:
    box = locator.bounding_box()
    assert box is not None
    return box


def _style(locator, prop: str) -> str:
    return locator.evaluate(f"(el) => getComputedStyle(el).{prop}")


def test_new_project_asks_for_the_pattern_once_in_one_box(page):
    _file_menu(page)
    page.get_by_role("menuitem", name="New project…").first.click()
    dialog = page.get_by_role("dialog", name="New project")
    slot = dialog.locator("label.slot")
    slot.wait_for()
    # one control, saying it once: no button inside the box, no footer line
    assert dialog.inner_text().count("Choose a pattern file") == 1
    assert slot.locator("button, .file").count() == 0
    create = dialog.get_by_role("button", name="Create project", exact=True)
    assert create.is_disabled()
    assert create.get_attribute("title") == "Choose a pattern file."
    # the whole dashed box takes the click: a person's click near its corner
    # opens the file chooser
    box = _box(slot)
    with page.expect_file_chooser() as chooser:
        page.mouse.click(box["x"] + 12, box["y"] + box["height"] - 8)
    assert chooser.value is not None

    # the Name and Where fields are drawn as the page's other fields: the
    # Parameters filter box's rule and radius, a button's height
    name = dialog.get_by_role("textbox").first
    browse = dialog.get_by_role("button", name="Browse…", exact=True)
    assert abs(_box(name)["height"] - _box(browse)["height"]) < 0.5
    filter_box = page.locator(".qrow input").first
    for prop in ("borderTopColor", "borderTopWidth", "borderTopLeftRadius", "fontFamily"):
        assert _style(name, prop) == _style(filter_box, prop), prop
    page.keyboard.press("Escape")


def test_a_capillary_takes_an_anode_or_a_custom_wavelength(page, pattern_file):  # noqa: F811
    """Yue, 2026-12-28: "a custom wave length should be allowed" (WP-2369)."""
    _file_menu(page)
    page.get_by_role("menuitem", name="New project…").first.click()
    dialog = page.get_by_role("dialog", name="New project")
    with page.expect_file_chooser() as chooser:
        dialog.locator("label.slot").click()
    chooser.value.set_files(str(pattern_file))
    dialog.locator(".spark").wait_for()
    dialog.get_by_role("button", name="Change…").click()
    dialog.get_by_label("Geometry").select_option("debye_scherrer")

    anode = dialog.locator("label.fld", has_text="Radiation").locator("select")
    wavelength = dialog.locator("label.fld", has_text="Wavelength").locator("input")
    create = dialog.get_by_role("button", name="Create project", exact=True)
    drawn = [text.strip() for text in anode.locator("option").all_inner_texts()]
    assert drawn[:4] == ["Cu Kα1/Kα2 (1.54059, 1.54443 Å)", "Cu Kα1 (1.54059 Å)",
                         "Custom wavelength", "Mo Kα1/Kα2 (0.70932, 0.71361 Å)"], drawn
    # the names Python takes stay the values, and none of them is drawn
    assert not [text for text in drawn if "Ka" in text], drawn
    assert anode.input_value() == "" and wavelength.is_visible() and create.is_disabled()

    anode.focus()
    page.keyboard.type("Cu K")  # a closed list takes what is typed
    assert anode.input_value() == "CuKa"
    wavelength.wait_for(state="detached")
    assert dialog.get_by_text("Debye-Scherrer, Cu Kα1/Kα2").is_visible()
    assert create.is_enabled()

    anode.select_option(label="Custom wavelength")
    wavelength.fill("0.4139")
    assert dialog.get_by_text("Debye-Scherrer, λ 0.4139 Å").is_visible()
    dialog.get_by_role("button", name="Cancel").click()


def test_the_background_graph_has_no_title_and_one_plus_minus(page):
    """Yue, 2026-12-18: "drop the title completely, since it's aleady in the
    tab. Can we drop the +- in the band size too? looks cluttered. Either use
    it once or not at all." The ± is written once, before the choices, and
    the choices still say they are esd half-widths."""
    page.locator("section.graphs .tabs").get_by_role("tab", name="Background", exact=True).click()
    band = page.get_by_role("group", name="Band", exact=True)
    band.locator("button:not([disabled])").first.wait_for()
    head = page.locator(".bggraph .ghead")
    assert "Background" not in head.inner_text()
    assert page.locator(".bggraph .gtitle").inner_text().strip() == ""
    labels = [b.strip() for b in band.get_by_role("button").all_inner_texts()]
    assert labels == ["3", "15", "60"]
    words = band.locator("xpath=..")
    assert " ".join(words.inner_text().split()) == "Band ± 3 15 60 esd"
    assert words.inner_text().count("±") == 1
    for label in ("±15 esd", "±60 esd", "±3 esd"):
        band.get_by_role("button", name=label, exact=True).click()
        assert band.get_by_role("button", name=label, exact=True).get_attribute("aria-pressed") == "true"
    # at 1440 × 900 the title line's controls sit inside it, nothing cut
    hbox = head.bounding_box()
    for el in head.locator(".gctl > *").all():
        box = el.bounding_box()
        assert box["x"] >= hbox["x"] and box["x"] + box["width"] <= hbox["x"] + hbox["width"] + 0.5


def test_the_plan_menu_parts_its_groups_by_a_rule(page):
    page.locator("section.model .tabs [role=tab]").filter(has_text="Plan").first.click()
    page.locator("section[aria-label=plan] header button.mbtn").first.click()
    menu = page.get_by_role("menu")
    saved = menu.get_by_role("group", name="Saved plans", exact=True)
    builtin = menu.get_by_role("group", name="Built-in plans", exact=True)
    builtin.get_by_role("menuitemradio").first.wait_for()
    # the first group opens the menu with no rule; the second carries one,
    # drawn, above its heading
    assert saved.locator(".sep").count() == 0
    rule = builtin.locator(".sep")
    assert rule.count() == 1
    heading = builtin.locator(".heading")
    assert _box(rule)["height"] >= 1
    assert _box(rule)["y"] + _box(rule)["height"] <= _box(heading)["y"]
    # each heading is set out from its rows: its words start left of the labels
    for group in (saved, builtin):
        words = group.locator(".heading")
        label = group.get_by_role("menuitemradio").first.locator(".label")
        assert _box(words)["x"] + 8 <= _box(label)["x"]
    page.keyboard.press("Escape")


def test_the_history_node_stands_clear_of_its_rows_edge(page):
    page.get_by_role("tab", name="History").first.click()
    page.get_by_role("group", name="History view").get_by_role("button", name="Graph").click()
    row = page.locator(".feed.graph > .row.cur")
    row.wait_for()
    # the current row's ground begins at its left edge, and its dot is the largest
    node = _box(page.locator(".rails circle[r='4.5']"))
    assert node["x"] - _box(row)["x"] >= 9, (_box(row), node)


def test_the_export_dialog_leads_with_what_is_lost(page):
    _file_menu(page)
    page.get_by_role("menuitem", name="Export").first.hover()
    page.get_by_role("menuitem", name="For another program…").first.click()
    dialog = page.get_by_role("dialog", name="Export for another program")
    dialog.get_by_role("radio", name="FullProf", exact=True).click()
    lost = dialog.locator("section.carry h3")
    lost.wait_for()
    assert lost.inner_text() == "Cannot be exported:"
    # the program choice ends at its last option, not at the dialog's edge
    track = dialog.get_by_role("radiogroup", name="Program")
    last = track.get_by_role("radio").last
    assert _box(track)["x"] + _box(track)["width"] - (_box(last)["x"] + _box(last)["width"]) < 4
    name = dialog.get_by_role("textbox").first
    assert _box(track)["width"] < _box(name)["width"] - 40
    # each line names the setting; one left out says nothing more, and a
    # group's name is set apart from its settings by the muted ink
    items = dialog.locator("section.carry li")
    assert items.count() >= 1
    assert not any("not exported" in text for text in items.all_inner_texts())
    group = dialog.locator("section.carry h4").first
    assert _style(group, "color") != _style(items.first.locator("span").first, "color")
    # within a group a setting left out wholly comes before one stated in part
    for ul in dialog.locator("section.carry ul").all():
        partial = [li.locator(".muted").count() > 0 for li in ul.locator("li").all()]
        assert partial == sorted(partial), partial
    dialog.get_by_role("button", name="Cancel", exact=True).click()


#: What makes a dialog field one drawing (`textfield`, next/next.css)
FIELD_LOOK = ("borderTopColor", "borderTopWidth", "borderTopLeftRadius", "height", "paddingLeft")


def test_every_dialog_field_takes_the_new_project_fields_drawing(page):
    """Settled by Claude under Yue's note 2 and the convention rule (2026-12-18):
    every text field in a dialog or a small form takes New project's one
    drawing. Each dialog is opened with real clicks, and each field it shows
    is read against New project's Name field."""
    _file_menu(page)
    page.get_by_role("menuitem", name="New project…").first.click()
    dialog = page.get_by_role("dialog", name="New project")
    name = dialog.get_by_role("textbox").first
    name.wait_for()
    want = {prop: _style(name, prop) for prop in FIELD_LOOK}
    page.keyboard.press("Escape")
    dialog.wait_for(state="detached")
    bad: list[str] = []

    def check(where: str, fields) -> None:
        fields.first.wait_for()
        for i in range(fields.count()):
            got = {prop: _style(fields.nth(i), prop) for prop in FIELD_LOOK}
            bad.extend(f"{where} #{i} {p}: {got[p]} != {want[p]}" for p in FIELD_LOOK
                       if got[p] != want[p])

    def close(locator) -> None:
        page.keyboard.press("Escape")
        locator.first.wait_for(state="detached")

    model_tab = page.locator("section.model .tabs [role=tab]")
    model_tab.filter(has_text="Plan").first.click()
    page.locator("section[aria-label=plan] header button.mbtn").first.click()
    page.get_by_role("menuitem", name="Plan settings…").first.click()
    form = page.locator('form[aria-label="Plan settings"]')
    check("Plan settings", form.locator("input"))
    close(form)

    model_tab.filter(has_text="Parameters").first.click()
    page.locator('section.model button[aria-label="Instrument actions"]').first.click()
    page.get_by_role("menuitem", name="Source and geometry…").first.click()
    fields = page.locator(".fld input")
    check("instrument", fields)
    close(fields)

    phase = 'section.model button[aria-label="fluorapatite actions"]'
    page.locator("section.model .band button.sgb").first.click()
    field = page.get_by_role("combobox", name="Space group")
    check("space group", field)
    close(field)

    page.locator(phase).first.click()
    page.get_by_role("menuitem", name="Rename…").first.click()
    ask = page.locator("form.ask")
    check("Rename…", ask.locator("input"))
    close(ask)

    _file_menu(page)
    page.get_by_role("menuitem", name="Save a copy…").first.click()
    page.get_by_role("button", name="Browse…", exact=True).first.click()
    browse = page.get_by_role("dialog", name="browse the filesystem")
    check("folder", browse.locator("input"))
    # beside a long path the pick button keeps its words on one line: it
    # neither shrinks nor wraps, and the path wraps instead. Read off the
    # computed style, since how long a path squeezes it depends on the machine
    use = browse.get_by_role("button", name="Use this directory", exact=True)
    assert (_style(use, "flexShrink"), _style(use, "whiteSpace")) == ("0", "nowrap")
    page.keyboard.press("Escape")
    browse.wait_for(state="detached")
    page.keyboard.press("Escape")
    assert not bad, "\n".join(bad)


def test_the_folder_list_draws_rows_not_boxes(page):
    """Yue, 2026-12-18: "for choose a folder, does every existing folder get a
    edge-connected rounded rectangle? this feels inconsistent with our
    aesthetics." Each folder is a row as the start screen's Recent list draws
    one: no rule round it, no ground at rest, the hover ground under the
    pointer."""
    _file_menu(page)
    page.get_by_role("menuitem", name="Save a copy…").first.click()
    page.get_by_role("button", name="Browse…", exact=True).first.click()
    browse = page.get_by_role("dialog", name="browse the filesystem")
    browse.get_by_role("button", name="Home", exact=True).click()
    # the listing the dialog opened on draws rows of its own, so wait for the
    # home folder's before counting them (on Windows the old one was still up)
    page.wait_for_function(
        "(h) => document.querySelector('[aria-label=\"browse the filesystem\"] input')"
        "?.value === h", arg=str(Path.home().resolve()))
    rows = browse.locator("ul li button")
    rows.first.wait_for()
    assert rows.count() >= 2
    for i in range(min(rows.count(), 4)):
        row = rows.nth(i)
        assert _style(row, "borderTopWidth") == "0px", row.inner_text()
        assert _style(row, "backgroundColor") == "rgba(0, 0, 0, 0)", row.inner_text()
    # the hover ground appears under a real pointer, and only on that row
    box = _box(rows.nth(1))
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.wait_for_timeout(100)
    assert _style(rows.nth(1), "backgroundColor") != "rgba(0, 0, 0, 0)"
    assert _style(rows.nth(0), "backgroundColor") == "rgba(0, 0, 0, 0)"
    # a click on a row still goes into the folder
    name = rows.nth(1).inner_text().strip().rstrip("/")
    rows.nth(1).click()
    page.wait_for_function(
        "(n) => document.querySelector('[aria-label=\"browse the filesystem\"] input')"
        "?.value.split(/[\\\\/]/).pop() === n", arg=name)
    page.keyboard.press("Escape")
    browse.wait_for(state="detached")
    page.keyboard.press("Escape")


def test_the_formula_names_write_an_instrument_value_short(page, served):
    """Yue, 2026-12-18 ("go on all", answering round 3's item 54 question):
    the formula popover's name list writes an instrument value by the short
    name the reader already takes, `geometry.sample_displacement` for
    `instrument.geometry.sample_displacement`. Every short name the list shows
    is one the server's reader resolves back to its path, and fluorapatite's
    popover then fits: inside the window, no name or words cut."""
    _browser, httpd = served
    client = Client(httpd.server_address[1], httpd.key.value)
    rows = client.get("/api/params")[1]["parameters"]
    instrument = [r["path"] for r in rows if r["path"].startswith("instrument.")
                  and r["refinable"] and ".background." not in r["path"]]
    assert instrument
    cell = page.locator("section.model button.ink[data-path='phases.0.cell.a']")
    cell.scroll_into_view_if_needed()
    page.wait_for_timeout(900)
    cell.click()
    page.locator("#value-popover").get_by_role("button", name="Use a formula", exact=True).click()
    names = page.locator("#formula-names .name .nm")
    names.first.wait_for()
    shown = names.all_inner_texts()
    assert not [n for n in shown if n.startswith("instrument.")], shown
    for path in instrument:
        short = path[len("instrument."):]
        assert short in shown, (short, shown)
        # the server's reader takes the short name back to the path; the
        # offset keeps the trial cell inside its bounds
        status, reading = client.post("/api/params/formula",
                                      {"path": "phases.0.cell.a", "formula": f"= {short} + 9.4"})
        assert status == 200, reading
        assert reading["terms"] == {path: 1.0}, reading
    cut = page.locator("#formula-names").evaluate("""(list) => [...list.querySelectorAll('.nm, .what')]
      .filter((e) => e.scrollWidth > e.clientWidth + 0.5).map((e) => e.textContent)""")
    assert not cut, cut
    box = _box(page.locator("#value-popover"))
    view = page.viewport_size
    assert 0 <= box["x"] and box["x"] + box["width"] <= view["width"], box
    assert 0 <= box["y"] and box["y"] + box["height"] <= view["height"], box
    em = float(_style(page.locator("#value-popover"), "fontSize").removesuffix("px"))
    # measured 48.9em with the full paths (round 3); about 42em expected now
    print(f"fluorapatite formula popover: {box['width'] / em:.1f}em")
    assert box["width"] / em < 46, box["width"] / em
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")
