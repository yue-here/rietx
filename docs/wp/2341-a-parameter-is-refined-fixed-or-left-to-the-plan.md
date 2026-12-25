# WP-2341 — A parameter is refined, fixed or left to the plan, and the model says which

Milestone: unscheduled · Status: 🔄 2026-12-23 — part A (the setting) and part F (the flags decide what refines, in single, series and joint fits and the GUI) land with PR #2464; D8 ruled; part B built 2026-12-25 on `refine-flags-b2`, its stored name waiting on Yue; part C open
Depends on: —
Priority: P2 2026-12-08 — the scoping WP for a silent wrong number on a shipped path (NAC's cell moves 9 esd, `hold` is the workaround); D1, D2, D3, D4(a), D6 call 2 and D7 ruled 2026-12-07 (D6's other five settled by Claude), so parts A and B can start; D4(b) and D5 wait on Yue and gate part C only

## Goal

Every parameter carries one refine setting with three values: refine, fixed, or left to the
plan. The setting is stored on the model. A fit refines every row set to refine, never a row
set fixed, and gives the rest to its plan. `hold`, `unhold`, the holds register and the
calibration and series special cases are replaced by that one setting.

## Context

### How this came up

WP-2335 measured that `Refinement.set_vary(path, False)` followed by `fit()` refines the path
again with nothing said. PR #2041 fixed it by making that call a hold (a second register that a
plan's stages skip). Reviewing it on 2026-12-06 Yue wrote: "I don't like the direction this
whole thing is going in. It feels like we're adding a lot of nuance into this function which
will confuse agentic callers." A planning session on 2026-12-07 took the wider view. This file
is its plan. Nothing here is built.

### The cause

`Parameter.vary` has two values and four writers: the model and its readers, the caller's
verbs, the plan, and the package's own trial fits. It has no value for "nobody decided", and it
defaults to `False`. A plan cannot tell a caller's fix from a default, so `fit()` fixes every
row and frees stage by stage (`refine.py` `_prepare_table`, `table.set_vary(["*"], False)`).
Each feature since then patched that one gap in its own way:

| Feature | Its own answer | What a caller must know |
|---|---|---|
| `Refinement.set_vary` | writes the flag | `fit()` discards it; only `run_stage` reads it |
| `hold` / `unhold` (WP-1435) | a second register, `_user_holds`, that beats the plan | a different verb for "really fixed" |
| a model's own `vary`, file readers | the flag in the file | `fit()` ignores it; `run_stage` reads it only until some verb has declared a free set (`_working_table`, `_free_set_declared`) |
| `load_instrument_profile` | writes `vary=False` | the default plan refines the calibration again |
| `lab_sample_refine` preset | a plan that never names the instrument | the right plan must be picked to keep a calibration |
| `Declaration(held=)` (WP-2300) | calls `ref.hold` on each pattern (`sequential.py`, `declared`) | a third spelling, for series and joint fits only |
| GUI Plan tab (WP-1208) | lists ticked rows the plan drops as `set_aside` | a tick may do nothing |

The eleven separate reasons a row does not move, the practice survey of six programs and the
options weighed are in `2341-design/refine-flag-design.md` (written 2026-12-06, copied here
from PR #2041's branch so it reaches `main`). Its option D is what Yue ruled for. Two of its
claims are corrected below: "one field replaces the registers" (§ Rows that have no
`Parameter`) and its migration sentence (D3).

### The design, as what the code does

1. `Parameter.vary` is `True` (refine), `False` (fixed) or `None` (left to the plan). `None`
   is the default.
2. A plan's `turn_on` frees only rows whose setting is `None`. It skips a `False` row and
   records it, as a hold is recorded today (`StageResult.blocked_by_hold`).
3. A row set `True` is refined in every fit. A staged plan must free it at one of its own
   stages. A plan that frees it at none is refused before any work, and the message names
   the row and the fix: a plan that includes it, the caller's own plan, or
   `set_vary(..., None)` (D1, ruled). The package never chooses a stage for it.
4. A plan's `turn_off` does not fix a row set `True`. The stage records the row.
5. `Refinement.set_vary(globs, vary=True)` writes the setting, for `True`, `False` and
   `None`. The default stays `True`, so a bare `set_vary(globs)` means what it means today.
   A later call replaces an earlier one, for a pattern and a literal path alike. It returns
   every path it changed, as it does today.
6. A model file, a file reader and a calibration loader write the same field.
7. Symmetry locks, symmetry ties, user ties, the intensity mode's fixes, the floating-origin
   hold, the free-wavelength rule and the package's own holds all outrank the setting, as
   they outrank a flag today. `parameters()` names which rule decided each row.
8. `fit()` still starts each plan from nothing free among the `None` rows, and `run_stage`
   still continues from what the last stage left free. That state is the plan's. It is no
   longer the caller's.
9. A setting the fit cannot honour is never dropped in silence. Where the conflict is
   knowable before the first stage, the fit refuses before any work: a wavelength set `True`
   beside a cell that is set `True` or that the plan frees (today this raises at the solve,
   after earlier stages have run, `vector.py` `check_wavelength_against_cell`). Where a rule
   of clause 7 outranks a row set `True` during the fit, the result records the row and the
   rule: the intensity mode (Le Bail and Pawley fix every atom row, and the mode is `fit`'s
   argument, unknown when the setting was written) and each package hold. When a package hold
   is released, a row set `True` is freed again.

What goes: `_user_holds`, `_free_set_declared`, `RefinementState.free_declared`, the GUI's
`set_aside` list, and `hold`/`unhold` as separate concepts (D6). `RefinementState.holds` and
the `set_hold` history node stay readable and stop being written (D3).

### Rows that have no `Parameter`

Found while planning and sharpened by review. The 2026-12-06 write-up did not see it. Not
every table row has a `Parameter` field on the model:

- **Derived rows.** A site's coordinate DOFs (`phases.i.atoms.j.dof.k`), its ADP patterns
  (`…adp.k`) and the Stephens DOFs (`…microstrain.dof.k`) are built by `ParameterTable` from
  source parameters (x, y, z; U^ij; S_HKL). Today the table frees them when any source flag is
  set (`vector.py`, `want_vary = any(...)` at the coordinate, ADP and Stephens builds).
- **Plain booleans.** A rigid body's rotation (`schemas/structure.py`, `rotation_vary: bool`),
  a body torsion (`BodyTorsion.vary: bool`) and a moment (`Moment.vary`, a bool property over
  its components) are not `Parameter` objects. Each needs the third value.
- **Named variables.** `vars.<name>` rows are `Parameter` objects, but they live on the
  refinement (`Refinement._variables`, `RefinementState.variables`), because a variable is the
  refinement's object. Their setting lives there with them.

The rule for a derived row: it takes its setting from the source parameters it moves. It is
fixed when any of them is fixed, refined when any is set to refine and none is fixed, and left
to the plan otherwise. `set_vary` on a derived path writes through to the sources that DOF
moves, one DOF at a time, so fixing one DOF does not fix the site. Where two DOFs share a
source the return value names both.

This needs one exception to "a tie outranks the setting". x, y and z are tied rows today, and
`set_vary("phases.0.atoms.5.x", True)` returns `[]` (measured 2026-12-07). Under the rule a
setting written to a source of a derived row is accepted, because the tie is the package's
reparameterisation. A row tied by symmetry (a cubic b on a) or by the caller's `tie` still
takes no setting. Task A2 lists every row kind against these classes before any schema change.

### Inventory (task A2)

Read on 2026-12-09 at `main` `328bc2712` by three read-only agents, each answer checked at its
line where a task below rests on it. Paths are under `src/rietx/`. V is `params/vector.py`, M
is `params/multi.py`, J is `joint.py`. A bare `twins.py` or `riding.py` is under
`crystallography/`. A bare `gsas.py`, `gsas2.py`, `topas.py`, `topas_tof.py`, `topas_refined.py`
or `topas_ties.py` is under `io/projects/`, never `io/formats/gsas.py`.

**(a) Row kinds.** A row with its own `Parameter` crosses from the model at one place,
`V:_add` (1543-1553): `vary = p.vary and not force_fixed and tie is None`. A `None` setting
would arrive there as a `None` entry, so A5 coerces it and keeps the setting beside the entry.
Eight other sites append an `Entry` directly and bypass `_add`: the Stephens rows (V:1940,
1948), the coordinate DOFs (V:1988), the body rotation and torsion rows (V:2340, 2348), the
ADP DOFs (V:2750), the moment DOFs (V:2797) and `add_parameter` (V:3612). A5 records their
setting at each of those sites. The A3 spike recorded it in `_add` alone, so it measured
nothing about these rows.

| Class | Row kinds (glob) | Where the flag comes from |
|---|---|---|
| Own `Parameter` | scale; cell a-γ; extinction; March-Dollase r; texture terms; peak-equation coefficients; the four sample widths and the two magnetic widths; occ; biso; distortion-mode amplitudes; parent-cell strain; z-matrix internals; zero shift; polarization; wavelength and line weights; TOF `difc`/`difa`/`tzero`/`difb`/profile/spectrum; geometry and capillary offsets; surface roughness; profile U-Y; background terms; `extra_components` fields | the field itself. An absent texture term enters as `Parameter(value=0.0)` (V:1851-1880) |
| Derived from sources | coordinate DOFs `…atoms.j.dof.k` (V:1975, 1988); ADP DOFs `…adp.k` (V:2740, 2750); Stephens DOFs `…microstrain.dof.k` (V:1918, 1948); moment DOFs `…moment.dof<k>` (V:2787); rigid-body origin DOFs (V:2325) | `want_vary = any(...)` over every source of the site or block, so every DOF of a site takes one flag today. `Moment.vary` is the same rule as a property (`schemas/structure.py:524-526`) |
| Plain boolean | `…rigid_bodies.b.rotation.*` (`rotation_vary`, V:2338); `…torsions.*.twist` (`BodyTorsion.vary`, V:2346) | a `bool` field on the model |
| Named variable | `vars.<name>` | `Refinement._variables`, re-declared on every build (`refine.py:4014-4035`); `add_variable` defaults `vary=False` (`refine.py:4266`) |
| Tied by symmetry | atom x, y, z on their DOFs (V:1984); U^ij on the ADP DOFs (V:2746); S_HKL on the Stephens DOFs (V:1932); cell b, c on a by `cell_constraints` (V:1694-1709); atom x, y, z moved by distortion modes (V:2091) | `tie` set, so `vary` is forced `False` |
| Locked (`force_fixed`) | a symmetry-fixed angle; a fully fixed special position; a symmetry-zero U^ij or S_HKL; biso beside an aniso tensor (V:2752); `lor_strain` beside a Stephens block; a child cell under a parent cell (V:1764); body-placed atoms (V:2264); moment components (V:2789); line 0's weight and every line's wavelength past 0; TOF-only and geometry-dependent rows | the table's own rule. A `vary=True` on some of them raises (V:1976, 2049, 2257, 3132, 3182) |
| Tied by the caller or derived by a block | `set_tie` targets (V:3650-3680); expression and parametric targets (V:3717, 3343) | the tie or the block |

Not rows: Pawley intensities (an off-table block appended in `run_least_squares`) and the
intensity mode's force-fixes (`mode_fixed`, applied by the refinement).

Two DOFs sharing one source were looked for on 17 space groups and 125 sampled positions
each: none in 58 coordinate bases or 108 ADP bases with more than one DOF. One DOF driving
several sources is common (a (x, x, z) site). So the per-DOF write-through of § Rows that have
no `Parameter` needs no "names both" case on the sampled groups. The sample does not prove it
for every group.

**(b) Writes of `vary` in `src/`.** Of the 114 grep lines, 28 are code literals (7 `True`, 21
`False`). The rest are prose. Counting pass-through variables, `.vary =` assignments and
`"vary":` dict keys, 131 sites write a flag.

| Class | Sites | What A4 does with them |
|---|---|---|
| Schema default | the field (`schemas/common.py:237`); `Parameter.positive`; `Cell.cubic`, `AnisoU.from_values` and `.isotropic`, `StephensStrain.from_values`, `Moment.from_values` (all `False`); `StephensStrain.isotropic` (`True`, `schemas/structure.py:453`); the March-Dollase and extinction default factories (`False`); Chebyshev's default terms (`False`, `schemas/instrument.py:1576`); `BackgroundChebyshev.with_terms` and `BackgroundPSpline` (`True`); `BackgroundFixedPlusChebyshev.from_pattern`, whose Chebyshev terms are hard-coded `True` and whose `vary_scale` defaults `False` (`schemas/instrument.py:1765, 1803-1804`); the bare-float coercions `_as_wavelength` and `_as_parameter` (`False`, `schemas/instrument.py:55, 445`) | each becomes `None`, the `True` helpers included, since a helper's `True` would mean "refine in every fit" |
| File's own flag, or an unflagged value written `False` | `gsas.py:1608-1621`; `gsas2.py:1815-1832` (its `_flag` returns `False` for a short list, 797-843); `topas.py:4502-4507` (moments), `:4676`; `topas_tof.py:449, 601, 653-654, 832-834`; every `bool(flag)` in `io/recipe.py` through `_spec` (241) and at 911 and 1243-1244 | all write `None` in A4. B2 then writes them faithful with a record that they came from a file (D2). `fullprof.py` refuses an unflagged value and `topas.py`'s 4454-4559 writers omit the key, so neither needs an edit |
| Calibration loader | `load_instrument_profile` (`io/instrument_profile.py:201`), the GSAS `.prm` builder (790), `.instprm` (1556), `io/instrument_tof.py:575, 794` | `None` in A4, as the task says. B1 then writes the calibration terms `False` (Q3) and leaves displacement and transparency `None` |
| Caller verb | `Refinement.set_vary` (`refine.py:3788`); `fix_special_positions` (`refine.py:3676`, writes the model); the GUI's `PATCH /api/params` (`gui/session.py:4966`, which coerces with `bool(flag)`); `.rxt` apply (`gui/textdoc.py:1356`); `topas_ties.py:520` | A8 and part C |
| Structural | line 0's weight and the polarization pins (`schemas/instrument.py:372, 408, 781`); a harmonic's wavelength (374); TOPAS's inert aniso `biso` (`topas.py:4479`); `difb = 0` (`topas_tof.py:626`); `twins.py:108`; `riding.py:142` | stay `False`. Each is a value fixed on purpose, and `False` will mean exactly that. The table locks most of them as well. The riding-H length (a z-matrix internal) and `difb` are not locked, so for them `False` is what keeps them fixed |
| Package | 68 `set_vary`/`set_held` calls on tables; three `set_vary(["*"], False)` starts (`refine.py:5472, 14568`, `J:2412`) and one in `sequential.py:724`; package-chosen `True` on models at `strategy/magnetic.py:1151, 1196, 1577`, `background/auto.py:185`, `crystallography/magnetic/supercell.py:1556`, and the scale and Chebyshev terms of `rietx compare`'s arPLS variant (`viz/compare.py:634-635`) | the table writes stay. The seven package `True`s must become `None` or be freed by the plan they run under, since `True` now means "refused unless the plan frees it" |

Three defaults disagree today and the flip exposes them: `Refinement.add_variable` defaults
`False` and `JointRefinement.add_variable` `True` (J:2016); six `_audit.py` snapshot rows pin
`"vary": False` (7946-8005, 8294); `schemas/history.py:267` renders a `set_variable` node
against a hard-coded `False`.

**(c) Reads of `.vary` in `src/`.** 217 AST nodes, 191 of them reads.

| Object read | Reads | Meaning |
|---|---|---|
| Model `Parameter` | ~55 | what the caller set. These break on `None` |
| Table `Entry` | ~25 | is it free now |
| `RefinedParameter` and result rows | ~35 | was it free at the answer |
| `ParameterRow` | ~10 | is it free now (D4(a) renames it `free`) |
| A reader's parsed record (`_Read`, `Value`) | ~50 | already three-valued |
| `Moment.vary`, `BodyTorsion.vary` | ~8 | plain booleans |
| GUI dicts, `.rxt` rows | ~12 | the document's own marks |

The model reads that treat `None` as `False`, listed for A5 and A8: the crossing at V:1549 and
the derived rules at V:1918, 1975, 2740, 2787; the refusals at V:1343, 2049, 2257, 3132, 3182;
`refine.py:3675, 4316`, and 4034, 4313, 14566, which pass `prm.vary` into `add_parameter`;
M:1002, 1949; the validators at `schemas/structure.py:627, 2175, 2218, 2227, 2266, 2269` and
`schemas/instrument.py:1330`; `twins.py:106`; `representation/distortion.py:1808, 1832`;
`background/select.py:165`; the exporters at `io/exporters.py:437, 481, 581, 591, 697`;
`io/instrument_profile.py:1240, 1869`; `io/recipe.py:609, 1246, 1254` and `_flagged_paths`
(1479-1509); `gsas.py:1811, 2016, 2019`; `topas.py:4701, 4983` (the second compares
`moving != param.vary`, which a `None` makes unequal); `topas_tof.py:984, 1053, 1057`;
`topas_refined.py:236`; `_display.py:163`; `report/body_misfit.py:523`;
`schemas/history.py:267`. Each is a truthiness read today. Under the new field each must say
whether it asks "is it set to refine" (`is True`) or "is it fixed" (`is False`).

**(d) Callers of the hold machinery.** The caller's own routes: `Refinement.set_vary`
(`refine.py:3788-3887`), `hold` (4634-4712), `unhold` (4789-4862), `_commit_hold_edit`
(4864-4885), `_commit_tie_edit` (4976-4992), `add_variable`'s gate (4316),
`_declare_expression` (4463-4526); checkout and replay (`_restore_state`, 3416-3441);
`Declaration(held=)` (`_check_declaration`, 10104-10149; `sequential.py:2360-2404`); the
series readers of `_user_holds`, `_keep_held_values` (`sequential.py:943-992`) and
`_held_values` (995-1008); `JointRefinement.hold`/`unhold` (J:1853-1894, register
`MultiParameterTable.user_holds`, M:1545-1630) and `refine_joint`'s `held` (J:1572); the GUI's
`PATCH /api/params` (`gui/session.py:4966`), its instrument edit (1921-1943) and
`_register_arms` (4740-4810, reads `_user_holds`); `.rxt` apply (`gui/textdoc.py:1356`);
`topas_ties.py:506-520`. The state they keep: `_user_holds`, `_free_set_declared`,
`RefinementState.holds` and `.free_declared` (`refine.py:3240-3254`), the renumbering after an
edit (3316-3394), `twins.carry_state_constraints` (916-930).

Package trials: `strategy/fraction_profile.py:217`, `strategy/parameter_interval.py:276`,
`report/distortion.py:501-638`, `report/layer2.py:1279` (suggestion verify) and 1343-1430
(rival fits), `report/body_misfit.py:421-442`, `strategy/magnetic.py:1427-1450`, and the GUI's
`rehearse` (`gui/session.py:4813-4835`). A trial reaches its copy through `Refinement._trial`
(`refine.py:3456`) and `_carry_into` (3483), which copies `_user_holds` (3495). Four
exceptions matter for A9. `strategy/magnetic.py:1427` builds its own `Refinement` and passes
it a hold. `report/body_misfit.py:438` strips holds off its trial by hand. `report/layer2.py:1279`
runs in the caller's own refinement when there is no history. And `layer2.py:1427-1430`
frees a path on an inherited trial with `set_vary(..., True)`. That raises today if the caller
held the path. Under a setting written on the model it would overwrite a caller's `False`, and
the rival fit would measure a different question.

`Entry.held` has two writers, the caller's hold (`set_held`, V:3808-3853) and the
floating-origin fix (`_fix_origin`, V:3856-3925). Retiring `_user_holds` leaves the second, so
`held_by` keeps reporting it.

**(e) The joint fit.** `MultiParameterTable` builds one `ParameterTable(joint=True)` per
pattern (M:575-577) from one structure deep-copied per pattern, or from the caller's list of
per-pattern starts. A path is one shared column unless it starts `instrument.` or ends `.scale`
(`SharingMap.is_shared`, M:187-195). The caller's `shared` globs can make an instrument path
shared too, such as one sample displacement across mounts (M:175-181). The instruments are
always per pattern, so a shared instrument path can meet two settings with one structure.
Today:

- `JointRefinement.fit` wipes every flag with `mtable.set_vary(["*"], False)` (J:2412), so a
  model's flags do nothing in a joint fit.
- `_rebuild_columns` raises when the patterns' shared free sets differ (M:2165-2173). No test
  pins it.
- `_check_starts_agree` (M:694-760) refuses starts that disagree on a shared value. It runs
  only when the starts are distinct objects (M:615). `_model_differences` (M:368-380) skips a
  `Parameter` whole, on the ground that a plan replaces its flag, which this WP removes. So
  nobody compares the flags.
- Shared bounds are intersected (M:2209-2218, WP-1131), since the patterns can disagree on a
  bound by a wavelength factor.
- A joint fit has no caller `set_vary` (J:1786). A caller uses `hold`, `tie` and `set_values`.
- A joint variable's table entries always start `vary=False` (M:994-1003, 1932-1952). Its
  declared `False` goes into `_fixed_variables`, whose only effect is to keep the variable out
  of `_parametric_reached` (M:1243, 1262). So a joint variable already tells "declared fixed"
  from "left to the plan", as a set rather than a field.

The joint rule. A per-pattern column (instrument, scale) takes its own pattern's setting, so
it meets no conflict. A shared column takes the one setting every pattern gives it. Where two
patterns give one shared column different settings, the fit refuses before any work. The
message names the column, each pattern's setting and three fixes: one setting on every model,
the joint verb, or `Declaration(per_pattern=[path])`. The check runs on every joint fit, beside
`_check_starts_agree` and not only for distinct starts. It compares each entry's effective
setting, after the derived-row rule and B2's record of where a setting came from. A joint
variable's setting lives on the joint refinement, as a single fit's lives on the `Refinement`,
and its default becomes `None` in both. B5 builds this.
*Settled by Claude under DESIGN-RULES Rule 1 (an input that leaves a choice open is surfaced),
Rule 4 (a request the call cannot honour raises before any work) and Rule 5's convention (per-pattern
starts that disagree on a shared value are refused, M:716-760). The alternatives were combining by
the derived-row rule, an explicit setting beating `None` with only `True` against `False`
refused, pattern 0 winning, and ignoring the settings as today. A blind `decision-check` agent
picked the same option, 2026-12-09.*

**(f) Package holds.** Each is applied by `table.set_vary(paths, False)` and kept in
`Refinement._held`. None writes `Entry.held` or a model's `Parameter.vary`.

| Hold | Applied at (`refine.py`) | Recorded in | Released |
|---|---|---|---|
| Absent phase (WP-1301, 1523, 2049) | `_hold_unsupported_phases`, 1965-2029 | `StageResult.held`, `held_reach`, `PHASE_UNCONSTRAINED` | at the next stage's start (5765), or at the answer if the phase appears (6197) |
| Collapse | 6139-6186 | `StageResult.collapsed`, folded into `held` | at the next stage's start |
| Cell runaway | `reset_cell_runaway` (2086), held at 6193 | `StageResult.cell_runaway`, `cell_reset`, `CELL_RUNAWAY` | at the next stage's start. The second solve's reset leaves the cell free |
| Flat moment (WP-1327, 1929) | `_hold_flat_moments`, 1818-1833 | `held`, `moment_flat_axes`, `moment_turned` | by its own probe at the answer (6077-6085, 6197), else at the next stage |
| Scale-B ridge (WP-1534) | 1220-1241, and 6205-6220 | `StageResult.scale_b_held`, `SCALE_B_INSEPARABLE` | at the next stage's start |
| Width twin (WP-2002) | 1393-1414, and 6226-6234 | `StageResult.width_twins_held`, `INSTRUMENT_WIDTH_HELD` | at the next stage's start |

Three more write the table's flag and are not holds: the significance probe frees and
re-fixes columns inside `_answer_significance` (2646, 2672); the intensity mode's force-fix
(5780-5797); and a stage's `turn_off` (5772-5779). The joint runner mirrors the holds (J:1033,
1049, 1148, 1214, 1356, 1414) and lifts them at J:2476.

