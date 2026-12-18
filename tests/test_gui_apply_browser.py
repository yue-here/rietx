"""WP-2248: the Parameters Apply lands whole or not at all, by real clicks, on both pages.

The Apply used to send ``PATCH /api/params`` and then one
``POST /api/structure/position`` per moved atom. A position the site could not
reach was refused after the values had landed, so the history gained a node the
person did not get whole. Each test types a Biso and a coordinate the way a
person does, at ``/next`` and on today's page, and presses Apply: a position
off the atom's site leaves the head, the history and the Biso as they were,
and a reachable one lands with the Biso. Every click is a mouse click and every
key a keyboard press (gui-checks-use-real-clicks).

Driven through playwright, which is not a dependency, so the module skips where
the package or a cached chromium is missing. That includes CI.
"""

from __future__ import annotations

import pytest

from tests.test_gui_layout_browser import _frames, _keep_no_edits, _serve

playwright = pytest.importorskip("playwright")
from playwright.sync_api import sync_playwright  # noqa: E402

from tests.test_watch_browser import _chromium  # noqa: E402

BISO = "phases.0.atoms.1.biso"
X1 = "phases.0.atoms.2"


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        try:
            handle = p.chromium.launch(executable_path=_chromium() or None)
        except Exception as exc:  # noqa: BLE001 - any launch failure is a skip
            pytest.skip(f"no chromium to drive: {exc}")
        yield handle
        handle.close()


@pytest.fixture
def served(tmp_path_factory):
    """A fitted project of its own with X1 on Pm-3m's body diagonal (8g), which
    moves only along [1 1 1]."""
    httpd, client = _serve(tmp_path_factory, "apply")
    structure = client.get("/api/structure")[1]["structure"]
    structure["phases"][0]["atoms"].append(
        {"label": "X1", "species": "B", "x": {"value": 0.3},
         "y": {"value": 0.3}, "z": {"value": 0.3}})
    assert client.patch("/api/structure", {"structure": structure})[0] == 200
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}/", client
    finally:
        httpd.shutdown()


def _open(browser, url: str, page_name: str):
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.errors = []
    page.on("pageerror", lambda exc: page.errors.append(str(exc)))
    _keep_no_edits(page)
    page.goto(url + page_name)
    page.wait_for_selector(".actions")
    page.evaluate("document.fonts.ready")
    _frames(page)
    page.locator("section.model .tabs button, .tabs button",
                 has_text="Parameters").first.click()
    page.locator(f'.params [data-path="{BISO}"]').first.wait_for()
    _frames(page)
    return page


def _type(page, path: str, text: str) -> None:
    """Click a value, type over it and press Enter, as a person edits one."""
    cell = page.locator(f'.params [data-path="{path}"]').first
    cell.evaluate("e => e.scrollIntoView({block: 'center'})")
    cell.click()
    page.locator("input.editor").wait_for()
    page.keyboard.press("ControlOrMeta+a")
    page.keyboard.type(text)
    page.keyboard.press("Enter")
    _frames(page)


def _apply(page) -> None:
    page.locator(".actions").get_by_role("button", name="Apply", exact=True).click()
    _frames(page, 6)


def _state(client) -> tuple:
    rows = {r["path"]: r["value"] for r in client.get("/api/params")[1]["parameters"]}
    history = client.get("/api/history")[1]
    return (history.get("head"), len(history["nodes"]), rows[BISO],
            [rows[f"{X1}.{axis}"] for axis in "xyz"])


@pytest.mark.parametrize("page_name", ["next", ""], ids=["next", "today"])
def test_a_refused_position_applies_nothing_and_a_reachable_one_lands_whole(
        browser, served, page_name):
    url, client = served
    page = _open(browser, url, page_name)
    before = _state(client)

    # x alone leaves the [1 1 1] line, so the site refuses the position
    _type(page, BISO, "0.77")
    _type(page, f"{X1}.x", "0.31")
    _apply(page)
    page.get_by_text(f"{X1} moves only along [1 1 1]").first.wait_for()
    assert _state(client) == before
    assert "pending" in page.locator(".actions").text_content()

    # on the line it lands, with the Biso, as two nodes
    _type(page, f"{X1}.y", "0.31")
    _type(page, f"{X1}.z", "0.31")
    _apply(page)
    page.wait_for_function(
        "() => !document.querySelector('.actions').textContent.includes('pending')")
    head, n, biso, xyz = _state(client)
    assert head != before[0] and n == before[1] + 2
    assert biso == 0.77
    assert xyz == pytest.approx([0.31, 0.31, 0.31], abs=1e-12)
    assert not page.errors, page.errors
    page.close()
