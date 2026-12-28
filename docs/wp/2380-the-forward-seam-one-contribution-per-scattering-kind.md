# WP-2380 — The forward seam: every reflection row of a phase, labelled by harmonic, one contribution per scattering kind

Milestone: unscheduled · Status: ✅ 2026-12-27 — built and merged from outside as PR #2337, bit-identical on every fixture
Track: Data and metadata in, a structure out
Depends on: — (main only; 1993 soft, its (h k l m) rows (#2300) are the first real-q rows the block will carry)

## Goal

`compile_model` builds one row block per phase: every reflection row of the phase
(main reflections included), each labelled by its harmonic index, with one
contribution per scattering kind (nuclear, magnetic). Each contribution owns any
coherent sum within its kind and returns its |F|² per row. The kinds' intensities add,
and each row carries a slot naming the width family each of its contributions draws.
WP-1326's propagation vector and WP-1327's magnetic space group both fill the block.
Every shipped fixture stays bit-identical, and a stub contribution attached in a test
appears on its own row and nowhere else.

## Context

**Why this WP exists.** On #678 (2026-10-08) the maintainer ruled that every chunk from the
modulation schema onward waits "for the magnetic forward seam", and no file on `main` defines that seam. The
definition was proposed on #678 on 2026-10-20 ("one hook per phase that contributes
extra reflection rows together with its own F² callable") and corrected there on
2026-12-17 in two ways:

1. **Every reflection row of the phase, not the satellite rows alone.** A displacive
   modulation lowers the main reflections as well as adding satellites (the nuclear
   modulated structure factor), and a
   cone's uniform moment adds magnetic intensity to them (the
   magnetic Fourier structure factor). A hook on satellite
   rows alone would have to be re-cut by the nuclear structure factor. So the block
   carries every row, labelled by its harmonic index (0 on a main reflection), with one
   contribution per scattering kind. Each contribution owns any coherent sum within its
   kind, and the kinds' intensities add.
2. **A width-family slot on every row.** It names the family each contribution draws:
   nuclear by default, a satellite family, or WP-1343's separate magnetic family where
   that is active. The slot cannot simply point at WP-1343's family. On `main` that
   family is built only in a Rietveld fit with a moment model (`CompiledModel.mag_split`),
   while the profile rung (#1452) is a Pawley fit whose satellites are often
   nuclear.

Cut by the contributor on two texts of #678: the 2026-10-08 comment gives each chunk its
own WP, numbered when it is cut, and the ruling of 2026-12-22 on ask 4 allows PRs beside
the superspace PR while they touch different files. No open WP owns the seam. WP-1326 (✅) and WP-1327 (🔄, every
task landed) built the two tracks it joins. WP-1343 (🔄) built the magnetic width
family it reads. WP-1993 owns the satellite rows, not their intensity.

**Where it sits on `main`** (checked at `dce392764`; line numbers move):

- `CompiledPhase` (`model/forward.py:1286`) carries the two tracks side by side:
  `satellites` and `nuclear_mask` (WP-1326, ~l. 1386–1397), `magnetic` and
  `nuclear_absent` (WP-1327, ~l. 1398–1425), and `batch_mag` (WP-1343).
- `CompiledModel._nuclear_f2` (l. 2580) is the hook the definition names. Its docstring
  says "**A satellite is a position, not a structure factor** (WP-1326)". It multiplies
  ⟨|F|²⟩ by `nuclear_mask`, which is exactly zero on a satellite row and on a row the
  magnetic group's dropped glides forbid. `_nuclear_mask` (l. 2559) returns `None`, never
  ones, for a phase with neither track, "so such a phase reaches the same arithmetic in
  the same order".
- `_magnetic_f2` (l. 2636) and `_total_f2` (l. 2655): the kinds already add, in fm², under
  one scale, and "the addition happens **only** where a magnetic term exists". That
  order is what keeps a non-magnetic phase bit-identical, and the block must keep it.
- The analytic structural columns apply the same mask (l. ~4087–4091: "applied here so
  the analytic column and the residual cannot disagree about a row"). The block is read
  by both places and never re-derived in either.
- `phase_peaks(…, component=0|1)` (l. 3083) and `mag_split` (l. 3045) draw the magnetic
  component on its own frozen family (WP-1343). The decision is made in `compile_model`
  at l. ~6547–6573, from `moving_paths`.
- `compile_model` (l. 6155) runs two branches at l. ~6483–6511: `propagation_vector` →
  `satellite_reflections` + `merge_satellites`, and `magnetic_wanted` (l. 5695, "the one
  authority on that dispatch") → `magnetic_reflections` + `merge_magnetic`. The comment
  reads "The schema refuses a k beside a moment model, so at most one of the two
  branches runs."
- Refusals: `MAGNETIC_SOURCE_KINDS = frozenset({"neutron_cw"})`
  (`crystallography/magnetic/scattering.py:102`), and `refuse_moment_model_with_k`
  (`schemas/structure.py:1416`).
- `ReflectionSet.satellite_order` (`crystallography/symmetry.py:1761`) is `None` on a
  phase without k, and the history format stores it that way (`schemas/history.py:336`).
  The block's harmonic label is its own array (0 on every main row). It never rewrites
  `satellite_order`, so no stored history changes.

**Readers outside the two files** that must not change: `refine.py`, `solve/cost.py`,
`solve/fourier.py`, `report/magnetic.py` and `strategy/staged.py` read `nuclear_mask`,
`nuclear_absent`, `satellites`, `batch_mag` or `_total_f2`. Those names keep their
values. Whether they become projections of the block or stay its inputs is the build's
call, recorded in the handover, provided no reader outside this WP's files changes.

**Off this WP's path.** `forward_tof.CompiledTOFModel` refuses both a propagation vector
and a moment (`model/forward_tof.py` ~l. 1315–1326), so a bank never reaches the block.
The traced backends refuse a magnetic phase (`backend/traced.py:132`) and see
`nuclear_mask` lifted onto `xp`. The compiled tier (`model/compiled.py`) reads neither
mask. All three stay as they are.

**Files it may touch:** `src/rietx/model/forward.py`,
`src/rietx/crystallography/magnetic/scattering.py` and tests. No schema change, no
SCHEMA bump, no new public name and no new physics. `CompiledModel` is off the derived
API surface (`tests/api_surface.py`, `EXCLUDED_TYPES`), so a field on `CompiledPhase` is
not a public name.

**Invariants it must keep** (root CLAUDE.md): frozen-per-stage discreteness (the block
is built at stage compile and never changes during a least-squares run); fp64; no
pydantic in the hot loop; a frozen numpy constant is never put on the left of an
operator against a θ-derived value (`_nuclear_mask` already lifts it); and "an
analytic Jacobian branch claims what one parameter *name* reaches". The stub in the
acceptance is constant in θ, so it adds no column. A θ-dependent contribution (a modulated
structure factor) brings its own derivative, or declares its reach so that `_column_extras` routes
it to the whole-model FD column, in its own WP.

**A declared name is a claim** (WP-1076). The width slot's vocabulary holds only the
members `main` writes: the phase's family, and WP-1343's magnetic family where
`mag_split` holds. A satellite family enters with the WP that builds it (the profile-only
rung or the satellite widths), never before its writer exists.

**Tier of the rules it adds:** none. No diagnostic code, no module-level number, no
default at a `DEFAULT_SEATS` seat, no record field and no `suggestion=` site. If the
refactor moves an existing module-level number, its row's name moves in
`_audit.ROWS` and `UNAUDITED_BASELINE` together, with the value unchanged. The topic
is a refactor that must reproduce every number, which is verification (DESIGN-RULES
rule 2), and it needs no validation reference.

**What it unblocks.** The profile-only rung of #678 (a profile-only `Phase.modulation`; Pawley rows at a real
q read the harmonic label and the width slot), the waves on `Atom`, the
magnetic Fourier structure factor (a magnetic contribution) and the nuclear
modulated structure factor (the nuclear contribution's second form). Each plugs in as
a contribution, so neither the row list nor `compile_model`'s branches are re-cut.

## Non-goals

- Any structure factor at a satellite, magnetic or nuclear. Satellites
  still contribute exactly zero after this WP.
- `Phase.modulation`, waves on `Atom`, a real-q row source, and any change to a schema
  or the history format (the profile-only rung and the waves; the real-q rows are #2300).
- A satellite width family, or any width that depends on the harmonic.
- A traced twin of the magnetic term; a bank (`forward_tof.py`, #1868's T-6, and #362's
  accessor seam).
- A change of behaviour in `refuse_moment_model_with_k`, `MAGNETIC_SOURCE_KINDS` or
  `magnetic_wanted`. They are reached through the block and keep their messages.
- More than one modulation vector (#2330).

## Tasks

- [x] Baseline: capture `main`'s outputs (y_calc per phase and line, per-row |F|² for each
      kind, the component draws, the analytic Jacobian) for every fixture family named
      under Acceptance, from a second worktree at the base commit, into the session's
      scratch directory. Record the base commit and the per-family counts in the
      handover. Never `git stash`.
- [x] The row block on `CompiledPhase`: the harmonic label per row (0 on every main
      row), the contribution list (nuclear always; magnetic where `magnetic_wanted`),
      and the width slot per (row, contribution). Both tracks fill it in
      `compile_model`, and "at most one of the two branches runs" becomes an assertion
      in the fill.
- [x] `_nuclear_f2`, `_magnetic_f2`, `_total_f2` and the structural-column mask read
      the block. The dispatch is per row, in the same arithmetic order, and satellites
      stay exactly zero.
- [x] `phase_peaks(component=…)` and `mag_split` read the width slot. WP-1343's split is
      unchanged.
- [x] The refusals are reached through the block's fill (`magnetic_wanted`'s dispatch,
      `MAGNETIC_SOURCE_KINDS`; `refuse_moment_model_with_k` is unchanged in the schema
      and asserted in the fill), with their messages byte for byte.
- [x] Tests (`tests/test_forward_seam.py`, new): the negative arm per fixture family
      against the baseline, by `np.array_equal`; the positive arms below, each run on
      the base commit first to show it fails there.
- [x] Skill: none expected (no user-facing change); say why at handover.

## Acceptance

**Negative arm: every shipped forward, satellite and magnetic fixture is bit-identical**
(`np.array_equal` against the baseline, never a tolerance). The families are: the
backend goldens (`tests/data/backend_goldens/`, `tests/test_cross_backend.py`); the
batched and compiled forward (`tests/test_batched_forward.py`,
`tests/test_compiled_kernels.py`, run with `RIETX_COMPILED=0` as well); the WP-1326
satellite fixtures, with satellites still exactly zero (`tests/test_satellites.py`,
`tests/test_satellites_acceptance.py`); the WP-1327 magnetic fixtures, including
Cr₂WO₆'s (0 0 1) and (1 0 2) on the k = 0 path (`tests/test_acceptance_magnetic.py`,
`tests/test_acceptance_magnetic_lamno3.py`); WP-1343's separate width family
(`tests/test_magnetic_width_k_zero.py`, `tests/test_magnetic_width_k_half.py`,
`tests/test_magnetic_width_absence_mask.py`); and the bank's refusals
(`tests/test_forward_tof.py`).

**Positive arm: a stub contribution appears on its row only.** A test attaches,
through the block, a contribution whose |F|² is a constant c on one chosen row and
zero on every other row. On a satellite row (a WP-1326 fixture), y_calc changes by
exactly that row's single-peak curve at c and is bit-identical outside the row's frozen
window. On a main row (harmonic 0), the stub adds to the row's nuclear intensity. On a
`mag_split` phase, a stub declared on the magnetic family draws on that family's
windows. Today's two-branch code cannot express any of the three, so each fails on the
base commit.

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup tests/test_forward_seam.py tests/test_satellites.py tests/test_satellites_acceptance.py tests/test_acceptance_magnetic.py tests/test_acceptance_magnetic_lamno3.py tests/test_magnetic_width_k_zero.py tests/test_magnetic_width_k_half.py tests/test_magnetic_width_absence_mask.py tests/test_batched_forward.py tests/test_compiled_kernels.py tests/test_cross_backend.py tests/test_forward_tof.py
.venv/bin/python -m pytest tests/test_audit_table.py
.venv/bin/python -m ruff check src tests examples
```

The fast suite runs once, on the final tree (`tests/CLAUDE.md` § Running).

## References

- Issue #678: the 2026-10-08 ruling (the modulation chunks wait for the seam), the 2026-10-20
  definition and the 2026-12-17 corrections; issues #258, #1452, #2330.
- WP-1326, WP-1327 and WP-1343 (the tracks and the width family the block joins).
- No paper: the WP adds no physics.

## Handover log

- **2026-12-27** — closed. PR #2337 merged on 2026-12-22 (`bfabd95d68`), every task is ticked, and the follow-up on
  the citations in `forward.py` is text only. Written by a ghostshift runner on the working stack. *Next:* the modulation schema
  and the two modulated structure factors build on the seam, each in a WP of its own, cut from #678.
- **2026-12-24** — every task is ticked against #2337 as merged, and nothing is left to build. The
  baseline was `main` at `dce392764`: 927 tests of the named families, 542 of them with forward
  outputs, and no digest differed on either tier (127 902 compared on the compiled tier, 128 802
  with `RIETX_COMPILED=0`; `[dev]` venv, macOS arm64). Skill: none, no
  user-facing name changed. *Next:* the maintainer closes this WP.
- **2026-12-22** — the build merged as #2337 at `bfabd95d689fb7e9253682a1204fa555398dd92c`
  (2026-12-22T19:43Z; `src/rietx/model/forward.py` and the new `tests/test_forward_seam.py`, no
  schema change and no public name). Every reflection row of a phase now sits in one row block, with
  one contribution per scattering kind and a width slot per row. Two review rounds by the maintainer
  changed three things beyond the first build. `_attach_contribution` refuses a contribution on the
  magnetic family at a row where `compile_model` built no window for it (it was accepted and drawn
  nowhere, so the tick intensities and `y_calc` disagreed); a test pins the per-row width slot; and
  the block keeps each contribution's `families` apart from its rows, so a phase with no reflection
  row in range still reads the family it was built with. `_rows` refuses a phase that has a moment
  and no block, and `RowContribution`'s docstring says what an `f2` may read. The maintainer ran
  a separate digest comparison (sha256 of every `evaluate`, `phase_component`, `phase_peaks`,
  `derivative_bases` and analytic-Jacobian call, in call order per test) on `main` and on the merged
  tree: outcomes identical (1267 passed, 162 skipped, 5 xfailed on each), digests identical on
  every test that makes the same calls on both trees, and with `RIETX_COMPILED=0` identical on all
  125 tests. The two follow-ups left open by round 2 are the decision-number citations in
  `forward.py` and `test_forward_seam.py` (text only, taken out in a separate PR) and this entry.
  Skill: none, since no user-facing name changed. Next: the modulation schema and both modulated structure factors build on the seam; a
  contribution that reads anything beyond the structural columns owes the memo and the Jacobian
  dispatch described in `RowContribution`'s docstring.
- **2026-12-17** — created by the contributor, as owner of the machinery, from the
  definition on #678 with its two corrections of 2026-12-17. A reader now has the seam
  the modulation chunks wait for written down as a WP, with a scope (two source files, no schema,
  no public name), an acceptance that can fail both ways, and what it unblocks. No open
  WP owns the seam: WP-1326 and WP-1327 built the two tracks it joins, WP-1343 the
  family it reads, and WP-1993 the rows rather than their intensity. Checked against
  `main` at `dce392764` (line numbers above). Next: the baseline capture, then the
  build as its own draft PR off `main`.
