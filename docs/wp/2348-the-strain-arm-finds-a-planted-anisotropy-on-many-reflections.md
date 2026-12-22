# WP-2348 — the strain arm finds a planted anisotropy on many reflections

Milestone: unscheduled · Status: ⬜
Track: What fires, and what stays silent
Depends on: —
Priority: P2 2026-12-08 — a silent wrong verdict: a planted directional strain reads as none, or with its direction reversed, on a path a subset of fits run (a low-symmetry phase past about a thousand reflections)

## Goal

The FitReport's Stephens strain arm (`report/strain.py`) finds a planted
anisotropic broadening on a pattern of one to two thousand reflections, naming
the planted direction broadest. Where its own extraction is unphysical it
says so, and it never reports r² = 0 with a broadest and a narrowest
direction as if it had measured an isotropic specimen.

## Context

From issue #2105 (mustachefeeling, 2026-12-08), found while measuring #2104
(the same arm's cost, folded into WP-1335).

**What the arm does.** `analyse_strain` asks whether a specimen's widths
depend on direction, before anyone adds a Stephens block. Step 1,
`_strain_errors`, extracts a per-reflection change in the Lorentzian strain
width, ΔΛ, by four damped Gauss-Newton steps. Each step solves the weighted
residual against two columns per group of degenerate reflections, an
amplitude column and a width column, in one dense `lapack.lstsq` with
`rcond=1e-6`. Step 2 fits the Laue-allowed Stephens patterns to the extracted
widths and scores r² against the isotropic fit alone. `detected` needs
r² ≥ `STRAIN_MIN_R2` (0.5) and a broadest-to-narrowest ratio of at least
`STRAIN_MIN_ANISOTROPY`. The ratio is capped at 10⁶.

**The issue's measurement.** COD 1542181 (Ba₂SiO₄, Pnma) simulated at
0.4137 Å, FWHM about 0.009°, Poisson noise. The truth carries an isotropic
Stephens block with s400 × 4, so h00 lines are about twice as broad. The
fitted model has no Stephens block. Expected: h00 broadest, 0k0 narrowest
(s040 is the smallest coefficient), ratio about 2.

| fitted model, range | reflections used | r² | ratio | broadest | narrowest |
|---|---|---|---|---|---|
| profile held at truth, 1.5-20° | 162 | 0.36 | 2.71 | (2 0 0) | (0 6 0) |
| profile held at truth, 1.5-50° | 1 931 | 0.00 | 10⁶ cap | (4 8 0) | **(2 0 0)** |
| U V W X Y free, 1.5-20° | 165 | 0.00 | 10⁶ cap | (2 0 0) | (1 3 0) |
| U V W X Y free, 1.5-30° | 501 | 0.00 | 10⁶ cap | (5 1 4) | (0 2 1) |
| U V W X Y free, 1.5-50° | 1 847 | 0.00 | 10⁶ cap | (2 0 0) | (0 2 1) |

`detected` is False on every row. The data carry the anisotropy: on the 50°
pattern a refined Stephens block takes Rwp from 7.44 % to 5.42 % (truth
3.51 %) and returns s400 = 1780 ± 51 against 2306 true. The reporter compared
the extracted ΔΛ with the planted share of each reflection's strain. Their
Spearman correlation falls from 0.63 to 0.36 to 0.03 as the range grows to
20°, 30° and 50° with the profile free. Every case has a tail of large
negative ΔΛ (−88 to −139), which are unphysical widths.

**Reproduced at `2ad1d9234`**, on a substitute because COD was unreachable
from the triage's sandbox: `tests/data/gsas2_bt1_lamno3.cif` (LaMnO₃, Pnma,
243 Å³) through the issue's synthesis, `[dev]` venv, darwin arm64.
`docs/wp/2348-probe/planted.py` is the script.

| fitted model, range | reflections used | r² | ratio | broadest | narrowest |
|---|---|---|---|---|---|
| profile held, 1.5-20° | 87 | 0.23 | 2.2 | (2 0 0) | (2 0 4) |
| profile free, 1.5-20° | 89 | 0 | 10⁶ cap | (2 0 0) | (1 2 1) |
| profile held, 1.5-50° | 1 059 | 0 | 2.5 | (1 9 5) | (0 0 2) |
| profile free, 1.5-50° | 1 036 | 0 | 10⁶ cap | (2 0 0) | (0 2 0) |

`separable` is True and `detected` False on every row. The same pattern:
the planted direction is named on the small pattern and lost on the large
one, and a free profile sends the ratio to the cap.

**Two failures, as the reporter reads them.**
1. *The extracted widths lose the signal as the reflection count grows.* #2104
   found the design's column norms spanning about ten decades (3e-7 to 1e4),
   because amplitude and width columns sit on different scales. `rcond=1e-6`
   is relative to the largest singular value, so which directions the cut
   removes depends on that scaling. The spectrum has no gap at the cut (254
   of 4 282 eigenvalues of AᵀA under 1e-12 of the largest, the count per
   decade rising smoothly). So the cut acts as a regularisation, and the
   negative tail may come from it. The package already equilibrates before
   a cut elsewhere: root CLAUDE.md's invariant "the normal matrix is
   equilibrated before inversion" (Jacobi scaling, van der Sluis 1969), for
   the same reason. Not yet tried: equilibrating the columns, or holding the
   amplitude columns.
