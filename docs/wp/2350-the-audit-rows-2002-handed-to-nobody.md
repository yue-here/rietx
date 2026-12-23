# WP-2350 — The audit rows WP-2002 handed to nobody

Milestone: generality · Status: ✅ 2026-12-22 — every row is tiered, and `Refinement.summary()` no longer counts fixed parameters worth freeing (ruled 2026-12-22; PR #2492)
Track: The audits
Depends on: 2002

## Goal

The fifteen rows of `rietx._audit` that WP-2002's walk reached and its hand-off table passed
to no other WP are tiered, each with its evidence, and leave `UNAUDITED_BASELINE`, or are
left there with the reason recorded. No value and no default moves. A suggestion whose text
is false is corrected before it is tiered.

## Context

**Why these rows have no owner.** Every row on `UNAUDITED_BASELINE` (552 on 2026-12-08)
belongs to a seam WP through `_audit.WALKED`, except these. Their files are walked under
2002 (`schemas/`, `optimize/`, `strategy/`, `joint.py` via its codes), 2002 is closed, and
its B13 hand-off table (`docs/wp/2002-batch/batch.md` § The B13 hand-off table) sends none of
them on. `WALKED`'s comment names WP-2004 for `schemas/results.py` and `schemas/suggest.py`,
but WP-2004's file covers `report/` and `optimize/statistics.py` and names none of these
rows. Two rows wait on a design question WP-2002 recorded
(`docs/wp/2002-batch/waiting.md` § B8 and B9).

**The rows.**

1. The correlation display cap: `rietx.schemas.results.HIGH_CORRELATION_MAX` (10), the codes
   `HIGH_CORRELATION_OMITTED` and `FLAT_DIRECTION_OMITTED`, and the suggestion
   `rietx.schemas.results._cap_one_code.suggestion`.
2. Two suggestions under codes already tiered 1: `DECLARED_RANGE_RESTORED.suggestion`
   (`schemas/migrate.py`) and `MICROABSORPTION_SKIPPED.suggestion` (`optimize/qpa.py`).
3. The parametric codes `PARAMETRIC_FORM_REJECTED` and `PARAMETRIC_TARGET_UNSEEN` and their
   suggestions (`joint.py`). Open PR #2090 (WP-2327) touches neither, checked 2026-12-08.
4. The suggestion probe's three gates in `schemas/suggest.py`: `SUGGEST_MIN_GAIN` (9.0),
   `SUGGEST_ABSORPTION_MAX` (0.95), `SUGGEST_GROUP_R2` (0.95). Mike's open PR #1383
   (WP-1998) changes the statistic two of them gate: `gain` becomes the gain the bounds let
   a parameter reach, and a `bound_limited` list reads the same two constants. It changes
   neither value nor `_audit.py`. `strategy.suggest.SUGGEST_SEED_ROUGHNESS` stays WP-2004's.
5. The extra-component width floors `rietx.schemas.instrument.EXTRA_PEAK_FWHM_MIN` (0.005°)
   and `HUMP_FWHM_MIN` (0.1°).

**Open: a width floor that follows the step.** Each floor does two jobs. It keeps the width
off the pole at zero, and it keeps the width's column from underflowing: a Gaussian narrower
than about 0.03 of the grid step evaluates to an exactly zero column, the W failure root
CLAUDE.md describes (`docs/wp/2002-batch/waiting.md` § B8 and B9). The second job depends on
the step, so a fixed number either sits above real widths on a fine scan or below the
underflow on a coarse one. Today 0.005° sits at 11-BM's low-angle Bragg widths, and a caller
who states a lower `fwhm.min` gets no check that the column stays live. The fix derives the
floor from the step at stage compile and freezes it there, as `strain_cap` is frozen. It
changes a default bound, so it is a design change for its own WP and the maintainer, not
built here. Until it lands, `EXTRA_PEAK_FWHM_MIN` stays at `unaudited`: B9 widens a chosen
limit with a named dissenter (`docs/wp/2002-batch/batch.md` ~546), and the dissenter here
is a sharp impurity line on 11-BM or ID22 data. `HUMP_FWHM_MIN` stays there too. The
generality review found its 0.1° is a chosen width, not the pole-and-underflow minimum: it
is 100 channels on an 11-BM step of 0.001°, so it binds before `HUMP_TOO_NARROW` (4 × the
instrument width, about 0.02°) can fire. On a time-of-flight bank the same 0.1 is read as
µs, below the underflow on channels tens of µs wide. B9's precedent moved `MARCH_R_MIN` to
the pole-only value, and the standing ruling of 2026-10-21 asks callers to set bounds
themselves (`docs/rulings.md`). So both floors wait on the step-derived design.
Settled 2026-12-12 for a pole-only floor (§ Tasks). Ruled 2026-12-13: the floors stay as
they are (§ Ruled: the width floors stay).

**Open: the microabsorption fallback advice.** `MICROABSORPTION_SKIPPED.suggestion`'s
per-cause branches read the record, but its fallback sentence ("supply particle_radius_um on
every phase, and use a wavelength inside the attenuation tables") covers four skip reasons in
`qpa._apply_microabsorption` without reading which one fired. On a time-of-flight bank,
`compute_qpa` gets no wavelength, and the advice names an act a bank cannot take (read, not
run). The fix keys the fallback on the recorded reason, which today is only a message
string. It needs a reason field or a decision about TOF advice, so the row stays at
`unaudited`.
*Settled by Claude, 2026-12-12, under the 2026-11-22 delegation of diagnostic text
(`docs/rulings.md` § Delegations) and Rule 4; checked blind:* no reason field. The radius
case reuses `_radius_advice(structure)`; the other three reasons get "quote the fractions
uncorrected, with that caveat". The author first picked a reason field with a
time-of-flight sentence for Mike; the checker added this option and the author adopted it.
Alternatives: the reason field, dropping the sentence, leaving it.

**The tier of each rule this WP adds.** None: it tiers existing rows and changes no value.
A tier-3 constant or suggestion row is approved by the `generality-review` judge's
agreement (`approved_by="checked"`, ruled 2026-11-22). A tier-3 row a competent reviewer
could tier otherwise goes through `docs/rulings.md`'s blind `decision-check`.

## Measured: the suggestion gates at four protocol answers (2026-12-08)

`Refinement.summary` calls `suggest` on every fit and prints one "next:" line from it
(`refine.py` `_next_parameter_line`): the leader by predicted ΔBIC, "(a tie)" for an
unresolved group, or "nothing to free" when no held parameter clears the floor. The probe
(`2350-measure/probe_suggest.py`) fits each `viz.compare` baseline protocol, runs `suggest` at
the answer, runs it again with the three gates opened, and then holds a free parameter k plain
esds off its answer. Families: NIST SRM 660c (lab), CPD corundum (lab), GSAS-II FAP (lab),
11-BM NAC (synchrotron). All are development data.

| | SRM 660c | corundum | FAP | NAC |
|---|---|---|---|---|
| χ²_red, Bérar-Lelann f | 3.56, 2.81 | 2.57, 3.11 | 2.75, 2.16 | 12.4, 7.96 |
| held candidates over the floor | 4 of 11 | 4 of 7 | 18 of 31 | 27 of 29 |
| listed groups ΔBIC admits | 1 | 1 | 8 | 9 |
| candidates with absorption 0.93-0.99 | 2 | 0 | 2 | 6 |
| candidate pairs with ρ² 0.90-0.99 | 0 | 0 | 4 | 4 |

- **The floor (`SUGGEST_MIN_GAIN`, 9).** A parameter held and moved k plain esds clears it
  from k = 3 on NAC and FAP (gain/floor 1.0-1.3 at k = 3, about (k/3)² above), from k = 2 on
  SRM 660c's Biso and scale, from k = 3-4 on corundum's, and from about k = 4.2 on SRM 660c's
  cell. Corundum's zero shift and cell are non-separable at every k. Every
  candidate whose membership a cut anywhere from the 95 % point (3.84) to 5σ (25) would change
  is one ΔBIC refuses, so on these four fits the floor moves no "next:" line. The floor scales
  with χ²_red but not with f, so on serially correlated residuals it is not a 3σ test.
- **The absorption cut (`SUGGEST_ABSORPTION_MAX`, 0.95)** moves a printed line on NAC. Phase 0's
  and phase 1's `lor_strain` have the same gain (286 × the floor), because the instrument's
  Lorentzian term is free and the two columns sum to it. Phase 0's absorption is 0.991, so it
  goes to `non_separable` and the summary names `phases.1.lor_strain` alone; at a cut above
  0.991 it would print the two as a tie. NAC's axial ratios (0.957, 166 × the floor) and FAP's
  polarisation (0.938, listed, ΔBIC +9.7) also sit within 0.02 of the cut.
- **The tie cut (`SUGGEST_GROUP_R2`, 0.95)** decides grouping only on FAP and NAC, four pairs
  each between 0.90 and 0.99.
- Mike's open PR #1383 changes `gain` to the gain the bounds allow, so these numbers are
  today's statistic.

## Measured: the "next:" line on a temperature ramp (2026-12-09)

Yue asked whether the ΔBIC suggestion works on GSAS-II's sequential tutorial, where he recalled
trouble with anisotropic strain. `2350-measure/probe_ramp.py` ran all 17 11-BM patterns of
CuCr₂O₄ with CuO, 7 to 289 K (darwin arm64, `[dev]`, `a8988d7b0`; development data). Each fit
starts with scale, background, cell, zero shift and CuCr₂O₄'s Biso and coordinates free, and
every width held.

- **The first line is right on 17 of 17.** It names the Lorentzian strain width, as a tie with the
  instrument's Y. On the three frames where it was followed, χ² fell by 1.03 to 1.15 times the
  prediction.
- **It never names anisotropic strain**, because `suggest` scores only parameters the model
  already has, and a phase with no `microstrain` block has none. With isotropic strain free,
  swapping in the six Stephens coefficients lowers χ² by 1807 to 3782 (5 to 10 %) and Rwp by 0.6
  to 1.2 points. On the nine frames up to 145 K, the line at that point says ΔBIC refuses the
  leader, whose gain is 493 to 1288.
- **With an empty block declared, it names one coefficient at a time, and the advice does not
  work.** Predicted gains of 3281, 1960 and 2075 (7, 134, 289 K) became 4, 110 and 0 when the
  coefficient was freed from zero. Seeded at 1000 ppm they became 1396, −1182 and −4703, and at
  200 ppm 527, 1931 and −17. The coefficients share one square root, so a gain predicted for
  one alone does not hold.
- **ΔBIC would refuse the whole block too**: −8 to −16 on all 17, worked out by hand from the two
  χ² values, five extra parameters and the N_eff (144 to 217) of the isotropic fit. The residuals
  are strongly correlated at Rwp near 22 %, which is what makes N_eff small.

So a count of 0 means that no *single* parameter passes. It does not mean that the widths are
described.

## Measured: the cut-offs on the bounded gain (2026-12-22)

Rerun after #1383 (`.venv` cpython 3.12, macOS arm64, tree `3d11bb610`, `[dev]`). The probes are
`2350-measure/probe_suggest.py` and `2350-measure/probe_realised.py`. All data are development
data. Old figures are the 2026-12-08 table's, on the gain with bounds ignored; new are on the gain
the bounds allow.

| old → new | SRM 660c | corundum | FAP | NAC |
|---|---|---|---|---|
| χ²_red, Bérar-Lelann f | 3.56, 2.81 → same | 2.57, 3.11 → same | 2.75, 2.16 → same | 12.4, 7.96 → same |
| held candidates over the floor | 4 → 4 of 11 | 4 → 4 of 7 | 18 → 14 of 31 | 27 → 23 of 29 |
| listed groups ΔBIC admits | 1 → 1 | 1 → 1 | 8 → 7 | 9 → 9, then 8 with the tie of § Settled |
| candidates with absorption 0.93-0.99 | 2 → 2 | 0 → 0 | 2 → 2 | 6 → 4 |
| candidate pairs with ρ² 0.90-0.99 | 0 → 0 | 0 → 0 | 4 → 4 | 4 → 4 |
| the summary's count | 1 → 1 of 11 | 2 → 2 of 7 | 9 → 7 of 31 | 9 → 9 of 29 |
| left out as strongly correlated | 8 → 8 | 2 → 2 | 5 → 5 | 8 → 6 |

The bounds account for every change in the over-the-floor row: with them ignored, the same run
gives the old 4, 4, 18 and 27. The widths that fell are ones on zero whose gradient points below
it, among them NAC's phase 0 `lor_strain`. So the tie the 2026-12-08 table found on NAC is gone,
because that width now scores 0.

**The floor (9).** A parameter held and moved k plain esds clears it from the same k as before
(k = 3 on NAC and FAP, at 1.0-1.3 × the floor). Four more standards were added here: zincite, fluorite,
brucite and the 11-BM SRM 660a capillary. On all eight, no candidate below the floor has a
positive ΔBIC, and none that ΔBIC admits has a gain between 3.84 and 25 times χ²_red. So any floor
from the 95 % point to 5σ gives the same summary count.

**The tie cut (0.95).** Every tie found on the eight standards is a phase's two occupancies, at
ρ² = 1.000, so nothing here tests a value from 0.95 to 0.99. The correlation of two projected columns is the one the fit would report between the
two if both were freed.

**The overlap cut (0.95).** Each held candidate with absorption above 0.8 was freed alone, in one
stage from the converged answer, and the fall in χ² compared with the prediction. These are the
candidates above 0.93 whose gain was over the floor or whose ΔBIC was positive (predicted → realised). t is
the freed value's step over its esd.

| standard, parameter | absorption | Δχ² | ΔBIC | t | largest move of a free parameter |
|---|---|---|---|---|---|
| FAP polarisation | 0.937 | 218 → 221 | +10.5 → +10.7 | 4.0 | 4.7 esd, a Biso |
| NAC CaF₂ Ca occupancy | 0.973 | 7828 → 5489 | +4.4 → +1.1 | 1.3 | 3.2, the scale |
| FAP transparency | 0.984 | 74 → 72 | −1.2 → −1.4 | 2.4 | 3.7, displacement |
| SRM 660a La occupancy | 0.986 | 4388 → 4451 | +49.4 → +49.3 | −7.9 | 52, the scale |
| zincite Zn occupancy | 0.990 | 687 → 672 | +17.3 → +16.8 | −5.5 | 25, the scale |
| brucite O z (a step from 0.2216) | 0.990 | 4.9e4 → 2.6e5 | +13 → +148 | −38 | 1.1, background |
| zincite transparency | 0.992 | 549 → 346 | +12.5 → +5.4 | 3.4 | 2.8, zero shift |
| fluorite transparency | 0.995 | 278 → 263 | +3.2 → +2.6 | 3.0 | 2.5, S/L |
| brucite H z (a step from 0.4303) | 0.998 | 4.0e4 → 1.1e5 | +9.9 → +42 | −4.2 | 0.6, a Biso |
| SRM 660c zero shift | 0.9988 | 370 → 379 | +6.8 → +7.1 | −3.8 | 35, displacement |
| FAP axial H/L | 0.9991 | 36 → 2 | −4.2 → −7.0 | 0.0 | 1.0, S/L |
| FAP zero shift | 1.0000 | 280 → 279 | +15.5 → +15.5 | −4.7 | 193, displacement |
| SRM 660c four sample widths | 1.0000 | 297-457 → 0 | +4 to +10 → none | 0 | the stage held the instrument's twin width |
| SRM 660a Gaussian strain | 1.0000 | 1070 → 0 | +5.9 → none | 0 | the same |

- From 0.93 to 0.998, predicted and realised ΔBIC have the same sign on all 13 candidates
  with a gain. The failures start at 0.9985: brucite's occupancies, H/L beside a free S/L, and a
  sample width whose exact twin is the instrument's.
- The predicted gain is t², with the overlap's inflation 1/(1 − R²) already in t's esd. So ΔBIC
  already charges a candidate for its overlap: positive ΔBIC means t² > ln N_eff at the inflated esd.
- **A better fit is not a better value, and the hidden candidates show it.** Where a freed value has
  something to compare with, it moved away from it:

  | side of the cut | freed value | against |
  |---|---|---|
  | above | brucite O z 0.2216 → 0.121 ± 0.003 | 0.2216, Zigan & Rothbauer (1967) |
  | above | brucite H z 0.430 → −0.12 ± 0.13 | 0.4303, the same; X-rays barely see it |
  | above | zincite Zn occupancy 0.885 ± 0.021 | 1, stoichiometric |
  | above | SRM 660a La occupancy 0.943 ± 0.007 | 1, stoichiometric |
  | above | NAC's CaF₂ Ca occupancy 1.22 ± 0.16 | 1, stoichiometric |
  | below | corundum Al occupancy 0.945 ± 0.010 | 1, stoichiometric |
  | below | NAC's CaF₂ F occupancy 0.82 ± 0.11 | 1, stoichiometric |

  Brucite's protocol sits at χ²_red 53 with no texture declared, and the summary prints "none of 8 …;
  8 more left out". The oxygen coordinate takes up that misfit, which lowers χ² by two thirds and
  moves the atom 38 esd from its published place. The same happens below the cut, so the overlap is
  not what separates a good value from a bad one.
- **On three of the eight a tie loses a member to the cut.** NAC's F, zincite's O and SRM 660a's B
  occupancy are listed with `resolved=True`. Each has a twin at ρ² = 1.000, the phase's other
  occupancy, which the cut sent to `non_separable`.
- With the cut lifted, the summary's count would be 3, 2, 4, 2, 2, 5, 8 and 10 (SRM 660c, corundum,
corundum,
  zincite, fluorite, brucite, SRM 660a, FAP, NAC), against 1, 2, 2, 1, 0, 4, 7 and 9. The ten added
  are two zero shifts beside a free displacement, five structural parameters, two transparencies,
  and one exact width twin on SRM 660c. The counts are at the protocol's answer. The table's
  predictions are one stage later, where more width twins score positive.
- **A width twin's score is rounding.** The part of its column outside the free columns' span is
  3e-9 to 9e-7 of the column at the protocol's answer (SRM 660c, SRM 660a, FAP), under the
  Jacobian's finite-difference step of 1e-6. Its gain moves accordingly: SRM 660c's `lor_strain`
  reads 148 at the answer and 433 one stage later, SRM 660a's `gauss_strain` 12 and 1070. The two
  zero shifts keep 3.5e-2 and 5.6e-3 of their columns, and their gains hold to 10 %.
- **A cut at the Jacobian's accuracy does not catch every twin.** One stage later SRM 660c's two
  Gaussian widths keep 5.6e-3 and 6.7e-3, as much as FAP's zero shift, with gains of 297. Freeing
  one moves nothing, because the stage holds the instrument's twin width (`INSTRUMENT_WIDTH_HELD`).
  That fit also reports `RESOLUTION_NOT_POSITIVE`, so the clamp on the Gaussian width is a likely
  reason the twin is inexact there (not tested).

## Measured: what the overlap cut still decides (2026-12-22)

With the summary's count gone, no default path calls `suggest()`. Inside it the cut decides three
things: which list a scored candidate goes in, whether `best_or_none()` can return it, and the
result's own one-sentence `summary`. It no longer decides `resolved`, because an overlapping twin of a
listed candidate now joins that candidate's group. No candidate is dropped, and each carries its
`absorption`. `2350-measure/probe_pick.py` ran `suggest()` at each standard's protocol answer with the
cut at six values, and checked that every scored candidate stayed in one list at each.

| cut | `best_or_none()` against the answer at 0.95 |
|---|---|
| 0.80 | SRM 660c, zincite and fluorite go from a parameter to none; the other five are the same |
| 0.90 to 0.99 | the same on all eight |
| 0.998, and no cut | the same on seven; brucite goes from none to the oxygen z |

The oxygen z is the coordinate that moved 38 esd from its published place when freed. So any cut from
0.90 to 0.99 gives the same pick on these eight, and lifting the cut changes one pick, to a parameter
whose freed value was wrong.

## Ruled: the summary drops the count (2026-12-22)

`Refinement.summary()` no longer says how many fixed parameters look worth freeing, and nothing
replaces the line. This replaces the ruling of 2026-12-09 below. Yue said he had not really
understood that one when he gave it. His words:

> A believable value is more important than a better fit. If we're not clear about whether or
> not we should free other things, then I think we just drop that information. One of our core
> ideas is that as agents become stronger, they can use the software better. We don't want to
> cage them.

And "Yes, please remove that.", to the question whether to remove the line and then merge PR #2492.

- *The ground.* All seven freed parameters that have a reference value moved away from it (§ Measured:
  the cut-offs on the bounded gain, the second table of the overlap cut). A predicted better fit is not
  evidence of a better value, and only someone who knows the sample can tell which it is.
- *What stays.* `Refinement.suggest()` lists every parameter it scored, with gain, ΔBIC and overlap,
  for a caller who asks.
- *What it saves.* The line cost one Jacobian of every fixed parameter. On the NAC acceptance fit
  (1.9 s) `summary()` took 5.9 s and takes 1.6 s. With `report=` passed it took 4.4 s and takes
  0.01 s (medians of 7, macOS arm64, `.venv` cpython 3.12, `[dev]`).
- *WP-1302's rule*, that the summary alone says "done or not, and why", still holds. It prints two of
  the skill's three stop conditions: the diagnostics, and the misfit nothing explains. The third asks
  for a physical reason to free something, which no fit can print. The skill (§10, item 24) never
  pointed at the removed line.

## Ruled: the summary counts and names none (2026-12-09)

*Replaced by the 2026-12-22 ruling above. Kept as the record.*

Yue, on the choice between keeping the line, removing it and printing a count: "I think that it's
good for the summary to say how many parameters look worth freeing." The line now counts the listed
parameters whose own ΔBIC is positive, each freed alone, and says beside it how many are left out
as strongly correlated with the free ones.

| | SRM 660c | corundum | FAP | NAC |
|---|---|---|---|---|
| counted, of those evaluated | 1 of 11 | 2 of 7 | 9 of 31 | 9 of 29 |
| left out as strongly correlated | 8 | 2 | 5 | 8 |

- *Counted alone, settled by Claude.* A tied group is charged for every member, so one can be
  refused together while each member pays alone. The alternative, counting groups, needs the tie
  cut-off to mean anything.
- *Why no name.* On corundum, pure Al₂O₃, the leaders are the Al and O occupancies.
- **The three cut-offs stay `unaudited`** (the `generality-review` judge, 2026-12-09). The tie
  cut-off no longer reaches the summary. It could take tier 2 on GSAS-II's correlation listing once
  a group stores its ρ². The floor drops a candidate with no record, and could hide one ΔBIC
  admits on a short pattern with white residuals; on these four fits it hides none. Listing
  what falls below it would take it out of the summary. For the 0.95 overlap cut, no fit yet shows which side is right:
  free the ten candidates between 0.93 and 0.99 one at a time and compare the realised Δχ² with
  the predicted. Do all three after Mike's #1383, which changes `gain`.
- A count of none prints that it says nothing about a missing phase or effect, which is the ramp's
  case above.

## Measured: a width walked to the floor (2026-12-13)

The settled floor task said a width too narrow for the grid "is reported by the zero-gradient
machinery, not floored". Built at 1e-6 for both members and run before landing, it is not.
Fixture: `tests.test_extra_components.synthetic_hump_case` (LaB6, 6-120° at 0.05°), plus one
channel at 40.00° raised by a spike of 300 or 3000 counts. A pure-Gaussian declared peak
(η held at 0) is freed in its centre, area and width, with the scale and background. It
starts at a width of 0.1° (the default) or 0.02°, centred on the spike or 0.02° beside it.
Probes `~/.cache/ghostshift/rietx/wp-2350/probe_walk*.py` (`.venv` cpython 3.12, macOS arm64,
tree 3549ee8e4).

| floor | spike runs that end within 2× the floor | of those, with a warning naming the peak |
|---|---|---|
| 0.005 | 6 of 8, at 0.0050-0.0066 | 6 of 6: `COVARIANCE_DIRECTION_DISCARDED` and `FLAT_DIRECTION` |
| 1e-6 | 5 of 8, at 1e-6 exactly | 0 of 5 |

- At 1e-6 the five runs return areas of 9.9 to 95 counts·deg, with no esd on the centre, area
  or width and no warning about the peak. Rwp is the same to four figures as at 0.005. Every
  column of the peak has underflowed to exactly zero, and a dead column is reported only by
  its absent esd (`ParameterTable._cov_free`; `COVARIANCE_DIRECTION_DISCARDED` counts
  directions "beyond dead columns"). No code names a dead free column except
  `RIGID_BODY_UNSUPPORTED`, which covers rigid bodies only.
- A hump at its floor is still named, by `HUMP_TOO_NARROW`, because the width is far under the
  instrument's. A sharp peak with η free keeps a live Lorentzian column and is named by
  `FLAT_DIRECTION`.
- At the 0.005 floor, an exactly-zero column would need a scan step above about 0.16°, so the
  old floor kept this case reported on every real scan.
- The model stays defined at 1e-6: every run finished with a finite Rwp, and the hump's
  closed-form partials give zero, never NaN, where the Gaussian underflows.

## Ruled: the width floors stay (2026-12-13)

Ruled by Yue, 2026-12-13: (b). The question was whether a fit should warn on any free parameter
whose Jacobian column is identically zero, so that the floors could drop to a pole-only value.
The options were (a) build that warning, (b) keep today's floors and close the question, and (c)
do nothing yet. He chose (b).

- `EXTRA_PEAK_FWHM_MIN` stays 0.005° and `HUMP_FWHM_MIN` 0.1°. Both rows leave `unaudited` for
  tier 3, approved by this ruling. The grounds are § Measured: a width walked to the floor. At
  0.005° every walk that ended near the floor carried `COVARIANCE_DIRECTION_DISCARDED` and
  `FLAT_DIRECTION`. At 1e-6, 5 of 8 ended on the floor with no warning.
- Tier 3 is the option's own wording. Tier 2 does not fit, because every program checked floors
  the width lower (TOPAS 1e-6, MAUD 1e-7, FullProf 1e-10). Tier 1 does not fit, because the
  value is chosen and has a named dissenter (a sharp line on 11-BM or ID22 data).
- No dead-column warning is built, and the step-derived floor is not pursued.

## Settled: the three cut-offs (2026-12-22)

*Settled by Claude under `docs/rulings.md`, checked blind by `decision-check`.* No value moved.

- **Tie cut: tier 2** on GSAS-II's default listing, and `CandidateGroup.rho2` stores the smallest ρ²
  the group needs to hold together. Alternatives: every pair's ρ, tier 3, unaudited, no grouping.
- **Floor: tier 3**, sorting candidates between `groups` and the new `below_floor`. The summary
  counted both sides until the ruling of the same day removed the count. Ground: the ruled step, and the 2026-11-22 delegation of result fields.
  Alternatives: tier 2, no floor, the maintainer's approval. The checker asked for a case that
  reaches the constant and for a true sentence there; both are in
  `test_build_lists_what_the_floor_keeps_out_and_says_when_bic_admits_it`.
- **Overlap cut: tier 3**, approved by the `generality-review` judge's `holds`, since the ruling below left
  it no default line to set. It sorts candidates inside `suggest()`, a verb no default path calls, and drops
  none (§ Measured: what the overlap cut still decides). The data do not choose 0.95. `decision-check`
  picked the same, a clear call. Alternatives: tier 2 (no program or paper cuts on a multiple
  correlation), `unaudited`, no cut (brucite's pick becomes a wrong coordinate, and exact width twins
  are ranked on rounding), `caller` (a number with a default is tiered on its own). Before the ruling
  it stayed `unaudited`, because its tier was then the maintainer's.
- **A tie reaches across the overlap cut.** A candidate it refused joins the group of a listed one it
  is a twin of, so `resolved` and `best_or_none` no longer claim a choice there. The summary's two
  numbers count by `absorption` and do not move. Ground: the `resolved` contract in
  `schemas/suggest.py`. Alternative: leave it until the cut is ruled on.

**Asked, and answered on 2026-12-22 by a fourth option: the line is removed** (§ Ruled: the summary
drops the count). The question as it was put: does an overlapping parameter count as "worth
freeing"? Trigger: it
changes what `summary()` prints on every fit, and it amends the line carried out under his
2026-12-09 ruling. Options:

1. *Leave it, and tier the row 3 by his approval.* The count keeps its cut and still says how many it
   left out. A person who wants them reads `suggest()`'s `non_separable`, with each gain and ΔBIC.
2. *Say how many of the left-out ones pay.* The line keeps its count and its cut, and adds "…, N of
   them with a positive ΔBIC". Brucite would read "none of 8; 8 more left out, 2 of them …", and
   those two are the coordinates above.
3. *Lift the cut.* Every parameter is ranked and counted, and `absorption` shows the overlap. Ten more
   are counted on the eight standards. A test for exact width twins is needed as well, and a cut at the
   Jacobian's accuracy misses SRM 660c's Gaussian pair. It would count a zero shift beside a free
   displacement, which the skill says not to refine together.

Recommendation: 1, a lean. The blind checker leant to 3, and to 2 if a cut at the Jacobian's accuracy
failed to separate the twins, which it did. But the brief it read said brucite's oxygen z was held at 0.
That was wrong: the logged 0 is the step from 0.2216, as the `generality-review` judge found. With the
fact corrected, every parameter that 2 or 3 would point to and that can be checked goes to a worse
value. What would flip it: a pattern where a hidden parameter, once freed, moves towards an
independent value.

## Non-goals

- Changing any value or default. The width floors' design was a non-goal until 2026-12-09,
  became the task below, and was closed by the 2026-12-13 ruling.
- Rows owned by WPs 2003-2007, anything under `indexing/`, `report/`, `refine.py` or
  `crystallography/`, and `SUGGEST_SEED_ROUGHNESS`.

## Tasks

- [x] Group 1: the correlation display cap and its two codes and suggestion; the suggestion
      and two help entries now name `result.diagnostics`, which holds every row.
- [x] Group 2: the migration suggestion (its stale biso example dropped); the
      microabsorption suggestion left at `unaudited` (§ Open).
- [x] Group 3: the parametric codes and suggestions; the form rejection no longer tells a
      caller to free a coefficient they hold, and the unseen warning says to quote no
      coefficient where every pattern is blind.
- [x] Group 4: the suggestion gates, measured on four families at their protocols' answers;
      tiered 2026-12-22 (§ Settled: the three cut-offs).
- [x] Group 5: both width floors left at `unaudited`, the step-derived floor recorded open.
- [x] The three suggestion cut-offs, by the steps in § Ruled: remeasured on the bounded gain, the
      tie cut tiered 2, the floor tiered 3, the overlap cut left `unaudited` on the evidence
      (§ Settled: the three cut-offs).
- [x] The overlap cut in the summary's count: the count is removed (§ Ruled: the summary drops the
      count), and `SUGGEST_ABSORPTION_MAX` is tiered 3 and off `UNAUDITED_BASELINE`.
