# Magnetic phases in TOPAS and FullProf files

This page gives how a magnetic phase is read from a TOPAS `.inp` and from a FullProf `.pcr`, and what the TOPAS writer puts in a `.inp`.

[Structure files](structure-files.md#magnetic-cif) gives the same for a magnetic CIF.
[Diagnostics: other programs' files](diagnostics-projects.md) gives every code this page names.
[How to read another program's files](../guides/foreign.md) covers the rest of a TOPAS or FullProf file.

## Magnetic phases in a TOPAS input file

A TOPAS `.inp` states a magnetic phase as `mag_space_group` on a `str`, with `mlx mly mlz` and optionally `mg` on each magnetic `site`.
`rx.read_topas_inp` parses the file, and `rietx.io.projects.topas.to_structure` builds the phases.

### Reading a magnetic phase

TOPAS's magnetic examples, and ISODISTORT's TOPAS export, often state no nuclear `space_group`.
The build then takes the nuclear group from the magnetic one: its operators with time reversal dropped, by the `"auto"` rule a magCIF read uses.
TOPAS itself generates the atoms from those operators.

A `mag_space_group` written as a BNS number (`62.448`, `1.1`) or an OG number (three integers) is used as the group.
It resolves to the operators of that number's standard setting, reported as [`TOPAS_MAGNETIC_GROUP_READ`](diagnostics-projects.md#topas_magnetic_group_read).
One of the [nine numbers that name two settings](structure-files.md#writing-a-magcif) is refused here too, and the group is then given to `to_structure(magnetic_symmetry=...)` as an operator list.
A phase that states one of the nine with no moment and no `space_group` is read in the family group, which is the same in both settings.
A Shubnikov symbol is kept as metadata alone, because nothing here parses one.
The build refuses a phase that states moments under a symbol until you pass `to_structure(model, magnetic_symmetry=...)`.
That argument takes a number as a string, a `MagneticSymmetry`, an operator mapping, or a mapping from phase name to any of those.
A bare value is accepted only where one phase states moments, and a value you pass outranks the file's number.

`mlx mly mlz` are components in the fractional basis, `m = mlx·a + mly·b + mlz·c`, with the edges in Å.
The stored crystal-axis moment is therefore (mlx·|a|, mly·|b|, mlz·|c|), a scale per axis and never a rotation.
An unstated component is 0, and the moment is free if any of the three is refined.
[`TOPAS_MOMENT_CONVENTION`](diagnostics-projects.md#topas_moment_convention) reports the reading on every magnetic phase.
It is the TOPAS 6 Technical Reference's own reading, § 9, p. 65: `Fmagc = L·Fmag`, with `m = {mlx, mly, mlz}` and `L` the Cartesian lattice matrix.
The values TOPAS reports on a file's `MM_CrystalAxis_Display` line are the numbers to compare with, and on the Durham LaMnO₃ tutorial they agree to the printed digits.
It is also measured against TOPAS's own calculated intensities.
On a monoclinic cell with β = 115° and a moment on all three axes, TOPAS 6's magnetic intensity ratios between reflections of equal d match this reading on every pair to four digits, and its absolute magnetic intensity gives the same |m|.
A crystal-axis reading misses the median pair by about 58 %, and a Cartesian one by about 80 %.
With the moment along b alone, where the three readings coincide, all three match.
So the comparison can tell the readings apart.

A moment-bearing site whose species has no charge (`occ Cr` rather than `Cr+3`) is refused, naming the ions to choose from; write the charge on the site line, TOPAS's own spelling.

`mg` is the site's Landé g, which enters only the ⟨j<sub>2</sub>⟩ weight of the magnetic form factor.
TOPAS can refine it (Technical Reference § 9, p. 66), and `Moment.g` is a fixed number.
So an `mg` the file refines (`mg @ 1.9`, or a named parameter) is held at the file's value, and [`TOPAS_MOMENT_G_HELD`](diagnostics-projects.md#topas_moment_g_held) names each such site.
A site with no `mg` takes the spin-only value.

`mag_only` and `mag_only_for_mag_sites` switch a site's nuclear scattering off.
A file that uses them typically restates the magnetic sites in a second `str`, and building that without the switch would count those sites' nuclear scattering twice, so it is refused by name.
One form is read: a separate magnetic-only width, written the way a writer has to state it, since TOPAS has one peak shape per `str`.
A `"<name> magnetic part"` `str` whose every site is `mag_only` and carries a moment is merged back into `<name>`, its moments onto the sites of the same label.
The part's scale, cell, space group and each site's position, element and occupancy must equal `<name>`'s, and every part site needs a site of that label in `<name>`.
The merge takes the part's `mag_space_group`, its ion and its moments' refine flags, and [`TOPAS_MAGNETIC_PART_MERGED`](diagnostics-projects.md#topas_magnetic_part_merged) reports it.
Every other refusal the part states stays in force, and a `mag_only_for_mag_sites` `str` is still refused.
The two widths come back from parameters named as rietx writes them, reported as [`TOPAS_PHASE_TERM_READ`](diagnostics-projects.md#topas_phase_term_read).

### Writing a magnetic phase

`rx.write_topas_inp` writes a magnetic phase back in the same form.
The `str` states `mag_space_group` with the BNS number and no `space_group`.
Each moment-bearing site states `mlx mly mlz`, the stored μ<sub>B</sub> divided by the edge, plus `mg` where a Landé g is set.
Each component is flagged `@` where the site symmetry lets it move and the moment is free, and `!` otherwise.
Read back, each component is within one ulp of the one written: over 180 random moments on an orthorhombic, a monoclinic and an oblique triclinic cell, most come back bit for bit.
The group's symbol rides as a comment and is not read back.

Whatever the `str` cannot state is refused by name:

- a group in a setting other than its number's standard one, since TOPAS generates the standard operators;
- one of the [nine numbers that name two settings](structure-files.md#writing-a-magcif), in either setting, since TOPAS 6 builds the published setting from the number for 27.80 and 16.3 (measured; the other seven are not measured) while `magnetic_group` returns the database's (the message prints both operator lists);
- a group with no tabulated number;
- a nuclear group larger than the magnetic group's own family group, since TOPAS would generate only part of each parent orbit;
- a magnetic group on a phase with no moment;
- a moment ion that differs from the site's species, since TOPAS takes both from the one `occ`;
- a propagation vector, either the parent k of a supercell or a phase's own.

A magCIF states the parent k, in its `_parent_propagation_vector` loop, for a program that reads magCIF, and the `Structure`'s own JSON is the export rietx reads back with it.
The ion refusal applies to the plain form.
With `instrument=`, `pattern=`, `free=` or `scale=`, a moment-bearing site is written with its ion unless the instrument is X-ray, and on that X-ray route a differing ion is still refused.

A magnetic phase the `str` cannot state goes through P1.
`write_topas_inp(structure, path, p1_expand=True)` writes every phase as the explicit list of the atoms of its cell, in `P 1`, each with its own moment, and a magnetic phase as `mag_space_group 1.1`.
A k ≠ 0 supercell, a family group TOPAS has no number for and a non-standard setting all go through this way, because the restatement needs neither the parent k nor a group name.
The list comes from `rietx.crystallography.magnetic.p1.restate_phase_in_p1`, the forward model's own expansion.
Each position is R·x + t, each moment is ε·det(R)·R·m in crystal-axis μ<sub>B</sub> (an axial vector, with ε = −1 for a primed operation or an anti-translation), and each displacement tensor is rotated with its image.
`predict()` on the restatement equals `predict()` on the original to about 1e-12, so the list also checks the moments of every atom of the cell.
Atom labels become `<label>_<k>`.
The species of a moment-bearing atom is written as its ion.
A neutron pattern does not notice the difference.
A phase with restraints, a Stephens anisotropic-strain block or a spherical-harmonics texture cannot be restated and is refused.

With `p1_expand=True` alone, every flag in the file is `!`: the ties that made the copies one parameter are not stated in P1, so free what you mean to refine in TOPAS yourself.
With `free=`, `scale=`, `instrument=` or `pattern=`, the copies are tied instead.
Each copy is an equation over the parameter it copies (`mly = -0.1099*Fe1_moment_dof0;`, the moment a `prm` in μ<sub>B</sub>), so the file refines as the model does.
The anti-translation partners of a supercell, and a `tie_equal` across copies, come out as one name.

`p1_expand="auto"` restates only a phase TOPAS cannot name as it stands (a k ≠ 0 supercell, a family group with no tabulated number, a non-standard setting, one of the nine numbers that name two settings, a larger nuclear parent) and writes every other phase in its own group.
When it restates a phase it writes the tied form, and names each phase it restated with [`TOPAS_PHASE_RESTATED_IN_P1`](diagnostics-projects.md#topas_phase_restated_in_p1).
When nothing needs restating it writes the plain form.
It does not lift the refusal of a magnetic group with no moment or of a phase's own k.

A magnetic-only width (`magnetic_lor_size`, `magnetic_lor_strain`) has no keyword in a TOPAS `str`, which has one peak shape.
With `instrument=`, a phase that carries one is written as two `str` sharing every parameter: the nuclear part, and `"<name> magnetic part"`, which lists only the moment-bearing sites, each `mag_only`, under the magnetic group, with the two widths added to its Lorentzian terms.
That is rietx's model term for term, since nuclear and magnetic scattering do not interfere for unpolarised neutrons.
A magnetic-only width beside a non-zero or free extinction is refused.
Without `instrument=` the file has no profile to add the widths to, and [`TOPAS_FIELD_NOT_WRITTEN`](diagnostics-projects.md#topas_field_not_written) names them.
For such a file, TOPAS 6's zero-cycle pattern agrees with rietx's to 3.6 × 10⁻³ of the peak, measured, against 5 × 10⁻² without the width.
`tests/test_topas_p1_ties.py` holds the comparison to 10⁻².

## Magnetic phases in a FullProf input file

FullProf states a magnetic structure as a separate pure magnetic phase: `Jbt = 1`, or `Jbt = -1` with the moment as (M, φ, θ).
The phase lists only the magnetic atoms and has its own `Scale`.
FullProf's manual requires that phase's scale and structural parameters to be constrained to those of its crystallographic counterpart.
So `rietx.io.projects.fullprof.to_structure` reads it as the moments of that counterpart, one `Jbt = 0` phase of the same file, and only when all of the following hold:

- the magnetic phase is stated in the counterpart's own cell, with k = 0 (the magnetic cell, where the manual says the Fourier term is the moment);
- its symmetry is `Isy = -1` SYMM/MSYM pairs, each moment matrix ±det(R)·R with phase 0, so each pair is a Shubnikov operation;
- each magnetic atom sits on one of the counterpart's sites, with the same Biso and the same number of images;
- the two phases' `Scale × f²` agree, f being the `Occ` factor, because one scale is all the built phase has.

The moments are μ<sub>B</sub> on unit vectors along the cell axes.
That is magCIF's basis, so the numbers carry over as written.
[`FULLPROF_MAGNETIC_PHASE_READ`](diagnostics-projects.md#fullprof_magnetic_phase_read) reports the merge.
A moment carries one refine flag, so a site whose file frees only some of its three moment columns (`Jbt = -1` with only M coded, say) comes in with the whole moment free, and the message names the site.

Every other magnetic phase is refused by name, naming the phase and the reason:

- the Fourier-component form, meaning a k other than 0, an imaginary part, or a `MagPh` or MSYM phase;
- basis functions of an irreducible representation (`Isy = -2`);
- a moment matrix that is not an axial action;
- a counterpart stated in a different cell, as when the nuclear phase is in the chemical cell and the magnetic one in the supercell, or one whose space group does not build;
- no counterpart sharing the cell, or more than one, and two magnetic phases on one counterpart, since one phase carries one magnetic group;
- a magnetic phase with no sites;
- a magnetic species label not of the form `M` + element + charge (`MCR3`), a soft moment constraint, or moment columns tied to one refinement parameter;
- `Jbt = -1` on a cell that is not orthogonal, where the manual leaves the in-plane frame of φ open.

`rietx.io.projects.fullprof.magnetic_reading(model, phase)` asks before building.
It returns the reading (the counterpart, the operations and the moments) for a phase that maps, and the refusal's reason as a string for one that does not.
`to_structure(model, nuclear_only=True)` omits every magnetic phase, and reports each as [`FULLPROF_MAGNETIC_PHASE_OMITTED`](diagnostics-projects.md#fullprof_magnetic_phase_omitted) on the `diagnostics=` list.

A `Jbt = 10` phase (`Jbt = -10` for the moment as M, φ, θ) holds the nuclear and the magnetic structure in one block: every site's nuclear columns, and a moment line on the sites with `N_t = 1`.
It is read as the `Jbt = 0` phase and the `Jbt = ±1` phase it combines, under every condition above, and builds as one phase carrying its own moments.
FullProf generates such a phase's reflections from its symbol and computes its structure factor from its SYMM list, so the built phase's space group is the group the SYMM operators form.
Three more conditions come from running FullProf 8.20 on these files, and each is refused by name when it fails:

- the symbol extinguishes no reflection its lattice allows (FullProf's own examples write `P -1` or `I -1` over the full operator list), because FullProf drops a magnetic reflection the symbol forbids;
- no propagation vector is given, not even k = 0, because FullProf then computes no magnetic part on the fundamental reflections;
- a moment line is under `N_t = 1`, which is how FullProf reads the spherical form under `Jbt = -10`, though its manual names `N_t = -1`.
`write_fullprof_pcr` refuses a magnetic phase.
