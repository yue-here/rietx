"""⌘Z past the pending edits, on the rebuilt page (WP-2378).

The maintainer's ruling (b) of 2026-12-17, which replaced (c): once the
pending edits are undone, ⌘Z moves the project back to the node before an
applied edit or a refinement run, and ⇧⌘Z moves it forward again. A run made
in the page is one step. Every node stays in the history. Real clicks and key
presses, as a person makes them (`gui-checks-use-real-clicks`).
"""

from __future__ import annotations

import re
import time
from pathlib import Path

import numpy as np
import pytest

playwright = pytest.importorskip("playwright")

from tests.test_gui_edit_in_flight_browser import _retype_line  # noqa: E402
from tests.test_gui_inventory_browser import (  # noqa: E402
    CHANGED_PIXELS,
    _bottom,
    _btn,
    _changed,
    _edit_a_value,
    _frames,
    _item,
    _model,
    _open,
    _over,
    _picture,
    _run_answered,
    _serve,
    _until,
    _wait_idle,
    browser,  # noqa: F401 - the shared fixture
)
from tests.test_gui_server import _packed  # noqa: E402

pytestmark = pytest.mark.xdist_group("gui-undo")


@pytest.fixture(scope="module")
def fitted_one(tmp_path_factory):
    """One phase, the default plan run once: the head is a run's node."""
    httpd, client = _serve(tmp_path_factory, "undo-fitted", phases=1, region=False,
                           fit={"kind": "fit"})
    try:
        yield httpd.link, client
    finally:
        httpd.shutdown()


def _head(client) -> str:
    return client.get("/api/project")[1]["head"]


def _wait_head(client, want: str, timeout: float = 30.0) -> None:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if _head(client) == want:
            return
        time.sleep(0.1)
    raise AssertionError(f"the head is {_head(client)}, not {want}")


def _parent(client, node: str) -> str:
    nodes = client.get("/api/history")[1]["nodes"]
    return next(n for n in nodes if n["id"] == node)["parents"][0]


def test_undo_steps_back_across_an_applied_edit_and_a_run(browser, fitted_one):  # noqa: F811
    url, client = fitted_one
    run_node = _head(client)
    before_run = _parent(client, run_node)
    n_nodes = client.get("/api/history")[1]["n_nodes"]
    page = _open(browser, url)
    try:
        _edit_a_value(page)
        _btn(page.locator(".actions"), "Apply").click()
        end = time.monotonic() + 15
        while _head(client) == run_node and time.monotonic() < end:
            time.sleep(0.1)
        applied = _head(client)
        assert applied != run_node, "Apply made no node"
        # ⌘Z waits while an Apply is in flight, as a person's press would be
        # dropped then: wait until the bar has nothing pending, and for the
        # run frame, which reports the new head within a second
        page.wait_for_function(
            "() => (document.querySelector('.actions .pending')?.textContent ?? '').trim() === ''",
            timeout=20_000)
        page.wait_for_timeout(2000)

        page.mouse.click(5, 450)
        page.keyboard.press("ControlOrMeta+z")
        _wait_head(client, run_node)
        _frames(page)
        assert page.locator(".actions .pending").inner_text().strip() == "", \
            "the applied edit came back as a pending one"
        page.wait_for_timeout(1500)

        page.keyboard.press("ControlOrMeta+Shift+z")
        _wait_head(client, applied)
        page.wait_for_timeout(1500)

        page.keyboard.press("ControlOrMeta+z")
        _wait_head(client, run_node)
        page.wait_for_timeout(1500)
        # the head is a run's node, made before the page loaded: ⌘Z walks
        # the tree across it to its parent, and ⇧⌘Z comes back
        page.keyboard.press("ControlOrMeta+z")
        _wait_head(client, before_run)
        page.wait_for_timeout(1500)
        assert "History" not in page.locator("footer.statusbar .run").inner_text()
        page.keyboard.press("ControlOrMeta+Shift+z")
        _wait_head(client, run_node)
        # nothing was deleted: a step back is a checkout
        assert client.get("/api/history")[1]["n_nodes"] == n_nodes + 1
        assert not page.errors, page.errors
    finally:
        page.close()


