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

import pytest

playwright = pytest.importorskip("playwright")

from tests.test_gui_inventory_browser import (  # noqa: E402
    _btn,
    _edit_a_value,
    _frames,
    _open,
    _run_answered,
    _serve,
    _wait_idle,
    browser,  # noqa: F401 - the shared fixture
)

pytestmark = pytest.mark.xdist_group("gui-undo")


@pytest.fixture(scope="module")
def fitted_one(tmp_path_factory):
    """One phase, the default plan run once: the head is a run's node."""
    httpd, client = _serve(tmp_path_factory, "undo-fitted", phases=1, region=False,
                           fit={"kind": "fit"})
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}/", client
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
        page.get_by_role("group", name="Refine").get_by_role(
            "button", name=re.compile(r"^Staged")).click()
        with _run_answered(page):
            _btn(page, "Refine").click()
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
        _btn(page, "Refine").click()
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
