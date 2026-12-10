# WP-2248 — the Parameters Apply is one request: a `positions` arm on `PATCH /api/params`

Milestone: gui-overhaul · Status: ✅ 2026-12-02 — the Parameters Apply is one request on both pages; PR #1968
Depends on: —

## Goal

The Parameters panel's Apply, at `/next` and on today's page, sends one request. A typed atom
position travels in a `positions` arm of `PATCH /api/params`, so the server rehearses every arm
before it commits any. A refused position leaves the model, the head and the history as they
were, and the refusal names the atom.

## Context

### The defect, reproduced on `b0f9d6ed9`

Both pages' Apply (`gui/src/next/Params.svelte:apply`, `gui/src/panels/Params.svelte:apply`)
send `PATCH /api/params` with the values, vary flags, holds, limits and restraints, then one
`POST /api/structure/position` per moved atom. The PATCH is all or nothing since WP-2126's fix
round (`session.rehearse` runs the arms on a history-free copy first). The position requests are
outside it.

Reproduced with real clicks in chromium on both pages, on the browser tests' LaB6 project with an
atom X1 added at (0.3, 0.3, 0.3), Wyckoff 8g, which moves only along [1 1 1]. Type B's Biso as
0.77 and X1's x as 0.31, then press Apply. The panel then shows the refusal "phases.0.atoms.2
moves only along [1 1 1], so it cannot reach (0.31, 0.3, 0.3)". Biso reads 0.77, the head has
moved by one `set_value` node holding only the Biso, and the position is still pending. Today's
page also echoed `# phases.0.atoms.2 moved to [0.31,0.3,0.3]` to the console before the request
that refused it.

A position is refused whenever the typed coordinates leave the site. At a site whose
coordinates are tied (x, x, x; x, x, z), y and z are drawn as editable and the client sends the
stored ones, so typing x alone is refused, with the nearest reachable position named.

### The seam

