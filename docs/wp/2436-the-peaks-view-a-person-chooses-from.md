# WP-2436 — the Peaks view says how its windows were chosen, and a person chooses them

Milestone: gui-overhaul · Status: 🔄 2026-12-30
Depends on: —
Priority: P2 2026-12-30 — a feature of the open milestone, its design approved by the maintainer

## Goal

The Peaks view opens on a set of windows that represents the pattern and every phase, and says how
they were chosen. A person adds, pins, removes and steps through peaks without being overwhelmed.

## Context

Yue, 2026-12-29: the view shows 6 peaks chosen by the software and does not say how; let the user
choose peaks easily without being overwhelmed. Yue approved the design below on 2026-12-30, and asked
for the part that fits the quota left, with another session to pick up the rest.

**Part A is built (#2743). Parts B and C are free to take.**

The code is `gui/src/lib/peakwin.ts` (`peakList`, `choosePeaks`, `arrange`, `howChosen`) and
`gui/src/next/Peaks.svelte`, whose picks reset whenever the set of peaks changes. `gui/CLAUDE.md` and `gui/STYLE.md` govern both.

### The design

1. **Which windows open first.** The strongest peak in each sixth of the pattern, and at least one
   window for every phase. Measured on 7 real fits: this set stayed on the same peak before and after
   the last stages in 35 of 41 windows, "worst fitted" in 23 of 42. Without the phase rule a phase was
   missed in 3 of 4 multi-phase fits, with it in none.
2. **The menu `Show`.** `Peaks across the pattern` (default), `Worst fitted peaks`, `Strongest peaks`.
   One line under it says how they were chosen. The menu changes only unpinned windows.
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
- [ ] **B.** Items 3 and 4: pins that persist, and removing with undo.
- [ ] **C.** Items 5 and 6: the overview strip, the typed 2θ and stepping.
- [ ] Tests with each part: vitest for the choosing rules, a browser test with real clicks, and the
      manual's Peaks section
- [ ] Skill: none, since an agent does not drive this view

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

- **2026-12-30** — created. The Peaks view will say how it chose its windows and let a person choose
  their own; the design is approved and nothing is built. No open WP owns it: WP-2434 is closed, and
  WP-2378 holds only the compared fit that `Peak shape alone` drops. Next: part A.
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
