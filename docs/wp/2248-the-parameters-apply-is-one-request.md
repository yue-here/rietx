# WP-2248 — the Parameters Apply is one request: a `positions` arm on `PATCH /api/params`

Milestone: gui-overhaul · Status: 🔄 2026-12-02 — claimed by a ghostshift runner
Depends on: —
Priority: P2 2026-12-02 — a defect that fires wrongly and costs a user a workaround: a refused position leaves the rest of the Apply landed, so the history gains a node the user did not get whole, and undoing it is a checkout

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

- **2026-12-02** — filed. No open WP owns this: WP-2126, which found it, is closed and sent it to
  the milestone's owed list, and no open WP cites `structure/position`. Reproduced on
  `b0f9d6ed9` with real clicks at `/next` and on today's page, as § The defect says. Next: the
  server arm.