def test_undo_takes_a_run_made_in_the_page_back_in_one_step(browser, fitted_one):  # noqa: F811
    url, client = fitted_one
    # from the root, so the staged plan runs every stage: from a fitted
    # node it runs one warm refit
    nodes = client.get("/api/history")[1]["nodes"]
    start = next(n["id"] for n in nodes if n["kind"] == "root")
    assert client.post("/api/history/checkout", {"node_id": start})[0] == 200
    n_nodes = len(nodes)
    page = _open(browser, url)
    try:
        # the staged plan: a run of several stages, each its own node
        with _run_answered(page):
            page.locator(".actions button.plan").click()
        _wait_idle(client)
        ran = _head(client)
        made = client.get("/api/history")[1]["n_nodes"] - n_nodes
        assert ran != start and made > 1, f"the run made {made} nodes"
        # the run frame reports the run's end within a second
        page.wait_for_timeout(2000)

        page.mouse.click(5, 450)
        page.keyboard.press("ControlOrMeta+z")
        _wait_head(client, start)
        page.wait_for_timeout(1500)
        page.keyboard.press("ControlOrMeta+Shift+z")
        _wait_head(client, ran)
        assert client.get("/api/history")[1]["n_nodes"] == n_nodes + made
        assert not page.errors, page.errors
    finally:
        page.close()


def test_undo_leaves_the_model_alone_while_a_run_is_on_its_way(browser, fitted_one):  # noqa: F811
    """⌘Z between the press on Refine and the server's having the run would move
    the run's start back under it. The request is held here, so the press is
    sure to land between the two."""
    url, client = fitted_one
    start = _head(client)
    page = _open(browser, url)
    try:
        held = []
        page.route("**/api/run", held.append)
        _btn(page, "Refine ticked").click()
        end = time.monotonic() + 10
        while not held and time.monotonic() < end:
            page.wait_for_timeout(50)
        moves = []
        page.on("request", lambda r: moves.append(r.url) if "checkout" in r.url else None)
        page.keyboard.press("ControlOrMeta+z")
        page.wait_for_timeout(500)
        assert not moves and _head(client) == start
        with _run_answered(page):
            held[0].continue_()
        _wait_idle(client)
        ran = _head(client)
        assert ran != start
        # the run frame reports the run's end within a second
        page.wait_for_timeout(2000)
        page.keyboard.press("ControlOrMeta+z")
        _wait_head(client, start)
        assert not page.errors, page.errors
    finally:
        page.close()


def _history(page) -> None:
    """The History tab's Table, which has a row for each step."""
    _model(page, "History")
    page.get_by_role("group", name="History view").get_by_role("button", name="Table").click()


def _restore(page, node: str) -> None:
    page.locator(f'section.model tr[data-node="{node}"]').get_by_role(
        "button", name="Restore", exact=True).click()


def _curve_is(page, client, node: str, word: str) -> bytes:
    """The graph draws ``node``'s own curve under ``word``: read under the
    pointer at the strongest calculated channel, against the curve the history
    computes for that node by itself. Returns the plot's picture."""
    page.wait_for_function(
        "w => document.querySelector('.pattern .gtitle b')?.textContent === w", arg=word, timeout=15_000)
    own = _packed(client, f"/api/history/curves?node={node}").arrays
    tt, y = np.asarray(own["two_theta"]), np.asarray(own["y_calc"])
    over, box = _over(page)
    lo, hi = (client.get("/api/project")[1]["data"]["two_theta_range"])
    at = tt[int(np.argmax(y))]
    page.mouse.move(box["x"] + box["width"] * (at - lo) / (hi - lo), box["y"] + box["height"] * 0.8)
    _frames(page)
    read = page.locator("footer.statusbar .ro")
    said = {read.nth(i).get_attribute("data-id"): read.nth(i).inner_text() for i in range(read.count())}
    # the pointer lands on a pixel, which holds a few channels
    theta = float(re.search(r"[\d.]+", said["pos"].replace("2θ", ""))[0])
    near = y[np.abs(tt - theta) < 2 * np.median(np.diff(tt))]
    value = float(re.search(r"[\d.]+$", said["calc"].strip())[0])
    assert said["calc"].startswith(word), said
    assert np.min(np.abs(near - value)) <= 0.5, (said, near)
    page.mouse.move(5, 5)
    _frames(page)
    return _picture(page, ".pattern .host")


