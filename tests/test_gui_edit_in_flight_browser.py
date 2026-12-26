"""An edit made, or a step taken, while a request is on its way (WP-2378).

An Apply takes some tens of milliseconds and a person goes on editing. Each panel
used to empty its pending edits when the answer came, the ones made since the
request included, and nothing said so. And a click that moves the head could land
between a run's request and the server's answer, which moved the run's start.

The request is held here, so each edit is sure to fall inside that interval. Every
click is a mouse click and every key a keyboard press
(gui-checks-use-real-clicks). Driven through playwright, so the module skips where
it or a chromium is missing. That includes CI.
"""

from __future__ import annotations

import re

import pytest

playwright = pytest.importorskip("playwright")

from tests.test_gui_inventory_browser import (  # noqa: E402
    STAGE_NAMES,
    _bottom,
    _btn,
    _frames,
    _item,
    _model,
    _open,
    _plan,
    _see,
    _serve,
    _step,
    _wait_idle,
    _workflow,
    browser,  # noqa: F401 - the shared fixture
)
from tests.test_gui_layout_browser import _retype_line  # noqa: E402

pytestmark = pytest.mark.xdist_group("gui-in-flight")

BISO = "phases.0.atoms.La.biso"
OTHER = "phases.0.atoms.B.biso"
STRAIN = "phases.0.gauss_strain"


@pytest.fixture(scope="module")
def served(tmp_path_factory):
    httpd, client = _serve(tmp_path_factory, "in-flight", phases=1, region=False,
                           fit={"kind": "fit"})
    try:
        yield httpd.link, client
    finally:
        httpd.shutdown()


@pytest.fixture
def page(browser, served):  # noqa: F811
    page = _open(browser, served[0])
    yield page
    page.unroute_all(behavior="ignoreErrors")
    errors = page.errors
    page.close()
    _wait_idle(served[1])
    assert not errors, errors


class Held:
    """The next request to ``path``, held. With ``answered`` the server has done
    the work and only its answer waits, so the stream may report it first."""

    def __init__(self, page, path: str, method: str, *, answered: bool, only=lambda _r: True):
        self.page, self.path, self.answered = page, path, answered
        self.route = self.response = None

        def handle(route):
            r = route.request
            if self.route is not None or r.method != method or not only(r):
                return route.fallback()
            if answered:
                self.response = route.fetch()
            self.route = route
        self.handle = handle
        page.route(path, handle)

    def wait(self) -> None:
        for _ in range(200):
            if self.route is not None:
                break
            self.page.wait_for_timeout(50)
        assert self.route is not None, f"no request to {self.path}"
        if self.answered:
            self.page.wait_for_timeout(1500)  # the stream reports the head
        _frames(self.page)

    def release(self) -> None:
        if self.answered:
            self.route.fulfill(response=self.response)
        else:
            self.route.continue_()


def _apply(page) -> None:
    _btn(page.locator(".actions"), "Apply").click()


def _pending(page) -> str:
    return page.locator(".actions .pending").inner_text().strip()


def _wait_pending(page, text: str) -> None:
    page.wait_for_function(
        "t => (document.querySelector('.actions .pending')?.textContent ?? '').trim() === t",
        arg=text, timeout=15_000)
    _frames(page)


def _type(page, path: str, text: str) -> None:
    cell = page.locator(f'.params button[data-path="{path}"]').first
    cell.evaluate("e => e.scrollIntoView({block: 'center'})")
    cell.click()
    page.locator("input.editor").wait_for()
    page.keyboard.press("ControlOrMeta+a")
    page.keyboard.type(text)
    page.keyboard.press("Enter")
    _frames(page)


def _rows(client) -> dict:
    return {r["path"]: r for r in client.get("/api/params")[1]["parameters"]}


def _value(client, path: str) -> float:
    return _rows(client)[path]["value"]


def _head(client) -> str:
    return client.get("/api/project")[1]["head"]


def _console(page) -> str:
    _bottom(page, "Console")
    return page.locator("section.bottom").inner_text()


