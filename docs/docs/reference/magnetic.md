# Magnetic refinement

This page gives the magnetic side of a refinement: the satellite test for intensity the nuclear model leaves unexplained, how a moment and its magnetic space group are stated, what the fit reports about a moment, the magnetic peak width, and `solve_magnetic` with the answer it returns.

The magnetic term is a neutron term.
It enters a constant-wavelength neutron pattern and nothing else.
[Patterns and structures](data.md#propagation-vector) gives the phase fields that declare a propagation vector, a magnetic space group and a moment, and [Structure files](structure-files.md) gives what a magnetic CIF reads and writes.
[Magnetic phases in TOPAS and FullProf files](foreign-magnetic.md) gives how one crosses to those programs.
The magnetic structure factor and the dipole approximation are in [Intensities](../theory/intensities.md#the-magnetic-structure-factor).

## Satellite evidence

`FitReport.satellites` tests whether the intensity a fit leaves unexplained indexes as magnetic satellites.
It needs a cell, a space group and a wavelength.
A satellite is a position, so no moment, form factor or magnetic symmetry enters, and the test can run before you decide to build a magnetic model.

For each phase it sorts the positive residual peaks into three places, and scores only the third.

1. On a calculated line: a nuclear misfit, or a k = 0 magnetic structure whose intensity falls on the nuclear reflections. The test cannot tell those apart.
2. On a reciprocal-lattice point that a glide or screw absence of the assumed space group forbids. These peaks need no propagation vector.
3. Neither: the only peaks a satellite is needed to explain.

For those it generates the satellite positions Q = H ± k for an enumerated set of candidate propagation vectors k, and counts the peaks within {{ VALIDITY_RADIUS_FWHM }}·FWHM of a satellite, the report's own validity radius.
It publishes the whole ranked list, since the top k is a hypothesis to test, not an answer.

<!-- api-doc: no-exec — it needs a refinement that has run -->
```python
report = ref.report()
arm = report.satellites[0]
print(arm.note)
for c in arm.candidates[:3]:
    print(c.vector, c.matched, "of", arm.n_unexplained)
```

| Field | Is | Reads as |
|---|---|---|
| `SatelliteEvidence.phase_index` | which phase | its position in `Structure.phases` |
| `SatelliteEvidence.radiation` | `"neutron"` or `"xray"` | read off the phase's own scattering amplitude |
| `SatelliteEvidence.n_residual_peaks` | positive residual peaks before the sort | |
| `SatelliteEvidence.excess_on_nuclear_lines` | residual peaks on a calculated reflection | a nuclear misfit or a k = 0 structure; not scored |
| `SatelliteEvidence.excess_on_absent_lattice_lines` | residual peaks on a reciprocal-lattice point the assumed group's glide or screw forbids | four causes the test cannot separate ([Forbidden lattice points](#forbidden-lattice-points)); not scored |
| `SatelliteEvidence.n_unexplained` | peaks at neither, the ones the ranking was scored against | zero means nothing needed a satellite, which is not a result about the specimen |
| `SatelliteEvidence.declared_k` | the k the phase already declares, or `None` | the test still scores, since a declared k does not say whether another explains the rest |
| `SatelliteEvidence.generator` | the candidate set used | `zone_boundary_candidates` in a report |
| `SatelliteEvidence.candidates` | the ranked list, one `SatelliteCandidate` each | empty when there was nothing to score |
| `SatelliteEvidence.note` | the findings, as sentences | never empty |
| `SatelliteCandidate.vector` | the plain spelling, `(0, 0, 1/2)` | what to type into `Phase.propagation_vector` |
| `SatelliteCandidate.k` | the three exact rationals | |
| `SatelliteCandidate.name` | a positional label, `k1`, `k2`, … | stable within one candidate set, and nothing else |
| `SatelliteCandidate.cdml` | the CDML k-label | always `None` in this version, since the tables are not in the package and a made-up label would pass for CDML |
| `SatelliteCandidate.matched`, `SatelliteCandidate.matched_fraction` | how many unexplained peaks this k accounts for, and that count over `n_unexplained` | the ranking key |
| `SatelliteCandidate.worst_offset_deg` | the largest Δ2θ among the matched peaks | `None` when none matched |
| `SatelliteCandidate.n_satellites` | satellite positions this k puts in the fitted range | a k with many positions matches peaks by being everywhere |
| `SatelliteCandidate.star_size` | arms of the star of k | |
| `SatelliteCandidate.minus_k_distinct` | whether −k is a second vector | false when 2k is a reciprocal-lattice vector; the test respects centring. in the default candidate set only (⅓ ⅓ 0) and (⅓ ⅓ ½) on a hexagonal lattice are true, since 2k is not a lattice vector there |

The candidate set is enumerated, not searched: the zone-boundary vectors where k ≡ −k on the phase's own lattice (2k a reciprocal-lattice vector), plus (⅓ ⅓ 0) and (⅓ ⅓ ½) on a hexagonal P lattice, one per star. These two are the K and H points, which an R lattice does not have in either setting. A child that states its cell through a parent (`Phase.parent_cell`) takes them from the parent, carried into its own axes.
On a primitive lattice those are {0, ½}³ without the origin; on a centred one they are not, and F adds the X points (1 0 0), (0 1 0) and (0 0 1).
An incommensurate k is outside it, and so is any commensurate k it does not list, so a good pattern can score nothing.
`solve_magnetic` takes another candidate set through `generator=`.

A match count has no chance baseline.
On the Cr<sub>2</sub>WO<sub>6</sub> pattern at 4 K from the GSAS-II *Magnetic-II* tutorial (HB-2A, λ = 2.4067 Å), against a nuclear model refined from the 150 K pattern, the two best candidates each index 2 of the 5 unexplained peaks, from 50 and 56 satellite positions.
At 150 K, above the ordering temperature, the best candidate also indexes 2 of 5.
Read `SatelliteCandidate.n_satellites` beside `SatelliteCandidate.matched`.
The note quotes both for the best and the runner-up, and says when they tie, since the ranking then breaks only on offset and name.

The ranking means nothing in two cases, and the note says so.
With k = 0 the satellites coincide with the nuclear reflections, so a Le Bail extraction absorbs the magnetic intensity into the nuclear intensities.
A k = 0 structure and a nuclear misfit then look alike, and a pattern of the same specimen above its ordering temperature is what separates them.
On an X-ray pattern, intensity at G ± k is a superstructure reflection, at the same positions and with a different meaning.

To test a candidate, declare it as `Phase.propagation_vector` and refine in Le Bail or Pawley mode, where the satellites become reflections that can take intensity, and whether they do is the measurement.
To rank a grid of k first, call `rietx.indexing.ksearch.search_kvector`; {ref}`ch-k-search` gives its chance level.

### Forbidden lattice points

A peak on a forbidden lattice point is forbidden under the space group the fit assumed, and four causes can put one there:

- a true nuclear group that lacks the glide or screw, so the assumed group is too high;
- λ/2 contamination from the monochromator;
- an impurity line that lands on the point;
- on neutrons only, a k = 0 magnetic structure, whose structure factor is an axial vector and can obey the complementary absence rule {cite}`gallego2012`.

The note names all four, or the first three on an X-ray pattern, and `excess_on_absent_lattice_lines` says only that these peaks need no k.
On the Cr<sub>2</sub>WO<sub>6</sub> 4 K pattern four residual peaks sit on forbidden lattice points, among them the (0 0 1) and (1 0 2) regions; on the 150 K pattern none do.

### Centring-forbidden positions

An integer (h k l) that the lattice's centring forbids, such as (1 0 0) on an F lattice, is not a reciprocal-lattice point, so a peak there is counted in neither of the two lists above, and stays among the unexplained peaks, scored like any other.
The note then says how many unexplained peaks sit on such positions, out of how many lie in range, and names the strongest by height in σ and (h k l).
It lists the causes it cannot separate: a lattice less centred than the one assumed, λ/2 contamination when the group allows (2h 2k 2l) (centring, glides and screws all count), an impurity line, and on neutrons a magnetic structure whose propagation vector is such an integer vector.
On the GSAS-II *Magnetic-IV* (Pr,Sr)MnO<sub>3</sub> pattern (space group `F m m m`) the strongest residual peak sits on (1 0 0).

## Moments

A moment is a site attribute, `Atom.moment`, holding a `Moment`.
It needs a magnetic space group on its phase, `Phase.magnetic_symmetry`, holding a `MagneticSymmetry`.
The nuclear and magnetic contributions share the phase's one `Phase.scale`, and phase quantification never sees a moment.
A separate magnetic phase would double the specimen's mass in a phase fraction, and a second magnetic scale would let a wrong moment fit well, so neither is offered.

<!-- api-doc: no-exec — it needs the reader's cell and other sites -->
```python
from rietx import Atom, Moment, Parameter, Phase

mn = Atom(label="Mn", species="Mn",
          x=Parameter(value=0.0), y=Parameter(value=0.0), z=Parameter(value=0.0),
          moment=Moment.from_values((0.0, 0.0, 4.6), "Mn2+", vary=True))
phase = Phase(name="MnF2", space_group="P 42/m n m", cell=cell,
              atoms=[mn, f_site], magnetic_symmetry="136.499")
```

### Magnetic space group

| Field | Holds |
|---|---|
| `MagneticSymmetry.operations` | the magCIF `_space_group_symop_magn_operation.xyz` loop: operations in `x,y,z` form, each ending in a time-reversal sign, as in `"-x,-y,z,-1"` |
| `MagneticSymmetry.centerings` | the `_space_group_symop_magn_centering.xyz` loop, the identity included |
| `MagneticSymmetry.bns_number`, `MagneticSymmetry.og_number`, `MagneticSymmetry.uni_number` | the group's numbers, filled when the group was given as a number |
| `MagneticSymmetry.symbol` | a record you may set; nothing reads it |
| `MagneticSymmetry.setting` | the magCIF `transform_BNS_Pp_abc` to the BNS standard setting, a record |
| `MagneticSymmetry.parent` | the parent the phase is stated against, a `MagneticParent` record, or `None` where nothing names one |
| `MagneticParent.space_group` | the parent's symbol, magCIF's `_parent_space_group.name_H-M_alt` |
| `MagneticParent.child_transform_Pp_abc` | the (P,p) from the parent's setting to this phase's cell, `_parent_space_group.child_transform_Pp_abc`, as in `"2a,b,c;0,0,0"` |
| `MagneticParent.propagation_vectors` | every parent k the file states, in its order, each three strings as written and never reduced, so an integer k in a centred parent stays a zone-boundary vector; `None` where none is stated |

The operator list is the model.
A UNI, BNS or OG number in its place, as `"136.499"` above, is resolved through spglib's database into that list, and fills the three numbers; `setting` is `"a,b,c;0,0,0"`, or `None` where the database's operators are not the published setting.
Nine numbers are refused, since their two settings differ by an axis exchange ([the nine](structure-files.md#writing-a-magcif)).
A Shubnikov symbol is refused, because no dependency here parses one.
A list that is empty, lacks the identity or is not closed under composition is refused.
`MagneticSymmetry.group` returns the operator algebra.

A magnetic space group has to be a symmetry of the structure it decorates, mapping the cell and every atom with its moment onto itself.
A number resolves to the group's default setting, which can disagree with the nuclear phase beside it: a type-IV group next to the symbol of its unprimed operations, a BNS default origin that is not the nuclear group's, or a b-unique number on a c-unique cell.
Each would build a different structure from the group's, so the readers and `Refinement(...)` refuse it by name.
State the nuclear operations with the translation in `Phase.symmetry_operations`, give the operator list in the nuclear setting, or pick the matching setting with `rietx.crystallography.magnetic.operators.database_settings` and `rietx.crystallography.magnetic.operators.magnetic_group`'s `hall_number=`.

### Moment components

| Field | Holds |
|---|---|
| `Moment.crystalaxis_x`, `Moment.crystalaxis_y`, `Moment.crystalaxis_z` | the components in μ<sub>B</sub>, as `Parameter`s |
| `Moment.ion` | the magnetic form-factor key, such as `"Cr3+"` |
| `Moment.g` | the Landé g factor, or `None` |

`Moment.values` returns the three components, `Moment.vary` says whether any of them asks to refine, and `Moment.from_values` builds a block from three numbers.

The components follow the magCIF `_atom_site_moment.crystalaxis_*` convention: components along unit vectors parallel to the a, b and c axes.
That basis is oblique whenever the cell is, so on hexagonal axes the moment (1, 1, 0) is 1 μ<sub>B</sub> and not √2.
The components are not what refines: the least-squares problem sees `phases.*.atoms.*.moment.dof*`: a modulus in μ<sub>B</sub>, then one or two angles inside the subspace the site symmetry allows ({ref}`sec-moment-dofs`).
The components are written back from those at the end of each stage and carry no esd.

`Moment.ion` is not `Atom.species`.
The neutron scattering length is keyed by nuclide and the form factor by oxidation state.
An ion the table does not carry is refused by name rather than mapped to a neighbour.
State the charge: an ion is `"Fe3+"`.
The neutral atom is written with a 0, in the configuration `approximation_name` names: `"Ru0"` is neutral Ru 4d<sup>7</sup>5s, not Ru<sup>+</sup>, and `"Pd0"` is neutral Pd 4d<sup>9</sup>5s <sup>3</sup>D.
A bare symbol (`"Fe"`) is refused, in a magCIF, a `solve_magnetic` site and `Moment.ion` alike, because the moment depends on the oxidation state and the symbol leaves it open.
The refusal lists the ions the table carries for the element, each with its share of that element's reports in one ICSD census {cite}`ding2020`, and the neutral spelling.
The shares say how often each ion is reported, not which one your site is.
The table serves every row on s = sinθ/λ ≤ {{ TABLE_S_MAX }} Å<sup>−1</sup> and refuses a reflection past it at the stage compile (the rows, footing and free-ion caveat are in {eq}`int-ff-tail`'s theory section).
Leave `Moment.g` as `None` for a 3d or 4d ion, where the spin-only g = 2 makes the ⟨j<sub>2</sub>⟩ term of the dipole approximation vanish.
Set it for a 4f or 5f ion, where that term does not vanish: an absent g there is refused, because a default would drop a term worth tens of per cent at high angle.

### Refused declarations

Each is refused where it is made, since nothing later can rescue it:

- a moment on a phase with no `Phase.magnetic_symmetry`, which leaves no allowed subspace to refine in;
- a moment outside the subspace its site allows, which means the structure and the group disagree;
- a moment on a site that also carries `Atom.aniso`;
- a free moment that is exactly zero, because the magnetic intensity goes as m² and its derivative vanishes there; seed a physical estimate, such as 1-5 μ<sub>B</sub> for a 3d ion;
- a phase that declares both `Phase.propagation_vector` and `Phase.magnetic_symmetry`, which state one magnetic structure two ways.

A moment refines against a `neutron_cw` pattern only.
On an X-ray pattern in a joint fit the magnetic term is not built, so the moment has no gradient and the report no moment row for that pattern.
Any other source kind is refused by name.

## Moment evidence

`FitReport.magnetic` holds one `MomentEvidence` per magnetic site.

<!-- api-doc: no-exec — it needs a refinement that has run -->
```python
report = ref.report()
row = report.magnetic[0]
print(row.magnitude, row.magnitude_esd, row.supported, row.unmeasured_directions)
```

| Field | Is | Reads as |
|---|---|---|
| `MomentEvidence.phase`, `MomentEvidence.atom` | which site | the labels you gave, which may repeat across phases. A phase that states its cell through a parent (`Phase.parent_cell`) is named with the parent's setting, the transform and its magnetic group's BNS number, each with its crystal system |
| `MomentEvidence.path` | the site's modulus parameter, `phases.*.atoms.*.moment.dof0` | the key to the same number in `RefinementResult.parameters` |
| `MomentEvidence.ion` | the form-factor key in force | |
| `MomentEvidence.magnitude`, `MomentEvidence.magnitude_esd` | the refined modulus and its esd, μ<sub>B</sub> | the esd is copied from `RefinementResult.parameters`, Bérar-Lelann inflated like every esd; `None` when the block did not refine |
| `MomentEvidence.magnitude_from_components` | \|m\| recomputed from the components with the oblique metric | equal to the modulus unless the last stage moved α, β or γ; a 41 % gap on a hexagonal cell is what a Euclidean norm gives |
| `MomentEvidence.crystalaxis` | the three components the modulus and angles imply | derived, so no esd |
| `MomentEvidence.approximation` | the form factor used, named, and its row's footing | ⟨j<sub>0</sub>⟩ alone, or ⟨j<sub>0</sub>⟩ + (2/g − 1)⟨j<sub>2</sub>⟩ with g; then Brown's row, naming its computed tail only when the fit's reflections reach past his fitted range, or a computed table; each computed curve with its code and "computed for rietx, not peer-reviewed" |
| `MomentEvidence.free_directions` | every direction the site symmetry leaves free | `"polar"`, `"azimuth"` |
| `MomentEvidence.unmeasured_directions` | those the powder average did not determine | held, so they carry no esd |
| `MomentEvidence.paired_with` | the paths of other sites this modulus is powder-degenerate with | empty for an ordinary site; [`MOMENT_PAIR_DEGENERATE`](diagnostics-structures.md#moment_pair_degenerate) names the pair |
| `MomentEvidence.paired_magnitude`, `MomentEvidence.paired_magnitude_esd` | the pair's quadrature sum √(Σm²) and its esd from the fit's covariance | the number the powder measures for a degenerate pair; `None` otherwise |
| `MomentEvidence.cosited_with` | the other atoms on its position (mixed occupancy) | empty for a lone atom |
| `MomentEvidence.cosited_magnitude`, `MomentEvidence.cosited_magnitude_esd`, `MomentEvidence.cosited_esd_excludes` | the moment per position \|Σ occ·m\|, μ<sub>B</sub>, its esd, and the stationary angles the esd omits | form factors at Q → 0; esd `None` without the covariance |
| `MomentEvidence.cosited_delta_chi2_zero` | the rise of χ² with that moment held at zero, the rest refitted, in χ²<sub>red</sub>·f² | `None` for a lone atom or no refit |
| `MomentEvidence.supported` | whether the modulus is above 0.001 μ<sub>B</sub> and above three of its own esds; co-sited: whether `cosited_delta_chi2_zero` is above 9 | false: no supported moment; `None`: untested |
| `MomentEvidence.note` | a sentence for whichever case applies | empty when there is nothing to add |

[When the data support a moment](../theory/intensities.md#when-the-data-support-a-moment) gives both tests.

### Directions a powder cannot see

A direction the powder average cannot determine is held, not fitted.
After the orbit average, a cubic collinear structure's intensity does not depend on the moment direction, and a uniaxial one measures only the angle to its unique axis.
Those are flat directions of the least-squares problem, so the stage holds them, names them in `StageResult.held`, and reports them in `MomentEvidence.unmeasured_directions`.

The flat rotation is one angle's column only when the frame's polar axis lies along the unique axis, as on tetragonal and hexagonal axes, where the azimuth is held.
On rhombohedral axes the unique axis is [111], so the flat rotation mixes the polar angle and the azimuth.
The fit finds that axis from the two angles' response and turns the moment about it onto the meridian through it, a turn the data cannot see and the fit checks before writing it.
The azimuth is then the flat rotation and is held, and the polar angle measures the angle to the axis.
The turn changes the direction the fit reports.
`StageResult.moment_flat_axes` gives the axis per site, `StageResult.moment_turned` lists the sites turned, and the moment's note says the direction is one of a cone of equally good ones.
Quote the angle to the axis, not the direction.

[Tie a supercell's pairs first](structure-files.md#a-supercell-phase-refined-directly).

### An angle at a symmetry direction

A free angle can end at a direction the site symmetry fixes, such as a moment along a in an orthorhombic group.
It can also end at one the powder average cannot tell from its mirror image, whatever the site symmetry: a moment at 90° to the axis of a uniaxial structure {cite}`shirane1959`, on a site whose symmetry is only an inversion.
The test sees the same vanishing column in both cases, so the finding names both without saying which.
The data determine the angle there, so the fit does not hold it, but its Jacobian column vanishes there, so an esd read from it would depend on where the solver stopped, as would those of everything correlated with it.
After each solve the fit tests for this with {eq}`est-stationary-angle` ([A moment angle at a direction the symmetry fixes](../theory/esds.md#a-moment-angle-at-a-direction-the-symmetry-fixes)).
An angle that passes keeps its value, has no esd, and is named by [`MOMENT_ANGLE_STATIONARY`](diagnostics-structures.md#moment_angle_stationary), or by [`MOMENT_ANGLE_FLAT_ROTATION`](diagnostics-structures.md#moment_angle_flat_rotation) where the fit was left free to turn the moment about an axis the powder cannot see.
`StageResult.moment_angle_tests` holds each round of the test:

| Field | Holds |
|---|---|
| `MomentAngleTest.paths` | the free columns tested together: angles, or a variable of yours that drives only angles |
| `MomentAngleTest.reached` | whether moving them, everything else fixed, drove every column below the floor |
| `MomentAngleTest.statistic` | Δχ² from where the fit stopped to that direction, the other parameters refitted, over χ²<sub>red</sub>·f²; `None` where the direction was not reached |
| `MomentAngleTest.cut` | the 95 % point the statistic is held against: 2.71 for one angle, 4.23 for two, 5.43 for three, 6.50 for four |
| `MomentAngleTest.zeroed` | whether these angles left the covariance |
| `MomentAngleTest.stationary_at` | each angle's value at the direction where its column vanishes, the image nearest the fitted value; empty where the direction was not reached |
| `MomentAngleTest.half_widths` | on a passing round, each angle's distance either side of that direction at which χ², everything else held, rises by χ²<sub>red</sub>·f² |
| `MomentAngleTest.flat_rotation` | on a passing round, each site's flat-rotation check (theory page above) |

`MOMENT_ANGLE_STATIONARY` gives each angle's distance from the direction.
The fit computes no interval for the angle, so its row reads `None` for both `stderr` and `interval`.
To quote the angle, call `Refinement.profile_interval` with its path ([How to quote a parameter that ended on its bound](../guides/interval.md)).
The call steps from the angle's half-width and costs 20-32 refits.
An angle under `MOMENT_ANGLE_FLAT_ROTATION` is the exception: the fit computes its interval and stores it on the row.
Where the interval includes the direction, `MomentAngleTest.stationary_at`, the data cannot tell the moment from one along it.
For a phase that states its cell through a parent (`Phase.parent_cell`), both findings name the direction, and the axis of a flat rotation, as the parent's lattice direction first with this cell's beside it.
They leave the direction out where the round moved a variable of yours, or where the site's other angle is tied.

The modulus of each such site has an esd, which assumes the angles sit on the direction.
So after the last stage, a single-pattern fit computes the modulus's profile interval and stores it on the row as `RefinedParameter.interval`, beside the esd.
On a two-site test set a weak modulus's esd covered the truth 82 % of the time at a nominal 95 %, and its profile interval 93-98 % (issue #1075).
The message quotes each modulus by its interval.
Where the profile found the data χ² below the fit, the message gives the drop and says the interval is measured from the fit.
Where that drop reaches the interval's own cut, the fit did not reach its minimum.
The row then keeps no interval, and the message gives the lowest point and says to refit from it.
A site whose modulus the data do not support (`MOMENT_UNSUPPORTED`) is profiled too, but the message does not read its angles as a direction.

The refits run on a copy, so the history gains no node, and only a fit whose test passed pays for them: 22-36 refits a modulus, 2.5-11.8 s each on the two-site test fits of 0.2-1.2 s.
A sequential series pays it once a pattern, on the attempt it keeps.
A joint fit computes no interval, and its rows read `None`.

## Magnetic peak width

The magnetic peak width, `Phase.magnetic_lor_size`, `Phase.magnetic_lor_strain` and the `magnetic_width` preset are on [their own page](magnetic-width.md).

## `solve_magnetic`

`solve_magnetic` starts from a converged nuclear fit, enumerates the magnetic models, refines one per class the powder cannot separate, ranks them by a criterion that is not Rwp, and abstains when the top classes tie.
It is {ref}`provisional by declaration <provisional-by-declaration>`: the chain of steps is settled and the ranking criterion is expected to change.

<!-- api-doc: no-exec — it needs a converged neutron refinement -->
```python
import rietx as rx

ref = rx.Refinement(nuclear, instrument)
ref.fit(data, plan="mccusker_structural")

solution = rx.solve_magnetic(ref, data, sites=["Mn1"], ion="Mn3+")
print(solution)
if solution.verdict == "solved":
    print(solution.best.bns_number, solution.best.moments[0].magnitude)
solution.write_magcifs("candidates/")
```

`print(solution)` prints the ranked table.

| Argument | Default | Sets |
|---|---|---|
| `phase` | 0 | the index of the phase to solve; every other phase of the nuclear fit is kept in every trial |
| `sites`, `species` | every site whose species is a magnetic form-factor key; a site whose species is a bare element that could carry a moment is refused until `ion` states it | the sites that carry a moment, by label or by species |
| `ion`, `g` | the site's species where the form-factor table carries it; g = 2 for a 3d or 4d ion and the free-ion g for a 4f or 5f ion the species states | the form-factor key and Landé g, one value or a mapping from label or species (one `ion` is read only for the sites `sites` or `species` names, and with neither it is refused where the species of a site taken that way states another ion); a g it had to assume is reported as [`LANDE_G_ASSUMED`](diagnostics-structures.md#lande_g_assumed) |
| `k` | chosen from the satellite evidence | the propagation vector, when a single crystal has given it |
| `top_k`, `k_trials`, `k_tie_width` | 3, 2, 10.0 | how many ranked k to carry, how many to refine in full, and the ΔBIC gap below which two k are not separated |
| `d_min` | 1.5 Å | the d limit the equivalence classes are a statement about |
| `magnitude` | 2.0 μ<sub>B</sub> | the seed modulus |
| `plan` | three stages, `moduli`, `moment` and `all` (`rietx.strategy.magnetic.SOLVE_STAGE_NAMES`) | the stages for every trial and the nuclear reference; they must differ only by the moment paths |
| `tie_width` | 6.0 | the ΔBIC gap below which two classes are tied |
| `generator` | `zone_boundary_candidates` | the candidate k set |
| `nuclear_group` | `"parent"` | the group a k ≠ 0 supercell's atom positions refine under |
| `tie_to_parent` | `False` | hold the magnetic phase's cell at the parent's in a k ≠ 0 trial, another phase's still refining, and tie together the child Biso of one parent atom, in the trial and its reference, reported as [`SOLVE_B_TIED_PER_PARENT_SITE`](diagnostics-structures.md#solve_b_tied_per_parent_site); a class the parent's group cannot state (a k that lowers the crystal class, say) is held whatever it says. With `False`, `nuclear_group="magnetic"` ranks it untied, and also lowers the nuclear group of the classes the parent's group can state |
| `cif_dir` | `None` | a directory to write one magCIF per refined class into, each holding the magnetic phase alone |

### Steps

1. The propagation vector. The satellite evidence sorts the positive residual peaks of the nuclear fit. Peaks on a lattice point the nuclear structure factor forbids are the k = 0 signature and are never scored against a candidate. Otherwise the unexplained peaks are scored against the candidate set, the top vectors are taken, and the rest are kept in `MagneticSolution.k_candidates`. `MagneticSolution.k_route` records the route.
2. The candidates. For each named site, every order-parameter direction of every small irreducible representation with a non-zero multiplicity, each as a magnetic space group in its own cell. A k ≠ 0 candidate is stated in its magnetic supercell, with the anti-centring applied as a constraint on the moment parameters. `MagneticTrial.anti_translation_drift` measures how far the refined structure left its group, and should read zero.
3. One trial refinement per powder-equivalence class. The members of a class are models this pattern cannot tell apart to `MagneticSolution.d_min`. Refining each would give N copies of one answer, so they are named in `MagneticTrial.members` instead, and that they cannot be separated is the finding.
4. The ranking, given in `MagneticSolution.criterion`.

A candidate with more free amplitudes always reaches a lower Rwp, so ordering by Rwp orders by freedom.
The ranking is `MagneticTrial.delta_bic` against a nuclear reference refined under the same stages minus the moment paths, so the two models differ only by the moment block.
Every phase of the nuclear fit is in that reference and in every trial, at its own index, refined under the same stages.
A sample can or an impurity therefore keeps its peaks, which would otherwise be misfit that a small moment cannot outweigh.
The added parameters, `MagneticTrial.n_moment_parameters`, are the rank of the moment rows the trial leaves free, taken over all its sites together before any fit.
A direction a stage held is charged; amplitudes the powder cannot see are not, nor is a moment row the caller's plan never frees (named in `MagneticSolution.caveats`).
The −n<sub>added</sub>·ln N term of ΔBIC charges every extra amplitude {cite}`schwarz1978`, so a nested set of groups reaching one profile ranks smallest group first.
ΔBIC charges N/f² observations in place of the N fitted channels, as `compare_freed` does, with f the Bérar-Lelann factor of the nuclear reference's fit.
Neighbouring channels of one peak share the sign of their misfit, so at the raw count any χ² gain outvotes the parameter penalty.
Before 1.10 the count was N.
On the Cr<sub>2</sub>WO<sub>6</sub> 4 K tutorial pattern f is 3.38, so ΔBIC charges 153 of the 1749 channels, and the winner's lead over the next class falls from 1682 to 143, still far past the tie width.
`MagneticTrial.r_magnetic` is a profile R over the channels the nuclear model puts nothing on, where 1 means it explains none of the intensity there and 0 all of it.
It is reported and ranks nothing.
A supported moment is a condition for winning.
A trial whose every moment fails the support test cannot win whatever its ΔBIC, and neither can one whose ΔBIC is not positive.
When no trial passes both, the verdict is `"nothing to solve"`, or `"abstained"` if no moment has an esd.

Classes whose ΔBIC lies within `MagneticSolution.tie_width` of the leader's are tied on ΔBIC.
A tie is an abstention: `MagneticSolution.tied` names the classes, the verdict is `"abstained"`, and the reason gives each tied class's moment-parameter count and magnetic-only R.
The tied classes come first in `MagneticSolution.trials`, fewest moment parameters first, the order of the convention that reports the highest symmetry the data allow.
Neither the count nor the R ranks them, because ΔBIC already charges each parameter.
Before 1.10 a gap in the magnetic-only R of more than 2 %, and then a smaller parameter count, broke a tie and gave `"solved"`.
The 2 % margin was never measured.
The default width, 6.0, is "strong" on the scale of Kass and Raftery (1995).
A cubic collinear structure gives another abstention: one class, a well-measured modulus and a direction the powder cannot determine, reported in `MomentRow.unmeasured_directions`.

A moment stage over several sites is not convex, and an equal-magnitude start can land in a minimum that is provably not the best, a three-amplitude fit with a worse Rwp than the one-amplitude model it contains.
Compared at such points, the ranking would measure the start.
So every class with more than one magnetic site is refined from each one-site start, the other sites' moments absent, then released, and the best converged minimum is reported.
`MagneticTrial.n_starts`, `MagneticTrial.n_minima` and `MagneticTrial.start` show that sweep, and a class whose starts stopped at more than one place says so in `MagneticSolution.caveats`.
`MagneticTrial.minima` lists every place the starts stopped, with the starts that ended there, its χ², every start's χ², and each site's |m| and esd.
Places are told apart by their moduli, not their Rwp: two starts count apart when some site's |m| differs by more than three combined esds (`SOLVE_MINIMUM_MODULUS_SIGMA`), measured on synthetic k = 0 neutron P n m a sets only.
Two sites related by a translation that leaves the magnetic intensity unchanged at equal Biso can swap moduli for about one unit of χ², so the pattern constrains their sum and difference but not which site carries which: [`MOMENT_MINIMA_TIED`](diagnostics-structures.md#moment_minima_tied) lists the places the starts stopped within the tie width, with the range each modulus spans over them.
Quote the places together, never one alone: the moduli of one place belong together.
Whether two close places are one assignment is not tested.
Only the classes the solve leaves open are read this way, such as the best and those tied with it.
Every start frees the moduli before the directions.
A small moment's direction barely moves the pattern, and the default driver scales every column to the same size, so with both free it took its largest steps along the direction and stopped far from the minimum.

When the fit left channels out, `MagneticTrial.from_leader` says how far each class's calculated pattern is from the leading class's there.
It is a `RivalDifference` with two sums of ((y<sub>rival</sub> − y<sub>leader</sub>)/σ)², one over the channels left out and one over the fitted ones, and the lines with the largest part of the first.
Left out are the excluded regions, the channels outside `two_theta_limits`, and channels dropped for a σ of zero or below.
y is the phases' calculated intensity without the background, since no fitted channel holds the refined background inside a cut.
A sum over the channels left out that is large beside the fitted one means the cut holds lines that separate the two models.
A small sum does not show that the cut was harmless.
It compares two models with each other and neither with the data, so a line that every listed class gets wrong in the same way is not in it.
Nothing is ranked by these numbers and no threshold is applied to them.
In a channel left out, σ never comes from the channel's own counts, since a dead channel's counts are zero.
It comes from the fitted channels: σ² = a + b·y is fitted to them, evaluated at the leading class's calculated intensity on the background interpolated across the cut, and scaled to the median σ² of the fitted channels within 1° of the cut.
A declared hump or a line of a measured blank inside the cut is not in that σ, which makes the sum too large, by up to 2.2 times in the cases tried.
A background of only a few counts also makes it too large: on a simulated pattern with about 4 counts it was 1.3 to 1.9 times the sum at the known σ.

A `plan` that leaves no moment free at its end in some class is refused; `phases.*.atoms.*.moment.dof*` covers every class.

A stage pattern that frees nothing makes the compared models differ from the ones the plan describes, so `solve_magnetic` puts any such pattern in the caveats.
A trial fit or nuclear reference that stops on its iteration budget is continued up to ten times, and one still short is listed and not ranked.

Without a `plan`, the trials and the nuclear reference run no closing stage, so the ranking compares every χ² at the declared stages' windows.
The winner then runs one closing stage from its own fit.
Its moments and their esds, Rwp, GoF and magnetic-only R come from that stage, and a caveat says so.
Its ΔBIC stays the ranking's.
On a synthetic two-site orthorhombic pattern the larger modulus's esd falls from 0.00242 to 0.00151 μ<sub>B</sub>, because the declared windows drop the peak tails.
A `plan` you pass keeps its own `closing_window_tol` for every fit, the winner's included.

`solve_magnetic` refuses a pattern that is not constant-wavelength neutron, a refinement that has not fitted, a phase that already declares a magnetic space group, and a phase that declares a propagation vector.
It refuses a pattern the nuclear fit did not use, comparing the fitted channels and their counts, and names `data.excluded_regions` where only the channels left out differ.
Refit the nuclear model over the changed pattern, then solve.
It refuses a Le Bail or Pawley fit of several phases by the names of the others, because a trial is a Rietveld fit.
An impurity whose atoms you do not know can stay in a Rietveld fit with `Phase.intensities = "pawley"`, and the trials keep it so.
The magnetic phase itself needs `intensities = "structure"`.
At k ≠ 0 a solved phase with an anisotropic displacement block on any atom is refused in every class, with that reason on `MagneticTrial.refusal`; refit it with an isotropic Biso first.
A tie of the nuclear refinement, and any variable it reads, is kept in every trial unless it reaches a path of the magnetic phase, directly or through another tie.
Those are dropped, because each trial numbers that phase's atoms anew, and `MagneticSolution.caveats` names each one and says how to hold its value.
At k ≠ 0 that phase's cell is stated anew too, so there only `tie_to_parent=True` holds it.
Everything else, such as no unexplained intensity or a tie at the top, is reported.

The nuclear model it starts from is the one in the refinement you hand it, fitted without a moment.
[How to refit the nuclear model with the moment present](../guides/moment.md) gives two ways to start from a better one.

### The solution

`solve_magnetic` returns a `MagneticSolution`, whose fields are these.

| Field | Is | Reads as |
|---|---|---|
| `MagneticSolution.verdict` | `"solved"`, `"abstained"` or `"nothing to solve"` | the third is an answer about the specimen |
| `MagneticSolution.reason` | why, in a sentence | never empty |
| `MagneticSolution.criterion` | the ranking rule, stated | the same string every run |
| `MagneticSolution.best` | the winning `MagneticTrial`, or `None` | `None` for every verdict but `"solved"` |
| `MagneticSolution.margin` | the winner's ΔBIC over the best other eligible class | `None` with no winner or no second eligible class; above the tie width otherwise |
| `MagneticSolution.phase`, `MagneticSolution.space_group` | the phase solved | |
| `MagneticSolution.sites` | the sites given a moment | |
| `MagneticSolution.k` | the propagation vector used, as three rationals | `None` when the run stopped before choosing one |
| `MagneticSolution.k_route` | how it was chosen | `"forbidden lattice points"`, `"satellite ranking"` or `"given by the caller"`; `"nothing to solve"`, `"no candidate k"` or `"no satellite arm"` when none was |
| `MagneticSolution.k_reason` | why that k, in a sentence | separate from `reason`, which is the verdict's |
| `MagneticSolution.k_candidates` | the ranked vectors, as (spelling, matched, satellites in range) | empty when the satellite step did not run |
| `MagneticSolution.k_trials` | one `KTrialSummary` per vector refined in full | one row unless a runner-up indexed as many peaks within 0.5° of the winner's worst offset |
| `MagneticSolution.n_residual_peaks` | positive residual peaks of the nuclear fit | before the sort |
| `MagneticSolution.n_on_nuclear_lines` | those on a calculated reflection | not scored |
| `MagneticSolution.n_on_forbidden_lattice_points` | those at a systematic absence | the k = 0 signature |
| `MagneticSolution.n_unexplained` | those at neither | the only ones a k is needed for |
| `MagneticSolution.trials` | one `MagneticTrial` per class: the eligible ones best first, then the rest | refusals and unsupported models included |
| `MagneticSolution.tied` | the class indices inside the tie width | one entry when the verdict is `"solved"` |
| `MagneticSolution.tie_width` | the ΔBIC below which two classes are tied | |
| `MagneticSolution.d_min` | the d limit the classes are a statement about | |
| `MagneticSolution.nuclear_rwp`, `MagneticSolution.nuclear_gof` | the reference fit's agreement | |
| `MagneticSolution.nuclear_r_magnetic` | the reference's own magnetic-only R | near 1 on a nuclear model that explains none of it; the scale every `MagneticTrial.r_magnetic` is read against |
| `MagneticSolution.n_magnetic_channels` | channels in that region | zero makes `r_magnetic` `None` |
| `MagneticSolution.caveats` | what the run wants you to know, as sentences | includes the N/f² count ΔBIC charged, with N and f |
| `MagneticSolution.diagnostics` | structured diagnostics | [`K_VECTOR_UNSEPARATED`](diagnostics-structures.md#k_vector_unseparated), [`MAGNETIC_SUBGROUP_PREFERRED`](diagnostics-structures.md#magnetic_subgroup_preferred) and the assumed ion and g among them |
| `MagneticSolution.subgroup_audit` | the winner's maximal magnetic subgroups at its k, each refitted from the winner's solution, one `SubgroupAudit` each | empty when k ≠ 0, or when no class already enumerated is a subgroup |
| `MagneticSolution.subgroup_note` | which subgroup beat the winner and by how much, that none did, or why the audit was not run | set on every solved verdict |
| `MagneticSolution.write_magcifs` | writes one magCIF per refined class, the magnetic phase alone in each, and returns the paths | nothing is written unless you call it or pass `cif_dir=` |

| Field | Is |
|---|---|
| `KTrialSummary.k` | the propagation vector, as three rationals |
| `KTrialSummary.matched`, `KTrialSummary.worst_offset_deg` | the satellite step's score for this k; `None` on a route with no scoring |
| `KTrialSummary.best_delta_bic` | the best eligible class's ΔBIC for this k, or `None` |
| `KTrialSummary.n_refined` | how many of this k's classes refined |
| `SubgroupAudit.bns_number`, `SubgroupAudit.label` | which subgroup |
| `SubgroupAudit.n_moment_parameters` | its charged moment count, as a trial's |
| `SubgroupAudit.delta_bic_over_winner` | ΔBIC with the winner as the restricted model; positive favours the subgroup, `None` when it refused or where either χ² is not positive |
| `SubgroupAudit.status`, `SubgroupAudit.refusal` | `"refined"` or `"refused"`, and why |

### Trials

| Field | Is | Reads as |
|---|---|---|
| `MagneticTrial.class_index` | the powder-equivalence class | stable within one run |
| `MagneticTrial.label` | what the table prints | the BNS number with the irreducible representation and direction |
| `MagneticTrial.representative` | the representation and direction refined | the smallest family of the class |
| `MagneticTrial.members` | every candidate in the class | more than one is the finding |
| `MagneticTrial.site` | the site whose representation produced it | |
| `MagneticTrial.irrep`, `MagneticTrial.direction` | the labels, such as `S2` and `(a)` | |
| `MagneticTrial.bns_number`, `MagneticTrial.uni_number`, `MagneticTrial.msg_type` | what spglib recognised the operator list as | `"unidentified"` and `None` are answers, not errors |
| `MagneticTrial.free_amplitudes` | the representative site's amplitudes before any data | per site; `n_moment_parameters` is the whole model's count |
| `MagneticTrial.determinable_amplitudes` | how many of them a powder to `d_min` can determine | the deficit is the flat directions; `None` on a refused trial |
| `MagneticTrial.status`, `MagneticTrial.refusal` | `"refined"` or `"refused"`, and why | a refusal such as a magnetic orbit that cannot cover the nuclear one |
| `MagneticTrial.fit_status`, `MagneticTrial.reference_status` | the trial fit's status and its nuclear reference's, after the continuations | anything but `"converged"` lists the trial and leaves it out of the ranking |
| `MagneticTrial.stopped_short` | which of the two stopped short, in words | `None` when both converged |
| `MagneticTrial.rwp`, `MagneticTrial.gof` | the trial's own agreement | context, never the ranking key |
| `MagneticTrial.delta_bic` | the ranking quantity | positive favours the magnetic model; `None` on a refused class, and where either χ² is not positive |
| `MagneticTrial.r_magnetic` | the magnetic-only R | read against `MagneticSolution.nuclear_r_magnetic` |
| `MagneticTrial.n_moment_parameters`, `MagneticTrial.n_free_parameters` | the moment parameters the ΔBIC charges, held rows included, and the whole free count | `None` on a refused trial |
| `MagneticTrial.moments` | one `MomentRow` per site with a moment | |
| `MagneticTrial.held` | the parameters the stage held | a direction here was not measured |
| `MagneticTrial.supported` | whether any site, degenerate pair or mixed position passed the support test | false disqualifies the trial |
| `MagneticTrial.anti_translation_drift` | how far a supercell refinement left its own group, μ<sub>B</sub> | zero is the pass; `None` for k = 0 |
| `MagneticTrial.n_starts` | the starts the moment stage ran from | one per magnetic site plus the equal-magnitude one; 1 for a single site |
| `MagneticTrial.n_minima` | how many places the starts stopped, two counted apart when some site's \|m\| differs by more than `SOLVE_MINIMUM_MODULUS_SIGMA` combined esds at the ranking's windows, a site without an esd counting apart unless both starts removed its moment | more than one means a single start could have reported another answer; one does not show a single minimum, only that `n_starts` starts agreed. Measured on synthetic k = 0 neutron P n m a sets only |
| `MagneticTrial.minima` | one `MomentMinimum` per place the starts stopped, lowest χ² first | the first is the start `moments` continue from; `moments` are after the winner's closing stage, so their \|m\| and esds differ slightly from this entry's; `None` on a refused trial |
| `MagneticTrial.start` | which start won | `"flat"` or `"<site> only, then released"` |
| `MagneticTrial.from_leader` | a `RivalDifference`: how far this class's calculated pattern is from the leading class's, in the channels left out and in the fitted ones | `None` on the leading class and a refused one, and on every class when no channel was left out, no class is eligible, or the comparison failed (a caveat says why) |
| `RivalDifference.leader` | the `class_index` compared with | the eligible class with the highest ΔBIC, also on a tie |
| `RivalDifference.left_out`, `RivalDifference.fitted` | Σ((y<sub>rival</sub> − y<sub>leader</sub>)/σ)² over the channels left out and over the fitted ones, phases only | read one against the other; neither is a χ² or a ΔBIC |
| `RivalDifference.n_left_out`, `RivalDifference.n_fitted` | the channels in each sum | |
| `RivalDifference.reflections` | one `ReflectionDifference` per line with a part of `left_out`, largest first | the parts add up to `left_out`; reflections of one d-spacing are one line, whatever hkl each class lists them under |
| `ReflectionDifference.hkl`, `ReflectionDifference.line`, `ReflectionDifference.two_theta` | the leading class's strongest reflection of that line, the emission line (0 the primary) and where it is drawn, ° 2θ | |
| `ReflectionDifference.left_out` | its part of the sum | a line on which the two classes agree gets almost none |
| `ReflectionDifference.cell_of` | the `class_index` whose cell `hkl` is stated in | the leading class, or this one for a line the leading class does not list |
| `MomentMinimum.starts` | the starts that ended in this minimum, lowest χ² first | |
| `MomentMinimum.chi2` | the weighted residual sum of squares at the ranking's windows | two entries' ΔBIC is N/f² × ln of their χ² ratio, with f from the class's own best fit in `MOMENT_MINIMA_TIED`; the raw difference is not a ΔBIC |
| `MomentMinimum.moduli` | each moment-carrying site's \|m\| in μ<sub>B</sub>, at the best of the starts | a minimum differing only in directions or relative signs is the same entry |
| `MomentMinimum.esds` | each site's \|m\| esd at the same start, `None` where the fit gave none | the entry's best start's; each entry is more than `SOLVE_MINIMUM_MODULUS_SIGMA` combined esds from every entry above it on some site; the other starts' esds are not kept |
| `MomentMinimum.start_chi2` | every start's χ², in the order of `starts` | a start joins the first entry whose best start it agrees with, so an entry's starts agree with that best start, not necessarily with each other |
| `MomentRow.label`, `MomentRow.ion` | the site and its form-factor key | |
| `MomentRow.magnitude`, `MomentRow.esd` | \|m\| in μ<sub>B</sub> and the modulus's esd | the components carry none |
| `MomentRow.sigma` | \|m\| over its own esd | `None` without an esd |
| `MomentRow.crystalaxis` | the three components | |
| `MomentRow.supported` | the support test for this site | co-sited: the position's; `None` where nothing was tested (no esd, or on a co-sited row no zero-moment refit) |
| `MomentRow.cosited_with`, `MomentRow.cosited_magnitude`, `MomentRow.cosited_magnitude_esd`, `MomentRow.cosited_esd_excludes`, `MomentRow.cosited_delta_chi2_zero` | as on `MomentEvidence` | |
| `MomentRow.unmeasured_directions` | directions the powder average did not determine | a result about the measurement |
| `MomentRow.paired_with` | the other site this modulus is powder-degenerate with | |
| `MomentRow.paired_magnitude`, `MomentRow.paired_magnitude_esd` | the pair's quadrature sum and its esd | the number the powder measures for the pair; `None` without a pair |
| `MomentRow.pair_supported` | the support test on the quadrature sum | each modulus of a degenerate pair fails alone, its esd being the length of the flat direction, so the gate reads this; false for an ordinary row, `None` with no esd |
