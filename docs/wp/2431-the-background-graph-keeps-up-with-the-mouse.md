# WP-2431 — the Background graph keeps up with the mouse, and zooms

Milestone: gui-overhaul · Status: 🔄 2026-12-28
Depends on: —
Priority: P2 2026-12-28 — a defect that costs a user a workaround: dropped clicks, and an undo that takes back the wrong step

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

- **2026-12-28** — created. No open WP owns the Background graph: 2129, 2218, 2368 and 2382
  built it and are closed, and 2378 (open) holds the swap's screenshots alone.
