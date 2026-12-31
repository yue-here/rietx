# WP-2148 — A held standard's cell pins the wavelength, and a skipped λ is said

Milestone: unscheduled · Status: 🔄 2026-11-16 — in review, PR #1575; data support filed as #1581
Track: What fires, and what stays silent
Depends on: —
Priority: P2 2026-11-15 — a silent wrong answer on a path few fits run (a standard-plus-sample wavelength calibration freed in one stage: λ is dropped, the sample cell takes its error at −496 ppm, z −109, and the fit reports converged), plus a false refusal of the same calibration staged apart

## Goal

A constant-wavelength fit refines λ beside a free sample cell whenever a
phase with a held cell is in the pattern, in one histogram or in a joint
fit. A stage whose glob would free λ and cannot says so in its result.

## Context

**The physics.** A powder pattern measures d = λ/(2 sin θ), so for one
phase λ and the cell trade exactly. Any phase whose cell is held pins the d
scale for the whole histogram. λ is then measurable, and every other phase's
cell refines against it. That is how a wavelength is calibrated against a
certified standard in a mixture. The fence already admits the single-phase
case (`tests/test_wavelength_freedom.py`,
`test_a_held_cell_makes_the_wavelength_measurable`), and its refusal text
already says "Hold the cell (what a certified standard is for, and how a
wavelength is calibrated)".

**What the tree does, checked at `98d7ba8e3`** (a table-level script: two
cubic phases, phase 0's cell held, phase 1's free, one histogram):
- `ParameterTable.check_wavelength_against_cell` (`params/vector.py:3028`)
  refuses a free λ whenever any cell length is free. With phase 0 held and
  phase 1 free it raises, naming `phases.1.cell.a`, the sample's cell.
- `set_vary(["phases.1.cell.a", λ], True)` returns only the cell. The skip
  (`params/vector.py:3984`, through `_cell_is_free`, `:4044`) asks whether
  any cell is free. It does not ask whether a held cell pins the scale.
- The joint check `params.vector.check_wavelength_freedom` (`:133`, called
  from `MultiParameterTable`) counts wavelengths: all N free is refused, even
  when a held standard cell in the shared structure pins every histogram.

**Measured by the reporter** (issue #1550, `origin/main` `a23d06e14`, a
synthetic Debye-Scherrer pattern of Si held at its certificate plus CeO₂
free, λ planted 500 ppm high, the refusal bypassed in-process):
- One histogram, λ freed in its own stage: λ lands 0.92 esd from the
  planted value and CeO₂ a 0.98 esd from its truth, GoF 1.013.
- Two histograms, both λ free: each within 1.15 esd, GoF 1.017.
- One stage freeing CeO₂ a and λ together, on `main`: λ is skipped with no
  message, CeO₂ a comes back 496 ppm low (z −109), GoF 17.9, status
  `converged`, and no diagnostic names the skipped λ.
- The genuinely flat case, the Si cell freed as well: λ's esd is 360-870×
  the held-standard case's, pairwise ρ = +1.000 and `FLAT_DIRECTION` fires.
  So the data separate the two cases by about three orders of magnitude in
  the esd, and the fence must keep refusing the second.
- One more defect under the bypass: `WAVELENGTH_CALIBRATION` says "The shift
  is taken against the held cell" where no cell is held.

**The TOF twin.** The reporter's fork fixed the same false refusal for bank
DIFCs (`mustachefeeling/rietx` commit `b9212ec20`, branch
`pr/tof-t5-20261106`, no PR on 2026-11-15; T-5 is fenced at ROADMAP § v2+).
Its `params.multi.check_calibration_freedom` treats a bank's scale as
pinned when its DIFC is held or a phase present in it has a held cell, links
each free DIFC to the free cells of the phases in its bank, and refuses by
name a linked set that reaches no pin. Under that rule λ plays DIFC's part,
and the single-histogram check and the joint N − 1 count become two cases of
one connectivity rule. Read it as prior art: the fork's code is the
reporter's, and a shared rule is worth having only if T-5 lands with it.

**Which phase is "present".** A phase pins the scale only if the data see
it. A held cell of a phase the data cannot see (WP-1301's absent-phase
hold, scale under 3σ of its esd) pins nothing. The rule needs the phase's
support, read where WP-1301 reads it. Measure what a held but unseen
standard does before deciding.