@pytest.mark.parametrize("answered", [False, True])
def test_a_value_typed_during_an_apply_stays_pending(page, served, answered):
    client = served[1]
    _model(page, "Parameters")
    was, other = _value(client, BISO), _value(client, OTHER)
    first, second = round(was + 0.11, 3), round(other + 0.13, 3)
    start = _head(client)
    _type(page, BISO, str(first))
    held = Held(page, "**/api/params", "PATCH", answered=answered)
    _apply(page)
    held.wait()
    _type(page, OTHER, str(second))
    held.release()
    _wait_pending(page, "1 pending")
    assert _value(client, BISO) == first and _value(client, OTHER) == other
    said = _console(page)
    assert f'"{BISO}": {first}' in said, said
    assert f'"{OTHER}"' not in said, "an edit that was not sent was echoed"

    # ⌘Z takes back the edit still pending, and the next one the Apply
    page.wait_for_timeout(1500)
    page.mouse.click(5, 450)
    page.keyboard.press("ControlOrMeta+z")
    _wait_pending(page, "")
    assert _value(client, BISO) == first
    page.keyboard.press("ControlOrMeta+Shift+z")
    _wait_pending(page, "1 pending")
    page.keyboard.press("ControlOrMeta+z")
    _wait_pending(page, "")
    page.keyboard.press("ControlOrMeta+z")
    for _ in range(100):
        if _head(client) == start:
            break
        page.wait_for_timeout(50)
    assert _head(client) == start and _value(client, BISO) == was
    assert _pending(page) == ""


@pytest.mark.parametrize("answered", [False, True])
def test_a_value_put_back_during_an_apply_is_put_back(page, served, answered):
    """The sent value lands, and the old one, typed since, is the pending edit."""
    client = served[1]
    _model(page, "Parameters")
    was = _value(client, BISO)
    sent = round(was + 0.11, 3)
    _type(page, BISO, str(sent))
    held = Held(page, "**/api/params", "PATCH", answered=answered)
    _apply(page)
    held.wait()
    _type(page, BISO, repr(was))
    held.release()
    page.wait_for_timeout(1500)
    assert _value(client, BISO) == sent
    assert _pending(page) == "1 pending"
    _apply(page)
    _wait_pending(page, "")
    assert _value(client, BISO) == was


def test_a_box_ticked_during_an_apply_stays_ticked(page, served):
    client = served[1]
    _model(page, "Parameters")
    path = "instrument.zero_shift"
    was = _rows(client)[path]["vary"]
    _type(page, BISO, str(round(_value(client, BISO) + 0.05, 3)))
    held = Held(page, "**/api/params", "PATCH", answered=False)
    _apply(page)
    held.wait()
    box = page.locator(f'.params .row[data-row="{path}"]').locator(
        "input[type=checkbox]").first
    box.evaluate("e => e.scrollIntoView({block: 'center'})")
    box.click()
    held.release()
    _wait_pending(page, "1 pending")
    assert _rows(client)[path]["vary"] is was
    _apply(page)
    _wait_pending(page, "")
    assert _rows(client)[path]["vary"] is not was


def test_a_refine_pressed_on_a_late_edit_fits_with_it(page, served):
    client = served[1]
    _model(page, "Parameters")
    late = round(_value(client, OTHER) + 0.07, 3)
    _type(page, BISO, str(round(_value(client, BISO) + 0.05, 3)))
    held = Held(page, "**/api/params", "PATCH", answered=False)
    _apply(page)
    held.wait()
    _type(page, OTHER, str(late))
    sent = []
    page.on("request", lambda r: sent.append((r.url, r.post_data)) if r.method != "GET" else None)
    page.locator(".actions button.refine").click()
    held.release()
    with page.expect_response(lambda r: r.url.endswith("/api/run")):
        pass
    urls = [u.rsplit("/", 1)[1] for u, _ in sent if "recovery" not in u]
    assert urls == ["params", "run"], urls
    assert OTHER in sent[[u.rsplit("/", 1)[1] for u, _ in sent].index("params")][1]
    _wait_idle(client)


def _slider(page, path: str, text: str) -> None:
    """Click a slider's number and type over it."""
    row = page.locator('section.model .interactive .slider, section.model .interactive .row').filter(
        has=page.locator(f'button.pname[data-pop="{path}"]')).first
    row.evaluate("e => e.scrollIntoView({block: 'center'})")
    row.locator(".value button.num").first.click()
    page.keyboard.press("ControlOrMeta+a")
    page.keyboard.type(text)
    page.keyboard.press("Enter")
    _frames(page)


@pytest.mark.parametrize("answered", [False, True])
def test_a_slider_moved_during_an_apply_keeps_its_value(page, served, answered):
    client = served[1]
    _model(page, "Interactive")
    path = "instrument.zero_shift"
    was = _value(client, path)
    _slider(page, path, "0.004")
    held = Held(page, "**/api/params", "PATCH", answered=answered)
    _apply(page)
    held.wait()
    _slider(page, path, "0.006")
    held.release()
    page.wait_for_timeout(1500)
    assert _value(client, path) == 0.004
    assert _pending(page) == "1 pending"
    # and one put back where it stood before the Apply
    held = Held(page, "**/api/params", "PATCH", answered=answered)
    _apply(page)
    held.wait()
    _slider(page, path, "0.004")
    held.release()
    page.wait_for_timeout(1500)
    assert _value(client, path) == 0.006
    assert _pending(page) == "1 pending"
    _slider(page, path, repr(was))
    _apply(page)
    _wait_pending(page, "")
    assert _value(client, path) == was


