# WP-2386 — the start screen keeps the examples in view

Milestone: gui-overhaul · Status: ✅ 2026-12-19 — five recents and a Show all button, so the examples stay on screen; the list keeps 20 projects; PR #PRNUM, whose merge waits on the maintainer's look
Depends on: 2131 (the start screen); 2378 (the swap)

## Goal

The start screen shows the example projects without scrolling, however many projects a person
has opened. The rest of the recent list is one click away.

## Context

### What the maintainer said

Yue, 2026-12-19: "On the loading screen, the examples are at the very bottom. Does the list of
most recent projects extend indefinitely? Can you think about how best to include it and the
best practice for the recent file screen? I'm thinking things like VS Code or Microsoft Word."

### The answer to the question

No. The server kept 12 projects (`gui/session.py:_MAX_RECENT`) and the page drew all of them.

- **What is stored.** `recent.json` in the state directory (`~/.rietx` by default): each
  project's path, the time it was last opened, and its phases with their space groups. Opening
  one more project drops the oldest entry. No project on disk is touched.
- **A project that has moved or been deleted** stays on the list as `Not found`. Clicking it
  offers `Locate…` and `Remove from list` (WP-2131). `File › Open recent` greys it.
- **What was wrong.** A row is 53 px tall. With 12 rows the Examples heading sat at 791 px in a
  1280 × 800 window and at 800 px in a 1440 × 900 one. Both examples were out of sight in the
  first, and the second example's foot was in the second.

### Practice

Read 2026-12-19, in each open program's own source on its main branch or in its vendor's
documentation. The full table is in `docs/practice.md` § The start screen's recent list and its
examples. VS Code and Blender both show five recents and reach the rest from one control under
them. QGIS, the nearest scientific program with a start page, keeps 20. No program read lets its
recents push its samples or lessons off the screen.

### Seams

- `gui/src/next/Start.svelte` draws the screen. `gui/src/lib/filemenu.ts` names the rows of
  `File › Open recent`, which the command palette also lists.
- **No click moves the layout unless it asks to** (`gui/STYLE.md`, principle 4). Show all asks.
- **Tier.** No rule here reads data or decides for a fit, so no row joins `rietx._audit`.

### Settled by Claude

Under the maintainer's request and the practice above. Each is a constant or a few lines to
reverse.

1. **Five rows, then `Show all` with the count**, opening in place. VS Code opens a searchable
   picker instead. Opening in place keeps each row's folder, date and ⋯ menu, which a picker
   row would lose.
2. **Examples stay under Recent.** A person who returns wants their own project first, and
   five rows leave the examples in view down to a 720 px window. Word puts its templates above
   its recents, and VS Code puts its lessons beside them.
3. **The list keeps 20, up from 12.** QGIS's number, and `File › Open recent` still fits a
   720 px window with it. Word and JetBrains keep 50, which would need a scrolling menu.
4. **A long folder is cut at its start.** It was cut at its end, which hid what tells two
   projects of one name apart. `File › Open recent` and the palette show no folder, so two rows
   of one name there carry it in brackets.

## Non-goals

- **Pinning.** Word and QGIS have it. VS Code's start page and Blender's have none, and Word now
  moves people to a separate Favorites list. With 20 entries, a pin saves one click.
- **A search box.** JetBrains has one, over 50 projects. ⌘K already finds a recent project by name.
- **Clear the list on this screen.** It is in `File › Open recent`, where Blender keeps its own.
- **Thumbnails.** QGIS draws one. A pattern's thumbnail would need every listed project read.

## Tasks

- [x] The start screen shows five recents and `Show all`; a long folder is cut at its start; an
      example's whole description is its tooltip.
- [x] The list keeps 20; two recent projects of one name are told apart in the File menu.
- [x] `tests/test_gui_start_browser.py`: 0, 1, 5, 6 and 40 recents at 1280 × 800 and
      1440 × 900, long paths, two projects of one name, a missing project.
- [x] `docs/practice.md`, `gui/STYLE.md` and the manual's quick start.
- [x] Skill: none. An agent driving rietx never meets this screen.

## Acceptance

With 40 recent projects, both examples are inside a 1280 × 800 and a 1440 × 900 window.

```sh
.venv/bin/python -m pytest tests/test_gui_start_browser.py
npm --prefix gui test && npm --prefix gui run check
```

## References

- `docs/practice.md` § The start screen's recent list and its examples.

## Handover log

HANDOVER
