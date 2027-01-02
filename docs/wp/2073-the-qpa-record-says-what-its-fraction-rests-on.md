# WP-2073 — The QPA record says what its fraction rests on, and QPA at given values has a route

Milestone: unscheduled · Status: 🔄 2027-01-02 — every task is done, and #1653's three points are on `main`; a fraction set by definition has no esd (#1600 item 5, 2027-01-02); open: a file for the covariance matrix and what a series table says beside a fraction (both Yue's), and #1600's items 1 and 2 and the reader's half of item 3 (Yue's)
Track: Render what the fit already knows
Depends on: — (2060 soft: a one-sided limit for a sub-3σ phase is its profile interval)
Priority: P2 2026-12-24 — was P3: an absent phase over nearly the cell of a real one, with its scale held, takes 26 to 29 wt% with no finding (`### Inherited`, 2026-12-24); the row and the table's caveat now name the held scale

## Goal

A weight fraction read from `result.qpa`, `write_qpa_table` or `qpa_trajectory` carries the
support the fit measured for its phase and the paths it rests on that were held or ended at a
bound. QPA at a caller's parameter values has one documented route, with esds where the caller
supplies a scale covariance.

## Context

**Source.** Issue #1213 (2026-10-29, mustachefeeling), three questions about QPA for weak and
near-absent phases. The width side of the same cases is #1212 (folded into WP-2004).
Everything is rietx simulating its own data, one synthetic family (LaB6 plus one cubic minor
phase, lab Cu Kα). The issue carries a self-contained 15 s script.

**Reproduced at d87c8cc91** (`[dev]`, macOS arm64), the issue's script, to its printed digits:

| case | W (esd), truth | codes on the phase | `profile_fraction` |
|---|---|---|---|
| unseen (CaF2 absent, seeded broad, a hump) | 7.27 ± 3.12 wt %, truth 0 | `PHASE_UNCONSTRAINED`, `BACKGROUND_ABSORPTION`, `STRAIN_UNUSUALLY_LARGE` | 97.65-97.88 %, excess 14.81, fit not admissible |
| absorbed (absent perovskite takes a broad LaB6 foot) | 17.74 ± 2.19, truth 0 | `BACKGROUND_ABSORPTION`, `BOUND_HIT` | 16.42-18.92 %, excess 0.31, admissible |
| real nano (CaF2 9.45 wt %, 3 nm) | 9.92 ± 0.46 | `BACKGROUND_ABSORPTION`, `FLOOR_HIT`, `SIZE_UNUSUALLY_SMALL` | admissible |
| real weak (CaF2 2.05 wt %) | 1.96 ± 0.36 | `FLOOR_HIT` | admissible |

The unseen case's QPA table row is `CaF2,0.072668612,0.031224557,...` with no `#` caveat.

**What the tree carries today.**
- `PhaseQuantity` (`schemas/results.py:420`): `weight_fraction`, its esd, scale, Z, M, ZMV,
  Brindley fields. No support, held or at-bound field.
- `unmeasured_phases` / `unmeasured_held` on the QPA record are set only for a phase with no
  line in range or a held scale (WP-1958), never for a free scale under 3σ.
- `write_qpa_table` (`io/exporters.py:302`) takes only the `QuantitativePhaseAnalysis`, so its
  caveats can name only unmeasured phases and microabsorption.
- `SeriesResult.qpa_trajectory` (`schemas/sequential.py:883`) skips only
  `weight_fraction is None`, so every `PHASE_UNCONSTRAINED` pattern plots as an ordinary point.
- `STRAIN_UNUSUALLY_LARGE`'s message (`refine.py` ~10377) reads "refined {term} to" for every
  value it flags, including one the hold kept at the caller's seed (the unseen case's
  `lor_strain` 10). That is WP-1076's "a message that names its discriminator makes the same
  claim".

**The single-fit absorbed case has no rule.** The issue measured six candidate rules on twelve
arms (its tables). Every one that fires on an absent phase broadened into an unmodelled feature
either also fires on a real 3 nm phase or misses it. A rival model (a broad copy of the phase
whose lines coincide) separates them: 9/9 negatives collapse to ≤ 0.05 wt %, 0/15 positive fits
move. That is Rule 1's third kind: the package reports and stops. So that half is documentation.

**QPA at given values.** After `set_values`, `result_` is `None`. The working public route is
`fit(data, plan=RefinementPlan(stages=[Stage("evaluate", [])]))`: 0 free, W bit-identical to the
fit's (0.019621971029780586), esd `None`. Two traps reproduced: `run_stage` with an empty stage
on an already-fitted object refits the previous free set (15 free; the scale asked for, 1.16e-5,
went back to 5.8e-6); and `Refinement` deep-copies its inputs, so the caller's own `Structure`
still holds the seed. `optimize.qpa.compute_qpa(..., scale_cov=...)` takes a caller's scale
covariance and is undocumented and not exported.

**Tiers.** The support significance is the hold's own measurement (`phase_support_sigma`,
already audited); held and at-bound paths are facts the stage records. A record field and a
caveat decide nothing for the caller, so no new action and no Rule 1 kind beyond reporting.
The 1b docs recipe rests on one synthetic family and says so.

**Decisions for the maintainer** (the brief's triggers):
- New fields on `PhaseQuantity` are a stored-format change (`SCHEMA_VERSION`).
- `Refinement.qpa(*, scale_cov=None)` or `rx.compute_qpa` names a top-level API.
- The issue's open questions: whether the fields belong on the record or the table writer
  takes the diagnostics (the issue leans to the record); whether `qpa_trajectory` marks or
  skips a `PHASE_UNCONSTRAINED` point; whether `QPA_FRACTION_RANGE`'s suggestion names the
  unmodelled-background reading before "quote the range" when `fit_admissible` is false.
- Issue #1653's question (2026-11-21 triage, § Inherited): whether
  `weight_fraction_covariance` belongs in the flat QPA table, or in a file of its own. The table keeps its
  columns, and its `#` line names the field. A file of its own is still to be ruled (2026-12-31 entry).
- Whether a series table says what each fraction rests on, and how (2026-12-31 entry).

### Inherited

- **2026-12-26, from hunt 13: the default plan gives every phase of a mixture one width, the fractions move
  by up to 4 wt%, and no output says so.** `mccusker_default` frees the instrument's widths and no
  phase's. On weighed calcite, gypsum and quartz with anhydrite (Zenodo 1291900, CC-BY 4.0; León-Reina
  *et al.* 2016, J. Appl. Cryst. 49, 722, Table 3; Cu Kα1), with both textures refined in each column:

  | mixture | gypsum weighed | one width | `lor_size` and `lor_strain` of the three main phases free | authors |
  |---|---|---|---|---|
  | 0.25 % anhydrite | 31.7 | 28.5 | 31.9 | 31.6 |
  | 0.50 % | 31.6 | 26.9 | 30.9 | 30.7 |
  | 1.0 % | 31.5 | 27.1 ± 0.5 | 30.8 | 30.7 |
  | 4.0 % | 30.5 | 27.8 | 31.0 | 30.5 |
  | 0 % | 31.7 | 34.3 | 35.4 | 34.5 |

  At 1.0 % the error is 9 of the reported esd. Rwp falls from 0.131 to 0.106, the report abstains with no
  action, and `diagnostics under qpa` holds no warning. Of four mixtures its authors fitted in GSAS-II (Zenodo
  24091690, CC-BY 4.0), two say it with no change in the fit to see. NiO reads 18.6 wt% with one width and 16.3 with its
  own, where GSAS-II has 16.4(5), for Rwp 0.0742 and 0.0738. In the second NiO goes 22.6 → 19.4 (19.7(8)) and
  CuO 12.1 → 14.9 (14.6(13)).

  *Options.* (a) For a structure of several phases with no calibrated instrument, the plan's last profile
  stage frees one Lorentzian size per phase that the data see. That changes a default, so it is Yue's.
  (b) `report()` states each phase's own width misfit, as a field with no verdict. (c) One sentence in the
  skill's QPA row. *Lean:* (a), after a survey of what the programs' QPA guides free, which was not made.

