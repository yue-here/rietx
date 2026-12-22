# 4/4b. Reading the fields the judging rules name

Load it when a rule in §4 (judging a fit) or §4b (declaring the deliverable)
names a field you are about to quote or override.

*A reference file of the `rietx` skill. The body it belongs to is
[`SKILL.md`](../SKILL.md); section numbers are the ones the body cites.*

## Step 8 — `max_shift_over_esd`

After `STAGE_MAX_ITER` it says how far the solve was still moving, in esds.

## Step 8 — the width census runs on the fit

`PEAK_WIDTH_LAW_MISMATCH` also fires on a refinement. The indexing census (the
median FWHM of the 12 most prominent lines) is compared with the *fitted*
width, instrument plus size and strain, of each phase the data can see, and
fires when none comes within 3× either way; `value` is the ratio, `where` the
closest phase. A phase below `PHASE_SUPPORT_SIGMA` is left out, so a runaway
width on a phase at its scale floor cannot silence it. Above 3 the data is broader than the model can make it: free the
phase's `lor_size`/`lor_strain`, or calibrate the instrument, before quoting
intensities. Below 1/3 a width term ran away.

## Step 11 — the geometry table's esds

`stderr` uses the whole covariance. `stderr_diagonal` ignores the correlations
and can be larger or smaller, so quote `stderr`.

`write_refinement_cif` writes the whole table as `_geom_bond_*`,
`_geom_contact_*`, `_geom_angle_*` and `_geom_torsion_*` loops, with the
symmetry codes resolvable against the `_space_group_symop_operation_xyz` loop
it writes beside them.

## §2 rule 4 — Pawley

**Where reflections crowd, check the Pawley cell against a structure.** A structure-free fit can win on χ² while its cell wanders across a series, and the Rietveld cell from an imperfect model stays consistent (Peterson 2005, *Powder Diffr.* **20**, 14). Rwp cannot judge the cell. Where the reflections are resolved, the two cells agree and the check can be skipped.

**Where reflections crowd, a Pawley background can fall.** Free intensities bounded at zero let peak tails stand in for the background, which drops while high-angle intensities grow and Rwp holds (Wright 2004, *Z. Kristallogr.* **219**, 791, p.794). `result.y_background_esd` is the curve's esd per channel; read it as a fraction of `y_obs` at the high-angle end. A large fraction means the background and those intensities are not fixed by the data. A small one is no proof the curve is right: draw it. Where peaks overlap, the minima between them sit above the true background, so a correct curve runs under them there.

**Two phases whose lines coincide.** Pawley cannot split their shared intensity, so the two phases' widths and cells are undetermined with it. A broad line in one phase and a sharp line in the other can fit equally well. `PAWLEY_OVERLAP_UNRESOLVED` flags an unresolved overlap, within one phase or between two. Check that each phase's cell follows thermal expansion across a series. Check that a Rietveld fit with the Pawley profile leaves no misfit confined to one family of lines. Start a doubtful pattern from a neighbouring pattern's widths.

**Where an extraction's reflections overlap.** `result.data_support.shells` splits the reflection count and the overlap-corrected count (Altomare 1995) by d, largest d first. `SolveCost.from_pawley(...).shells` carries the same table into a solve, every phase pooled. Where a shell's effective count falls behind its count, its reflections share their intensity with stronger neighbours, and fewer of them are independent observations. A weak line beside a strong one lowers it, and so does an exact coincidence (cubic (300)/(221)) at any resolution. It cuts no data.

## §3 rule 7 — before you tie

Compare the free values first. A pair that differs by more than about two
combined esds, √(σa²+σb²), says the atoms are not in one environment, and a tie
would replace a measurement with an assumption.

Every tie is recorded as a `set_tie` history node and restored by a checkout, so
a constrained protocol replays as one. Symmetry outranks a user tie: a
cell axis the space group already ties and a coordinate behind its site-symmetry
direction are refused by name rather than silently ignored. A path a `lebail` or
`pawley` fit holds fixed is accepted, and the tie acts in the next Rietveld fit.

## Step 12 — the esd trio

`esd_inflation` (Bérar-Lelann) is one scalar on every esd, and is about 1.13
even for white residuals. `report.identifiability` also gives `delta_r_slope`
and `delta_r_intercept`: a slope above 1 can mean σ is underestimated, or that the model misfits.

## Step 13 — the exchange row

An `exchangeable=True` row says a held parameter's signature lies inside the
fitted span (`r2` → 1) and its fitted partner stands far from its null. `r2`
cannot say which of the two is physical. The swap is in
[history](history.md). `identifiability_clause` is `None` when no report was
built or nothing crossed a comment threshold, never a verdict.

## Step 16 — where the CIF puts the R factors

