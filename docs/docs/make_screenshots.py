"""Regenerate the GUI pages' committed screenshots (WP-1017).

    .venv/bin/python -m pip install playwright     # once, see below
    .venv/bin/python docs/docs/make_screenshots.py

The pages are `start/gui-quickstart.md`, `reference/gui-guide.md` and
`reference/gui-power.md`, moved here from the old tree by WP-1986.

`docs/docs/make_figures.py`'s rule, one medium over: the screenshots are **committed**,
not built, so the sphinx build stays offline and dependency-free, and this
script is the one authority for how each was taken.  The cost is that a
screenshot can go stale when a control moves, so `SHOTS` below is the
*declared* set and `tests/test_gui_manual.py` fails on a chapter referencing a
picture this script does not produce — which is what makes a moved control a
stale picture the build can name rather than one a reader finds.

**playwright is deliberately not a dependency.**  It is not in `[dev]`, this
script is the only thing that wants it, and a docs build never runs it.  The
chromium it drives is whatever `PLAYWRIGHT_CHROMIUM` names, defaulting to the
newest build in playwright's own cache: on a machine that has run a browser
pass before, the binaries are already there, and a revision mismatch with the
installed `playwright` package is not a reason to download a second copy
(`gui/CLAUDE.md`, "Driving a real browser").

The page is the GUI's one page (`gui/src/next/`), at `PAGE` below.

**Every shot is of a real project**, never a mock.  The server is the real one,
booted in-process on a thread the way `tests/test_gui_server.py` boots it, and
it starts with **no project** — so the empty state is photographed as a first
run of the app actually finds it, and the project is then opened through the
same route the example row calls.  A fitted shot presses Refine first, so
the curves in the picture are curves the package produced.

Each shot is written twice, `-light` and `-dark`, and the pages select
between them with the `only-light` / `only-dark` classes the theme reads
(pydata-sphinx-theme), exactly as the manual's figures do.  A single white-ground screenshot on a dark page is what
that avoids.
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
SHOTS_DIR = Path(__file__).resolve().parent / "screenshots"
sys.path.insert(0, str(REPO_ROOT))

#: The example every shot is taken of.  `fap` rather than `nac`: a lab pattern
#: with seven atomic sites is the one a reader is likelier to have an analogue
#: of, and its 2.5 MB neighbour makes every boot slower for no difference in
#: any picture here.
EXAMPLE = "fap"

#: The page photographed, below the server's root: the GUI has one page, at
#: `/`, since the swap (WP-2378).
PAGE = ""

#: The committed shots' format.  Lossless WebP of the 256-colour image
#: `_shrink` makes: the same pixels as the palette PNG it replaced, 40 % fewer
#: bytes (2.84 MB to 1.71 MB over the 30 shots, measured 2026-12-18).  No
#: lossy format, since small text is what the shots show.  *(Chosen: WP-2378,
#: 2026-12-18 — the maintainer asked for better compression that keeps the
#: quality.)*
SUFFIX = ".webp"

#: Where the window is measured: the size the maintainer reviews the page at
#: (WP-2378 precondition 4), wide enough that the model panel opens at its
#: own width rather than at its floor.
VIEWPORT = {"width": 1440, "height": 900}

THEMES = ("light", "dark")

#: The three regions of the window a shot crops to, as `Frame.svelte` draws
#: them.
GRAPHS = "section.graphs"
MODEL = "section.model"
BOTTOM = "section.bottom"
WINDOW = "body"


@dataclass(frozen=True)
class Shot:
    """One picture, and how it is taken.

    `selector` is the element photographed: a region rather than the whole
    window wherever the region is the subject.  `tab` is the tab *label* to
    open first, in the region's own strip (`gui/src/next/tabs.ts`), and
    `view` a label pressed after it (History's Graph or Table).
    """

    name: str
    caption: str
    selector: str
    tab: str | None = None
    view: str | None = None
    #: Which state of the session this shot is of.  One field rather than a
    #: flag each: the session passes through these in order and a shot
    #: belongs to exactly one of them, which independent booleans could not
    #: say (the first version had one shot match two passes, and it was
    #: photographed twice, the first time showing the wrong screen).
    #:
    #: ``empty``    — no project open.
    #: ``fitted``   — the plan has run, in stages, and the curves are drawn.
    #: ``refitted`` — Refine pressed again on the converged model, which
    #:                re-fits it in one stage (WP-2227).
    #: ``forked``   — a second lineage exists; the curves are gone with the
    #:                checkout that made it, so these come last.
    when: str = "fitted"


#: The session states, in the order the driver walks them.  A `when` outside
#: this set would silently take no picture at all.
PHASES = ("empty", "fitted", "refitted", "forked")


#: The declared set.  A page may reference `../screenshots/<name>-light.webp`
#: and `-dark.webp` for any name here and no other; `tests/test_gui_manual.py`
#: holds the two together.
SHOTS: tuple[Shot, ...] = (
    Shot(
        "empty-state",
        "The start screen, with no project open and no recent list yet: New "
        "project, Open and the two links on the left, the included examples on "
        "the right.",
        selector=WINDOW,
        when="empty",
    ),
    Shot(
        "first-fit",
        "The whole window after one run: the Pattern graph on the left under "
        "its title line carrying Rwp, the Parameters tab on the right above "
        "the action bar, the status bar at the foot.",
        selector=WINDOW,
    ),
    Shot(
        "pattern-graph",
        "The Pattern graph after a staged run: the title line with Rwp, GoF "
        "and how the run went, the legend at the right, the difference and the "
        "ticks under the pattern.",
        selector=GRAPHS,
        tab="Pattern",
    ),
    Shot(
        "parameters",
        "The Parameters tab: a band per phase with its space group, the cell's "
        "held edges folded into one line, and one row per atom.",
        selector=MODEL,
        tab="Parameters",
    ),
    Shot(
        "interactive",
        "The Interactive tab at rest: a slider per value a person adjusts by "
        "hand, grouped under each phase and the instrument.",
        selector=MODEL,
        tab="Interactive",
    ),
    Shot(
        "plan-ladder",
        "The Plan tab after a staged run: one row per stage, what it frees, "
        "its count of free parameters and its Rwp, and the closing stage last.",
        selector=MODEL,
        tab="Plan",
    ),
    Shot(
        "text-document",
        "The project as an `.rxt` document in the Text tab, where `@` frees a "
        "parameter.",
        selector=MODEL,
        tab="Text",
    ),
    Shot(
        "report",
        "The Report tab of the bottom panel: the summary, the diagnostics and "
        "the suggested actions after the first fit.",
        selector=BOTTOM,
        tab="Report",
    ),
    Shot(
        "background-graph",
        "The Background graph: the data greyed, the background curve and the "
        "band it may move in, the family and band on the title line, the term "
        "chips under the plot.",
        selector=GRAPHS,
        tab="Background",
    ),
    Shot(
        "structure-graph",
        "The Structure graph: the refined cell drawn in balls, with the colour "
        "key and the view controls on the title line.",
        selector=GRAPHS,
        tab="Structure",
    ),
    # Last of the fitted pass's graph shots: it leaves the strip on Peaks.
    Shot(
        "peaks-graph",
        "The Peaks graph: three windows on single reflections at the last "
        "fit's scale, each with its residual under it.",
        selector=GRAPHS,
        tab="Peaks",
    ),
    Shot(
        "refit-pattern",
        "The Pattern graph after a second Refine: the title line says the run "
        "was one stage because the model had converged.",
        selector=GRAPHS,
        tab="Pattern",
        when="refitted",
    ),
    Shot(
        "refit-plan",
        "The Plan tab after a one-stage re-fit: the stand-in row after the "
        "stages carries the Rwp, and the stage rows keep their counts.",
        selector=MODEL,
        tab="Plan",
        when="refitted",
    ),
    Shot(
        "history-graph",
        "The History tab's Graph view after a second strategy was tried from "
        "an earlier node: two lanes, one row a node.",
        selector=BOTTOM,
        tab="History",
        view="Graph",
        when="forked",
    ),
    Shot(
        "history-table",
        "The History tab's Table view of the same tree: one row a node, with "
        "its Rwp and the change from the row before.",
        selector=BOTTOM,
        tab="History",
        view="Table",
        when="forked",
    ),
)


def chromium_path() -> str:
    """The cached chromium to drive, or "" to let playwright choose.

    A revision mismatch between the installed package and the cached browser is
    the normal state of a machine that has run a browser pass before, and
    downloading a second copy to fix it is 150 MB for no difference in any
    picture.

    The full browser, where one is cached: playwright's own choice is the
    headless shell, whose every page keeps the focus, so a person's change of
    window cannot be driven in it.
    """
    override = os.environ.get("PLAYWRIGHT_CHROMIUM")
    if override:
        return override
    # macOS, Linux, Windows: playwright's own three places
    caches = [Path.home() / "Library/Caches", Path.home() / ".cache",
              Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local")]
    cache = next((c / "ms-playwright" for c in caches if (c / "ms-playwright").exists()),
                 caches[0])

    def revision(build: Path) -> int:
        # The suffix is a build *number*, so it is sorted as one: lexically,
        # `chromium-989` sorts above `chromium-1148` and "newest" would have
        # meant "oldest" on any cache that has crossed four digits.
        tail = build.name.rpartition("-")[2]
        return int(tail) if tail.isdigit() else -1

    for build in sorted(cache.glob("chromium-*"), key=revision, reverse=True):
        for candidate in (
            build / "chrome-mac-arm64/Google Chrome for Testing.app/Contents"
            "/MacOS/Google Chrome for Testing",
            build / "chrome-linux/chrome",
            build / "chrome-linux64/chrome",
            build / "chrome-win64/chrome.exe",
        ):
            if candidate.exists():
                return str(candidate)
    return ""


def _serve(state_dir: Path):
    """The real server, no project open, on an ephemeral port."""
    from rietx.gui import GuiSession, build_server

    session = GuiSession(state_dir=state_dir)
    httpd = build_server(session, port=0)
    threading.Thread(
        target=httpd.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True
    ).start()
    return httpd, httpd.url


def _set_theme(page, url: str, theme: str) -> None:
    """Choose the theme through the settings route, then reload.

    The settings route rather than the context's `color_scheme` alone: the
    page resolves a three-way choice and stamps `data-theme` on the root, and
    "Match system" is a third state.  A shot taken under it would document
    the default rather than the theme.  The state directory is this script's
    own, so the person's choice is not touched.
    """
    page.request.post(f"{url}api/settings", data={"ui": {"theme": theme}})
    page.reload()
    page.wait_for_function(
        f'() => document.documentElement.dataset.theme === "{theme}"', timeout=30_000
    )
    page.wait_for_timeout(600)


def _wait_idle(page, url: str, head_before: str | None) -> None:
    """Wait for the run the last click started to finish.

    The server's run state is the authority; the status bar only echoes it.
    A run that never finishes, or a click that committed no node, raises
    rather than photographing the page as it stands.
    """
    import time

    started = time.monotonic()
    seen_running = False
    while True:
        frame = page.request.get(f"{url}api/run/state").json()
        seen_running = seen_running or frame["state"] == "running"
        if frame["state"] != "running" and (
                seen_running or time.monotonic() - started > 5):
            break
        if time.monotonic() - started > 900:
            raise TimeoutError("the run did not finish within 900 s")
        page.wait_for_timeout(500)
    if frame["head"] == head_before:
        raise RuntimeError("Run plan committed no node: the click did not run a fit")
    # the curves arrive on the run's own reload, one fetch after the state
    page.wait_for_timeout(2_500)


def _refine(page, url: str) -> None:
    """Press Run plan in the action bar."""
    head = page.request.get(f"{url}api/run/state").json()["head"]
    page.click(".actions button.plan")
    _wait_idle(page, url, head)


#: How tall the bottom panel is drawn for its shots.  It opens at 200 px, a
#: console's height, which shows three rows of History and the Report's
#: first lines only; a person reading either drags it up, as here.
BOTTOM_HEIGHT = 520


def _open_bottom(page) -> None:
    """Show the bottom panel, which the page opens hidden, and drag its sash
    up to `BOTTOM_HEIGHT`."""
    if not page.locator(BOTTOM).count():
        page.click("footer.statusbar button.console")
        page.wait_for_selector(BOTTOM, timeout=10_000)
        page.wait_for_timeout(400)
    grip = page.locator(f"{BOTTOM} > .grip").first.bounding_box()
    panel = page.locator(BOTTOM).first.bounding_box()
    x, y = grip["x"] + grip["width"] / 2, grip["y"] + grip["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x, y - (BOTTOM_HEIGHT - panel["height"]), steps=8)
    page.mouse.up()
    page.wait_for_timeout(600)


def _fork(page, url: str) -> None:
    """Try a second strategy from an earlier node, so the graph has two lanes.

    This is the workflow the History section teaches, so the picture of it
    should be one.  A checkout is what makes the fork: running the plan from
    a node that already has a child gives the second child a lane of its own.
    The node is the plan's second stage, mid-plan on purpose: forking at the
    tip draws a fork nobody would make, and forking at the root redraws the
    whole plan in the second lane.
    """
    nodes = page.request.get(f"{url}api/history").json()["nodes"]
    stages = [n for n in nodes if n["kind"] == "stage"]
    page.request.post(f"{url}api/history/checkout", data={"node_id": stages[1]["id"]})
    page.goto(url + PAGE)
    page.wait_for_selector(f"{GRAPHS} .tab", timeout=60_000)
    page.wait_for_timeout(1_200)
    _refine(page, url)


def _region_tab(page, shot: Shot) -> None:
    """Open the shot's tab in its own region's strip, then its view."""
    region = shot.selector if shot.selector != WINDOW else GRAPHS
    if shot.selector == BOTTOM:
        _open_bottom(page)
    if shot.tab:
        page.click(f'{region} .tabs .tab:text-is("{shot.tab}")')
        page.wait_for_timeout(1_200)
    if shot.view:
        page.click(f'{BOTTOM} .hview button:text-is("{shot.view}")')
        page.wait_for_timeout(900)
    if shot.tab == "Report":
        # the report is fetched when its tab first shows
        page.wait_for_function(
            "() => !document.querySelector('section.bottom')?.innerText"
            ".includes('Loading the report')", timeout=120_000)
        page.wait_for_timeout(600)


def _shrink(raw: Path, out: Path) -> tuple[int, int]:
    """Quantise the raw screenshot to a 256-colour palette and write it as `out`.

    These are committed files, and a screenshot of a user interface is flat
    colour and antialiased text, which is exactly what a palette encodes well.
    Measured over this set: 5.2 MB of truecolour becomes about 2.3 MB with no
    difference visible at reading size. Dithering is off because it adds noise
    to flat panels. The palette image is then written as lossless WebP
    (:data:`SUFFIX`), which keeps every pixel and takes 40 % fewer bytes than
    the palette PNG did. The raw file is deleted.
    """
    from PIL import Image

    before = raw.stat().st_size
    # The source handle is closed before the raw file is deleted: PIL opens
    # lazily, and removing a file it still holds open is a failure on Windows.
    with Image.open(raw) as opened:
        image = opened.convert("RGB")
    image.quantize(
        colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE
    ).save(out, lossless=True, method=6, quality=100)
    raw.unlink()
    return before, out.stat().st_size


def _shoot(page, shot: Shot, theme: str) -> None:
    _region_tab(page, shot)
    page.wait_for_timeout(500)
    SHOTS_DIR.mkdir(parents=True, exist_ok=True)
    out = SHOTS_DIR / f"{shot.name}-{theme}{SUFFIX}"
    raw = out.with_suffix(".raw.png")
    page.locator(shot.selector).first.screenshot(path=str(raw))
    before, after = _shrink(raw, out)
    print(f"  {out.name}  {before // 1024} → {after // 1024} kB")
    if shot.selector == BOTTOM:
        # closed again, so the graph shots after it keep the window's height
        page.click("footer.statusbar button.console")
        page.wait_for_timeout(400)


def _pass(page, phase: str, theme: str) -> None:
    for shot in SHOTS:
        if shot.when == phase:
            _shoot(page, shot, theme)


def main() -> int:
    from playwright.sync_api import sync_playwright

    work = Path(tempfile.mkdtemp(prefix="rietx-shots-"))
    httpd = None
    try:
        executable = chromium_path()
        print(f"chromium: {executable or 'playwright default'}")

        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=executable or None)
            for theme in THEMES:
                # A server and a state directory per theme: the empty state's
                # subject is the absence of a project and of a recent list, and
                # the light pass leaves both behind it (WP-2131).
                if httpd is not None:
                    httpd.shutdown()
                httpd, url = _serve(work / f"state-{theme}")
                print(f"serving at {url}{PAGE}")
                context = browser.new_context(
                    viewport=VIEWPORT, device_scale_factor=2, color_scheme=theme
                )
                page = context.new_page()

                # The empty state, before any project is opened into this
                # session: its subject is the absence of a project, so it
                # cannot be taken after the others.
                # The key goes in with the first address and the browser keeps
                # it, so no shot and no later address holds it.
                page.goto(httpd.link)
                page.wait_for_selector(".start", timeout=60_000)
                _set_theme(page, url, theme)
                page.wait_for_selector(".start", timeout=60_000)
                _pass(page, "empty", theme)

                # Then open the example the way its own row does, and run the
                # plan: a first Refine has no converged fit to start from, so
                # it runs in stages.
                page.request.post(f"{url}api/examples/open", data={"name": EXAMPLE})
                page.goto(url + PAGE)
                page.wait_for_selector(f"{GRAPHS} .tab", timeout=60_000)
                page.wait_for_timeout(1_200)
                _refine(page, url)
                _pass(page, "fitted", theme)

                # A second Refine on the converged model re-fits it in one
                # stage, and the title line and the Plan tab say so.
                _refine(page, url)
                _pass(page, "refitted", theme)

                # The checkout moves the window to another step, so every shot
                # of the whole fit is already taken by here.
                _fork(page, url)
                _pass(page, "forked", theme)

                context.close()
            browser.close()
    finally:
        # In the `finally` beside the temp tree: a shot that raises used to
        # leave the serving thread up, so the script kept the port and the
        # example project it had opened until the process was killed.
        if httpd is not None:
            httpd.shutdown()
        shutil.rmtree(work, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