For clause 9, the lift at 5765 (`set_vary(self._held, True)`) and the frees at 6197 and
2646 (2672 re-fixes what 2646 freed) must free a row again only where the plan or a `True` setting wants it free. A caller's
`False` must stay fixed. Today that holds because `set_vary` skips a held row, and the hold
register is what makes it a held row. A7 keeps the result once that register is gone. The
holds' existing record fields are where clause 9's "the result records the row and the rule"
lands, so no new field is needed.

### How each format states a refine flag (task B2, 2026-12-25)

Read from each program's own description, cited where the reader cites it, before the flags are
carried. `vary` is what the reader writes. `None` is a parameter the file says nothing about.

| Format | How the file says "refined" | How it says "not refined" | What `to_structure` writes |
|---|---|---|---|
| GSAS `.EXP` (LAUR 86-748, `CRS` records) | `Y` on the `ABC` record, one flag for the six cell values; the letters `X`, `F`, `U` on an atom's second record; `Y` beside the histogram scale and the phase fraction | a blank or `N`, which is also every parameter's start | cell, x y z, occupancy, B: `True` or `False`. Scale: see below |
| GSAS-II `.gpx` (`Cell[0]`; the atom's flag string) | `Cell[0]` true; the letters `F`, `X`, `U` (and `M`); `[value, True]` beside a scale or a texture term | `False`, `0` ("cannot be refined") or a missing letter, which is also the default | as GSAS, with a carried texture's coefficients under its one flag |
| FullProf `.pcr` (the manual's codeword, 10 × number + multiplier) | a codeword other than 0; two values with one number are one parameter | `0.00`; the slot is always written, so this is also the default | cell, x y z, Biso, scale: `True` or `False`. A line without its codeword column is refused. Occupancy stays `None`: rietx's is not the file's number |
| TOPAS `.inp` (*Technical Reference* § 2.1, "When is a parameter refined") | `@`, or a name with no `!` in front ("flagged for refinement by giving it a name"); a value TOPAS wrote back with a backtick | `!` before the name; a plain number with neither, which § 2.1 makes a constant | cell, x y z, occupancy, beq or the ADPs, scale, the terms rietx's own files reserve, a TOF bank's calibration and widths: `True` or `False` |
| TOPAS, an equation `= expr;` (§ 2.4, a constraint) | a cell edge resolved through a refined name is refined with it | not stated | `None`, except that cell edge |
| PowderLine recipe (JSON, `[value, refine_flag, min, max]`) | `true` | `false`; `null` or an absent entry states nothing | every flagged group: `True` or `False` |
| Jana `.m40` (M98 p. 97) | the digit 1 | the digit 0; but REFINE's automatic mode, its default, ignores these keys (M98 pp. 225, 236) | `None`. The reader is in no public registry, and most files do not establish that their keys were used |

Two consequences.

- **Only TOPAS's `!` and FullProf's typed 0 can be a choice, and neither can be told from a
  default** (TOPAS's own output keeps `!`, and a template writes it). So a `False` from any file
  means "that program did not refine it", and never "its author fixed it".
- **A held scale arrives `None`, except from TOPAS under `scale="rietx"`** *(widened 2026-12-25 by the
  blind check)*. GSAS and GSAS-II split the scale between the histogram and the phase, neither number
  is copied, and rietx starts at 1e-3. `True` where either is refined, read from the histograms the
  phase is in. FullProf's number and TOPAS's own are copied and sit on their programs' conventions.
  `False` would hold a number that puts every intensity off, and a fit with no plan would not ask.

### What the flags change in a fit (task B2, 2026-12-25)

`2341-measure/2026-12-25/file_flags.py`, Windows x86-64, compiled tier, run on the branch's base
(`origin/stack/2026-12-24-c4aacd-14`) and on the branch. Every file under `tests/data` that states a
refinement and has its pattern there. "Set to refine" counts what a fit with no plan would refine.

| File | Set to refine after reading: before, now | `fit()` with no plan, before | now | With the background also set to refine, and the instrument terms the file refines | `mccusker_default` |
|---|---|---|---|---|---|
| `FAP.EXP` (GSAS; its Rwp 0.1005, a 9.3717, c 6.8859 Å) | 0, 22 (all 22 of its phase variables) | refused, nothing to refine | refused, asks about the background | Rwp 0.0925, a 9.37262(8), c 6.88652 | 0.09094 in both trees |
| `gsas2_pbso4.gpx`, the neutron pattern alone (GSAS-II) | 0, 20 | refused | refused, asks about the background | Rwp 0.106, a 8.4644(14) Å | 0.04470 in both |
| `srm1976a_corundum_xpert_pvii.inp` (TOPAS) | 0, 3 (scale and two B) | refused | refused, asks about the background | Rwp 0.360: the reader carries no texture, and this plate is textured | 0.35920 in both |
| LaB6 recipe | 0, 15 | refused | runs: Rwp 0.08442, the recipe's own plan 0.08442 | nothing to add | 0.05402 in both |
| DRX recipe | 0, 17 | refused | runs: Rwp 0.07326, the recipe's own plan 0.07328, largest difference 0.12 esd | nothing to add | 0.07233 in both |

- **A named plan is unmoved.** `mccusker_default` and `mccusker_structural` free the same
  parameters and reach the same Rwp to every printed digit on all five, in both trees.
- **A project file states the phases alone**, so the caller still builds the instrument and says
  what to refine there. The refusal names the background and the call. A recipe states both, so
  its bare fit runs.
- The PbSO4 row sits above the plan's Rwp because the instrument there is the test's own, with
  the Lorentzian widths at 0, where the file holds the ones from its instrument file.

### Measurements

All on development data: the package was developed on these files, so the numbers show the
size of an effect and validate nothing. macOS arm64, worktree venv, CPython 3.12, `main` at
`deeeaac4b`. Scripts and outputs are in `2341-measure/`.

**What the trap costs** (WP-2335, 2026-12-05, NAC 11-BM, 2-24°). Fixing the zero shift and
calling `fit()` refines it to −0.000242(71)° and moves cell a from 10.251394(20) to
10.251212(57) Å, 9 esd, with no message. WP-2335 records that six of the eight Rietveld
presets free the zero shift (not re-run here). `set_vary("phases.*.atoms.*.biso", True)` then
`fit(plan="profile_only")` refines no Biso, also with no message.

**Staging against everything at once** (`staged_vs_one.py`). The same final free set from the
same start, as the plan's stages or as one stage.

| Dataset, start | Staged | One stage |
|---|---|---|
| NAC 11-BM, CIF cell | Rwp 0.1398, a 10.251217(56) | Rwp 0.3020, a 10.253391(80), converged, no error |
| NAC, cell ×1.0002 | same answer | Rwp 0.81, `MODEL_FAR_FROM_DATA` |
| NAC, cell ×1.001 | same answer | Rwp 0.83, `MODEL_FAR_FROM_DATA` |
| SRM 660c LaB₆ lab, certified cell | Rwp 0.0869, a 4.156883(15) | Rwp 0.0981, a 4.156887(16) |
| LaB₆, cell ×1.001 | same answer | Rwp 0.1134, a 4.156582(16), converged, no error |
| LaB₆, cell ×1.003 | same answer | Rwp 0.4497 |

The staged fit reached one answer from all six starts. One stage reached it from none.

**Where a row set to refine joins** (`late_join.py`, output `late_join.txt`). Nine cases, three
starts each, 27 fits per rule. The switch does not exist yet, so each rule is emulated by
editing the stage list. In each case a base plan lacks some parameters and the caller wants
them refined.

- *stage one*: the extra parameters are freed with the plan's first stage.
- *last stage*: they are freed together in one stage after the plan's last.
- *own place*: each extra family gets a stage where `RefinementPlan.mccusker_structural`'s
  order puts it, as a hand-written staged plan does.

Cases 1-4 add coordinates and Biso to a profile plan (NAC, NAC + CaF₂, fluorapatite lab,
LaB₆ lab). Cases 5-6 add the profile to a plan that lacks it. Cases 7-9 add the cell, and
the zero shift, to a plan that lacks them, as `lab_calibrate` lacks the cell. The starts are
the shipped model and the cell scaled by 1.0005 and 1.001 (synchrotron) or 1.002 and 1.003
(lab).

From the shipped start the three rules agree in all nine cases: every refined parameter is
within 0.29 esd across the rules. That common answer is the reference. The test is what each
rule does from the 18 rough starts:

| Rule | Returns to the reference | Does not |
|---|---|---|
| own place | 18 of 18, within 0.01 esd | none |
| stage one | 15 of 18, within 0.09 esd | 3 wrong: case 1 (both rough starts) and case 2 (the rougher start), NAC with coordinates and Biso free from the first stage. Rwp 0.30-0.34 against 0.137 and 0.089, one Biso or coordinate 112-409 esd off, status converged, no error-level diagnostic |
| last stage | 14 of 18, within 0.27 esd | 2 wrong: case 9 (both rough starts), LaB₆ with the cell joining after the profile. Rwp 0.62 and 0.56 against 0.087, status converged, no error-level diagnostic. 2 loose: case 8, a background coefficient 0.67 and 1.11 esd off |

"Esd" is the reference run's, and the figure is the largest difference over every refined
parameter. Residual evaluations over the 27 runs: own place 5225, stage one 3327, last stage
5930, so cost does not separate the rules.

Limits, each a reason the result is evidence and not proof:

- Four pattern families, all development data. The starts perturb only the cell.
- The "own place" insertion points were picked by hand from the preset order. No registry
  exists yet, so registry-derived placement is untested (task A10).
- The extras were whole families. One extra occupancy or texture term was not tried.
- No magnetic case, and no custom plan whose stages are out of the standard order.

**What the setting alone moves in the fast selection** (task A3, 2026-12-09,
`2341-measure/spike_a.py`). The spike gives `Parameter.vary` its three values with `None` the
default, writes `None` for the schema's own defaults and bare-float coercions, holds a row set
`False` on every table the refinement builds, and refuses in `fit()` a row set `True` that no
stage of the plan frees (D1). It leaves out everything else: the readers and loaders, the
helpers that default to `True`, derived rows, plain booleans, `turn_off` against a `True` row,
and the verbs. It ran on a copy of `main` `328bc2712` made by `git archive`, imported through
`PYTHONPATH`, in this worktree's `[dev]` venv (CPython 3.12, macOS arm64, compiled tier on).
The copy has no `.git`, so 51 tests that read the repository fail in both runs. They are
the baseline's 16 failures and 35 errors below, and the counts after the table are net of them.

| Fast selection | Passed | Failed | Errors | Skipped | Xfailed |
|---|---|---|---|---|---|
| Copy of `main` | 17231 | 16 | 35 | 497 | 31 |
| Spike | 16901 | 279 | 102 | 497 | 31 |

330 tests newly fail or error and none newly pass. By cause, over the 230 failure reports the
baseline lacks (the setup errors of one shared fixture make one report each):

| Cause | Reports | What part A does about it |
|---|---|---|
| A test model sets the cell `True` and the plan never frees the cell. Nearly all come from one helper, `tests/test_schemas.py` `make_lab6`, which writes `Cell.cubic(4.1566, vary=True)` and is used 302 times | 142 | the fixture states no setting. `fit()` ignored the flag, so no fit's number moves. A `run_stage` test that read it before any verb sets it itself |
| `BackgroundChebyshev.with_terms` defaults to `True`, and plans without a background stage meet it | 41 | A4 turns the helper's default into `None` (§ Inventory (b)) |
| A z-matrix internal set `True` by a test | 2 | the test frees it in its plan or writes `None` |
| A test asserts today's `vary` value and meets `None` | 15 | rewritten with the field |
| Number or record moves: the aperture-lift tests (WP-1955), whose "freed by hand" premise now reads the model; a guide script whose loaded calibration now stays fixed; a texture or March-Dollase row fixed by a test's explicit `False`; TOPAS round trips writing `None` as `!` | about 25 | A5, A7, A8 and B6 each take theirs. The guide-script moves are Q3's intended effect, arriving before B1 because the spike did not neutralise the loaders |
| Manual and API pages that render a signature or a default | about 5 | regenerated in A11 |

So 183 of the 230 reports (80 %) come from two places that wrote `True` where it meant
nothing. Each fix is mechanical and moves no number. The other 47 or so are the real work of
part A, spread over about 20 test files. That supports the size the plan gave: part A in one
or two sessions, the second needed if A5's derived rows and A8's verbs move more than the
spike shows.

One consequence the D3 brief did not state. A script that writes `vary=True` on a parameter its
plan never frees now raises before any work, where today the flag is ignored. The docs and
examples hold 33 `vary=True` lines and the tests 315. The refusal is loud, so nothing changes
in silence, but the release note must say it beside D3's line about `vary=False`.

### Flags against plans *(2026-12-21, part F; scripts in `2341-measure/2026-12-21/`)*

All development data.

- **Same answer as each standard's own plan** (`flagstd.py`; six of the eight plans are the
  comparison harness's, two are `mccusker_default` with a Biso stage): cell started at ×1,
  ×1.001 and ×1.003. On the shipped build (`extend/flagstd_shipped.txt`) all 24 free the same
  set, and seven standards land within 0.07 esd. The harness's plans carry a closing stage
  the default does not; it is off on both sides here.
- **Brucite is the eighth** (`extend/brucite_lift.txt`). The last stage's restart of S/L takes
  it from 0 to 0.046 and chi-squared from 52.82 to 51.60, a lower minimum of the same model.
  Cell a goes from 3.1494 to 3.1591 Å. Its esd is 0.09 Å with the restart and 1.4 Å without,
  and two Biso sit at their limit, so no route gives a quotable answer.
- **The order earns its place** (`order.py`): freeing everything at once missed in 5 of the
  same 24, four of them reporting `converged`.
- **Mutations**: one stage for all fails 4 tests, no scale check 2, one row too many 4.
- **Agent trial** (`agent-trial/`): one four-step job, two fresh Sonnet and two Haiku agents,
  half on PR #2129's build (a) and half on this one (b). All 16 fits freed the right set. Both
  (a) agents wrote plan objects by hand and left flags alone. One put step 1 in a single
  stage and saved `converged` at Rwp 0.799, no warning, where the other three have 0.157. Its
  report explained it away: "Rwp is high because no peak shape is refined yet." Both
  (b) agents used `set_vary` and `fit()`. One run a cell, and a subagent loads this
  repository's CLAUDE.md, so this illustrates and does not measure a rate.

**Ticking by hand, or all at once** (2026-12-22, `2341-measure/2026-12-22/ticks.py`). The same
eight standards and three starts. The same rows are ticked either in four clicks (scale and
background; positions and cell; widths and shape; atoms), with a run after each, or in one.
A run is the package's stages or one simultaneous fit. A miss is a chi-squared over 1 % above
the best of the four routes, and a gross miss is over 50 % above.

| Ticked | Run | Fits | Missed | Gross | Gross, reported `converged` | Median time |
|---|---|---|---|---|---|---|
| four clicks | staged | 24 | 0 | 0 | 0 | 9.2 s |
| four clicks | simultaneous | 24 | 4 | 1 | 1 | 5.2 s |
| one click | staged | 24 | 0 | 0 | 0 | 4.4 s |
| one click | simultaneous | 24 | 16 | 7 | 4 | 2.2 s |

The machine was running tests beside it, so the times compare and do not benchmark. Three of the four hand-ticked misses are
brucite, 2 % high, whose answer nothing here quotes. The fourth is SRM 660c with its cell 0.3 %
off. Zincite ends 0.3 % *lower* by hand with simultaneous runs than by the stages. The starts
are the comparison standards', so widths and background begin rough. Pressing Refine again on
a converged model is already one simultaneous stage (`warm_refit`). Ticking one more row
brings the stages back.

### The independent review, and what it changed *(2026-12-21 and 22)*

A fresh agent was given the build and told to break it (`2341-measure/2026-12-21/review/`). Its
verdict was "robust after fixes". Fixed, each with a test: a variable driving a scale was freed
last and three standards converged wrong (NAC Rwp 0.775 against 0.140); `evaluate` and
`reflection_table` raised after a flag fit; a scale tied to an undecided variable passed the
check; a replaced background stayed fixed in silence (Rwp 0.233 against 0.042); the answer was
not solved again on its own windows; a refusal's advice led back to the refusal; a row with a
box at zero was refused mid-fit; a peak equation was freed last.

Extending it found one more, in a fit the review had passed. S/L is freed before the sample's
widths and can be driven to zero, where its column vanishes. Every second point of
fluorapatite ended there, with the cell 2.5 esd off. Freeing S/L later cures that pattern and
worsens fluorite (chi-squared 2.110 to 2.119) and zincite (2.607 to 2.631). So the order stands
and the last stage starts an S/L at zero from 0.02 (`extend/`).

- **Series and joint** (`extend/series_joint.py`): SRM 660c, corundum, NAC and fluorapatite, each
  cut into two patterns. The cells agree with the preset's within 0.3 esd in all eight fits.
- **A real series** (`extend/ramp_flags.py`): the CuCr2O4 ramp, 17 patterns from 6.8 to 288.7 K,
  by `mccusker_default` and by the same rows as flags. 0.03 esd apart at most, 66 s against
  69 s, and the transition closes between 111 and 123 K on both.
- **GUI** (`extend/gui_together.py`): Together equals Staged on synthetic LaB6. A refused Refine
  used to show only in the closed Console, under the last run's line; it takes that line now.

**Left as it is.** On Bragg-Brentano, `use_preset("mccusker_default")` then
`use_preset("mccusker_structural")` flags both the zero shift and the displacement, which
nearly coincide: SRM 660c's cell esd grows from 1.4e-5 to 7.3e-5 Å and `HIGH_CORRELATION`
fires. **Not reached**: `intensities="extracted"`, distortion modes, an incident spectrum, jax
and torch, cherry-pick and merge, real magnetic data.

### The presets' order

Eight of the ten presets release their families in one order: scale and background, zero
shift and displacement, cell, peak width, peak shape, line weights and axial terms, sample
broadening, coordinates, displacement parameters, texture, extinction. They differ in which
families they include. The two magnetic presets do not follow it: `magnetic_structural`
refines the moments from its second stage, before the zero shift and the cell, and
`magnetic_width` mixes scale, background and moments. (The 2026-12-07 session told Yue "all
ten share one order" after reading eight stage lists. That was wrong for these two.)

Occupancy, a free wavelength, rigid-body rows, named variables are placed by no preset.

### Practice

`docs/practice.md` § Fixed parameters, strategies and loaded calibrations (moved there by task A1). In TOPAS,
GSAS-II and FullProf the user's mark lives in the model file and no step of the program frees
a parameter the user fixed. GSAS-II and FullProf deliver a loaded calibration fixed. MAUD's
wizard re-frees user fixes, as rietx does today, and records nothing. Apart from that wizard,
no surveyed program has a plan that rewrites user flags, so the third value is rietx's own
need. The stage order is McCusker et al. (1999).
RIETAN-FP's `NAUTO=2` and MAUD's wizard also order the stages for the user
(`docs/practice.md` § A stage that fixes a parameter).

### Tier of each rule

- The three-valued setting and "a plan acts only on rows left to it": kind 1 (Rule 1). Yue's
  ruling of 2026-12-05 says no competent refiner expects a fix to be freed later. Named
  practice: TOPAS, GSAS-II, FullProf.
- A row set to refine that the plan does not free (D1, ruled): a refusal before any work,
  Rule 4's form for a request the call cannot honour.
- Which parameters a fit with no plan refines (part F): the caller's, tier `caller`.
- The order it frees them in: the package's. The families a preset places follow McCusker
  (1999) and the presets, tier 2. The places in `ParameterFamily.joins`, for families no
  preset places, are rietx's own grouping, tier 3, with no source and no measurement (F6).
  They acted as advice only until part F. The magnetic and time-of-flight ones are Mike's.
- The last stage's restart of an S/L at zero: the package's, tier 3. WP-1955 stopped a
  closing stage from re-lifting an aperture, because there the data had put it at zero.
  Here an earlier stage can put it there with the sample's widths still fixed, and the
  column is nil at zero, so nothing after can say whether the data want it. The restart
  asks once, and the solve returns to zero where they do (corundum).
  Yue approved the order and the restart on 2026-12-22 (§ Rulings).
- An unticked box in the GUI is a person's "no" until D5 draws three states, so Refine ticked
  runs the ticked rows and does not ask about an unticked background or scale.
- A calibration arrives fixed: ruled (Q3 below). Named practice: GSAS-II, FullProf.

### Inherited

- **2026-12-24, what is left of #2574** (from the issue triage in PR #2595, narrowed by PR #2597): a function
  that rebuilds a phase does not carry the refine setting over. `change_basis` and
  `standard_setting` now do. Three places still do not:
  1. `magnetic_supercell` (`crystallography/carrier.py::_restated`, and the cell in
     `magnetic/supercell.py`) returns every parameter undecided, so a parameter the caller fixed on
     the parent is freed on the child. That is its documented rule, and
     `test_magnetic_supercell_carrier.py::test_vary_flags_stay_the_plans_call` pins it. Carrying the
     setting there fails that test and two of `test_magnetic_supercell.py`. *Mike's*, with
     `solve_magnetic` (#2585, filed on WP-1418).
  2. `representation/distortion.py` builds amplitudes and strains as undecided, whatever the
     child's coordinates and cell were set to. So a coordinate the caller fixed can move with its
     amplitude (read, not run). *Mike's.*
  3. `symmetry.restate_in_hexagonal_axes` holds every coordinate and cell edge. Only the FullProf and
     GSAS-II writers call it, and their warning says so. Carrying the setting would change the
     refinement codes in the written file, so it needs a check in each program.

  | function | cell and coordinates | Biso, occupancy |
  |---|---|---|
  | `change_basis`, `standard_setting` (`crystallography/setting.py`, `_held`) | always `False` | kept |
  | `restate_phase_in_p1` (`crystallography/magnetic/p1.py`, `_held`) | always `False` | always `False` |
  | `magnetic_supercell` (`crystallography/carrier.py`, `_restated`) | always `None` | always `None` |

  *Seen:* on synthetic Si + CeO₂ started 200 ppm high, silicon passed through `change_basis` with the
  identity keeps its 200 ppm error, and `HOLD_BLOCKED_PLAN` reports a hold the caller never made. The
  other direction frees what the caller fixed, against Yue's ruling of 2026-12-05 (`docs/rulings.md`
  § Defaults and bounds). `representation/distortion.py` (two sites) and `crystallography/symmetry.py`
  (`held`, the rhombohedral restatement) write `vary=False` the same way and were read, not run.
  *Direction:* the rule for a mixed cell exists. A derived row is fixed when any source is fixed,
  refined when any is set to refine and none is fixed, and left to the plan otherwise
  (§ Rows that have no `Parameter`; `schemas.common.combined_setting`). Part B's kind of work, as one
  change over every site. The magnetic child's half is Mike's and is filed on WP-1418.

## Rulings

- **2026-12-23, Yue**, after opening an example in the window, verbatim: "when I opened the example
  refinement, it said that the plan was this project's plan. On first open, a user wouldn't expect the
  project to have a defined plan. Rather, they'd expect it to use a preset, wouldn't they?" The
  example stored its acceptance suite's own stage list, which equals no preset. It now stores none, so
  it opens on `mccusker_default` as every new project does (`examples.build_example`).
  *Settled by Claude:* the default over `mccusker_structural`, because an example then behaves as a
  user's own first project will. *Measured* (macOS arm64, `[dev]`, one run each): `fap` Rwp 9.09 %
  against 9.25 % with the old plan, a 9.37262 against 9.37250 Å; `nac` 9.58 % against 9.32 %, a
  10.25121 against 10.25122 Å. Biso stays at its starting value until a structural plan is chosen.
  A copy opened before this keeps its stored plan until **Open a fresh copy**.
- **2026-12-23, Yue**, on merging, verbatim: "Once you resolve the plan issue, feel free to merge."

- **2026-12-22, Yue**, on which of the two runs is the filled button, after "This doesn't seem quite
  right to me": shown four versions on the real bar, with a lean to B, verbatim: "check practice on
  the button and then go with your lean if it's appropriate." Built as B. Run plan is filled while
  nothing is ticked, and Refine ticked from the first tick on; the other takes the ticked box's tint.
  *Practice, read 2026-12-22:* one filled button per view (GNOME, Carbon, Primer, Atlassian;
  Material "ideally"; Apple one or two). It goes to the likeliest action (Apple) or the next step
  (GNOME). Material has a tonal button between filled and outlined for a second action. **No page
  read says the fill should follow the page's state, or that it should not**, so that half rests on
  the two rules together: one is filled, and it is the next step, which the first tick changes.
  *Settled by Claude:* a pending tick counts, since Refine ticked applies it first. Until the table
  has loaded neither is filled, so the wrong one never flashes.
- **2026-12-22, Yue**, after trying the window, verbatim: "I don't quite like that the plan selection
  is on a different tab from the run plan. In my mind, the correct UI would be to have the run
  selector somewhere near the run plan button. Also in the half portrait mode, the buttons seem to
  shift." Shown mock-ups at three widths: "Build it". So Run plan is a split button whose arrow
  lists the plans, and picking one runs nothing. The Plan tab keeps its menu. The bar is one row at
  every width: Revert and Apply fold into one button, then the plan's name leaves the button.
  *Settled by Claude:* with the graphs hidden, GoF goes next, then Rwp, then "Not a fit yet", which
  the mock-ups did not cover. A refused pick opens the Plan tab, where the reason is, as a refused
  Apply does. The model panel's floor went from 435 to 470 px: it had been measured before In
  stages joined the row. So the two panels stack below 852 px of window, not 817. A stacked window under about 470 px takes
  two rows, since the narrowest row is wider than the panel.
- **2026-12-23, recorded in the audit table.** WP-2064's check asks a default whose value moved for
  an approval of the new value. Nine rows here had one and did not say so. The five widths and the
  polarisation moved only in `vary`, `False` to `None`, which is rule 1 of the design Yue approved
  on 2026-12-07. The three `plan` defaults moved to `None`. He was told on 2026-12-22 that the merge
  "changes a default for everyone: a fit, project fit or series that names no plan will refine only
  what is set to refine", and that it "replaces the series default you kept in November". He
  approved the merge on 2026-12-23.
- **2026-12-22, Yue**, on four open calls, each put to him with a lean, verbatim: "Go with your
  leans." (1) An empty box in the GUI is undecided: Refine ticked leaves the parameter alone, and
  Run plan may refine it. Its tooltip says "Stop refining", since "Fix" was untrue. (2) The order
  a fit from the flags frees parameters in. (3) The restart of an S/L at zero in the last stage.
  (4) D8: `BackgroundManual.from_points` builds undecided heights.
  **How (4) was applied is narrower than the lean put to him**, which had a point placed in the
  window start unticked too. Measured after his answer: on the synthetic LaB₆ with broad peaks
  (`tests/test_background_manual.py`), Refine ticked with the scale, cell and Biso ticked and the
  placed points not gives the scale 6.4 % low and La's Biso 0.87 against a true 0.30, and says
  nothing. With the points ticked it gives 0.1 % and 0.29. `fit()` in Python refuses the same case.
  So the window goes on ticking a placed point, as it ticks every background term it builds, and
  as he ruled on 2026-12-17 ("A new point starts refined"). He is told, and may reverse it.
  `from_points` gained the `vary=` its two siblings have. The Console prints it for all three
  kinds: since part A its line for a Chebyshev or P-spline background had left the tick out.
- **2026-12-22, Yue**, shown two sketches of the action bar (two buttons, or one button beside a
  choice) with `staged=` in Python, verbatim: "2 buttons look reasonable. Just to confirm, does
  this maintain the Python API as the first class user?" So the bar holds Run plan and Refine
  ticked. Each is one Python call, and the GUI does nothing Python cannot. That made
  `Project.fit()` follow the flags too, where it ran the stored plan.
- **2026-12-22, Yue**, on the GUI's two Refine buttons, verbatim: "I think what a user would
  expect is either the refinement is proceeding according to their ticked parameters, or there
  is a button which explicitly runs in this semi-automatic mode. which doesn't use LLM judgment
  But it chooses parameters in the way that the staged runs do at the moment." Then: "I think
  that there is a place for the automatic staged run. For example, a user might want to come in
  with some default data and their saved plan and just say, run this. And it's based on an
  existing instrument and fixed setup that they use. But the risk is that we don't want to
  create confusion between this and the other run methods for agents or human users." And: "we
  should definitely have the option to refine everything simultaneously."
  So there are two runs: one that follows the ticks and nothing else, and one, labelled as
  such, where a plan chooses. A ticked run can be made simultaneous. He asked for a view on
  the default, was shown § Flags against plans' table, and answered: "Staged by default". This
  replaces his 2026-11-22 ruling on Together ("every ticked parameter together"), which the
  all-at-once option now carries. The option's name and the screens are his too.
  On the names, the same day, verbatim: "Don't be worried about sunk costs, because I think
  most people are running agents. No one has internalized the staging versus fitting
  functionalities." So the words Together and Staged, and `refit=`, are open to change.
- **2026-12-21, Yue**, on a bare `fit()` with flags set and no plan named, verbatim: "I think
  refusing is the right choice here. Can you take a step back though and look at the whole
  API surface? If we've made a misstep with the staged plan, I'd rather fix it early at a
  high level than continue to patch small parts." Shown today's design beside Claude's
  proposal, he answered: "build your idea and test it." The proposal: the flags alone say
  what refines, `fit` orders them itself, and a preset is a call that writes flags. This
  relaxes D1 for a fit that names no plan. D1 stands under a plan the caller names. Built as
  part F for his review; merging it is his.
- **2026-12-21, Yue**, on part F as built, verbatim: "Review and stress test this in a clean
  subagent. If it's robust, extend it." Extending is F5: series, joint fits and the GUI. It
  replaces the series default plan he kept on 2026-11-16 and 11-22
  (`docs/milestones/series.md`), which his go-ahead did not name; the merge is his check on it.
  *Not named to him either:* on 2026-11-22 he ruled on what is now Together, "every ticked
  parameter together, to convergence", that its behaviour and its tooltip stay
  ([WP-2227](2227-the-gui-shows-how-a-refine-ran.md)). It now frees the same rows in stages, and
  the tooltip is as he left it. His check on that is the merge too.
- **2026-12-07, Yue**, on D1, D3 and D4, verbatim: "Confirm D1. Advice only. D3, stamp the
  model. D4, A free. B defer." What each confirms, from the brief it answered:
  - D1. Yue's view, verbatim: "if people want different parameters in a plan, they should
    make a new plan rather than us assuming for them where freeing that parameter goes.
    Separately, having a ranked list of parameter families by refinement order would be
    useful, if only as advice for people or agents writing their own plans." A row set
    `True` that the plan never frees is refused before any work, naming the row and the fix.
    No join rule is built. "Own place", "last stage" and "stage one" are all dropped.
  - "Advice only": the family order is published for people and agents writing plans. No
    helper builds a plan from it (one was offered and declined for now).
  - D3: `Structure` and `Instrument` gain a `schema_version`; a dump without one, or with an
    older one, has its flags read as `None`. The key stays `vary`.
  - D4(a): the `parameters()` row's field for "free in the working table now" is `free`.
    `vary` is the caller's setting everywhere. D4(b), the `.rxt` third mark, is deferred to
    part C's worked examples.
- **2026-12-07, Yue**, on D2, verbatim: "I'd expect the behavior to be faithful to the
  original file. If I were refining from another file, I'd likely not use a plan. If I did use
  a plan, I'd probably expect it to reset the refinement flags and refine based on its own
  sequence." An imported project's flags arrive faithful. Asked the same day whether "a plan
  resets the flags" covers only flags that arrived from a file or every fix, Yue chose
  "Imported only": a plan replaces flags that came from a file, and a fix set in rietx still
  holds through any plan (the 2026-12-05 ruling and clause 2 stand). So the model records
  where each setting came from. Task B2 builds it.
- **2026-12-07, Yue**, on D7 and D6 call 2, verbatim: "2041. Follow your clear Calls." Close
  PR #2041 without merging its backend; carry its GUI commits, NAC tests and the
  `fit(plan=None)` fix into this WP; close WP-2335 into this one. `hold` and `unhold` retire
  with a refusal naming `set_vary` (D6 call 2).
- **2026-12-07, Yue**, on where the setting lives, verbatim: "I think you're right. On the
  model is the way to go." The design above (the write-up's option D).
- **2026-12-05, Yue** (from WP-2335), verbatim: "2335: This is important. Consider also what
  agents would expect when running this. You're absolutely right that if something is fixed
  by a user, a human or a machine, they wouldn't expect it to be later freed."
- **Q3, 2026-12-06, Yue** (from WP-2335, on #2041), verbatim: "Clearly, we should hold them
  on load. Otherwise, why would we even do a calibration? check how other codes do it as
  well." Loading an instrument calibration fixes its terms. Built by task B1.
- **Q1, 2026-12-06, Yue** (from WP-2335): a fix the user sets is drawn as a padlock,
  following Figma, Photoshop and Excel. Settled by Claude under it: a fixed value stays
  editable by hand.
- **Q2, 2026-12-06, Yue** (from WP-2335), verbatim: "If we take a step back and look at the
  architecture, is there a way to make this more clear-cut?" This WP is the answer.

## For the maintainer

Eight items. D1, D3 and D4 gated part A and were ruled 2026-12-07 (§ Rulings), except
D4(b), deferred to part C. D2, D6 and D7 were ruled the same day. Two stay open, D4(b) and
D5, and each gates only part C. D8 opened 2026-12-21 and gates nothing: the branch keeps
one reading until it is ruled. Each is briefed for a reader without this session.

### D1. Where a parameter set to refine joins a staged plan

*Ruled 2026-12-07: it joins nowhere. A plan that does not free it is refused (§ Rulings).
The brief is kept as it was put.*

*Trigger: a default for every user.* A staged plan releases parameters in order so that a
rough starting model reaches the right answer. When a caller sets a parameter to refine and
the plan does not name it, the fit must pick a stage for it. A bad pick gives a wrong answer
that reports "converged". Serious.

Options, with the measurement above:

- **Own place.** The package keeps the standard order as data. The parameter joins in a
  stage placed before the plan's first stage of a later family, or at the end. Returned to
  the reference from 18 of 18 rough starts. Cost: a registry of families with a rank (task
  A6), and three choices the test does not cover: the rank of a family no preset places
  (occupancy, a free wavelength, rigid bodies, variables), what happens under the two
  magnetic presets, and what happens under a custom plan that is out of order. The plan's
  answer to all three is "join in a final stage", recorded as unmeasured.
- **Last stage.** No registry. Fine when the extra is a late-order parameter such as Biso.
  Wrong from 2 of 18 rough starts, both where the cell joins after the profile.
- **Stage one**, as TOPAS and GSAS-II refine everything flagged at once. Wrong from 3 of 18
  rough starts, all with coordinates and Biso free from the start.

Recommendation: own place, a lean. The session of 2026-12-07 first proposed "the plan's own
stage, or else the last stage" and asked Yue "join late?". He had not answered when the test
ran. The test changed the pick: last stage fails when the extra is an early-order parameter.
The crux is whether the package should know the order of the parameter families. Own place
needs that, and it is what lets a person tick boxes by hand and still get staging (D7). What
would flip the pick: a case where registry-derived placement lands wrong and another rule
lands right, which task A10 is written to look for.

### D2. What an imported project's flags become

*Ruled 2026-12-07: faithful; a plan replaces imported flags only (§ Rulings).*

*Trigger: rests on an unobserved guess about how scientists use the software.* A GSAS-II,
GSAS, FullProf or TOPAS project states which parameters its author refined. Today rietx
copies those flags onto the model and `fit()` ignores them, so the plan decides. With the
setting on the model the reader must choose what to write. In GSAS-II and FullProf an
unflagged parameter is also every parameter's default, so the file cannot say whether its
author fixed a value or never touched it. Moderate.

- **Faithful.** Flagged becomes `True`, unflagged becomes `False`. `fit()` then refines what
  the other program refined, in rietx's stage order. This follows the project rule that
  comparing with another code means adopting its protocol. A user who wants rietx's plan
  must return rows to it. `ref.set_vary("*", None)` does that, but it also releases a loaded
  calibration (ruled fixed, Q3) and a TOPAS `!`, so the documented call has to be narrower,
  for example `"phases.*"`.
- **Plan decides.** Everything arrives `None`, and the file's flags stay readable on the
  imported model for the caller to apply. `fit()` behaves as it does today.
- **TOPAS only.** A `!` in TOPAS is an explicit mark, so it could arrive `False` under
  either option.

Recommendation: faithful, a lean. The crux is what a scientist expects from the first
`fit()` after importing: the other program's refinement reproduced, or rietx's own plan.
This is Yue's knowledge of users. The readers already carry a three-valued flag internally
(`gsas2.py` `vary: bool | None`, `fullprof.py` `Value.vary`). Part A makes every reader write
`None`, which is today's behaviour, so nothing changes until this is ruled.

### D3. How an old file's flags are told from a new file's

*Ruled 2026-12-07: stamp the model (§ Rulings). The brief is kept as it was put.*

*Trigger: a stored-format change.* Every model saved today writes `"vary": true` or `false`
on every parameter, and no fit ever read it. After the change those same words mean "refine
in every fit" and "fixed in every fit". An old file read naively would arrive with most rows
fixed, and `fit()` would refine almost nothing. The ruling of 2026-11-03 says old files must
always open. A project and a history are stamped with a schema version, so they can be
migrated on read. A model saved alone is not: `Structure.model_dump_json()` and
`Instrument.model_dump_json()` carry no version (measured 2026-12-07). Serious, since a
saved model is the package's integration surface.

- **Stamp the model.** `Structure` and `Instrument` gain a `schema_version` field. A dump
  without one, or with an older one, has its flags read as `None`. The key stays `vary`.
  A fragment saved alone, such as one `Phase`, stays ambiguous and is read as written.
- **A new key.** The setting is stored under a new key whose absence means `None`, and a
  legacy `vary` key is read and dropped. This works at every level. It needs a new name for
  the field, on the main user surface, and `vary` is the word lmfit and this package use.
- Either way an old file's flags are discarded, which loses nothing a fit used. Old hold
  records (`RefinementState.holds`, `set_hold` nodes) read as `False`. New files stop
  writing them, and the `set_vary` history node gains a way to record `None`.

Recommendation: stamp the model, a lean. The crux is whether a model fragment saved alone is
a case worth a rename. One consequence to state in the release note under either option: a
script that writes `rx.Parameter(value=…, vary=False)` and then calls `fit()` gets a fixed
parameter where it got a plan-decided one before (31 such lines in the docs and examples).

### D4. Two names

*Ruled 2026-12-07: (a) `free`; (b) deferred to part C (§ Rulings).*

*Trigger: names on the main user surface with no standard term.*

- **The row's two facts.** `parameters()` returns one row per parameter with a field `vary`
  that today means "free in the working table now". After the change a row has two facts:
  the caller's setting (refine, fixed, or left to the plan) and whether the row is free now.
  One keeps the name `vary` and the other needs a name. The plan's proposal: `vary` is the
  setting everywhere, matching the model, and the row gains a field for "free now". Its name
  is Yue's.
- **The text document's third mark.** In the GUI's `.rxt` text a `@` marks a refined value.
  The third state needs a mark, or the absence of one must mean "left to the plan" with a
  new mark for fixed. The file's format version is compared for equality on read
  (`gui/textdoc.py` `FORMAT_VERSION`), so a grammar change must not strand stored documents.
  Part C brings the options with examples.

### D5. How the GUI draws three states

*Visual, so Yue's. What an empty box does was ruled 2026-12-22: it is undecided (§ Rulings).
How the three states are drawn is open.* Today a row has a tick box and, on #2041, a padlock. The natural mapping
is tick for refine, padlock for fixed, empty box for left to the plan. Whether an empty box
should also show that the plan will refine the row is open. Part C brings whole-window
screenshots of each option before building.

### D6. Six calls settled by Claude, for confirmation

Each follows from the 2026-12-07 ruling. A blind `decision-check` agent was given the
evidence and the options without the picks and chose the same option on all six
(§ Handover log). None is built.

1. A later `set_vary` call replaces an earlier one, pattern or literal alike, with no
   warning. Grounds: the 2026-12-06 ruling against splitting literals from patterns; the
   last edit wins in TOPAS, GSAS-II and FullProf. Alternatives: GSAS-II's separate Hold,
   which no pattern lifts; or "a pattern lifts a fix and warns", which the 2026-12-06
   write-up proposed to guard issue #211's certified cell. The warning would fire on the
   ordinary idiom `set_vary("*", False)` then `set_vary("phases.0.scale", True)`, so the
   return value carries the fact instead. This answers #2041's Q4.
2. *Ruled by Yue 2026-12-07 as written.* `hold` and `unhold` retire with a refusal that names `set_vary` (the 2026-11-23 ruling,
   "rename, with refusal"). They stay as thin callers through parts A and B. Two behaviours
   move with them: `unhold` is today how a phase's floating-origin hold is withdrawn, and
   `hold` refuses a row a rigid body owns. Alternative: keep both as aliases.
3. `None` spells "left to the plan", with no new verb. Alternative: a named value.
4. `Declaration(held=)` stays as the series and joint spelling and writes the same setting
   (series rule 1 declares four kinds). Its docstring, which says a model's `vary=False` is
   replaced by the plan, is rewritten.
5. A derived row takes its setting from its sources (§ Rows that have no `Parameter`).
   Alternatives: a path-keyed map on the model, which keys on DOF numbers that change when
   the space group is edited; a refusal naming the sources, which breaks the `dof.*` globs
   plans use.
6. A stage's `turn_off` does not fix a row set `True` (clause 4), as a hold already outranks
   `turn_on`. The checker called this a lean: it reads "refined in every fit" as "in every
   stage". Alternative: the plan's `turn_off` wins for that stage.

### D7. PR #2041, WP-2335, and the direction for plans

*Ruled 2026-12-07: close #2041 and carry its parts; the direction is answered by D1
(§ Rulings).*

- **#2041.** Recommendation: do not merge its backend, which adds interim rules this WP
  removes within weeks (a literal lifts a hold and a pattern skips it; `unhold("*")` after
  clearing the free set). Carry over its GUI commits (the padlock tooltip, the group header's
  dash and press rule), its NAC tests and the `fit(plan=None)` `TypeError`, which is an
  independent fix. Then close the PR and close WP-2335 into this one.
- **Direction.** Yue raised on 2026-12-07 that staged plans cause friction between ways of
  using the package. The session's view: staging earns its place (the table above), and the
  friction came from a plan also choosing the parameters and wiping the caller's choice. With
  this WP a plan decides only the rows nobody set, plus the order. (D1's ruling, 2026-12-07:
the package orders no set of parameters on its own; a caller who wants others writes a
plan, with the published order as advice. The rest of this item predates it.) If D1 is "own place", the
  package can order most sets of parameters, so a person who ticks boxes and an agent that
  sets switches both call `fit()`. Whether that sentence becomes the stated direction for
  plans, and whether presets such as `lab_sample_refine` then shrink, is Yue's. This WP
  builds neither.

### D8. A new manual-background point: set to refine, or left to the plan

***Ruled 2026-12-22: (b), for Python; the window still ticks a placed point (§ Rulings).***

*Raised 2026-12-21 by the session that merged main into part A; its blind check picked the
other way, and the crux is what a ruling of Yue's means, so it is his.*

**What it is.** A manual background (main's WP-2382) is a set of height points the user
places on the pattern, joined by straight lines. `BackgroundManual.from_points` builds one,
and the GUI calls it when a point is placed. Yue ruled on 2026-12-17, for WP-2382: "A new
point starts refined." Then a point's `vary=True` meant "free now", and every plan replaced
the flags anyway.

**Why it matters, moderate.** Under WP-2341 the same `True` means "refined in every fit". Every
preset frees `instrument.background.*` at its first stage, so on a preset fit the two
readings give the same answer. They differ in two places. A custom plan that frees no
background: with `True` it is refused before any work (D1), naming the points; with `None`
the points stay where they were placed, as on main. And the GUI: with `True` a placed
point shows ticked at once; with `None` it shows as left to the plan, which is D5's question
for every such row.

**Options.**
- (a) `True`, the ruling's words read literally. A custom plan without a background stage
  refuses until the user frees the background in it or sets the points `None`.
- (b) `None`, the ruling read as "not held". It matches what § Inventory (b) did to the
  sibling helpers (`with_terms`, `BackgroundPSpline`, `from_pattern`), and reproduces main's
  fit on every plan. The manual's background page, the FullProf writer's refine codes and
  four tests change.

**Practice** (recall, not checked against the programs' docs). FullProf, Jana2006 and
HighScore leave a placed background point fixed until refined; none refines it whatever
the plan says.

**Recommendation: (b), a lean.** The crux is whether "starts refined" was about the hold
register or about every fit. It was given when the only alternative was a hold, so (b)
keeps its meaning and adds no refusal main never had. What would flip it: if a placed point
should refine even under a plan written to leave the background alone.

## Non-goals

- Redesigning or removing plan presets. Task A6 only writes down the order eight of them
  share.
- The GUI's visual design beyond the three states (D5).
- Bounds, ties and constraints. They are separate fields and keep their rules.
- A second "lock" layer above the setting (D6, call 1).
- Changing what the package's own holds do, or the free-wavelength rule itself.

## Tasks

Three parts, each one PR that leaves the tree green. `hold` and `unhold` keep working until
part C. The size is not yet known: task A3 measures it, and part A may need two sessions.

### Part A: the setting, the table and the fit

- [x] A1. Move `2341-design/practice-draft.md` into `docs/practice.md` as its own section.
- [x] A2. Inventory, written into this file before any schema change (§ Inventory).
      (a) Every row kind `ParameterTable` builds, classed as its own `Parameter`, derived
      from sources, a plain boolean (`rotation_vary`, `BodyTorsion.vary`, `Moment.vary`), a
      named variable, or a row tied by symmetry or by the caller.
      (b) Every `vary=` written in `src/` (29 `True`, 79 `False` on 2026-12-07), classed as a
      default, a fix the file or caller made, or structural (should be a lock).
      (c) Every read of `.vary` in `src/` (208 in 34 files). A truthiness read treats `None`
      as `False`, so each is classed as "is it free now" or "what did the caller set".
      (d) Every caller of `hold`, `unhold`, `_set_vary` and `_user_holds` in `src/`
      (21 files), classed as the caller's own or a package trial.
      (e) The joint fit: `params/multi.py` and `joint.py`. A joint variable's `vary=False` is
      already a fix and is the default, its docstring tells callers `vary=True`, and one
      shared column can meet different flags from different patterns. Write the joint rule
      here, including which setting wins on a shared column.
      (f) Every package hold: the absent-phase hold, the cell-runaway reset, the collapse
      hold and the flat-moment hold (`refine.py`, the block after a stage's solve).
- [x] A3. Spike on a scratch branch: the three-valued field with `fit()` reading it, then the
      fast suite. Record how many tests move and why. This count sets the size of part A.
- [x] A4. *(2026-12-09: done, but for old hold records and the `set_hold` docstring, which
      move to A8 with the register they describe; `SCHEMA_VERSION` stays 0.63, this cycle's
      number, under the constant's own rule (superseded 2026-12-21: 1.14.0 shipped 0.63, so
      the setting is 0.64's, `VARY_SETTING_SINCE` included); the calibration loaders keep `False` on the
      calibration terms and write `None` on displacement and transparency, B1's split, so
      as not to undo Q3 between the two parts.)*
      Schema and stored format, per D3 (ruled: stamp the model). The three-valued field;
      a `schema_version` on `Structure` and `Instrument`; the plain booleans of
      A2(a) made three-valued; the schema defaults to `None`; `SCHEMA_VERSION` bumped; old
      flags read as `None` and old hold records as `False`; the `set_vary` node records a
      `None`; `set_hold` stays readable and its docstring says nothing writes it. **In the
      same change every writer in `src/` that is not the caller writes `None`**: the project
      readers, the recipe reader and the calibration loaders. They write `False` for an
      unflagged value today (`gsas2.py`, `fullprof.py`, `topas.py`, `instrument_profile.py`),
      which would become a fix the moment `fit()` reads the field. Part B then decides each.
      Tests: a stored pre-change project, history and bare model dump each load and fit as
      before, pinned on fixtures.
- [x] A5. *(2026-12-09: one commit with A7, since neither half is green alone; the setting
      lives in a map beside the entries, `ParameterTable.setting`.)*
      Table: each entry carries its setting. Derived rows compute theirs by the
      three-valued rule and `set_vary` writes through per DOF. A `False` row is skipped by a
      stage's glob through the path `Entry.held` uses today.
- [x] A6. *(2026-12-09: 27 families, 11 with no place; rendered on the plans page.)*
      The family order as advice (D1 ruling, "advice only"). One list in
      `strategy/staged.py` beside `PLAN_INFO`: family, its globs, its place in McCusker's
      order, and the source. A family no preset places (occupancy, a free wavelength, rigid
      bodies, named variables) is listed with no established place. A meta-test holds every
      family a preset frees in the list. It reaches readers through the help entries and the
      manual's plans page, and the refusal of clause 3 points to it. No code places a
      parameter from it.
- [x] A7. *(2026-12-09: `run_stage`'s stage-order check also reads the plan's free set, so a
      moment set to refine counts as cold until a stage frees it.)*
      Plans honour the setting in `fit`, `run_stage`, the one-stage re-fit and the
      closing stage: clauses 2, 3, 4 and 9 of § The design. The warm re-fit's release gate
      (`_plan_frees`) counts rows set `True`. The wavelength conflict is refused before the
      first stage. A release of a package hold frees rows set `True` again.
- [x] A8. *(2026-12-09: a package trial's fix moved to A9's per-row pin, since
      `set_vary(False)` now writes the caller's model; the GUI fix arm writes a permanent
      `False`, flagged for part C.)*
      Verbs: `Refinement.set_vary(globs, vary=True)` per clause 5. `hold(p)` and
      `unhold(p)` call it and keep their two special behaviours (D6, call 2). The
      `_user_holds` and `_free_set_declared` registers go. `parameters()` rows carry the
      setting and say who decided, in a field named `free` (D4(a), ruled); `vary` is the setting.
- [x] A9. *(2026-12-09: the pin is `Refinement._pin`, a per-row hold on the trial's own table;
      `predict_then_verify` now runs on `_trial()`, where it ran in the caller's tree without
      a history.)*
      Package trials. The trial fits (rivals, fraction profiles, parameter intervals,
      the magnetic screens) run on a copy of the models (`Refinement._trial`), so nothing on
      the caller needs restoring. The rule to build: a trial honours the settings it copied,
      and a trial asked to scan a row the caller fixed refuses, naming `set_vary`.
- [x] A10. *(2026-12-09: `magnetic_width` meets the refusal before its own non-magnetic
      check on NAC.)*
      Tests. The misuse calls on NAC from #2041's block (zero fixed stays at 0, cell a
      10.251394(20)). A row set to refine that the plan lacks is refused before any work, and the message
      names the row and the fix (D1, ruled), under a Rietveld preset, a magnetic preset and a
      custom plan. No join rule exists, so none is tested. A model's `vary=True` counts in
      `run_stage` whether or not another verb ran first. Obs/calc/diff PNGs to
      `tests/output/`, looked at.
- [x] A11. *(2026-12-09: the manual sweep reached past the two pages named here: the hold
      guide, the history, instrument and instrument-file references, the Switching pages
      and seven more guides; both reference pages trimmed under the 50 000-character twin
      cap. Left for part B: the joint and parametric variable pages (B5) and the TOF
      reader rows (B1); for part C: package messages and the GUI rulebook that still name
      `hold` or `set_aside`.)*
      Help entries, `capabilities()`, the `_audit` table, the manual's parameter-table
      and fit pages and its API-coverage partition, the release note, `docs/rulings.md`, and
      root CLAUDE.md § A hold rewritten as the new rule.
- [x] Skill: the body line and `surprises.md` §8.25 say a fix lasts and how to return a row
      to the plan; `api.md` regenerated.

### Part B: what arrives with a model

- [x] B1. `load_instrument_profile`, the TOF instrument readers and the GSAS `.prm` and
      `.instprm` readers deliver calibration terms `False` (Q3). Sample displacement and
      transparency stay `None`: the loader's docstring says they refine per sample, and
      `lab_sample_refine` has a stage for displacement. Test on NAC with a loaded profile:
      the default plan leaves the zero shift and U, V, W, X, Y where they were, and
      `lab_sample_refine` still refines the displacement.
      *(From WP-2365, merged 2026-12-09: the loaders' freeze reaches every `Parameter`
      outside `background`, and its test `tests/test_v02_core.py::test_a_loaded_profile_holds_every_calibrated_term`
      reads the free rows off a `ParameterTable`; B1's test should too, not
      `_iter_parameters`. Open for the maintainer: are the two capillary offsets
      (`geometry.capillary_offset_along_beam/_across_beam`) calibration terms, held like
      the zero shift, or per-mount ones, zeroed on save and left to the plan like
      displacement? A blind check leaned to per-mount, citing GSAS-II's sample parameters
      from recall.)*
      *(2026-12-25: the constant-wavelength loaders already did. The time-of-flight readers now fix
      every term, in `instrument_tof._bank`. The offsets are still held, and the question is with
      Yue. Evidence read this time: `gsas2_pbso4.gpx` refines `:0:DisplaceX` and `:0:DisplaceY`
      as a histogram's sample parameters, and no `.instprm` states them.)*
- [x] B2. The project readers and the recipe reader write the setting per D2: faithful
      (ruled). Each setting records that it came from a file, and a plan treats those as
      left to it, while a setting the caller wrote in rietx holds (D2's second half, ruled).
      Write down in A2 where that record lives, so A4's schema change carries it.
- [x] B3. `topas_ties.apply_ties`: a `!` name writes `False`, marked as the file's.
- [x] B4. Series: `Declaration(held=)` writes `False` on the series' models.
      `_keep_held_values` and `SeriesEntry.held_values` read the setting. A model's own
      `False` holds on every pattern and every rung. Checked 2026-12-07 by a reviewer: a
      series deep-copies the caller's models per pattern and `_carry_into` writes values only.
- [x] B5. Joint fits: build the rule A2(e) wrote down. `JointRefinement.unhold` and `untie`
      (`joint.py`) say their rows "come back fixed", which now reads as a stored `False`;
      say they are not free until a plan frees them.
- [x] B6. Foreign-model writers: check which flags they write (issue #722) and say what a
      `None` row is written as. *(Not refined: no format can say it. #722's `free=` and `scale=`
      landed with WP-1911 for TOPAS; the other writers state the stored flags.)*
- [x] Skill: the series and calibration rows.

### Part C: the surfaces, and retiring the old verbs

- [ ] C1. GUI server: `PATCH /api/params` takes the three values and the Plan tab's
      `set_aside` goes. The `.rxt` text takes D4(b)'s mark, brought to Yue with worked examples first. Its `fix` clause is a stage's
      `turn_off` and is not a parameter setting, so it is untouched.
- [ ] C2. GUI page: the three states per D5, with #2041's padlock commits carried over.
      Real-click browser checks, whole-window screenshots, dist rebuilt. `gui/src/next/background.ts`'s
      `pendingHolds` comment says a released term "comes back fixed": it is unfree, not fixed.
- [ ] C3. `hold` and `unhold` retire per D6 call 2. The call sites in tests (92 in 23 files
      on 2026-12-07), 11 example scripts and the guides move to `set_vary`.
- [ ] C4. The hold guide, tutorials and skill copies; `rietx skill --install . --copy`.
      `PLAN_INFO["mccusker_default"].when_to_use` (`strategy/staged.py`, from WP-2062's
      #2100) tells the reader to hold a Pawley-set profile with `Refinement.hold`;
      rewrite it to the verb that replaces `hold`, and `mccusker_structural`'s text that
      refers to it.
- [ ] C5. Close WP-2335 and PR #2041 per D7.

### Part F: the flags decide what refines *(2026-12-21, ahead of B and C)*

- [x] F1. `fit(plan=None)`, now the default, refines the rows set `True`, staged by
      `staged.plan_from_flags`. It refuses when there are none, or when a phase refined by its
      structure has a scale at `None`.
- [x] F2. `Refinement.use_preset(preset)` writes `True` on a preset's `None` rows.
- [x] F3. Tests (`tests/test_fit_from_flags.py`), the eight-standard comparison, the agent trial.
- [x] F4. Callers that meant the old default name it; manual, skill and examples.
- [x] F5. Series and joint fits with no plan refine the flagged rows. `JointRefinement` gains
      `set_vary` and `use_preset`, honours `False` and D1 under a named plan, and refuses
      patterns that disagree on a shared row's setting. The GUI's Together runs the ticked rows
      in the package's order; Staged is refused in the page's words where a ticked row is in no
      stage. The GUI's own default stays Staged, with `mccusker_default` where the project
      stores no plan, and its Console says that call.
- [x] F9. `staged=` replaces `refit=`; `Project.fit()` follows the flags; the GUI has Run plan and
      Refine ticked, with an In stages box, in place of Refine and its choice (ruled 2026-12-22).
- [ ] F6. Measure the order of the families no preset places. `ParameterFamily.joins` puts
      them beside the families they act with, or last (occupancy, variables), unmeasured.
- [ ] F7. A Pawley fit whose every flag is fixed on purpose, to refine the intensities
      alone, is refused. It needs `plan="pawley_default"` with the rows set `False`, which
      the refusal now says (`profile_only` for Le Bail).
- [ ] F8. A named plan can strand S/L at zero too. Brucite's comparison plan ends at S/L 0,
      chi-squared 52.8, where the restart reaches 51.6 (`extend/axial_lift.txt`). Decide
      whether a named plan's last stage asks once more, as the flags' does (WP-1955 is the case
      against).

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_params_surface.py
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

Part A is done when the NAC misuse tests pass, a stored pre-change project, history and bare
model each load and fit as before, and the fast selection is green with its count change
explained. The full suite runs once on part A's final tree, since the change can move a
measured number.

## References

- McCusker, Von Dreele, Cox, Louër & Scardi (1999), J. Appl. Cryst. 32, 36-50: the stage order.
- `2341-design/refine-flag-design.md`: the map, the survey and the options, 2026-12-06.
- WP-2335 and PR #2041: the measurement of the trap and the hold-based fix this replaces.
- WP-1435 (hold), WP-1208 (a plan replaces the flags), WP-2300 (`Declaration`), WP-1301
  (the package's per-stage hold).

## Handover log

### 2026-12-25 (fifth, ghostshift runner) — a suggestion about a row the file left unrefined can be tried

Branch `flags-suggest-1225`, on `flags-interval-steps-1225`. After a fit that followed an imported file's flags,
`suggest` offered a parameter the file left unrefined, and `predict_then_verify` refused that parameter as fixed.
The trial now frees it, as the caller's next stage does.

- *What the trial did under a glob was worse.* `phases.*.atoms.*.biso` was not refused. The trial left out each B the
  file had fixed and judged the rest, with no word. The fourth entry's "none needed its flag cleared" was wrong for a glob.
- *Built.* `_refuse_fixed_scan` asks about the caller's own fix only. `_run_refit` replaces the file's flags where the
  trial names a row the file left unrefined, and the trial's branch records it. `compare_rivals` follows. The GUI's
  Apply button was greyed for such a row, though the stage it runs frees it. It is live now.
- *`profile_interval` still refuses such a row*, because the fit is no minimum along it, and says the file left it.
- *Settled by Claude* under Yue's "Imported only" ruling of 2026-12-07 and task A9's words, "a row the caller fixed".
  The alternative was that `suggest` leaves the row out. On an imported project that leaves almost no structural row
  to offer. A blind check, given the evidence without a pick, chose the same and found the glob and the button. It hangs on `run_stage`
  counting as a plan, which waits on Yue: a "no" there reverses this too.
- *Seen, not changed.* A glob whose every match the caller fixed is not refused. The trial frees nothing and reports no gain.
- *Gates* (Windows x86-64, py3.12 `[dev]`, no full suite): flags, suggestions, refits, reports, the GUI server and the tree-wide
  checks, slow rows included: 4472 passed, 5 skipped. CI's lints pass, the manual builds, and `tests.reader_output` is unchanged.

### 2026-12-25 (fourth, ghostshift runner) — a profile interval writes no step for a file's flags

Branch `flags-interval-steps-1225`, on `refine-flags-b2-on-16`. A profile interval after a fit that followed a
file's flags now writes the same history steps as one after a fit that followed the caller's own.

- *Which step, and why.* Each side of the interval starts on a new branch of the history. The first refit there runs as a stage, and a stage
  replaces a file's flags and records that as a `set_vary` step (D2). D2 is about a stage the caller runs.
- *The fix.* `Refinement._run_refit`, the one call every such refit goes through, leaves the flags as the fit left them.
  A verify trial and a rival comparison wrote the same extra step and are cured with it. A row the file fixed is refused before
  those trials start, so none needed its flag cleared.
- *Measured* on synthetic LaB6: 36 steps for 24 refits with either kind of flag, where a file's gave 44. The interval is equal to the last digit.
- *Seen, not changed.* `suggest` offers a row the file left unrefined, and `predict_then_verify` then refuses it as
  fixed. Its message names the fix, `set_vary(path, None)`.
- *Gates* (Windows x86-64, py3.12 `[dev]`, no full suite): docs, audit, manual, skill and file flags, 1207 passed, 2 skipped. The files whose fits
  use these refits, slow rows included: 1299 passed, 7 skipped, 1 xfailed. CI's lints pass and `tests.reader_output` is unchanged against its base.


### 2026-12-25 (third, ghostshift runner) — part B on the day's stack, its open calls checked

Branch `refine-flags-b2-on-15`: `refine-flags-b2` merged on `stack/2026-12-25-c4aacd-15`, no PR. **Still
waits on Yue's word on the stored key's name.**

- **The merge.** `tests/silence.py` and this log conflicted. One skill reference file stood 40 characters
  over its budget with both sides' rows, and one sentence of it is shorter.
- **The four calls nobody had checked**, given to a fresh `decision-check` without the picks:
  1. *A GSAS scale is refined where either flag is set, undecided where both are held.* Agreed, clear.
     It found that the GSAS reader asked every histogram in the file. It now asks those the phase is in.
  2. *A plain TOPAS number is fixed.* Agreed, except for a scale. TOPAS's own number is 100 times
     rietx's for neutrons, so a held one fits every intensity wrong with no message. It arrives `None`
     now, and so does FullProf's, the sibling. Under `scale="rietx"`, and for a time-of-flight bank, whose
     scale is converted, it stays held.
  3. *Magnetic widths carry their flags.* It disagreed, a lean: `None`, as the moments they belong to,
     until task A8. The magnetic path is Mike's (docs/rulings.md). Taken, since it is what `main` does.
  4. *A time-of-flight profile the file does not state arrives fixed.* It disagreed, near clear: the
     zeros are no number of the file's, and a caller who enters a profile and names it in a stage would
     have it skipped. `None` now. What a file states stays fixed (Q3). Mike's to confirm.
- **`generality-review` on the three new audit rows.** Tier 1 stands and none needs an approval. Fixed:
  the help and the rows said that the other program refines nothing there, and TOPAS's own test is 1e-15
  against rietx's `SITE_TOL`; the time-of-flight route passed on none of `to_structure`'s messages; the
  recipe row cited a TOPAS test. *Left as it is, and now in the manual:* a flag on the fixed coordinate of
  a partly fixed site is dropped without a message, and coordinates that move together are held where
  the file holds one.
- **Seen, not changed.** A TOPAS value written as an equation over a refined name (`scale = s;`) arrives
  `None`, apart from a cell edge. `to_structure(constraints=...)` with `apply_ties` sets it.
- **Seen, not changed.** After a fit that followed a file's flags, each refit of a recorded
  `profile_interval` runs as a stage, so it sets the flags aside and writes one more history step:
  57 steps for 28 refits where a caller's own flags gave 47. The interval, the parameter count and
  the Le Bail and Rietveld stages after it are the same in both.
- *Gates* (Windows x86-64, py3.12 `[dev]`, no full suite). Readers, recipe, audit and FAP: 3011 passed,
  1 xfailed. Fits, series, joint fits, Pawley, Le Bail, history, the GUI server, manual, skill and
  examples (85 files): 5615 passed, 10 skipped, 21 xfailed, and one failure, a manual page over its length
  cap, since cut and green. Slow rows of 11 files: 67 passed. CI's lints and the manual with `-W` pass,
  Vale has no error, and `tests.reader_output` is unchanged against the stack.
- **Next:** Yue's answers, then part C. Mike's word on 3 and 4 can follow the merge.

### 2026-12-25 (ghostshift runner) — a group whose rows are all held wears the padlock

Branch `small-defects-1225`. After a calibration is loaded, every Peak shape row in the window is held.
The group above them still drew a checkbox, which ticked when clicked and changed nothing.

- **Done.** One drawing, `Params.svelte`'s `headBox`, now serves a group, the Occ, Biso and Position
  columns of the atom table, and a Uij matrix. Its box acts on the rows that show a box. Where every row
  wears the padlock, the head wears it too, and pressing it releases them all, pending until Apply.
- **Siblings found.** Ticking every Biso, or every occupancy, also freed the rows the user had held,
  because `set_vary(path, True)` replaces the setting. Those rows are now left alone. A coordinate held
  on its own, as the floating-origin fix holds one, drew a box that did nothing and now draws the padlock.
- **One change beside it.** A row whose release waits for Apply shows an open padlock and no box. A group's
  box or a shift-click used to tick such a row out of sight, and no longer does.
- **Position column.** With every atom's position held it draws nothing, as before. Each atom's own
  padlock stands beside it.
- *Settled by Claude under `gui/STYLE.md` § Components (the padlock means a parameter is held, the same on
  every row):* the head's padlock can be pressed, as a row's can. The alternative was a mark that only
  explains. A blind check agreed.
- *Gates.* `gui/src/next/heldrows.test.ts`, 7 cases, 4 of which fail on the code before. Vitest 1332
  passed and svelte-check has no errors. Chrome on a built copy: the group's row keeps its place and size
  through hold, release and Apply. The dist is left to the bot.

### 2026-12-25 (second, ghostshift runner) — part B is built

Branch `refine-flags-b2`, no PR. **The key's name and the stored format wait on Yue before a merge.**

- **Built since the first half.** A plain TOPAS number reads `False`. The mark is stored only where
  it is true. The recipe reader and `apply_ties` write the file's flags as the file's. A flag on a
  coordinate that site symmetry fixes is held and reported (`*_COORDINATES_SYMMETRY_FIXED`): a TOPAS
  file with `x @ 0` on such a site used to stop `Refinement` with an error once flags were carried.
  Time-of-flight calibrations arrive fixed. `ParameterRow.vary_from_file` is new, because
  `held_because` told the caller that no plan frees a row the next named plan would free.
- **Settled by Claude, checked blind on 2026-12-25** by a fresh agent given the evidence and not
  the pick. It chose the built option each time:
  1. *A field on each parameter, stored only where true*, over a list of paths beside the models. A
     path list goes stale when a phase or an atom is removed. The dense key added 18 % to a model's JSON.
  2. *A named plan clears the flags on the models*, over treating them as `None` while the plan
     runs. D2 says "reset", and a later bare fit would otherwise revive flags the caller replaced.
  3. *`run_stage` and `use_preset` count as a plan.* The checker sent this one to Yue as one line,
     since D2's text says only "a plan". It also offered to list the cleared rows in what
     `use_preset` returns; kept as "the paths it set to refine", which the docstring promises.
  4. *`suggest` offers what the file left unrefined*, over treating it as the caller's fix.
- **Settled by Claude, not checked blind here.** The entry above has the check of these four:
  5 and 6 stand, 7 and 8 are reversed.
  5. A GSAS or GSAS-II scale is `True` where either of its two scales is refined, and `None` where
     both are held, because the held value is not carried. The alternative is `False`.
  6. A plain TOPAS number is `False` (*Technical Reference* § 2.1 makes it a constant), over `None`.
  7. Magnetic peak widths carry their flags. Moments stay `None` (task A8, Mike's).
  8. Every term of a time-of-flight bank is fixed, an all-zero profile the file did not state
     included, as the constant-wavelength loaders do. The alternative leaves that one `None`.
- **What the GUI shows, unchanged.** It opens no foreign project file itself. A project built from
  one in Python shows a file's refined row ticked, and its unrefined row with the padlock a
  caller's own fix wears. The padlock's help says the file left it. D5 owns the drawing.
- **Gates** (Windows x86-64, py3.12 `[dev]`, no full suite, another session on the machine). Readers,
  with the FAP, SRM 1976a and PbSO4 acceptance rows: 2929 passed, 8 skipped, 1 xfailed. Fits, series,
  joint fits and the GUI server: 2638 passed, 1 skipped. Examples, tutorials, manual, skill, audit and
  history: 3312 passed, 1 skipped, and one failure, since fixed and that file re-run green
  (`Parameter.model_copy` had no place in the documented surface). Vitest 1325 passed. The manual
  builds with `-W`, Vale reports 0 errors, and `tests.reader_output` is unchanged against the base.
- **Next:** Yue's answers in the shift's `for-yue.md`, then part C.

### 2026-12-25 (ghostshift runner, first half of B2) — a file's refine flags are carried, and a plan replaces them

Branch `refine-flags-b2`, no PR. Unfinished: 15 reader tests fail and no wide gate has run.

- **The record, a new stored field: `Parameter.vary_from_file`** (`bool`, default `False`). A
  reader sets it beside `vary`. Assigning `vary` clears it, so a setting made in rietx is the
  caller's. Every stored parameter gains the key. Yue sees the name and the format before a merge.
- **How a plan replaces the flags.** `fit(plan=...)`, `run_stage`, `use_preset` and a joint fit's
  named plan set each marked flag back to `None` on the models before their checks. The history
  records it as a `set_vary` step with `unset`, after a root that still holds the file's flags. A
  fit refused before any work puts them back. A bare `fit()`, single, series or joint, follows them.
- **A row the file leaves unrefined** is still a candidate of `suggest`, and is not one of a
  series' held values, because the file cannot say its author chose it.
- **The phase scale** is carried `True` where GSAS or GSAS-II refines either of its two scales, and
  stays `None` where both are held, since the value held is not copied. FullProf and TOPAS state
  the value, so both flags are carried.
- **Left `None`:** moments (Mike's), FullProf's occupancy, Jana's keys, and what a file does not state.
- **Not yet settled by a blind check**: replacing on the models over treating the flags as `None`
  during the plan; `run_stage` and `use_preset` counting as a plan; the scale rule.
- **Next**, in order: `CHECKPOINT.md` in the shift's scratch lists the 15 tests, the recipe
  reader, `apply_ties`, B1 and B3 to B6, the per-format table, the measurement and the gates.

### 2026-12-24 (second, ghostshift runner) — the exchange scan reads a fixed row again

PR #2621. `report.identifiability.exchanges` is where a reader learns that a parameter held in the fit
could have carried what a refined one carries. PR #2464 made `vary=False` a hold. The scan frees each
held parameter for one Jacobian, and `ParameterTable.set_vary` declines a hold. So every row the caller
fixed left the list: by `set_vary(path, False)`, on the model, or by a loaded calibration.

- **Found by** the nightly on `e2f6ed889`. On the SRM 660c window cut at 56°, the zero shift and the
  sample displacement fit equally well. With the displacement refined and the zero fixed at 0, the zero's
  row was gone (R² 0.99999, the displacement 19.8 esd from 0). Before #2464, and in 1.14.0, it was there.
  The test missed it until 2026-12-24 because its old assertion was also met by the transparency's row.
- **Done.** The scan lifts the hold for its one evaluation and puts it back, as the phase support test
  does. No fitted number moves. A row the caller fixed and one the plan never frees now read the same
  numbers, which is the test. `Refinement.hold` rows appear too. 1.14.0 left them out.
- **Siblings read.** `suggest` leaves a fixed row out on purpose (A9). `compare_rivals` refuses one and
  names `set_vary(path, None)`. `held_shift_over_esd` already lifts the hold. A joint fit has no scan.

### 2026-12-24 (ghostshift runner) — a change of basis keeps each refine setting

PR #2597, for the non-magnetic half of issue #2574. `change_basis` and `standard_setting` used to
return every coordinate, cell parameter and U^ij fixed. A plan then refused to refine a cell
nobody had fixed. Each number now keeps its setting: undecided, fixed or refine.

- **The rule.** Where the new axes only relabel the old ones, each number keeps its own setting.
  Where they mix axes, the numbers mixed together share one, by `schemas.common.combined_setting`:
  fixed if any was fixed, else refined if any was set to refine, else undecided. One helper,
  `setting._carried_settings`, does the cell, the coordinates and the tensors.
- **Why the whole group shares it.** Reading only the numbers a new one is computed from would let a
  fixed one move. With x′ = x − z and z′ = z, x fixed fixes x′. But x is x′ + z′, so a free z′ moves
  it. The cost is that a free number mixed with a fixed one becomes fixed too.
- **Symmetry.** A flag on a tied edge, or on an angle or coordinate symmetry fixes, is not read. The
  parameter table does not read it either.
- **Bounds.** A box on a cell parameter now goes with its axis where the axes are only relabelled or
  multiplied. It used to be dropped always, which did no harm while the parameter came back fixed.
  Where axes mix it is still dropped, and the docstring says so.
- **Tied edges.** Edges or angles the new setting ties share one setting and the intersection of
  their boxes (`setting._shared_by_ties`), after an independent review of the PR. A fix or a box could
  land on the edge that follows, which a fit never reads. Two cases did: P 4/m m m given as
  operations with the four-fold axis along a and only `c` fixed, and a hexagonal cell restated on
  a + b, −a. Left as it is: a 90° angle fixed in such an operation list of a primitive C cell can
  still fix a and b too.
- **Settled by Claude under the module's own contract:** `restate_phase_in_p1` still fixes the cell
  and every atom, whatever the original's settings. The issue names it among the functions to
  change. Its docstring rules that "freeing a copy would refine a different model", since the ties
  that made the copies one parameter are not stated in P1. Measured on synthetic rutile, all undecided,
  under `mccusker_structural`: the original has 16 free parameters and GoF 1.05. Its P1 copy with the settings carried has
  41 free, 16 of them with no esd, GoF 1.57 and γ = 89.993°.
- **A hole in that contract, closed.** The P1 copy's tensors and moments came back undecided, so a
  plan refined them even where the caller had fixed the original. They are now fixed.
- **Checked.** 19 of the 23 new cases, in `test_crystallography_setting.py` and `test_magnetic_p1.py`,
  fail on main's source. The other four start from everything fixed, which main returned anyway.
  With the change both files pass (110, and five more for the tied edges, three failing without that step). One test moves every parameter the
  new phase leaves free, at random, over four space groups and seven changes of basis, and finds
  that nothing the caller fixed moves. Reader output is unchanged.
- **Not done:** the three places under § Inherited. Issue #2574 stays open for them.

### 2026-12-23 (follow-up, ghostshift runner): a value a series hook writes wins on a merged site

A coordinate or U^ij that a series' `constrain=` hook writes on a site that merged at a pattern
boundary is now used. `set_values` lost it, and PR #2566 said so in a message. `Refinement.edit` kept
it and took the site's other coordinates back to the series' own structure. Both routes now give
the hook's value, and the other coordinates keep their warm values. PR #2576.

- **Settled by Claude after a blind check, not ruled by Yue.** The explicit value wins, because the
  same module already says so for a held value (`_keep_held_values`). The alternative was #2566's:
  drop it and point to `prepare=`.
- **What the hook is lent.** The warm site, with only as many coordinates at their declared values as
  the declared numbering needs. PbSO4's O5 on the mirror is lent its warm x and z and the declared y.
  It used to be lent all three declared coordinates and the declared tensor.
- **A `dof.k` step.** It starts from the coordinate the hook reads on `ref`, as `set_values` does
  everywhere. That is the warm coordinate wherever both positions leave the direction free. So
  `set_values({dof: 0.02})` and `set_values({dof: target - current})` both mean on a merged pattern
  what they mean on a clean one. Dropping the step was the alternative. It would have left
  `set_values` with no way to write a coordinate there, since x, y and z are written through `dof.k`.
- **What the position does not allow** is dropped and named on the site's finding. Nothing raises.
  A coordinate the position couples to a written one follows it: on (x, 2x, z), y follows x.
- **Changed for `edit`.** An edit that moved the site off its merged position, such as y off a
  mirror, was kept. That y is now dropped and named.
- **Not generalised.** Only sites that renumbered take this path. A clean pattern runs the hook on
  the model as built, as before.

### 2026-12-23 (repair, ghostshift runner) — a series keeps a hold when a site merges

A coordinate held in a series' `constrain=` hook refined on any pattern whose start had merged that
site onto a special position. Nothing said so. PR #2464 brought it in, and no release has it. On
PbSO4 the held z of one oxygen moved from 0.8126 to 0.8086. It now stays bit for bit where it was
put. PR #2566.

- **Cause.** A hook names a site's directions as the series' own structure numbers them. Where the
  start of a pattern renumbers a site, `sequential._constrain_in_declared_numbering` lent the hook
  the declared x, y, z and U^ij and put the pattern's own back afterwards, as whole `Parameter`
  objects. A hold is now written on those objects, so the put-back discarded it. A hook's
  `vary=True` was lost the same way.
- **Second defect in the same lines.** The lent objects were the series' own. The hook's hold was
  therefore written into the declared structure and stayed on for every later pattern. A coordinate
  value it wrote went there too, which is older than #2464.
- **Fix.** The hook is lent copies carrying the pattern's own settings. Whatever setting or bound it
  changed is carried onto the pattern's site. A `True` the merged position cannot take is cleared and
  said, as a merge does.
- **The masked test.** `test_a_series_hook_names_dofs_as_the_series_own_structure_numbers_them` read
  the last rung tried. The toy fit is rejected, the ladder went on to a cold rung, and that rung
  found the hold in the contaminated structure. It now reads the first rung. PR #1577 fails on this
  test in both fast 4/4 jobs. Its head (`05ab7c16b`) merged with this branch passes the file.
- **Siblings read.** `_carry_into`, `_reanchor_carried`, `_keep_held_values` and the moment floor
  write values only. Holds on the cell, profile, background, Biso and coordinates were bit-identical
  over a three-pattern chain. `refine.py`'s merge, edit, checkout and write-back keep the setting on
  the parameter. A joint fit copies each structure once, before any verb, and its leave-one-out
  copies clear the settings on purpose.
- **Settled by Claude under design rule 5 (*Convention*: a mistake does not pass in silence).** A
  coordinate or U^ij *value* a hook writes on a renumbered site is still not kept, and the site's
  finding now says so. The alternative was to apply the hook's step to the pattern's own coordinate.
  A tie on a direction the position fixes would then push the atom off that position each pattern.
- **Left alone.** A cold rung starts a held coordinate from the declared model, not from the last
  accepted pattern. `_keep_held_values` documents that (WP-2081), and it is older than this WP.
- **Next.** Nothing for this repair. The WP's own next step is the entry below's.

### 2026-12-23 — an example opens on a built-in plan, and the branch is merged over main

An example project now opens as a new one does, on the plan Standard (profile only). It used to
carry its acceptance suite's private stage list, which the window called "this project's plan".
Yue approved the merge once that was in. Main had moved by about 40 PRs, so this session's other
work was merging them without losing either side's change.

- **Done.** The examples' plan. The merge of main at `95fc17323`. `Frame.svelte` keeps #2536's
  repair of a second Apply and this branch's two runs. `strategy/magnetic.py` keeps the shared trial
  refinement of #2487 and pins on a copy, where it used `ref.hold`.
- **Tests that arrived with main** called `fit()` with nothing set to refine, which is now refused.
  They name a plan. A magnetic start that a nuclear plan leaves out is built with `vary=None`.
- **Audit table.** Nine rows carry a dated approval, which WP-2064's check now asks of a default
  whose value moved (§ Rulings).
- **WP-2101** is closed and gains one line: a correction to its own record, asking for no work.
- **Gotcha.** PR #2523 left main's queue. Its test of a held azimuth in `test_magnetic.py` needs
  `vary=None` on the nuclear fit's start when it comes back.
- **Next.** Part B first: B1 to B3 decide what a reader writes, and an imported project's flags now
  decide what a bare `fit()` refines. Then part C, whose C2 waits on D5. F6 waits on Mike.

### 2026-12-22 (3rd session) — two buttons, each one Python call

The window now has two ways to refine, and neither depends on a choice made earlier. Refine
ticked refines what is ticked and nothing else. Run plan lets the project's plan choose. A tick
box beside the first refines everything at once. In Python the same three are `fit()`,
`fit(staged=False)` and `fit(plan=…)`, on a project as on a refinement.

- **Done.** F9. `strategy/refit.py` holds the one check of `staged`; `_nearmiss.refuse_retired`
  answers `refit=`. The run route takes `staged`, and says `by_settings` where `p.fit()` alone
  gives the same run, which is when the Console prints it. `series.json` keeps its `refit` field.
- **Found on the way.** Clearing a box a plan had ticked did nothing: the page wrote `None`, and the
  row stayed in what the last stage left free, so it still refined. The page's write now also takes
  it out of that set (`Refinement._write_vary(release=True)`). `set_vary(path, None)` in Python is
  as it was, so the Console prints the two calls that do the same: `False`, then `None`.
- **Found by the judge below, then confirmed.** Clearing a filter's boxes ("Fix all", the `x` key)
  wrote `None` over a padlocked row, so the next plan could free a certified cell. This branch
  caused it: a hold had been a register of its own. A cleared box now passes over a fixed row.
- **Main merged in** (105 commits). Three benchmark scripts still passed `refit=`; fixed.
- **Ruled at the end of the session**, all in § Rulings: the empty box, the order, the restart and D8.
- **The plan is chosen beside the button that runs it** (§ Rulings, "Build it"). Run plan is a split
  button, and its arrow opens the Plan tab's own list. The bar's folding is `@container` rules in
  `ActionBar.svelte`, in em so they follow Density. A sweep of every width from the panel's floor to
  1300 px, at three densities, with and without the fit's numbers, found one row throughout.
  A picture found what the sweep could not: a shared `.vg` gap held the button's halves 8 px apart.
- **The arrow was 0.5 to 1 px high** (Yue saw it). It had been nudged up to the words' capitals, and
  the row sat on a half pixel. The bar now has the rule's pixel again at its foot, and an arrow alone
  in its button is centred in it. Which of the two runs is filled is his ruling above.
- **A second press of Apply was dropped in silence** while the first was still landing, and so was a
  Refine with edits pending. Older than this branch; found by a layout test that failed under load.
  The press now waits, then applies what was edited meanwhile.
- **Merging main (#2271) met the moment's one setting** (Mike's open call, A8). Its new test holds a
  moment's azimuth alone with `Refinement.hold`, which here holds the whole moment, so that case is a
  strict xfail beside the TOPAS reader's. A stage's own `turn_off` still fixes the azimuth alone.
- **CI on `786696f42` failed two tests**, both stale words: a benchmark test read `Setup.refit`, and
  a `gui/STYLE.md` rule had no marker. Both fixed.
- **Checked in the window.** A project with nothing ticked: Plan tab, the plan's name, a preset, Run
  plan. It ran 11 stages and left 14 parameters ticked.
- **Tests.** The fast suite did not finish here: other sessions' suites held the machine at a load
  of 78, so CI's run on the pushed head is the count to read.
- **Settled by Claude.** `staged` over `simultaneous`, since one word then has a true and a false
  (practice: a boolean names the usual state). A group's stage badge is gone (inventory row 97):
  with both runs always offered, a tick always says what Refine ticked does. The empty graph
  offers Run plan, since a new project may have no tick. ⌘⏎ and `r` press Refine ticked.
  Its words stay the same with edits pending. `plan none` leaves the text document, unreleased.
  A lone stage run marks neither button; the status bar names it.
- **Measured.** A Suortti roughness freed at b = 0 with `staged=False` is not stuck: its column is
  live and Rwp matches the staged fit.
- **What an empty box means** (D5), ruled the same day: undecided, so Refine ticked leaves the
  parameter alone and Run plan may free it. The tooltips now say "Stop refining". TOPAS and FullProf keep an
  unmarked parameter fixed; GSAS-II's scripts may free a cleared flag, and keep only a Hold.
- **Next.** Yue looks at the window and rules the merge of #2464, which changes what `fit()`,
  `Project.fit()` and a series with no plan do. Then F6 to F8.

**Generality** (the `generality-review` agent, unedited).

**1. `rietx.refine.Refinement.fit:staged` (default None, was `:refit` = "single")**

**holds.** For the default the rename changes no behaviour, and the evidence for acting is stronger. One sentence in the row should be reworded, because it states the 2026-12-22 ruling more broadly than it was given. I read the code and ran nothing.

| Question | Author's answer, and where | What I found | Verdict |
|---|---|---|---|
| Does None equal the old "single"? | "`None`, the default, runs the plan in stages, and a re-fit of a converged model in one" (`strategy/refit.py` docstring) | Yes. The only test that changed is `refit == "single"` to `staged is None` (`refine.py:7386`). The other conditions are untouched: same pattern, mode and channels, no value written since, no stage that fixes parameters, nothing newly freed. The fallback after a rejected one-stage fit is untouched too. The new `False` branch runs only when asked. `tests/test_refit_single.py` still covers first fit, repeat and fallback. | holds |
| 1. What it decides unasked | "Acts only on a re-fit" (row) | Two things. A first fit goes in stages. A repeat of a converged fit goes in one. The row argues the second in full and the first in one clause ("which is why a first fit stays staged"). | holds, thin on the first fit |
| 2. Ambiguity | 1 (the data settle it) | Right for a repeat: the model is already at the answer. For a first fit it is less clean, because practice splits (next line). | holds |
| 3. Case against | "McCusker et al. (1999) free cumulatively and BGMN and MAUD stage by default" (row) | Those dissent from the one-stage repeat. For a first fit the dissenters are the other side: TOPAS, GSAS-II and FullProf stage nothing, so a user of theirs with a good starting model would expect every ticked parameter to refine together. The row names those three programs but never as dissenters. `staged=False` now gives that user the option. | holds |
| 4. Case for | "8 of 8 reach the staged answer, within 0.41 esd, at 0.35-0.50 of its time; from a cold start one stage reaches 20 of 48" (row) | Matches WP-2224 § Measured (staged reached 46 of 48). The new table in WP-2341 is stronger, and the row omits it. With everything ticked at once, 0 of 24 staged fits missed and 16 of 24 all-at-once fits did. Seven of those were over 50 % high in chi-squared, and four of the seven still reported `converged`. | strong |
| 5. Tier | 2 | Fits. Repeat: TOPAS, GSAS-II and FullProf. First fit: McCusker, BGMN, MAUD, and RIETAN-FP's recommended `NAUTO=2`. Sources are in `docs/practice.md` § Staging and what a stage holds; I did not recheck the programs. A dissent does not move a default off tier 2. | holds |
| 6. Support | "seven materials from four instruments, all development data, against rietx's own staged answer" (row) | Honestly stated. The reference is rietx's own answer, so this verifies and validates nothing. | holds |
| 7. Record | `WARM_REFIT_REJECTED` (row) | Also the stage name `warm_refit` or `all_at_once`, and the plan line in `summary()`. | holds |

- **Does the earlier approval carry?** Yes for the repeat ("Yes, by default", 2026-11-19), since that behaviour is the same.
- **Sentence to reword.** The row says "the maintainer ruled a first fit staged by default 2026-12-22". He was asked about the GUI's ticked run (WP-2341 § Rulings), and "Staged by default" answered that. Suggested: "ruled a run of the ticked parameters staged by default".
- **Two figures to reconcile.** The neighbouring `plan` row says all-at-once "missed in 5 of 24". The `fit` docstring says 8 of 24 succeeded, so 16 missed. Both cover the same eight standards and three starts. The WP defines a miss for the second figure (over 1 % in chi-squared) and I found no definition for the first.

*What would change the verdict:* a converged model where the one-stage repeat lands more than about 1 esd from the staged answer without being rejected.

**2. `rietx.refine.refine:staged` (default None, was `:refit` = "single")**

**holds.** It passes the argument straight to item 1, so the evidence and the stronger side are the same.

| Question | Author's answer, and where | What I found | Verdict |
|---|---|---|---|
| Same behaviour? | "`staged` is `Refinement.fit`'s too" (docstring) | Yes: `staged=staged` is forwarded and nothing else is decided. | holds |
| 1. What it decides | As item 1 | In practice nearly always the first-fit half. A new refinement repeats a fit only when `history=` is a tree whose latest node is an accepted fit at these values. The docstring says so; the row does not. | holds |
| 2. Ambiguity | 1 | As item 1. | holds |
| 3. Case against | As item 1 | As item 1. It weighs a little more here, since this call is almost always a first fit. | holds |
| 4. Case for | As item 1 | As item 1. The cold-start figures matter most for this call. | strong |
| 5. Tier | 2 | As item 1. | holds |
| 6. Support | As item 1 | As item 1. | holds |
| 7. Record | As item 1 | As item 1. The stage names are on the returned result. | holds |

The same sentence about the 2026-12-22 ruling needs the same rewording.

*What would change the verdict:* the same as item 1.

**3. `rietx.sequential.SequentialRefinement.fit:staged` (default None, was `:refit` = "single")**

**holds.** Behaviour under the default is unchanged, and the evidence for acting is stronger, though it rests on one dataset family.

| Question | Author's answer, and where | What I found | Verdict |
|---|---|---|---|
| Same behaviour? | "By default every later pattern frees the same set in one stage" (docstring) | Yes. `in_stages = bool(staged) or <plan has a stage that fixes>` gives the old value for None (`sequential.py:1716`). The retry order is the same: one stage, then stages from the warm state, then stages from cold. Only `False` drops the middle retry. The GUI's stored word "single" maps to None (`gui/series.py:68`). | holds |
| 1. What it decides | "a warm rung fits in one stage freeing the set its neighbour's fit converged" (row) | Correct. The first pattern still goes in stages, which the row leaves unsaid. | holds |
| 2. Ambiguity | 1 | Acceptable. The start is a converged neighbour, and a rejected fit is retried in stages. | holds |
| 3. Case against | "1.04-1.29x above staged=True in Rwp ... a collapse every pattern shares"; "1253 against 1603 nfev" (row) | Real, and well stated. When every pattern is slightly worse in the same way, nothing rejects it. A refiner freeing U, V and W along a series would choose `staged=True`. | holds |
| 4. Case for | "904 iterations against 1623 staged and 2863 unchained, RMS \|dW\| 2.26 against 2.27 wt %" (row) | Measured against weighed compositions, a real independent reference. The accuracy is equal at about 56 % of the iterations. | strong |
| 5. Tier | 2 | GSAS-II and EasyDiffraction (source) and FullProf (manual) use one refine list for every pattern. The row marks BGMN "not checked", honestly. | holds |
| 6. Support | "one family, development data" (row) | Correctly stated. Tier 2 does not need three families. | holds |
| 7. Record | "`SeriesEntry.rung` ... and `SeriesEntry.rungs_tried`" (row) | Present. | holds |

The basis is "Settled by Claude 2026-11-21 under established practice", and this rename does not disturb it. The other two rows note the old argument name and this one does not. One clause would keep the trail.

*What would change the verdict:* a second series with an independent reference where the one-stage chain is further from it than the staged chain.

**4. Clearing a tick box in the GUI (`Refinement._write_vary(release=True)`; the table cannot see it)**

**weak.** Two decisions sit here. Stopping the parameter from refining is plainly right. Recording it as "undecided" rather than "fixed" has the stronger case against it, and its reason is given only as an interim measure. This is a GUI default that every user meets, so it goes to the maintainer.

| Question | Author's answer, and where | What I found | Verdict |
|---|---|---|---|
| 1. What it decides unasked | "a cleared box stops it refining and leaves it to the plan (WP-2341, interim until the window draws the three settings)" (`gui/session.py:7491`) | (a) `Refine ticked` no longer refines the parameter. (b) `Run plan` may free it again. The person asked for (a) and is not asked about (b). | (a) holds, (b) weak |
| 2. Ambiguity | **none given**: no row, and no entry under WP-2341 § Tier of each rule | (a) is kind 1: nobody clears a tick to keep refining. (b) is kind 3: whether the person meant "never" or "not now" is not in the data. Rule 1 says an open choice is surfaced. | weak |
| 3. Case against | "A cleared box does not keep a parameter out of the plan. Hold the parameter for that." (manual, `gui-menus.md:139`) | In TOPAS and FullProf an unmarked parameter is fixed, and no step of the program frees it (`docs/practice.md` § Fixed parameters). The page's own words say "fix": the tooltip is "Fix this parameter", and the filter menu says "Fix all". The WP itself says "An unticked box in the GUI is a person's 'no'". The ruling of 2026-12-05 was that a fix set by a user is not later freed. | strong |
| 4. Case for | "Clearing a box a plan had ticked did nothing ... so it still refined" (handover, 3rd session) | Strong for (a): it repairs a visible fault, and `tests/test_gui_method.py:217` holds it. For (b), a GSAS-II script also frees a cleared flag but not a Hold, and the padlock already means "fixed". The WP cites neither for this choice. Cost of (b) to a user: none measured. | (a) strong, (b) moderate |
| 5. Tier | **none given** | (a) needs no threshold or citation. (b) has mixed practice: GSAS-II supports it, TOPAS and FullProf do not. | weak |
| 6. Support | Not applicable; no number is involved | | |
| 7. Record | A `set_vary` history node listing the path as unset | It records the setting, but not that the parameter was also taken out of the free set. The Console prints `ref.set_vary(path, None)`, which in Python leaves the parameter free. The handover admits this and says it is right for the next `p.fit()`. It is also wrong for a single-stage run, which continues from the free set. `set_vary(path, False)` then `set_vary(path, None)` reproduces the GUI's result, so the Console could print both. | weak |

**A related fault, found by reading and not run.** "Fix all" in the filter menu, and the `x` key, send the whole filter pattern through this same path. `takes_setting` (`params/vector.py:1779`) turns away locked and tied rows but not padlocked ones. So "Fix all" should overwrite each padlocked parameter's "fixed" with "undecided", and the next `Run plan` could then free it.
- The group and matrix boxes in `Params.svelte` skip padlocked rows deliberately; the bulk action does not.
- The count on the button leaves those rows out.
- The writing of "undecided" causes this, not `release` itself.
- I found no test for it. A certified cell held by padlock is the case that would hurt.

*What would change the verdict:* a ruling on what an empty box means (WP-2341's open question D5), or a tooltip that says a plan may still free the parameter. Either one, plus a test that padlocked parameters survive "Fix all".

Author's answers. The two rows' sentence on the ruling is reworded, and the series row names the old
argument. The two figures differ in the test: 5 of
24 was judged by a parameter's distance in esd from the plan's answer (`order.txt`), 16 of 24 by
chi-squared over 1 % above the best route (`ticks.py`). Item 4: the padlock fault and the Console's call are fixed as above, and what an
empty box means goes to Yue.

### 2026-12-22 (2nd session) — a hold in a joint fit holds, and a stage says what it stopped

Holding a parameter in a joint fit could do nothing while saying it had worked. Where an
equation or a tie computes a parameter, the fit went on moving it through the coefficients
underneath. Now the hold lands on those coefficients, and the result names them when a stage
wanted them. Yue also gave a direction for the two Refine buttons (§ Rulings).

- **Done.** `JointRefinement.hold`/`unhold` write the refine setting, as the single fit's do, so
  the joint hold register is gone. `blocked_by_hold` names a fixed coefficient or variable
  under a row the stage reached. A literal naming a row that follows another (cubic `b`) is
  refused in both fits, naming what to hold; the joint verb had said it was held.
- **Settled by Claude** under "hold = `set_vary` False" (D6) and rule 4's "a literal the call cannot
  honour raises": the hold passes to the coefficients. The alternative was a refusal naming
  them, as `Declaration(held=)` gives. A shared coefficient stops every pattern's row, which
  the return value and the docstring say.
- **From WP-2103**, whose session passed both faults on. A single fit does not share the second:
  its globs never reach a variable through a tie.
- **Next.** The all-at-once option's name and the two buttons' screens, both Yue's; then build
  them on this branch before #2464 merges, since Together is all at once in the released GUI.

### 2026-12-22 — a fit with no plan does what the flags say, everywhere, and it survived two reviews

A caller marks the parameters to refine, calls `fit()`, and exactly those refine. That now holds
for one pattern, a series, a joint fit and the GUI's Together button. A fresh agent tried to break
the first version, and a code review read the whole change. Between them they found cases where
a scale stayed at its starting value while the fit said it had converged, and those now refuse
or refine. On eight standards and a real 17-pattern ramp the flags give the staged plan's answer.
The order and one restart inside such a fit are still rietx's choice, and Yue has not approved them.

- **Done.** F5 in `cfd83bc8d` and `63e8f5353`. The code review's fixes in `5a5f62255`, each with a
  test: a formula's undecided variable is asked about as a tie's is; a joint stage's `turn_off`
  keeps a row set to refine (`kept_by_setting`); `JointRefinement.unhold` warns that the row stays
  fixed; a joint `set_vary` refuses one direction of a body's turn; the run route answers with the
  plan Together ran and the exported script repeats it; the "Not refined" line goes when a run
  starts or a project opens; a refused series does not offer Together. Two parametric tests, a
  help entry and two manual lines still held the old rule for a variable set `False`.
- **Measured.** `[dev]` venv, CPython 3.12, macOS arm64, other sessions' suites running beside.
  - Numbers in § Flags against plans and § The independent review: 24 of 24 free the plan's set,
    seven standards within 0.07 esd; brucite reaches a lower minimum; the ramp 0.03 esd at most.
  - Touched files: `test_fit_from_flags.py` with the audit, docs and manual tests, 166 passed, 1
    skipped; the parametric and help tests, 99 passed; seven browser files, 42 passed; vitest,
    1257 passed; svelte-check, 0 errors.
  - **Neither whole selection ran on this Mac**: six suites of other sessions were queued. The
    full suite runs on GitHub on `552e4b2b3`
    ([run 50942981556](https://github.com/yue-here/rietx/actions/runs/50942981556)), and the PR's
    own run gives the fast counts. The slow selection last passed on `d595eff4e` (1035 passed, 35
    skipped, 20 xfailed, 1 xpassed), before series and joint fits changed.
  - `tests.reader_output`: unchanged.
- **Calls settled by Claude, checked blind** (`decision-check`; it picked the same on all seven):
  the order stays and the last stage restarts an S/L at zero; Together does not ask about an
  unticked background or scale, since unticking writes `None`; Staged is refused in the route, in
  the page's words; a joint variable set `False` stays fixed and is not warned about; patterns that
  disagree on a shared row's setting are refused at construction (the alternative it added: `False`
  wins, then `True`, the rule inside one model); a fixed-profile Pawley or Le Bail fit is refused
  and told the call that runs it; the GUI's default stays Staged with `mccusker_default`. It sent
  two facts to Yue with the merge: the restart is a tier-3 action, and § Rulings' note on Together.
- WP-2101 is closed; the one line this branch adds there corrects its own record.
- **The full suite on GitHub, later the same day** (`552e4b2b3`, Linux, `[dev,jax,smiles]`):
  20646 passed, 355 skipped, 54 xfailed, 1 xpassed, 1 error. The error was
  `test_holder_cell.py`'s joint fixture, which marked its shared variables `False` and expected the
  plan to free them; it writes no flag now and passes. Windows: 19320 passed and the 2
  worktree-hook failures `main`'s own nightly has. The refine-setting paragraph in root CLAUDE.md
  was 325 B over its budget and is cut to fit.
- **The paper's order, read 2026-12-22** (McCusker et al. 1999, pp. 7, 8, 10 and 11 of the PDF; text, no
  numbers). It says "approximate strategy" and gives: scale, then cell and 2-theta correction
  together, then peak width, then asymmetry, then positions (heavy atoms first), then thermal and
  occupancy, then everything at once. It gives no order for zero before cell, W before U, V, X, Y,
  preferred orientation, extinction or roughness: those are rietx's. And freeing S/L before the
  sample's widths departs from it. No preset frees both, so `ParameterFamily`'s "every preset"
  and "McCusker" claims overstate that one place.
- **Gotchas.** `import rietx.refine` gives the function; the module is
  `sys.modules["rietx.refine"]`. A joint fit refines an undecided variable that a flagged row
  follows, so a test of the refusal must leave that row unflagged.
- **Next.** 1. Yue rules on the merge, the S/L restart, Together's staged run and the two series
  rulings this reverses. 2. D8. 3. F8, since it is a silent wrong value on a preset. 4. F6, with
  Mike's word on the magnetic and time-of-flight places. 5. Parts B and C.

**Generality**

The judge's sections, unedited; it read the tree before `4633c36f7`, which re-ran the standards,
measured brucite and the ramp, and rewrote the rows and § Tier of each rule.

**rietx.refine.Refinement.fit:plan (default, tier 3 -> caller, `'mccusker_default'` -> `None`)**

**weak.** Taking the choice of parameters away from the package is well supported. `caller` is right for that half only. The row also carries an order and a restart that move the answer, and those are the package's choice.

| Question | Author's answer (where) | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | Row: "None refines exactly the parameters the caller set to refine, and raises when there are none, so the default chooses no parameter" | True for which parameters refine. The caller must now also choose between zero shift and specimen displacement on a Bragg-Brentano instrument, which the old default did. The package still chooses the order (item 4) and restarts S/L, the axial-divergence ratio (item 5) | half stated |
| 2. Kind | `ambiguity=3` | Kind 3 fits what to refine. It does not describe the order, which is a route to an answer | partial |
| 3. Case against acting (against a default plan) | Old row: "no program ships a default plan" | `docs/practice.md` § Fixed parameters: in TOPAS, GSAS-II and FullProf "the user's marks are the only authority" (checked there). The old row named a dissenter on zero against displacement (MAUD's wizard) | strong |
| 4. Case for acting (for keeping one) | WP § Flags against plans, agent trial: "All 16 fits freed the right set" and "this illustrates and does not measure a rate" | A bare `fit(data)` now costs one more call. Its frequency is not measured. What the old default bought was measured: displacement in place of the zero moved SRM 660c's cell from +70 to -12 ppm of the certificate. A caller gets that now only by calling `use_preset("mccusker_default")` or flagging the displacement. The WP's "Left as it is" says two presets in a row flag both, and SRM 660c's cell esd grows from 1.4e-5 to 7.3e-5 Å. The comment on `staged._GEOMETRY_SWAPS` says the default frees "never both" (Yue, 2026-11-16) | real cost, loud |
| 5. Tier | `caller` | `docs/milestones/generality.md` § The rule needs "The package chose nothing inside it that moves the answer". The author's `order.txt` shows the order does. One stage against the plan lands more than 1 esd away on 13 of 24 runs. The row counts 5, the runs whose Rwp is visibly worse. A `caller` row also needs no `approved` date, so the tier removes the approval that would cover the order | fails for the order and the restart |
| 6. Families and reference | Row: "the same answer as the preset's plan in 24 of 24 (0.09 esd at most)" | (a) Six of the eight comparators are the comparison harness's own plans, not presets. Only `nac` and `lab6_capillary` use `mccusker_default`, plus a Biso stage (`viz/compare.py`). (b) `flagstd.txt` looks older than the shipped build: its solver counts match the plan's to within 2 on seven standards, while the shipped build's `final` stage adds more (SRM 660c 67 there, 76 in `axial_lift.txt`). (c) On the shipped build brucite no longer matches its plan: S/L 0.0460 against 0, chi-squared 51.60 against 52.82 (`axial_lift.txt`). It agrees with a plan, so it verifies. All eight are development data | stale evidence |
| 7. Record | none given | `StageResult` lists each stage and what it freed; the refusal is a raise | adequate |

Also: `docs/releases/unreleased/wp2341.code-to-check.md` still says "`fit(plan=None)` raises `TypeError` before any work", which is now false. It does not mention the new default or `use_preset`.

What would change the verdict: `flagstd.py` re-run on the shipped build with brucite explained and "preset's plan" corrected, and the order and the S/L restart given their own tier and approval.


*Author:* agreed. The row now says the tier covers which parameters refine and that the order and the restart are tier 3, awaiting Yue's approval.

**rietx.refine.refine:plan (default, the same change)**

**weak.** Same change, same text, same finding as `Refinement.fit:plan`: the removal is supported, and the row's `caller` tier covers an order that moves the answer.

| Question | Author's answer (where) | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | as `Refinement.fit:plan`, word for word | The one-call form has no refinement object before the call, so `use_preset` is out of reach. The caller sets `vary=True` on the models or names a plan | cost not stated |
| 2. Kind | `ambiguity=3` | as above | partial |
| 3. Case against acting | as above | as above | strong |
| 4. Case for acting | none given for this entry point | The refusal's advice (`ref.set_vary`, `ref.use_preset`) names an object this caller does not hold, and does not name `plan=` | real, small |
| 5. Tier | `caller` | as above | fails for the order and the restart |
| 6. Families and reference | as above | as above | stale evidence |
| 7. Record | none given | as above | adequate |

What would change the verdict: as `Refinement.fit:plan`, plus a refusal that names `plan=` for this caller.


*Author:* agreed. The row now says the tier covers which parameters refine and that the order and the restart are tier 3, awaiting Yue's approval.

**rietx.sequential.SequentialRefinement.fit:plan (default, tier 3 -> caller, `'mccusker_default'` -> `None`)**

**weak.** Practice supports one parameter list per series. The row does not say that the ruling it reverses was not named when the go-ahead was given.

| Question | Author's answer (where) | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | Row: refines "on every pattern the parameters the caller set to refine on the models or in a constrain hook, and raises before the first fit when there are none" | With a `prepare` or `constrain` hook the check runs per pattern, so an open setting on pattern N stops the series there (`sequential.py`; `test_a_setting_a_hook_leaves_open_stops_the_series_naming_the_pattern`). "Before the first fit" is true only without a hook. What happens to patterns already fitted is not stated, and Rule 1 protects finished work in a long batch | overstated |
| 2. Kind | `ambiguity=3` | Agrees: whether the setup held still is a fact outside the pattern | agrees |
| 3. Case against acting | Row: "GSAS-II and EasyDiffraction fit every pattern of a series with one vary list" | Confirmed in `docs/practice.md` § Sequential refinement (checked from source there). The old row's dissent, calibrate the instrument and hold it, is served by flags | strong |
| 4. Case for acting | The old measurements moved to `docs/wp/2341-measure/2026-12-21/series-default-plan.md` | The old default closed the CuCr2O4 transition between 111 and 123 K, where holding every width put it near 60 K, 230 K or nowhere. A caller who now flags no width gets the second kind of result with no warning. The row links the file and does not state this | real, understated |
| 5. Tier | `caller`, citing "the single fit's rule, Yue 2026-12-21" | WP § Rulings is franker: it "replaces the series default plan he kept on 2026-11-16 and 11-22, which his go-ahead did not name; the merge is his check on it". The row should say that. The order inside is the package's, as in item 1 | needs his explicit yes |
| 6. Families and reference | none given in the row | `extend/series_joint.txt`: four standards, each cut into two interleaved halves of one scan. Cells agree with the plan's within 0.3 esd. No ramp was run, so nothing tests a changing specimen. Development data | thin |
| 7. Record | none given | Per-pattern entries carry their stages | adequate |

What would change the verdict: Yue confirming the reversal of 2026-11-16 and 11-22 by name, and one real ramp run from flags (CuCr2O4 is on disk).

**The order a flag-driven fit frees families in (`PARAMETER_FAMILY_ORDER`, `ParameterFamily.joins`, `_flag_place`, `plan_from_flags`; not a table row)**

**weak.** Having an order is strongly supported. The twelve places taken from the presets are sound. The places in `joins`, for families no preset orders, have no source and no measurement, and they now act.

| Question | Author's answer (where) | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | `plan_from_flags`: "the caller's flags say *which* parameters refine and this says only *when*" | When moves the answer (item 1, question 5). Of the 13 families with no preset place, ten have a `joins` rank and three go last: occupancy, polarisation and named variables. Peak equations are listed last but are placed by the term they add to | stated, effect understated |
| 2. Kind | none given for the build | WP § Tier of each rule still says "no rank is invented for it" and "no `_audit` row for a placement". Both were true of part A and are false now. The 2026-12-10 judge passed this list as advice only, and named "any code that places a parameter from this list" as what would change that | stale; must be rewritten |
| 3. Case against | `joins` docstring: "It is rietx's own grouping and no source states it" | Practice differs on order. FullProf's manual puts positions before profile. RIETAN-FP's automatic mode refines widths before the cell. MAUD's wizard puts B beside the cell. GSAS-II, TOPAS and EasyDiffraction stage nothing (`docs/practice.md`). For moments, `magnetic_structural`'s docstring says "A refiner may dissent on it, refining the structure first" and "a preset a caller chooses and never a default". `joins=1.5` makes that order the default for a flagged moment | dissenters named, one by the package itself |
| 4. Case for | WP: "freeing everything at once missed in 5 of the same 24, four of them reporting `converged`"; a variable driving a scale, freed last, gave NAC Rwp 0.775 against 0.140 | Strong for having an order, and for placing a row by the earliest thing it moves. Supporting parameter evidence: SRM 660c in one stage lands S/L 50 esd off from the unperturbed cell (`order.txt`) | strong |
| 5. Tier | none given | The twelve placed families fit tier 2: RIETAN-FP and MAUD order the stages for the user, and BGMN stages automatically, with McCusker et al. (1999) cited for the order. I did not check the paper's order. The `joins` ranks are tier 3 | needs two tiers |
| 6. Families and reference | F6 (open task): "Measure the order of the families no preset places ... unmeasured" | None of the ten `joins` ranks has a measured case. `test_the_order_never_contradicts_a_preset` holds the placed families, and leaves out `magnetic_width` | none for `joins` |
| 7. Record | none given | Stage names and `freed` per stage | adequate |

The magnetic (1.5, 7) and time-of-flight (1, 2, 5) ranks are Mike's to rule: `docs/rulings.md`, 2026-11-04 and 2026-12-09.

What would change the verdict: F6's measurement for the `joins` ranks, or those families refused or reported as unplaced until it exists; Mike's yes on the magnetic and time-of-flight ranks; and WP § Tier rewritten.

**The `final` stage: one more solve, and S/L restarted from 0.02 (`plan_from_flags`; not a table row)**

**weak.** The extra solve holds. The restart cures a real failure, but it reverses an earlier decision without saying so, and it skips the guard that decision built.

| Question | Author's answer (where) | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | Docstring: "It also starts an axial ratio S/L that stands at zero from `AXIAL_SL_START`" | It takes a value the fit had reached, zero, and moves it before the last solve | stated |
| 2. Kind | none given | Kind 1 is arguable: the column vanishes at zero, so the solver cannot leave it | plausible, not argued |
| 3. Case against | none given | (a) WP-1955 (the zero-aperture work) treated this as a defect: its review "found the closing stage re-lifting an aperture an earlier stage had walked back to zero", and fixed it with a test. The runner's comment still says a later stage "leaves it where the data put it" (`refine.py`, `_run_stage`). `strategy/refit.py` strips seeds from warm refits for a like reason. (b) The restart goes through `Stage.seed`, which writes 0.02 with no look at H/L. The runner's own lift uses `axial_lift_start`, "never at its partner's value", because a fit started at S/L = H/L with both free can stop 0.005 to 0.017 from the truth. Fluorapatite declares H/L = 0.02, so its restart lands exactly on that line. It worked there with H/L fixed; both free is not tested | real, unaddressed |
| 4. Case for | WP: fluorapatite's half scan ended at S/L 0 "with the cell 2.5 esd off"; row: chi-squared 2.718 -> 2.694 | `test_axial_divergence_driven_to_zero_is_recovered` holds every non-background parameter within 1 esd of the plan's. Corundum returns to zero after the lift (`axial_lift.txt`). Freeing S/L later instead was tried and was worse on zincite and fluorite (`axial_order.txt`) | strong on one pattern |
| 5. Tier | none given; the `fit:plan` row mentions it | Tier 3. Two existing rows are now wrong. `StageResult.seeded` says "the one shipped seed of a stage's own is `_ROUGHNESS_STAGE`'s 0.3" and describes the axial lift as only for a ratio "newly" freed. `StageSpec:seed` says "the one shipped seed" is the roughness one. The `seeded` approval (2026-10-21) does not cover this use | rows owed |
| 6. Families and reference | Row: "no standard worse by more than 1e-4" in chi-squared | Rule 4 bars an Rwp comparison as evidence, and chi-squared is the same comparison. The restart changes the answer on two standards: fluorapatite's half scan, and brucite, where S/L goes 0 -> 0.046 whole and half. Brucite is not mentioned in the WP or the row, and no cell or Biso shift is given for it. One fact in its favour: zincite (0.044) and fluorite (0.038), built on the same round-robin instrument model, sit close to 0.046, though corundum stays at 0 | brucite unreported |
| 7. Record | none given | `StageResult.seeded` on the `final` stage | recorded |

What would change the verdict: brucite's parameters with and without the lift; the partner check applied, with a case where both ratios are free; and a sentence saying why WP-1955's rule does not apply here.

**The refusals of a fit with no plan (`_read_flags`, `_refuse_flags`; not a table row)**

**weak.** Three of the four parts hold: the undecided background, the undecided scale and the undecided driver. "Nothing is flagged" wrongly refuses a legitimate Pawley or Le Bail job, which the author records and leaves open.

| Question | Author's answer (where) | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | `_read_flags`: "Three kinds of row need an answer from the caller, and one nobody decided is `undecided`" | It raises and moves nothing. It does decide that an undecided scale or background is a question while an undecided cell or width is silently kept. `set_vary`'s docstring says `None` "keeps it at its value", with no exception for these two | line drawn, not explained to the caller |
| 2. Kind | none given | Rule 1's "An input that leaves a choice open is surfaced", and Rule 4's raise before any work | fits |
| 3. Case against | F7: "A Pawley fit whose every flag is fixed on purpose, to refine the intensities alone, is refused" | The dissenter is any refiner extracting intensities on a converged profile, for structure solution. FullProf's manual recipe for `Jbt=2` runs "with zero refined parameters" (`docs/practice.md` § Pawley or Le Bail first). The same code refuses Le Bail, which F7 omits. The message offers presets and clearing every setting, and not the route F7 names (`plan="pawley_default"` with the rows fixed). The GUI's Together allows the same job, so the two surfaces disagree. Rule 5 names Pawley as the structure-free method rietx leads with | strong for this one part |
| 4. Case for | Tests: an added phase, Rwp 0.135 against 0.096; a Rietveld fit after a Pawley preset, Rwp 37116; WP: a replaced background, 0.233 against 0.042 | These are wrong models that a fit would report on. Rwp is fair here, since it shows a scale left at its built value and does not justify a correction. Cost to the caller: one call, and the message spells it | strong |
| 5. Tier | none given | A refusal acts on nothing, so no row is needed, as for the D1 refusal | holds |
| 6. Families and reference | the tests above | NAC and synthetic LaB6; enough for a refusal | adequate |
| 7. Record | the raise | No history node, and a series records no run (tested) | holds |

What would change the verdict: a Pawley or Le Bail fit with every row set `False` running, or its refusal naming the call that does run.

**The GUI's Together (`GuiSession.run`, `TICKED_RUN`, `_refuse_unfreed`, `Refinement._plan_from_free`; not a table row)**

**weak.** Skipping the refusals is defensible while the page cannot show "undecided". The author does not argue it, and the Python call the page prints is not the run it made.

| Question | Author's answer (where) | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | `_plan_from_free`: "The rows that stand free now, in a flag-driven fit's order" | It refines what is ticked, in item 4's order, with item 5's restart. It was one stage when Yue approved the screens and the word on 2026-12-19 (WP-2389). `gui-menus.md`'s table still says "every ticked parameter together until it converges", and the Text tab comment still says "in one fit" | changed meaning, wording stale |
| 2. Kind | none given | The order is item 4's. Not refusing is an open input left unsurfaced (Rule 1) | not argued |
| 3. Case against refusing | none given | An unticked row is written as `None` until part C draws three states (D5, open). So `None` is the only "no" a person can give by unticking, and refusing it would block an ordinary choice. The box is visible on the page | good, unstated |
| 4. Case for refusing | none given | The failures behind item 6 are the same here. A phase added after ticking keeps its built scale, and the run reports converged. A second gap: Staged calls `_refuse_unfreed`, which also catches a wavelength ticked beside a cell; Together skips it. I did not trace where that pair is caught. If it is only in the worker, it breaks `gui/CLAUDE.md`'s "A run route refuses in the route, never in the worker" | real |
| 5. Tier | none given | As item 4. WP § Rulings reads "extend it" as covering the GUI; the merge is Yue's check | his to confirm |
| 6. Families and reference | WP: "Together equals Staged on synthetic LaB6" | One synthetic pattern, also held by `test_together_refines_the_ticks_in_order_and_reaches_the_plans_answer`. No saved output for `gui_together.py`, and no real data | thin |
| 7. Record | Each step is a history stage; the run is named `cycle` | The Console's call (`gui/src/lib/refine.ts`, `TICKED_CALL`) is `plan_from_flags([...])` without `reach`. The server passes `reach`. Without it a named variable that drives a scale is freed last, the case that converged wrong at Rwp 0.775 on NAC. So the printed Python can give a different answer from the run it claims to repeat | defect |

What would change the verdict: a printed call that reproduces the run, the wavelength refusal made in the route, and one sentence in the WP saying an unticked box is the GUI's answer until D5 is ruled.

- **2026-12-21 (part A brought up to date with main; a session started from another session)** — Part A
  was three weeks behind main and could not merge. It now holds main as of 2026-12-21, and the
  full suite passes on the merged tree. Main had grown code written when `vary` meant "free
  now" and a fix lived in a hold register: a manual background, a floating origin, a GUI method
  switch, an agent panel, a history restore. Each now reads the three-valued setting. The
  merge also found a defect the branch had carried since 12-10: the fluorapatite comparison
  standard marked every cell and atom row `False`, which is now a fix, so its plan refined
  only the scale. One call goes to Yue (D8: does a new manual-background point start set to
  refine, or left to the plan?); the branch keeps the literal reading until he rules.

  - **Done.** Three merges of `origin/main`: `7735044be` (7ef571452, 2508 commits, nine
    conflict hunks in `refine.py` and the rest listed in its message), `a87c71edc`
    (514b7aaf0; main had split the result-fields page the same day, #2431, so its split is
    taken and this branch's own is dropped) and `fcc3005e3` (f5d119540, clean). The schema
    entry and `VARY_SETTING_SINCE` move to 0.64, since 1.14.0 shipped 0.63 (A4's note).
    `PARAMETER_FAMILY_ORDER` gains main's two new families: a manual background's heights
    at place 1 beside the scale and background, and the monochromator box with no place,
    since no preset frees it. Then 37 failures fixed in four commits:
    - `36961e782`: three capped docs over their caps. The result-fields split (superseded by
      main's), one sentence off API: everything else's lead, and in `docs/rulings.md` the
      2026-12-07 refusal ruling moved to § Promoted (root CLAUDE.md's refine-setting paragraph
      states it) and the 2026-12-06 calibration ruling folded into the 2026-12-05 entry.
    - `ad5b408ad` (GUI lane): the method switch puts the ticks a Pawley run took off back in
      the plan's free set through a new private `Refinement._free_again`, writing no setting;
      the agent panel's "released" reads rows set `False`; the fap standard and its acceptance
      builder write `None`; the GSAS free-set acceptance row is a strict xfail until B2.
    - `c0c3ba087` (core lane): `_prepare_table` frees the plan's free set and the rows set
      `True` in one `set_vary` call, so the table's cell-before-wavelength rule covers both;
      `save_instrument_profile` and the loader write `None` on displacement and transparency;
      fixtures from main that wrote `False` for "not free yet" write `None`.
    - `4c6292ad3`, `d416e3908`: the result-field test reads both pages; two docstrings that
      said a take-back "comes back fixed" now say unfree; the skill's §8.25 back under its
      byte budget; the PowderLine row reads what the fit moved instead of the model's `vary`.
    - Calls settled by Claude, each through `docs/rulings.md`'s funnel with a blind
      `decision-check` (12 calls; it agreed on 11): `from_points` keeps `True` until D8 is
      ruled; a floating-origin take-back gives the DOF back its own setting; `edit` refuses an
      unsure list entry on ties only, since a fix rides on the entry; GUI `_register_arms`
      returns empty `release` and `hold`; `_free_again` over `set_vary(True)`; fap `None`; the
      B2 xfail; the three cap fixes; one restore call; saver and loader both write `None`; a
      declined `True` row warns nothing between fits (the restore's warning reads the plan's
      free set only); the panel's "released" from a table per turn; the two families' places.
      The checker's other facts were taken: the take-back wording above, and `joint.py`'s and
      `background.ts`'s same wording now noted on B5 and C2.
    - `### Inherited` pruned: WP-2355 and WP-2365 have both landed and the merged restore is
      one `set_vary` call; WP-2365's open question on the capillary offsets moved to B1, and
      WP-2062's `PLAN_INFO` sentence naming `hold` moved to C4.
    - Review: `/code-review high` over PR #2129's diff found no important issue.
  - **Measured.** `[dev]` venv, CPython 3.12, macOS arm64, no other suite running.
    - Full suite on `fcc3005e3`'s parent tree (main at 514b7aaf0 merged), 55 min:
      20314 passed, 602 skipped, 55 xfailed, 1 xpassed, 2 failed. Both failures are fixed
      in `d416e3908` and their files re-run green (the skill's byte budget, 198 passed; the
      PowderLine file, 10 passed). The xpass is
      `test_surface_roughness.py::test_qarr_pure_phases_cannot_constrain_roughness[corundum]`,
      non-strict, and it xpasses on a main snapshot too. The last merge (f5d119540) changed
      the GUI attach code; its test files re-ran green (319 and 38 passed).
    - Fast selection against main f5d119540, by collection: +67 ids, -15, net +52. The 15
      removed are renames in place in this branch's own files. The +52 is 12-10's 51 plus
      `test_a_fixed_point_needs_no_refusal_since_its_fix_rides_on_it`. No new skip. The fast
      run on the tree before the last two merges: 19261 passed, 590 skipped, 35 xfailed,
      1 failed (the result-field test, fixed in `4c6292ad3`). `tests.reader_output`: unchanged.
    - What the 52 added tests cost, one local full run's figures: 10.11 s in all, 7.33 s of it
      in `test_refine_setting.py`; none joins the fast tier's slow tail.
    - Lanes (`session_usage.py lanes`): two, both kept; 102 and 61 requests against an
      estimate of 25 each (3.26x); saved +$1.90 and +$2.27; trial row in `process.md`.
      Baseline, selective policy: sessions peaking at 300-450K change by -1 %.
  - **Generality.** Not re-dispatched: this session added no row to `_audit.py` and changed
    none (the merge kept main's `box_a`/`box_b` rows); the saver's `None` on displacement and
    transparency is the loader rule the 12-10 judge already read, applied at save.
  - **Gotchas.** `origin/main` moved twice during this session, once mid-suite. Main fixes
    rows with `vary=False` in more fixtures than the failures showed: the core lane left about
    21 in `test_sequential.py` and some in `test_stephens.py` that pass because nothing in their
    plans needs those rows freed. A new test from main that writes `False` meaning "not free
    yet" will fail the same way; the fix is `None`.

  Next: Yue rules D8 (a one-line change and four tests either way), then reviews and merges
  PR #2129, since it changes what `vary` means for every user. After the merge, part B
  starts with B2, because it turns three strict xfails green (two reader tests and the
  fap free-set row) and B1's capillary-offset question waits on him.

- **2026-12-10 (part A built: A4-A11 and the skill line, ghostshift runners; PR #2129)** — A parameter's `vary` now means what it says, and every fit obeys it. `True` refines the
  parameter in every fit, `False` keeps it fixed through any plan, and `None`, the new
  default, leaves it to the plan's stages, which is what every fit did before. So the silent
  wrong number this WP was opened for is gone: on NAC, a zero shift set `False` stays at zero
  through the default plan and the cell lands where a fixed zero puts it. Saved models now carry
  a format stamp, and any model, project or history without one reads every old flag as
  `None`, so old files fit as before. Two things a script can now meet that it could not before:
  a `vary=True` the plan never frees is refused before any work, and a setting on one turn
  direction of a rigid body is refused. Parts B (readers write the file's own flags, series,
  joint fits, calibration loaders) and C (the GUI and the `.rxt` text, retiring `hold`) are
  still to do.

  - **Done.** A4-A11 and the skill line, in the commits `acc2432b8` to `ff6a6c4b5` (four
    runner sessions and six lanes; each task's box carries its own dated note). The last
    two sessions merged `main` three times; the third (`c3f18a23e`, 2026-12-10) met one
    conflict, two 0.63 entries in `docs/contracts/schema.md`, and kept both. Main's WP-2336 (`SeriesEntry.held_shift_over_esd`) read the retired
    hold register and so returned nothing on this branch; it now reads the model's fixes
    (`e082ab86e`). The review's fixes (`e7c30314e`). The blind check's two changes
    (`7b3c4bb03`): a setting naming part of a rigid body's turn is refused, and `suggest`
    offers no row the caller fixed. The TOF instrument reader's last two `False` writers
    (incident spectrum, a negative sig2) now leave their rows to the plan, as A4 said every
    non-caller writer would; B1 decides them, and time-of-flight calls are Mike's
    (`2e6d99906`).
  - **Measured.** The fast selection on the merged tree (`c3f18a23e`, main at `bf3f21d2d`; `[dev]` venv, CPython 3.12.10, macOS arm64, through `serial.py`): 17641 passed, 497 skipped, 35 xfailed, none failed, in 14 min 40 s. Its count change against main, by collection: +51 cases in the fast selection, all this branch's tests (41 in the new `test_refine_setting.py`; 4 in `test_site_twins_merged.py`; 2 each in `test_params_surface.py` and `test_schemas.py`; 1 each in `test_project.py` and `test_magnetic_width.py`); three files renamed a test in place. No new skip. The one new xfail is the strict xfail on the TOPAS moment test (Gotchas). `test_site_classes`' 15 s wall-clock guard, which tripped on 2026-12-09 under load, passed. `tests.reader_output` exits 0 against the merge-base: the
    standard fit prints the same text. What the 46 added tests cost, one local run's figures (the fast run above): 9.87 s in all, 8.20 s of it in `test_refine_setting.py`, the slowest the two NAC fits (3.05 s and 1.04 s), well under the fast tier's slow tail.

  ```text
      3.05 s  tests/test_refine_setting.py::test_set_vary_false_keeps_zero_fixed_through_the_default_plan  (1 case)
      1.04 s  tests/test_refine_setting.py::test_a_models_own_fixed_flag_holds_through_the_default_plan  (1 case)
      0.67 s  tests/test_project.py::test_a_log_written_before_the_setting_reads_its_flags_as_left_to_the_plan  (1 case)
      0.53 s  tests/test_refine_setting.py::test_a_verify_trial_without_a_history_leaves_the_caller_where_it_was  (1 case)
      0.42 s  tests/test_refine_setting.py::test_run_stage_honours_a_row_set_to_refine  (2 cases)
      0.40 s  tests/test_refine_setting.py::test_a_package_hold_releases_a_row_set_to_refine_again  (1 case)
      0.37 s  tests/test_refine_setting.py::test_a_row_set_to_refine_joins_where_the_plan_frees_it  (1 case)
      0.35 s  tests/test_magnetic_width.py::test_a_moment_set_to_refine_joins_at_the_stage_and_is_a_cold_start  (1 case)
      0.33 s  tests/test_refine_setting.py::test_a_stage_naming_a_fixed_path_reports_it  (1 case)
      0.33 s  tests/test_parameter_table_cost.py::test_a_tie_adds_one_rebuild_and_a_hold_and_the_free_set_none  (1 case)
      0.31 s  tests/test_refine_setting.py::test_a_trial_refuses_to_move_a_row_the_caller_fixed  (1 case)
      0.30 s  tests/test_refine_setting.py::test_a_fixed_row_survives_a_plan_that_frees_it  (1 case)
      0.29 s  tests/test_refine_setting.py::test_a_turn_off_does_not_fix_a_row_set_to_refine  (1 case)
      0.25 s  tests/test_refine_setting.py::test_a_wavelength_set_to_refine_with_the_cell_fixed_is_honoured  (1 case)
      0.25 s  tests/test_refine_setting.py::test_suggest_offers_no_row_the_caller_fixed  (1 case)
      0.24 s  tests/test_refine_setting.py::test_the_plan_keeps_its_free_set_when_a_row_returns_to_it  (1 case)
      0.15 s  tests/test_gui_background.py::test_an_extension_builds_a_term_free_where_a_removed_one_was_fixed  (1 case)
      0.07 s  tests/test_refine_setting.py::test_a_row_set_to_refine_that_the_mode_fixes_is_recorded  (1 case)
      0.06 s  tests/test_refine_setting.py::test_hold_still_refuses_a_row_a_rigid_body_places_and_the_body_takes_a_setting  (1 case)
      0.06 s  tests/test_params_surface.py::test_a_later_set_vary_replaces_a_fix_by_pattern_or_literal  (1 case)
      0.06 s  tests/test_refine_setting.py::test_a_row_set_to_refine_that_the_plan_never_frees_is_refused_on_nac  (3 cases)
      0.05 s  tests/test_site_twins_merged.py::test_a_setting_reaches_the_coupled_direction_from_its_sources  (3 cases)
      0.04 s  tests/test_refine_setting.py::test_hold_and_unhold_are_set_vary_false_and_none  (1 case)
      0.03 s  tests/test_refine_setting.py::test_a_checkout_restores_the_settings  (1 case)
      0.03 s  tests/test_rigid_body.py::test_a_hold_on_one_turn_direction_is_refused_and_the_whole_turn_is_not  (1 case)
      0.03 s  tests/test_refine_setting.py::test_a_dof_writes_through_to_the_coordinates_it_moves_one_dof_at_a_time  (1 case)
      0.03 s  tests/test_refine_setting.py::test_set_vary_writes_each_setting_on_the_model_and_the_last_call_wins  (1 case)
      0.02 s  tests/test_refine_setting.py::test_an_old_history_hold_reads_as_a_fixed_setting  (1 case)
      0.02 s  tests/test_refine_setting.py::test_two_dofs_sharing_a_source_are_both_returned  (1 case)
      0.02 s  tests/test_params_surface.py::test_a_fix_on_an_atom_an_edit_removed_goes_with_it  (1 case)
      0.01 s  tests/test_refine_setting.py::test_unhold_still_withdraws_a_floating_origin  (1 case)
      0.01 s  tests/test_refine_setting.py::test_a_coordinate_takes_a_setting_and_a_symmetry_tie_does_not  (1 case)
      0.01 s  tests/test_refine_setting.py::test_fit_refuses_plan_none_before_any_work  (1 case)
      0.01 s  tests/test_params_surface.py::test_every_family_a_preset_frees_is_in_the_order_and_in_its_place  (1 case)
      0.01 s  tests/test_refine_setting.py::test_a_named_variable_defaults_to_the_plan  (1 case)
      0.01 s  tests/test_refine_setting.py::test_a_row_carries_its_setting_and_whether_it_is_free  (1 case)
      0.01 s  tests/test_site_twins_merged.py::test_a_free_path_on_u22_names_the_pattern_a_position_couples_it_into_in_uij  (1 case)
      0.01 s  tests/test_schemas.py::test_a_bare_model_dump_from_before_the_setting_reads_its_flags_as_unset  (2 cases)
      0.01 s  tests/test_refine_setting.py::test_a_derived_row_takes_its_setting_from_the_sources_it_moves  (5 cases)
      0.00 s  tests/test_refine_setting.py::test_a_wavelength_set_to_refine_beside_a_refined_cell_is_refused_before_stage_one  (1 case)
      0.00 s  tests/test_refine_setting.py::test_a_row_set_to_refine_that_no_stage_frees_is_refused_before_any_work  (1 case)
      0.00 s  tests/test_refine_setting.py::test_the_warm_refit_gate_counts_a_row_set_to_refine  (1 case)
      0.00 s  tests/test_refine_setting.py::test_a_trial_pin_holds_its_row_alone_and_outranks_a_setting  (1 case)
      0.00 s  tests/test_refine_setting.py::test_each_dof_reads_only_the_coordinates_it_moves  (1 case)
      0.00 s  tests/test_refine_setting.py::test_a_fixed_row_is_held_and_a_glob_skips_it  (1 case)
      0.00 s  tests/test_params_surface.py::test_the_family_order_partitions_the_parameter_help_families  (1 case)
      9.87 s  over 46 added tests
  per file:
      8.20 s  tests/test_refine_setting.py  (34 added tests)
      0.67 s  tests/test_project.py  (1 added test)
      0.35 s  tests/test_magnetic_width.py  (1 added test)
      0.33 s  tests/test_parameter_table_cost.py  (1 added test)
      0.15 s  tests/test_gui_background.py  (1 added test)
      0.08 s  tests/test_params_surface.py  (4 added tests)
      0.06 s  tests/test_site_twins_merged.py  (2 added tests)
      0.03 s  tests/test_rigid_body.py  (1 added test)
      0.01 s  tests/test_schemas.py  (1 added test)
  ```
  - **Settled by Claude, checked blind** (a `decision-check` agent given evidence and options,
    never the pick). Ten implementation calls. Eight matched:
    `set_vary(p, None)` returns the row to the plan's free set as the last stage left it
    (clause 8); `set_vary` records a node on every call, as before; `ParameterRow.refinable` is
    `True` for a row fixed by its own setting (its definition is "could `set_vary` free it");
    a Le Bail or Pawley fit fixes a row set `True` and records it in `fixed_by_mode` (clause
    9); a trial pins its row on its own table and leaves the setting alone (`Refinement._pin`);
    `SCHEMA_VERSION` stays 0.63 (one bump a cycle, the constant's rule); a joint fit does not
    read settings until B5; named variables default to `None`; the project readers write
    `None` until B2, with their flags on `model.stated`. One differed and the author took the
    checker's pick on a written rule: a rigid body's turn has one stored setting
    (`rotation_vary`), so `set_vary` or `hold` on one of its directions is now refused,
    naming `…rotation.*` (DESIGN-RULES Rule 4, a request the call cannot honour raises before
    any work). Before, the setting landed on all three directions and only the return value
    said so. The checker also found `suggest`'s candidate filter would score a fixed row
    without ever freeing it; fixed.
  - **Review** (`/code-review high --fix`, 7 findings, 4 applied). Applied: `set_vary` is all
    or nothing, so a refused call leaves the models as they were; a lookup no longer adds
    absent texture terms to a model; `held_shift_over_esd` scores only rows the caller fixed,
    never a locked row a neutron instrument writes `False`; a repeated `hold` records no node.
    Declined, each a call for someone else: (1) unticking a free row in the GUI, or removing
    its `@` in the `.rxt`, writes `None`, and the row stays free until the next plan runs,
    with no warning (part C, under D5); (2) a nested dict without `schema_version`, passed to a
    constructor (`Instrument(zero_shift={"value": 0, "vary": False})`), reads as an old dump
    and its flag becomes `None`; a `Parameter` object or a stamped dump keeps it (measured);
    narrowing it is a reading of D3, so it goes to Yue; (3) a joint-fit row held through
    `JointRefinement.hold` reads `refinable` and names `set_vary(path, None)`, which the
    joint API lacks (B5).
  - **What a reader receives.** The printed fit is unchanged. Added fields:
    `StageResult.kept_by_setting`, `StageResult.fixed_by_mode`, `ParameterRow.free`,
    `NodeAction.unset`, and `schema_version` on `Structure` and `Instrument`. My reading: keep all six; each is empty or constant only where nothing happened, and no other field carries it. A fresh agent given the diff without that reading judged the same (keep all six; `fixed_by_mode` weakly, since a diagnostic could carry it later), so nothing goes to Yue under the 2026-11-22 routing.
  - **Generality** (the `generality-review` judge, pasted unedited below). Author's answers:
    `kept_by_setting` is `weak` because D6 call 6 (a plan's `turn_off` loses to a row set
    `True`) is Claude's lean, not a ruling; it waits on Yue's confirmation, and the row is
    re-tiered if he reverses it. `HOLD_BLOCKED_PLAN` and `blocked_by_hold`: the evidence now
    names a loaded calibration (Q3) and the floating-origin hold (`2e6d99906`). The TOF
    reader's two `False` sites now write `None`. The release note now names polarisation
    among the loader's fixed terms. The five TCHZ seats and polarisation keep Yue's dated
    approvals: they cover the seed and the box, which did not move, and an `approved_by =
    "checked"` would replace his. No test pins the loader split through a default fit yet:
    that is B1's NAC test.

  #### rietx.schemas.results.StageResult.fixed_by_mode (action, tier 1)

  **holds.** The case for acting is stronger. Under Le Bail or Pawley an atom row has no structure factor to move, so its column is dead, and no surveyed program refines structure in those modes.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | `results.py:1665-1672`: "Le Bail and Pawley fix every atom row, and the mode is `fit`'s argument, unknown when the setting was written, so the mode outranks the setting and the stage says so (clause 9)" | It applies to a row the caller set to refine (`vary=True`) that the intensity mode force-fixes: atoms, phase scale, texture, a magnetic width (`refine.py:6006-6032`). The force-fix (`mode_fixed`) is older. What is new is that it now overrides an explicit `True`, and the field lists each such row | stated |
  | 2. Kind | `ambiguity=1` | Kind 1. The column has zero gradient (atoms) or is exactly degenerate with the extracted intensities (scale, texture). That is arithmetic | agrees |
  | 3. Case against | none given | The alternative is to refuse before any work. Rule 4 says a request the call cannot honour raises before any work. The WP (§ The design, clause 9) gives the reason not to: the mode is chosen at `fit`, so a refusal would make one model unusable for a Pawley-first then Rietveld workflow without editing its settings. `_refuse_unhonoured_settings` exempts mode-fixed rows to match (`refine.py:6864-6868`). The weak spot: a caller who set `True` and then chose Le Bail hears nothing except a list field. No diagnostic code fires. No dissenter on the fix itself: `docs/practice.md` § Pawley or Le Bail first records RIETAN-FP's Le Bail template commenting the structure out and FullProf's profile-matching recipe (checked from the manuals there) | none found against the fix |
  | 4. Case for | evidence: "physics: a structure-free mode has no \|F\|^2 for an atom, phase-scale or texture row to move, so the column is dead (mode_fixed_path, WP-1342)" | Correct. Refining the row would add a dead column | strong |
  | 5. Tier | 1, physics | Agrees: deterministic from the model | holds |
  | 6. Families / search | n/a, tier 1 | Not a search heuristic. No threshold | n/a |
  | 7. Record | the field itself | Written by both single-pattern runners (`refine.py:6628-6629`, `7609`, `8000`). A joint fit writes an empty list, as documented. One test, Le Bail with Biso only (`tests/test_refine_setting.py::test_a_row_set_to_refine_that_the_mode_fixes_is_recorded`). No Pawley, phase-scale or texture case is tested | holds, thin test |

  What would change the verdict: a case where a mode-fixed column is not dead or degenerate (for example a Pawley stage where the phase scale still moves the residual).

  #### rietx.schemas.results.StageResult.kept_by_setting (action, tier caller)

  **weak.** The two sides are close. The setting's definition ("refined in every fit") supports keeping the row free. But the precedence between two caller inputs is the package's own choice. That choice was settled by Claude as D6 call 6 (one of six calls the WP marks "settled by Claude, for confirmation"), and the blind checker called it a lean. So the `caller` tier's second condition (the package chose nothing that moves the answer) is not met.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | `results.py:1655-1664`: "a row set to refine is refined in every fit, and a plan's fix loses to the setting as its free loses to a fixed one" | When a stage's `turn_off` matches a row set `True`, the row stays free and the field lists it (`refine.py:5989-6001`). The closing stage replays every `turn_off`, so the row stays free there too | stated |
  | 2. Kind | `ambiguity=1` | Both inputs are the caller's: the setting, and a `turn_off` in a plan the caller wrote. No preset uses `turn_off`, and `magnetic.py:2512` copies only the caller's. Picking which statement wins is a precedence choice. WP § D6 call 6: "The checker called this a lean: it reads 'refined in every fit' as 'in every stage'. Alternative: the plan's `turn_off` wins for that stage." A lean is not unanimity | disagree: kind 1 is not shown |
  | 3. Case against | none given in the row | A competent refiner who writes a stage-level `turn_off` means "fix this here". That is a later and more specific statement. In GSAS-II's scripting a step's `clear` unsets a flag however it was set, and the last write wins (`docs/practice.md` § A stage that fixes a parameter, checked from source). D6 call 1 itself grounds `set_vary` on "the last edit wins in TOPAS, GSAS-II and FullProf". There is also a reporting asymmetry. `turn_on` against `False` records `blocked_by_hold` and emits `HOLD_BLOCKED_PLAN` (an info-level diagnostic). `turn_off` against `True` records a field and emits no code | real dissent from practice |
  | 4. Case for | evidence: "the caller's setting outranks a plan's turn_off (WP-2341 clause 4, D6 call 6, checked blind 2026-12-07)" | The mirror case (a fix beats a plan's free) is Yue's ruling of 2026-12-05. A rule that symmetric is easy to state. A blind `decision-check` agent picked the same option. No measurement of the cost either way | moderate |
  | 5. Tier | `caller` | Condition 1 holds. Only the caller writes `True`: this diff removes the package's `True` writers (`background/auto.py:185`, `strategy/magnetic.py:1149, 1194, 1579`, `supercell.py:1275`), and a grep of `src` found no other. Condition 2 fails: the precedence moves the answer (a row refines through a stage the caller's plan fixed it in), and it is the package's choice. Tier 3 with the D6 lean as its judgement ground fits better, or `caller` once Yue confirms D6 call 6 and the row cites that ruling | weak |
  | 6. Families / search | n/a | No threshold | n/a |
  | 7. Record | the field | Written by both single-pattern runners. Tests: `test_a_turn_off_does_not_fix_a_row_set_to_refine`, `test_a_package_hold_releases_a_row_set_to_refine_again`. No diagnostic | recorded |

  What would change the verdict: Yue confirming D6 call 6 (then `caller` holds, with the ruling cited in the evidence), or the row re-tiered to 3 with that lean named.

  #### HOLD_BLOCKED_PLAN (code, tier caller; evidence changed)

  **weak.** Reporting is the right response and the level is right. But the new evidence, "opt-in … None by default", is incomplete. Default paths now write `vary=False` on the caller's behalf, and the code reports those fixes as the caller's.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | `responds="nothing: the held paths stayed where the caller held them"` | It reports, once per fit, the fixed paths that a stage's `turn_on` matched. It moves no value | stated |
  | 2. Kind | `ambiguity=1` | A report of what was done. Kind 1 | agrees |
  | 3. Case against (against the caller tier) | none given | `False` has writers other than the caller on default paths. (a) The three calibration loaders (`instrument_profile.py:202, 832, 1570`), which the GUI routes call (`gui/imports.py:364`, `gui/session.py:5424`). After a loaded calibration, every fit with a preset that frees the zero or U-Y fires this code on those terms. (b) The TOF reader's incident-spectrum coefficients and a negative sig2 (`instrument_tof.py:602, 821`, not touched by this diff). (c) TOPAS-TOF's `difb` (`topas_tof.py:626`). The function's own docstring rests the code on "a hold is only ever deliberate, so the set here is the caller's own declarations and nothing else" (`refine.py:10082-10086`). That stays true only while no default path writes `False` | gap in the evidence |
  | 4. Case for | evidence: "reports which turn_on glob met the caller's fix and moves no value" | The default is now `None`, and an unstamped old model reads as `None` (D3, the ruling that stamps each model with a schema version). So an ordinary fit stays silent. That is the discriminator WP-1310 lacked, and the new default gives it | strong |
  | 5. Tier | `caller` | Defensible only if calling a loader whose documented contract is a frozen calibration counts as the caller asking for it by name (that loader contract is Q3, Yue's ruling of 2026-12-06 that a loaded calibration's terms are fixed). The row must say so, and `responds` should read "where the caller or a loaded calibration fixed them" | weak |
  | 6. Families / search | n/a | No threshold | n/a |
  | 7. Record | `StageResult.blocked_by_hold` | Yes. Tests: `test_a_fixed_row_survives_a_plan_that_frees_it`, plus the NAC tests at `test_refine_setting.py:540-591` | recorded |

  What would change the verdict: evidence naming the loaders (Q3) and the TOF reader's writers as `False` sources, or those writers moved to `None`.

  #### rietx.schemas.results.StageResult.blocked_by_hold (action, tier caller; evidence changed)

  **weak.** Same finding as `HOLD_BLOCKED_PLAN`, plus one writer that is older than this change.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | evidence: "the caller's fix outranks a plan glob (WP-1435, WP-2341)" | A row with `Entry.held` set, unlocked and untied, that a stage's `turn_on` matched and did not free (`refine.py:5959-5963`) | stated |
  | 2. Kind | `ambiguity=1` | Kind 1: a fix by the user is never freed later (Yue, 2026-12-05) | agrees |
  | 3. Case against (against the caller tier) | none given | The `False` writers listed under `HOLD_BLOCKED_PLAN`. Also the floating-origin hold, a package hold on a default path (`Phase.floating_origin`, WP-1912), which also sets `Entry.held` and lands in this field (`refine.py:10088-10091`). That one predates this change, but the rewritten evidence still omits it | gap |
  | 4. Case for | as above | Strong for the caller's own `False`, which the 2026-12-05 ruling covers | strong |
  | 5. Tier | `caller` | Weak for the reasons above | weak |
  | 6. Families / search | n/a | n/a | n/a |
  | 7. Record | the field; feeds `HOLD_BLOCKED_PLAN` | Yes | recorded |

  What would change the verdict: evidence that names every `False` writer and the floating-origin hold.

  #### rietx.schemas.instrument.ProfileTCHZ:u, :v, :w, :x, :y (default rows; stored `vary` False → None)

  One section for the five seats, since the change and its grounds are identical for each. **holds.** The case for the change is stronger. `None` reproduces what `fit()` always did with these terms. Keeping `False` under its new meaning would have fixed an uncalibrated width at its seed on every fit.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | dispatch: "their stored `vary` moves False -> None (the schema default is now None; value, bounds and approval unchanged)" | An uncalibrated U-Y is left to the plan. Before, `fit()` wiped every flag and the plan freed by stage, so `fit()` behaves the same. `run_stage` behaves the same too: a `False` flag and `None` both leave the row fixed until a stage frees it | stated |
  | 2. Kind | `ambiguity=1` | Kind 1 for the setting: an uncalibrated width must refine | agrees |
  | 3. Case against | none given | Keeping `False` would mean "fixed through every plan", so the default plan would refine no width. I found no competent refiner who leaves an uncalibrated profile fixed. TOPAS fixes a bare number by default, but it has no plan, so it does not bear on a plan-driven default. none found | none found |
  | 4. Case for | none given beyond the dispatch | `None` is the only value that moves no number (release note `wp2341.code-to-check.md:1-4`) | strong |
  | 5. Tier | 3, `approved` 2026-10-21 / 2026-10-23, unchanged | Those approvals covered the seed and the bounds. The `vary` element's meaning changed completely: `False` was a no-op for `fit()` then, and would be a fix now. `_audit.py`'s docstring says a changed value "reopens the row's audit", but the row keeps its old approval date and adds no note | holds; re-approval or a note owed |
  | 6. Families / search | n/a | The seed rows' evidence is unchanged | n/a |
  | 7. Record | none given | `parameters()` carries each row's setting in `vary` and the reason a row is fixed in `held_because`. No action fires | adequate |

  What would change the verdict: a preset that does not free a width a fit needs, which would make `None` a silent fix in practice.

  #### rietx.schemas.instrument.Source:polarization (default row, ambiguity 3; stored `vary` False → None)

  **holds.** The case for the change is stronger. No preset frees K (the polarisation fraction), so it stays at its assumed 0.5 as the grounds say. `False` would instead make a caller's broad glob report it as the caller's own fix.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | grounds: "0.5 stays the held start and the result records it as assumed (B9, ruled 2026-10-19)" | K is left to the plan. `PARAMETER_FAMILY_ORDER` lists polarisation as "freed by no preset" (`staged.py:1378`), and a grep of `strategy/` finds no glob that matches it | stated |
  | 2. Kind | `ambiguity=3` | Kind 3: K is a fact about the instrument, outside the pattern | agrees |
  | 3. Case against | none given | A refiner might want K never freed even by a broad `instrument.*` glob, since a wrong K moved Biso by 12σ at nearly unchanged Rwp (WP-1311). But such a glob freed K before this change as well, so nothing regresses | weak against |
  | 4. Case for | as grounds | `None` keeps "held unless a stage names it". `False` would misattribute the fix to the caller in `HOLD_BLOCKED_PLAN` | strong |
  | 5. Tier | 3, approved 2026-10-19 | As for the TCHZ seats, the approval predates the new meaning of `vary` | holds; note owed |
  | 6. Families / search | n/a | n/a | n/a |
  | 7. Record | "recorded as assumed in WP-2015" | Unchanged | holds |

  What would change the verdict: a preset that frees `instrument.polarization`.

  #### Refusal of a row set True that no stage frees (`refine._refuse_unhonoured_settings`; not a table row)

  **holds.** The case for acting (refusing) is stronger. It carries a ruling and a measurement, and it is a refusal before any work, not an automatic action.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | WP § Tier of each rule: "a refusal before any work, Rule 4's form for a request the call cannot honour. No automatic action, so no `_audit` row for a placement" | It raises `ValueError` naming up to 10 rows and two fixes: a plan that frees them, or `set_vary(paths, None)` (`refine.py:6869-6883`). It also refuses a wavelength set `True` beside a free cell (`refine.py:6846-6863`) | stated |
  | 2. Kind | refusal (Rule 4) | It decides nothing, so no kind applies. The wavelength half is kind-1 physics: d = λ/(2 sin θ) fixes only the product | agrees |
  | 3. Case against | WP § D1: "Stage one, as TOPAS and GSAS-II refine everything flagged at once" | A TOPAS or GSAS-II user who sets flags expects them refined, and the refusal costs that user a rerun. The release note counts 33 `vary=True` lines in docs and examples and 315 in tests that now raise | real cost, loud |
  | 4. Case for | WP § Measurements, `late_join.py`: "stage one … 3 wrong … status converged, no error-level diagnostic"; "last stage … 2 wrong" (of 18 rough starts, four families, development data) | Every join rule tried returned a wrong answer reading "converged" on some starts. D1 ruled by Yue 2026-12-07 ("they should make a new plan rather than us assuming for them") | strong |
  | 5. Tier | none (no table row) | Agrees: no automatic action. Mode-fixed rows are exempt, consistent with `fixed_by_mode`. Unchecked by me: whether a `True` written straight onto a model row that a symmetry tie outranks is dropped silently by `would_free` | holds |
  | 6. Families / search | n/a | NAC tested under `mccusker_default`, `magnetic_width` and a custom plan (`test_refine_setting.py:594-609`); GUI path at `test_gui_server.py:2352` | verified |
  | 7. Record | the raise | Before any work: `ref.history is None` is asserted | holds |

  What would change the verdict: a silent drop of a `True` setting on a tied or locked row.

  #### rietx.strategy.staged.PARAMETER_FAMILY_ORDER (published advice; not a table row)

  **holds.** Advice that decides nothing has little to answer for, and its order is pinned to the presets by a test. One attribution is unverified.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | `staged.py:1314-1317`: "published as advice … No code places a parameter from it" | Grep: read only by the docs generator (`docs/reference_pages.py:471`), the refusal's message text, two tests and the skill. Nothing acts on it | decides nothing |
  | 2. Kind | advice (ruled "advice only", 2026-12-07) | n/a | agrees |
  | 3. Case against | none given | The docstring attributes the order to McCusker et al. (1999). I did not check that paper's order. `docs/practice.md` § A stage that fixes a parameter records FullProf's manual advising "scale, then zero/background/cell, then positions, then profile" (positions before profile). That is the reverse of places 4-5 against 8 here. RIETAN-FP's `NAUTO` example and GSAS-II's scripting recipe agree with rietx. The page could say that practice differs | minor |
  | 4. Case for | test docstring: "The order is quoted from the presets, so the presets are its check" | `test_every_family_a_preset_frees_is_in_the_order_and_in_its_place` and the partition test against `PARAMETER_HELP` hold it to the presets. The 11 families no preset frees get `None`, and no rank is invented for them | strong |
  | 5. Tier | n/a | The table cannot see it: the numbers sit inside dataclasses, which `_audit.py`'s docstring lists as invisible to the walk. Not needed, since it decides nothing | n/a |
  | 6. Families / search | n/a | n/a | n/a |
  | 7. Record | n/a | n/a | n/a |

  What would change the verdict: any code that places a parameter from this list.

  #### A plan's `turn_off` against a row set True, and Le Bail/Pawley against a row set True (flagged behaviour)

  **weak.** This is the behaviour behind the two new fields. The mode half holds, as `fixed_by_mode` above. The `turn_off` half is weak, as `kept_by_setting` above: the precedence is Claude's D6 call 6, a lean that GSAS-II's last-write-wins scripting dissents from, and only a field records it, with no diagnostic. A `turn_on` against `False`, by contrast, gets the `HOLD_BLOCKED_PLAN` code.

  What would change the verdict: Yue confirming D6 call 6.

  #### Readers write None; calibration loaders write False on calibration terms (flagged behaviour)

  **weak.** Both decisions stand: the readers' `None` until part B's task B2, and Q3's calibration fixed on load. But the change does not carry a test for the loader half, and two TOF reader sites still write `False` that this change does not name.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | release note: "A project read from TOPAS, GSAS, GSAS-II or FullProf leaves every parameter to the plan"; "`load_instrument_profile`, `read_gsas_prm` and `read_gsas2_instprm` fix the calibration terms … displacement and transparency arrive `None`" | Readers: flags parsed and dropped onto `None`. They are still on `ProjectModel.stated` (`registry.py:159`). The recipe reader calls `leave_to_plan` after `_read_plan` (`recipe.py:334-337`), so its flags reach the fit through its plan. Loaders: `_calibration_parameters` (`instrument_profile.py:207-218`) also fixes polarisation (line 223), which the release note's list omits | stated, one omission |
  | 2. Kind | Q3 ruled; D2 ruled faithful (task B2) | Readers: `None` reproduces what `fit()` did before, as an interim step. Loaders: kind 1 by Yue's ruling | agrees |
  | 3. Case against | WP § Practice | Loaders: TOPAS delivers a calibration "as the file was written", and MAUD's wizard re-frees (`practice.md` § Fixed parameters, checked from source and manuals there). Readers: D2 rules faithful, so shipping part A alone ships readers that drop the file's flags until B2. The release note says so | dissenters exist; ruled |
  | 4. Case for | Q3: "Clearly, we should hold them on load. Otherwise, why would we even do a calibration?" | GSAS-II clears every flag on load (`GSASIIfiles.py:531`), and FullProf's IRF carries no codewords (`practice.md`, checked) | strong |
  | 5. Tier | ruled; tier-2 practice | Loaders: holds. Not seen by the table | holds |
  | 6. Verification | WP task B1: "Test on NAC with a loaded profile" (still open) | No test in this diff pins the loader split. `tests/test_v02_core.py:329` `assert not frozen.profile.w.vary` passes for `None` too. No test asserts displacement arrives `None` or that the default plan leaves the calibration fixed. The WP's inventory said A4 would write `None` at `io/instrument_tof.py:575, 794`. Those sites (now 602 and 821: incident-spectrum coefficients, a negative sig2) still write `False`, and they now hold through every plan. Neither the release note nor this item names them | gap |
  | 7. Record | `parameters().held_because`: "fixed by its refine setting (vary=False)" | Yes, plus `HOLD_BLOCKED_PLAN` when a plan's `turn_on` meets them | recorded |

  What would change the verdict: a test pinning the loaders' `False` and `None` split through a default-plan fit, and the TOF reader's two `False` sites either set to `None` or named in the release note.

  - **Gotchas.** Part A changes a default and a stored format, so PR #2129 goes to Yue, not
    to a shift's merge. A magnetic moment's modulus and angles share one setting, so a
    moment's direction cannot be fixed with its magnitude refined; the TOPAS-reader test
    `test_one_moment_name_is_one_moment_parameter` is a strict xfail, `magnetic._fit` moved
    from a hold to a pin, and the LaMnO3 fixture leaves its moment to the plan: that is
    Mike's call (magnetic path). The GUI's "fix" action now writes a permanent `False`
    (part C). The shared matplotlib font cache broke between 21:33 and 22:10 UTC on
    2026-12-09; runs in that window are not quotable, and later runs used a private
    `MPLCONFIGDIR`. PR #2152 (WP-2365, open) rewrites `io/instrument_profile._iter_parameters`
    to walk every instrument `Parameter` but the background; this branch's
    `_calibration_parameters` wraps it, so whichever merges second meets a small textual
    conflict and keeps both (its body says the same). Two B2 looks: the FullProf magnetic
    read message still says "whole moment free" while the reader writes `None`; the
    TOPAS-TOF reader leaves an unstated DIFB `False`.
  - **Not done.** The full suite has not run on part A's final tree (Acceptance asks for it
    once); the nightly runs it after merge. Parts B and C.
  - **Next.** Yue reviews #2129 and rules the two calls above (the GUI untick, the unstamped
    dict); Mike rules the moment's one setting. Then part B, starting with B2 (readers write
    the file's flags and record where each came from), since B3, B6 and the reader tests'
    xfails wait on it. D4(b) and D5 still gate part C.

- **2026-12-09 (part A begun: A1-A3, ghostshift runner)** — Part A now has its map and its
  size. Every place the package writes or reads a refine flag is listed in § Inventory, with
  the joint-fit rule the plan asked for. A spike that only gives the flag its third value and
  makes `fit()` obey it breaks 330 fast tests. 80 % of the failure reports trace to two places
  that wrote "refine" where it used to mean nothing: one test helper and one background
  helper. So most of part A's churn is mechanical, and the real work sits in about 47 reports
  over 20 test files. One new consequence for the release note: a script that sets
  `vary=True` on a parameter its plan never frees will now raise, where today the flag is
  ignored. No package code changed.
  - **Done.** A1: the six-program survey is `docs/practice.md` § Fixed parameters, strategies
    and loaded calibrations, and `2341-design/practice-draft.md` is gone. A2: § Inventory,
    (a)-(f), read by three agents and spot-checked at the lines tasks rest on. A3: § Measurements,
    "What the setting alone moves", with the script at `2341-measure/spike_a.py`. PR #2122.
  - **Settled by Claude.** The joint rule (§ Inventory (e)): two patterns giving one shared
    column different settings is refused before any work, naming the column, each pattern's
    setting and three fixes. Grounds: DESIGN-RULES Rule 1's surfaced-input clause, Rule 4's
    raise-before-work, and Rule 5's convention (disagreeing per-pattern starts are refused
    today). Alternatives: combine by the derived-row rule; an explicit setting beats `None`
    with only `True` against `False` refused; pattern 0 wins; ignore settings as today. A
    blind `decision-check` agent picked the same option. It also caught two errors in the
    brief, both fixed in § Inventory (e): a shared instrument path (the caller's `shared`
    globs) meets the conflict with one structure, and the bounds intersection is at
    M:2209-2218.
  - **Measured.** Fast selection on a `git archive` copy of `main` `328bc2712`, `[dev]` venv,
    CPython 3.12, macOS arm64: 17231 passed, 497 skipped, 31 xfailed, 16 failed and 35
    errors, all 51 from the copy having no `.git`. The spike on the same copy: 16901 passed,
    279 failed, 102 errors, skips and xfails unchanged. 330 new failures or errors, none
    fixed. `tests.reader_output` exits 0 on this branch.
  - **Gotchas.** The spike runs on a copy, never in a worktree, because it edits
    `params/vector.py` and `refine.py`. PR #2113 (WP-2355, unmerged) changes how often a verb
    rebuilds the table in those files, so A5 and A8 should start after it lands or rebase onto
    it. pytest-xdist collected nothing from a list of node ids on the copy, so the
    per-failure classification read the spike's own log by failure section.
    `make_lab6`'s `vary=True` cell feeds 302 test uses: change it in A4's commit, or the
    refusal floods the run.
  - **Review** (`/code-review high --fix`, 7 findings, all applied). Two mattered: eight
    sites in `params/vector.py` append a table row without passing `_add`, so A5 must record
    the setting at each (the spike saw none of them); and three more package `True` writers
    (`BackgroundFixedPlusChebyshev.from_pattern`, `rietx compare`'s arPLS variant). The rest
    corrected line numbers, path prefixes and the 183/47 split.
  - **Not done.** A4-A11 and the skill line. A6 (the published family order) is settled by
    the D1 ruling, but its family names reach the help entries and the manual, so check first
    whether `help.py`'s existing family globs can carry it before naming anything new.
  - **Next.** A4 (schema, `schema_version`, every non-caller writer to `None`, the `True`
    helpers to `None`, `make_lab6` with no setting), then A5 and A7 together, since the spike
    shows the table and `fit()` change as one. Yue still owes D4(b) and D5, which gate part C
    only.
- **2026-12-08 (renumbered and handed over, ghostshift runner)** — This plan was filed as
  WP-2340 on a branch that never reached `main`, and `main` gave 2340 to the strain-surface
  WP first. It is now WP-2341, the next number free on `main` and on every remote branch, and
  it goes to `main` on its own PR so a session can find it. Nothing in the design changed. Two
  decisions still wait on Yue, and both gate only part C: D4(b), how the `.rxt` text document
  marks a row left to the plan, and D5, how the GUI draws the three states. Parts A and B can
  start.
  - **Done.** PR #2087, branch `wp2341-refine-flag-rulings`, cut from `refine-flag-rulings` (4 commits,
    242 behind) and merged with `origin/main`. The file and its `2341-design/` and
    `2341-measure/` directories renamed, and every `WP-2340` and directory path inside the
    file rewritten. The bare "2340" in the 12-07 entry below is history and stays, as do the
    `FilePar.java:2340` source-line citations in `2341-design/`. Priority line and § For the
    maintainer updated to the rulings. WP-2335's `### Inherited` now says it closes into this
    WP under D7, and its Priority falls to P4. `docs/rulings.md` § Defaults and bounds gains
    two standing rulings from § Rulings, since each decides cases beyond this WP: a fix is
    never freed later (12-05, scoped "Imported only" on 12-07), and the package does not
    guess where an extra parameter joins a plan (D1).
  - **Gotchas.** The four plan commits keep their `WP-2340:` subjects (left unrewritten on
    the lead's instruction). The session-start hook credits a `WP-NNNN:` commit to whichever
    file holds that number, so until those commits leave its window it flags the
    strain-surface WP-2340 for a repair it does not owe.
  - **For the shift lead.** Memory note `refine-flag-design-open.md` names the old number and
    branch: repoint it to WP-2341 and branch `wp2341-refine-flag-rulings`.
  - **Review** (`/code-review high`, 8 findings, 5 applied). Task A10 rewritten to D1's
    ruling: the refusal test under a Rietveld, a magnetic and a custom plan, and no join rule
    to test (the 12-07 entry's "still to rewrite" is now done). The Priority line says only
    D6 call 2 was ruled. § Practice no longer contradicts its MAUD sentence. `late_join.py`'s
    docstring now says what it compares and what it cannot see, and its stage copies use
    `dataclasses.replace` (checked to build the same stages, so `late_join.txt` still
    matches). Declined: changing what `worst()` compares (rows missing from one run, DOF
    rows), since the recorded output would no longer match the script; and the stale
    pointers in `2341-design/refine-flag-design.md`, a dated copy of the 12-06 write-up.
  - **Next.** Yue rules D4(b) and D5 (§ For the maintainer); neither blocks part A. Part A
    starts with task A1.
- **2026-12-08 (D2's second half, decisions session; reconstructed post hoc)** — Commit
  `7d91f6d02` recorded Yue's "Imported only" ruling on D2's second half: a plan replaces
  flags that arrived from a file, and a fix set in rietx holds through any plan. It rewrote
  the D2 entry in § Rulings, the D2 brief and task B2 to match, and extended the 12-07 entry
  below (11 lines added, 7 removed, this file only). Task B2 now records where each setting
  came from. This entry exists because the commit is dated 2026-12-08 UTC, a day after the
  entry that names it. Open after it: D4(b), D5.
- **2026-12-07 (rulings recorded, decisions session)** — Yue ruled D1, D3 and D4 (§ Rulings).
  Recorded: clause 3, the tier note, tasks A4, A6, A8, A10 and C1 rewritten to match; the D1,
  D3 and D4 briefs marked ruled and kept. Still to rewrite when part A starts: A10's sentence
  on the nine `late_join.py` cases and the magnetic and custom-plan checks, since no join rule
  exists to test (keep the refusal test and the NAC misuse tests). The number 2340 is taken on
  `main` by #2062's strain-surface WP, so this file needs a new number before it lands. Open:
  D2, D5, D6 (confirm), D7. No code. Later the same day: D2 ruled faithful with one half
  open (§ Rulings); D7 and D6 call 2 ruled; D6's other five stand as settled. Open: D2's
  second half, D4(b), D5. D2's second half then ruled "Imported only". #2041 closed with
  a comment (2026-12-07). Open: D4(b), D5.
- **2026-12-07 (filed, planning session)** — no open WP owns this: WP-2335 owns the single
  fit's `set_vary` trap and its ruled fix was a hold, which the 2026-12-07 ruling replaces
  with a setting on the model that spans readers, series, joint fits and the GUI and changes
  the stored format. WP-2335 closes into this WP under D7.
  - **Done.** The 2026-12-06 write-up checked against `main` at `deeeaac4b` and copied to
    `2341-design/`. Yue ruled for the setting on the model. Two measurements run
    (§ Measurements). The plan written, reviewed by two clean agents, and revised.
  - **Changed by the measurement.** The session's first pick for D1 was "the plan's own
    stage, or else the last stage". The nine-case test showed the last stage fails when the
    extra is the cell, so the pick is now "own place".
  - **Blind check** (a `decision-check` agent, given evidence and options without the
    picks). Same option as the author on all six calls of D6. It added: `set_vary` keeps
    returning every path it changed; `set_vary`'s default stays `True`; `unhold` is how a
    floating-origin hold is withdrawn and `hold` refuses rigid-body rows; write-through is
    per DOF. It routed the old hold records to Yue as a stored-format change, now in D3.
  - **Critical review** (a fresh Opus agent, read-only, 12 findings, each checked against
    the tree before it was accepted). Four blockers, all taken:
    (1) a model saved alone carries no schema version, so "old flags read as `None`" could
    not fire: now D3;
    (2) part A alone was not green, because readers and loaders write `False` for an
    unflagged value: task A4 now neutralises every such writer in the same change, and B1
    no longer fixes displacement and transparency;
    (3) the derived-row section was wrong in places (rigid-body and moment flags are plain
    booleans, variables live on the refinement, x, y, z are tied rows that take no
    `set_vary` today): § Rows that have no `Parameter` rewritten;
    (4) the late-join test used "own place" as its own reference, and the registry's
    meta-test would have failed on the two magnetic presets: the table now uses the
    shipped-start consensus as reference, its limits are listed, and A6 places only rows a
    plan does not name.
    Gaps taken: the joint fit's rule moved ahead of the schema change (A2(e)); clause 9 on
    what a caller hears when a setting is outranked; the inventory of reads; the `None` arm
    on the history node; the warm re-fit gate; the trial-fit premise (A9); D4's two names;
    D2's escape hatch releasing a calibration; the warning option under D6 call 1.
    Not verified by either agent: WP-2335's "six of eight presets", bit-identical replay of
    old histories, and whether any derived basis has two DOFs sharing one source.
  - **Not done.** No code. The Q1-Q3 rulings and handover entries on PR #2041's branch are
    not on `main`; this file restates the rulings. Nothing was posted publicly and no PR
    was opened for this branch.
  - **Next.** Yue answers D1-D7 in a new session. Then part A starts at A1.