- `src/rietx/gui/session.py`: `params_patch`, `_param_arms`, `_apply_param_arms` (the arms in
  the route's order, run twice: on the rehearsal copy and then for real), `structure_position`
  (the one-atom route, WP-1215), and `symmetry.position_values`, which projects a typed position
  onto the site's `…dof.k` displacements or refuses with the nearest reachable position.
- The client: both `Params.svelte` `apply()` functions, and `panels/Model.svelte:apply`, which
  sends `patchParams`, then one `position` per atom, then the model patches.
- `gui/src/api.ts`: `patchParams` and `position`.
- The manual's GUI chapter that names the route (`tests/test_gui_manual.py` partitions routes).

### Siblings (survey of `gui/src` on `b0f9d6ed9`)

Every handler that sends two or more state-changing requests for one action:

1. `next/Params.svelte:apply` and 2. `panels/Params.svelte:apply`: the PATCH, then positions.
   This WP.
3. `panels/Model.svelte:apply`: `patchParams`, positions, `patchStructure`, `patchInstrument`.
   This WP folds the positions into the PATCH. The two whole-model patches after it stay
   separate requests; see Non-goals.
4. `next/Instrument.svelte:apply`: `patchInstrument`, then `patchParams` with the typed values.
   WP-2229's review drops values whose parameter the model edit ended, but any other refusal of
   the values leaves the instrument edit applied.
5. `next/Frame.svelte:applyAll` and `App.svelte:applyParams`/`applyPending`: the Text, Parameters,
   Interactive and Plan panels' applies in turn. Documented as deliberate ("each panel's apply is
   its own node, as on today's page").
6. Apply-then-run (`Frame.svelte` `runStage`/`refine`, `App.svelte` `refine`/`runPlanStage`): a
   refused run leaves the applied edits. A run's refusal is a busy server or a bad stage, and the
   edits stand on their own.

### Tier

No flag, threshold or automatic action. The change is transport: the same verbs, the same
refusals, applied whole or not at all.

## Non-goals

- The Model panel's whole-model patches (sibling 3) and the Instrument dialog's model-then-values
  order (sibling 4). Each would need its own arm on another route; the Model panel is retired at
  the `/next` swap. Listed in `docs/milestones/gui-overhaul.md` § Owed to the port.
- The cross-panel applies (siblings 5 and 6), which are deliberately separate nodes.
- Moving tied coordinates with the one typed (x, x, x): a display question for the atom table.

## Tasks

- [x] Server: a `positions` arm on `PATCH /api/params`, `{atom path: [x, y, z]}`, applied after
  the values and before the vary flags, as one `set_values` node for every moved atom; refused in
  the rehearsal like every other arm, naming the atom; `changed.positions` names the values set
  per atom. `structure_position` shares the projection. Server tests.
- [x] Client: both `Params.svelte` and `panels/Model.svelte` send the positions in the PATCH;
  the console echoes only what landed. Vitest, svelte-check, the dist rebuilt.
- [x] A browser test: the reproduction above, with real clicks, finds nothing applied after the
  refusal.
- [x] Manual: the GUI chapter that names the route, and the owed list in the milestone record.
- [x] Skill: none. The agent skill drives the python API, which has no such route.

## Acceptance

```sh
npm --prefix gui ci && npm --prefix gui run build
npm --prefix gui test && npm --prefix gui run check
.venv/bin/python -m pytest tests/test_gui_server.py tests/test_gui_manual.py tests/test_gui_dist.py
.venv/bin/python -m pytest tests/*_browser.py
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

## References

- WP-2126 § Follow-ups, "Positions after the PATCH"; `docs/milestones/gui-overhaul.md` § Owed to
  the port.

## Handover log

- **2026-12-05** — The post-close commit is logged (close-only bundle, PR #2039). On
  2026-12-03 `590aaf034` brought `gui/CLAUDE.md` back under its rulebook budget before PR #1968
  merged (`e356e468d`). Its coordinate rule now names only the PATCH `positions` arm the client
  sends, and the one-atom POST route stays documented in the manual's `gui-power.md`. The
  status stays ✅, and nothing is next.

- **2026-12-02** — closed, PR #1968. The Parameters Apply sends one request on both pages, so a
  position an atom's site cannot reach refuses the whole Apply. The model, the head and the
  history stay as they were, and every edit stays pending. Before, the values landed as a node
  and the position was refused after them. The fix is a `positions` arm on `PATCH /api/params`,
  rehearsed with the other arms. Two siblings stay open in the milestone's owed list.

  *Done.* Server: the arm, after the values and before the vary flags, one `set_values` node for
  every atom that moves; a `null` axis is the atom's own coordinate where the values arm left
  it; `POST /api/structure/position` shares the projection (`session._position_values`). Client:
  both `Params.svelte` and `panels/Model.svelte` send positions in the PATCH; both Parameters
  panels echo only what landed, in the route's order; `api.position` removed. Tests: two server
  tests, two vitest cases in `next/pending.test.ts`, `App.test.ts`'s Model-panel case rewritten,
  and `tests/test_gui_apply_browser.py` (both pages, real clicks), which fails on main's dist.
  Manual (`reference/gui-power.md`), `gui/CLAUDE.md`'s coordinate rule, the owed list.

  *Review* (`/code-review high --fix`): four findings. Fixed: an untyped axis was filled from
  the rows read before the PATCH, so a value moving the atom earlier in the same Apply was put
  back or refused (now `null`, filled server-side); today's panel echoed in the wrong order and
  echoed atoms that did not move. Declined: the Model panel's echo counts a retyped atom as
  moved (pre-existing, today's page, retired at the swap); the one-atom route's code for a
  wrong-length list is now `INVALID_REQUEST` rather than `MODEL_REFUSED` (no client reads it).

  *Measured* (macOS arm64, Python 3.12 venv, `[dev]` plus playwright, so the browser files run
  here and skip in CI): fast selection 16786 passed, 468 skipped, 31 xfailed, 0 failed, at a
  load of about 9 beside another suite. The added tests are four cases: the two server tests
  (0.9 s together) and the browser test's two pages (19.6 s, one run's figure); in CI's venv
  the browser module is one more skip. All nine GUI browser files, 88 passed, on the final tree.
  Vitest 1104 passed in 73 files; svelte-check 0 errors over 512 files;
  `tests/test_gui_server.py` 205 passed. The browser test fails on main's dist (the head moves
  by one node) and passes on this branch's.

  *Generality.* Not dispatched: no `_audit.py` change and no heuristic added. *Lanes:* none.

  *Siblings not fixed* (§ Siblings): today's Model panel sends its params PATCH, then a whole
  structure and a whole instrument; the `/next` Instrument dialog sends the instrument, then the
  values. Each needs an arm on another route. Both are in `docs/milestones/gui-overhaul.md`
  § Owed to the port. The cross-panel applies are one node per panel by design.

  *Settled by Claude:* positions are their own node after the values, not folded into the
  values' node, since the projection must read the structure the values left; the one-atom
  route stays, documented and unused by the GUI; an untyped axis is `null`.

  Next: none here. The owed list's two siblings are the next atomicity work.

- **2026-12-02** — filed. No open WP owns this: WP-2126, which found it, is closed and sent it to
  the milestone's owed list, and no open WP cites `structure/position`. Reproduced on
  `b0f9d6ed9` with real clicks at `/next` and on today's page, as § The defect says. Next: the
  server arm.