@pytest.fixture
def edited(tmp_path_factory):
    """A run's node, then a node that only edited a value, and the head there."""
    httpd, client = _serve(tmp_path_factory, "undo-edited", phases=1, region=False,
                           fit={"kind": "fit"})
    fit = _head(client)
    a = next(r["value"] for r in client.get("/api/params")[1]["parameters"]
             if r["path"] == "phases.0.cell.a")
    assert client.patch("/api/params", {"values": {"phases.0.cell.a": a * 1.002}})[0] == 200
    try:
        yield httpd.link, client, fit, _head(client)
    finally:
        httpd.shutdown()


def test_restore_draws_the_step_it_lands_on(browser, edited):  # noqa: F811
    """A fitted step is drawn as its fit, and a step that only edited a value as
    a curve calculated there, under a name that claims no fit (WP-2406)."""
    url, client, fit, edit = edited
    page = _open(browser, url)

    def restore(node: str) -> None:
        _restore(page, node)
        _wait_head(client, node)

    try:
        _history(page)
        restore(fit)
        fitted = _curve_is(page, client, fit, "Last fit")
        restore(edit)
        calculated = _curve_is(page, client, edit, "Current values")
        assert _changed(fitted, calculated) > CHANGED_PIXELS
        # no part of the longer name is cut in the key
        cut = page.locator(".legend .key .t").evaluate_all(
            "els => els.filter(e => { const r = document.createRange(); r.selectNodeContents(e);"
            " return r.getBoundingClientRect().width > e.getBoundingClientRect().width + 0.5; })"
            ".map(e => e.textContent)")
        assert not cut, cut
        assert not page.errors, page.errors
    finally:
        page.close()


def test_restore_offers_the_fits_html_report(browser, edited, monkeypatch):  # noqa: F811
    """At a fitted step moved to, ``Export`` offers it; at a step no fit gave,
    the entry is refused and says why (WP-1990)."""
    url, client, fit, edit = edited
    # the dialog writes beside the project, and the server writes only under the
    # home folder or its own (WP-1205). A temporary folder is in neither but on Windows
    monkeypatch.chdir(Path(client.get("/api/project")[1]["path"]).parent)
    page = _open(browser, url)

    def entry_at(node: str):
        _restore(page, node)
        _wait_head(client, node)
        _curve_is(page, client, node, "Last fit" if node == fit else "Current values")
        page.locator("header .fm-name").click()
        _item(page, "Export").first.hover()
        item = _item(page, "Fit report (HTML)").first
        item.wait_for(state="visible")
        return item

    try:
        _history(page)
        entry_at(fit).click()
        dialog = page.get_by_role("dialog", name=re.compile(r"^Export"))
        dialog.wait_for(state="visible")
        with page.expect_response(re.compile(r"/api/export/html")) as answer:
            dialog.get_by_role("button", name="Export", exact=True).click()
        assert answer.value.status == 200, answer.value.text()
        dialog.wait_for(state="hidden")
        refused = entry_at(edit)
        assert not refused.is_enabled()
        assert refused.get_attribute("title") == "Run a fit first"
        assert not page.errors, page.errors
    finally:
        page.close()


