# WP-2406 — Make current and ⌘Z redraw the fit they land on

Milestone: gui-overhaul · Status: 🔄 2026-12-22 — claimed by @yue-here
Depends on: —
Priority: P3 2026-12-20 — a view over what the history already holds; a fit or an evaluate redraws it today

## Goal

When History's Make current or ⌘Z moves the window to another step, the Pattern graph draws that
step's calculated curve, as Accept and Go back on an agent's proposal already do.

## Context

**Source.** Row G of WP-2390 § Follow-ons, filed when WP-2390 closed (2026-12-20). Row G read:
"Make current and ⌘Z redraw the fit of the step they land on, as Accept and Go back do since
WP-2392 (about 130 ms on the fluorapatite example). Both can land on a step that only edited a
value, whose curve is not a 'Last fit', so the graph needs a word for it. The maintainer
accepted it as a separate change (2026-12-19)". WP-2392 § Answered by the maintainer,
2026-12-19, item 5 says the same. No open WP owns it. WP-2378 (the swap) built ⌘Z's walk over
the history and does not redraw the curve either.

It is filed under gui-overhaul because Make current and ⌘Z serve every GUI user, with or without
an agent.

**The seams** (read on `ac75008a5`, not run).

- Make current: `gui/src/next/History.svelte`, the `current` item and the offer's button.
- ⌘Z and ⇧⌘Z: `checkoutStep` and `nodeStep` in `gui/src/next/Frame.svelte`. A comment there
  notes that "a checkout leaves no fit".
- How Accept and Go back redraw: `gui/src/next/AgentBar.svelte` and the server's checkout in
  `GuiSession.history_checkout` (`src/rietx/gui/session.py`).
- History nodes store state, never curves (root CLAUDE.md), so a redraw computes the curve. The
  130 ms is WP-2392's figure on one example, not re-measured here.

**The open call.** A step that only edited a value was never fitted, so its curve is a
calculation at those values and not a "Last fit". What the graph calls it is a word on the main
user surface, and visual, so it goes to the maintainer (`docs/rulings.md` § Triggers,
2026-11-06). Settle the mechanism first and bring the word with a picture.

**Tier.** No threshold. If the redraw is skipped above some cost, that limit is new judgement and
is recorded as such.

## Non-goals

- Accept and Go back, which redraw already (WP-2392).
- Storing curves in the history. It would multiply a node's size about a hundredfold (root
  CLAUDE.md, History nodes).

## Tasks

- [ ] See what the graph shows today after Make current and after ⌘Z, onto a fitted step and onto
      a step that only edited a value. Record it with real clicks.
- [ ] Redraw on both moves through the path Accept uses. Time it on the fluorapatite example and
      on the largest shipped example.
- [ ] Bring the maintainer the label for a curve that is not a fit, drawn in the real window.
- [ ] Tests: a browser test for each move, with real clicks, checking the drawn curve against
      the step's.
- [ ] The manual's History section.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_gui_undo_browser.py tests/test_gui_server.py tests/test_gui_manual.py
npm --prefix gui test
```

CI runs no GUI browser tests, so the handover lists the browser files it ran and their counts.

## Handover log

- **2026-12-20** — created from WP-2390 § Follow-ons row G, by a ghostshift runner closing
  WP-2390. No open WP owns the redraw. Next: the first task.
