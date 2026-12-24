"""WP-2378, plan menu: which built-in plans the two examples grey, read with real clicks.

The maintainer, 2026-12-18: "we should order the plans by usefulness.
general-purpose first, then lab only, then series, then magnetic. can we
auto-hide plans that aren't applicable to the loaded data/instrument?" fap is a
lab Cu Kα doublet on a Bragg-Brentano plate. nac is 11-BM, one wavelength of
0.4139 Å on a capillary. The lab plans grey only when the package is
certain the source is no X-ray tube (the maintainer, 2026-12-18: "only when
certain"), so on nac only the Bragg-Brentano plan greys, for its stated
capillary. This file opens each, opens the Plan menu with a click,
reads the order and which rows are greyed, reaches a greyed row with the
keyboard, and clicks it to see the refusal.

Driven through playwright, which is not a dependency, so the module skips where
the package or a cached chromium is missing, as its siblings do. That includes CI.
"""

from __future__ import annotations

import re

import pytest

from rietx.gui import GuiSession
from tests.test_gui_layout_browser import _keep_no_edits
from tests.test_gui_server import Client, _start

playwright = pytest.importorskip("playwright")
from playwright.sync_api import sync_playwright  # noqa: E402

from tests.test_watch_browser import _chromium  # noqa: E402

GENERAL = ["Standard (profile only)", "Standard + structure", "Pawley whole-pattern",
           "Cell + profile, no structure"]
LAB = ["Lab diffractometer (one pass)", "Calibrate the instrument on a standard", "Refine a sample on a calibrated instrument"]
SERIES = ["Series: refine each specimen"]
MAGNETIC = ["Standard + structure + magnetic moments", "Magnetic broadening (three steps)"]


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        try:
            handle = p.chromium.launch(executable_path=_chromium() or None)
        except Exception as exc:  # noqa: BLE001 - any launch failure is a skip
            pytest.skip(f"no chromium to drive: {exc}")
        yield handle
        handle.close()


def _menu_rows(page) -> list[tuple[str, bool]]:
    """The Built-in plans group's rows: each label, and whether it is greyed."""
    group = page.get_by_role("menu").get_by_role("group", name="Built-in plans", exact=True)
    group.get_by_role("menuitemradio").first.wait_for()
    rows = group.get_by_role("menuitemradio")
    return [(rows.nth(i).inner_text().strip(), rows.nth(i).get_attribute("aria-disabled") == "true")
            for i in range(rows.count())]


def test_the_keyboard_starts_on_the_first_plan_however_late_the_plans_arrive(browser, tmp_path):
    """A menu opened before the server had named the plans kept the keyboard on
    the row under them, Save as new plan…, and Tab went on out of the menu."""
    session = GuiSession(state_dir=tmp_path)
    session.example_open({"name": "nac"})
    httpd = _start(session)
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    late = []
    try:
        _keep_no_edits(page)
        page.route("**/api/plans", lambda route: late.append(route))
        page.goto(httpd.link)
        page.locator("section.model .tabs [role=tab]").filter(
            has_text=re.compile(r"^Plan")).first.click()
        page.locator("section[aria-label=plan] header button.mbtn").first.click()
        focused = page.get_by_role("menu").locator(":focus")
        assert focused.inner_text().strip() == "Save as new plan…"
        page.unroute("**/api/plans")
        for route in late:
            route.continue_()
        assert _menu_rows(page)[0][0] == GENERAL[0]
        assert focused.inner_text().strip() == GENERAL[0]
        page.keyboard.press("Tab")
        assert focused.inner_text().strip() == GENERAL[1]
    finally:
        page.close()
        httpd.shutdown()
        session.close()


@pytest.mark.parametrize("example, greyed", [
    ("fap", SERIES + MAGNETIC),
    ("nac", LAB[:1] + SERIES + MAGNETIC),
])
def test_the_plan_menu_greys_what_the_example_cannot_use(browser, tmp_path_factory, example, greyed):
    session = GuiSession(state_dir=tmp_path_factory.mktemp(f"plan-menu-{example}"))
    session.example_open({"name": example})
    httpd = _start(session)
    client = Client(httpd.server_address[1], httpd.key.value)
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    errors: list[str] = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("dialog", lambda dialog: dialog.dismiss())
    _keep_no_edits(page)
    try:
        page.goto(httpd.link)
        page.wait_for_selector("section.model .tabs button")
        page.locator("section.model .tabs [role=tab]").filter(
            has_text=re.compile(r"^Plan")).first.click()
        name = page.locator("section[aria-label=plan] header button.mbtn").first
        name.wait_for()
        before = client.get("/api/plan")[1]
        name.click()

        rows = _menu_rows(page)
        assert [label for label, _ in rows] == GENERAL + LAB + SERIES + MAGNETIC
        assert [label for label, grey in rows if grey] == greyed

        # the keyboard reaches a greyed row: Tab walks the rows from the first
        group = page.get_by_role("menu").get_by_role("group", name="Built-in plans", exact=True)
        target = group.get_by_role("menuitemradio", name=greyed[0], exact=True)
        reached = False
        for _ in range(len(rows) + 4):
            if target.evaluate("(el) => el === document.activeElement"):
                reached = True
                break
            page.keyboard.press("Tab")
        assert reached, f"Tab never reached {greyed[0]!r}"
        # focused by the keyboard, the row's title is on the window's own tooltip
        why = page.locator(".windowtip .words").inner_text()
        assert why and why.startswith("For a"), why

        # a click refuses it with the same words, and the plan stays.  The
        # mouse goes to the row itself: playwright's own click waits for an
        # aria-disabled element to become enabled, which a person's does not
        box = target.bounding_box()
        page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        refusal = page.locator("section[aria-label=plan] .bad")
        refusal.wait_for()
        assert refusal.inner_text().strip() == why
        assert client.get("/api/plan")[1] == before
        assert not errors, errors
    finally:
        page.close()
        httpd.shutdown()
        session.close()