def test_an_apply_leaves_no_curve_called_current_values(browser, edited):  # noqa: F811
    """An Apply moves the values and keeps the curve on screen, so a curve no
    fit gave is then named by the step it was drawn for (WP-2406)."""
    url, client, fit, edit = edited
    # a page opened here has no curve: a checkout draws the step
    assert client.post("/api/history/checkout", {"node_id": edit})[0] == 200
    page = _open(browser, url)
    named = "w => document.querySelector('.pattern .gtitle b')?.textContent === w"
    try:
        page.wait_for_function(named, arg="Current values", timeout=15_000)
        _edit_a_value(page)
        _btn(page.locator(".actions"), "Apply").click()
        page.wait_for_function(named, arg=f"Step {edit}", timeout=15_000)
        assert _head(client) != edit
        assert not page.errors, page.errors
    finally:
        page.close()


def test_undo_and_redo_draw_the_step_they_land_on(browser, edited):  # noqa: F811
    url, client, fit, edit = edited
    page = _open(browser, url)
    try:
        page.wait_for_timeout(1500)
        page.mouse.click(5, 450)
        page.keyboard.press("ControlOrMeta+z")
        _wait_head(client, fit)
        fitted = _curve_is(page, client, fit, "Last fit")
        page.keyboard.press("ControlOrMeta+Shift+z")
        _wait_head(client, edit)
        calculated = _curve_is(page, client, edit, "Current values")
        assert _changed(fitted, calculated) > CHANGED_PIXELS

        # presses faster than the curves are drawn: none is lost
        back = _parent(client, _parent(client, fit))
        for _ in range(3):
            page.keyboard.press("ControlOrMeta+z")
        _wait_head(client, back)
        page.wait_for_timeout(1500)
        assert _head(client) == back
        _curve_is(page, client, back, "Last fit" if _fitted(client, back) else "Current values")
        assert not page.errors, page.errors
    finally:
        page.close()


def _fitted(client, node: str) -> bool:
    nodes = client.get("/api/history")[1]["nodes"]
    return next(n for n in nodes if n["id"] == node)["kind"] == "stage"


def _regions(client) -> list:
    return client.get("/api/project")[1]["doc"]["excluded_regions"]


def _wait_regions(client, want: list, timeout: float = 30.0) -> None:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if _regions(client) == want:
            return
        time.sleep(0.1)
    raise AssertionError(f"the regions are {_regions(client)}, not {want}")


def test_a_step_brings_its_regions_and_undo_takes_one_thing_at_a_time(
        browser, tmp_path_factory):  # noqa: F811
    """Fit A, exclude a region, fit B (WP-1990).  ⌘Z takes back the fit alone,
    then the exclusion, and ⇧⌘Z puts each back.  Restore on A or B brings
    that step's own regions, and the status bar and the Console say so."""
    httpd, client = _serve(tmp_path_factory, "undo-regions", phases=1, region=False,
                           fit={"kind": "fit"})
    try:
        a = _head(client)
        page = _open(browser, httpd.link)
        page.locator('.pattern [aria-label="View"]').first.click()
        _item(page, "Exclude a region").click()
        box = page.locator(".pattern .host .u-over").first.bounding_box()
        y = box["y"] + box["height"] * 0.4
        page.mouse.move(box["x"] + box["width"] * 0.5, y)
        page.mouse.down()
        page.mouse.move(box["x"] + box["width"] * 0.55, y, steps=6)
        page.mouse.move(box["x"] + box["width"] * 0.6, y, steps=6)
        page.mouse.up()
        page.wait_for_function("() => /fitted over other channels/.test("
                               "document.querySelector('.pattern .gtitle').textContent)")
        out = _regions(client)
        assert len(out) == 1
        with _run_answered(page):
            page.locator(".actions button.refine").first.click()
        _wait_idle(client)
        b = _head(client)
        assert b != a
        title = page.locator(".pattern .gtitle")

        page.mouse.click(5, 450)
        page.keyboard.press("ControlOrMeta+z")
        _wait_head(client, a)
        assert _regions(client) == out                  # the fit alone
        page.keyboard.press("ControlOrMeta+z")
        _wait_regions(client, [])
        assert _head(client) == a
        page.keyboard.press("ControlOrMeta+Shift+z")
        _wait_regions(client, out)
        page.keyboard.press("ControlOrMeta+Shift+z")
        _wait_head(client, b)
        assert _regions(client) == out

        _history(page)
        for node, want, words in ((a, [], "Excluded regions put back: none."),
                                  (b, out, "Excluded regions put back: ")):
            _restore(page, node)
            _wait_head(client, node)
            _wait_regions(client, want)
            page.wait_for_function(
                "(words) => document.querySelector('footer.statusbar').textContent"
                ".includes(words)", arg=words)
            _until(page, lambda: "other channels" not in title.inner_text(),
                   "the step's fit is drawn as if over other channels")
        _bottom(page, "Console")
        assert "# Excluded regions put back: none." in page.locator("section.bottom").inner_text()
        assert not page.errors
        page.close()
    finally:
        httpd.shutdown()