- **2026-12-24 (PR #2638), from [2062](2062-pawley-is-the-structure-free-default.md) (PR #2606): a
  fraction whose scale the user held says nothing of it, and an absent phase can keep one with no
  warning of its own.** Reproduced on `main` at `ed1a60830` (win32, `[dev]`); nothing is built. It joins
  the entry below, whose parts (i) and (ii) it does not repeat.

  *What happens.* On the 11-BM NAC pattern (2 to 24°), NAC is fitted by Pawley and CaF2 by Rietveld. The
  user adds LaB6, which is not in the specimen, holds its scale at CaF2's value, and runs
  `mccusker_default` with a last stage freeing `phases.*.lor_size`. The fit ends `converged` at Rwp 8.16 %,
  against 8.04 % where LaB6's scale is refined and goes to zero. LaB6 reads 20.07 ± 0.73 wt%. That esd
  is CaF2's scale error alone, since a held scale adds none. LaB6's width ends at 7e4°, so it is a flat
  line under the pattern and the plot looks right. `support_sigma` is 9.3e9 and `conditional_on` is
  `[]`. No `PHASE_UNCONSTRAINED` fires. Of the six findings, `CELL_RUNAWAY` names LaB6's cell,
  `INSTRUMENT_WIDTH_HELD` lists its width among three, and `HOLD_BLOCKED_PLAN` (info) says that the scale stayed fixed.
  None mentions the fraction. The report prints no suggestion, and the CSV has no `#` caveat on LaB6. One
  stored number shows it: `FitReport.identifiability.exchanges` gives the held LaB6 scale an `r2` of 1.0, so
  the refined columns reproduce it entirely. The report's text does not print that row.

  *Why the hold misses it.* At this width the scale's column and the width's are the same column (cosine
  −1 to machine precision). `_answer_significance` reads an unrefined scale at the value one step would
  give it, which is 4.6e7 here against a stored 1.2e-5. The covariance drops the flat direction and gives it zero variance,
  so the esd comes back tiny and the phase reads as seen. A refined scale's reading is capped by the screen for this reason,
  and an unrefined one's has no cap. With the width left out, the step takes the scale below zero, so LaB6 would read 0σ.
  Reading a scale column as 0σ where its phase's other columns span it (`COLUMN_SEPARATION_FLOOR`, already
  in the tree) was tried by a patch outside the repository: `support_sigma` 0 and `PHASE_UNCONSTRAINED` on LaB6,
  with the width, the Rwp and the 20 wt% unchanged.

  *How often.* PR #2606's runs met it in 1 of 4 real fits with a Pawley host and a held scale, in 1 of 16 real fits in all, and in
  none of 72 simulated ones with a Pawley host and the scale held at a real amount (with a Rietveld host,
  2 of 72 lost the width and were not named; the finding that fired named the host). A new sweep held LaB6 or Al2O3
  at 0.03 to 3 times CaF2's scale on NAC, 14 fits with a Pawley host and 14 with a Rietveld one. Two were not
  named, both with the Pawley host: this one, and Al2O3 at 3 times (89σ, 81 wt%, GoF 31, visibly wrong; its cause was not looked
  into). LaB6 at 0.1, 0.3 and 0.5 times lost its width the same way, read 0σ and was named. So the
  reading of a dropped direction can fall either way.

  *The wider half needs no absent phase.* `conditional_on` leaves the phase's own scale out because "a held
  scale leaves no fraction". That is true of a scale the package holds, and false of one the user holds.
  `reference/qpa.md` says an empty list means that nothing was held. On simulated LaB6 + Si (both there, both by Rietveld),
  Si reads 88.1 ± 0.1 wt% with its scale refined. With its scale held at half the true value it reads
  78.8 ± 0.6 wt%, `support_sigma` 273, `conditional_on` `[]`, and `HOLD_BLOCKED_PLAN` is the only one of the phase, hold and QPA findings to fire.
  `vary=False` gives the same row as `hold()`.

  *What the rules ask.* Rule 4: an unmeasured value is never a default that reads as an answer. `[]` and
  9.3e9σ both do. Rule 1: whether a held scale is right is the user's knowledge, so the package states
  the fact and stops. Yue's "1A" (2026-12-24, WP-2062) settled when a phase is held beside a Pawley phase, with this
  runaway named among its costs. No option below touches that.

  *Options.*
  1. **Say it on the row, and read a dropped direction as 0σ.** `conditional_on` lists `phases.N.scale`
     wherever the answer did not refine it, and the CSV caveat and `qpa_trajectory` follow. The support
     reading gains the test above. The two parts are independent, and the first comes first since it covers
     every held scale. No fraction moves. The first changes the row of every fit with a held scale; the second
     can add a `PHASE_UNCONSTRAINED`. To check when building: a scale tied to a refined one is measured and must
     not be listed.
  2. **Withhold the fraction of a phase whose scale was not refined**, as a phase with no line in range has. It
     stops the wrong number, and takes the fraction from a user who holds a scale they know. It changes
     released output, so it goes to Yue.
  3. **Leave it.** The user held the scale, and `HOLD_BLOCKED_PLAN` says so on the result. A reader of
     `result.qpa` or the CSV alone cannot tell.

  *The runner's pick is 1.* It states a fact this WP's Goal already promises and withholds nothing. What other
  programs print for a fraction from a fixed scale was not checked. The priority stays P2: the path is the same.

  ***Built 2026-12-24 (this WP): option 1's first part.*** Settled by Claude under Rule 4 and the manual's own
  definition of the empty list. The alternatives were 2 (withhold, Yue's to rule) and 3 (leave it). **The second
  part is left out, on the numbers in that day's handover entry, § Part 2.** Still open here: the support reading
  of a scale column that its phase's width reproduces.

- **2026-12-24, from [2062](2062-pawley-is-the-structure-free-default.md) (PR #2606): an absent phase whose
  scale no stage refines can take a large weight fraction, in plain Rietveld fits.** Two parts, neither fixed there.
  (i) A phase read as unseen keeps the fraction its handed-in scale implies (`refine._unmeasured_phases` withholds
  only a held scale or a phase with no line). `PHASE_UNCONSTRAINED` stands beside it. Withholding it changes
  released output, so it needs its own decision.
  (ii) The reading itself can be wrong. `refine._answer_significance` steps an unrefined scale with the other
  phases' scales held. A phase on nearly the same cell has by then given up the intensity the stored scale
  took, so the step barely moves. Measured on main (`c8badf043`; `mccusker_default`, simulated, four seeds a row): a CsCl-type phase
  (La/I, La/Pd, La/Ag) that is not in the pattern, over its body-centred parent, with its scale held by the
  user. Stored at 0.3 of a real amount it reads 55 to 64σ, takes 26 to 29 wt%, and nothing warns, Rwp/Rexp 1.02. At
  0.1 it reads 18 to 21σ and takes 9 to 10 wt%. At 0.02 it reads 3.6 to 4.3σ, or 1.0 to 3.0σ and held with its cell 0.2 % off.
  With both scales refined it goes to zero and is named (La/Ag, two seeds). The same reading shipped in 1.14.0 (WP-2320).
  Letting a Pawley phase's intensities move fixed the Pawley case; here that could hold a phase that is
  there, since either of two such phases can call the other's intensity its own (`_significance_columns`).
  *(ii) is closed 2026-12-25: measured, and no form of the reading separates absent from present. See that day's
  entry. (i) is closed the same day (2nd entry): the fraction stays, and the row names the scale.*

- **2026-11-16, from [1340](1340-qpa-on-a-molar-basis.md).** *(Built 2026-12-25.)* `PhaseQuantity` now
  carries `mole_fraction` (per unit cell), `mole_fraction_formula_unit` (per
  formula unit, `None` on every row unless every measured phase's Z is
  established), their esds and `z_source`, and
  `QuantitativePhaseAnalysis.formula_unit_withheld` says why the second column
  is absent. `write_qpa_table` (`io/exporters.py`, `QPA_COLUMNS`) and
  `qpa_trajectory` carry none of them. Since this WP already reopens both
  surfaces, add the mole-fraction columns there too, with a `#` line quoting
  `formula_unit_withheld` when it is set, so a table never shows a
  per-formula-unit column on two bases.
- **2026-12-02, from [2321](2321-a-structure-free-phase-beside-a-structural-one.md)
  (PONKCS): a fraction can rest on a calibrated constant.** *(Built 2026-12-25, the audit-row note included.)* A phase holding extracted
  intensities takes its Z·M·V as a cell mass calibrated on another mixture times its
  refined volume. `PhaseQuantity.cell_mass_calibration` names that calibration, and
  the phase's `z` and `molar_mass` are `None`. The constant's own esd is not in the
  fraction's esd; its share is `PhaseQuantity.weight_fraction_calibration_stderr`
  (WP-2321, #1969). The table, the trajectory and `write_qpa_table` should carry the
  calibration and that share beside the fraction, since the fraction holds only for
  specimens like the calibration mixture. One more from WP-2321's generality review:
  the `MICROABSORPTION_SKIPPED` audit row's evidence names two causes where a
  calibrated phase is now a third.

- **2026-11-21, issue triage (#1653 items 1 and 2): two more fields the table and the
  trajectory do not carry.** *(`element_counts` and the caveat line built 2026-12-25; the matrix's own place is Yue's.)* *Unblocked 2026-12-23: PR #1642 merged, so both fields are on `main`,
  and neither writer reads them yet. Item 3 is done too: that PR refuses a list member that carries
  its own `restraints`. As filed:* WP-1942 (PR #1642, open on 2026-11-21) adds
  `PhaseQuantity.element_counts` and `QuantitativePhaseAnalysis.weight_fraction_covariance`.
  Neither reaches `write_qpa_table` (`io/exporters.py:302`) or `SeriesResult.qpa_trajectory`
  (`schemas/sequential.py:1104`), the two writers this WP already extends. Checked at
  `c1033a0e8`: neither field exists on `main` yet (`element_counts` sits on `optimize.qpa.ZMV`
  only), so this half waits for #1642. A reader of the exported table sees independent esds
  with no sign that the fractions are correlated. The reporter's question is now the last
  bullet of "Decisions for the maintainer" above, since the table's columns are reader output.
  It asks whether a matrix belongs in the flat table at all. The precedent is WP-1990's export task, which writes the correlation
  matrix as its own labelled table and CSV. That suggests a separate file, or the JSON dump
  only, with a `#` caveat line in the flat table naming the correlation.
  Item 3 of #1653 is not this WP's. `_as_structure` (`src/rietx/gui/session.py`) joins a list
  of structure forms into `Structure(phases=phases)` and would drop a member's
  structure-level `restraints`. That field arrives with #1642, so the join is that PR's to
  refuse or carry. If #1642 merges without it, the next issue triage files it.

- **2026-12-01, from the issue triage (#1600, WP-1340's follow-ups): five QPA pieces the
  molar basis left.** WP-1340 (PR #1598, mustachefeeling, open) adds mole fractions per unit
  cell and per formula unit, `z_source`, `QPA_FORMULA_UNIT_WITHHELD` and a declared
  `Phase.formula_units`; this WP's export half took its table columns. Left, each needing
  a call before code: (1) a volume fraction, V_p ∝ S_p·V_p², with the caveat that it is the
  crystalline solid at X-ray density, porosity and amorphous content not modelled; (2) a
  molar range on `FractionProfile` (`schemas/fraction.py`), converted per grid point from
  each refit's own QPA row and never from the range afterwards, since W is nonlinear in
  every scale; (3) the CIF writer (`io/cif/blocks.py`, `_cell_formula_units_Z` near line 560)
  writes Z, `_chemical_formula_sum` and the formula weight from the composition, so a
  declared `formula_units = 4` on La0.6Sr0.4FeO3 gives z = 4 in `result.qpa` and Z = 1 in
  the CIF, and the reader does not read `_cell_formula_units_Z` back; (4) a declared Z that
  does not divide the resolved composition passes silently; (5) a definitional fraction's
  esd reads `None` beside an unmeasured phase and 0.0 for a lone phase with a scale
  covariance, older than WP-1340 (`weight_fraction_stderr`) and copied by the new esds.
  Checked against the tree at `adc4fcd79`: `Phase.formula_units` is not on main (it is
  #1598's); the writer derives Z from the composition; `FractionProfile` carries weight
  fractions only. Items 3 and 4 are reader and writer output, settled per change; item 5
  is one convention for all three esds, and the CLAUDE.md rule that an unmeasurable
  quantity is absent rather than zero bears on it. *Item 5 done 2027-01-02.*

## Non-goals

- Abstaining (`None`) on a `PHASE_UNCONSTRAINED` phase. Measured to drop 9/12 real sub-3σ fits.
- A one-sided upper limit for a sub-3σ phase: WP-2060 (profile intervals, #1075).
- A single-fit rule for the absorbed case. The series route is WP-2004's width-growth field.
- Changing `run_stage`'s continue-the-free-set semantics.
- A molar basis: WP-1340.

## Tasks

- [x] `PhaseQuantity.support_sigma` for every phase (the hold's significance, written whether
      or not it fired) and `PhaseQuantity.conditional_on` (the phase's paths held at a handed-in
      value or ending at a bound, at the answer). Name the writer of each default at review;
      `None` where unmeasured.
- [x] `write_qpa_table` adds a `#` caveat per such phase; `qpa_trajectory` carries the flag per
      point (mark or skip, as ruled).
- [x] `STRAIN_UNUSUALLY_LARGE` and `SIZE_UNUSUALLY_SMALL` say "held at" when the hold kept the
      value.
- [x] Docs: `docs/docs/reference/qpa.md` § One basin gains the absorbed case (a profile that
      confirms the esd does not establish the phase exists; the rival-model refit, measured on
      one synthetic family) and a "Fractions at given values" section (the empty-stage route,
      why its esds are `None`, the `run_stage` trap, the values on `ref.structure`).
- [x] The QPA-at-values API as ruled, documented in the manual partition.
- [x] Tests (the issue's four cases as fixtures) + obs/calc/diff PNGs to `tests/output/`.
- [x] `refine._build_result`'s fallback for `conditional_on`, the recorded `BOUND_HIT` paths
      where no guard ran, is reached by no caller in the package (2026-12-23 entry). Remove it,
      or have `replay` use it. *(2026-12-25: `replay` uses it since WP-1990's `7f2876647a`, for a step
      drawn with its esds. No test failed without it, so one was added; the code stays.)*
- [x] `conditional_on` names the phase's own scale where the answer did not refine it, and the
      table and trajectory follow (2026-12-24).
- [x] The support reading of a scale column that its phase's cell and width columns reproduce
      (2026-12-24 (2nd) entry, § Part 2; the form over all the phase's columns is refuted). *(2026-12-25 (2nd):
      documented, not built. The number finds no case that the fields in the tree miss.)*
- [x] `profile_fraction` refuses a phase whose scale the last fit did not refine (2026-12-25 (2nd)).
- [x] The table and the trajectory carry the mole fractions, the calibration with its share of the esd and the
      element counts, and a `#` line says that the fractions are correlated (2026-12-25, #1653).
- [x] A width per phase in a mixture (`### Inherited`, 2026-12-26): the guide gives the route, the skill's
      quantification row points to it, and the presets stay (2026-12-27 entry).
- [x] An absent phase on nearly the cell of a real one, its scale held (`### Inherited`, 2026-12-24, (ii)): no safe
      form of the reading, on 486 fits (2026-12-25).
- [x] Skill: the `QPA_FRACTION_RANGE` row is unchanged (`diagnostics.md` is at its size budget; the unmodelled-background reading rides the code's `suggestion=` and its `help.py` entry); the `PHASE_UNCONSTRAINED` row (`abstention.md`) gets the QPA-row pointer.

## Acceptance

On the issue's unseen case the QPA row carries `support_sigma` < 3 and `conditional_on`
naming `phases.1.lor_strain`, and the table carries a caveat line; on the real-weak case no
caveat. A QPA at given values with a supplied scale covariance reproduces the fit's own esd
(0.3649 % in the issue).

```sh
.venv/bin/python -m pytest tests/test_qpa.py -n auto --dist loadgroup
.venv/bin/python -m ruff check src tests examples
```

## References

- Issue #1213 and its script; #1212 (the series side); #203 (`profile_fraction`, WP-1320);
  #954 (WP-1958, unmeasured phases); #1075 (WP-2060).
- TOPAS `Remove_Phase` (v6 Technical Reference § 10.15): opt-in, acts on the user's own
  numbers. Not re-read in triage.

## Handover log

- **2027-01-02** — A weight fraction that the model sets by definition now has no esd. The only phase of a model read
  100 % ± 0, and two phases with tied scales read the tie's fractions with an esd near 1e-19. On a contributor's made
  mixture such a fraction was 8 wt% from the truth. Item 5 of #1600 is done. By a ghostshift runner, branch
  `fraction-esd-by-definition`.

  *What changed.* `weight_fractions` asks of each fraction what `model/geometry.py` asks of an angle fixed by symmetry:
  is J·Cov·Jᵀ within `VARIANCE_CANCELLATION_FLOOR` (1e-12) of its own absolute terms. Where it is, the esd is `None`,
  and so are that phase's row and column of `weight_fraction_covariance`. `mole_fractions` inherits it.
  `SeriesResult.qpa_trajectory`, the two CSV writers, the printed summary and the browser page already read `None` as
  absent.

  | case | fraction | esd on `main` | esd now |
  |---|---|---|---|
  | both scales free, truth 50.26 % | 50.62 % | 0.22 % | 0.22 % |
  | tied at 1.4, the true ratio | 50.26 % | 0.0 | `None` |
  | tied at 1.0 | 58.59 % | 6.2e-19 | `None` |
  | one phase | 100 % | 0.0 | `None` |
  | three phases, two tied | measured | a number | the same number |

  The made mixture is the contributor's, and their 15 tied fits gave esds from 0 to 3e-11.

  *Measured: the number borrowed.* Over 200 000 random mixtures of 2 to 6 phases, the relative variance was at most
  2.3e-16 with every scale tied and at least 1.1e-4 with the scales free and correlated at random. Two scales correlated
  at 1 − 1e-9 give 5e-10 and keep their esds. An esd the floor drops is under 5e-7 of the largest relative scale esd
  (the generality judge's algebra, checked by hand), so no number is new. The audit row names its second reader.

  *Measured: nothing else moved.* The round robin, the LaB6 and cBN mixtures, `test_qpa.py` and `test_ponkcs.py` ran on
  `main` and on the branch with every QPA record written out. 333 rows are equal to the bit and four lost an esd. Those
  four are two tied fits, which had 0.0 or 9e-13.

  *Siblings found.* (1) `weight_fraction_calibration_stderr` was 0.0 for a lone calibrated phase and for a phase at zero
  scale, and is `None`. A tied mixture keeps it, since the constant still moves its fractions. (2) A history step that
  lost some other esd said of a lone phase that its esd "is not known". It asks now whether the scales' covariance was
  lost. `Refinement.qpa(scale_cov=...)` said that its absent esds came from the matrix supplied, which `/code-review`
  found. (3) `FractionProfile.excess` divides by the esd, so a tied fit's 6e-19 gave an enormous excess. It is now `None`.

  *Settled by Claude under CLAUDE.md § Invariants ("a quadratic form cancelling to zero" is absent, never zero) and
  Design Rule 4, blind-checked, all clear calls.* `None` and no diagnostic (alternative: 0.0 exactly, or a
  `conditional_on` entry, which this file says a tied scale must not get). Geometry's test (alternative: reading the
  ties, which is wrong for a tie with an offset). The matrix agrees with the esds (alternative: keep its zeros). The
  status line above said item 5 was Yue's. The check found no written trigger that sends it there.

- **2026-12-31** — The issue on fraction fields that did not travel (#1653) is answered on `main` already: the exported
  fraction table, the series curve and the project dialog each do what it asked. One place it did not name still
  drops them. A series saved as a table gives each fraction and its esd, and nothing on what the fraction rests on.
  Nothing was built, because each way to add it is a choice about a public file. By a ghostshift runner, branch
  `wp2073-qpa-fields-travel`.

  *#1653 against `main` at `a636a8bb04`.* A series of two patterns made by hand, the second with its scale held and a third phase
  not measured, was put through each route.

  | point | now |
  |---|---|
  | 1, the exported table | has `element_counts`. Its `#` lines name the held scale, the unmeasured phase and the correlation |
  | 1, the covariance | in the result and its JSON. The `#` line names the field. No table holds the matrix |
  | 2, `qpa_trajectory` | has `element_counts`, `conditional_on`, `support_sigma` and `unmeasured` for each point, and no covariance |
  | 3, the list of structures in the GUI | a member with its own `restraints` is refused by name. Those and the phases are all a `Structure` holds |

  The 13 tests of these routes pass (Windows 11, Python 3.12, `[dev]`).

  *Still dropped.* `SeriesResult.to_table(paths=["qpa.CaF2"])` and `write_csv` give the columns `qpa.CaF2` and `qpa.CaF2_esd`.
  The table the GUI's Results step saves holds the same columns. A point with a held scale reads like a measured one there, and so does a
  point on another set of phases. A printed `QPATrajectory` names the unmeasured phase, and names a held path only where
  `PHASE_UNCONSTRAINED` fired.

  *For Yue*, each with the runner's pick:
  - *The series table.* (a) One more column beside each fraction asked for, `qpa.<phase>_conditional_on`. (b) `#` lines above the
    header, as the fraction table has. (c) Leave it: the trajectory and the JSON say it. The pick is (a). It follows the `_esd` column
    and uses the record's own name. (b) breaks a reader that takes the first line as the header. (a) moves the columns to its right.
  - *A file for the covariance matrix.* `write_correlation_table` is the shape to copy, and the function's name would be new. The pick
    is not to build one until someone needs it, since the JSON holds the matrix. #1653 can then close.

  *Left in this WP:* those two; #1600's volume fraction, molar range on `FractionProfile`, one convention for the esd of a fraction that is
  1 by definition, and whether the CIF reader fills `Phase.formula_units`. #1213's tasks are all ticked. Neither issue was started here.

- **2026-12-27** — With one peak width for a whole mixture, a phase with small crystallites reads low and
  nothing says so. We asked whether the standard plans should give each phase a width of its own. They
  should not: where the background misses a broad hump, a phase that is not there then reads up to 73 wt%.
  The guide now gives the route instead. By a ghostshift runner, branch `phase-widths-1227`.

  *Is it the plan or the choice of plan?* Both. Of the ten presets, only `sample_refine` and
  `series_sample_refine` free a phase's widths, and both need a calibrated instrument. A caller can do it
  in two calls (`use_preset`, then `set_vary`), and no text said so. Our own round-robin test writes its own
  plan, which frees widths per phase.

  *Practice.* `docs/practice.md` § A width per phase in a mixture. Every program read keeps the width with
  the phase. The guides free one for each main phase. For a minor phase they hold it, limit it or free as
  little as possible.

  *Measured: the gain.* Root-mean-square error in wt% of the phases at 5 wt% or more, and in brackets of
  those below. All of it is development data. Neither weighed set states a weighing uncertainty.

  | mixtures | one width | a size per phase | size and strain per phase |
  |---|---|---|---|
  | calcite, gypsum, quartz + traces, 5 weighed | 2.67 (0.20) | 1.89 (0.43) | 1.41 (0.44) |
  | calcite, zincite, quartz, 6 weighed | 3.07 | 2.74 | 2.69 |
  | round robin sample 1, 8 weighed | 0.63 (0.12) | 0.75 (0.11) | 0.76 (0.12) |
  | round robin sample 2, weighed | 0.43 | 0.37 | 0.55 |
  | NiTiO3 mixtures, 3, against GSAS-II | 2.18 (0.84) | 1.12 (0.38) | 1.22 (0.46) |

  Gypsum in the 1 % anhydrite mixture is weighed at 31.5 wt% and goes from 26.9(5) to 28.0(4). The rest of
  its misfit is the low-angle tail of the 11.6° peak. Hunt 13's 30.8 needs size and strain, on the three
  main phases only. Simulated at 5 wt% with 32 nm crystallites, a phase reads 2.0 with one width and 5.0 with
  its own. Where every phase shares one width, both plans are unbiased.

  *Measured: the cost.* The five simulated pairs of the 2026-12-25 (2nd) entry, four seeds, sizes starting at 0, the
  plan with the stage against the plan without. A broad hump of 1.5 % of the strongest peak is in the
  pattern (three quarters of the background under it) and not in the model.

  | background | minor phase truly at 0 to 1 wt%, one width: worst error | a size per phase: worst error | off by over 5 wt% |
  |---|---|---|---|
  | 4 terms, what an instrument starts with | 1.0 | 81 | 19 of 100 |
  | 6 terms | 1.0 | 67 | 9 of 100 |
  | chosen by `auto_background` | 1.0 | 1.0 | 0 of 100 |

  `PHASE_UNCONSTRAINED` marks 14 of the 19 and 6 of the 9. The others carry an esd under 2 wt%. All are anatase in rutile or
  quartz in corundum, whose strongest line lies under the hump at 27°. With no hump, a phase of 30 Å
  crystallites at 5 or 30 wt% also ran away in 2 of 40 fits (6 terms), where one width reads near zero.

  *Settled by Claude, checked blind.* The presets keep one width, under Rule 1: competent refiners would hold a
  minor phase's width, and the hump shows why. The alternative was the stage. The check first leaned to the stage,
  and named the hump measurement as what would flip it. Given the result, it chose this too. What would reopen it: a
  default background that copes with a hump. No cut on weight fraction or significance: it would be a tuned threshold
  (ruling of 2026-11-16), and practice gives none. No message: ruling of 2026-11-04.

  *Built and reverted.* The stage is `b424a768fa`, and `7e0a22c490` moves the shared width onto the phases first,
  so that a phase sharper than the average can be reached. Reverting the revert brings both back. Owed then: the
  guide's pinned numbers, the slow rows and a fast suite, none of which ran on them.

  *Added when the branch was joined:* the skill's quantification row names the guide. It gave up the sentence on the
  Le Bail gap, which `judging.md` § QPA and the background still says.

  *Found beside it.* `gui/src/next/Plan.svelte` prints a `resolve_plan` call with the preset and the mode
  alone. It leaves out the geometry, so on a Bragg-Brentano project the line gives another plan. The
  2026-12-26 entry in `### Inherited` calls `mccusker_default` the default plan. A fit that names no plan has
  refined the caller's own settings since WP-2341.

- **2026-12-26** — A CIF written from a phase that declares its formula units now states them. Before,
  the file gave the Z and formula of the cell's content, and `result.qpa` gave the caller's. By a
  ghostshift runner, branch `fullprof-1226`.

  *#1600 item 3, the writer's half.* `write_structure_block` writes `_cell_formula_units_Z`,
  `_chemical_formula_sum` and `_chemical_formula_weight` from `Phase.formula_units` where it is set.
  `cif_core.dic` defines Z as the count of the units the formula states, so the three move together.
  A phase that declares none is written as before. Every other use of Z was checked: the density, the
  weight fractions and the mole fraction per cell do not depend on it, and the mole fraction per
  formula unit and the exported table already read the declared one.

  *#1600 item 4, a Z that does not divide the content.* The formula is written with decimals
  (`Cl1.3333 Na1.3333`), where the old rounding rule would have printed `Cl Na`. No warning was
  added.

  *Settled by Claude, checked blind.* (1) The declared Z moves all three items; writing Z alone would
  contradict the dictionary. (2) No report beyond the decimals. The draft proposed a sentence in the
  file and a warning code. The check found that a warning fires on correct input (an ordered
  La3SrFe4O12 cell described per perovskite unit has Z = 4, and 4 does not divide 3), and that the
  dictionary's details item is for a fractional Z.

  *For Yue*: whether the CIF reader fills `Phase.formula_units` from the file. It changes `result.qpa`
  for files read today. The rule that is safe needs three conditions: a whole Z, a formula that
  matches the sites, and a Z that differs from the composition's own, since rietx's files state Z 1
  for an undeclared solid solution.

- **2026-12-25 (2nd)** — When a phase's peaks run away into a flat line, its fraction can look well measured
  though the pattern does not fix it. We asked whether the result needs a new number for that. It does not: three
  numbers already there show every case we met, and the manual now says where to look. One wrong answer turned
  up on the way. A scan of the fraction (`Refinement.profile_fraction`) on a phase whose scale the user holds said the
  fraction was confirmed; it now refuses. By a ghostshift runner, branch `scale-reading-1225`.

  *What the user sees today.* 11-BM NAC, NAC by Pawley, an absent LaB6 with its scale held: 20.1 ± 0.7 wt%,
  `support_sigma` 9e9 to 2e10, GoF 3.10 against 3.05 without it. The plot looks right. `conditional_on` names the scale, the exchange
  r² for it is 1.0, the background alone reproduces 0.33 of it, and the size on the microstructure block is 0.0003 Å.
  The strain and size flags are no longer in the tree (`3433a01eff`), so no finding names the width.

  *The number tried.* Written down before measuring: the share r² of the scale's column that the phase's own free cell
  and width columns reproduce, for a refined scale and a held one. One Lorentzian line gives 0.5 by its width
  alone, a flat line 1. Predicted: no separation of an absent phase from a real nanocrystalline one, and nothing
  beyond the fields in the tree. Both held. A third prediction, above 0.99 wherever a width runs away, failed: the 36
  simulated ones read 0.29 to 0.90, since the background shares the hump.

  *Measured* (win32, `[dev]`, `mccusker_default` with a last stage freeing `lor_size`; CPD under its acceptance test's plan). 1580 simulated fits, five
  pairs not used in the entry below (anatase/rutile, MgO/corundum, NiO/MgO, W/Mo, quartz/corundum), the minor phase at
  0, 0.2, 1, 5 and 30 wt%, 1000 or 30 Å domains, with and without a broad hump the model lacks, start widths 0.05 to
  70000°, scale refined or held, Rietveld or Pawley host. 93 fits on public development data: NAC, and CPD
  round-robin 1a, 1b and part of 2. The table holds the fits read at 3σ or more that give a fraction. "Run away" is a
  size under 10 Å, a label for this table only.

  | | n | r² of own cell and width ≥ 0.8 | exchange r² ≥ 0.99 (held scale only) | background r² ≥ 0.9 |
  |---|---|---|---|---|
  | simulated, scale refined, run away (all 36 fractions wrong) | 36 | 20 | no row | 36 |
  | simulated, scale refined, ordinary (16 fractions wrong) | 155 | 2, both real 3 nm MgO, fraction right | no row | 0 |
  | simulated, scale held, ordinary (none ran away) | 497 | 0 | 9, the cell on the host's | 1 |
  | real, scale refined, run away, absent | 1 | 1 | no row | 1 |
  | real, scale refined, ordinary | 21 | 0 | no row | 0 |
  | real, scale held, run away, absent | 8 | 8 | 8 | 7 |
  | real, scale held, run away, present | 2 | 1 | 2 | 2 |
  | real, scale held, ordinary | 21 | 0 | 2, both absent | 1 |

  Wrong calls of the new number, if 0.8 were a line: it misses 16 of the 36 simulated runaways, and marks two right
  fractions. It is near 0 where a cell has walked onto the host's (W on Mo, 0.005 to 0.2), and there the exchange
  row reads 0.999 and names the host's scale. For a held scale it can never exceed the exchange r², whose columns
  contain its own. Of 300 simulated fits started at 60 to 70000° under a held scale,
  259 were named by `PHASE_UNCONSTRAINED`, and the other 41 came back to an ordinary width. No field shows the 16 wrong ordinary fractions, 0.31 to 0.70 by the new number.

  *Settled by Claude*, `decision-check` blind and agreeing on each:
  - No new number; the manual names the three (`reference/qpa.md`). Grounds: Rule 5, nothing is built before a case needs it, and the ruling of 2026-11-21 on too
    much information. The alternatives were a field on the row, and an exchange row for a refined scale. The narrow 0σ reading of the 2026-12-24
    (2nd) entry is not taken: it changes what a default fit holds, and would be Yue's.
  - `profile_fraction` raises `ValueError` before any refit where the last fit did not refine the phase's scale. Grounds: Rule 4, and
    the refusals beside it. Anatase, 5 wt% true and held at 2 wt%, gave a range of 2.067 to 2.068 % and an excess of 0.013, which the
    manual reads as a confirmed esd. A scale tied to a refined one passes. The alternative was a sentence in the message.
  - `### Inherited` 2026-12-24 (i) closes with the fraction kept. The row, the table and the curve name the scale, and the finding
    says no stage refined it. Withholding it would drop a right fraction (the TiO2 of the 2026-12-24 (2nd) entry reads 0σ at its true value). It would be Yue's.

  *Also:* the `MICROABSORPTION_SKIPPED` audit row names all its causes. A docstring no longer says that the exchange scan is empty for a
  Pawley fit. `profile_fraction` gave "no reflection in the fitted range" for every phase without a fraction, a Pawley
  one too, and now gives the phase's own reason (found by the generality review, which held the row and saw no need of one for the refusal).

  *Checks* (win32, `[dev]`). QPA, exporter, series, report and held-phase files with their slow rows: 954 passed. After the last edits
  the fraction-profile file again: 36 passed. Tree-wide, manual, skill and audit files: 2334 passed, 1 skipped, 2 failed. Both fail on the
  base `3e3e58f1a1` too: `reference/history.md` names `phases.0.atoms.O*.occ`, and two manual pages (`diagnostics-files`,
  `parameter-table`) are over the 50000-character cap. `sphinx -W` passes, Vale has no error on the page, CI's lint steps pass, and
  `tests.reader_output` is unchanged against the base. No full suite and no `/code-review`.

  *Next:* (1) the covariance matrix's own place, Yue's. (2) #1600's five pieces, or a WP of their own; this one then closes.

- **2026-12-25** — The exported phase-fraction table now carries the mole fractions, the uncertainty a
  calibrated cell mass adds, and the atoms in each cell. A series curve carries the same per point. The
  silent case of an absent phase whose scale the user holds stays without a warning: every reading that would
  catch it also calls real phases absent. The manual now says so and names the number to look at.
  By a ghostshift runner, branch `fractions-1225`.

  *The table and the curve (#1653).* `QPA_COLUMNS` gains seven columns at its end; none moved. A missing value is an
  empty cell. `QPATrajectory` gains the same seven as lists. No fraction, esd or printed result changes.
  `decision-check` judged three calls blind:
  - The curve's mole fractions and calibration esd are percentages, the unit of its `value` and `stderr`. The row's
    own unit (0 to 1) would make a calibration esd added to `stderr` 100 times too small. Agreed.
  - `element_counts` is one cell in the form of `_chemical_formula_sum`, counted per unit cell. One column per element would
    change the header from file to file. Agreed.
  - The `#` line on the correlation. The first draft printed it wherever a covariance exists. The checker found that a
    single-phase fit has one, a 1 × 1 zero. It now prints only where two or more phases have a fraction.

  *The absent phase under a held scale: no safe form.* The trial releases the scale at the answer, takes one linear step
  and divides by its esd, against the 3σ of the absent-phase rule. Simulated Cu Kα patterns, `mccusker_default`, six
  pairs (LaAg and LaI over La, CaF2 and a perovskite over LaB6, Si over CeO2 and the reverse), the second phase at 0,
  0.2, 1, 5 and 30 wt%, three seeds: 486 fits. The scale was refined, or held at the truth, at 2 and 0.1 times it, or at 5
  or 30 wt%.

  | reading | absent, read under 3σ (right) | present at 1 wt% or more, read under 3σ (wrong) |
  |---|---|---|
  | today | 6 of 36 | 14 of 270 |
  | scale alone, all else fixed | 3 of 36 | 11 of 270 |
  | step with every free column; esd with the other scales fixed | 20 of 36 | 36 of 270 |
  | step and esd with every free column | 33 of 36 | 67 of 270 |

  The last is the only one that finds the absent phase. It calls LaAg and LaI at 1 wt% absent in 6 of 6 fits with their
  scale held at the truth, where today's reads 3.1 to 3.8σ. A phase called absent has its cell held. The reason is in the fit.
  A wrong held scale drives the phase's cell onto the host's, 700 to 920 ppm away on La, and there a present and an
  absent phase are the same curve. Releasing the scale is no cure for LaI: absent, with its scale refined, it took 31, 49 and
  56 wt% at 79 to 142σ. The distance of the held value from the value the data give does not show it either: under 2.2 esd
  for absent LaI, against up to 3.2 for a scale held at the truth. So no field was added.

  *What says it today.* `conditional_on` and the table's caveat name the held scale. `IdentifiabilityEvidence.exchanges` gives it
  an r² of 0.998 (LaAg) and 0.9997 (LaI) where the phase is absent, 0.89 and 0.86 where it is there at 5 wt%,
  and 0.49 for CeO2 over Si. One seed each, so no rule rests on it. `reference/qpa.md` points to it.

  *Checks* (win32, `[dev]`, with WP-2115's part on the same branch). The QPA, exporter, series, report, `suggest` and
  held-phase files with their slow rows: 1427 passed, 4 xfailed. The tree-wide, manual and skill files: 1119 passed, 1 skipped.
  `sphinx -W` passes, Vale has no error, `tests.reader_output` is unchanged and no audit row changed. No full suite
  and no `/code-review`.

  *Next:* (1) the narrow reading for a scale that its phase's cell and width reproduce (the open task): not touched here, and
  this sweep holds no such runaway width. (2) The covariance matrix's own place, Yue's. (3) #1600's five pieces, and (i)
  of the 2026-12-24 `### Inherited` entry.

- **2026-12-24 (2nd)** — A phase fraction now says when it was computed from a scale the fit did not
  refine. Until now its row read as if nothing had been held, so a fraction from a typed number looked
  measured. The row, the exported table and the series trajectory all name the scale. No fraction, error
  bar or fit statistic moves. A second idea, to read such a phase as unseen where its width can stand in
  for its scale, is refuted in the form proposed: it calls present phases absent.
  By a ghostshift runner (PR #2640), on top of PR #2638's branch.

  *Done.* `refine._phase_conditions` asks `ParameterTable.moving_paths`, never a hold or a flag. What a row
  reads now:
  - `hold()`, `vary=False`, a plan that never frees the scale, one empty stage: the phase's own scale. On
    simulated LaB6 + Si, Si's scale held at half the true value gives 78.8 ± 0.6 wt% and now `['phases.1.scale']`.
  - A scale tied to a refined one, directly or through a refined variable: not listed. Both follow an unrefined
    variable: both listed.
  - A scale on its `BOUND_HIT`: listed, and so is one whose driving variable is on its bound (`column_reach`).
  - The only phase with a fraction (a single-phase fit, or one Rietveld phase beside a Pawley one): not listed.
    It is 100 % whatever its scale, so a caveat would mislead.
  - A row with no fraction (no line in range, a Pawley phase): not listed, and the table's caveat skips such a
    row. Before, the table called a missing fraction conditional on its held cell.
  - The one unrefined "reference" scale of a fit: listed. rietx has no overall scale, so the value sets the fractions.
  - A joint fit names it per pattern. A history step drawn again reproduces the list. `replay` and
    `Refinement.qpa` stay `None`. Le Bail and Pawley fits have no rows.

  The table prints `support_sigma=` for such a row, since the reading is of the scale the data would give and
  not of the value used. The manual's "an empty list means nothing was held" is corrected: a cell or occupancy
  the user held was never listed, and it says so.

  *Measured* (win32, `[dev]`). 29 whole results before and after: 14 are identical, and in 15 `conditional_on`
  is the only field that differs. `python -m tests.reader_output`: unchanged.

  *Part 2, left out.* The test reads a scale column as 0σ where the phase's other free columns reproduce it to
  `COLUMN_SEPARATION_FLOOR` (6.3e-8). It also decides the holds during the fit, through `_answer_significance`.
  | form | present phase, one line in range | the absent LaB6 of `### Inherited` |
  |---|---|---|
  | all the phase's own columns (as specified) | body-centred iron with March-Dollase r free: 66σ (scale held) and 34σ (refined) become 0σ, named and held in 6 of 6; tetragonal TiO2 with a free oxygen coordinate, scale refined: 88 to 96σ become 0σ in 3 of 3, fraction 0.21732 to 0.21722 | 9.3e9σ becomes 0σ, named; Rwp and 20.07 wt% unchanged |
  | cell and width columns only | the same 18 fits (12 iron or TiO2 of these kinds, 6 iron without r) unchanged | the same |

  One line's height is reproduced exactly by r or by a coordinate, so the first form cannot tell "the data
  cannot fix the amount" from "the data cannot see the phase". The brief for this work ruled it out on that.
  Both readings were then logged, not applied, on 138 more fits. They fell under the floor in 6, every one with an
  absent phase: 5 LaB6 on NAC (one run met twice), 3 of which were already named, and one AlAs over Ge, already
  named. None was among the 70 fits with a present phase, and no other reading came nearer than 6.5e-4. So the narrow form looks
  sound, but it was applied to 19 fits only, and it changes what a default fit holds. It misses the other unnamed
  run (Al2O3 at 3 times, 89σ) and the near-cell phases of the second `### Inherited` entry.
  *Seen on the way, on main, not touched:* TiO2 that is present, with one line in range and its scale held
  at the true value, already reads 0σ and is named and held. At 0.7 and 0.1 of the true value its fit
  ends at Rwp 0.373.

  *Checks.* `decision-check` judged the calls blind and agreed on each. It found the manual's false
  sentence and the caveat on a phase with no fraction, both fixed. `/code-review` found three: a bound met
  through a variable (fixed), wording that called a scale turned off by a later stage "handed in" (fixed), and
  the tie. Two scales tied to each other at a typed ratio give fractions that ratio sets, and the rows read `[]`. That is
  as the brief asked, and the manual now says whose ratio it is. `_audit.py` did not change, so no generality review ran.
  The full suite did not run: other shifts share the machine, and no computed number moved.
  Seven test functions, 10 cases (12 s on this machine), and two older tests gained assertions. Each new case
  fails on the code before this change. The 16 nearest test files with their slow rows: 964 passed, 1 skipped.

  *Next:* (1) the cell-and-width form: apply it to the 116 fits of PR #2606's runs and one joint fit, and ship it if
  no answer moves; it changes a default hold, so check whether that sends it to Yue. (2) Whether two scales
  tied to each other should be named. (3) The rest of `### Inherited`.

- **2026-12-24** — a fraction can rest on a scale the user held, and its row does not say so. Docs
  only, by a ghostshift runner (PR #2638). It came from an absent LaB6 that kept 20 wt% on real NAC
  data after PR #2606. The numbers, the cause and three options are the first `### Inherited` entry.
  *Next:* choose among the options. The runner would take the first, beginning with `conditional_on`.
- **2026-12-23** — the tests WP-2374 found missing for the QPA rows are written, by a ghostshift
  runner (PR #2557, tests only). A joint fit's statement of what each fraction rests on, the
  window inside which an occupancy counts as full, and the wording of three messages are now
  checked. One of the note's gaps is not a gap: the line it names cannot run in a fit or a
  replay. Nothing was found wrong in a number.
  *Done.* The note's seven planted errors were planted again on main at `8ca0f1d03` and passed
  the old tests. Six now fail one.
  - `conditional_on` in a joint fit (1477-06):
    `test_a_joint_rows_conditions_are_the_bounds_and_never_a_floor`.
  - The full-occupancy window (1598-01):
    `test_an_occupancy_within_two_percent_of_one_is_a_full_site`.
  - Messages: the pattern's label (1477-01 and -04), in
    `test_a_qpa_trajectory_keeps_a_rows_none_and_marks_a_held_variable`; the "have none" clause
    (1477-07), in `test_refinement_qpa_forms_fractions_at_the_held_values_with_no_fit`; the
    multiple of the flag threshold (1477-02), in `tests/test_strain_cap.py`. The trajectory's
    other caveat, for a phase not measured at a point, dropped its label the same way with no
    test failing. The same test now reads it.
  *Not testable (1477-05).* The note asks for a replay whose row lists the `BOUND_HIT` paths.
  `replay` hands `_build_result` neither a guard nor a stage record, and then `conditional_on`
  is `None` by design. The planted line needs a stage record with no guard. Every fit passes
  both, and only a test calling `_build_result` itself reaches it
  (`test_a_tied_row_inherits_a_withheld_esd`). It is a new task above.
  Replaying the issue-1213 `absorbed` fit shows the effect: the result carries `BOUND_HIT` on
  `phases.1.lor_strain`, and its perovskite phase reads `conditional_on` `None` where the fit's
  own row read `["phases.1.lor_strain"]`.
  *Next:* decide that task, then read the remaining `### Inherited` items against the tree.

- **2026-12-23** — A fit now hands over the covariance its phase fractions were computed from,
  and the last acceptance clause has its test. PR #2263 (Michael Gaultois) merged as `f3da0fb2d`.
  Entry from the 2026-12-23 merge round, docs only.
  - *Done.* `QuantitativePhaseAnalysis.scale_cov` and `scale_cov_paths` hold the block, `None`
    where no covariance reached the fractions. `Refinement.qpa(data, scale_cov=...)` given that
    block returns the fit's own esds bit for bit
    (`test_a_fits_own_scale_covariance_gives_its_esds_through_refinement_qpa`). The issue's
    0.3649 % was on its own pattern, so the test pins the clause on the fixture. The
    `STRAIN_UNUSUALLY_LARGE` and `SIZE_UNUSUALLY_SMALL` suggestions now name which hold kept a
    held width.
  - *Not closed.* Every task is ticked and the acceptance holds. The `### Inherited` entries are
    open work that no other WP carries. Read against `95fc17323`:
    1. `write_qpa_table` (`QPA_COLUMNS`) and `qpa_trajectory` carry no mole fraction and no
       `cell_mass_calibration` with its esd share, which the QPA record has. The other two
       fields asked for, `element_counts` and `weight_fraction_covariance`, wait for PR #1642.
    2. The three missing tests and three message checks of the 2026-12-17 entry. #2263 added none
       of the three tests.
    3. The five pieces of #1600. Not re-read here.
  - *Follow-ups from the review, wording only.* "The answer stage" is rietx's own term, and "the
    last stage" says it to any reader. "The value is yours" can read as "you typed this number",
    where a hold keeps whatever value was there.
  - *Next:* item 1, one change to the two writers. Then items 2 and 3, or a WP for item 3, and
    this one closes.

- **2026-12-14** — a repair of this log, by a maintainer session. PR #1477 merged today
  as `7f8a6113c`, and the log had no entry for its commits after 2026-12-07. The entry
  below reconstructs them from `git log`. This repair also moved the Status line to the
  merge and changed nothing else. The record fields and `Refinement.qpa` are now on
  `main`, so a fraction read from a fit says what it rests on. *Next:* the acceptance's
  last clause still has no test. It needs a public accessor for a fit's scale covariance.
  Neither `RefinedParameter` nor `RefinementResult` has one on `main` today, and
  `schemas/results.py` carries esds only. Either build that accessor here, or have the
  maintainer rule the clause met by the documented diagonal-block route and close the WP.
  This repair did not check which of the four `### Inherited` items #1477 answered. Read
  them against the merged tree before closing.
- **2026-12-13 (reconstructed post hoc)** — PR #1477's last week before merge, by Michael
  Gaultois (mustachefeeling) and his Claude. The commits add no feature. `1700e22fc`
  (12-09) took the `QPA_FRACTION_RANGE` row edit back out of the skill's `diagnostics.md`,
  which the 2026-12-07 entry recorded as over its size budget. The row stays as `main`
  had it, and the code's `suggestion=` and its `help.py` entry carry the reading. Five
  merges of `main` followed, from `f52d0d5b5` (12-09) to `bb00b8aab` (12-13). The last
  resolved `docs/contracts/schema.md` and `docs/docs/reference/qpa.md` beside WP-1340's
  and WP-2075's 0.63 entries. It also pinned a Pawley phase's `mole_fraction` to `None` in
  `tests/test_pawley_beside_rietveld.py`, citing the review's round 5. `df544c7be` (12-13)
  is a lint fix in that test. The maintainer merged `main` once more (`fc1837c06`) and
  merged the PR on 12-14. The commits do not say what review rounds 4 to 6 asked beyond
  these edits. The PR's net change onto `main` is 19 files, +1097/−47, and 509 of those
  lines are `tests/test_qpa.py`.
- **2026-12-07 (rulings round and round-2 answers, PR #1477, review round 3)** — the 2026-11-09 entry's "waits on the rulings" is out of date; this entry is the current state. *Built:* `PhaseQuantity.support_sigma` and `.conditional_on` (written by `_build_result` and the joint builder; `None` where nothing measured them; a joint row carries its own histogram's reading and the finding decides on the largest); the table's `#` caveat; `QPATrajectory.support_sigma`, `.conditional_on` and `.unconstrained` (a point whose pattern held the phase's structure is kept and marked, and a `conditional_on` of `None` is kept as `None`); `Refinement.qpa(data, scale_cov=None)`, which raises `ValueError` naming the case where there is no fraction to form and sets `QuantitativePhaseAnalysis.esd_basis` where a covariance was given; the skill's `QPA_FRACTION_RANGE` row (quotes the range only where `fit_admissible`). Schema fields are additive, under 0.63. *Round 3 (the maintainer's review at `7c6f404aa`):* `Refinement.qpa` now leaves a Pawley phase, or one with extracted intensities and no cell mass, out of the sum as a fit does (WP-2321), so its fraction is `None`; the scale-covariance shape counts only the phases with a Z·M·V; a test on the WP-2321 model pins it and a second pins the all-Pawley refusal. The fragment says schema 0.63. *Remains:* the acceptance's last clause, that a supplied scale covariance reproduce the fit's own esd (0.3649 % in the issue), has no test, because no public field or method hands a caller a fit's scale covariance (`RefinedParameter` carries only `stderr`, and `RefinementResult` has no covariance field); the qpa reference page says a caller who builds a diagonal block from the esds drops the scale-scale correlations. An accessor for the fit's scale covariance is the piece that would let that test be written. The `diagnostics.md` skill budget is over after the merge of `main` and is open on the PR.

- **2026-11-09** — first build session (ghostshift runner), PR #1477. The two flags that
  quote a phase's width no longer say a held value was refined: on the issue's unseen phase,
  whose strain the hold kept at the caller's seed, `STRAIN_UNUSUALLY_LARGE` now says "held
  lor_strain at" and points at the stage's held list, while a real 3 nm phase's size still reads
  "refined to". The QPA page now says what a confirming profile cannot establish (the absorbed
  case and the rival-model refit that separated it, on one synthetic family) and how to get a
  fraction at given values today. The record fields, the table caveat, the trajectory flag and
  the QPA-at-values API were not built: each waits on a question below that the WP gives to the
  maintainer, and the issue's own reply put the stored-format and top-level-API ones there.
  - *Done.* Task 3 (8fc84697f): `_strain_flag_diagnostics` and `_size_flag_diagnostics` take
    the answer's `moving_paths` (refine.py `_build_result`; multi.py per histogram, from
    `mt.tables[h]`); a path outside it reads "held <term> at", adds "The answer stage did not
    refine it, so this is the value that stage was handed.", and its suggestion names
    `StageResult.held`, a user hold or an unfreed path instead of `BOUND_HIT`. `None` keeps the old wording (no claim). One
    `suggestion=` keyword per code still, so the audit rows' value (1) does not move. The two
    `help.py` entries gain a sentence. Task 4 (a3e9f33ff): `reference/qpa.md` § One basin gains
    "A profile that confirms the esd"; new § Fractions at given values. Task 6, partly: the
    issue's four cases are fixtures in `tests/test_qpa.py` (`_i1213_case`), seven tests (one
    `slow`, the PNGs `tests/output/qpa_issue1213_*.png`); the two docs-route tests pin the
    empty-stage route (W bit-identical, esd `None`, 0 free, the caller's `Structure` keeps its
    seed) and the `run_stage` trap.
  - *Measured* (`.venv` `[dev]`, macOS arm64, 63d7c120a): the issue's reproducer prints its
    published lines unchanged on this base, digit for digit. Fast selection
    (`-m "not slow"`, `-n 2`, behind the Mac's suite lock since pearl answered SOCKS error 1):
    14345 passed, 415 skipped, 32 xfailed, exit 0, on a3e9f33ff of this branch before the review
    fixes; the six added fast tests cost 1.44 s together on that run, the slowest 0.37 s. After the
    fixes (message text, docs, one test's asserts; no test added or removed) `test_qpa.py`,
    `test_strain_cap.py`, `test_audit_table.py`, `test_help.py` re-ran 127 passed, and
    `test_manual_api.py` with the joint-fit flag tests 37 passed. Full suite not run: the change is
    message wording, docs and tests, and moves no measured number. `tests.reader_output` exit 0.
  - *Review.* `/code-review` was not run (it cannot be pointed at this worktree from the shift);
    an Opus agent reviewed the diff instead. It confirmed the held/refined wiring on every
    `_build_result` caller and, by running one, on a joint fit, and that the audit's suggestion
    count stays 1. Its ten findings were all taken (040ec1d4d): the held suggestion covered only
    `StageResult.held`; the absorbed-case test asserted over an empty list, since that case bounds
    the widths at the flag thresholds; help text overclaimed where the value came from; three docs
    sentences overreached the issue; `set_values` refuses a tied path, now said.
  - *Generality.* No row added or changed in `_audit.py`, and no new threshold, default or action:
    the wording follows `moving_paths`, a fact. Judge not dispatched.
  - *Not built, and why.* Tasks 1, 2, 5 and 7 and the rest of 6 rest on rulings (below). Task
    7's skill row names task 1's field, so it waits with it. No issue filed: the WP stays open
    and carries them.
  - *Decisions for the maintainer* (each blocks the task named):
    1. Tasks 1-2: put `PhaseQuantity.support_sigma` and `PhaseQuantity.conditional_on` on the
       record (the issue's lean, so a reader of `result.qpa` alone sees them), or have
       `write_qpa_table` take the diagnostics? On the record they are a stored-format change:
       additive and defaulted (`None` where unmeasured), so the proposal is an "Also in 0.61
       (WP-2073)" note under the unreleased `SCHEMA_VERSION` "0.61", as WP-2076 and WP-2118 did.
    2. Task 2: should `qpa_trajectory` mark (a per-point flag) or skip a point whose pattern
       carried `PHASE_UNCONSTRAINED` on that phase?
    3. Should `QPA_FRACTION_RANGE`'s suggestion name the unmodelled-background reading before
       "quote the range" when `fit_admissible` is false?
    4. Task 5: `Refinement.qpa(*, scale_cov=None)`, or export and document
       `optimize.qpa.compute_qpa` as `rx.compute_qpa`, or both? With either, does a `scale_cov`
       without the full covariance say it drops the scale-background correlations? And should
       an empty-stage fit say so with an info record, so that esd `None` is not read as
       "unmeasured"?
  - *Gotchas.* `Refinement` deep-copies the `Structure` it is given, so a test reading the
    fitted values reads `ref.structure`. Strain and size flags fire on held values too, by
    design: the flag reports the number, and now says where it came from.
  - *Next.* After the rulings: task 1 (fields, writers named at review, the schema note), then
    the table caveat and the trajectory flag (task 2), task 5's API in the manual partition, the
    acceptance tests (`support_sigma` < 3 and `conditional_on` naming `phases.1.lor_strain` on
    the unseen case; no caveat on real weak; a supplied scale covariance reproducing the fit's
    esd), and task 7's skill row.
- **2026-10-31** — created from the issue triage (#1213). No open WP owns the QPA record's
  support fields: WP-1958 is awaiting its close and covered only a phase with no line in range;
  WP-1340 is the molar basis; WP-2060 takes only the upper-limit alternative.
