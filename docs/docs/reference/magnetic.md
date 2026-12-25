# Magnetic refinement

This page gives the magnetic side of a refinement: the satellite test for intensity the nuclear model leaves unexplained, how a moment and its magnetic space group are stated, and what the fit reports about a moment.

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
The refusal lists the ions the table carries for the element, each with its share of that element's reports in one ICSD census {cite}`ding2020` (a 5d element has no share), and the neutral spelling.
The shares say how often each ion is reported, not which one your site is.
The table serves every row on s = sinθ/λ ≤ {{ TABLE_S_MAX }} Å<sup>−1</sup> and refuses a reflection past it at the stage compile (the rows, footing and free-ion caveat are in {eq}`int-ff-tail`'s theory section).
A neutral or singly charged W, Re, Os or Ir (`"Ir1+"`) is served on its ground configuration, with a warning that sizes the others (`MAGNETIC_CONFIGURATION_ASSUMED`).
Leave `Moment.g` as `None` for a 3d or 4d ion, where the spin-only g = 2 makes the ⟨j<sub>2</sub>⟩ term of the dipole approximation vanish.
A 5d ion also defaults to 2, which leaves its orbital moment out, so state its g where you know it.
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

`solve_magnetic`, its arguments, its steps and the `MagneticSolution` it returns are on [their own page](solve-magnetic.md).