- [x] Lower `EXTRA_PEAK_FWHM_MIN` and `HUMP_FWHM_MIN` to a pole-only value inside practice's
      range (TOPAS 1e-6, MAUD 1e-7, FullProf 1e-10; `docs/practice.md`), rewrite both
      comments, and tier both rows 2 on that practice. A width whose column underflows is
      reported by the zero-gradient machinery (`_cov_free`, `FLAT_DIRECTION`), not floored.
      *Settled by Claude, 2026-12-12, under the standing ruling of 2026-10-20 (remove a
      backstop, report instead), the 2026-10-21 Q6 ruling (no data-derived bound on a width;
      `docs/wp/2002-batch/rulings.md`) and the pole-only precedents `MARCH_R_MIN` and W's
      floor; checked blind. The author first picked a floor taken from the scan step; the
      checker named the Q6 ruling, and the author adopted its pick. Alternatives: the
      step-derived floor, tier 3 as they stand, unaudited.*
      *Superseded in part 2026-12-13: built, measured and reverted on this branch.* The
      premise that the zero-gradient machinery reports such a width does not hold for a
      declared sharp peak (§ Measured: a width walked to the floor). A width whose columns
      underflow to exactly zero gets no esd and no warning, and the 0.005 floor was what kept
      that case reported. The floors stay as they are, at `unaudited`, until a fit reports a
      free parameter whose column is identically zero (the question in the 2026-12-13 entry).
      *Closed by the ruling of 2026-12-13, unbuilt:* the floors stay and are tiered 3
      (§ Ruled: the width floors stay).
