(guide-export)=
# How to export the refined structure as a CIF and the reflection list as a table

After a fit, call `Refinement.write_cif` for a CIF of the structure, the fit and the pattern, and `Refinement.write_reflection_table` for a CSV of every reflection.

## Write the two files

This refines the fluorapatite pattern that ships with rietx and writes both files into a new temporary directory:

```{literalinclude} ../../../examples/guides/export.py
:language: python
:start-after: "# guide: start"
:end-before: "# guide: end"
```

Both methods write what the last fit left, and raise if no fit has run.
A suffix of `.tsv` or `.tab` makes the reflection table tab-separated.

In a project, the GUI's File › Export writes the same files into a folder you choose, starting with the folder that holds the project ([The File menu](../reference/gui-menus.md#the-file-menu)).

## Read the CIF

```{literalinclude} ../../../examples/guides/export.py
:language: python
:start-after: "# guide: cif start"
:end-before: "# guide: cif end"
```

<!-- output of examples/guides/export.py -->
```text
data_fluorapatite
_cell_length_a 9.372323(76)
_cell_length_b 9.372323(76)
_cell_length_c 6.886330(77)
_cell_volume 523.857(11)
_space_group_name_H-M_alt 'P 63/m'
11 loops
```

Every refined value carries its esd in value(esd) form, and the volume's esd includes the correlation between a and c.
The eleven loops hold the dictionaries the file conforms to, the symmetry operations, the atom types, the atom sites, the bond distances, contacts, angles and torsion angles with their esds, the wavelengths, every point of the pattern with its observed, calculated and background intensity, and the reflections.
The R factors, the profile function and the background are single items in the same block.

The pattern loop holds every point of the pattern the fit was given.
A point the fit did not use, outside `two_theta_limits` or in an excluded region, has a weight of 0.

## Check the CIF with checkCIF

Check the file with the IUCr's checkCIF service before you submit it.
A journal asks you to fix or answer every level-A and level-B alert.
A CIF from a powder fit draws level-A alerts for these items, which rietx does not write:

| Alert | What it asks for | Why the file lacks it |
|---|---|---|
| DIFF003 | the make and model of the diffractometer, `_diffrn_measurement_device_type` | rietx does not know it |
| PLAT197, PLAT198 | the temperatures of the cell measurement and the data collection, `_cell_measurement_temperature` and `_diffrn_ambient_temperature` | rietx does not know them |
| EXPT005, PLAT699 | the crystal's shape | the specimen is a powder |
| PLAT183, PLAT184, PLAT185 | the number of reflections the cell was measured from, and their θ range | the cell is refined against the whole pattern |
| PLAT880, PLAT881 | the number of intensities measured, and the agreement between equivalent ones | equivalent reflections overlap in one powder peak |
| ATOM007 | anisotropic displacement parameters | the phase was refined with isotropic ones |

You can clear the first two rows.
`write_cif` has no argument for these items, so add them to the CIF in a text editor, with temperatures in kelvin.
The other rows are questions about a single-crystal experiment, so answer them with what is true of your own measurement.

The list comes from checkCIF reports of 2026-10-09 on two refinement CIFs: fluorapatite, and Na<sub>2</sub>Ca<sub>3</sub>Al<sub>2</sub>F<sub>14</sub> with CaF<sub>2</sub>.
The two blocks that hold a pattern drew only the first two rows at level A.
The CaF<sub>2</sub> block holds no pattern and drew 11 level-A alerts.
Eight of them are in the other rows, and the names of the other three were not kept.
No block drew a level-B alert.
checkCIF changes, so your own report may differ.

## Read the reflection table

```{literalinclude} ../../../examples/guides/export.py
:language: python
:start-after: "# guide: hkl start"
:end-before: "# guide: hkl end"
```

<!-- output of examples/guides/export.py -->
```text
phase,line,wavelength,h,k,l,d,two_theta,multiplicity,f_squared,intensity,satellite_order,component,merged_group,relative_intensity
fluorapatite,0,1.5405929,1,0,1,5.2510623,16.822202,12,129.02727,64.47954,0,total,,4.6362703
fluorapatite,0,1.5405929,2,-1,0,4.6861613,18.873701,6,151.62041,29.92681,0,total,,2.1518265
658 rows
```

There is one row per reflection per emission line, so the Cu Kα doublet gives 329 reflections twice.
Filter on `line == 0` for one row per reflection.

`two_theta` is where the model places the peak, with the zero shift and the geometry's position corrections included, so it matches the tick marks on the plot.
`intensity` is the reflection's whole modelled integrated intensity: the scale, multiplicity, |F|², preferred orientation, line weight, Lorentz-polarisation factor and the specimen corrections multiplied together.
`relative_intensity` is that number with the strongest row of the same phase at 100.
After a Le Bail or Pawley fit both are empty for a reflection whose peak is centred beyond the ends of the data, or lies wholly inside an excluded region.
`f_squared` is |F|² alone, averaged over the reflection and its Friedel mate, and empty after a Le Bail or Pawley fit, where no structure computes it.

`Refinement.reflection_table` returns the same rows as `ReflectionRow` objects, without writing a file.

## Read the files back

The CIF reads back with rietx's own readers, as a structure and as a pattern:

```{literalinclude} ../../../examples/guides/export.py
:language: python
:start-after: "# guide: read start"
:end-before: "# guide: read end"
```

<!-- output of examples/guides/export.py -->
```text
9.372323 5753
```

This holds for a single phase.
With several phases the CIF has one block per phase, with the pattern and the R factors in the first.
`read_pdcif` reads the pattern from it, and `Structure.from_cif` refuses it, because it reads a file with one structure.
To read the phases back as crystal structures, write each to a file of its own.
That file holds the cell, symmetry and atoms, and leaves out the scale, size, strain and orientation:

<!-- api-doc: no-exec — needs a fitted refinement with several phases -->
```python
for i, phase in enumerate(ref.fitted_structure.phases):
    rx.Structure(phases=[phase]).to_cif(out / f"phase_{i}.cif")
```

## Write a CIF without the `Refinement`

`rx.write_refinement_cif(result, structure, instrument, path, pattern=data)` writes the same CIF from a result, the refined structure and instrument, and the pattern.
It has no compiled model to build reflections from, so the file has no reflection loop.
Use it when you hold a result and its models but not the `Refinement` that produced them.

## See also

- [How to quote lattice parameters with their esds](cell.md) shows what the cell's esds measure.
- [About a project](../concepts/project.md) describes the `exports/` directory.
- [Exports and derived tables](../reference/exports.md) gives every item the refinement CIF writes.
