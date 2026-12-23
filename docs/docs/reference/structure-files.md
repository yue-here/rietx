# Structure files

This page gives what `Structure.from_cif` reads from a CIF or a magnetic CIF, what it repairs, reports and refuses, what `Structure.to_cif` writes back for a magnetic phase, and how a magnetic phase crosses to and from a TOPAS `.inp` and a FullProf `.pcr`.

[Patterns and structures](data.md#structure) gives the fields of the `Structure` a reader returns.
[Diagnostics: structures and magnetism](diagnostics-structures.md) gives every structure code this page names, and [Diagnostics: other programs' files](diagnostics-projects.md) the TOPAS and FullProf ones.
[How to read another program's files](../guides/foreign.md) covers the rest of a TOPAS or FullProf file.

## Reading a CIF

`Structure.from_cif` reads a CIF into a `Structure` with one phase.

```python
import rietx as rx
from rietx.examples import examples_dir

notes = []
structure = rx.Structure.from_cif(examples_dir() / "fluorapatite.cif",
                                  diagnostics=notes)
phase = structure.phases[0]
print(phase.name, phase.space_group, len(phase.atoms))
print([note.code for note in notes])
```

```text
fluorapatite P 63/m 7
[]
```

The bundled file writes Ca1 at (0.3333333333, 0.6666666667, z).
That is 3.3 × 10⁻¹¹ from the special position (1/3, 2/3, z), inside the file's own rounding of the ten decimals it prints, so the reader stores the site on the position and reports nothing.

| Argument | Default | Meaning |
|---|---|---|
| `phase_name` | `None` | the `Phase.name`; without it, the CIF block's name, else `phase_1` |
| `aniso` | `False` | keep an `_atom_site_aniso_U_ij` loop as `Atom.aniso` |
| `moment_ions` | `None` | per moment label, the ion whose form factor the moment scatters with |
| `moment_g` | `None` | per moment label, the Landé g |
| `nuclear_group` | `"auto"` | which group a magnetic CIF's atom positions refine under: `"auto"`, `"file"` or `"parent"` |
| `diagnostics` | `None` | a list that collects each repair and report |

The reader takes a file with one data block.
Of several blocks, it reads the one holding atom sites when every other block states nothing: no tags, or only `_audit_` tags, such as an empty `data_global` ahead of the structure.
[`CIF_EMPTY_BLOCK_SKIPPED`](diagnostics-structures.md#cif_empty_block_skipped) names each block skipped.
Any other file of several blocks is refused, naming the blocks: two blocks with atom sites, or one beside a block that states anything else.
Choosing a block is not yet supported, so split a multi-phase CIF into one file per phase.

It reads the cell, the space group, and each site's label, species, coordinates, occupancy and displacement parameter.
The space group comes back as the extended Hermann-Mauguin symbol gemmi resolves, which names its setting (`F d -3 m:1`).
A U is converted to B = 8π²U.
A site with no isotropic column takes the equivalent isotropic U of its anisotropic tensor, else 0.5 Å².
A missing occupancy is 1.
A stated B or occupancy of 0 is read as 0, and a null `.` or `?` is not a statement.

`aniso=True` keeps the anisotropic tensor, and without it the tensor gives the isotropic value.
It is off by default because several CIFs carry an anisotropic loop, and reading a file must not change which parameters a plan frees.
The disorder assembly and group columns are read into `Atom.disorder_assembly` and `Atom.disorder_group`.
A bracketed space-group label beside an operation loop is read back as `Phase.symmetry_operations` ([Symmetry operations](data.md#symmetry-operations)).

## Repairs and reports

A reader repairs a stranger's file only where it can say that it did, and each repair below comes back on the `diagnostics=` list.

A species label that is not a recognised scatterer is rewritten, such as `O1` in the type-symbol field or a charge written before its digit (`O-2`), and reported as [`CIF_SPECIES_NORMALISED`](diagnostics-structures.md#cif_species_normalised).

Each atom of a phase needs its own label, because restraints, rigid bodies and a series find an atom by its label.
A site label the file states twice is renamed for every repeat after the first (`O1` to `O1_2`), and reported as [`ATOM_LABELS_RENAMED`](diagnostics-structures.md#atom_labels_renamed).
A label is also one segment of a parameter path such as `phases.0.atoms.1.biso`, so a label holds only ASCII letters, digits and `_`, and at least one of them is not a digit.
A label that breaks this rule is renamed at read, in every loop that names it.
Each other character becomes `_`, so `O(1)` becomes `O_1_` and `C1'` becomes `C1_`, and a space or a non-ASCII letter becomes `_` the same way.
A label of digits only takes its element in front: `3` on an iron site becomes `Fe3`.
The same report names each rename.
Where the anisotropic or the moment loop names a repeated label, the file does not say which site that row belongs to, and the read raises, naming the labels.

A lattice parameter that the file leaves out, or writes as `?` or `.`, is filled in where the space group gives it, and reported as [`CIF_CELL_FILLED_FROM_SYMMETRY`](diagnostics-structures.md#cif_cell_filled_from_symmetry).
A rutile file with a = 4.594 Å and c = 2.959 Å under `P 42/m n m` and no b is read with b = 4.594 Å.
Any stated length of a set that symmetry makes equal supplies the others, and a fixed angle is 90° or 120°.
Compare the filled cell with the source of the file, because the missing number would have been a check on the space group and on the stated numbers.

The read raises, naming the file and each missing item, where the space group does not settle the value:

- symmetry leaves the item free, such as c of a tetragonal cell or β of a monoclinic one
- the file names no space group, or its operator loop, Hall symbol, Hermann-Mauguin symbols and number do not agree on one
- the symbol leaves its axes open, such as `R -3 m`, and the stated angles do not say whether they are hexagonal or rhombohedral
- the numbers the file does state contradict its space group
- the file is a magCIF

It raises too on a number no cell can have: a length of 0 Å or below, an angle outside 0° to 180°, or three angles that form no cell.

A cell angle that differs from its space group's fixed value by a small amount is set to that value, and reported as [`CIF_CELL_ANGLE_CORRECTED`](diagnostics-structures.md#cif_cell_angle_corrected).
A β of 90.002(3) under `P m m m` is an experimenter quoting a refined number.
Past `rietx.crystallography.cif.CIF_ANGLE_CORRECT_MAX_DEG` the symbol and the angle contradict each other, and one of the two is wrong.
Choosing between them is yours, so the value is left byte for byte and the read raises.

A cell parameter that the space group makes equal to another is set to that other where the two agree within the digits the file prints, and reported as [`CIF_CELL_TIE_CORRECTED`](diagnostics-structures.md#cif_cell_tie_corrected).
The ties are b and c to a on a cubic cell, b to a on a tetragonal or hexagonal cell, and β and γ to α on rhombohedral axes.
A file printing `a = 5.641` and `b = 5.64101` under `F m -3 m` states two numbers that could both round one length.
A move within the tied value's own last printed digit is the file's rounding and is not reported.
A larger disagreement is left as written, and the parameter table refuses the cell, naming the entry, both values and the symbol.
The table's tolerance on a tied length is `rietx.crystallography.symmetry.SYMMETRY_LENGTH_RTOL`, which bounds the change in any d-spacing at 10 ppm.
The GSAS-II, GSAS, TOPAS, FullProf and recipe readers have no printed digits to judge by, so they refuse such a cell when they read it, naming the file.

An anisotropic tensor read with `aniso=True` that misses the form its site symmetry allows only by the file's rounding is moved onto that form, and reported as [`CIF_ADP_SYMMETRY_PROJECTED`](diagnostics-structures.md#cif_adp_symmetry_projected).
ZnO printed with U11 = 0.0123 and U12 = 0.0062 is U12 = U11/2 rounded to four decimals.
Each component moves by at most half a unit in its last printed digit, and a component printed as zero, such as `0` or `0.0`, does not move.
A tensor that misses by more is left as written, and the parameter table refuses it, naming the site and the component furthest from the allowed form.

A Biso of any value is kept as the file states it, because `Atom.biso` has no default bound.
Published structures carry values a range would refuse.
The methylammonium C in COD 4335638 sits at 26.8 Å², and a light atom is sometimes refined slightly negative.
Refine such a value, or set a physical start before a stage holds it.
A fit that keeps a negative B reports [`BISO_NEGATIVE`](diagnostics-refinement.md#biso_negative).

A site whose coordinates are its special position rounded to the digits the file prints is read on that position, and nothing is reported.
A coordinate printed to d decimals stands for any value within half its last digit (`rietx.crystallography.cif.CIF_PRINTED_ROUNDING`), so a move no larger than that is the file's rounding and not a number of the file's.
A site further off, but within 1e-4 of a special position, has its orbit expanded at that position.
The 1e-4 bounds each operation's displacement R·x + t − x, so on a mirror, which moves the site by twice its offset, the reach is 5e-5.
Its multiplicity is the special one, and [`SITE_SNAPPED_TO_SPECIAL_POSITION`](diagnostics-structures.md#site_snapped_to_special_position) names the site, the shift and the multiplicity.
The stored coordinates are unchanged and the fit is unaffected, with one exception.
Where the file states the multiplicity (`_atom_site_symmetry_multiplicity`, or the number in `_atom_site_Wyckoff_symbol`) and the site is within 1e-3 of the position that multiplicity names, the reader moves the site onto it.
The forward model would otherwise put twice the atoms in the cell, and the same code names the move.
A stated multiplicity the site cannot reach, or one larger than the coordinates give, moves nothing and reports [`CIF_SITE_MULTIPLICITY_DISAGREES`](diagnostics-structures.md#cif_site_multiplicity_disagrees).

The multiplicity decides how many atoms a site puts in the cell, so it sets the ZMV and every weight fraction.
Compare it against the file's own `_atom_site_symmetry_multiplicity`.

Two more repairs guard the same count.
A site within 5e-4 (fractional, per coordinate) of a special position, further off than a snap reaches, may be one atom counted twice, so it is moved onto the special position they collapse to, at every boundary that can say so, where the site as stored would put more than one atom at one place.
The gate is the same at every boundary, readers included: the occupancy at the position, summed over the atoms sharing it and each × (images before / images after), must be above 1.
A CIF read says a merge with [`CIF_SITE_TWINS_MERGED`](diagnostics-structures.md#cif_site_twins_merged); the project readers' `to_structure` say `SITE_TWINS_MERGED` on their own `diagnostics=`; `RefinementTree.load` and `Refinement` construction, `edit`, `set_values` and `checkout` say it on `RefinementTree.load`'s `diagnostics=` or on the next `fit` or `run_stage` result.
Where the product is 1 or below, the stated numbers read both as one atom off its position and as a split pair of part-atoms, so the site is left as stored and `SITE_TWINS_KEPT` gives both readings and the occupancy each implies.
A hold, user tie or free path on a coordinate degree of freedom (`dof.k`), or on an anisotropic ADP pattern (`adp.k`), follows its direction when a site's symmetry changes (onto or off a special position), on every route that moves the site (a fit's write-back, `set_values`, `edit`, a branch, a stored history); where the position couples coordinates, as (x, 2x, z) in P 6₃/mmc does x and y, a hold on x holds the coupled direction, the one direction that moves x. One on a direction the position fixes, and a tie on a coupled one, is dropped, and `SITE_TWINS_MERGED` or `SITE_DOFS_RENUMBERED` names it. A stored history's recorded actions (a stage's `turn_on`, a `set_value`'s values) follow the same renumbering on load, and a series' `constrain=` hook runs against the DOF numbering of the series' own structure.
A merged site's coordinates that the position fixes lose `vary`, and an anisotropic tensor is projected onto the tensors the position allows, so the merged model still builds its table.
`Phase` itself stays strict: a phase built in code with a twin site is held as stated until it enters one of those.
The merge keeps the occupancy, so the site's atoms per cell change with its multiplicity, and each message gives both counts (multiplicity × occupancy).
For one atom stated off its position that is the repair.
A part-occupied split pair that a fit left within 5e-4 of the position loses content instead (issue #1088), so on such a site the message says so and the suggestion gives the occupancy that keeps it.
A split site, further than that from every special position, is left as stated.
The occupancy test sums over every atom sharing the position, so Fe 0.5 and Mn 0.5 on one site merge together.
Two sites of one species on one orbit, to within 0.005 of a cell edge on every axis, with occupancies that sum to more than 1 and identical properties are one site listed twice, and the second is dropped, [`CIF_SITE_LISTED_TWICE`](diagnostics-structures.md#cif_site_listed_twice).
A pair that differs in any property is refused.

## Space-group settings

A bare Hermann-Mauguin symbol resolves to the first setting the tables hold, and 40 symbols hold more than one: the `:1`/`:2` origin choices and the rhombohedral `:H`/`:R` axes.
Site multiplicities differ between settings.
Spinel's origin-2 coordinates under a bare `F d -3 m` build Mg₂AlO₄ where MgAl₂O₄ was meant, with Rwp unmoved.
[`SPACE_GROUP_SETTING_ASSUMED`](diagnostics-structures.md#space_group_setting_assumed) quotes the cell contents each setting implies, so you can recognise the one you meant.
Naming the setting silences it:

```python
import rietx as rx

P = rx.Parameter
spinel = rx.Phase(
    name="spinel",
    space_group="F d -3 m:2",          # the setting, and not the bare symbol
    cell=rx.Cell.cubic(8.0806),
    atoms=[
        rx.Atom(label="Mg", species="Mg", x=P(value=0.125),
                y=P(value=0.125), z=P(value=0.125)),
        rx.Atom(label="Al", species="Al", x=P(value=0.5),
                y=P(value=0.5), z=P(value=0.5)),
        rx.Atom(label="O", species="O", x=P(value=0.2624),
                y=P(value=0.2624), z=P(value=0.2624)),
    ],
)
```

A fit raises it for a phase built by hand.
A phase read from a CIF carries the extended symbol gemmi resolved, so a fit does not raise it.
A TOPAS `.inp` and a GSAS `.EXP` state a symbol and nothing else, so their readers raise it when they read the file.
A GSAS-II `.gpx` states its operators, and its reader takes the setting they match.
A phase carrying its own operation list never raises it.

## Magnetic CIF

A magnetic structure usually arrives as a magCIF, which MAGNDATA, ISODISTORT, k-SUBGROUPSMAG and the Bilbao tools emit.
`Structure.from_cif` reads one into the model rietx stores:

- the operator list with its time-reversal signs, on `Phase.magnetic_symmetry`;
- the moments in crystal-axis components, in μ<sub>B</sub>, on `Atom.moment` of the sites they name;
- the BNS and OG numbers and the BNS symbol, as metadata.

<!-- api-doc: no-exec — it reads a magCIF the reader supplies -->
```python
notes = []
structure = rx.Structure.from_cif("0.642.mcif", moment_ions={"Mn1": "Mn3+"},
                                  diagnostics=notes)
phase = structure.phases[0]
print(phase.space_group, phase.magnetic_symmetry.bns_number)
print(phase.atoms[1].moment.values(), phase.atoms[1].moment.ion)
```

### Nuclear group

A magCIF usually states no ordinary space group, since the magnetic block replaces it.
The nuclear group's type then comes from `_parent_space_group.name_H-M_alt`.
FullProf writes that item as `_parent_space_group.name_H-M`, which the magnetic dictionary does not define.
It is read where `_alt` is absent, and [`CIF_MAGNETIC_PARENT_TAG_UNDEFINED`](diagnostics-structures.md#cif_magnetic_parent_tag_undefined) names the tag.
A magnetic file stating both tags with different settings is refused, quoting both.
The IUCr underscore spelling of a screw axis (`P 2_1/c`) is normalised to the one gemmi's tables accept (`P 21/c`), and every message keeps the file's own spelling.
A file that also states an ordinary `_space_group_name_H-M_alt`, as an ISODISTORT export can, takes that group as stated, and `nuclear_group=` has no effect.

The symbol names the type, and its setting is checked against the file's own magnetic operators with time reversal dropped.
gemmi's tabulated operators for a symbol can sit at another origin or axis choice than a non-standard setting's own, as measured on Ima2 (space group 46).
A symbol lookup alone would attach the wrong coordinate frame to a right-looking name.
The moments always refine under the file's magnetic group, and `nuclear_group=` chooses the group the atom positions refine under:

`"auto"`
: The highest tabulated group the file's atoms satisfy. That is the parent where it contains the file's operators and gives every listed site the same number of images, reported as [`CIF_MAGNETIC_NUCLEAR_GROUP`](diagnostics-structures.md#cif_magnetic_nuclear_group). Cr₂WO₆ reads this way, with `Pn'nm` moments in `P4₂/mnm` positions. Otherwise it is the tabulated setting whose operations are exactly the file's own, reported as [`CIF_MAGNETIC_NUCLEAR_SETTING`](diagnostics-structures.md#cif_magnetic_nuclear_setting) with the reason.

`"file"`
: The file's own group, the operators with time reversal dropped. Where those equal the parent's, the result is the parent.

`"parent"`
: The parent, refused by name where it cannot carry the file's atoms.

`"auto"` covers a symbol tabulated at another origin, and a symmetry-lowering magnetic group whose asymmetric unit lists one parent orbit as two sites.
Under the parent those two sites would be one orbit counted twice.

A file whose own group is in a setting no tabulated symbol names is read with that group as its operation list.
`Phase.symmetry_operations` holds the operations with time reversal dropped, in the file's order.
`Phase.space_group` holds a bracketed label naming the closest type, such as `'P -1 [unnamed in this cell]'`, and `CIF_MAGNETIC_NUCLEAR_SETTING` says so.
Every symmetry consumer reads the list and never the label, and `Structure.to_cif` writes the list back.
A writer whose format states a group only as a symbol refuses such a phase by name.

A group whose rotations are in no tabulated orientation, such as a two-fold axis along a face diagonal, is refused by name.
An operation list takes its crystal system and cell ties from the tabulated group with the same rotations, and there is none.
A file whose space group cannot be resolved at all, from an ordinary tag or a parent symbol, is refused by name.

### What a magCIF read refuses

A file using the pre-2016 draft magnetic tags (`_magnetic_atom_site_*`, `_magnetic_cell_*`, `_magnetic_space_group_symop_operation_*`) is refused by name.
The magnetic dictionary defines none of them, and reading the file as an ordinary CIF would find no atom sites or drop its moments.

A modulated structure is refused by name, because reading only its amplitude at k = 0 would return a collinear structure for a modulated one.
That covers a moment, displacement, occupancy or rotation stated as Fourier amplitudes or a special function, a cell or site wave vector, a superspace group, and a moment row flagged as modulated.
A file that names a magnetic superspace group (`_space_group_magn.ssg_name`, `.ssg_number` or the `_space_group_magn_ssg_transforms` loop) and states no modulation is refused too, naming each item.
Its operator loops describe a commensurate structure, and reading it as one would drop without a word the statement that it is a section of a modulated one.
These items are matched in any case.

A structure stated in a cell that is not its parent's, or a k ≠ 0 stated in the parent cell, is refused by name.
The model builds a magnetic phase in the parent cell, one moment per nuclear site, and the refusal says which of these cases the file is:

- a commensurate k ≠ 0 structure in its magnetic supercell, the generic MAGNDATA record. Whether k repeats in that cell is computed exactly: k in the child cell's basis, Pᵀk, is integral or it is not, with no tolerance. Integral, k is commensurate with that cell, and a k written as decimals (`[0.5 0.5 0.5]`) is quoted as written and never called incommensurate. Not integral with k written as rationals (`[0 0 1/3]` with `a,b,2c`), the file contradicts itself, and the refusal names k, the transform and Pᵀk. Not integral with k written as decimals (`0.3333` with `3c` may round a k that repeats), the refusal says the file states this k with that supercell, so it is treated as commensurate with that cell;
- a k = 0 nuclear superstructure: the child transform enlarges the cell and k is 0, so the enlargement is the nuclear structure's own. A child cell smaller than the parent's, such as the primitive cell of a centred parent, is named as that, whatever k the file states;
- a k written as decimals with no supercell stated, which is not judged commensurate or incommensurate. What it needs is a modulated-moment (superspace) model, which this version does not have (#678), or the file restated in its supercell;
- a rational k ≠ 0 with no child transform enlarging the cell, where the transform is what is missing.

The test is the child transform's determinant and the parent k.
Every component of k is reduced modulo 1 first, so an all-integer k such as (1, 1, 1) is Γ and reads as k = 0.
The parent's symbol, child transform and every k are kept in `MagneticSymmetry.parent` as the file writes them, in its order and with no k reduced, so an integer k in a centred parent stays the zone-boundary vector it is.
The record is not written back yet.
A `_parent_space_group.transform_Pp_abc` that is not the identity records which setting the symbol was tabulated in, as every non-standard-setting MAGNDATA entry does, and is not a reason to refuse.
Two moment rows for one site label are refused too, since that is a supercell stated in the parent cell.

Both refusals name what is needed.
`rietx.crystallography.magnetic.supercell.magnetic_supercell` builds a supercell phase from its parent instead.

Also refused: moments with no magnetic operator loop, a moment row whose label is not an `_atom_site_label`, and a moment row that states no form.

### A supercell phase refined directly

A phase from `magnetic_supercell` refined directly in one `Refinement` has two free columns for each anti-centring pair.
Only `solve_magnetic` ties them, so the pair gets no esd and `FLAT_DIRECTION`.
Tie it first with `rietx.crystallography.magnetic.supercell.anti_translation_ties`:

<!-- api-doc: no-exec — it needs a refinement of the child -->
```python
for target, source, scale, offset in anti_translation_ties(ref.structure.phases[0]):
    ref.tie(target, source, scale=scale, offset=offset)
```

### Magnetic symmetry

The operator and centring loops are stored as written.
A file with no centring loop is read as having none, and [`CIF_MAGNETIC_CENTERING_ASSUMED`](diagnostics-structures.md#cif_magnetic_centering_assumed) says so, because a forgotten anti-centring makes the operators a smaller group.

`transform_BNS_Pp_abc` is not applied.
A published structure is usually written in its own setting rather than the BNS standard one, and that setting is the one its cell and coordinates are in.
Cr₂WO₆'s record carries `'b,-a,c;0,0,0'`.
So the list is kept as written, and the transform goes into `MagneticSymmetry.setting` as a record.
Applying it would move the group away from the atoms beside it.
The dictionary's other spellings of a setting transform, the matrix `_space_group_magn.transform_BNS_Pp` and the `_space_group_magn_transforms` loop, are not read.
A file stating its BNS transform only in either is refused, naming each item, because the phase would otherwise carry no setting and a rewrite would state none.
The matrix is always the BNS transform.
A loop row may be, so the loop is refused unless every row's `_space_group_magn_transforms.source` names `OG` or `data_block_CURRENT`, in any case; the refusal names each row sourced `BNS` or stating no source.
A loop of only such rows is read past: a `data_block_CURRENT` row is the identity, and an `OG` row is read past as `_space_group_magn.transform_OG_Pp_abc` is.
Beside `transform_BNS_Pp_abc` they are all read past, and the setting is read from it.
A superspace-group or transform item whose own value is `?` or `.` states nothing, and refuses nothing, wherever the file writes it: on the line after its tag, second on a line, or as the only row of a loop.

`MagneticSymmetry.uni_number` is derived from the operators through spglib, so it is the same on both sides of a round trip.
Where no tabulated magnetic group matches, it is `None`, with [`CIF_MAGNETIC_UNIDENTIFIED`](diagnostics-structures.md#cif_magnetic_unidentified).
A stated `number_BNS` or `number_OG` is checked against the same identification.
A number labels the group's type in every setting, so one the operators are not is a contradiction.
The reader cannot tell which side is wrong: a typing error in the number leaves the operators right, and a forgotten anti-centring makes the operators a smaller group while the number stays right.
So the file is refused with a `MagCifError`, [`CIF_MAGNETIC_NUMBER_MISMATCH`](diagnostics-structures.md#cif_magnetic_number_mismatch), naming the file, each stated number with its tag, the group the loops generate, and each side's operation count per cell.
Correcting the one line that disagrees with the file's source makes it readable.
A file in a non-standard setting of its stated group is not a mismatch, and a group spglib cannot identify is not checked.

A file's `_atom_site_moment.symmform`, the constraint its producer applied to each moment, is kept for reference and compared with the allowed directions the operators give, [`CIF_MAGNETIC_SYMMFORM`](diagnostics-structures.md#cif_magnetic_symmform).
Four tags are read and deliberately not used: `_space_group_magn.name_OG`, `_parent_space_group.IT_number`, `_parent_space_group.transform_Pp_abc` and `_atom_site_moment.refinement_flags_magnetic`.
The last is the producer's plan, and what a rietx fit frees is set by its stages.

### Magnetic ion and Landé g

The magnetic ion is not in the file.
The magnetic dictionary has no item for it, and MAGNDATA writes a bare `Mn` for a site that is chemically Mn³⁺.
Without `moment_ions=`, the site's type symbol is the ion, and a bare one is refused, because the moment depends on the oxidation state and the symbol leaves it open.
The refusal names the site and lists the ions the table carries for the element, each with its share of that element's reports in one census of the ICSD {cite}`ding2020`, and the neutral spelling.
The shares say how often each ion is reported, not which one your site is: MAGNDATA's bare `Mn` is Mn³⁺ in some files and Mn²⁺ in others.
State the ion with `moment_ions={"Mn1": "Mn3+"}`, or `"Mn0"` for the neutral atom.
The X-ray scattering factor of a bare symbol is the neutral atom's.

`moment_g=` states the Landé g a 4f or 5f moment needs.
A magCIF has no item for g any more than for the ion.
An ion you state with `moment_ions=` still needs its `moment_g=`, and a 4f or 5f ion without one is refused when the phase is built.

Both arguments are keyed by `_atom_site_moment.label`.
A key that names no row of that loop is refused with the labels the file carries, since a misspelled label would leave its site on the default with nothing said.
A file rietx wrote carries the ion and g in its own `_rietx_atom_site_moment` loop, and the reader takes them from there.
`moment_ions=` and `moment_g=` override that loop.

### Moment forms and esds

The dictionary defines the moment in crystal axes, in spherical coordinates and in Cartesian ones, and all three forms are read.
Both the dotted and the flat spellings of the tags are read.
Where a row states more than one form, the moment is taken from the crystal-axis form first, then the spherical, then the Cartesian, and the forms must agree within 0.02 μ<sub>B</sub> per component.
The spherical and Cartesian frames have x ∥ a and z ∥ c\*, the frame the ADP code uses.

A stated `_atom_site_moment.magnitude` is checked against the components under the metric the dictionary defines: |m| = √(mᵀ·G·m).
The plain √(Σmᵢ²) is 29 % out on hexagonal axes and is the commonest way that line goes wrong.
The check compares the magnitude's absolute value, since a negative stated magnitude is a sign convention.
Its tolerance comes from the file's own precision: an inline uncertainty, then `magnitude_su`, then half the last printed digit.
For a crystal-axis row the tolerance is widened by each component's own imprecision, propagated through the metric.
A magnitude rounded to fewer figures than the components is read.

A component written `?` or `.` beside numbers in the same form is refused, naming the site and the item.
In CIF, `?` means unknown and `.` inapplicable, the dictionary gives a moment component no default, and reading either as 0 μ<sub>B</sub> would state a moment the file did not.
A form whose cells in a row are all `?` or `.` is one that row does not use, and the next form is read.

A moment printed with fewer decimals than its symmetry relation needs can sit slightly off the form the site allows.
Within half a unit of the last printed digit, capped at 0.02 μ<sub>B</sub>, it is moved onto the allowed form, [`CIF_MAGNETIC_MOMENT_ON_ALLOWED`](diagnostics-structures.md#cif_magnetic_moment_on_allowed).
A larger disagreement is refused.

Standard uncertainties follow the form the moment is taken from.
Each may be written in parentheses on the value or in the item's `_su` column (`crystalaxis_x_su`, `Cartn_x_su`, `spherical_modulus_su`), and the two read the same.
A row writing both must agree: the inline standard uncertainty agrees where it is the column's value rounded to the last digit the inline form can print (`2.35(2)` beside `0.0214`), and the column's value is kept.
A real difference is refused, naming the site and both items.
A crystal-axis row keeps its own.
A Cartesian row's go through the conversion, which is linear, assuming no correlation between components since a CIF row states none.
A spherical row's are not propagated, because that conversion is nonlinear and singular on the pole.
[`CIF_MAGNETIC_SPHERICAL_ESD_NOT_STORED`](diagnostics-structures.md#cif_magnetic_spherical_esd_not_stored) names each uncertainty dropped, so a component's `stderr=None` there does not mean "not refined".
A stated `magnitude_su` has no field on the structure and is reported as [`CIF_MAGNETIC_MAGNITUDE_ESD_NOT_STORED`](diagnostics-structures.md#cif_magnetic_magnitude_esd_not_stored).

### Writing a magCIF

`Structure.to_cif` and `Refinement.write_cif` write the same form back.
The operator and centring loops go out as stored, with the BNS and OG metadata.
A `MagneticSymmetry` whose BNS, OG or UNI number is not its operators' is refused by name.
The nuclear group goes out as an ordinary `_space_group_name_H-M_alt` with its operation loop.
The file reads back where that group has a tabulated type in the file's axes.
A supercell phase whose group has none carries `Phase.parent_cell`, and `Structure.from_cif` refuses its file: the parent sets which cell parameters are free, and a magnetic file leaves the parent out.
The structure's JSON (`Structure.model_dump_json`) keeps everything, the parent and k included, so save it beside the CIF.

The moments go out in crystal-axis components with the dictionary's own `_su` items beside them, and `.` where there is no esd.
Every other number in the file uses the `value(su)` notation.
A refined moment's esd is routinely 0.05-0.9 μ<sub>B</sub>, and an uncertainty given to two significant figures would quote the value to one decimal, so the number you refined would not come back.

The form-factor ion and the Landé g have no magnetic-dictionary tag.
They go out in a `_rietx_atom_site_moment` loop with `label`, `ion` and `g` items, and without it a round trip would lose which form factor the refinement used.
The `magnitude_su` column is written on every row.
A refinement CIF fills it with the esd of the moment's modulus, where a moment's uncertainty lives.
`Structure.to_cif` writes `.` in it, and writes a component's `_su` where the structure carries one.
Where symmetry fixes the site's moment direction (its allowed moment basis is one vector), the modulus is the moment's one degree of freedom, and each component's `_su` is its exact share of that esd, |u<sub>i</sub>|·su(|m|), with u = m/|m| in the file's own crystal-axis components; a component symmetry fixes at zero keeps `.`.
Every other refined moment keeps `.` on its components, a direction the fit held included: a cubic collinear moment's direction is where the fit started, not a measurement.

`_space_group_magn.transform_BNS_Pp_abc` is written only when `MagneticSymmetry.setting` is a transform in the dictionary's form, the (P,p) from the current setting to the BNS one, and is left out otherwise.
A group built from its number is in spglib's default database setting.
Its `setting` is `'a,b,c;0,0,0'` where that is the published reference setting, and `None` for the 218 of the 1651 groups on a space group with two origin choices, so their files carry no transform line.
The database serves those in origin choice 1 where the published tables have choice 2.
Nine orthorhombic groups (BNS 16.3, 27.80, 32.137, 34.158, 35.167, 37.182, 42.221, 43.226 and 44.231) are refused by number: the database serves them with two axes exchanged against the published setting, a moment on the crystal axes is a different structure in the two, and a number does not say which is meant.
The refusal prints both operator lists, and either is stated as an operator list.
A `magnetic_supercell` phase has none: the parent-to-child transform it knows is a different map, and it stays on the statement and in the phase name.
The parent k is not written, so a supercell phase goes out as k = 0 in its own cell.

### Writing a distorted structure with no moments

A displacive child, from `displacive_statement` or from `magnetic_supercell(..., nuclear_group="magnetic")` with a displacive candidate, is written as the nuclear structure it is.
So is any phase with no moments whose magnetic group only adds time reversal to its space group.
The file has the child's cell, sites and operation loop, and no magnetic loops.

With `nuclear_group="parent"`, the default, the phase's space group is the parent's and only its magnetic group names the child.
Its file keeps the magnetic loops, since without them the child's group would be lost.

The parent goes out as `_parent_space_group.name_H-M_alt` and `_parent_space_group.child_transform_Pp_abc`, which the magnetic dictionary also allows for a non-magnetic structure.
The time-reversal group, k and the distortion-mode amplitudes stay in the JSON alone, and the atoms go out where the amplitudes put them.

Reading such a file has two outcomes.

- Where the child's group has no tabulated type in the file's axes, the cell comes back stated through its parent, as `Phase.parent_cell`.
  The parent's cell and the strains are computed from the printed cell, the operations and the transform.
  A strain comes back held, and reads as zero where the cell fitted without it agrees with every printed value to its uncertainty, or to half a unit of its last digit where none is printed.
  Trailing zeros count there: `7.8` beside `5.4371625` is read as `7.8000000`.
  Where either of two strains could be zero but not both, the file does not say which, and both come back as fitted.
  Without both parent items the file is refused, naming the one missing.
- Where the group has a tabulated type, the phase comes back with its own six cell parameters, and [`CIF_PARENT_NOT_KEPT`](diagnostics-structures.md#cif_parent_not_kept) names the parent it was read without.

A file can name a parent that its operations fit on none of the axes tabulated for it.
It is refused where the child's group has no tabulated type, since the parent then sets the cell's constraints.
Elsewhere it is read without the parent, and [`CIF_PARENT_CONTRADICTED`](diagnostics-structures.md#cif_parent_contradicted) (a warning) quotes the symbol, the transform and the child's group.
Any of the three may be wrong, so check the space group against the source.
The same holds where the two spellings of the parent tag name different settings, and the warning names the symbol the operations fit if they fit only one.
A symbol that cannot be read, such as `P 21/n 21/m 21/a`, is named as unread and is no difference.
`Structure.to_cif` refuses to write a parent the phase's operations contradict.

## Magnetic phases in a TOPAS input file

A TOPAS `.inp` states a magnetic phase as `mag_space_group` on a `str`, with `mlx mly mlz` and optionally `mg` on each magnetic `site`.
`rx.read_topas_inp` parses the file, and `rietx.io.projects.topas.to_structure` builds the phases.

### Reading a magnetic phase

TOPAS's magnetic examples, and ISODISTORT's TOPAS export, often state no nuclear `space_group`.
The build then takes the nuclear group from the magnetic one: its operators with time reversal dropped, by the `"auto"` rule a magCIF read uses.
TOPAS itself generates the atoms from those operators.

A `mag_space_group` written as a BNS number (`62.448`, `1.1`) or an OG number (three integers) is used as the group.
It resolves to the operators of that number's standard setting, reported as [`TOPAS_MAGNETIC_GROUP_READ`](diagnostics-projects.md#topas_magnetic_group_read).
One of the [nine numbers that name two settings](#writing-a-magcif) is refused here too, and the group is then given to `to_structure(magnetic_symmetry=...)` as an operator list.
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
- one of the [nine numbers that name two settings](#writing-a-magcif), in either setting, since TOPAS 6 builds the published setting from the number for 27.80 and 16.3 (measured; the other seven are not measured) while `magnetic_group` returns the database's (the message prints both operator lists);
- a group with no tabulated number;
- a nuclear group larger than the magnetic group's own family group, since TOPAS would generate only part of each parent orbit;
- a magnetic group on a phase with no moment;
- a moment ion that differs from the site's species, since TOPAS takes both from the one `occ`;
- a propagation vector, either the parent k of a supercell or a phase's own.

A magCIF drops the parent k as well, since a supercell is written as k = 0 in its own cell, so the `Structure`'s own JSON is the export that keeps it.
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