- [x] Key `MICROABSORPTION_SKIPPED.suggestion`'s fallback as settled in § Open: the
      microabsorption fallback advice, with no new field, then tier the row.
- [x] Skill: the `HIGH_CORRELATION_OMITTED` row in `references/diagnostics.md` names
      `result.diagnostics`; both committed copies re-synced.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_audit_table.py -q
.venv/bin/python tests/audit_delta.py
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
```

## Handover log

- **2026-12-22 (second)** — the fit summary no longer says how many fixed parameters look worth freeing
  (PR #2492, a ghostshift runner). Yue ruled it: a believable value matters more than a better fit, and
  in this WP's tests every freed parameter that could be checked moved away from its known value. Someone
  who has a physical reason to free something can still ask for the ranking. The summary also became much
  faster. This was the WP's last open question, so the WP closes.
  *Done.* `Refinement._held_parameter_lines` and its call are gone. `suggest()` keeps every list and field.
  The manual (`result.md`, `comparison.md`, `next.md`), the steering tutorial and its notebook, the NAC
  golden and the release note follow. The skill never named the line, so it needed no change.
  `SUGGEST_ABSORPTION_MAX` is tier 3 and off `UNAUDITED_BASELINE`. `comparison.md`'s NAC example still held
  the numbers from before #1383, so it was refreshed.
  *Measured.* § Ruled: the summary drops the count, for the time saved. § Measured: what the overlap cut
  still decides, for the pick at six values of the cut. Fast suite
  (`-m "not slow"`, `.venv` cpython 3.12, `[dev]`, macOS arm64) on `8afccd030`, with main at `bc30dd5f6`
  merged in: 19534 passed, 590 skipped, 31 xfailed. The branch's ten added or renamed tests take 3.1 s
  together in that run. `tests/test_acceptance_nac.py`: 3 passed. `tests.reader_output`: unchanged, since it
  prints `str(result)` and not `summary()`. `tests.audit_delta`: 0 new at `unaudited`. Vale: 0 errors.
  *Tests.* `test_summary_says_nothing_about_freeing_a_fixed_parameter` fails in all three modes on main's
  `refine.py`. `test_every_scored_parameter_is_in_exactly_one_list` fails when a list is emptied. The
  Pawley and Le Bail test of the count is replaced by the first, and the summary half of
  `test_predict_keeps_a_counts_banks_channel_width` is dropped.
  *Review.* `/code-review high --fix` changed nothing. It found this entry's blanks, now filled, and that a tie
  with an absorbed twin is charged for two parameters where the data see one direction. The second is
  declined here, because WP-2115 item 2 already holds it as an open question.
  *Generality.* The `generality-review` judge held `SUGGEST_ABSORPTION_MAX` at tier 3 and wrote the text the
  row carries: "The case for acting is slightly stronger, because the cut now hides nothing. The data do
  not choose 0.95." It found no trigger that sends the row to the maintainer. It held `SUGGEST_MIN_GAIN`
  (asking that the row name `bound_limited`, done) and `SUGGEST_GROUP_R2` as worded. It failed the
  removal on one test that still spied on the probe and two docstrings that still described the line. All
  three are fixed.
  *Settled by Claude, checked blind* (`decision-check`). (A) The overlap cut's tier: § Settled. (B)
  `top_n`'s default of 5 cuts groups without saying so. On NAC, 16 of 29 scored parameters are in no
  list, and only `n_evaluated` shows it. The dispatch asked for a report and no redesign, so the
  docstring now says it, and WP-2115 item 5 carries the fix, on `build_report`'s convention. The
  alternatives were a count in this PR (the checker's pick on the merits) or a higher default.
  *Other outputs that point at a better fit*, listed and left alone, since the ruling names one line:
  `FitReport.suggested_actions`, whose count `summary()` prints ("2 suggestion(s) are active") and the GUI's
  report shows with a predicted Δχ²; the warning `PARAMETRIC_FORM_REJECTED`, which says how much χ² freeing
  the target in each pattern would remove; and, only when asked for, `SuggestionResult.summary` ("free …
  next") and the `RIGID_BODY_MISFIT` warning of `check_rigid_bodies`.
  *Next.* Nothing here. WP-2115 holds what `suggest()` still leaves open.

- **2026-12-22** — `suggest` decides which fixed parameters to list by three cut-offs, and each has now
  been tested on eight standards (PR #2492, a ghostshift runner). Two are settled with their sources. The
  third leaves out parameters that overlap strongly with the free ones. It keeps its value, because the
  test decided neither way: the predicted gains were right, and the values that came out were wrong.
  `suggest` also stops presenting one of a phase's two occupancies as the data's own choice when the other
  fits equally well. No number the summary prints changed on the eight.
  *Done.* `CandidateGroup.rho2` and `SuggestionResult.below_floor`. The summary counts candidates on both
  sides of the floor. An overlapping candidate joins the group of a listed one it is a twin of, so
  `resolved` is False there. `SuggestionResult.summary` no longer says "converged" where ΔBIC admits a
  candidate below the floor. `SUGGEST_GROUP_R2` tier 2, `SUGGEST_MIN_GAIN` tier 3; both off
  `UNAUDITED_BASELINE`.
  *Measured.* § Measured: the cut-offs on the bounded gain. Fast suite (`-m "not slow"`, `.venv`
  cpython 3.12, `[dev]`, macOS arm64) on `4a06abcd0`, main merged in: 19418 passed, 590 skipped, 31
  xfailed. Five tests are new and take 0.01 s together. `tests/test_acceptance_nac.py`, which pins the
  summary: 3 passed. `tests.reader_output`: unchanged. `tests.audit_delta`: 0 new at `unaudited`. Vale: 0
  errors. No full suite, since no fit changes.
  *Review.* `/code-review high --fix` found two defects, both fixed with a test. An absorbed twin
  vanished from the result when `top_n` cut its group, on NAC at the default `top_n`. `rho2` read low for
  a group with two absorbed members.
  *Generality.* The `generality-review` judge held `SUGGEST_GROUP_R2` at tier 2, for the number and not
  for the abstention, since GSAS-II lists a pair and withholds nothing. It held `SUGGEST_MIN_GAIN` at
  tier 3 and found it sets no warning's or action's threshold, so the row reads `approved_by="checked"`.
  It held `SUGGEST_ABSORPTION_MAX` at `unaudited` and the tie across the cut. Its corrections, all
  applied: brucite's oxygen z starts at 0.2216 and not at 0, so its fall in χ² is a wrong structure
  fitting better; ΔBIC can admit a gain under the floor up to about 8100 points, or at any length where
  χ²_red is under 1; the constant's comment said "calibrated" for a convention; NAC's admitted groups go
  to 8 with the new tie. Two effects it named: a tie is charged for two parameters where the data see one
  direction (now in WP-2115), and two listed parameters could join through an absorbed third (no real case).
  *Settled by Claude, checked blind*: § Settled: the three cut-offs, with the alternatives.
  *Question for the maintainer*: § Settled, "does an overlapping parameter count as worth freeing".
  *Gotcha.* A coordinate's logged value is a step from its stored start, so a 0 there is not a
  coordinate of 0. The first draft of § Measured, and the brief the blind checker read, had this wrong.
  *Next.* Yue's answer. For option 1, tier `SUGGEST_ABSORPTION_MAX` 3 with his date and close the WP.
  Options 2 and 3 change the summary line first, and 3 needs a test for exact width twins.

- **2026-12-21** — a repair (ghostshift runner, close-only PR #2448). PR #2204 merged on
  2026-12-19 with no entry here, so the session-start scan flagged this WP. The entry below
  reconstructs that day from its two commits. This repair changed only this file's Status
  line, the two entries and the generated WP index. No code, value or test moved.
  *Next*: unchanged. The three suggestion cut-offs wait on #1383, which is still open today.

- **2026-12-19** — (reconstructed post hoc, from `git log --stat`; dated by the commits.)
  PR #2204 merged at 21:58 UTC as `2a8e9a47b`. Before the merge, `d4fff6519` merged
  `origin/main` into the branch. Its message says the only overlap was the generated WP index,
  which the repo's merge driver resolved, and a remerge diff of that commit is empty. So `main`
  now holds what the two 2026-12-13 entries describe: the microabsorption advice keyed to its
  reason (`optimize/qpa.py`, its test in `tests/test_qpa.py`), and both width floors tiered 3 in
  `_audit.py` and off `UNAUDITED_BASELINE`. The commits do not record why the branch waited six
  days after Yue's 12-13 ruling, so this entry does not guess.

- **2026-12-13 (second)** — Yue ruled on the width-floor question: the floors stay at 0.005°
  and 0.1°, and no dead-column warning is built (PR #2204, a ghostshift runner recording the
  ruling).
  *Done.* § Ruled: the width floors stay. `EXTRA_PEAK_FWHM_MIN` and `HUMP_FWHM_MIN` tiered 3
  with `approved="2026-12-13"` (the maintainer's) and taken off `UNAUDITED_BASELINE`. The floor
  task is closed unbuilt. Status line.
  *Next*: the three suggestion cut-offs, after #1383.

- **2026-12-13** — the microabsorption warning's advice is now true for every reason the
  correction can be skipped (PR #2204, a ghostshift runner). The width floors did not land. Built
  at 1e-6 and tested before landing, the lower floor let a fit return a declared sharp peak
  narrower than the scan can see, with an area but no esd and no warning. The old floor kept
  that case flagged. So the floors stay where they are until a fit names a parameter the data
  give no gradient at all. Whether to build that report is a question for the maintainer.
  *Done.* `MICROABSORPTION_SKIPPED.suggestion` reads the model through `qpa._fallback_advice`,
  with no new field. A phase without a radius is named by `_radius_advice`. With every radius
  given (no wavelength, as on a time-of-flight bank; no attenuation table for the source; no
  entry at this wavelength) it says to quote the fractions uncorrected, with that caveat.
  Called without the model it says both. Row tiered 1 and off `UNAUDITED_BASELINE`; new test
  `test_a_skip_no_radius_can_fix_says_to_quote_the_fractions_uncorrected` (three reasons). The
  floor task was built (8329c13a8) and reverted (cc463deb3); task 1 carries a dated
  superseded note.
  *Measured.* § Measured: a width walked to the floor. `tests.reader_output`: unchanged
  against the merge-base (the standard fit skips no correction). The changed suggestion text
  went to a fresh blind reader, who judged every after-line true and actionable and the change
  better than the old line. Lint, ruff format and Vale as CI runs them: clean, Vale 0 errors.
  Fast suite: see the PR body.
  *Generality.* The `generality-review` judge held `MICROABSORPTION_SKIPPED.suggestion` at
  tier 1. It asked for two changes to the row's evidence, both applied: the advice reads the
  model in `_apply_microabsorption`'s check order, not a recorded reason; and the failed
  lookup's causes are listed (an element or nuclide missing from the table, an X-ray energy
  outside the band or across an absorption edge, a resonant neutron absorber).
  *Settled by Claude, checked blind* (`decision-check`, calls A-C). (A) The floor's number,
  1e-6, over 1e-7 or 1e-10: the checker agreed; moot while the floors are held. (B) What to do
  with the gap in "reported, not floored": the checker's pick was to ship the floor and file
  the gap, with a stated flip: "if that walk ends on an exactly-zero column with no warning,
  then (iii) [a warning for any free parameter whose column is identically zero] lands with
  the floor". The walk was then measured and does end there, unwarned, in 5 of 8 runs, so the
  floor waits for that warning. (C) Without the model, the advice says both causes; the checker
  agreed.
  *Question for the maintainer* (trigger: a new warning reaches every user's fits; and it
  may reach Mike's distortion-mode amplitudes, which sit on exactly-zero columns at the parent
  structure, though a stage freeing such a block is refused there today, `params/vector.py`). Should a fit warn about any free parameter whose column is
  identically zero? GSAS-II counts the singular directions it drops after a fit and names the
  parameters most involved (`docs/practice.md`, its SVD row). An exactly-zero column is arithmetic, a tier-1 test with no tuned threshold. Until
  one exists the floors stay at 0.005° and 0.1°, unaudited. Alternatives: a warning for
  declared extra components only (smaller, but a second mechanism for one class), or keep the
  chosen floors and tier them 3.
  **Ruled by Yue, 2026-12-13: (b)**, keep the floors and close the question (§ Ruled: the
  width floors stay).
  *Not done.* No time-of-flight wording was needed: the uncorrected-quote sentence is true on
  a bank, so nothing goes to Mike from task 2.
  *Next*: the maintainer's answer above; then either a dead-column warning (its own WP, since
  it reaches every fit) and the floor task again, or the floors tiered as they stand. The three
  suggestion cut-offs still wait on #1383.

- **2026-12-12** — the two open design questions are settled, and both are now plain build
  tasks (PR #2203, a ghostshift runner recording the shift's decision funnel). An extra peak's
  and a hump's width floors drop to a tiny value that only keeps the width off zero, as other
  programs do, and a width too narrow for the scan grid is reported instead of floored. The
  microabsorption warning's fallback advice becomes true for every reason the correction can
  be skipped, with no new field. Nothing is built yet, and no code changed.
  *Done.* § Tasks: the width-floor task rewritten as settled, and a task added for the
  microabsorption advice. § Context: both open items marked settled, with grounds and
  alternatives. Status line.
  *Verified on main before writing.* `EXTRA_PEAK_FWHM_MIN` is still 0.005 and `HUMP_FWHM_MIN`
  0.1 (`schemas/instrument.py`); the fallback still reads "use a wavelength inside the
  attenuation tables" (`optimize/qpa.py`); `_radius_advice` exists there.
  *Next*: build the two settled tasks, in either order; then the three suggestion cut-offs
  after #1383.

- **2026-12-11** — the nightly full suite is green on this WP's summary change again (PR #2178,
  a ghostshift runner). The ruled summary text had reached every fast test but not the NAC
  acceptance golden, which still held the old "next: free …" line. That golden now carries the
  two-line count block, and nothing else in it moved.
  *Done.* `tests/data/nac_termination_golden.txt` re-pinned; no source file changed.
  *Measured* (`.venv` cpython 3.12, macOS arm64). `tests/test_acceptance_nac.py` on main
  1306c65ac: 1 failed, 2 passed; on this branch: 3 passed. The 12-10 nightly (run 48652598942,
  68512ac12, Linux full suite) failed this test alone: 1 failed, 18899 passed, 307 skipped,
  51 xfailed, 1 xpassed. The 12-09 nightly's log had expired, so its cause is unread; main has
  moved since 12-10 only by docs. `tests.reader_output`: unchanged. No fast or full suite run,
  since the changed file is read by the one slow test above. `/code-review` skipped: no code.
  *Next*: the two open tasks, as before.

- **2026-12-09 (fourth)** — Yue ruled that the summary counts and names none (§ Ruled), and it is
  built: `ParameterCandidate.delta_bic`, `Refinement._held_parameter_lines`, the manual and the
  steering tutorial. The judge found that two texts called an overlapping candidate's gain "not
  its own"; the gain has the free block projected out, so both are corrected.
  *Next*: the two open tasks.

- **2026-12-09 (third)** — measured the "next:" line on the CuCr₂O₄ ramp at Yue's request
  (§ Measured: the "next:" line on a temperature ramp). The choice between keeping the line,
  removing it and printing a count is still his. If it is a count, its zero case reads "no single
  parameter passes ΔBIC" in place of "nothing to free".

- **2026-12-09 (second)** — the two width floors stay here as an open task, and no new WP is
  filed. *Settled by Claude* under `docs/wp/TEMPLATE.md`'s fold-first rule, since this WP owns
  the rows; the blind `decision-check` agreed (a lean) and added the second design. The
  alternative was a WP of its own. On the suggestion gates, the checker picked a fourth
  option, that the summary's "next:" line goes and the ranking stays in `suggest()`'s result.
  It also found that option (3) does not fix the NAC case: the absorption cut drops phase 0's
  `lor_strain` before any grouping (`strategy/suggest.py`), so a printed ranking omits it too.
  The question still goes to the maintainer, because removing the line amends his rule of
  2026-08-28 that the view alone says "done or not, and why" (WP-1302).

- **2026-12-09** — handed over in PR #2109 (the audit-residue ghostshift runner). Nine of the
  fifteen orphan rows are tiered and leave `UNAUDITED_BASELINE`; six stay there with the
  reason recorded. No value and no default moved. Four suggestion texts were false or stale
  and are corrected first.
  *Done.* Tier 1: `HIGH_CORRELATION_MAX` (the cap clause), `HIGH_CORRELATION_OMITTED`,
  `FLAT_DIRECTION_OMITTED`, `_cap_one_code.suggestion`, `DECLARED_RANGE_RESTORED.suggestion`,
  `PARAMETRIC_TARGET_UNSEEN` and both parametric suggestions. Tier 2:
  `PARAMETRIC_FORM_REJECTED` (Rao 1948). Text corrections: the cap's suggestion, two help
  entries, the manual and the skill named `result.identifiability`, which holds at most five
  pairs; they now name `result.diagnostics`, which keeps every row. The unseen-target
  suggestion says to quote no coefficient where every pattern is blind. The form rejection no
  longer tells a caller to free a coefficient they hold (new arm in
  `test_a_held_slope_is_named_and_the_rejection_names_it_first`). The migration note drops a
  biso example that no longer applies (B_iso has no declared range since WP-1534). Left at
  `unaudited`: `EXTRA_PEAK_FWHM_MIN` and `HUMP_FWHM_MIN` (§ Open: a width floor that follows
  the step), `MICROABSORPTION_SKIPPED.suggestion` (§ Open: the microabsorption fallback
  advice), and the three `SUGGEST_*` gates (the question below).
  *Measured.* § Measured: the suggestion gates on four development families. Fast suite
  (`-m "not slow"`, `.venv` cpython 3.12, macOS arm64): 17335 passed, 497 skipped, 31 xfailed. `tests.audit_delta`: 0 added,
  9 changed, 0 new at `unaudited`. Vale: 0 errors. `tests.reader_output`: unchanged against the merge-base.
  *Generality.* The `generality-review` judge held the cap, both `_OMITTED` codes,
  `PARAMETRIC_FORM_REJECTED` and `PARAMETRIC_TARGET_UNSEEN`. It failed
  `_cap_one_code.suggestion` (a false pointer) and `PARAMETRIC_TARGET_UNSEEN.suggestion` (it
  told the reader to quote starting values), both fixed. It found the migration,
  form-rejection and microabsorption suggestions weak: the first two fixed, the
  microabsorption one returned to `unaudited`. It found `HUMP_FWHM_MIN` weak at tier 3 (a
  chosen width that binds before `HUMP_TOO_NARROW` on a fine scan, and reads as µs on a
  time-of-flight bank); returned to `unaudited`. It agreed with leaving `EXTRA_PEAK_FWHM_MIN`
  and the three gates at `unaudited`, and warned that the step-derived floor has no owner
  once this WP closes.
  *Settled by Claude* under `docs/rulings.md`'s blind `decision-check` (calls A-D), each
  listed with its alternative. (A) `EXTRA_PEAK_FWHM_MIN` stays `unaudited` under B9 (a chosen
  limit with a named dissenter widens); the checker's pick, adopted over tier 3. (B)
  `HUMP_FWHM_MIN` stays `unaudited`; the checker agreed with tier 3, and the generality
  review then found the value a chosen width (above), so the pick moved to option 3. (C)
  `PARAMETRIC_FORM_REJECTED` at tier 2 on Rao (1948), over tier 3 or `caller`. (D)
  `HIGH_CORRELATION_MAX` at tier 1 under the cap clause, over tier 3. Settled by Claude under
  `test_a_response_is_the_level_every_raise_site_passes`: the two `_OMITTED` codes carry no
  response and stay on `RESPONSE_BASELINE`, since the walk cannot read a level raised through
  `_CAPPED_PAIR_CODES`.
  *Question for Yue* (trigger 2026-11-16, a summary line firing on a tuned threshold): what
  tier the three suggestion gates take. They decide `Refinement.summary`'s "next:" line. On
  NAC the absorption cut 0.95 prints `phases.1.lor_strain` alone where the data cannot
  separate it from phase 0's (absorption 0.991). Options: (1) tier 3 with the judge's
  approval as they stand; (2) keep them `unaudited` until a ruling on the "next:" line; (3)
  demote the verdict to fields, so the summary prints the ranked groups and picks none.
  Claude leans to (3): it matches Rule 1's ranking kind. The checker agreed the call is
  Yue's.
  *Next.* Yue answers the question above. File a WP for the step-derived width floor, or the
  two floors lose their owner when this WP closes. The microabsorption fallback needs a
  recorded skip reason before its suggestion can be tiered.

- **2026-12-08** — filed by the audit-residue ghostshift runner. No open WP owns these rows
  (the hand-off table above sends them nowhere, and WP-2004's file names none of them).