def test_deleting_an_atom_says_what_went_with_it(browser, tmp_path_factory):  # noqa: F811
    """The tie dropped with the atom is named in the status bar and, under the
    call, in the Console; the sentence reached the server's stderr alone."""
    httpd, client = _serve(tmp_path_factory, "undo-delete", phases=1, region=False)
    page = None
    try:
        kept, lost = (a["label"] for a in client.get("/api/structure")[1][
            "structure"]["phases"][0]["atoms"])
        tie = f"phases.0.atoms.{kept}.biso"
        assert client.patch("/api/params", {
            "ties": {tie: f"= phases.0.atoms.{lost}.biso"}})[0] == 200
        page = _open(browser, httpd.link)
        _bottom(page, "Console")
        page.locator("table.atomtab tr[data-atom]").nth(1).click(button="right")
        _item(page, "Delete").click()
        page.wait_for_function(
            "(t) => document.querySelector('footer.statusbar .run').textContent.includes(t)", arg=tie)
        lines = page.locator("section.console").inner_text()
        assert lines.index("del structure.phases[0].atoms[1]") < lines.index(tie)
        assert not page.errors, page.errors
    finally:
        if page:
            page.close()
        httpd.shutdown()


def test_an_applied_edit_leaves_the_curve_and_the_menu_says_why_it_is_not_a_file(
        browser, tmp_path_factory):  # noqa: F811
    """The same edit from the Parameters tab and from the Text tab: the curve
    stays, named the last fit, and Export gives the server's own refusal."""
    httpd, client = _serve(tmp_path_factory, "undo-edited", phases=1, region=False,
                           fit={"kind": "stage", "stage": {
                               "name": "scale", "turn_on": ["phases.*.scale"], "max_iter": 5}})
    page = None
    try:
        fit = _head(client)
        for tab in ("Parameters", "Text"):
            assert client.post("/api/history/checkout", {"node_id": fit})[0] == 200
            page = _open(browser, httpd.link)
            title = page.locator(".pattern").filter(has_text="Last fit")
            title.wait_for()
            if tab == "Parameters":
                _edit_a_value(page)
            else:
                _model(page, "Text")
                _retype_line(page, page.locator(".cm-line", has_text="gauss_strain"),
                             "gauss_strain 0.0004")
            _btn(page.locator(".actions"), "Apply").click()
            end = time.monotonic() + 15
            while _head(client) == fit and time.monotonic() < end:
                time.sleep(0.1)
            assert _head(client) != fit, f"{tab}: nothing was applied"
            said = client.post("/api/export/cif", {})[1]["error"]["message"]
            page.wait_for_timeout(1500)
            assert title.is_visible(), f"{tab}: the curve went"
            page.locator("button.fm-name").click()
            _item(page, "Export").click()
            row = _item(page, "Refined structure")
            assert row.first.is_disabled() and fit in said
            assert row.first.get_attribute("title").lower() == said.lower(), tab
            assert not page.errors, page.errors
            page.close()
    finally:
        if page and not page.is_closed():
            page.close()
        httpd.shutdown()
