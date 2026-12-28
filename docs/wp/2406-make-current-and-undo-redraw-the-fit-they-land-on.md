# WP-2406 — Make current and ⌘Z redraw the fit they land on

Milestone: gui-overhaul · Status: ✅ 2026-12-22 — the graph draws the step it lands on, and an unfitted one reads `Current values`; PR #2500
Depends on: —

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

- [x] See what the graph shows today after Make current and after ⌘Z, onto a fitted step and onto
      a step that only edited a value. Record it with real clicks.
- [x] Redraw on both moves through the path Accept uses. Time it on the fluorapatite example and
      on the largest shipped example.
- [x] Bring the maintainer the label for a curve that is not a fit, drawn in the real window.
      Drawn three ways on [the review page](https://github.com/yue-here/rietx-review/blob/84545c810dc63c1ec8977d76028d29ad42266633/2406/README.md);
      ruled `Current values` (Yue, 2026-12-22).
- [x] Tests: a browser test for each move, with real clicks, checking the drawn curve against
      the step's.
- [x] The manual's History section.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_gui_undo_browser.py tests/test_gui_server.py tests/test_gui_manual.py
npm --prefix gui test
```

CI runs no GUI browser tests, so the handover lists the browser files it ran and their counts.

## Handover log

- **2026-12-25** — two more places follow this WP's rule, from WP-2140's branch `gui-server-1225`. A run that was stopped
  or failed draws the last stage it kept. An edit applied from the Text tab keeps the curve on screen, as one from the
  Parameters tab does, and `Export` and the Report tab then name the fit's step.

- **2026-12-22, closing** — the name is ruled, and nothing else is open. Yue chose "Current
  values" on 2026-12-22 from `Current values`, `Calculated` and `Not refined`, drawn on the review
  page. That was his whole answer. The build already carried it, so no code changed. The watching
  window has used the same word since WP-2391, and the ruling covers it there.
  - **Shown to him, and not ruled:** the title names a curve one step behind the values by its
    step, `Step n0007`, after a further Apply. The page he answered said so, and he raised nothing.
  - **The HTML report stays refused at a redrawn fit.** A step does not record which channels its
    fit counted, so nothing can tell when the page's Rwp and its curve disagree. The reflections
    stay open at a step no fit gave, since the table states no esd, Rwp or status.
  - **Next:** nothing here. WP-1990 holds the task that would lift the export refusal.

- **2026-12-22** — built and drawn in draft PR #2500. After `Make current`, `⌘Z` or `⇧⌘Z` the
  Pattern graph now shows the calculated curve of the step the window lands on, with the Rwp and
  esds that step's fit recorded. It showed the measured points alone before. A step that only
  edited a value has a curve too, under a name that claims no fit. The maintainer chose the name. Three quick presses of `⌘Z` now
  always go back three steps.
  - **Today, before the change** (fluorapatite example, real clicks). After either move, onto a
    fitted step, an edited one or the root, the title read `Observed pattern`. No curve and no Rwp
    were drawn. Opening a project draws no curve either. That is not this WP's, and nobody has asked for it.
  - **Done.** `GuiSession.history_checkout` redraws through `_draw_head`, the half of WP-2392's
    `_stand_at` that Accept and Go back used, so all four moves are one path. `Branch from here…`
    and the Report's `Undo` use the same route and redraw too. The lock is held over checkout and
    redraw: a panel reads the model again when a state frame names a new head, so a frame between
    the two would have it read a step with no curve.
  - **Measured** (this Mac, load average 17 on 10 cores). A checkout with its redraw takes 68-72 ms
    (median) on fluorapatite (5753 points), and 2.4-2.7 ms without. On `nac` (59 498 points, the
    largest shipped example) it takes 55-61 ms at a fitted step and 169 ms at the root. From the
    key press to the new title in the page: 320-569 ms and 322-394 ms, at a load near 29. No limit
    skips the redraw.
  - **⌘Z pressed in a row.** The page dropped a press that came during a step. With the redraw,
    three presses 60-150 ms apart moved one step on fluorapatite, where they moved two or three
    before. Each press is now queued and taken in turn. A held key's repeats are not queued.
  - **The key grew** from 112 to 132 px. At 112 the longest candidate name was cut to
    `Current val…`, in the watching window too, which has used that name since WP-2391.
  - **Settled by Claude, checked blind** by a `decision-check` agent that saw the options and no pick.
    It chose the same three. (1) An older step that ran a fit keeps the title `Last fit`, as
    after Accept and Go back; the alternative was `Step n0003`, as in the watching window. (2) The
    exports that describe a fit are refused at a step no fit gave, as they were after any checkout
    (narrowed since, below).
    The CIF of an edited step otherwise carried the last fit's esd beside the edited cell. The
    alternative was to export without esds. The checker added that an agent's `live.result()` there
    would read `converged`, so that is refused too, and `live.report()` with it. (3) Queue the presses; the alternatives were to
    drop them as before, or to draw only the last. The last wins if a redraw ever takes about a
    second, since five presses would then take five.
  - **Which exports a redrawn fit refuses.** Settled by Claude on
    [DESIGN-RULES.md](../DESIGN-RULES.md) Rule 4: an unmeasured value never reads as an answer.
    This session's pick was to refuse every export of a fit. A blind checker's pick was to refuse
    only what would be false, and it was taken. Each file was written at a fit and at the same step
    drawn again (fluorapatite), and the two compared.

    | Export | At a redrawn fit | Why |
    |---|---|---|
    | refined CIF | refused | no su on cell, volume, distances or displacements, beside a line saying such a value depends on nothing refined |
    | phase fractions | refused | the fraction's esd is blank |
    | result JSON | refused | no esd on volumes, distances or fractions, no stages, and `status` reads `converged` |
    | HTML report | refused | its Rwp is the fit's, drawn over today's channels, and no node says which channels the fit counted. With the channels unchanged the file is the same, byte for byte |
    | reflections | open | the same file |
    | TOPAS, FullProf, GSAS | open | the same files |
    | GSAS-II | open | the values are the same and their su is absent, as after any checkout before |
    | instrument profile | open | the values are the same and each `stderr` is null |
    | series table, Console script | open | neither reads the drawn result |

    A step no fit gave refuses the same four. Its reflections are written, as `main` does after
    Accept. The watching window writes none: it refuses the export route (`watching.refuses`).
    Rebuilding the covariance would lift the refusal. That is a task in
    [WP-1990](1990-the-correlation-matrix-reaches-the-result.md).
  - **The review** (`/code-review high --fix`) made six findings, and all six are fixed.
    - A fit redrawn from its node is refused by the exports that state its esds or Rwp. Accept and
      Go back exported such a file until now. See the decision below.
    - Once an Apply moves past an unfitted step, the curve still on screen is named by its step,
      `Step n0007`. This is the watching window's form. It is a visible word, so the maintainer
      may want to rule on it with the other.
    - A `⇧⌘Z` pressed during a `⌘Z` was lost. Each queued press is now tested at its turn.
    - `live.report()` answered at an unfitted step where `live.result()` refused. Both refuse. A
      watching window still answers both, by WP-2391.
  - **Gotcha.** A press still queued when a click on another History row lands steps back from that
    row. It needs a click within the fraction of a second the queue takes to empty.
  - **Gates** (`[dev]` venv with playwright 1.66, macOS arm64, Python 3.12). The 22
    `tests/test_gui_*_browser.py` files, run alone: 213 passed, 10 skipped (the tooltip checks in
    browsers not installed here). vitest: 1260 passed. The fast suite with main at `156d1d46a`: 19 837 passed, 579
    skipped, 2 failed. Both failures were this branch's and are fixed. The guide was over its
    50 000-character cap, so the detail moved to the menus page. The inventory walk skipped its
    refit where a checkout had left a drawn result. The fast suite was not run again. After the fix
    and a merge of main, every `tests/test_gui_*.py` with the report, telemetry and hook tests gave
    1149 passed and 11 skipped. Each new test was seen to fail with its fix taken out.
    After the export change, the GUI server, watching, agent, file-menu, manual and docs tests gave
    600 passed, 1 skipped, the inventory browser file 16 passed, and vitest 1273 passed. The new browser
    tests cost 10 s in all.
- **2026-12-20** — created from WP-2390 § Follow-ons row G, by a ghostshift runner closing
  WP-2390. No open WP owns the redraw. Next: the first task.
