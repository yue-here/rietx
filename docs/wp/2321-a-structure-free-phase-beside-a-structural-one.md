# WP-2321 — a structure-free phase beside a structural one, and its weight fraction

Milestone: unscheduled · Status: 🔄 2026-11-30 — claimed by @mustachefeeling
Track: Candidates — named on a use case, not yet on a measurement
Depends on: 2108 (shipped: declared peaks with formula centres, the route the first task measures); 2062 soft (which structure-free method rietx runs where it chooses one)
Priority: P3 2026-11-30 — declared peaks cover the case WP-2108 measured, and no user has reported reaching their limits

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

**PONKCS** (Scarlett & Madsen 2006). The method keeps Hill & Howard's weight
fraction, W_a = S_a·(ZMV)_a / Σ_k S_k·(ZMV)_k, and replaces the unknown phase's
Z·M·V with a calibrated constant. The phase is a fixed set of lines: an hkl phase
from a Pawley or Le Bail fit of the pure phase where it indexes, or a peaks phase
where it does not. Positions and relative intensities are fixed, and one scale S_a
refines. The constant comes from one mixture of weighed amounts W_a of the phase and
W_s of a standard of known structure: (ZMV)_a = (W_a/W_s)·(S_s/S_a)·(ZMV)_s. The
constant has no physical meaning. The method needs a pure specimen of the phase,
and the phase in later samples must not differ much from it. This paragraph comes
from Bruker's slides at an ICDD symposium, a secondary source. The paper itself is not in the
library, so the first PONKCS task reads it. The slides' one accuracy figure is a
slag in cement at 25.0, 67.0 and 72.0 wt%, measured at 25.1, 67.2 and 71.7 wt% with a
standard deviation of 0.2 wt% over five runs.

In rietx the fixed set of lines maps onto a Pawley phase whose intensities are held
at calibrated values while its scale refines. The constant takes the place of Z·M·V
in `optimize/qpa.py`.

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
`tests/data/README.md`. Zincite is fitted as the structure-free phase. Its constant
is calibrated on 1g (about a third of each phase, the CPD's recommended single
sample). Its fraction is then predicted on the other seven. The mismatch against the
weighing is reported in wt%, beside the all-Rietveld QPA's mismatch on the same
patterns and against the participants' spread (Madsen et al. 2001). These patterns
set v0.3's QPA acceptance, so they are development data, and the record says so.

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

## Tasks

- [ ] **Measure declared peaks at an impurity's scale first.** A synthetic pattern:
  a Rietveld phase plus a low-symmetry impurity with at least 100 reflections in
  range, many overlapping each other and the main phase, its intensities scrambled.
  Generate the impurity's declared peaks from its cell with a short script, tying
  the widths to shared variables if the formula grammar allows. Over 12 pinned seeds
  record the main phase's z-scores, the impurity's cell, the fit time and the number
  of lines declared. If the first acceptance row passes at a cost a user would
  accept, ship the generator (or the recipe) with a manual page, and close this WP
  with the remaining tasks struck.
- [ ] If not, say what stopped it. Then list every reader of the mode and of
  `mode_fixed`, and how the Pawley block sizes when only some phases own one.
- [ ] **The surface and the stored format**, as a brief to the maintainer: a field
  on `Phase` against a per-phase map on `fit`; the `project.json` and history-node
  change; the schema version. No code before the ruling.
- [ ] The forward model, the analytic Jacobian, the Pawley block, `mode_fixed`, the
  statistics' reflection count and `PAWLEY_OVERLAP_UNRESOLVED`, each per phase.
  `tests/test_cross_backend.py` gains a mixed-mode config.
- [ ] QPA: a structure-free phase without a constant gets `None`, named in the
  report, and the other fractions are stated as relative among the structural
  phases.
- [ ] Read Scarlett & Madsen (2006) with the `paper-reader` skill, asking the
  maintainer for it if the library still lacks it. Check the calibration equation
  above against the paper, and take its own accuracy tables into the reference
  value below.
- [ ] **PONKCS**: a calibration verb (a fit of a known mixture returns the phase's
  constant and its esd) and the constant on the phase. `optimize/qpa.py` uses it in
  place of Z·M·V. Validate against CPD sample 1 as above.
- [ ] The equation and its source in the manual's Theory tab; `help.py` entries; a
  skill row; `rietx._audit` rows for anything new; the GUI's display of a per-phase
  mode (`gui/CLAUDE.md`).

## Acceptance

1. **Synthetic** (verification). Over 12 pinned seeds, the main phase's structure
   and both cells have a mean z-score under 0.5 in size. The same fit with the
   impurity as a wrong structure misses the truth, and the fixture is built so that
   it does: enough of the impurity's lines overlap the main phase's.
2. **CPD sample 1** (validation, development data). Zincite by PONKCS, calibrated on
   1g, on the other seven mixtures: the mismatch against the weighing in wt%,
   beside the all-Rietveld mismatch and inside the participants' spread.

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

- **2026-11-30** — Filed from a check of the features TOPAS, GSAS-II and FullProf
  offer against rietx's tree. No open WP owns it. WP-2108 owned the first case and
  closed on 2026-11-15 without a per-phase mode, because declared peaks fitted the
  holder. WP-2062 decides which structure-free method rietx runs where it chooses
  one, and does not mix modes. PONKCS appears nowhere in the tree or the planning
  docs. Nothing is built. Next: the first task's measurement.