**Two consumers, one answer.** The refusal at the solve and the glob skip in
`set_vary` answer one question, so they must read one predicate. Otherwise
the silent variant stays. `set_vary` can already decline a row
(`StageResult.blocked_by_hold`, `HOLD_BLOCKED_PLAN` for a caller's hold,
WP-1435). A λ declined by the fence needs the same kind of record. Whether
it reuses that record or gets its own is this WP's call.

**Tier.** The pin rule is physics (Bragg's law). The skip report is
bookkeeping of an action the package took (DESIGN.md § Rules, rule 1: act
and record it in a field). A new diagnostic code or record field needs its
`rietx._audit` row, and its text is reader output for the maintainer before
merge.

### Inherited

- **2026-12-30, from the issue triage (#2722, a silent wrong number): refining λ of a Kα1/Kα2 source leaves Kα2 where it started.**
  Reproduced at `4240f87aa2` (Windows, `[dev]`) with the issue's script. Simulated data, λ started 500 ppm low, the cell held: Kα1 ends
  −47.8(10.7) ppm from the truth at a GoF of 2.97, and Kα2/Kα1 is 1.002031 where the source declared 1.002484. Nothing says so.
  `ParameterTable._collect_cw_source` (`params/vector.py`) locks every line after the first. Its comment gives the
  reason, that the ratio of two lines is atomic physics, and the lock breaks that ratio as soon as line 0 moves.
  **Settled by Claude under Rule 1's first kind and the 2026-10-23 ruling that physics comes first (checked blind, agreed, a
  clear call): tie every later line's wavelength to line 0 at the ratio the source declares.** A scratch prototype, started 500 ppm low,
  at the truth and 500 ppm high, gives +1.2(1.3) ppm, a GoF of 1.00 and the ratio 1.002484 each time. Only a caller who frees λ on a source of several
  lines is reached. No shipped preset does. *Alternatives weighed:* keep the lock and say so in a field; refuse a free λ on such a source;
  derive the later wavelengths and drop their parameters; nothing. The maintainer has the brief and can overturn this.
  *For the build, after PR #1575, which edits the same code.* `set_values` on line 0 has to carry the other lines. The ratio is the declared one, and is
  never re-read after a drift. Test the joint fit. The manual describes today's lock (`docs/docs/reference/instrument.md`, "Only line 0's
  wavelength can refine") and says an X-ray λ/2 line does not follow; both change.
- **2026-12-27, from the shift's round 5 review of PR #1575 (comment of 2026-12-27): two routes past the pin rule that the PR
  leaves open.** Work for after #1575 merges.
  1. *One stage that frees CeO₂'s cell and λ and also fixes that cell* (`turn_on` and `turn_off` name the same
     cell). No cell is then free and none has moved, so λ refines against the undecided CeO₂ value. λ came out 479 ppm
     wrong at an esd of 5 ppm, with both cells named in the message. `main` leaves λ fixed there.
  2. *A λ that a named variable drives.* The rule reads the name of the free row, which is then `vars.<name>`, so λ
     refines beside a cell nobody fixed. `main` does the same.
- **2026-12-24, from the issue triage in PR #2595 (#2573, a silent wrong number): λ freed alone in a second
  `fit` is calibrated against cells the first `fit` measured with it.** Checked at `0b6208092` (Windows, `[dev]`)
  on synthetic Si + CeO₂, λ started 300 ppm low and every cell undecided. The first `fit` moves both
  cells to −299 and −300 ppm. The second frees λ alone and returns it unmoved, −300.0 ppm at an esd of
  0.5 ppm, and `WAVELENGTH_CALIBRATION` says "The shift is taken against the held cell". Two controls:
  the same second call with `plan="instrument_calibrate"` leaves λ alone and says why
  (`WAVELENGTH_HELD`), and after `set_values` puts the true cells back λ lands at −0.2 ppm.
  So only a hand-written plan is exposed. PR #1575 already refuses such a cell as a standard inside
  one `fit`, and across `run_stage` calls where the call that asks for λ also fixes the cells; what it lacks is the memory from one `fit` to the next.
  *Lean, for the session after #1575 merges:* carry that memory on the `Refinement` until the caller
  restates the cell (`set_values`, `vary=False`), and let λ stay put with #1575's record. It is the same
  rule over a longer span. A standard fitted alone, whose cell nobody refined, keeps refining λ.
  The cell's own `stderr` cannot serve as the memory: `set_values` leaves it in place (measured). A
  reopened project needs the same answer, so say where the memory is stored.