def test_a_slider_put_back_before_the_rows_are_read_again_is_put_back(page, served):
    """The Apply has landed, and the page still waits for the rows it changed."""
    client = served[1]
    _model(page, "Interactive")
    path = "instrument.zero_shift"
    was = _value(client, path)
    _slider(page, path, "0.0051")
    reads = []

    def hold(route):
        if route.request.method == "GET":
            reads.append(route)
        else:
            route.fallback()
    page.route("**/api/params", hold)
    with page.expect_response(lambda r: r.url.endswith("/api/params")):
        _apply(page)
    _slider(page, path, repr(was))
    page.unroute("**/api/params", hold)
    for route in reads:
        route.continue_()
    page.wait_for_timeout(1500)
    assert _value(client, path) == 0.0051
    assert _pending(page) == "1 pending"
    _apply(page)
    _wait_pending(page, "")
    assert _value(client, path) == was


def test_a_plan_edited_during_an_apply_keeps_the_edit(page, served):
    client = served[1]
    _plan(page)
    names = page.locator(STAGE_NAMES)
    n = names.count()
    plan = client.get("/api/plan")[1]["plan"]
    stored = len(plan["stages"])
    _btn(page, "+ Stage").click()
    _frames(page)
    page.locator("section[aria-label=plan] header").click()
    held = Held(page, "**/api/plan", "PUT", answered=False)
    _apply(page)
    held.wait()
    _btn(page, "+ Stage").click()
    _frames(page)
    held.release()
    page.wait_for_timeout(1500)
    assert len(client.get("/api/plan")[1]["plan"]["stages"]) == stored + 1
    assert names.count() == n + 2
    assert _pending(page) == "1 pending"
    page.locator("section[aria-label=plan] header").click()
    page.keyboard.press("ControlOrMeta+z")
    _wait_pending(page, "")
    assert names.count() == n + 1
    client.put("/api/plan", {"plan": plan})


def _text(page):
    _model(page, "Text")
    text = page.locator("section[aria-label=text]")
    _sync(page, "in sync")
    text.locator(".cm-content").wait_for()
    _frames(page)
    return text


def _sync(page, word: str) -> None:
    page.wait_for_function("w => document.querySelector('section[aria-label=text] .sync')"
                           "?.textContent === w", arg=word, timeout=15_000)


@pytest.mark.parametrize("answered", [False, True])
def test_text_typed_during_an_apply_is_an_edit_of_the_new_text(page, served, answered):
    client = served[1]
    # an edited value ends the fit's esds, which the text prints: with one still
    # in the text that went, what was typed since is stale (the next test)
    client.patch("/api/params", {"values": {BISO: round(_value(client, BISO) + 0.01, 3)}})
    biso, late = round(_value(client, BISO) + 0.21, 3), round(_value(client, STRAIN) + 0.001, 4)
    text = _text(page)
    _retype_line(page, text.locator(".cm-line", has_text="atoms.La.biso"), f"atoms.La.biso {biso}")
    _sync(page, "edited")
    held = Held(page, "**/api/textdoc", "PUT", answered=answered,
                only=lambda r: '"validate_only":false' in (r.post_data or "").replace(" ", ""))
    page.keyboard.press("ControlOrMeta+Enter")
    held.wait()
    _retype_line(page, text.locator(".cm-line", has_text="gauss_strain"), f"gauss_strain {late}")
    held.release()
    page.wait_for_timeout(2000)
    assert f"gauss_strain {late}" in text.locator(".cm-content").inner_text()
    assert _value(client, BISO) == biso and _value(client, STRAIN) != late
    assert _pending(page) == "1 pending"
    _sync(page, "edited")
    _apply(page)
    _sync(page, "in sync")
    assert _value(client, STRAIN) == late and _value(client, BISO) == biso


