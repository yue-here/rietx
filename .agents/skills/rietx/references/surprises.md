# 8. Things that will surprise you

Load it when something the fit did makes no sense.

*A reference file of the `rietx` skill. The body it belongs to is [`SKILL.md`](../SKILL.md); section numbers are the ones the body cites.*

**8.1 A correction that cannot improve Rwp can still be essential.** Capillary
absorption is exactly a change of scale and Biso, so applying it leaves the
residual unchanged. Without it Biso comes back low, by the amount
`result.absorption` reports. Never judge a correction by ΔRwp. Ask which physical
quantity it unbiases.

**8.6 A Stephens block at zero cannot start**, because its slope there is
unbounded: give the stage `strain_seed`. Free it inside the sample-broadening
stage. The block locks `lor_strain`, so later means up to fifteen coefficients at
once. Widths, scales and extinction need no
seed.

**8.7 Anisotropic ADPs, Stephens strain, extinction, roughness and preferred orientation are
opt-in, because each needs a fact about this specimen. Anomalous dispersion is on
by default.** Inside an absorption-edge interval its lookup raises: supply
`overrides`, or decline the block for every species.

**8.8 S_HKL values do not transfer between programs.** rietx multiplies the
literal monomials. Other codes fold symmetry multiplicities in, so their values
differ by small integer factors.

**8.10 Conventions are documented by physics, never by letter.** GSAS and
FullProf swap the X/Y size/strain labels. Most tabulations print the absorption
*correction* A\* = 1/A where this package multiplies by the *transmission*
A ≤ 1 — and both equal 1 at µR = 0, so an identity test cannot tell them apart;
only the direction of the θ-dependence can. The March coefficient r means
opposite habits in reflection and transmission geometry. **Read the docstring,
not the symbol.**

**8.11 Take a laboratory tube's wavelength from the `radiation=` preset.** All six
anodes come from one evaluation (NIST SRD 128). Bearden's values are on another scale, 24-26
ppm away at Mo and Ag. A specimen with an absorption edge between the Kα lines is
refused (Ru at Ag Kα): supply a measured override. `contamination == []` means
not checked when `contamination_searches == []`. `kbeta=None` is undeclared, not
"no filter".

**8.12 Say nothing and a flat plate is infinitely thick.** Declare
`Geometry.mu_t` (or `thickness_mm`) for a thin mount, or the missing high-angle
intensity reads as thermal motion. Off is µt = ∞ in reflection, and `mu_t = 0`
is refused. Under `flat_plate_transmission` silence means a transparent plate,
and the sec θ footprint applies regardless. If declaring a thickness worsens the
fit, the specimen may not be that thin. The reported ΔBiso is a lower bound
here, where the capillary's is exact: quote it beside
`absorption.unabsorbed_fraction`.

**8.13 A stage that takes minutes is usually degenerate.** Look at what it freed
before you wait for it or raise `max_iter`. Sample size and strain freed against
a free instrument profile is the common case.