- **2026-12-23, from WP-2358.** `strategy/calibration.py` `_cells_not_fixed` reads which cells
  the caller fixed, by the 2026-12-23 ruling: a hold or `vary=False` counts, an undecided cell
  does not. Only `instrument_calibrate` asks it, and it wants every phase's cell fixed. That is an
  interim for this WP to widen: the preset never frees a cell, so a sample's open one would pull λ. A plan
  written by hand still refines λ beside an undecided cell. This WP owns that case, and the one
  where one fixed phase pins λ beside a free one. The preset follows once the table can answer.

- **2026-12-02, from the issue triage (#1581): what PR #1575 leaves, in its copy of this
  file.** The first task's support clause is not built: a held standard pins λ whether or
  not the data can see it. Mike measured it on the WP-2148 branch: with the held Si absent,
  λ's esd is about 900 times the visible case, and `FLAT_DIRECTION` and
  `HIGH_CORRELATION` fire, so the answer is flagged. `WAVELENGTH_CALIBRATION` still says
  "taken against the held cell of phase 0" there, which is false. Two questions wait on
  the maintainer: does the fence read support (WP-1301's 3σ screen) or does only the
  message change; and if it reads support, is λ held for the stage or refused. PR #1575
  keeps this WP 🔄 and its status line names #1581. Checked against the tree at
  `e63ea4931`: the pin rule is not on `main` yet, so nothing can start before #1575
  merges.

## Non-goals

- TOF DIFC freedom (T-5, fenced). Note here if the rule is written so T-5
  can share it.
- Refining a wavelength without any held cell or held λ: still a flat
  direction, still refused.

## Tasks

- [x] One predicate: is this histogram's d scale pinned (a held λ, or a held
      cell of a phase the data support)? Read by `check_wavelength_against_cell`,
      the glob skip and the joint check. (Support not read: measured and filed
      as #1581.)
- [ ] After #1575: every later line's wavelength is tied to line 0 at the declared ratio (#2722, § Inherited,
      settled 2026-12-30), in a single and a joint fit, through `set_values` too; the manual's two sentences change.
- [x] The joint fit: replace the N − 1 count by the pin rule over shared
      cells, keeping every case `test_wavelength_freedom.py` refuses today.
- [x] A λ the fence declines in a stage is recorded on `StageResult` and
      reported, never dropped silently.
- [x] `WAVELENGTH_CALIBRATION`'s text names what the shift is taken against.
- [x] Tests: the reporter's arms A, B and the one-stage variant on a seeded
      synthetic pattern; the flat arms A0 and B0 still refused; a held but
      unsupported standard. Obs/calc/diff PNGs to `tests/output/`.
- [x] `_audit` rows, `help.py` if a field is added, and the manual's
      wavelength-calibration text.
- [x] Skill: the row keyed by `WAVELENGTH_CALIBRATION` or the fence's
      refusal, if one exists, says a held standard in the mixture is enough.

## Acceptance

Arm A (one histogram, Si held, CeO₂ and λ free) lands λ within 3 esd of the
planted value in both plan shapes. The flat arms are refused. No stage drops
λ without a record.

```sh
.venv/bin/python -m pytest tests/test_wavelength_freedom.py tests/test_acceptance_wavelength.py
.venv/bin/python -m pytest tests/test_audit_table.py
.venv/bin/python -m ruff check src tests examples
```

## References

- Issue #1550 (measurements and the reproducer's design).
- NIST SRM 640 series certificates (the Si cell); WP-1134 (refinable λ).

## Handover log

### 2026-12-29 — one rule for what stays put, and no bank (PR #1575, before review round 6)

λ now refines against a fixed standard only where everything this fit refined earlier is still free.
Before, only cells were asked about, and a joint fit with a time-of-flight bank followed a list of four
bank constants that was not complete. The cost is that a plan which fixes a fitted row in λ's own
stage no longer calibrates λ, also where the row had come out right.

- *The rule.* Beside a free cell, λ refines against a cell the caller fixed only if every other cell in
  the patterns linked to it is free or fixed by the caller, and no row an earlier stage refined is
  fixed. It asks where a fixed value came from, never which rows could pass an error on, so it holds
  no list of names (`ParameterTable.wavelength_blocks`). A row refined together with a λ the standard
  decides is measured, and a later stage may fix it.
- *Why not the rank of the derivatives.* λ has full rank in every wrong case found: the esds are 5
  to 90 ppm. The error comes from what is not refined, which no derivative with respect to the free
  rows shows.
- *Measured* on synthetic Si + CeO₂, Si fixed at the truth, λ started 500 ppm off: a zero shift refined
  first and then fixed left λ 569 ppm off at an esd of 92, and a microstrain refined first and then
  fixed left one of two λ 76 ppm off at 12. Neither had a finding.
- *A time-of-flight bank.* In a joint fit with one, a fixed cell pins no λ, and only the count
  `main` has admits one: a held λ, every cell shared. A bank's α and β, free, took up the error of an undecided cell in the bank and
  put the scan's λ up to 160 ppm off, and a constant refined first and then fixed up to 548. The search
  through the bank's constants is gone. λ beside a bank against a standard is left for a later PR.
- *Where λ refines all the same* (one pattern with no cell free, or a joint fit beside a held λ),
  the new warning `WAVELENGTH_UNDECIDED` names what stayed put (`wavelength_doubts`). It says the value is
  unvouched, not wrong: over 6150 random fits it fired in 928, and λ was more than 5 esds wrong in 447 of them. A lone cell nobody fixed is
  the standard there, as settled on 2026-12-26: the `info` finding says that nobody fixed it. Beside a fixed Si
  cell, an undecided CeO₂ cell 500 ppm off gave λ 479 ppm off at an esd of 5, on `main` too.
- *Another pattern's λ counts too.* In a joint fit beside a fixed standard, a λ that stays put, that nobody
  fixed and that the fit did not measure is a second standard. With Si fixed at the truth, CeO₂ free and
  λ1 500 ppm off, λ0 came out 452 ppm off at an esd of 7. Fixed in the next stage, that λ0 put λ1
  404 ppm off, also at 7. Neither had a finding, and `main` refuses the second plan. The warning now names
  such a λ (`MultiParameterTable._undecided_wavelengths`). Only patterns that share a free row are asked
  about: two scans that share nothing but a fixed cell give the same λ to every digit whatever the
  other's is.
- *A phase seen late.* λ started 3000 ppm off on narrow lines, so a Ni phase was read as absent and its
  undecided cell kept nothing fixed. Once λ was right, Ni pulled it 23 ppm at an esd of 2. The warning now
  reads the last answer alone, and names Ni. The fence is unchanged. On 28 150 random plans no value
  moved, and 173 more fits carry the warning, 91 of them with a right λ.
- *`JointRefinement.refit`* starts from the phases the fit could not see, as `Refinement.refit` does, where the
  data, esds, mode, threshold and values are the same. Before, a fit that ran was refused at its refit.
- *Limits.* The memory across `fit` and `run_stage` calls (#2573): a zero shift refined in one `fit` and
  left there in the next gave λ 75 ppm off at an esd of 6 with no finding, where `main` leaves λ fixed. A row
  measured with λ and then fixed leaves its uncertainty out of λ's esd. A doublet's second line stays at its
  starting value while line 0 refines: both lines 500 ppm off gave λ 421 ppm off at 7 with no finding. A standard the data do not hold (#1581). λ
  behind a named variable. Doublets in a joint fit with no cell free, where `main`'s count takes locked Kα2 rows for held
  wavelengths; that λ now carries the warning. A held instrument value that is wrong biases λ, as in any calibration.

### 2026-12-28 — a joint fit asks its plan before it refuses (PR #1575, review round 5)

A joint fit whose instruments all have λ set to refine can be built again beside a cell nobody
fixed. The refusal told the caller to free that cell in λ's stage, before there was a plan to
change.

- *What changed.* The joint table asks about a cell that stays put only once a stage's free set
  settles (`MultiParameterTable.settle_cells`). `JointRefinement.fit` replays the plan through that
  question before the first stage, where a λ is set to refine, and names the stage it refuses.
- *Measured* on synthetic Si + CeO₂, two wavelengths, Si fixed and CeO₂ undecided: with CeO₂ freed
  in λ's stage both λ come back within 0.3 ppm, whether λ is set on the instruments or by
  `set_vary`. With no stage freeing CeO₂, or one that refines it before λ's stage fixes it, the fit
  is refused before its first stage.
- *As on `main`.* With sources of one line, every λ set to refine and no cell fixed on the model,
  the fit is still refused when it is built. That includes a standard fixed only through
  `Declaration(held=…)`, which is read after the table. A λ that only a plan's glob reaches is
  refused at its own stage.
- *A phase the data do not hold.* The run lets such a phase's undecided cell be, once a stage has
  read the phase as unseen. So where only an undecided cell stands in the way, the plan's stages
  before the refused one are run on a copy, and its table answers (`_table_before`). A refusal
  then costs what the run would have cost up to that stage, and a fit that runs solves those
  stages twice. Over 144 calls, λ set to refine and λ left to the plan got the same verdict and
  the same numbers. An absent
  Ni phase with its cell 1000 ppm wrong gives both λ within 0.2 ppm. A single-pattern fit with λ set
  to refine still refuses it.
- *A cell that reaches λ through another pattern* (replaced 2026-12-29: a bank keeps `main`'s refusal). Ni in a time-of-flight bank alone, undecided and
  1000 ppm wrong, gave the λ of a scan without Ni 264 ppm off at an esd of 17, with no word: the
  bank's free DIFC took up the error and passed it on through CeO₂'s shared cell. DIFA, TZERO and
  DIFB do the same. Such a cell now blocks every λ it is linked to by free cells and free scales
  (`MultiParameterTable.blocked_by`). With the constants fixed, Ni freed or Ni absent, λ refines.
- *Not covered.* The bank's own constants still take on such an error: with λ fixed, DIFC came out
  157 ppm off at an esd of 14, on `main` too.
- *Left as on `main`.* Where the lines are doublets and no cell is free, the old count takes the
  locked Kα2 rows for held wavelengths. With Si fixed and CeO₂ undecided, 500 ppm wrong, the joint
  fit then runs and gives λ 409 and 426 ppm wrong at esds of 14 and 12, on `main` too.
- *Texts.* The joint and instrument pages, `StageResult.blocked_by_hold` and the `WAVELENGTH_HELD`
  row no longer assume that no cell is fixed.
- *Next.* One stage that frees and fixes the same cell with λ (`turn_on` and `turn_off` naming it)
  refines λ against it in a single-pattern fit, 479 ppm off in the maintainer's run. A joint fit
  with every λ set to refine refuses that plan. Few plans are written so.

### 2026-12-26 — every cell beside a standard must be decided (PR #1575, review round 4)

A wavelength calibrated against a standard in a mixture is now refined only when nothing else in
the pattern can pull it. Any other phase whose cell sits at a value nobody vouched for stops the
calibration, and the fit says which phase and what to do about it. The cost is one more call for
a minor impurity whose cell was close enough.

- *The rule*, settled in review under Yue's delegation. Beside a free cell, or once a stage has
  moved the cells, λ refines only if at least one whole cell was fixed by the caller and every
  other cell in the pattern is free or was fixed by the caller too. A length or angle that
  symmetry fixes or ties counts as decided. A phase that adds nothing to the pattern (its scale
  fixed at 0, or held as unseen) does not block λ. A λ the caller set to refine raises before the
  fit starts. A joint fit keeps `main`'s refusal. One pattern with no free cell, and none that a
  stage has moved, stays as it is on `main`: λ refines, and the message names every cell.
- *Why.* A cell that stays put beside a true standard pulls λ to its own error at a small esd:
  an undecided one 1000 ppm off gave λ 920 ppm off at an esd of 20, one refined earlier and then
  fixed left a λ started 500 ppm off 478 ppm off at an esd of 4.7, and in a joint fit an undecided
  one 500 ppm off gave both λ 480 ppm off at esds of 4 to 5. `tests/test_wavelength_freedom.py`
  pins that λ is declined or refused in all three.
- *`WAVELENGTH_NOT_FREED`* is a `warning` and its row is tier 3. For each cell that blocks λ it
  says whether nobody fixed it or an earlier stage refined it, and gives the call. Where the
  standard's cell is fixed and its scale is fixed at 0, the remedy is the scale. It also fires
  where one stage refined λ and the last declined it, and `result.parameter(λ)` says that.
- *Unseen* is read at the end of each stage, from that stage's answer. So a phase the data
  cannot see still blocks λ in a plan's first stage, and in the check before the fit of a λ set
  to refine. The message gives the call there. The reading is dropped when the model is edited,
  and when the next call would read otherwise: another pattern, range or excluded region, other
  esds, another mode or support threshold. A step of the history does not keep it, so after a `checkout` such a λ stays
  fixed, and the next result says so.
- *A stage that leaves a cell put after λ was refined.* λ measured beside a standard, with every
  other cell decided, keeps the value it had, and `WAVELENGTH_NOT_FREED` names the stage that
  refined it and the stage that kept it fixed. The plan runs to its end, as it does on `main`,
  where λ is never freed. A later stage that decides the cell refines λ again. A λ refined while
  no cell was free, so against an undecided cell too, is no measurement, and the stage that then
  frees a cell raises, as on `main`. So does a stage that fixes the scale of a standard the data
  do not hold, once it has reached 0: λ beside it was on the flat direction (#1581). `main` runs
  that plan.
- *Refits the package runs on an answer.* A profile interval and a step drawn again keep that
  answer's free λ: the fit that made it already asked the fence. A leave-one-out arm asks again,
  of every cell but those of a phase the answer could not see, since the pattern it drops may
  hold the λ that let a cell stay undecided.
- *Not done.* The memory across calls (#2573). A λ that follows a named variable passes the
  fence, here and on `main`. In a joint fit with one λ held, `main`'s count still decides beside
  undecided cells.
- *Next.* After the merge, #2573: carry what a stage moved from one call to the next. Then the
  λ behind a named variable, which the fence does not see because it reads the free row's name.

- **2026-12-24 (merge with `instrument_calibrate`, #2581)**
  - *How the two rules meet.* The preset's own decision comes first and is unchanged: an undecided λ refines
    only where every phase's cell is fixed, and never in a joint fit. The fence of this WP decides for
    every other plan, and for a λ the caller set to refine.
  - *Measured* on synthetic Si + CeO₂, 441 combinations of the two cells, λ, the plan, and one pattern or two,
    on `main`, this branch and the merged tree. A plan of the caller's own gives this branch's answer in all
    210. The preset gives `main`'s answer wherever λ is undecided or fixed. With λ set to refine it now
    runs where the fence admits it: both patterns of a joint fit refine against one fixed standard, which
    `main` refuses.
  - *Texts.* `strategy/calibration.py` and the `WAVELENGTH_HELD` audit row said this WP builds the mixture case.
    They now say what it builds, and that the preset frees no cell.
  - *Open, for the maintainer.* Whether the preset should refine undecided wavelengths in a joint fit whose
    cells are all fixed. Its ground for holding them was the fence that refused every pattern's λ at once.
  - *Found, not changed.* A cell that nobody fixed and no stage frees still pulls λ, and the finding does not
    name it. With Si fixed, CeO₂ free and an undecided Ni cell 1000 ppm off, λ comes out 42 ppm high and
    `WAVELENGTH_CALIBRATION` names Si alone.
  - *A second merge the same day* (`main` at `1be2cdb5f3`) met no rule of this WP. `change_basis` now keeps an
    undecided cell undecided (#2597), so the limit below that #2574 recorded no longer holds.
- **2026-12-23 (the maintainer's rule, and the merge with the refine setting of #2464)**
  - *Ruled* on PR #1575: beside a free cell only a cell the caller fixed (`vary=False`, which
    `hold` writes) pins the scale; an undecided one (`vary=None`) does not, and λ stays where it
    is. This closes the "open" line of the entry below. With no cell free nothing changes.
  - *Decided with it.* A cell a stage of the same fit moved is never a standard, so a plan that
    refines every cell, fixes them all with `turn_off` and then frees λ now leaves λ where `main`
    refines it. `WAVELENGTH_CALIBRATION` names every cell that pins, with its value.
  - *The refusal before the fit* (#2464) asks the same fence, so λ set to refine beside a fixed
    standard is admitted by flags as it is by a plan.
  - *No free cell in a joint fit*: `main`'s count of free wavelengths still decides
    (`multi._undecided_cells_pin`), so joint fits whose cells are all undecided or fixed are
    accepted or refused as before.
  - *Not done.* What a stage moved is remembered within one `fit`. Across `run_stage` calls it
    is remembered only where the call that asks for λ is also the one that fixes the cells: cells
    refined in one call, fixed in a second and λ freed in a third leave λ as wrong as on `main`.
    Nor is it remembered from one `fit` to the next: λ freed alone in a second `fit` is calibrated against cells
    the first one measured with it, as on `main` (#2573). `change_basis` turns an undecided cell
    into a held one, also as on `main` (#2574).
- **2026-12-23 (our own review of PR #1575)** — a fresh reviewer's probes, each re-run, and what changed.
  - *Fixed, each with a test that failed before.* (1) The run's own support hold froze the cell of a phase the data cannot see, and the solve read it as a standard: λ came back on the flat direction, esd 2.7e-3 Å, where `main` refuses. A stage now asks the fence before it takes its holds. (2) A λ refined against a standard and then met by a stage that frees that standard was fixed at its refined value and reported as having "stayed fixed"; the stage is now refused by name. (3) `WAVELENGTH_NOT_FREED` fired beside `WAVELENGTH_CALIBRATION` when one stage declined λ and a later one refined it; it now speaks of the fit. (4) A phase whose scale is fixed at 0 in a pattern pinned and linked that pattern, so a sample scan beside a standard scan got a flat λ, and a bank's DIFC rule lost its premise; such a phase is now out of the pattern, as `params.multi._present` reads it. A Le Bail or Pawley phase is in it whatever its scale, since its intensities do not carry the scale; before a fit states its mode no zero scale is judged, and a Rietveld solve then refuses by name. (5) The refusal's count took in locked Kα2 rows and counted a shared λ once per pattern. (6) One λ shared by every pattern is now one scale, so a standard in one scan pins the sample in another, which `main` fitted and this branch refused; `needs_held_cell` reads the same.
  - *Texts.* The message, the help entries, the skill sentence and the audit evidence say "whole cell", and no longer call a partly held cell a flat direction.
  - *Measured again* (macOS arm64, Python 3.12, plan with the closing stage on): arm A λ z +0.50, CeO₂ a z +0.46, GoF 1.010 in both shapes; arm B z +1.36, +1.26, CeO₂ a +1.37, GoF 1.012; Si absent, λ esd 4.9e-4 Å, about 900× arm A's 5.4e-7 Å.
  - *Not done.* A joint stage that frees every cell with λ and fixes the standard's by `turn_off` is refused, as on `main`: the joint fence is asked while the frees are applied, where a single fit settles after both.
  - *Open, for the maintainers.* Any cell left at `vary=False` counts as a standard, an impurity's guess included, and so does one an earlier stage of the same fit refined and then fixed.

- **2026-12-07 (review round 1 of PR #1575)** — answers the maintainer's review at `04cacce95`. The GUI's plan panel now settles the λ fence through the same function as the run (`refine.settle_wavelength_fence`, called by `_run_stage` and `GuiSession.plan_resolve`), so a stage that frees every cell and fixes the standard's lists λ under `frees`, not `held`; one `plan_resolve` test pins it. `MultiParameterTable.wavelength_pins` takes `moving=`, and the joint `WAVELENGTH_CALIBRATION` clause reads the last stage's holds as free, as the single fit's does; a joint twin of the support-hold test pins it. The manual (`concepts/parameters.md`, `reference/instrument.md`), `EmissionLine`'s docstring and two comments state the pin rule; release notes are staged as `1575.numbers-that-move.md` and `1575.new.md`. *Skill item, corrected:* the skill row for `WAVELENGTH_NOT_FREED` reads "(info) no cell held", and no row says that a held standard in the mixture is enough; the diagnostic's suggestion says it, which is the cheapest place under WP-1338. The 2026-11-16 note that "the skill row now says 'a standard the data see'" no longer holds, and `WAVELENGTH_CALIBRATION`'s row still says a joint fit is pinned only by a held wavelength; the skill page is over its byte budget and is open on the PR. *Not done:* `Source.dispersion` is left at its default in the new fit tests (a follow-up).

- **2026-11-16** — A wavelength now refines against a standard held in a mixture. Si held at its certificate value beside CeO₂ with a free cell calibrates λ in one pattern or across several, in either plan shape. In the stage that froze the old silent variant (CeO₂ a 496 ppm low, z −109, `converged`), λ now lands 0.53 esd from the planted value. A stage that asks for λ with no phase's cell held still declines it, and now says so in a record and a diagnostic. Not done: the rule does not read whether the data can see the standard. Measured, an absent standard leaves λ on the flat direction with `FLAT_DIRECTION` firing. That is filed as #1581, with questions for the maintainer. PR #1575.
  - *Done.* `params.vector.wavelength_pins` is the one rule, connectivity over free cells: a histogram's d scale is pinned when its linked set contains a held wavelength or a phase whose **whole** cell is held. It is read by the single-histogram refusal (`ParameterTable.wavelength_pin`, `check_wavelength_against_cell`), the `set_vary` glob skip, the joint rebuild check (`MultiParameterTable.wavelength_pins`, which replaces the N − 1 count) and `ParameterRow.needs_held_cell` on both tables. `_cell_is_free` is gone. A declined λ rides on `StageResult.blocked_by_hold`, beside the caller's holds, as the floating-origin hold already does, so the schema is unchanged. The new info code `WAVELENGTH_NOT_FREED` reports it, and `HOLD_BLOCKED_PLAN` skips it (`refine._fence_declined`). `WAVELENGTH_CALIBRATION`'s clause is worded from the fence's pin (`_wavelength_pinned_by`), so it names the held phase or histogram. Also updated: the `_audit` rows (tier 1), help.py, the manual (instrument and joint references, the theory page, the parameter-table rows) and the skill's diagnostics rows.
  - *Decisions taken here, for the maintainer to overrule.* (1) A partly held cell does not pin, though physics would allow it: the manual's own example refuses λ beside a hexagonal phase with only `a` freed, and no case asks for it. (2) Support is not read (#1581). (3) The record reuses `blocked_by_hold` rather than adding a field. The generality review notes that this field's `_audit` row (`tier="caller"`, "opt-in") no longer describes all three of its writers.
  - *Measured* (seeded synthetic Si+CeO₂, λ +500 ppm, `[dev]` arm64 macOS): arm A, own stage and one stage, λ z +0.53, CeO₂ a z +0.49, GoF 1.010. Arm B, Cu + Mo patterns with both λ free: z +1.36 and +1.26, GoF 1.012. A plan freeing `phases.*.cell.*` with λ: λ declined and recorded, CeO₂ a −499.8 ppm, which is expected with λ held at its declared value. Si absent (scale 0): λ esd 4.9e-4 Å, about 900× arm A's, with `FLAT_DIRECTION`. Every one of the 8 new tests in the first test commit fails on `origin/main` for the reported reason.
  - *Suites* (Linux x86-64 workstation, `[dev]`-equivalent venv, tree `c3d942311` on main `bc77a934e`): fast `-m "not slow"` 14863 passed, 280 skipped, 32 xfailed, 0 failed. `-m ""` on `tests/test_acceptance_wavelength.py` and `tests/test_acceptance_si640c.py`: 27 passed. The first fast run (`b6cd1fe09`) found 3 failures of this branch: a missing `DIAGNOSTIC_SCOPES` row, the help-key fixture and the joint guide's quote. All are fixed in c3d942311. `tests.reader_output`: exit 0.
  - *Review.* A read-only reviewer (in place of `/code-review`, which edits the main checkout here) found four issues, all fixed in b6cd1fe09 with tests. A derived cell (parent cell, formula) read as held. A `vars.X` freed in the same `set_vary` call as λ was not yet free when λ was tested. The previous stage's hold and this stage's `turn_off` were not seen by the skip, so the stage now settles the fence after both. A per-histogram held cell lost to a held wavelength in the clause. Declined nits: a shared λ is not modelled as a link between histograms, and TOF has no λ rows. Both over-refuse, as the old code did.
  - *Generality* (general-purpose stand-in following `.claude/agents/generality-review.md`): `WAVELENGTH_NOT_FREED` and its suggestion hold at tier 1. The connectivity rule holds; the whole-cell sub-choice is weak. Answer: decision (1) above. Not reading support is weak, because the calibration clause still names an unseen standard. Answer: filed as #1581; the skill row now says "a standard the data see". Reusing `blocked_by_hold` fails on that field's `caller` row. Answer: left for the maintainer's ruling, see the PR body.
  - *Next:* the maintainer rules on decisions (1)-(3) and on #1581. The status becomes ✅ when #1575 merges.

- **2026-11-15** — created, from the 2026-11-15 issue triage (issue #1550).
  Checked against the tree at `98d7ba8e3`: the refusal and the silent glob
  skip both reproduce at table level; the fit-level numbers are the
  reporter's and were not rerun. No open WP owns the wavelength fence:
  WP-1134, which built it, is closed, and the open wavelength WPs (2070,
  2056) concern neutron lines and low-angle asymmetry. Next: the predicate,
  then the record of a declined λ.
