"""⌘Z past the pending edits, on the rebuilt page (WP-2378).

The maintainer's ruling (c) of 2026-12-17: once the pending edits are undone,
⌘Z moves the project back to the parent node of an applied edit, ⇧⌘Z moves it
forward again, and ⌘Z never steps back across a refinement run. At a run the
status bar says so and points to History. Every node stays in the history.
Real key presses, as a person makes them (`gui-checks-use-real-clicks`).
"""

from __future__ import annotations

import time

import pytest

playwright = pytest.importorskip("playwright")

from tests.test_gui_inventory_browser import (  # noqa: E402
    _btn,
    _edit_a_value,
    _frames,
    _open,
    _serve,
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


def test_undo_reaches_an_applied_edit_and_stops_at_the_run(browser, fitted_one):  # noqa: F811
    url, client = fitted_one
    run_node = _head(client)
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
        page.keyboard.press("Meta+z")
        _wait_head(client, run_node)
        _frames(page)
        assert page.locator(".actions .pending").inner_text().strip() == "", \
            "the applied edit came back as a pending one"
        page.wait_for_timeout(1500)

        page.keyboard.press("Meta+Shift+z")
        _wait_head(client, applied)
        page.wait_for_timeout(1500)

        page.keyboard.press("Meta+z")
        _wait_head(client, run_node)
        page.wait_for_timeout(1500)
        # the head is a run's node now: ⌘Z stops, and the status bar says why
        page.keyboard.press("Meta+z")
        note = page.locator("footer.statusbar .run")
        page.wait_for_function(
            "() => document.querySelector('footer.statusbar .run')?.textContent"
            ".includes('Use History to undo past a refinement run.')", timeout=10_000)
        assert "History" in note.inner_text()
        assert _head(client) == run_node, "⌘Z stepped back across the run"
        # nothing was deleted: a step back is a checkout
        assert client.get("/api/history")[1]["n_nodes"] == n_nodes + 1
        assert not page.errors, page.errors
    finally:
        page.close()
