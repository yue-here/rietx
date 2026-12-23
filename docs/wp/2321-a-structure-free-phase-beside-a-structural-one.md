# WP-2321 — a structure-free phase beside a structural one, and its weight fraction

Milestone: unscheduled · Status: ✅ 2026-12-22 — PONKCS landed (#1969); the TOPAS clause is a printed report with no pass bar (ruled 2026-12-22), and why fluorite's Biso rises in the mixtures is not known; the GUI display moved to WP-2393
Track: Candidates — named on a use case, not yet on a measurement
Depends on: 2108 (shipped: declared peaks with formula centres, the route the first task measures); 2062 soft (which structure-free method rietx runs where it chooses one)

## Goal

A fit can carry a phase with a cell and structure-free intensities beside phases
fitted by Rietveld, where declared peaks cannot express it. That phase can carry a
weight fraction from a calibrated constant (PONKCS; Scarlett & Madsen 2006). The
first task measures whether declared peaks already do both.

## Context

**What rietx does now.** The mode is one per fit. `Refinement.fit(mode=...)` takes
one of `rietveld`, `lebail` and `pawley` (`Mode` in `schemas/common.py`), and
`compile_model` applies it to every phase. The project stores one `mode`
(`schemas/project.py`), and so does each history node (`schemas/history.py`). A
grep on 2026-11-30 found about 200 reads of the mode or of `mode_fixed` over 25
source files. The most are in `refine.py` (65), `multi.py` (25), `model/forward.py`
(20) and `gui/session.py` (18).

**WP-2108 closed the first case without a per-phase mode.** It asked for a Pawley
phase beside a Rietveld phase, to fit a sample holder (Stinton & Evans 2007, § 4.1).
It fitted the holder as declared peaks instead: one `PeakComponent` per reflection,
each centre a formula of a holder lattice parameter and a height offset, each area
and width free. Over twelve seeds this recovered both cells and the offset with mean
z-scores under 0.25 in size. The holder fitted as a Rietveld phase missed its own
cell by about 30 esd. The recipe is `docs/docs/guides/holder_cell.md`. That route
has six limits, read from the `PeakComponent` docstring and 2108's handover entry:

- The user writes one component and one Bragg formula per reflection by hand.
  Aluminium needed five. A low-symmetry impurity can have hundreds in range.
- Each line's width is its own parameter. The phase's Caglioti and size-strain
  terms do not reach it.
- A declared peak carries no FCJ asymmetry.
- Its Kα2 image sits at the Bragg image of its Kα1 centre. A phase shifts each
  wavelength. The two differed by 1.6-2.5e-4° in 2108's fixture.
- Overlapped lines get nothing. The Pawley block's equal-split restraint and
  `PAWLEY_OVERLAP_UNRESOLVED` do not reach declared peaks.
- QPA reads phases only, so the lines carry no weight fraction.

Whether these limits cost a user anything is unmeasured. So the first task measures
before anything is built.

**PONKCS** (Scarlett & Madsen 2006, read from the PDF; `docs/practice.md` carries
the equations with their pages). The method keeps Hill & Howard's weight fraction,
W_α = S_α·(ZMV)_α / Σ_k S_k·(ZMV)_k (eq. 1). It replaces the unknown phase's Z·M·V
with an empirical constant. The phase is a set of peaks scaled as one entity. Where
it indexes it is an "hkl phase": positions from the cell, intensities from a Le Bail
fit. Where it does not index it is a "peaks phase" from peak fitting. The constant
comes from one mixture of weighed amounts W_α of the phase and W_s of a standard of
known structure:

(ZMV)_α = (W_α/W_s)·(S_s/S_α)·(ZMV)_s (eq. 6),

or (ZM)_α with the cell's V divided out for an hkl phase (eq. 9). The constant has no
physical meaning. The method needs a pure specimen of the phase, or one where it is
the main phase. It also needs a mixture where the unknown and a standard can both be
quantified, and an unknown that does not vary much from that specimen (p. 279).

The paper's Example 1 is the IUCr CPD sample-1 suite this tree already holds. That
gives this WP a published protocol to adopt. Corundum is the unknown, fluorite a
known impurity, and zincite the standard, at 15.25 wt% in mixture 1e. The hkl phase's
intensities come from 1e itself, with fluorite and zincite fitted by Rietveld beside
it. So the paper's calibration is already a mixed-mode fit. Calibrated on 1e and
applied to all eight mixtures, TOPAS's bias (weighed minus measured) stays within
about ±0.35 wt% for the hkl phase (Fig. 4). It stays within about −0.45 to +0.6 wt%
for the peaks phase (Fig. 5). Both are read off plots.

In rietx an hkl phase maps onto a Pawley phase whose intensities are held at their
extracted values while its scale refines. A peaks phase maps onto declared peaks
whose areas are tied to one scale variable. The constant takes the place of Z·M·V in
`optimize/qpa.py`. Intensities extracted by rietx itself need no Lorentz-polarisation
correction. Intensities taken from another program need it divided out first (eqs. 3
and 4).

**Practice** (`docs/practice.md` § A structure-free phase beside a structural one,
surveyed 2026-11-30). Every program surveyed sets the mode per phase, and none sets
it per fit:
- TOPAS sets it by phase type. An `hkl_Is` phase is Pawley, or Le Bail under
  `lebail 1`, beside `str` phases in one `xdd`.
- GSAS-II sets Pawley per phase (`doPawley`) and Le Bail per phase-histogram
  (`LeBail`).
- FullProf sets it per phase through `Jbt`. Its value 3 holds the relative
  intensities and refines the scale, which is the shape PONKCS needs.
- MAUD sets it per phase through its structure-factor extractor.

No program gives a structure-free phase a weight fraction unasked. TOPAS takes a
user's mass and volume (`MVW` on an `xo_Is` phase, or a `dummy_str` sharing the
`hkl_Is` phase's scale). GSAS-II skips a Pawley phase in its mass sums. PONKCS is
named in no manual, but TOPAS has its mechanism. Only TOPAS quantifies an internal
standard or amorphous content (`spiked_phase_measured_weight_percent`).

A GSAS-II defect found on the way, read and not run: `calcMassFracs`'s second loop
tests `Phases[phase]['General']['doPawley']` where its loop variable is `phasej`
(`GSASIIstrMath.py:5247`). If the first loop's last phase is Pawley, every phase is
skipped and no fractions come back. A GSAS-II comparison of a mixed fit's fractions
runs into it.

**Direction.** DESIGN-RULES Rule 5 names Pawley as the structure-free method rietx
leads with. So the phase this WP adds is Pawley-type. Le Bail for one phase stays a
non-goal, as in 2108.

**Kind of ambiguity** (Rule 1). Nothing here acts unasked. The phase's mode is the
caller's declaration, and the PONKCS constant is the caller's calibration. A weight
fraction built on the constant records where the constant came from.

**Tier** of each rule this WP adds ([generality § The
rule](../milestones/generality.md#the-rule)): named practice (Scarlett & Madsen 2006,
and TOPAS). It adds no threshold of its own.

**Reference value, named before code** (Rule 4, a new topic). The IUCr CPD round
robin's sample 1: eight weighed corundum/zincite/fluorite mixtures,
`tests/data/qarr/cpd-1a.prn` to `cpd-1h.prn`, with their weighed compositions in
`tests/data/README.md`. The protocol is Scarlett & Madsen's Example 1, adopted
whole: corundum is the structure-free phase, its intensities extracted from 1e and
its constant calibrated there, with zincite as the standard. Its fraction, and the
other two phases', are then measured on all eight mixtures. Two comparisons follow.
Against the weighing, the mismatch is reported in wt% beside the all-Rietveld QPA's
mismatch on the same patterns, with the participants' spread (Madsen et al. 2001) as
the yardstick; that validates. Against TOPAS, the paper's Figs. 4 and 5 bound the
bias under the same protocol; that verifies, cross-code. These patterns set v0.3's
QPA acceptance, so they are development data, and the record says so.

**Internal-standard and amorphous QPA stay fenced** (ROADMAP § v2+). PONKCS uses a
mixture of known fractions once, to calibrate. It does not add a standard to each
sample. The calibration verb takes the known fractions as input and does nothing
else with them.

**The surface goes to the maintainer.** A per-phase mode is either a field on
`Phase` or a per-phase map on `fit`. Either changes the stored format: `project.json`
and each history node hold one mode today. That is a stored-format change and a name
on the main surface, so the third task is a brief, and no code precedes the ruling.

## Non-goals

- Le Bail for one phase beside Rietveld (2108's non-goal; Rule 5's direction).
- Internal-standard and amorphous quantification (fenced at ROADMAP § v2+).
- A cell-less peaks phase, TOPAS's `xo_Is`. Declared peaks are rietx's form of it
  (the `PeakComponent` docstring says why a `Phase` stays crystallographic).
- Finding an unknown phase automatically.

## What stopped declared peaks (task 2, 2026-11-30)

**The measurement (task 1).** Synthetic pattern on the fluorapatite scan's grid, 15-90° 2θ,
Cu Kα, WP-2108's fluorapatite (height 0.040 mm, zero 0.012°), FCJ axial divergence S/L = H/L =
0.020 held at its true value in every fit. Beside it, an invented pseudo-cubic monoclinic
impurity (P2₁/c, a 5.150, b 5.210, c 5.310 Å, β 99.20°, three atoms in 4e) at about 60 % of
fluorapatite's integrated counts, with its own Lorentzian size width (0.030°) and its
coordinates redrawn at random so its intensities are not its structure's. It has 116 lines in
range, 13 pairs closer than 0.05° and 20 lines within 0.05° of a fluorapatite line. A short
script declared one `PeakComponent` per symmetry-unique reflection. Each centre is Bragg's law
at four cell variables plus the zero shift and the specimen displacement. Each FWHM and η is the
TCH combination of three shared width variables. Each area is free. The plan is WP-2108's.
The seeds were pre-registered (100-111), and so was the bar: the WP's signed mean z under 0.5
in size, as `tests/test_holder_cell.py` reads it.

| over 12 seeds | declared lines | impurity as a wrong structure |
|---|---|---|
| fluorapatite a, c: mean z (sd) | −8.44 (0.59), −8.36 (0.58) | +0.24, +0.23 |
| fluorapatite coordinates: mean z, largest rms | −0.24, 1.07 | −0.05, 0.49 |
| impurity a, b, c, β: mean z | −5.41, −5.54, −6.06, +2.95 | +0.13, +0.33, +0.09, −0.33 |
| zero shift, height (true 0.012°, 0.040 mm) | −0.175°, −0.290 mm | +0.069°, +0.142 mm |
| GoF | 1.32-1.37 | 5.64-5.69 |
| free parameters | 519 | 52 |
| one fit (darwin/arm64) | 346-941 s, median 464 s | 1-3 s |

Declared lines fail the first acceptance row on both cells. The structure comes back.

- **Asymmetry is the cause.** The same declared fit with FCJ off in the pattern and the fit,
  seeds 100-102, gives every mean z between −0.34 and +0.64 with a spread of about 1.1, and a
  GoF of 1.00-1.02. A declared line has no FCJ term (the third limit above). Its centre then
  sits off the asymmetric line's, and 116 such lines pull the zero shift and the height
  along their flat direction (ρ = 1.000, `FLAT_DIRECTION` on every seed). Both cells follow
  (ρ ≈ 0.995).
- **The setup cost through `tie`.** `Refinement.tie(expression=)` rebuilds the parameter table
  on every call (`_prepare_table` → `_apply_ties` → `add_expression`), so declaring the lines
  grows as about n^2.3: 30, 60 and 120 formula ties took 16, 81 and 389 s. The 348 ties here
  took 38 min before the fit began, then 347 s of fitting. The table above was fitted through
  `MultiHistogramRefinement(variables=, parametric=)` on one pattern, which builds the same
  model in seconds and gave the same numbers on seed 900 (fluorapatite a z −9.3547 both ways).
- **The positive arm, read in reported esds, has no teeth.** rietx scales the covariance by
  max(χ²ν, 1) (`optimize/statistics.py:253`), so the wrong structure's misfit inflates its
  esds about 5.7 times, and its bias stays inside them at every impurity weight tried (30-90 %
  of the main phase's counts). Read against the statistical esd (z·√χ²ν), it misses: a +1.35,
  c +1.29, median coordinate rms 2.56. The first acceptance row's second clause can be met
  only in that reading. A fixture whose impurity lines mostly sit under the main phase's
  lines might meet it in reported esds; that is untested.
- Of the 116 line areas, 16-25 per seed (21 on average) ended on their floor of zero (`FLOOR_HIT`). Pairs of
  lines closer than about a FWHM correlate at ρ ≈ −0.98 (`HIGH_CORRELATION`): the overlap limit,
  which no restraint reaches.

So declared peaks cannot carry a low-symmetry impurity on a laboratory pattern with axial
divergence, and the fit costs minutes against seconds. A Pawley phase takes the phase's own
FCJ, Kα2 and width terms, which is what the next tasks build. The measurement scripts and the
pre-registration are with the claim PR's author and can be committed on request.

**Readers of the mode.** Counted on `ccacf89ef` by a filtered grep (lines, about ±10 % in the four
large files, docstrings included). Unrelated uses of the word were set aside: pydantic's
`mode=`, distortion and irrep modes, filter and pad modes, `ast.parse`, MINPACK, the CLI.

| File | Reads | What it does with the mode |
|---|---|---|
| `refine.py` | ~115 | sets `_mode` in `fit` (6444, 7128); compiles each stage (4844, 5499); seeds and carries intensities (5522-5548); drops mode-fixed paths (5425-5440); Pawley diagnostics (6573); QPA only under Rietveld (10264, 10400); history reflection states (10575-10605); `_pawley_n` (10761); labels |
| `multi.py` | ~40 | refuses a joint Le Bail fit (3129-3170); Pawley seed (2129); QPA gate (2871); `result.mode` from the first model (2901); per-pattern `n_free` (2596) |
| `gui/session.py` | ~33 | reads and writes `doc.mode` (597, 626, 3129); refusals for indexing and a typed cell (442-448, 1825, 3106) |
| `model/forward.py` | ~28 | `CompiledModel.mode` (1377); intensity source (2692); Lp skip (2822, 2853); `lebail_update` (4099); per-phase compile (5675-5704); the Pawley block (5816) |
| `strategy/staged.py` | 17 | `resolve_plan(plan, mode)` (930) and each preset's `modes=` |
| `gui/textdoc.py` | 13 | the text document's `mode` line (391, 711, 977, 1359) and its `mode_fixed` row (345) |
| `project.py`, `sequential.py` | 10, 9 | pass `doc.mode` to runs; carry hkl intensities in a series (1471, 2135) |
| `solve/cost.py` | ~8 | `from_pawley` refuses a Rietveld extraction (598, 659); `nuisance="pawley"` already treats the *other* phases as Pawley columns (238, 419) |
| `optimize/least_squares.py`, `report/__init__.py`, `io/exporters.py` | 7, 7, 5 | Le Bail snapshot, magnetic block, structural screen; window tolerance; CIF `_pd_calc_method` and composition |
| `_audit.py`, `capabilities.py`, `schemas/` (common, results, sequential, indexing) | 6, 3, 13 | the default's audit rows; `capabilities.modes`; `Mode`, `check_mode`, `RefinementResult.mode`, `SeriesResult.mode`, `LeBailValidation.mode` |
| twelve more files | 1-5 each | Rietveld-only refusals and labels: `report/` layers, `strategy/fraction_profile`, `model/origin`, `model/geometry`, `optimize/identifiability`, `gui/background`, `gui/preview`, `viz/`, `_display`, `help.py` |

**Readers of `mode_fixed`.** `ParameterRow.mode_fixed` (`schemas/params.py:178`) marks a
parameter the intensity mode fixes. `mode_fixed_path(path, mode)` (`refine.py:359`) decides it:
under Le Bail or Pawley it fixes atoms, rigid bodies, distortion modes, phase scales, texture
and the magnetic widths. It is set in one place, `_parameter_row` (`refine.py:427`), and read
at `refine.py` 4004 (a tie onto it is refused), 4809, 5437, 7777, 8422 and 9153;
`multi.py` 2078, 3153, 3164 and 3184; `optimize/identifiability.py:224`; `gui/session.py:1379`;
`gui/background.py:113`; `gui/textdoc.py:345`; `_display.py:352`. Every family it fixes except
the magnetic widths sits under `phases.{ip}.`, so a per-phase rule can read the phase from the
path.

**How the Pawley block sizes.** `_build_pawley_block` (`model/forward.py:6045`) runs only when
the fit's mode is Pawley (5816) and loops over every phase. Each phase gets a contiguous
`phase_slices[ip]`. Overlap groups are built per phase (5987), so reflections of two phases are
never grouped, and the equal-split restraint (`build_pawley_restraint`, 4454) works phase by
phase. `n_free` adds the block's column count (`refine.py:3018`); the statistics' reflection
count (`optimize/statistics.py:1448`) loops over all phases and reads no mode.
`PAWLEY_OVERLAP_UNRESOLVED` reads each group's esds (`refine.py:10766`). For only some phases
to own a block:
- give each non-Pawley phase an empty slice, so `split_pawley_intensities` (4398),
  `set_pawley_intensities`, `columns_from`, `member_stderr(ip)` and the Jacobian's loop over
  `phase_slices` (`optimize/least_squares.py:2035-2045`, 2093-2118) keep one slice per phase;
- the `pawley_x0` fallback (4371) and `_lebail_snapshot` (`least_squares.py:1208`) concatenate
  every phase's `hkl_intensity`, which a Rietveld phase leaves `None`;
- the branches on the model's mode (2692, 2822, 2853, 4099-4112, 5675-5704) read the phase's;
- QPA (`refine.py:10264`, `multi.py:2871`) skips only the Pawley phases, and
  `_reflection_states` (10575) takes `kind` per phase;
- `_refit` skips the fresh compile only for an all-Pawley fit (`refine.py:6971`, `multi.py:2454`).

## The surface (task 3, ruled)

**Ruled by the maintainer 2026-12-02: A.** The method is a field on `Phase`.
`fit(mode=)` keeps its meaning for the whole fit, and a phase field that disagrees
with it raises. Old files load unchanged: the field is optional and an absent one
reads as the default. The project format and the schema version move.

What the ruling means in the code:

- `Phase.intensities: Literal["structure", "pawley"] = "structure"`. Under
  `fit(mode="rietveld")` a phase marked `"pawley"` is fitted by Pawley and the rest
  by Rietveld. Under `mode="pawley"` and `mode="lebail"` every phase is structure-free,
  as before, so the default `"structure"` is not a disagreement there. The one
  disagreement is a phase marked `"pawley"` in a Le Bail fit, which raises before any
  work, naming the phase and both fixes. `RefinementResult.mode` stays the fit's.
- The name was settled by Claude at the maintainer's instruction (the 2026-11-23
  API-naming ruling), on DESIGN-RULES Rules 4 and 5. `intensities` names what differs:
  where the phase's per-reflection intensities come from. `"pawley"` is the
  literature's term (Pawley 1981) and the value `fit(mode=)` already takes. The
  alternative `Phase.mode` loses on Rule 4: it reads as a second copy of `fit(mode=)`
  and invites `"lebail"` and `"rietveld"`, which this field does not take.
- Format: project format 1.7 (the field sits in the `history.jsonl` state, 1.3's
  precedent); schema 0.63, unreleased, takes a line under it.

The draft brief's two options were A (the field) and B (a per-phase map on `fit`,
keyed by index, which a reordered phase silently breaks).

## Tasks

- [x] **Measure declared peaks at an impurity's scale first.** This covers
  PONKCS's peaks phase too, with each area tied to one scale variable. A synthetic pattern:
  a Rietveld phase plus a low-symmetry impurity with at least 100 reflections in
  range, many overlapping each other and the main phase, its intensities scrambled.
  Generate the impurity's declared peaks from its cell with a short script, tying
  the widths to shared variables if the formula grammar allows. Over 12 pinned seeds
  record the main phase's z-scores, the impurity's cell, the fit time and the number
  of lines declared. If the first acceptance row passes at a cost a user would
  accept, ship the generator (or the recipe) with a manual page, and close this WP
  with the remaining tasks struck. *Measured 2026-11-30: fails on both cells; see
  § What stopped declared peaks.*
- [x] If not, say what stopped it. Then list every reader of the mode and of
  `mode_fixed`, and how the Pawley block sizes when only some phases own one.
- [x] **The surface and the stored format**, as a brief to the maintainer: a field
  on `Phase` against a per-phase map on `fit`; the `project.json` and history-node
  change; the schema version. No code before the ruling. *Drafted 2026-11-30;
  ruled 2026-12-02 (A), recorded in § The surface.*
- [x] The forward model, the analytic Jacobian, the Pawley block, `mode_fixed`, the
  statistics' reflection count and `PAWLEY_OVERLAP_UNRESOLVED`, each per phase.
  `tests/test_cross_backend.py` gains a mixed-mode config. *Done 2026-12-02:
  `CompiledPhase.mode`, read from `schemas.common.phase_modes`; config
  `pawley_mixed`; `tests/test_pawley_beside_rietveld.py`. A joint fit refuses a
  Pawley phase beside Rietveld ones (see the handover entry).*
- [x] QPA: a structure-free phase without a constant gets `None`, named in the
  report, and the other fractions are stated as relative among the structural
  phases. *Done 2026-12-02: `QuantitativePhaseAnalysis.structure_free_phases`, a
  subset of `unmeasured_phases`.*
- [x] Read Scarlett & Madsen (2006) and check the calibration equation against it.
  Done 2026-11-30: eqs. 1, 6 and 9 as above; the protocol and bias bounds moved into
  the reference value.
- [x] **PONKCS**: a calibration verb (a fit of a known mixture returns the phase's
  constant and its esd) and the constant on the phase. `optimize/qpa.py` uses it in
  place of Z·M·V. Validate against CPD sample 1 as above. *Done 2026-12-02:
  `Phase.intensities="extracted"`, `Refinement.extracted_phase` and
  `calibrate_cell_mass`; acceptance 2's TOPAS clause is met on four of eight
  mixtures (handover).* **Ruled by Yue, 2026-12-02: PONKCS lands now; acceptance
  2's TOPAS clause stays open.** The next step on that clause is a measurement of
  rietx's fluorite fraction against TOPAS's on the same protocol. Landed by #1969,
  which replaces #1950. **Ruled by Yue, 2026-12-02: (iii), the constant's share as a
  number beside the esd.** `weight_fraction_stderr` stays conditional on the constant,
  and `PhaseQuantity.weight_fraction_calibration_stderr` carries the constant's share
  (equation `corr-ponkcs-share`), on every measured phase of a fit holding a
  calibrated phase.
- [x] The equation and its source in the manual's Theory tab; `help.py` entries; a
  skill row; `rietx._audit` rows for anything new; the GUI's display of a per-phase
  mode (`gui/CLAUDE.md`). *Partly done 2026-12-02 for the Pawley phase: equation
  `fm-pawley-mixed`, the reference rows, and a skill row in `abstention.md`. No
  `help.py` arm covers a `Phase` field, and nothing new is an audit row. Open: the
  PONKCS equation, and the GUI display, which is a visual question for the
  maintainer.* *The GUI display moved to WP-2393 on 2026-12-19.* *PONKCS 2026-12-02: equation `corr-ponkcs`, the reference
  section, contract notes, two skill rows; still no `help.py` arm and no audit row.*
  *Done 2026-12-19: five existing help entries that the Pawley phase and PONKCS had
  left wrong or incomplete now describe them (handover entry). The
  `MICROABSORPTION_SKIPPED` audit row's evidence stays with WP-2073, whose
  `### Inherited` already holds it.*
- [x] **Report the spread, then close.** Ruled by Yue 2026-12-22 ("go on all", on option (b)
  of the third 2026-12-20 entry's brief): the TOPAS clause is reported with no pass bar.
  The acceptance run prints rietx's fluorite-to-zincite ratio beside TOPAS's, KoalaRiet's
  and SR5's, as a spread.
- [x] **Acceptance 2's TOPAS clause**, closed by the ruling above with the cause not found.
  Find what raises fluorite's Biso in the
  mixtures above its pure-phase value (2026-12-04 entry, *Next* (3)), and correct
  it if it is a modelling gap. The hold of Biso at pure-phase values is settled
  against (2026-12-19 entry). *2026-12-20: background, cross-phase correlation,
  overlap bias, {111} texture and the 111 line alone ruled out; the excess sits
  in a few of fluorite's reflections (second 2026-12-20 entry) A Pawley comparison puts the difference in the data,
  with no structure model, and the position terms are ruled out (third 2026-12-20
  entry, which carries a brief on rewording the clause).*

## Acceptance

1. **Synthetic** (verification). Over 12 pinned seeds, the main phase's structure
   and both cells have a mean z-score under 0.5 in size. The same fit with the
   impurity as a wrong structure misses the truth, and the fixture is built so that
   it does: enough of the impurity's lines overlap the main phase's.
2. **CPD sample 1** (validation, development data; Scarlett & Madsen's protocol).
   Corundum by PONKCS, extracted and calibrated on 1e with zincite as the
   standard, measured on all eight mixtures. Each phase's mismatch against the
   weighing in wt% is reported beside the all-Rietveld mismatch and lies inside the
   participants' spread. Each bias is reported beside TOPAS's in the paper, with no pass
   bar: about ±0.35 wt% for the hkl phase (Fig. 4), and −0.45 to +0.6 wt% for a peaks
   phase (Fig. 5). Ruled by Yue, 2026-12-22, amending his 2026-12-02 ruling that the
   clause stay open, unloosened. Corundum lies inside ±0.35 wt% on four of eight
   mixtures; the excess follows fluorite's Rietveld fraction.
   The test keeps refining every Biso: settled by Claude under DESIGN-RULES
   Rule 2 and the protocol-adoption convention, 2026-12-19 (handover entry).

```sh
.venv/bin/python -m pytest tests/test_acceptance_qpa_roundrobin.py tests/test_cross_backend.py
.venv/bin/python -m ruff check src tests examples
```

## References

- Scarlett, N. V. Y. & Madsen, I. C. (2006). *Powder Diffr.* 21, 278-284.
- Stinton, G. W. & Evans, J. S. O. (2007). *J. Appl. Cryst.* 40, 87-95.
- Pawley, G. S. (1981). *J. Appl. Cryst.* 14, 357-361.
- Hill, R. J. & Howard, C. J. (1987). *J. Appl. Cryst.* 20, 467-474.
- Madsen, I. C., Scarlett, N. V. Y., Cranswick, L. M. D. & Lwin, T. (2001).
  *J. Appl. Cryst.* 34, 409-426.
- WP-2108 (the holder as declared peaks), WP-1103 (declared peaks), WP-2062 (the
  structure-free default), WP-0304 (Hill-Howard QPA).

## Handover log

- **2026-12-22** — The acceptance test now prints how fluorite compares with zincite in
  rietx and in three published programs, on the five mixtures where every phase is 13 wt %
  or more. rietx reads the highest of the four, at 1.4 to 4.7 % over the weighed ratio. The
  manual's validation page carries the same table. Nothing passes or fails on it, as Yue
  ruled, and this WP closes.

  *Done*: `PUBLISHED_FL_ZN` and `_fl_zn_report` in `tests/test_acceptance_qpa_roundrobin.py`,
  printed by the PONKCS test (`pytest -s`); the matrix row and `docs/VALIDATION.md`; a table
  in `switching/validation.md`.

  *Measured* (Windows x64, `[dev]` venv, Python 3.12, numpy; PONKCS arm, dispersion on).
  **CPD sample 1 is development data.**

  | Program | 1d | 1e | 1f | 1g | 1h |
  |---|---|---|---|---|---|
  | rietx | 1.016 | 1.021 | 1.047 | 1.014 | 1.026 |
  | TOPAS | | 0.9986 | | | |
  | KoalaRiet | 1.004 | 1.010 | 1.004 | 1.005 | 1.011 |
  | SR5 | 0.978-0.998 over the five | | | | |

  The published values are `2321-probe/RESULTS.md`'s, which names the table each comes from.
  The papers were not opened again. The third 2026-12-20 entry's brief gave rietx's range on
  1d-1h as 1.016-1.030. That range leaves 1f out: the all-Rietveld table has it at 1.048, and
  it is 1.047 here. The ruling asks for no bar, so the wider range does not touch it.

  *Closed with a question open.* Why fluorite's Biso rises in the mixtures is not known, and
  the last entries place it in the measured intensities. No rietx change is waiting on it.

- **2026-12-20 (third session; ghostshift runner; PR #2420, measurement only)** —
  Fluorite's measured intensities differ between its pure pattern and the
  four mixtures, and fluorite's Biso absorbs that difference. A comparison
  that uses no structure model shows it: fluorite fitted by Pawley gives line
  intensities that differ from the pure pattern's by up to 11 % a line, the
  same way in all four mixtures. So no change to rietx's fluorite model can
  remove the Biso rise. It is a property of the data, its physical cause is
  still unknown, and it is not texture. The instrument's position terms are
  not the cause either. No rietx defect was found, and the TOPAS clause
  stays open.

  *Premises checked.* The 2026-12-20 second entry's numbers stand as read
  (pure Ca 0.529(49) Å²; mixtures Ca 0.608-0.638; `fl/zn` 1.016-1.030). The
  2026-12-19 ruling (keep refining every Biso) is unchanged.

  *Measured* (darwin/arm64, `[dev]` venv, Python 3.12, numpy with the
  compiled tier, tree `6ae3f6652`, a machine shared with another runner; each
  fit about 11 s, so none went through the serial queue). Tables in
  `2321-probe/RESULTS.md` § The three next measurements;
  `2321-probe/biso_next.py` reproduces each. Every fit was plotted and looked
  at, with zooms on fluorite's 111, 220, 331 and 422. **CPD sample 1 is
  development data.**
  - (1) Each phase's per-reflection obs/calc, every Biso held at its own
    pure value, mixture over pure. The reflection-to-reflection scatter is
    sample-wide: χ²/dof 2.9-4.4 for corundum, 3.6-13.9 for zincite, 5.8-9.3
    for fluorite, with counting esds only. The smooth part a Biso absorbs is
    fluorite's alone: ΔB +0.025 to +0.068 Å² (1.3-4.3 esd, all four
    positive), against zincite's −0.018 to −0.096 and corundum's −0.12 to
    +0.009. With all three phases' Biso held, `fl/zn` is 0.999-1.014.
  - (2) Fluorite as a Pawley phase beside Rietveld corundum and zincite,
    each mixture's extracted intensities over the pure pattern's. 111 reads
    +4.1 to +4.9 %, 440 +6 to +11 %, 422 −3.4 to −4.1 %, 533 −6 to −11 %.
    The four mixtures agree with each other to an rms of 1.6 % and differ
    from the pure pattern by an rms of 4.2 %. 220 and 440 lie along one
    direction yet differ by 6.5 %, about three mixture-to-mixture sd, so a
    texture model cannot produce the pattern. Rules out a structure-model
    cause and preferred orientation.
  - (3) Zero shift, specimen displacement and axial divergence held at the
    pure fit's values (−0.0404°, −0.0768 mm, S/L 0.0375): Ca 0.617-0.629 Å²,
    `fl/zn` 1.014-1.031, both within 0.02 of the free fits. 1h's Rwp rises
    0.121 → 0.173, since its peaks sit about 0.03° higher than the pure
    mount's height puts them. The derivative-shaped residual at 111 stays.
    Ruled out.

  *Not done.* No package code changed, so no test was added and no suite
  ran. `/code-review` was not run: the only code is the probe script under
  `docs/wp/`, which nothing imports, and the time box had run out. The
  branch is docs-only (planning set).

  *For Yue: the TOPAS clause* (a brief; nothing waits on it this week).
  1. **Source.** Acceptance 2's TOPAS clause, which Yue's 2026-12-02 ruling
     kept open. The question of rewording it was raised by Claude in Yue's
     2026-12-19 session. Today's three measurements, by a ghostshift runner,
     change its evidence.
  2. **The decision.** Whether the clause stays open as a search for a
     modelling gap, or is reworded. It goes to Yue because any rewording
     amends his ruling.
  3. **Why it matters.** The clause asks rietx's PONKCS fractions on CPD
     sample 1 to match TOPAS's published bias, about ±0.35 wt % for
     corundum. rietx meets it on four of eight mixtures. The misses follow
     fluorite's Biso, which refines 0.08-0.11 Å² above the pure pattern's
     value in the mixtures. Today shows that the difference sits in the
     measured intensities, with no structure model involved. So no rietx
     change can be judged against the clause, and the WP stays open for a
     bar no correct code is sure to meet. A user sees nothing wrong: the PONKCS
     fractions lie within 0.8 wt % of the weighing and carry esds of
     0.2-0.4 wt %. Importance: minor.
  4. **Aim.** An acceptance row that a correct package meets, serving the
     validation record (DESIGN-RULES Rule 2).
  5. **Options.** (a) Keep the clause and keep searching. What is left to
     try is a specimen question (extinction, graininess in the pure
     specimen), with no rietx change at the end of it. Free to undo.
     (b) Reword it to report rietx's ratio beside the three published
     programs' as an envelope, with no pass bar: TOPAS `fl/zn` 0.9986 on 1e,
     KoalaRiet 1.004-1.011 and SR5 0.978-0.998 on 1d-1h, against rietx's
     1.016-1.030. The WP then closes. Free to undo. (c) Record the clause as
     not met, with today's explanation, and close the WP. Dropped: holding
     the Biso at pure values, settled against on 2026-12-19.
  6. **Practice.** The project's convention says a comparison with another
     program verifies only under that program's protocol, and TOPAS's Biso
     protocol is not stated (2026-12-19 entry). Where references disagree,
     the convention treats them as an envelope and reports the spread
     (WP-1306, WP-1996). No program's documentation was searched for this
     brief.
  7. **Recommendation.** Lean (b). The crux is whether any measurement can
     close the clause, and today says no rietx measurement can: the gap is
     in the data, and the protocol it would be judged under is unknown. (a)
     loses there, since its remaining paths end in a fact about specimens.
     (c) loses to (b) because it records a pass bar it knows cannot be
     judged. *Would flip it:* a source stating TOPAS's Biso protocol for
     these phases, or a measurement showing the pure fluorite pattern is
     defective, which would make the mixtures' Biso the better value.

  Next, in order, none needing a ruling: (1) Yue's answer on the clause
  above. (2) If it stays open: read a sourced room-temperature CaF₂ Biso
  (single-crystal or neutron, through the paper-reader skill) and compare it
  with both the pure (Ca 0.529) and the mixture (0.61-0.64) values. That
  says which specimen's intensities are the odd ones. (3) Pawley-compare
  zincite's mixtures against its pure pattern the same way. Its per-reflection table
  (measurement 1) suggests its scatter is the same kind, and its χ²/dof of 3.6-13.9 is as
  large as fluorite's.

- **2026-12-20 (second session; ghostshift runner; PR #2418, measurement only)** —
  Fluorite's displacement parameter rises in the mixtures because the mixture
  data hold something the model lacks, and fluorite's Biso is where it lands.
  The fitting protocol is not the cause: rebuilt with the pure-phase Biso,
  given counting noise and refitted the same way, the mixtures give the pure
  value back. The background and the other two phases' parameters are not the
  cause either. The excess sits in a few of fluorite's own reflections and is
  not a smooth function of angle, so it is not a thermal effect. Its physical
  cause is still not found, and the TOPAS clause stays open.

  *Premises checked.* The pure-phase fit and the four major mixtures reproduce
  the 2026-12-04 numbers: pure Ca 0.529(49), F 0.726(86) Å²; mixtures Ca
  0.608-0.638, F 0.760-0.810, Zn 0.621-0.628; `fl/zn` (fluorite's fraction
  over zincite's, over the weighed ratio) 1.016-1.030. The 2026-12-19 ruling
  (keep refining every Biso) stands, and nothing here was tuned to it.

  *Measured* (darwin/arm64, `[dev]` venv, Python 3.12, numpy with the compiled
  tier, a machine shared with another runner; tree `3f33e4f74`). All tables
  are in `2321-probe/RESULTS.md` § Why fluorite's Biso rises, and
  `2321-probe/biso_rise.py` reproduces each one. Every refinement was plotted
  and looked at, with zooms on fluorite's 111, 220 and 422 lines. **CPD sample
  1 is development data.**
  - Background: the screen that measures how much of a column the background
    could imitate gives fluorite's Ca Biso 0.062-0.069 in the mixtures and
    0.058 pure. The warning level is 0.25. Ruled out.
  - Correlations: fluorite's Ca Biso correlates most with its own scale (ρ
    0.56-0.58 mixed, 0.53 pure), then its own Lorentzian strain and size
    (|ρ| 0.26-0.33). No corundum or zincite parameter is in its top six.
    Ruled out.
  - Peak overlap with a correct model: five synthetic refits (1e three noise
    seeds, 1g two) return Ca 0.521-0.545 and F 0.650-0.750 against 0.529 and
    0.726 put in. Ruled out as a bias of the fit itself.
  - Per-reflection obs/calc with fluorite's Biso held at the pure value: 111
    reads 1.021-1.029 (±0.005) on all four mixtures and 1.000 pure; 331, 422
    and 533 read 0.91-0.985; 440, 531 and 620 read near 1. The equivalent
    missing Biso is 0.06-0.15 Å² (±0.03) mixed and −0.002(19) pure.
  - Texture on {111}, fluorite's cleavage: a March-Dollase block along [111]
    refines to r 1.000 on 1d and 0.92(9) on 1e, and moves Ca by ≤ 0.011.
    Ruled out. (Started at r = 0.9: at r = 1 a cubic phase's March-Dollase
    column is exactly zero, so a stage starting there never moves it.)
  - 111 alone: cutting 27.6-29.0° leaves the mixtures' Ca at 0.603-0.639
    and moves `fl/zn` by ≤ 0.007. It raises the pure fit's Ca to 0.558(55).
    So the pure pattern's own 111 pulls its Biso down by 0.03 Å², a third of
    the gap.
  - Suortti roughness: degenerate with Biso on the pure pattern (ρ 0.95, esd
    0.27 Å²), at its identity on 1e. Uninformative.

  *Not done.* No code changed, so no test was added and no suite ran. CI's
  Vale step and `tests.reader_output` ran (PR body). `/code-review` was not
  run: the only code is the probe script under `docs/wp/`, which nothing
  imports, and the shift's time box had run out.

  Next, in order: (1) the same per-reflection table for zincite and corundum
  on the same fits. If their high-angle lines fall the same way, the cause is
  specimen-wide and fluorite only shows it most; if not, it is fluorite's
  own. (2) A Le Bail or Pawley extraction of fluorite's intensities on 1d,
  compared with the pure pattern's, which takes the structure model out of
  the comparison. (3) The derivative-shaped residual at 111 and 220, present
  pure and mixed, points at a peak-position or asymmetry misfit; fit the
  mixtures with the instrument's zero, displacement and axial terms held at
  the pure-phase fit's values. None of these needs a ruling. Whether the TOPAS
  clause should be reworded stays Yue's (2026-12-19 entry).

- **2026-12-20 (ghostshift runner; PR #2396)** — The package's own
  explanations of a fit's fields now describe a fit holding a Pawley phase or a
  phase with a calibrated cell mass. Before this, asking rietx what a mixed fit's
  weight fractions meant returned text written for an all-Rietveld fit, which
  said nothing about the phase whose fraction was missing. Task 8 is done. What
  remains open is acceptance 2's TOPAS clause, now a task of its own.

  *Premises checked.* The triage read task 8 as "the equation in the manual's
  Theory tab plus help entries". The equations were already on main:
  `fm-pawley-mixed` (forward model), `corr-ponkcs` and `corr-ponkcs-share`
  (corrections). Eq. `corr-ponkcs` was re-derived from eq. `corr-qpa` for the
  pair and matches Scarlett & Madsen's eq. 9, and the share's derivative matches
  `calibration_shares`. The Biso ruling (the 2026-12-19 entry below) is unchanged.
  No `help.py` arm covers a `Phase` or `PhaseQuantity` field, as the 2026-12-02
  entries found; a new arm would be a new surface and was not added.

  *Done.* Five existing entries in `help.py` predated the Pawley phase and PONKCS
  and are corrected. `RefinementResult.mode` says a `rietveld` fit can hold a
  `pawley` or `extracted` phase and still reads `rietveld`, with an anchor to the
  Theory section. `RefinementResult.qpa` names `structure_free_phases`, the
  relative fractions, the calibrated cell mass and the calibration share.
  `RefinementResult.phase_agreement` says a Pawley phase has no row.
  `RefinementResult.y_background_esd` says it is present whenever Pawley
  intensities refine, a mixed fit included (it said "outside a Pawley fit,
  `None`"). `MICROABSORPTION_SKIPPED` names the Pawley phase and the calibrated
  phase as causes. Each claim was measured on the mixed LaB6 + Si fit of
  `tests/test_pawley_beside_rietveld.py`: `mode` `rietveld`, `y_background_esd`
  present, `phase_agreement` Si only, LaB6's fraction `None` and listed in
  `structure_free_phases`.

  *Not done, deliberately.* The `MICROABSORPTION_SKIPPED` audit row's evidence
  still names two causes; WP-2073's `### Inherited` holds that edit. No release
  note: a corrected help text is no break, no moved number and no addition.

  *Measured* (win32, Windows 11, `[dev]` venv, Python 3.12.16, a machine shared
  with another shift). Fast suite through the serial queue on `571e2a0d0`:
  18898 passed, 608 skipped, 31 xfailed in 943 s. No test was added, so the
  branch moves no count; no baseline ran on main (`tests/CLAUDE.md` § Running).
  `tests/test_help.py` alone, its anchors checked against the built manual: 41
  passed. `tests.reader_output`: exit 0, unchanged against the merge-base
  `6ebd019f7`. CI's Vale steps: 0 errors. `/code-review high` on PR #2396: no
  findings. A first run with `--fix` read another branch's diff and changed
  nothing here, so it was discarded. The generality judge was not dispatched:
  `_audit.py` is untouched and nothing added is a heuristic.

  Next: the new task, what raises fluorite's Biso in the mixtures. Overlap with
  the other phases' peaks and an angle-dependent absorption effect Brindley's
  model lacks are the two candidates the 2026-12-04 entry named. Whether the
  TOPAS clause should be reworded is Yue's (the entry below).

- **2026-12-19 (Yue's session; docs only)** — The 2026-12-04 decision is
  settled as (a): the PONKCS acceptance test keeps refining every Biso, and the
  TOPAS clause stays open. *Settled by Claude under DESIGN-RULES Rule 2 and the
  protocol-adoption convention* (project `CLAUDE.md` § Conventions). A
  comparison with another program verifies only under the same protocol. TOPAS's
  treatment of fluorite's and zincite's Biso is stated nowhere. Scarlett & Madsen
  (2006), Example 1 (pp. 3-5 of the PDF), names the phases' roles, the Table I
  scales and eq. 9, and says nothing on thermal parameters. Madsen et al. (2001)
  § 4.3(a) calls zero, unrefined thermal parameters an operator error, and gives
  no rule for holding them at measured values. Both were re-read today. So the
  hold adopts no known protocol, and its gain from four to seven mixtures of eight
  measures drift. A blind `decision-check` agent picked (a) independently, as a
  clear call. It added three points against (b). The hold was the best of three
  arms tried on development data. The suite's one existing hold (brucite's H) has
  a physical reason, and this one has none. And holding Biso in the PONKCS test
  alone would split acceptance 2's comparison with the all-Rietveld fits across
  two protocols. *Would flip it:* a physical cause for fluorite's Biso rise in
  the mixtures, corrected; or a source stating that TOPAS held these Biso values.
  *Noted, not proposed:* with TOPAS's protocol unstated, the TOPAS clause may not
  be closable by measurement. Rewording it would amend Yue's 2026-12-02 ruling,
  so it is his. Next: what raises fluorite's Biso in a mixture, as the
  2026-12-04 entry left it.

- **2026-12-04 (ghostshift runner; PR #2012, measurement and diagnosis only)** —
  The fluorite excess that keeps PONKCS corundum outside TOPAS's ±0.35 wt % band
  is no code defect. It sits in fluorite's displacement parameters, which the
  round-robin protocol refines on every mixture. There they land 0.03-0.20 Å²
  above the value fluorite's own pure pattern gives, and fluorite's scale rises
  with them. So rietx reads fluorite 1-5 % high against zincite, where TOPAS's 1e
  fit reads it 0.1 % low. Holding zincite's and fluorite's Biso at their
  pure-phase values brings corundum inside ±0.35 on seven of eight mixtures
  instead of four. 1h stays outside at −0.52 ± 0.34 wt %, and the paper's Fig. 4
  has no 1h point for any phase. That hold would move acceptance numbers, so it is
  not landed: it waits for the maintainer's ruling below. Peak windows,
  background terms, surface roughness, the Brindley correction and anisotropic
  strain are ruled out by measurement. Why the mixtures raise fluorite's Biso is
  not established.

  *Correction to the 2026-12-02 entries.* Fluorite does not read high in the
  all-Rietveld arm. Its bias there is −0.52 to +0.39 wt % with dispersion on,
  while zincite reads 0.6-1.4 low on 1c-1h and corundum 0.8-1.2 high on 1d-1h.
  What reads high in both arms is fluorite **against zincite**. PONKCS pins
  corundum to zincite through the calibration, so there the ratio's excess lands
  on fluorite.

  *Measured* (darwin/arm64, `[dev]` venv, numpy, a machine shared with other
  sessions). `docs/wp/2321-probe/RESULTS.md` has every table, and
  `fluorite_bias.py` beside it reproduces each one. **CPD sample 1 is development
  data.** The comparison quantity is `fl/zn`: fluorite's weight fraction over
  zincite's, divided by the weighed ratio. It needs no corundum, so TOPAS's
  Table I gives it. TOPAS on 1e (Scarlett & Madsen 2006, Table I): 0.9986.
  KoalaRiet, the organisers' fit on their own data (Madsen et al. 2001, Table 1):
  1.004-1.011 on 1d-1h. rietx under the suite's protocol: 1.016-1.048 on 1d-1h,
  mean 1.028, and 1.028 on 1e. Each lever below is one change to that protocol,
  given as the mean over 1d-1h, where all three phases are 13 wt % or more:

  | Change | mean `fl/zn` |
  |---|---|
  | none | 1.028 |
  | fluorite's Biso held at its pure-phase value (Ca 0.529, F 0.726 Å²) | 1.008 |
  | every Biso held at its phase's pure-phase value | 1.009 |
  | corundum's and zincite's held, fluorite's free | 1.029 |
  | fluorite scattering as Ca²⁺ and F⁻ | 1.013 |
  | Zn f′ = −1.612 (ITC, recalled; rietx's table gives −1.546) | 1.023 |
  | any one of the eight changes ruled out below | 1.026-1.029 |

  Pure-phase Biso, same instrument and plan: corundum Al 0.314(36), O 0.202(57);
  zincite Zn 0.615(28), O 0.441(116); fluorite Ca 0.529(49), F 0.726(86) Å².
  The 1d-1h mixtures refine fluorite's Ca to 0.61-0.73 and F to 0.76-0.87, above the
  pure value every time. Ca sits 1.3-2.2 times the mixture fit's own esd above
  it, F 0.3-1.0 times. Zincite's
  Zn stays at 0.62-0.63. With the other two phases' Biso held, fluorite's still
  refines to the same 0.61-0.73, so the shift is fluorite's own.

  PONKCS corundum, measured − weighed, wt % (esd from the scales):

  | Protocol | 1a | 1b | 1c | 1d | 1e | 1f | 1g | 1h | inside ±0.35 |
  |---|---|---|---|---|---|---|---|---|---|
  | as in the test | +0.27 (0.31) | −0.56 (0.25) | −0.02 (0.33) | +0.19 (0.32) | −0.36 (0.34) | −0.42 (0.32) | −0.30 (0.30) | −0.66 (0.37) | 4 of 8 |
  | zincite's and fluorite's Biso held at pure-phase values | +0.27 (0.31) | −0.32 (0.16) | −0.04 (0.32) | +0.27 (0.32) | −0.23 (0.29) | −0.30 (0.31) | −0.20 (0.28) | −0.52 (0.34) | 7 of 8 |

  Fluorite and zincite under the hold, and the two single-lever arms (fluorite's
  Biso alone: 6 of 8; ionic fluorite: 6 of 8), are in `RESULTS.md`. Every phase
  stays inside the participants' spread in every arm.

  *Ruled out*, by what each moved `fl/zn` on 1d-1h. Closing-stage
  windows dropping 1e-5 of each peak instead of 1e-3, twelve background terms
  instead of six, refined Suortti roughness (it returns to the identity), a true
  Voigt shape, a 20-150° range, polarisation K = 0.5 instead of the
  monochromator's 0.556, and Stephens strain on zincite or on fluorite (both
  blocks refine to near zero): each leaves the mean between 1.026 and 1.029. The
  Brindley correction at the CPD's particle sizes (28, 1.4 and 3.6 µm) puts
  fluorite 1.8-3.4 wt % *higher* on 1d-1h, the wrong way. That is the
  overcorrection Madsen et al. (2001, § 6.4) report.

  *Decision for the maintainer.* **The decision:** whether the PONKCS acceptance
  test holds zincite's and fluorite's Biso at the values their pure-phase
  patterns give. It goes to you because it moves an acceptance number (the
  runner brief's rule) and rests on a protocol choice no source here settles.
  **Why it matters:** the test refines every Biso, as the round-robin suite
  does. A displacement parameter and the phase's scale trade against each other,
  since both set how much intensity the phase draws at high angle. On the
  mixtures fluorite's Biso drifts up, so its fraction drifts up by 0.1-0.5 wt %
  and corundum's down. A user running PONKCS on a similar mixture would see the
  calibrated phase off by up to 0.7 wt %, against an esd near 0.3. Moderate.
  **Aim:** an acceptance row that says whether rietx's PONKCS matches TOPAS's
  on the data the method was published on, for the developers deciding whether
  it is done. **Options.** (a) Do nothing: the clause stays open with this diagnosis, and no
  number moves. (b) Hold the two phases' Biso in the acceptance test at the
  pure-phase values: corundum inside ±0.35 on 7 of 8 (measured above), the clause
  still unmet on 1h, and the docstring's PONKCS figures re-measured. Reversible.
  Dropped: holding at literature values (no checked source for CaF₂ or ZnO here).
  **Practice:** Madsen et al. (2001) and Scarlett et al. (2002) report what
  participants did and warn against unrealistic or unsupported thermal
  parameters; neither gives a rule for QPA. Scarlett & Madsen (2006) do not state
  whether TOPAS refined them. Searched: those three papers in the corpus; other
  sources not checked. **Recommendation, a lean: (a).** The crux is whether the
  hold corrects an error or relocates it. Fluorite's Biso moves only in the
  mixtures, for a reason not found, so whatever moves it is still in the model
  under the hold; the hold places its effect somewhere the weighing likes. It was
  also chosen after its numbers on development data were seen (DESIGN-RULES
  Rule 2). (b) loses there. Finding the cause of the shift, and a correction for
  it that brings fluorite's Biso back to its pure value, would flip this to (b)
  or better.

  *Review* (`/code-review high --fix`): six fixes taken, to quoted ranges and to
  the probe's handling of a missing esd. `RESULTS.md` now gives `fl/zn`'s esd,
  0.014-0.021 per mixture from the diagonal alone. One finding declined: the
  `range20` arm rebuilds the pattern without σ, harmless here because the `.prn`
  files carry none. The suite was not run, since the branch changes files under
  `docs/wp/` only.

  Next: (1) the ruling above. (2) If (b), one PR changes the PONKCS acceptance
  test and its docstring and re-measures all eight mixtures. (3) Either way, what
  moves fluorite's Biso in a mixture is the open question: overlap with the other
  phases' peaks, or an angle-dependent absorption effect Brindley's model lacks.
  (4) The GUI display of a per-phase mode is unchanged.

- **2026-12-02 (latest; ghostshift runner; PR #1969, replaces #1950)** —
  PONKCS reaches main by this PR. #1950 was stacked on #1948's branch,
  `wp2321-phase-intensities`. #1948 merged to main first (`b0f9d6ed9`), and #1950
  was then merged by mistake into that branch (`a28ea0eac`) rather than into main,
  so its 15 commits never reached main. This PR is that branch with `origin/main`
  merged in (a merge, no rebase), so its diff against main is exactly #1950's work
  plus this entry and its release notes. The merge was clean.

  *Ruling.* Ruled by Yue, 2026-12-02: PONKCS lands now; acceptance 2's TOPAS clause
  stays open. Recorded at task 7 and at acceptance 2. The next step on the clause is
  unchanged: measure rietx's fluorite fraction against TOPAS's on the same protocol.
  A second ruling the same day settled the constant's esd. **Ruled by Yue,
  2026-12-02: (iii), the constant's share as a number beside the esd.**
  `weight_fraction_stderr` is kept as built, conditional on the constant.

  *Done in this PR: the constant's share.* `PhaseQuantity.weight_fraction_calibration_stderr`
  is the esd a fraction takes from a calibrated cell mass. `optimize.qpa.calibration_shares`
  computes it from ∂W_p/∂c_α = (W_α/c_α)(δ_pα − W_p): W_α(1 − W_α)·σ(c)/c on the
  calibrated phase and W_α·W_p·σ(c)/c on each other phase, separate calibrations
  added in quadrature. The name was settled by Claude (the 2026-11-23 API-naming
  ruling, DESIGN-RULES Rule 5's convention test): every esd field in rietx is
  `<quantity>_stderr`, and the qualifier says which part of the fraction's esd it is.
  **Which phases carry it, settled by Claude on DESIGN-RULES Rule 4 (an unmeasured
  value is `None`, never a default that reads as an answer):** every measured phase
  of a fit holding a measured calibrated phase. The constant reaches each fraction
  through the sum, so a `None` on zincite would read as "the constant does not reach
  this fraction", which is false. The alternative, the calibrated phase alone, matches
  the ruling's first wording and hides zincite's 0.15-0.27 wt % share on 1e-1h. It
  is `None` on every phase when no calibrated phase is measured, and when any
  calibration recorded no esd, since a share that left a constant out would read as
  the whole of it. Writer: `compute_qpa`, the only `PhaseQuantity` constructor. The
  Theory tab has the equation, `reference/qpa.md` the row and a paragraph, the 0.63
  contract note a line, and the text summary prints the share beside the esd. Tests:
  `_assert_calibration_share` in `tests/test_ponkcs.py` pins it on two synthetic
  LaB6 + Si mixtures against the hand formula (rtol 1e-12) and against a central
  difference of W in the constant (rtol 1e-6);
  `test_the_calibration_share_is_present_exactly_where_a_constant_is_measured` pins
  the `None` cases, `test_two_calibrations_add_in_quadrature` the sum over two
  constants, and `test_the_share_needs_no_scale_covariance` a fit without scale esds.
  Two constants calibrated in one fit share its esds, so the quadrature sum is then
  an approximation; the docstring and the Theory tab say so. The text summary prints
  "W ± σ from the scales; ± σ_c more from the cell-mass calibration, not added".
  A fresh reviewer judged the change blind: not junk, the propagation and the
  every-phase choice right, and three gaps (the printed line's wording, the
  correlation caveat, two untested paths), each fixed here.
  Measured on CPD sample 1 (corundum calibrated on 1e, σ(c)/c = 1.8 %): corundum's
  share is 0.35-0.45 wt % on 1e-1h, beside its 0.30-0.37 wt % esd from the scales;
  zincite's 0.15-0.27 and fluorite's 0.09-0.30 there. The WP-2073 forward note for this
  field is removed.

  *Release notes.* #1950 staged no fragment. This PR adds `1969.new.md` for
  PONKCS. It also corrects the 0.63 bullet in `schema063.files-that-change.md`,
  which said a structure file is unchanged: every phase a structure file writes now
  carries `intensities` (#1948) and `extracted_intensities` (this PR), as
  `"structure"` and `null` by default, and 1.13.0 forbids unknown keys. #1948's
  own feature still has no `New` bullet.

  *Measured on the merged tree* (darwin/arm64, `[dev]` venv, numpy). #1950's CPD
  sample-1 numbers reproduce to the printed digit: ZM = 781.6 ± 14.2 from 62
  reflections; PONKCS bias RMS 0.37 wt %, worst 0.78 (1h fluorite), corundum −0.27 to
  +0.66 and inside ±0.35 on four of eight; all-Rietveld RMS 0.69, worst 1.37 (1f
  zincite); corundum/zincite over the weighed ratio 0.985-1.026 on 1c-1h. Fast suite
  through the serial queue, on `51dd75919`: 16609 passed, 480 skipped, 31 xfailed. No
  baseline was run on main (tests/CLAUDE.md § Running), and #1950's counts were taken
  on a base without main's later commits, so they do not subtract; this PR's tests over
  #1950's are three, all in `tests/test_ponkcs.py` (22 there). The slow
  `test_sample1_ponkcs_calibrated_on_1e_measures_every_mixture` passes.
  `tests.reader_output` is unchanged against main, `tests.audit_delta` changes no row.

- **2026-12-02 (later; ghostshift runner; PR #1950, stacked on #1948, held for the maintainer's merge)** —
  A phase with no known structure can now carry a weight fraction, by PONKCS
  (Scarlett & Madsen 2006). Its intensities are extracted once by Pawley, held as a
  table of |F|², and scaled as one entity. One fit of a weighed mixture with a
  standard of known structure calibrates the phase's cell mass, with an esd. Every
  later mixture is then an ordinary Rietveld fit, and the phase gets a fraction. On
  the CPD sample-1 round robin, corundum calibrated this way on 1e measures all eight
  mixtures to within 0.8 wt % of the weighing, better than rietx's own all-Rietveld
  fit of the same data. The PR adds to a stored format and a default output (the QPA
  table), inside project format 1.7 and schema 0.63, which #1948 already bumps, so the
  lead holds it for the maintainer.

  *Done.* Task 7. `Phase.intensities` gains `"extracted"`, with the held table in
  `Phase.extracted_intensities` (`ExtractedIntensities`: `hkl`, `f_squared`, and the
  calibrated `cell_mass`, `cell_mass_stderr` and `calibration`). The table is each
  refined Pawley intensity divided by the phase's scale and by m·Lp·A·R on line 0
  (`CompiledModel.rietveld_factor`), so the held phase redraws the extracting fit to
  1e-9. It compiles as a Rietveld phase whose |F|² is the table (`CompiledPhase.f2_table`),
  so every Jacobian branch, the cone and the covariance are untouched. Its atoms,
  rigid bodies, distortion modes, extinction and magnetic widths are force-fixed
  (`mode_fixed_path`); its scale, cell, widths and texture refine. Two verbs on
  `Refinement`: `extracted_phase(name)` after a fit with the phase as `"pawley"`, and
  `calibrate_cell_mass(name, standard=, weighed=)` → `CellMassCalibration`, the
  paper's eq. 9 (`optimize.qpa.calibrated_cell_mass`). The esd goes through the
  calibration fit's covariance of both scales, both cells and the standard's
  occupancies, by a finite-difference gradient; it is withheld if a blind row carries
  gradient. `compute_qpa` uses ZMV = cell_mass·V for a calibrated phase and records
  it in `PhaseQuantity.cell_mass_calibration`; an uncalibrated one joins
  `structure_free_phases`. Refused: an extracted phase in a Le Bail or Pawley fit, in a
  joint fit, on a TOF bank, with a magnetic model; a later fit whose range holds a
  reflection the table lacks (named). Task 8 in part: equation `corr-ponkcs` in the
  Theory tab, the `scarlett2006` bib entry, the PONKCS section of `reference/qpa.md`,
  rows in `reference/data.md`, two sentences in `concepts/fit.md`, the 0.63 and 1.7
  contract notes, two skill rows in `abstention.md` (one `(Measured: …)`), and the
  matrix row. New tests: `tests/test_ponkcs.py` (19) and the slow
  `test_sample1_ponkcs_calibrated_on_1e_measures_every_mixture` (27 s), with its
  row in `tests/validation_matrix.py`.

  *Measured* (darwin/arm64, `[dev,jax]` venv). CPD sample 1 under the suite's plan,
  dispersion declared on: ZM = 781.6 ± 14.2 on the table's scale, 62 reflections.
  Bias (weighed − measured) RMS 0.37 wt %, worst 0.78 (1h fluorite); corundum −0.27
  to +0.66, each within about 2 of its own esd (0.25-0.37 wt %). The all-Rietveld arm
  under the same protocol: RMS 0.69, worst 1.37. PONKCS corundum/zincite over the
  weighed ratio is 0.985-1.026 on 1c-1h; Rietveld's is 1.05-1.12. Every phase lies
  inside the participant spread. **Acceptance 2's TOPAS clause is not met**:
  corundum lies within ±0.35 wt % (paper Fig. 4) on four of eight mixtures. The
  excess follows fluorite, whose Rietveld fraction reads 0.2-0.8 wt % high in both
  arms; the PONKCS ratio to zincite is right. Dispersion off, the calibration inherits
  zincite's low Rietveld fraction: RMS 2.29, worst 4.43. Synthetic LaB6 + Si: the
  calibrated constant lands within 3 esd of LaB6's true cell mass.
  Fast suite on the final tree (serial queue): 16554 passed, 480 skipped, 31 xfailed. Against the base branch's run (16525 passed, 480 skipped) that is 29 more passes and no new skip: 19 in `tests/test_ponkcs.py`, nine per-claim checks of the new matrix row, and one other parametrized row. The added tests cost 13.2 s locally (`tests.added_test_times`). The full selection did not run, and main is not merged in: the PR is stacked on #1948's branch, so merging main would put main's commits in its diff.

  *Review* (`/code-review high --fix`, nine findings). Fixed: the copy dropped
  no extinction, so it would not load back from its own JSON; the texture blocks
  are dropped too, since the table already holds the specimen's texture and a kept
  block applied it twice; the table now leaves out reflections the Pawley block
  held off the data, whose intensities were never measured, and a later fit refuses
  a missing row that any emission line puts on its data; `calibrate_cell_mass`
  refuses unless both scales refined; the exchangeability scan and the GUI
  background band treat an extracted phase as force-fixed; the `phase_modes`
  refusal names a call that works. The CPD numbers above are re-measured after the
  fixes (64 → 62 reflections). Declined: passing the discarded subspace through
  the esd as `geometry()` does (the esd is withheld there instead, a narrower
  answer that is never wrong); and moving the manual's three-fit snippet into
  `examples/`, because the round-robin files carry no licence to ship
  (root CLAUDE.md, WP-1204), so the snippet stays a `no-exec` block and the slow
  acceptance test is the code that runs it.

  *Generality* (the `generality-review` judge on the src diff, before the fixes its
  item 2 and item 5 led to; condensed from its report by the author, verdicts and
  evidence kept, the author's answers after them):

  > **1. `extracted_phase`: a negative intensity stored as zero, with a UserWarning — holds.**
  > The case for the clamp is stronger, but only because the branch can barely be reached:
  > both extraction routes already keep intensities at or above zero, so the clamp decides
  > almost nothing. The stated cause does not match the code: `CompiledModel.pawley_bounds`
  > bounds every Pawley intensity at ≥ 0, and the Le Bail step partitions
  > `max(y_obs − y_bkg, 0)`, so the branch can be reached only by rounding at the bound.
  > Tier 1 (the schema refuses a negative), untested. The record is a warning only. Would
  > change the verdict: a route around `pawley_bounds` that returns a clearly negative
  > intensity; the clamp should then raise.
  >
  > **2. Off-data rows left out; `_extracted_f2` refuses a missing reflection on the data —
  > weak.** Sound first-kind arithmetic, but (i) the extraction's `on_data` uses the shifted
  > centre (`tt_bragg + _shift_est(...)`: zero shift, displacement, transparency) while the
  > refusal used the bare `refl.two_theta(cell, lam)`, so a reflection whose shifted centre
  > lies just outside the range end and whose Bragg centre lies just inside is dropped at
  > extraction and refused on a refit of the same pattern; and (ii) `cp.off_data` is set
  > only under `"pawley"`, so after a `mode="lebail"` fit every margin row is kept at its
  > partition value. Tier 1; the test covered a zero-shift cut under Pawley only. Would
  > change the verdict: both tests reading one position, plus refusing a Le Bail
  > extraction or computing `off_data` there, with a test using a nonzero zero shift next
  > to a range end.
  >
  > **3. The copy drops extinction, preferred orientation and texture — holds.** First kind:
  > the Pawley and Le Bail branches apply no March-Dollase correction, so the table already
  > carries the specimen's texture. One alternative, a block reset to identity so a later
  > specimen's texture difference can refine, draws the same pattern until freed. Tier 1,
  > tested. Would change the verdict: a program that keeps a PO block live on held
  > intensities by default.
  >
  > **4. `calibrate_cell_mass`: finite-difference esd, withheld on a blind row, refused
  > unless both scales moved — holds.** First kind: the source set is the complete
  > dependency of eq. 9, the withholding is the "no esd rather than a small one" rule, the
  > refusal "a value that is not a measurement is the caller's". The WP-2230
  > estimable-combination route was weighed and declined. The 1e-6 step has no test
  > bounding its error against the closed-form gradient; the blind-row withholding and the
  > scale refusal are untested. Would change the verdict: a wrongly withheld esd, or a
  > finite-difference gradient off the analytic one by more than rounding.
  >
  > **5. Brindley skipped when a calibrated phase is present — holds.** Rietx cannot
  > compute the phase's attenuation. TOPAS takes a caller-supplied `phase_MAC` for a phase
  > without sites (practice.md:2185), a missing input here rather than a wrong action. But
  > the `MICROABSORPTION_SKIPPED` suggestion then read "Supply particle_radius_um on every
  > phase, and use a wavelength inside the attenuation tables", which fixes neither cause,
  > and the audit row's evidence lists two causes where there are now three. Untested.
  >
  > **6. The constant's esd is not propagated into later weight-fraction esds — weak.**
  > Third kind (a reporting convention): both numbers exist and neither is combined, which
  > meets the third-kind answer. But "as the paper treats it" is not recorded in
  > practice.md, and the omitted part is about the size of the reported esd: 14.2/781.6 is
  > 1.8 % on ZM, about 0.45 wt % at W ≈ 0.5 against reported corundum esds of 0.25-0.37 wt
  > %. The constant's esd reaches the QPA row only as text inside
  > `PhaseQuantity.cell_mass_calibration`. Would change the verdict: a page showing the
  > paper treats the constant as exact, or a numeric field beside `weight_fraction_stderr`.

  Answers. Item 2: fixed. `_extracted_f2` now takes the compile's own `on_data` mask, the
  one a Pawley phase stores inverted as `off_data`, and `extracted_phase` refuses a Le Bail
  partition; `test_a_refit_of_the_extracting_data_is_never_refused` (four shift/edge
  cases) and `test_a_le_bail_partition_is_not_extracted` pin both. Item 5: the
  suggestion now names the calibrated phase as the cause; the audit row's evidence text
  is left for WP-2073's QPA-record pass, where this entry's forward note sends it. Item 6:
  the claim about the paper is withdrawn; the choice is kept as the third-kind answer
  (both numbers reported), and a numeric field for the constant's share is WP-2073's.
  Items 1 and 4's missing tests are not added in this PR: no route is known to reach item
  1's branch, and item 4's step against the closed-form gradient is a follow-up.

  *Deliberately not done.* (1) The constant's esd does not enter a later mixture's
  weight-fraction esd: it is an input shared by every mixture, and both numbers are
  reported (a reporting convention; see *Generality*, item 6). (2) No `help.py` entry: no arm
  covers a `Phase` field or `PhaseQuantity`. (3)
  Nothing new is an audit row: no diagnostic code, and the clip of a negative Pawley
  intensity to zero warns. (4) The GUI display (task 8's last item) is a visual
  question for the maintainer. (5) The peaks-phase variant (paper Fig. 5) is not built.

  *Gotchas.* The constant is meaningful only with the table it was calibrated
  against; `extracted_phase` writes a fresh table with `cell_mass=None`. A Brindley
  correction is skipped, with a reason, when a calibrated phase is present.
  Reader output (`tests.reader_output`) is unchanged against the merge-base for
  every fit without an extracted phase. A reader of a calibrated fit receives one new
  QPA field, `PhaseQuantity.cell_mass_calibration`, and `z` and `molar_mass` as
  `None` on that phase.

  Next: (1) the maintainer merges #1948, then this PR (its base is #1948's branch, so
  retarget it to main if #1948 merges first and GitHub does not). (2) Acceptance 2's TOPAS
  clause stays as written and unmet; it is not loosened. The fluorite bias it rests
  on belongs to the structural arm, so the next step there is a measurement of
  rietx's fluorite fraction against TOPAS's on the same protocol. (3) The GUI
  display of a per-phase mode.

- **2026-12-02 (ghostshift runner; PR #1948, held for the maintainer's merge)** —
  A fit can now carry one phase fitted by Pawley beside phases fitted from their
  structure. Set `Phase.intensities = "pawley"` and fit in Rietveld mode: that phase's
  intensities are refined one per reflection, its cell and widths refine with the rest,
  and the other phases keep their scales, coordinates and displacement parameters. The
  Pawley phase has no weight fraction, and the other fractions are relative among the
  phases fitted from a structure. PONKCS, which would give it a fraction, is not built
  yet. The PR changes a stored format (project format 1.7) and the schema (a line under
  0.63), so the lead holds it for the maintainer's merge.

  *Done.* The maintainer's ruling (A) is recorded in § The surface, with the field
  name settled by Claude at the maintainer's instruction. Tasks 4 and 5 landed.
  `schemas.common.phase_modes` states once which declaration wins, and each compiled
  phase carries its own mode (`CompiledPhase.mode`); `CompiledModel.mode` stays the
  fit's. The Pawley block gives a structural phase empty slices, so every per-phase
  loop over it keeps one slice a phase. The Le Bail seed partitions the data less the
  background and the structural phases' curve. `mode_fixed_path` takes the per-phase
  tuple and reads the phase off the path; every caller in `refine.py`, the GUI's plan
  panel and background view, and `identifiability.py` passes it. R_Bragg skips the
  Pawley phase, while its curve still shares the partition's denominator. The history
  records reflection states per phase, and a replay restores them whatever the fit's
  mode. The structural-path Jacobian branches in `least_squares.py` gate on the phase's
  mode (one line each, outside WP-2317's cone step and covariance). New: config
  `pawley_mixed` in `tests/test_cross_backend.py` (numpy, analytic and jax rows pass;
  torch not installed here), and `tests/test_pawley_beside_rietveld.py`, 9 tests:
  cells and the Si scale within 4 esd of the truth on a synthetic Cu LaB6 + Si
  pattern, force-fixing per phase, the QPA record, the history and a replay, the
  Le Bail refusal, the old-file read, the joint-fit refusal, and a report built on the mixed fit. Manual: equation
  `fm-pawley-mixed` in the Theory tab, rows in `reference/data.md` and
  `reference/qpa.md`, a paragraph in `concepts/fit.md`; skill row in
  `references/abstention.md`.

  *Review* (`/code-review high --fix`, nine findings). Fixed: the report's Le Bail
  gap flips each phase's mode with the model's (this branch had made it raise on every
  plain Rietveld fit); the report keeps the solved model whenever a Pawley block
  exists; `compare_rivals` refuses a fit with one; the GUI preview restores a
  Pawley phase's intensities in a Rietveld project; the reflection table and the
  CIF give a Pawley phase no F² and no composition; and `_same_objective` declines
  to rank two mixed attempts on S. Declined: that `parameters()` raises for a
  Pawley phase in a Le Bail project, because the declaration contradicts the fit
  and saying so early is the refusal's point; and `_twin`'s Le Bail-only copy,
  which the second fix makes unreachable for a mixed model.

  *Measured* (darwin/arm64, `[dev,jax]` venv). The fast suite did not run here: the machine's suite queue
  was held by two other runners' full suites for over 45 minutes, so CI's fast
  matrix is the gate. The 26 test files nearest the change ran instead (pawley,
  lebail, qpa, history, replay, sequential, multi, params surface, GUI preview
  and server, exporters, cross-backend, report layers, manual, audit table):
  1490 passed, 131 skipped, 1 failed. The failure was a tie refusal whose
  wording this branch had changed; main's wording is restored and that file
  reruns green.. The bit-identity
  goldens pass, slow rows included (15 passed), so the per-phase refactor moves
  no number of a fit without a Pawley phase. Reader output is unchanged against
  the merge-base. CI's fast suite then failed four tests that the nearby files did not
  reach (run 46801062188). The new Theory heading joined the `lebail_pawley` feature
  in `features.py`. The format pin in `test_project.py` moved to 1.7. The skill's
  `references/api.md` was regenerated. The mixed probe's
  Jacobian agrees with finite differences to 3e-3 relative, the bar the Pawley
  test already uses. One mixed fit of 4 250 points takes about half a second.

  *Deliberately not done.* (1) A joint fit refuses a Pawley phase beside Rietveld
  ones (`NotImplementedError`): `multi.py` keys its Pawley seed and block on the fit's
  mode in about 40 places. (2) `_final_compile` skips the fresh compile whenever a
  Pawley block exists, as it did for a Pawley fit, because the block's esds live on
  the solved model; a mixed fit therefore gets no `FROZEN_COMPILE_STALE` check.
  (3) `sequential._same_objective` cannot see a mixed fit's Pawley restraint rows,
  so it now declines to compare two mixed rungs on S at all. (4) A time-of-flight
  bank refuses the field. (5) No `help.py` arm covers a `Phase` field, and nothing
  new is an audit row. The generality judge was not dispatched: `_audit.py` is
  untouched, the new default reproduces the old behaviour, and which declaration
  wins is the maintainer's ruling, not a heuristic.

  *Gotchas.* `phase_modes` raises for a Pawley phase under `mode="lebail"`, so any
  caller that reaches it (`parameters(mode="lebail")` included) raises too. A replay
  of a mixed node lands about 2e-6 relative from the as-optimised Rwp, the usual
  staleness gap.

  Next: (1) PONKCS (task 7): a constant on the phase, a Pawley phase whose
  intensities are held at their extracted values while its scale refines, the
  calibration verb, and the CPD sample-1 validation the reference value names. It
  is a second stored-format change, so the field's name and shape go in the same
  brief style as task 3 if they are not settled by the API-naming ruling. (2) The
  GUI's display of a per-phase mode is a visual question for the maintainer
  (bring it at the next GUI review point). (3) The joint fit's mixed mode, if a
  case asks for it.

- **2026-11-30 (claimed in #1909)** — Task 1 measured: declared peaks do not
  carry a low-symmetry impurity. Over 12 pinned seeds fluorapatite's cell misses by about
  8.4 esd and the impurity's by 3-6, while fluorapatite's coordinates come back. The cause is
  the declared line's missing FCJ term: with axial divergence off, three seeds show no bias.
  One fit takes 6-16 min against 1-3 s for the same model with the impurity as a phase.
  Through `tie` the 348 formula ties alone take 38 min, because each call rebuilds the
  table. Tasks 2 and 3 are written above. Nothing in `src/` changed. The seeds, the bar and
  the tuning of the positive arm were pre-registered before the first fit. Two amendments
  were made before any pinned seed ran: the positive arm read in statistical esds, and the
  build through `parametric=`.
  Next: the maintainer's ruling on the surface (task 3), then task 4.

- **2026-11-30 (later)** — Read Scarlett & Madsen (2006) from the PDF, which the
  maintainer added to the library. The calibration equation the survey took from
  Bruker's slides matches the paper's eq. 6. The paper's Example 1 runs on the CPD
  sample-1 suite already in `tests/data/qarr/`, so the reference value now adopts
  its protocol: corundum the unknown, calibrated on 1e against zincite. The filing's
  own choice (zincite calibrated on 1g) had no source and is replaced. The paper's
  calibration also extracts corundum's intensities beside two Rietveld phases, so
  it is itself a mixed-mode fit. Its peaks phase maps onto declared peaks, so the
  first task now measures that route for PONKCS too. Numbers were read from page
  images with no checked conversion; the biases are read off plots.

- **2026-11-30** — Filed from a check of the features TOPAS, GSAS-II and FullProf
  offer against rietx's tree. No open WP owns it. WP-2108 owned the first case and
  closed on 2026-11-15 without a per-phase mode, because declared peaks fitted the
  holder. WP-2062 decides which structure-free method rietx runs where it chooses
  one, and does not mix modes. PONKCS appears nowhere in the tree or the planning
  docs. Nothing is built. Next: the first task's measurement.
