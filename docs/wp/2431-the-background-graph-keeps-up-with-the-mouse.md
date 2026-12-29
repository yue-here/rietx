# WP-2431 — the Background graph keeps up with the mouse, and zooms

Milestone: gui-overhaul · Status: ✅ 2026-12-29 — a point shows on the press, every click counts, ⌘Z takes back the edit it follows, and the graph zooms (PR #2697)
Depends on: —

## Goal

On the Background graph a placed point shows on the press, every click counts, ⌘Z takes
back the edit it follows, and the graph zooms close enough to judge a low background.

## Context

Yue tested the GUI on 2026-12-28 and wrote:

> Background: manual point refresh is very slow. Cmd-z doesn't work as expected—placing a
> point then undoing does not remove it immediately. More zoom levels are needed

A check of main on the same day found the causes, on three patterns of 5 750, 22 003 and
59 498 channels:

- The server compiled the model and built the band before it served the curve
  (`src/rietx/gui/background.py`), and the page drew nothing until then.
- The graph took no gesture while an edit was pending, so quick clicks were dropped.
- ⌘Z did not know of an edit on its way, so it took back the step before it. The same held
  for every edit in the window.
- A press on the graph cancelled the browser's default, so a text field kept the focus and
  ⌘Z with it.
- The graph had no zoom.

**Rules.** The curve's numbers are bit-identical whichever request serves them. A band is
drawn only over the curve of its own answer. Tier: none of this adds a heuristic.

**The zoom call is settled by Claude under gui/STYLE.md rule 6 and the other graphs'
convention**: the same gestures and the same `Show all` as the other graphs, in 2θ and in
height. A click still places a point and a drag on a point still moves it.

**A double-click takes back the point its first click placed. Settled by Claude under
gui/STYLE.md rule 6** ("double-click to show everything... Double-click does nothing else"),
checked blind by a second agent with the same pick. The other way was to hold every point back
for 300 ms, as the Peaks picker does, which is the wait Yue reported. The cost: History keeps
one abandoned step, and a double-click after ⌘Z probably empties what ⇧⌘Z could redo (not
measured).

**Where `Show all` stands waits on Yue.** On the title line, where the Pattern graph has it, it
folded Type into a menu in a 1440 px window and put the line on two rows at 1024 px. So it is on
the plot's top right corner, and only while the graph is zoomed.

## Non-goals

- What a refit does to a manual background, and any change to its curve.
- The Series page and `gui/series.py` (PR #2693 holds them).
- The Peaks workflow on the Pattern graph, where a second click elsewhere within 300 ms of
  the first drops the first (`next/Pattern.svelte`, `ADD_DELAY_MS`). Seen, not fixed here.

## Tasks

- [x] The curve is served ahead of the compile and the band, and drawn in that order
- [x] Every click counts, in order, and shows on the press
- [x] ⌘Z waits for any edit on its way, then takes that edit back
- [x] A press on the graph takes the focus from a text field
- [x] No ghost point stays after an undo
- [x] Zoom, with the shared gestures and `Show all`
- [x] Tests with a real mouse, the manual and the help box
- [x] Skill: none. No verb, field or code an agent calls changed

## Acceptance

`tests/test_gui_background_points_browser.py` passes here and fails on main, and the
curve alone equals the whole answer's bit for bit:

```sh
.venv/bin/python -m pytest tests/test_gui_background.py tests/test_gui_background_points_browser.py
npm --prefix gui test && npm --prefix gui run check
```

## Handover log

- **2026-12-29** — closed. A person placing background points now sees each one as they press, can
  click as fast as they like, and can undo at once and get the point they just placed taken back.
  They can also zoom in until the background fills the graph, so a low background under tall peaks
  can be judged. The band of uncertainty follows the curve, a little later than before on the
  largest patterns. The undo repair covers every edit in the window, not only this graph.

  *Done.* `GET /api/background?band=0` answers the curve without a compile
  (`gui/background.py:curve_answer`). `next/edits.ts` is one queue for the window's edits:
  `api.ts` registers every request that edits, ⌘Z and Apply take turns on it, and Refine and
  opening another project wait for it. `next/Background.svelte` draws an edit before its answer
  (`withOps`), asks for the curve ahead of every other panel, then for the band. A step back is
  drawn from the curve already held for that node. The zoom is `rxplot.mjs`'s gestures on this
  graph's own canvas.

  *Measured*, Windows 11 (3900X), another shift's tests running, headless chromium, three presses
  each. A band time is when the drawing last changed.

  | | 5 750 channels | 22 003 | 59 498 |
  |---|---|---|---|
  | point seen, before | 182-190 ms | 326-368 | 505-1405 |
  | point seen, after | 0-1 ms | 0-1 | 0-1 |
  | its curve, after | 68-243 ms | 132-186 | 217-557 |
  | its band, after | 196-1166 ms | 401-482 | 711-1876 |
  | undo seen, before | 323-400 ms | 538-714 | 990-1034 |
  | undo seen, after | 14-25 ms | 29-43 | 34-47 |
  | its band, after | 357-504 ms | 561-698 | 1493-1652 |
  | of six clicks 50 ms apart, before | 0-1 | 2 | 0 |
  | after | 6 | 6 | 6 |

  Before, the band came with the curve. On a quieter machine the band of an undo on the largest
  pattern was answered 948-1005 ms after the key, against 873-925 before. The curve is equal bit for
  bit for five kinds of background (`test_the_curve_alone_is_the_whole_answers_curve`).

  *Tests*, `[dev]`, Python 3.12, Windows 11, six workers beside another shift. The fast selection
  ran on this branch with main at `95ae774d`: 28 675 passed, 656 skipped, 30 xfailed, and one failed,
  the GUI guide page 207 characters over its cap. The page is trimmed and the check passes. Main's
  next two merges (WP-2319 in the tests, WP-1933 in the docs) are merged in, and only the files
  they and this branch touch were run again. The
  fast selection gains seven cases, all passes, 0.9 s in all. The added browser file is one more
  skip where playwright is missing. The 13 browser files on this graph, undo and the Refinement page:
  201 passed and 10 skipped, all Firefox cases, since this PC has no Firefox for playwright. The
  first twelve new browser cases all fail on the code before.
  Vitest: 1 408 passed. svelte-check: no errors. The manual builds under `-W`.

  *The full suite did not run, and no slow nightly was started* (the shift lead's call): the curve
  is equal bit for bit, and the one change on a fit's path moves the four-line list of background
  component paths out of `compile_model` into `model.forward.background_component_paths`, unchanged.

  *Code review.* `/code-review high --fix` found nine defects and all nine were fixed: an edit
  landing in the next project, a hold landing on a renumbered point, a double-click taking back a
  step it did not make, points before a Refine merged into one undo step, a zoom of no width, an
  old frame after a hidden refit, a pending hold lost, a History move read as known, and "Band
  refused" shown for a run. Five have a test. The last four in this list were fixed by reading
  the code, and none of those has a test of its own.

  *The other graphs.* A press on Pattern, Peaks, Structure and this graph takes the focus from a
  text field. A press on a peak's lens did not, and now does. Alt-drag on Pattern still does not.

  *Not done.* The Peaks picker still drops the first of two clicks elsewhere within 300 ms
  (§ Non-goals). No open WP owns it.

  *Next.* Yue looks at where `Show all` stands. Then nothing is left here.

- **2026-12-28** — created. No open WP owns the Background graph: 2129, 2218, 2368 and 2382
  built it and are closed, and 2378 (open) holds the swap's screenshots alone.
