# 5. Read numbers, not pixels

Load it when a fit has converged and you are about to quote, compare or believe one of its numbers.

*A reference file of the `rietx` skill. The body it belongs to is [`SKILL.md`](../SKILL.md); section numbers are the ones the body cites.*

```python
report = ref.report(plan="mccusker_structural")  # the plan supplies the Layer-2 veto
```

- **Layer 0** — model-free, always trustworthy: regions, per-region χ² share,
  residual peaks. Use this when the fit is bad.
- **Layer 1** — gated linear attribution: per region, how much of the misfit is
  a position error, a width error, an intensity error, a mixing error, an
  asymmetry error, with esds and each term's *share* of the explained misfit.
- **Layer 2** — typed suggested actions from a closed enum, by the
  share of χ² behind each, with a rationale, `alternatives`, and `vetoed_by`.

The action vocabulary is closed (`ActionKind`). Each action's `rationale` gives its
evidence, `parameter_paths` what it frees, and `execution` how it is carried out:

- **stage**, one `run_stage` over its globs: `refine_zero_shift`,
  `refine_sample_displacement`, `refine_sample_transparency`,
  `refine_capillary_offset_along_beam`, `refine_capillary_offset_across_beam`,
  `refine_cell`, `refine_scale`, `refine_biso`, `refine_profile_widths`,
  `refine_sample_size_broadening`, `refine_sample_strain_broadening`,
  `refine_axial_asymmetry`.
- **advice**, an edit that is yours, with `parameter_paths` empty by design:
  `increase_background_flexibility`, only ever in another action's `alternatives`.

`report.texture` ranks the axes of a preferred orientation, and no action follows from
it. Declare `Phase.preferred_orientation` on the axis you choose. In a cubic
phase `r` stays at the default 1 (⟨cos²α⟩ is 1/3 for every axis) and
`FLAT_DIRECTION` names it. Fit from a start on each side of 1, the first from the
candidate's `march_coefficient` unless `None`. Where the two fits are about as good,
`r`'s side is not fixed by the data. A phase
with no single fibre axis takes `Phase.texture` instead, at order 4 (6 on good data).
Judge that by `result.texture` and the composition.

Use `plot_for_vlm()` to check a conclusion you already reached from numbers,
never to reach one.

**A polar group's origin along its axis is not measured.** In P 6₃ m c, P 4 m m,
Pna2₁ and the other polar groups the whole structure can slide along the polar
axis without changing any intensity, so every z a plan frees along it is quoted
with a small esd for a number the data does not fix (`FLAT_DIRECTION`, ρ = −1),
or, with three or more sites, with none (`COVARIANCE_DIRECTION_DISCARDED`).
Set `phase.floating_origin = "hold"`, or call `ref.hold_floating_origin()` for
every phase, before the fit. The parameter table then holds, per such axis,
one atom DOF a shift along it moves, and the fit reports `ORIGIN_FIXED_ON_POLAR_AXIS`
(info; `where` names the held DOF). Quote that atom's coordinate as fixed, with
no esd, and read the other atoms' z as relative to it. `unhold` on the held DOF
sets the field back to `None`. `ORIGIN_NOT_FIXED` (warning) says every DOF the
shift moves was tied or held, so the flat direction is still there. Nothing is held
unless you ask. `"centroid"` instead restrains a data-weighted centroid
(Flack & Schwarzenbach 1988): every z keeps an esd quotable alone, and the
diagnostic lists each site's weight; one tied to another phase is refused. (Measured:
synthetic zincite under `mccusker_structural`, O at 0.38231(57) held, each z
±0.00039 under the centroid, against ±0.00029 on each z unheld; WP-1912.)

**A symmetry-lowering can win ΔBIC and gain nothing where it splits.** Two fits
of one pattern, a model and its lowering (cubic, tetragonal): ΔBIC (judging.md §
adding a parameter) and a nested F-test say it paid for itself, not where, so neither settles
which space group. `rx.report.split_localisation(higher, lower)` shares the
Δχ² among the windows of the reflections the lowering splits, the unsplit ones
and the rest; read `split_share` against `split_point_share`. (Measured:
synthetic Cu, tetragonal against cubic. A truly tetragonal specimen gave ΔBIC
+190 at N/f² and +68 % of the Δχ² on 3.2 % of the points. A cubic specimen with
a {hhh}/{h00} peak shift gave ΔBIC +25 and −30 % on 4.9 %. Issue #219 is the
laboratory case.) Both fits must share channels, intensities and σ, or it
raises.

**Ask which setup an instrument profile came from before you quote a size from
it.** A profile from other slits or optics gives a wrong size at the same Rwp, and
nothing warns.

**Before a joint fit, fit each pattern alone and compare the cells.** A wrong
wavelength in one pattern moves the shared cell with no finding. Hold the best
calibrated pattern's wavelength, free the other's
(`pattern.1.instrument.source.lines.0.wavelength`), and read
`WAVELENGTH_CALIBRATION` on `result.patterns[1].diagnostics`. A one-pattern fit
with a cell free refines its wavelength only against a phase whose whole cell
you fixed (`ref.hold("phases.0.cell.*")`), with every other cell free or fixed by
you too, and nothing fixed that an earlier stage refined. Otherwise the stage leaves it fixed: `WAVELENGTH_NOT_FREED`.

**Ask for a torsion before you change the model.** `result.geometry.torsions`
holds the torsion angles over bonded chains, Klyne-Prelog's sign in
(−180°, 180°], at most 36 about each atom (`notes` counts the rest). For a row
the table left out, call `ref.geometry({"torsions": [["C1", "C2", "C3",
"C4"]], "distances": [["O1", ("N2", "2_555")]]})`: a label alone takes the
image nearest the atom before it, and `(label, "n_klm")` names one. Its esds
come from the last fit's covariance, which an edit or a checkout drops, after
which every esd is `None`. A result saved before schema 0.60 reopens with
`torsions` set to `None`, meaning "not listed", where `[]` means none were
found; `ref.geometry()` lists them, without esds. (Measured: WP-1815, the
published torsion loops of a TOPAS-6 and a SHELXL refinement reproduced to
their printed digits.)

**A bond inside a rigid body has no esd until the body refines it.** Its row
in `result.geometry.distances` has `stderr` `None`, because the template fixes
it. To quote it, build the body as a Z-matrix,
`zmatrix_body_from_atoms(phase, labels, name, tree=bonds)`, and free that
line's length, `phases.i.rigid_bodies.b.zmatrix.k.r`; the row then carries the
length's esd. The tree leaves one bond of each ring out, and a freed length
moves that bond too, so put the bond you quote in the tree. (Measured:
WP-1814, acridine IX, C2–C3 1.415(11) Å freed in the body, 1.421(16) Å with
every atom free.)