**8.16 A cell found under a widened matching window has absorbed the specimen's
shift.** Re-fit it with `shift_template` before quoting it. To earn `high`
confidence, supply a measured `shift_allowance_deg` (the shift's amplitude) from an
internal standard, never a wider window.

**8.17 Never test for an absent line on the raw pattern minus a background.** A
stronger line nearby fills the window with its tail and refutes the true answer.
`rx.determine_extinction_symbol` tests against everything the class still allows.

**8.18 Each position correction exists in one geometry.** `sample_displacement`
is held outside `bragg_brentano`. A capillary has `capillary_offset_along_beam`
(sin 2θ) and `capillary_offset_across_beam` (cos 2θ), and both need
`goniometer_radius_mm`. Free them for a laboratory capillary or a Guinier
camera. Behind a synchrotron crystal analyser there is no such error to refine
(McCusker 1999, eq 4). `flat_plate_transmission` models neither, so a trend
there comes with no action.

**8.19 `Stage.restraint_weight_scale` weights the restraints per stage** (c_w of
McCusker eq 7; 1.0 by default, 0.0 silences them). Start it high while the structure is approximate, then relax it. If the assumed
coordination is wrong, a higher weight makes the fit worse. A fit can converge on an impossible
bond at an ordinary Rwp, so read `result.restraints` and `RESTRAINT_TENSION`.

**8.20 Only the last declared stage converges fully.** Earlier ones stop at
`RefinementPlan.intermediate_ftol`.

**8.21 A better fit can cost a minority phase its support.** A flexible width
model on the major phase can imitate the other phases' lines. After adding one,
read `PHASE_UNCONSTRAINED` and `StageResult.held` again before you quote a
scale, a fraction or a cell.

**8.22 A tie hands its dependent's bounds to its source.** A `BOUND_HIT` on a
source far from its own limits is a dependent's limit: widen that one. With
several sources the limit is only approximate, and a dependent left outside its
bounds raises on write-back, naming the tie.

**8.23 For an intruding line, declare a `PeakComponent` or exclude its region.**
Either recovers the cell when reflections are plentiful. Declaring keeps the
channels, which matters when they are few. Where the intruder overlaps a
reflection, the split between them is not a measurement.

**8.24 `save_instrument_profile` drops `extra_components`, a holder line
included, and nothing warns.** Re-declare the component after
`load_instrument_profile`.

**8.25 A fixed parameter stays fixed, and one set to refine needs a stage that
frees it.** `vary` is `True`, `False` or `None` (the default, left to the plan).
`ref.set_vary(globs, False)` fixes rows through every plan, and `None` returns
them to it. A row set `True` makes `fit` refuse before any work when no stage
frees it (`rietx.strategy.staged.PARAMETER_FAMILY_ORDER` says where the presets
free each family). A model read from another program's file leaves every row
to the plan, with the file's flags on `model.stated`.

**8.27 An empty `contamination` list does not mean a clean beam.** A Kβ leak
under about 10 % can go unseen. Read `ContaminationFlag.leak_ratio`, fitted over
all the supporting lines.

**8.28 A glob that matches nothing is silent, because a plan names components a
model may lack.** A misspelt literal path fires `STAGE_PATH_UNKNOWN`, and
`set_vary` raises. A typo inside a glob (`phases.*.cel.*`) cannot be told from a
healthy miss, so read `StageResult.freed` for each stage you wrote. In a joint
fit the miss can hit one pattern only (`STAGE_FREED_NOTHING`).

**8.29 More background terms make a measured blank's scale worse while Rwp
improves.** `BackgroundFixedPlusChebyshev.from_pattern(blank)` carries the
blank's esds. Free `…background.scale` against a **low-order** polynomial,
because enough Chebyshev terms describe the curve themselves: a 0.85 truth
came back as 0.838 on 1 term and 0.648 on 6, Rwp falling throughout. Judge the
scale by **its own esd**, never by Rwp: the blank's esds enter the weight as
σ² + s²·σ_f², so two fits declaring different scales are not scored on one
statistic. (Measured: WP-1309.) Presets free `…background.*`, scale included,
so `hold` it to keep 1.0 (Measured: WP-1986). A DIFFaX faulted-minus-ideal curve
for phase 0 goes here as c*·D, with
`tie("instrument.background.scale", "phases.0.scale")` (Measured: WP-1512).

**8.30 A joint fit puts each pattern's findings on its own pattern.** Read every
`result.patterns[h].diagnostics`. `result.diagnostics` holds the shared structure, solve and plan,
plus each pattern's `BACKGROUND_ABSORPTION`, on both lists: count it once.
`DATA_SUPPORT_LOW` never fires on a joint fit. `ref.report(h)` is pattern h's
report, `for_pattern(h).diagnostics` its findings. If the last stage broadened
peaks, its curves cut their tails and Layer 0 lists the cuts as unmatched.
With a neutron pattern, read [neutron](neutron.md) too.
(Measured: WP-1312, WP-1344, WP-1341.)

**8.31 A split pair and one elongated atom can fit identically.** Halves ±d/2
apart and one atom with d²/4 more U along them share second moments, so the
pattern parts them only at fourth order (Bachmann & Schulz 1984).
`ref.split_site_tests(data)` predicts each such site's Δχ² for the other
description. Read `lambda_` and `bound` beside it. A small `lambda_` at a
`bound` well above thermal motion: report both, never "ordered".