`write_refinement_cif` writes them as `_refine_ls_R_I_factor` and
`_refine_ls_R_factor_all` on each phase's own block, beside a
`_pd_proc_ls_special_details` that states the esd method in full, as McCusker §10 requires: the base estimator √diag(χ²_red·(JᵀJ)⁻¹), then the Bérar-Lelann factor it was multiplied by.

## §4 — adding a parameter: what `compare_freed` says

BIC counts independent observations. A powder residual is serially correlated,
so at raw N almost any χ² gain passes. `compare_freed` charges N/f², with f the
fit's `esd_inflation`.

`suggest()` predicts ΔBIC at N/f² before you free anything. After the fit,
compare the two fits:

```python
trial = ref.branch()
trial.run_stage(data, rx.Stage("occupancy", ["phases.0.atoms.2.occ"]))
c = rx.report.compare_freed(ref, trial)
[(p.path, p.t_ratio) for p in c.freed], c.delta_bic, c.delta_bic_raw_n
```

Read `c.diagnostics` first: after `COMPARISON_UNCONVERGED`, quote neither
number. Then the t-ratios; an `at_bound` row's t is no Wald number. A block can
carry a positive ΔBIC while no member's |t| reaches 2, so the block moves the
fit and none is measured. A ΔBIC far from t² − ln N_eff for one parameter means
f moved between the two fits. `predict_then_verify` carries the same record on
`VerificationOutcome.comparison`, beside its 1 % χ² rule.

By hand, for a pair `compare_freed` refuses as not nested, remember that
`result.statistics.chi2` is reduced. Multiply each by its own N − P before
`rx.report.delta_bic`, and pass `n_effective=`. The reduced pair costs about
one unit of raw-N ΔBIC per added parameter.

## §4b — `unmatched_calc` answers in Rietveld mode only

Le Bail and Pawley clip each intensity at zero, so a predicted line with
nothing under it is assigned nothing. `PawleyValidation.predicted_but_absent`
is the count that sees it. The same clip hides a background set too high, as
intensities pinned at zero.

## §4b — QPA and the background

`report.background.absorption` gives, per parameter, the share of its column
the background block can reproduce. A background that is too flexible wins on
Rwp and GoF while it biases B and the scales, and it can drive Biso negative. The too-stiff side has no guard but the off-region numbers (rule 14).
A large `lebail_gap.ratio` here means the intensity model is wrong, and so are
the fractions. A P-spline λ tuned by hand on 1.5 or older does not carry over.

## §4b — the two QPA rules the round robins own

Madsen et al., 2001, *J. Appl. Cryst.* **34**, 409; Scarlett et al., 2002, *J.
Appl. Cryst.* **35**, 383.

- A Rietveld σ(W) reflects only the fit's mathematical precision and is "not
  necessarily related to the accuracy". Judge a fraction against the published
  participant spread, never against its own esd.
- Microabsorption is the largest physical obstacle to X-ray QPA and "may prove to be insurmountable in some circumstances". A Brindley correction applied
  where none is needed *reduces* accuracy (their sample 1 and synthetic bauxite;
  `BRINDLEY_OUTSIDE_REGIME`).

## §4b — a short range measures a scale only together with its B

Where a phase's reflections sit at one d-spacing, or it has fewer reflections
than scale and displacement parameters, scale and B are one number. The stage
holds B and fires `SCALE_B_INSEPARABLE`: quote the fraction with that
condition. Reflections a little apart in d are not held, so read an impossibly large fraction esd as a limit of the fitted range, and
widen the range.

## §4b — a trace phase's esd describes one basin

`weight_fraction_stderr` is the curvature of χ² at the converged point, so it
describes the basin the fit stopped in and no other. A weak phase's scale
trades against its width: broadened far enough, its peaks become a hump the
background shares, and its scale can then grow at almost no χ² cost. That ridge
can hold separate basins, each with ordinary curvature and a tight esd, and the
fit reports whichever it reached.

`QPA_ESD_UNAVAILABLE` (warning) is a different `None`: every
`weight_fraction_stderr` is absent because the scale `where` names has no
gradient at any value, so the data cannot measure it. Do not propagate the
scale esds by hand. Every fraction divides by Σ S·ZMV, so a propagation without
that term quotes each fraction as if the phase were known, which an agent did on
16 of 48 patterns of a real series. The fractions themselves are the fit's.
Remove the phase and refit for esds, or run `ref.profile_fraction(data, phase)`
for a range. A scale that refined to 0.0 keeps its esd, reads `at_bound=True`
and fires `FLOOR_HIT`, even when `PHASE_UNCONSTRAINED` is silent because the
scale is the phase's only free parameter. It usually means the phase is absent.

`profile_fraction` pins each of the phase's free width terms at 12 widths (`axes=`
names one), refits the rest, and reads the fraction and χ² at each:

```python
profile = ref.profile_fraction(data, "CaF2")   # 12 refits per free width term
profile.range_low, profile.range_high, profile.excess, profile.fit_admissible
[(p.fwhm, p.weight_fraction, p.delta_chi2, p.admissible) for p in profile.points]
```

`range_low` to `range_high` spans the fractions the data accept at 95 %, on the scale
of the quoted esds; the full range can be wider. `excess` is the farthest accepted fraction from the fit's, in units of
1.96 esd, and `QPA_FRACTION_RANGE` (info) states it. `fit_admissible=False` means a
pinned refit beat the fit, so the fit is not in the lowest basin. Do not scan the scale
by hand instead: the phase is held once it is too weak to see, so the scan stops short.

A width profile cannot see the ZMV family. A wrong multiplicity or setting (`SITE_SNAPPED_TO_SPECIAL_POSITION`, `SPACE_GROUP_SETTING_ASSUMED`) is a fixed multiplicative offset on one phase at an unchanged Rwp.

## §4b — one fit, two answers

A LaB₆ pattern with an unmodelled guest atom converges at GoF 2.97, and the report
suggests no action. Its intensity errors alternate in sign from line to line, which
scale, ADPs and texture cannot produce, and the Le Bail gap ratio is 2.9. Phase ID is
**done**. A structure determination is **not**: its next move is chemistry, since
finer profile corrections cannot help.

Disordered guests or solvent in pores (McCusker et al. 1999 §6): take the scale from the high-angle data and `ref.hold` it, find the missing density in a difference Fourier map, add an atom there with free `occ` and a large `biso`, and `ref.unhold` the scale once every guest site is in; `BISO_UNUSUALLY_LARGE` on it is expected. Its electron count depends on that `biso`, a model error no esd carries: check it against an independent loading (TGA, an isotherm).

## Microstructure: what a domain size is, and what it is not

`result.microstructure` reads each of a phase's four sample-broadening
coefficients as the quantity behind it (a **coherent domain size** in Å from the two 1/cosθ terms, a dimensionless Δd/d from the two tanθ terms), with an esd, or a named reason there is none (`MicrostructureTerm.unavailable`:
`at_zero`, `no_wavelength`, `not_measured`).
A width within 1.645 esds of zero carries a one-sided 95 % bound,
`MicrostructureTerm.lower` (size) or `.upper` (strain): quote that, never
its `value ± esd`.

**A domain size is not a particle size.** `Phase.particle_radius_um` is a
different quantity for a different correction, the absorption path through a
grain; profile broadening measures the coherent domain inside it, which is
smaller and unrelated. Reporting one as the other is the commonest way to
misread this block.

**It is not a two-figure number either.** The Scherrer constant moves 10-20 %
with crystallite shape, and the codes disagree about which constant and which
measure of breadth: rietx reads the FWHM with K = 0.9, GSAS-II the FWHM with
K = 1, FullProf the integral breadth — which for a pure Lorentzian is 1.571×
rietx's answer. Quote the size as an order of magnitude with the `scherrer_k`
the block carries, and quote a Δd/d with its convention (rietx's is the FWHM of
the d-spacing distribution; GSAS-II's `mustrain` is twice it, FullProf's
apparent strain half of it before the breadth factor).

**Read `separable` before either number.** Over a short 2θ range 1/cosθ and
tanθ are one curve, so the fit trades a size against a strain at no cost in
Rwp. `PhaseMicrostructure.separable` is the width trend's own verdict and
`size_strain_collinearity` the correlation it was decided on. `False` means collect a wider range. Refining one of the
pair and holding the other is not a workaround: the answer then depends on
which was held.

**Then read `size_agreement`.** rietx registers the Gaussian and Lorentzian
halves of each mechanism as independent columns, where GSAS-II refines one
magnitude and a mixing coefficient. Nothing makes them agree, so the ratio is a
measurement: far from 1 means the two describe different specimens and neither
is quotable alone.

**In a joint fit, read the size and never the degrees.** The Lorentzian size coefficient is
proportional to λ and the Gaussian one to λ² (`SIZE_LAMBDA_POWER`), so `JointRefinement` normalises the shared column
and reports it at pattern 0's wavelength, saying so through
`SIZE_NORMALISED_ACROSS_WAVELENGTHS`. Each pattern's own structure copy
carries the coefficient it needs; the crystallite behind them is one number.

**`SIZE_UNUSUALLY_SMALL` and `STRAIN_UNUSUALLY_LARGE` flag a coefficient
outside its usual range, and `BOUND_HIT` or `FLOOR_HIT` on the same path says why it stopped
there:** a width term pinned to a bound is a held value, not a measurement,
and reads no differently in the table until you check for it.