def test_text_typed_during_an_apply_that_moved_a_tied_value_is_stale(page, served):
    """b and c follow a, so the text that was sent no longer reads as the project
    does. An esd that the edit ended does the same. Nothing is merged (WP-1013): what was typed stays on screen, and the
    notice says to read the text again."""
    client = served[1]
    text = _text(page)
    a = round(_value(client, "phases.0.cell.a") + 0.0002, 4)
    _retype_line(page, text.locator(".cm-line", has_text="cell.a ").first, f"cell.a @ {a}")
    _sync(page, "edited")
    held = Held(page, "**/api/textdoc", "PUT", answered=True,
                only=lambda r: '"validate_only":false' in (r.post_data or "").replace(" ", ""))
    page.keyboard.press("ControlOrMeta+Enter")
    held.wait()
    _retype_line(page, text.locator(".cm-line", has_text="gauss_strain"), "gauss_strain 0.0004")
    held.release()
    _sync(page, "stale")
    assert "gauss_strain 0.0004" in text.locator(".cm-content").inner_text()
    _see(text.get_by_text("Re-read it, then make your edit again"))
    assert _value(client, "phases.0.cell.a") == a and _value(client, STRAIN) != 0.0004
    _btn(text, "Re-read").click()
    _sync(page, "in sync")


def test_the_instrument_dialog_stays_open_on_a_late_edit(page, served):
    client = served[1]
    _model(page, "Parameters")
    _btn(page, "Instrument actions").click()
    _item(page, "Source and geometry").first.click()
    dialog = page.get_by_role("dialog", name="Instrument")
    field = dialog.locator("input[data-field]:enabled").first
    _see(field)
    name = field.get_attribute("data-field")

    def stored():
        at = client.get("/api/instrument")[1]["instrument"]
        for part in name.split("."):
            at = at[int(part)] if part.isdigit() else at[part]
        return at["value"] if isinstance(at, dict) else at

    was = stored()
    held = Held(page, re.compile(r"/api/(params|instrument)$"), "PATCH", answered=False)
    field.click()
    page.keyboard.press("ControlOrMeta+a")
    page.keyboard.type(repr(was + 0.001))
    _btn(dialog, "Apply").click()
    held.wait()
    field.click()
    page.keyboard.press("ControlOrMeta+a")
    page.keyboard.type(repr(was + 0.002))
    held.release()
    page.wait_for_timeout(1500)
    assert stored() == was + 0.001
    assert dialog.is_visible(), "the dialog closed on an edit it had not sent"
    assert field.input_value() == repr(was + 0.002)
    _btn(dialog, "Apply").click()
    dialog.wait_for(state="hidden")
    assert stored() == was + 0.002


def test_a_search_setting_pressed_while_another_is_saved_stays(page, served):
    _workflow(page, "Peaks and indexing")
    _step(page, "Index")
    group = page.get_by_role("group", name="Crystal systems")
    _see(group)
    on = lambda name: _btn(group, name).get_attribute("aria-pressed")  # noqa: E731
    assert on("cubic") == on("tetragonal") == "true"
    held = Held(page, "**/api/project", "POST", answered=False)
    _btn(group, "cubic").click()
    held.wait()
    second = Held(page, "**/api/project", "POST", answered=False)
    _btn(group, "tetragonal").click()
    held.release()
    second.wait()
    page.wait_for_timeout(800)
    assert on("cubic") == "false" and on("tetragonal") == "false", \
        "the first answer put the second press back"
    second.release()
    page.wait_for_timeout(800)
    assert on("cubic") == "false" and on("tetragonal") == "false"
    _btn(group, "cubic").click()
    _btn(group, "tetragonal").click()
    page.wait_for_timeout(800)


def test_no_click_moves_the_head_between_a_run_and_its_answer(page, served):
    """A checkout there would start the run from the step it landed on."""
    client = served[1]
    start = _head(client)
    nodes = client.get("/api/history")[1]["nodes"]
    before = next(n for n in nodes if n["id"] == start)["parents"][0]
    _bottom(page, "History")
    _btn(page.get_by_role("group", name="History view"), "Table").click()
    row = page.locator(f'table.hist tbody tr[data-node="{before}"]')
    row.scroll_into_view_if_needed()
    moves = []
    page.on("request", lambda r: moves.append(r.url) if "checkout" in r.url else None)
    held = Held(page, "**/api/run", "POST", answered=False)
    page.locator(".actions button.refine").click()
    held.wait()
    button = row.get_by_role("button", name="Restore", exact=True)
    _see(button)
    box = button.bounding_box()
    page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.wait_for_timeout(500)
    assert not moves and _head(client) == start, "the click moved the run's start"
    page.keyboard.press("Escape")
    with page.expect_response(lambda r: r.url.endswith("/api/run")):
        held.release()
    _wait_idle(client)
    parents = {n["id"]: n["parents"] for n in client.get("/api/history")[1]["nodes"]}
    at = _head(client)
    while at != start and parents.get(at):
        at = parents[at][0]
    assert at == start, "the run began somewhere else"
