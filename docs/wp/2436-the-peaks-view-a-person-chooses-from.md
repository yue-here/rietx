# WP-2436 — the Peaks view says how its windows were chosen, and a person chooses them

Milestone: gui-overhaul · Status: ✅ 2026-12-31 — a person chooses which peaks the windows show, and pins, moves and removes them (PRs #2743, #2753, #2755)
Depends on: —

## Goal

The Peaks view opens on a set of windows that represents the pattern and every phase, and says how
they were chosen. A person adds, pins, removes and steps through peaks without being overwhelmed.

## Context

Yue, 2026-12-29: the view shows 6 peaks chosen by the software and does not say how; let the user
choose peaks easily without being overwhelmed. Yue approved the design below on 2026-12-30, and asked
for the part that fits the quota left, with another session to pick up the rest.

**Parts A (#2743), B (#2753) and C (#2755) are built.**

The code is `gui/src/lib/peakwin.ts` (`findPeaks`, `choosePeaks`, `arrange`),
`gui/src/lib/peakpins.ts` (what a person pinned, chose and removed), `gui/src/lib/peakstrip.ts` with
`gui/src/next/PeakStrip.svelte` (the strip above the windows) and `gui/src/next/Peaks.svelte`. `gui/CLAUDE.md` and `gui/STYLE.md` govern both.

### The design

1. **Which windows open first.** The strongest peak in each sixth of the pattern, and at least one
   window for every phase. Measured on 7 real fits: this set stayed on the same peak before and after
   the last stages in 35 of 41 windows, "worst fitted" in 23 of 42. Without the phase rule a phase was
   missed in 3 of 4 multi-phase fits, with it in none.
2. **The menu `Show`.** `Peaks across the pattern` (default), `Worst fitted peaks`, `Strongest peaks`.
   The menu changes only unpinned windows. *Ruled by Yue, 2026-12-31:* the line beside the menu that
   said how the windows were chosen goes, the count of peaks that gave way included. How they are
   chosen may stand in a tooltip.
3. **Pins.** A pin button on each window. Choosing a peak pins it. A pin follows the reflection, not
   the angle, across new fits, menu changes and reopening the project. A click where nothing is
   calculated pins that 2θ. `Unpin all (n)`.
4. **Removing.** An x on hover removes a window. Nothing takes its place, and the windows grow at
   three or fewer. An Undo toast, and Ctrl/⌘Z. If all are pinned, a message asks to unpin one first.
5. **The overview strip**, above the windows: the pattern on a square-root scale, numbered bands
   joined to their windows, and a red band beneath showing where the fit is worst. Hover names the
   peak and its share of χ². A click shows and pins it. A drag across zooms the strip; a double-click
   or `Show whole pattern` resets it. Dragging a number moves its window.
6. **A typed 2θ.** The arrows step through every peak by reflection, never onto Kα2. The phase name
   is left out when there is one phase. Numbers fan out when close.

Check in the build: the χ² share, and the window width where peaks overlap.

The tier of what this adds: display choices of the page. None acts on a fit or reaches a result.

## Non-goals

- Picking and fitting peaks for indexing, which is the Peaks and indexing workflow.
- The compared fit that `Peak shape alone` drops, which is in WP-2378 § Inherited.

## Tasks

Each part is a pull request of its own that leaves the view usable.

- [x] **A.** Items 1 and 2: the opening set, the `Show` menu and its line.
- [x] **B.** Items 3 and 4: pins that persist, and removing with undo.
- [x] **C.** Items 5 and 6: the overview strip, the typed 2θ and stepping.
- [x] Tests with each part: vitest for the choosing rules, a browser test with real clicks, and the
      manual's Peaks section
- [x] Skill: none, since an agent does not drive this view

## Acceptance

On a multi-phase fit every phase has a window at the opening set. A pinned window stays on its
reflection across a new fit and a reopened project. A removed window comes back on Ctrl/⌘Z.

```sh
npm --prefix gui test && npm --prefix gui run check
.venv/bin/python -m pytest tests/test_gui_manual.py tests/test_gui_peaks_view_browser.py
```

## References

None outside the project.

## Handover log

- **2026-12-31** — Yue approved #2753 and #2755 with one change, and it is made: the grey line beside the
  `Show` menu is gone from the Peaks graph. How the windows are chosen is read by hovering the menu. The
  red band, the two range boxes and the strip's height stay as built, so nothing in this WP waits any more.

  *Done.* `howChosen`, `LONGEST_HOW` and the room both kept in the row are removed, on #2755. The closed
  menu's tooltip has a second line, the chosen row's own words, such as "Show the strongest peak in each
  sixth of the pattern". `Unpin all` stands beside the menu at every width, where it had moved to the end
  of a wide row. The line also carried one refusal, "Run a fit first, since this ranks by χ²", for a click
  on the greyed `Worst fitted peaks`. That now shows in the message at the foot of the graph, as the
  graph's other refusals do. #2753 keeps the line until #2755 follows it.

  *Measured* (Windows, Python 3.12, `[dev]` with playwright), on the tree merged with main. vitest: 1513
  passed. svelte-check: no errors. The GUI's fast tests without a browser, with the manual's and the docs'
  tests: 1254 passed, 1 skipped. The Peaks, instrument and typed-box browser tests, which CI skips: 44
  passed. No test was added or taken away. The whole fast suite was not run again, and nobody but its author
  has read this change.

  Next: nothing in this WP.
- **2026-12-30** — part C is built (#2755), and with it the design is complete. A person can now read the
  whole pattern above the windows, see in red where the fit is worst, zoom to it, and send a window there
  with a click, a drag or a typed angle. An angle where nothing is calculated no longer needs a mouse, which
  was part B's known limit. The cost is height: the strip and its line take 73 px more than before.

  *Done.* `PeakStrip.svelte` is the strip, `AngleBox.svelte` every typed 2θ, and `peakstrip.ts` their pure
  half. The zoom steps are the chart module's, through `next/background.ts` (`wheelZoom`, `within`).
  - The range shown is the page's own and is not saved. It holds across a fit on the same channels.
  - A number drags its window along. Over a peak another window shows it stays at the last one it could have.
  - A fit that lands, or ⌘Z, ends a drag. An angle typed for a window is dropped once another window
    stands in its place.
  - A refused angle or range stays in its box, marked, and the message says why.
  - The keyboard has `←`, `→`, `+` and `-` on the strip. The numbers are not read out there, because each
    window has its own.
  - The filter box of the Parameters tab takes the keyboard while the rows load. It was greyed, so a `/`
    was lost and the next letters ran as shortcuts: an `r` started a refinement. The inventory walk's
    `params` section failed on this under load. Delaying the route by 1.2 s reproduces it each time.
    Slowing the processor twenty times does not.

  *Found by the code review and fixed*, all eight: Esc did not end an Option-drag; a press pulled off the
  strip, or made with Option, still pinned; the pointer's mark stayed behind after a zoom from the keyboard;
  an angle being typed could go to another window after a fit; ⌘Z during a drag kept the dragged place; a
  share near 100 % printed as `1.0e+2 %`; and a browser test in another file read the old title.

  *Settled by Claude* after a check that made the same picks. It had seen the code, so it was not fully blind.
  - A turn of the wheel that would show more than the whole pattern goes to the page. Every other turn stays
    with the strip, as on the charts. A sideways scroll stays too, since a browser can take it for Back.
  - The strip's height follows the tallest point in view, as every chart's does. The mock-up kept the whole
    pattern's.
  - A dragged window keeps its place and its number, by `gui/STYLE.md` principle 4. The mock-up sorted them.
  - A typed angle another window shows is refused, and that window is ringed. The mock-up did nothing.
  - The mock-up's line of instructions is in the `?` box instead, by principles 5 and 9.
  - A double-click takes back what its first click pinned.

  *Waiting on the maintainer*, each with pictures: the red band's scale, the place of the two range boxes,
  and the height the strip takes. The band is shaded by the root mean square difference in esd, from the
  mock-up's faint end to its full red, or to the worst part in view where that is worse. The mock-up's own
  scale is full red over most of a poor fit.

  *Known limits.*
  - At 1400 × 900 six windows scroll by about 30 px. At 1000 × 900 three windows in one column scroll, so
    they grow only at two.
  - At 1400 px a long phase name is cut in a window's title, and hovering shows the whole of it.
  - The zoom is lost when the person opens another graph tab.

  *Measured* (Windows, Python 3.12, `[dev]` with playwright).
  - vitest: 1510 passed. svelte-check: no errors.
  - Fast suite: 29 799 passed, 642 skipped, 30 xfailed, 1 failed. All 42 browser files ran in it: 537 passed,
    10 skipped for want of Firefox, and the one failure.
  - The failure is not this branch's.
    `test_gui_series_browser.py::test_the_strip_moves_the_selection_and_opens_every_number` asserts that the
    page opens on Refinement. Since WP-2430 a project that holds a series opens on Series, so the test passes
    only when it reads the page before that switch. A 3 s pause before the assertion fails it every time.
    It is left as it was, and reported.
  - The 18 added tests take 183 s in total, all of them in a browser.

  Next: nothing in this WP. A visual answer from the maintainer is a small change to `peakstrip.ts:misfit`
  or to `PeakStrip.svelte`'s layout constants.
- **2026-12-30** — part B is built (#2753). A person can now keep a peak on screen while they refine:
  they pin its window, and it follows that reflection through every later fit and when the project is
  opened again. They choose a peak with a click on the strip above the windows or with the arrows, and
  an × removes a window they do not want. `Undo` and Ctrl/⌘Z bring it back. The numbered strip, its
  zoom and a typed 2θ are not started.

  *Done.* A pin is a phase name and an hkl, with the angle it last stood at. The project keeps the pins
  under `peak_pins` in `ui`, an open dictionary, so an older build opens the project. Opening a project
  writes nothing. `peakpins.ts` holds every rule as a pure function, and `Frame.svelte` holds the state,
  since the graph unmounts with its tab.
  - A pinned reflection the fit does not calculate keeps its window at the last angle. The title says
    "no calculated peak". It is taken up again if the reflection returns.
  - A declared peak has no hkl. Its pin follows the nearest declared peak within a peak width.
  - A pin follows a renamed phase where the number of phases is the same, the new name stands in the old
    one's place, and the same hkl lies inside the window.
  - A satellite is matched on its four indices. A click on a Kα2 line pins its reflection.
  - A removal and `Unpin all` are steps in the window's one undo history, in the order made. They act only
    while the Peaks graph is on screen, and they leave the model's own redo where it was (`aside`).
  - A watching window lets a person pin and remove, and keeps none of it.

  *Found by the code review and fixed.* A second browser tab dropped the pins the first had saved. A pin
  at some angles was saved without end. A kept window held its old width after a fit that moved no peak.
  A peak removed and then chosen again still counted as removed. Ctrl/⌘Z could spend its step while the
  curves loaded.

  *Settled by Claude* after a blind check that made the same picks.
  - `Worst fitted peaks` and `Strongest peaks` fill the unpinned windows with the top peaks that are not
    pinned. The mock-up dropped the peak nearest to a pin, which could hide the worst one.
  - A stepped window keeps its place until the next fit, by `gui/STYLE.md` principle 4. The mock-up sorted
    the windows at once.
  - One undo history, the window kept at its last angle, removals for this session only, and the rename
    rule above.

  *Known limits.*
  - An angle where nothing is calculated can be pinned with the pointer only. Part C's typed 2θ is the
    keyboard's way.
  - A pin made under `Peaks across the pattern` takes the nearest unpinned window, as the mock-up did. That
    can be a phase's only one, and the line then says peaks gave way to pins.
  - Bringing a removed window back after another peak took its place shows seven.
  - Two tabs changed at once: the last save wins.

  *Measured* (Windows, Python 3.12, `[dev]` with playwright). vitest 1497 passed. The fast suite: 29 787
  passed, 642 skipped, 30 xfailed and 3 failed. Two were tests to correct: one read the old order of a
  window's title, and one took a helper's name for a file read. Both pass in a run of their files alone.
  The third, `test_every_row_of_the_section_is_reached[params]`, passed when run by itself. The GUI
  browser tests in that run, which CI skips: 526 passed, 10 skipped for want of Firefox, and the 2 above
  that failed. The ten tests added took 95 s in one run there.

  Next: part C, starting with the strip. `take` and `pick` already do what its click needs, and `.aim` and
  `.chosen` are the marks its hover and its numbers join. The manual page has about 2 400 characters left.
- **2026-12-30** — part A is finished (#2743). On a mixture the Peaks graph left out the two tallest
  peaks of the whole pattern, because a phase with no window took the nearest one. It now takes the
  window of the lowest peak. The line beside the menu says how many peaks gave way, so it stays true.
  Pins, removing and the zoomable strip are not started.

  *Done.* `choosePeaks` takes a window from the phase that holds the most, and from the lowest peak
  among them. A phase never gives its last window. Of equal heights the later one goes, so the tallest
  peak of the pattern always stays. Where no phase holds two windows, one more opens. On `cpd-1a.prn`
  the six are fluorite at 28.28°, 47.02°, 55.77° and 87.38°, corundum at 35.16° and zincite at
  36.27°. The line reads "The strongest peak in each sixth of the pattern. 2 peaks gave way to show
  every phase."

  *Found by the code review and fixed.* One tall peak could make the page read a weak phase's Kα2 as
  its primary line. A reflection on a Kα2 image of its own phase left the list. A broad peak alone
  among sharp ones showed only its crown. A choice in `Show` moved the windows, against
  `gui/STYLE.md` principle 4. The share of χ² was a linear scan for each peak.

  *Known limits, left as they are.* The page holds neither a curve nor a scale for each phase, so all
  three need the server to send one, and none is asked for.
  - A strong phase whose every peak has a line of a dense weak phase under it is named after the weak
    one.
  - A peak of one phase on a taller phase's Kα2 line is left out of the list and the arrows.
  - A phase at zero scale can still get a window, where other phases' tails keep the model above the
    background at its lines. The entry below says it gets none, which holds only where they do not.

  *Settled by Claude* after a blind check that made the same picks: the words of the line, under the
  maintainer's instruction to change them by `gui/STYLE.md`, and the lowest peak among phases that
  hold equally many windows, under the same instruction.

  *Gotcha.* `reference/gui-guide.md` stands close under the manual's cap of 50 000 characters a page
  (`tests/test_manual.py`), so the Peaks text of part B needs a page split or a cut first.

  *Measured* (Windows, Python 3.12, `[dev]` with playwright). vitest 1454 passed. The GUI browser
  tests, which CI skips: 369 passed, 10 skipped for want of Firefox. The fast suite: 29 400 passed,
  636 skipped, and one failure, the page cap above. It passes since the page was cut, and only the
  manual's and the docs' tests were run again.

  Next: part B.
- **2026-12-30** — part A is built (#2743). The Peaks graph opens on the strongest peak in each sixth
  of the pattern, with a window for every phase that has a line in range. A `Show` menu offers the
  worst fitted and the strongest peaks, and a line says how they were chosen.

  *What B and C build on.* `peakList` returns every peak once, with its phase, hkl, width, height and
  share of χ². `choosePeaks` picks indices into that list, so an automatic choice that leaves room
  for pins takes a smaller `n` and drops the pinned peaks from what it may pick. A pin's key is the
  phase and the hkl, not `center`. `arrange` already lays out any number of windows, larger when
  there are fewer. `‹` and `›` already step through every peak and never onto Kα2, which is part of
  item 6. The windows a person stepped to live in `stepped`, keyed on the set of peaks, and a new fit
  drops them: pins replace that.

  *What was found.* The page holds no curve for each phase, so a peak two phases share is named after
  the phase whose own peaks are tallest. On `cpd-1a.prn` (1.15 % corundum) the nearest tick had named
  a fluorite Kα2 line at 136° corundum. That peak now goes to no window, and corundum's is its
  (1 0 4) at 35.16°. A result saved without hkl cannot tell a Kα2 line, so there it may still open.
  The width where peaks overlap is capped by the narrower side and by the peaks around it, as the
  mock-up measured it. A phase at zero scale draws no peak and gets no window.

  *Calls made.* Six windows open at every size, and the grid scrolls where they do not fit, because
  the design names sixths; until now the graph drew as many as fitted. The line stands beside the
  menu, as on the approved drawing, and wraps under it at 1400 px. `Data and model` lost its word
  `Show`, which the new menu took. A declared peak has no hkl, so the arrows reach it and no choice
  picks it. The Interactive tab's slider ranges still use the older `peakWindows`.

  Next: part B.
- **2026-12-30** — created. The Peaks view will say how it chose its windows and let a person choose
  their own; the design is approved and nothing is built. No open WP owns it: WP-2434 is closed, and
  WP-2378 holds only the compared fit that `Peak shape alone` drops. Next: part A.