2. *The verdict step reports r² = 0 and the cap where the widths still track
   the truth* (ρ = 0.63, profile free, 20°). The cap means the fitted
   template reached zero or below at a quotable reflection. With the profile
   free, U went to −5e-4 and W to its floor, so the arm reads widths off an
   unphysical profile. The result reads as "measured, isotropic", with
   `separable=True`, which the planted case contradicts.

**Siblings.** WP-2004's `### Inherited` (from WP-2002, 2026-10-23) already
records the 10⁶ cap on CPD corundum at r² 0.079: a zero denominator has no
ratio, so `None`, or the field withheld unless `detected`, is the honest empty
state. It is the same lines, so it is done here and ticked there.

**What is tested today.** `tests/test_stephens.py`'s
`test_layer1_reports_the_width_direction_before_anyone_models_it` plants
anisotropy on brucite, P-3m1, a small cell. No test plants it on a pattern
of a thousand reflections or more.

**Rules that bear.**
- Root CLAUDE.md: the FitReport must never return a confident wrong
  singleton. DESIGN-RULES Rule 4, *a new output*: an unmeasured value is
  `None`, never a default that reads as an answer.
- An abstention that fires on a tuned threshold is a thresholded verdict
  over fit metrics, Yue's trigger of 2026-11-16 (`docs/rulings.md`
  § Triggers): expect a field the caller reads. An abstention resting on
  physics (a negative width is not a width) is not tuned, and is settled
  under Rule 1's first kind.
- A change to `StrainAnalysis` fields or their reading is reader output,
  settled in the PR with a blind check (§ Delegations, 2026-11-22).
- `_GAUSS_NEWTON_ITERATIONS` and `_QUOTABLE_WEIGHT_FRAC` have audit rows
  (`rietx._audit`); a changed or new constant changes its row, and goes to the
  `generality-review` agent at handover.

**Order with WP-1335.** WP-1335 owns the same solve's cost (#2104). Make the
solve right here first. A faster solve there is checked against this WP's
fixture.

### Inherited

## Non-goals

- The solve's cost (WP-1335, #2104), beyond what equilibrating it changes.
- Acting on a finding: suggesting a Stephens block stays the Layer-2
  strategy veto's call.

## Tasks

- [ ] A planted-anisotropy fixture at one to two thousand reflections. COD
      1542181 is public domain, so a fixture may carry its coordinates with
      the id cited; the LaMnO₃ substitute is already in `tests/data`. Mark it
      slow if its report costs more than a few seconds.
- [ ] Find why the extracted ΔΛ lose the planted direction as the range
      grows. Measure equilibrated columns and held amplitude columns against
      today's solve, by the rank correlation of ΔΛ with the planted share at
      20°, 30° and 50°.
- [ ] The verdict step: what the arm reports when its own ΔΛ are unphysical,
      or the fitted template reaches zero at a quotable reflection. Include
      the 10⁶ cap's empty state (WP-2004's item) and tick it there.
- [ ] Tests, each saving its obs/calc/difference PNGs: the planted direction
      named broadest, or the arm abstaining with its reason; never r² = 0
      beside a confident pair. The brucite test and
      `tests/test_report_cost.py`'s bit-identity oracles stay green, or move
      for a stated reason.
- [ ] Skill: none expected. If the reading of `report.strain` changes, its
      row in `references/judging.md`.

## Acceptance

The planted fixture names h00 broadest, or abstains with its reason, at every
range the issue measured.

```sh
.venv/bin/python -m pytest tests/test_stephens.py tests/test_report_cost.py -q
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

## References

- Issues #2105 and #2104. Stephens (1999), *J. Appl. Cryst.* 32, 281-289.
- van der Sluis (1969), *Numer. Math.* 14, 14-23, on equilibration before a
  cut.
- `report/strain.py` (the arm), WP-1335 (its cost), WP-2004 (the 10⁶ cap).

## Handover log

- **2026-12-08** — created, from the 2026-12-08 issue triage (issue #2105).
  Checked against the tree at `2ad1d9234`: `_strain_errors` solves with
  `rcond=1e-6` on unequilibrated columns, `analyse_strain` caps the ratio at
  10⁶ and reports `separable` from the Gram alone, and the issue's failure
  reproduces on a LaMnO₃ substitute (the table above). No open WP owns it:
  WP-1335 owns the arm's cost and not its answer, and WP-2004 tiers the
  report's thresholds and holds only the cap. #2104's cost is folded into
  WP-1335 instead of here, because cost and correctness carry different
  priorities and the correctness comes first. Next: the fixture.
