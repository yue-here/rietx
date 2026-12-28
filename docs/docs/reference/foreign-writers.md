# Files written for other programs

This page gives what each of the four writers for other programs puts in its file, how it spells a species and a space group, and what it refuses: `write_topas_inp`, `write_fullprof_pcr`, `write_gsas_exp` and `write_gsas2_phase_cif`.

[How to open a GSAS, TOPAS or FullProf refinement and write one back](../guides/foreign.md) gives the procedure, and [Refinement files from other programs](foreign-files.md) gives the readers.
[Diagnostics: other programs' projects](diagnostics-projects.md) and [Diagnostics: GSAS and GSAS-II projects](diagnostics-gsas.md) give every code this page names.
The writers are declared provisional with the readers ({ref}`provisional-by-declaration`).

## Writing a file

Each writer is the inverse of its format's reader followed by `ProjectModel.to_structure`.
It writes the same phases, cells and atoms, plus the part a CIF cannot carry: each `Parameter.vary` as a refine flag in the format's own grammar.
The TOPAS and FullProf writers read the flags through the space group first, as a fit does.
TOPAS ties no cell or site from the space group, and whether FullProf ties a site is not measured, so the file states the ties.
A tetragonal `b` follows `a`, and a symmetry-fixed angle is held whatever its flag says.
A site with no free coordinate whose flag is set is refused.
TOPAS writes `@` or `!`, or a name where a tie needs one and after a fit.
FullProf writes one codeword number per free parameter, and a tied value shares its source's number.
GSAS writes `Y` on the cell record and its `X`, `U` and `F` letters on a site's.

No file states a restraint or a rigid body.
Neither moves the calculated pattern, so no writer refuses one, and each names what it leaves out in `diagnostics`.
A rigid body's atoms are written one by one, where the body puts them.

Every writer refuses a phase that states a cell and no atoms, because its one atom is a placeholder the other program would calculate from.

```python
import tempfile
from pathlib import Path

import rietx as rx
from rietx.examples import examples_dir

structure = rx.Structure.from_cif(examples_dir() / "fluorapatite.cif")
out = Path(tempfile.mkdtemp())
notes = []
rx.write_topas_inp(structure, out / "fap.inp", diagnostics=notes)
rx.write_fullprof_pcr(structure, out / "fap.pcr", diagnostics=notes)
rx.write_gsas_exp(structure, out / "fap.EXP", title="fluorapatite", diagnostics=notes)
rx.write_gsas2_phase_cif(structure, out / "fap_gsas2.cif", diagnostics=notes)

for name in ("fap.inp", "fap.pcr", "fap.EXP"):
    back = rx.read_project_model(out / name).to_structure()
    print(name, back.phases[0].cell.a.value, len(back.phases[0].atoms))
print(sorted({note.code for note in notes}))
```

```text
fap.inp 9.3717 7
fap.pcr 9.3717 7
fap.EXP 9.3717 7
['GSAS_EXP_VALUE_NARROWED']
```

GSAS-II has no text project format, so its pair is a phase CIF and an instrument `.instprm`.
`Structure.from_cif` reads the CIF back.
[Instrument files](instrument-files.md#writing-an-instprm) gives `write_gsas2_instprm`.
This build writes no `.gpx`.

A writer refuses on the way out what its reader would refuse on the way in, so a file it writes reads back.
It refuses while the value is still in hand, rather than leaving a file on disk to fail in another program.
Each writer takes `diagnostics=`, and a list passed there collects what it wrote differently or could not write.

## Space groups

Every writer writes the space group as `get_spacegroup(phase.space_group).xhm()`, never the phase's stored spelling.
A setting a reader already resolved is then not written back as an ambiguous symbol.

- TOPAS spells every setting. Origin choice 1 is written with TOPAS's `S` suffix, since TOPAS stops on `:1`.
- GSAS spells every setting, because its `SG SYM` record takes the whole symbol, so the `:2` or `:R` suffix travels.
- FullProf's grammar has no origin or axis suffix, so a `.pcr` can state only the setting FullProf's bare-symbol convention prefers: origin choice 2, and rhombohedral axes only where the cell metric says so. A phase whose resolved setting differs, most often origin choice 1, is refused by name rather than written as the other setting.
- A phase on rhombohedral axes is written on hexagonal axes for FullProf and for GSAS-II, with the restated cell and coordinates. FullProf reads `R -3 c` as hexagonal whatever the cell says, and GSAS-II's CIF import refuses the rhombohedral setting. [`FULLPROF_RHOMBOHEDRAL_RESTATED`](diagnostics-projects.md#fullprof_rhombohedral_restated) and [`GSAS2_CIF_RHOMBOHEDRAL_RESTATED`](diagnostics-gsas.md#gsas2_cif_rhombohedral_restated) report it. The first is a warning, because the `.pcr` states every restated parameter held.
- The GSAS-II CIF writes the symbol without its suffix and states the setting in the operations, as [GSAS-II phase CIF](#gsas-ii-phase-cif) describes.

A phase whose group is only its own list of operations, under a bracketed label, is refused by every writer, since each format states a group as a symbol.

## Species

No writer refuses a species for its charge.
Each writes the atom rietx computes, in its own program's spelling.

| rietx | TOPAS | FullProf X-ray | FullProf neutron | GSAS | GSAS-II CIF |
|---|---|---|---|---|---|
| `Zr4+` | `Zr+4` | `ZR+4` | `ZR` | `ZR+4` | `Zr4+` |
| `O2-` | `O-2` | `O-2` | `O` | `O-2` | `O2-` |
| `Cu+` | `Cu+1` | `CU+1` | `CU` | `CU+1` | `Cu1+` |
| `7Li` | `7Li` | refused | `LI7`, with a LINE-12 b | `LI_7` | refused |
| `7Li1+` | `7Li+1` | refused | `LI7`, with a LINE-12 b | `LI+1_7` | refused |
| `2H` | `2H` | refused | `H2`, with a LINE-12 b | `H_2` | `D` |
| `Fe+` | `Fe` | `FE` | `FE` | `FE` | `Fe` |

- TOPAS stops on the IUCr order rietx stores, so an ion is written sign first. An isotope keeps its leading mass number, which is TOPAS's order too.
- FullProf looks its two tables up differently. X-rays key the form factor on the element, the sign and the magnitude. Neutrons key b on the element alone, and FullProf stops on `O-2` in a neutron file, so the charge is not written.
- FullProf takes an isotope only in a neutron file, as a LINE-12 user scattering length: `7Li` is written `Typ LI7`, with `LI7 -0.222 0.0 0` (b in 10⁻¹² cm). A bare `LI7` would run at natural abundance with no message. An isotope in an X-ray file is refused, and so is one whose name does not fit LINE 12's four characters (`157Gd`).
- GSAS writes the manual's atom type `aasv_nnn`: the symbol in upper case, the valence sign first with its number, then `_` and the mass number. That spelling comes from the GSAS manual, and no GSAS run has checked it. The reader takes GSAS's `NI+2_58` back as `58Ni2+`.
- A one-charge ion is written with its digit, and each spelling reads back as `Cu1+`. The digit matters to GSAS-II, whose importer reads a bare `Cu+` as carbon.
- An ion rietx's table does not carry, such as `Fe+` or `S2-`, is computed as the neutral atom, so the file states the neutral element. [`TOPAS_SPECIES_WRITTEN_NEUTRAL`](diagnostics-projects.md#topas_species_written_neutral), [`FULLPROF_SPECIES_WRITTEN_NEUTRAL`](diagnostics-projects.md#fullprof_species_written_neutral), [`GSAS_EXP_SPECIES_WRITTEN_NEUTRAL`](diagnostics-gsas.md#gsas_exp_species_written_neutral) and [`GSAS2_CIF_SPECIES_WRITTEN_NEUTRAL`](diagnostics-gsas.md#gsas2_cif_species_written_neutral) name each such label. A FullProf neutron file writes the element for every ion and names none.
- A moment-bearing site keeps its magnetic ion in TOPAS (`Fe4+` → `Fe+4`), since TOPAS takes the magnetic form factor from the `occ` species.

## Magnetic phases and propagation vectors

`write_topas_inp` writes a magnetic phase ([Magnetic phases in TOPAS and FullProf files](foreign-magnetic.md#writing-a-magnetic-phase)).
The other three writers refuse a phase carrying `Phase.magnetic_symmetry` or a site moment, by name, because none of their programs would read the moments back.
GSAS-II 5.6.3's CIF import was measured to drop the magCIF loops without a warning.
`Structure.to_cif` writes the magCIF.

All four writers refuse a phase carrying a propagation vector (`Phase.propagation_vector`), since none of their files would read back with its k.
No CIF this package writes carries a nuclear phase's k either, so the `Structure`'s own JSON (`Structure.model_dump_json`) is the export that keeps one.

## TOPAS input files

`write_topas_inp(structure, path)` writes each phase as a `str` with each `Parameter.vary` as stored, read through the space group.
Where `@` and `!` cannot state that reading, the file takes the named form of [Refined parameters and ties](#refined-parameters-and-ties).
A tetragonal `b` that follows `a` is one such case, and a flag set on a coordinate the site fixes is another.
A moment's modulus is free when any of its components is.
A site near a special position is written on it, because TOPAS reads the ICSD's `x 0.3333` as a general position and generates too many atoms.
The stored coordinate is not changed.

An anisotropic site is written as `u11` to `u23` beside a held `beq`, the form the reader builds with `aniso=True`.
A phase's size and strain widths and its Stephens anisotropic-strain block are written as `lor_fwhm` and `gauss_fwhm` equations over `H`, `K`, `L`, `D_spacing` and `Th`.
TOPAS folds them by convolution into whatever peak type the input carries.
On a tetragonal test case TOPAS 6's calculated pattern then agrees with rietx's to 2 × 10⁻³ of the strongest peak, and a file stating only the isotropic widths misses by 3 × 10⁻².
The remaining difference is between two pseudo-Voigt approximations: TOPAS's convolution onto its peak type, and rietx's TCH blend.

### Refined parameters and ties

A fit does not change a refine setting, so after `ref.fit(data, plan=...)` the fitted structure carries each setting as the input had it, mostly `None`.
A file written from it alone states almost nothing refinable.
The free set and the ties are in `Refinement.parameters()`, so pass the refinement as `free=`:

<!-- api-doc: no-exec — needs a fitted Refinement and writes a file -->
```python
rx.write_topas_inp(ref.fitted_structure, "refined.inp", free=ref,
                   scale="topas", instrument=ref.fitted_instrument)
```

In TOPAS a name is itself the refine flag (Technical Reference § 2.1).
So each free parameter is written under a name derived from its path (`Ba1_x`, `Fe1_biso`, `p0_scale`), and each tie as TOPAS states one (§ 2.3):

- a `tie_equal` group is one name written at every member;
- any other affine tie is an equation over its source's name (`beq = 2.0*B1_biso - 0.7;`);
- a coordinate refined through its site-symmetry degree of freedom is named after the coordinate;
- a source that no written value carries alone is declared with `prm`.

A `tie_equal` group's members must therefore hold one value in the structure you pass.
One name written at two values is two statements of one parameter, and rietx's reader refuses such a file.
So the writer refuses a structure whose members disagree by more than 1e-6 of the larger value, and names the tie.
`ref.fitted_structure` always satisfies the ties.

Each free parameter's finite bounds are written as `min` and `max`, since TOPAS's own default windows are not rietx's.
`free=` also takes a `RefinementResult` or a list of paths.
Those carry the free set and no ties, so each copy of a tied value is written as its own parameter, and the file's header says so.
A `RefinementResult` lists a tied copy beside the free parameters without its equation.
A symmetry tie, such as a cubic cell's `b` and `c` or a special position's coordinates, is derived again from the structure and written from its source.
A copy made by `Refinement.tie` is written as its own refined parameter.

`scale="topas"` writes the scale in TOPAS's convention, and the header says so.
That is rietx's scale × 100 for constant-wavelength neutrons, because TOPAS states |F|² in barn and rietx in fm².
For X-rays it is × K, because TOPAS's `LP_Factor` is rietx's Lp divided by the polarisation constant K.
The neutron factor was measured against TOPAS 6 output, and `tests/data/topas_export_nacl_neutron_ycalc.txt` is what a test holds rietx to.
The X-ray factor is the Technical Reference's definition, and no TOPAS output in the tree checks it yet.
`scale="topas"` needs `instrument=`, which says which radiation it is.
`scale="rietx"` writes rietx's own number and says in the header that it is not TOPAS's.

Without `free=`, `scale=`, `instrument=` or `pattern=` the writer writes the plain form above.
`p1_expand` (`False`, `True` or `"auto"`) restates a magnetic phase in P1, and anything else, such as `1` or `np.True_`, raises.
[Magnetic phases in TOPAS and FullProf files](foreign-magnetic.md#writing-a-magnetic-phase) gives what each value writes.

### Whole TOPAS input

With `pattern=` as well as `instrument=`, `write_topas_inp` writes a file TOPAS runs as it stands.
The data go beside it as `<stem>.xye`: 2θ, the intensity and the σ rietx fits with, from the first to the last fitted point.
The `xdd` block describes them, with every term rietx fits written from TOPAS's documented keywords and checked against TOPAS 6 at zero cycles (`tests/test_topas_whole_input.py`).

| rietx | Written as |
|---|---|
| σ | `weighting = 1 / SigmaYobs^2;` |
| emission lines | `lam` with one `la lo lh` per line |
| neutron source, polarisation K | `neutron_data` and `LP_Factor(90)`; for X-rays `LP_Factor(c)` with cos² c = (1 − K)/K |
| `zero_shift` | `th2_offset` |
| `sample_displacement`, on Bragg-Brentano | `th2_offset = -2*Rad*(sd)*Cos(Th)/Rs;` |
| Chebyshev background | `bkg`, the same series on the same range |
| P-spline background | one `fit_obj` per B-spline basis function, and its smoothing penalty as `penalty` terms with `pen_weight = 1;` |
| TCHZ profile, sample broadening | `peak_type pv`, with rietx's width laws as `pv_fwhm` and `pv_lor` equations |
| FCJ axial divergence (S/L, H/L) | `Finger_et_al(2·S/L·Rs, 2·H/L·Rs)` |
| Sabine extinction | a `scale_pks` equation over TOPAS's own \|F\|²: × 100 for neutrons (barn to fm²), × 1 for X-rays (electrons² in both programs), each measured against TOPAS |
| excluded regions inside the range | `exclude` |

Three entries differ from what a TOPAS user would write by hand, each for a measured reason.

The P-spline background is written as itself, with its penalty.
A Chebyshev series refitted to it is a different background with no penalty, and a TOPAS refinement from that lands on another minimum, with the background taking up structure.
On the published 300 K Ba₂FeSbSe₅ neutron pattern (Maier *et al.*, *Phys. Rev. B* 103, 054115 (2021)) it reached Rwp 4.30 % against rietx's 4.73 %, with the scale 7 % low and every B at zero.
TOPAS weighs a penalty by an adaptive factor unless `pen_weight` fixes it (Technical Reference, equation 4-7).
With it fixed, TOPAS's penalty sum at zero cycles equals rietx's to seven figures.

The profile is written as equations rather than `TCHZ_Peak_Type`, so the cubic η term is TCH's 0.11116, the value rietx uses.
The Technical Reference prints 0.1116.

`convolution_step` is set to give 16 calculation points across the narrowest FWHM.
On a 0.1° neutron grid with FCJ asymmetry, TOPAS's default left 6 % of the peak away from rietx.

At zero cycles TOPAS and rietx then agree to a few 10⁻³ of the largest peak.
A refinement in TOPAS from the written file lands on rietx's answer: on the same paper's 300 K and 1.5 K patterns, Rwp agreed within 0.006 % and every refined parameter within 0.42 combined esd.
What remains is TOPAS's own arithmetic: it integrates whole Lorentzian tails where rietx's windows hold 98 % of the area, and it averages the calculated pattern over the data step.

A whole input states the sample widths once, folded into `pv_fwhm` and `pv_lor`, with no `lor_fwhm` or `gauss_fwhm` line beside them.
It writes the extinction, and a magnetic-only width as a nuclear `str` and a `mag_only` one.
On a neutron pattern a moment-bearing site's species is written as its ion (`occ Fe+3` for species `Fe` with moment ion `Fe3+`), because TOPAS takes the magnetic form factor from the `occ` species, and a neutron's nuclear scattering length is the element's whatever the charge.

On a Bragg-Brentano instrument a sample transparency t is written as `th2_offset = -Rad*(t)*Sin(2*Th);`, rietx's −t·sin 2θ radians in the form of the measured displacement line.

A term with no TOPAS statement here is refused by name rather than dropped:

- a peak shape other than the TCHZ pseudo-Voigt, such as the exact Voigt;
- a Stephens anisotropic-strain block (write without `instrument=` to have it as `str`-level equations);
- a monochromator box or a peak tail;
- a background other than the Chebyshev and P-spline ones;
- a polarisation K outside 1/2 to 1, which has no `LP_Factor` angle;
- a capillary offset;
- an automatic divergence slit, for which TOPAS has the macro `Variable_Divergence_Intensity`;
- an absorption correction, or surface roughness. The correction is on where you state `mu_r` or `mu_t`, and where rietx works one out from `capillary_radius_mm` or `thickness_mm`. Set `mu_r` to 0 to turn it off for a capillary. For a flat plate in reflection, set `mu_t` and `thickness_mm` to `None`. A flat plate in transmission keeps a sec θ factor that nothing turns off, so writing one always needs `strict=False` ([Terms a TOPAS file omits](#sec-topas-omits));
- a [peak equation](#sec-peak-equations), on a phase or on the instrument;
- a λ/n harmonic, and a declared extra component;
- a phase with both a magnetic-only width and extinction, since rietx's one Sabine factor on the summed |F|² has no two-`str` statement in TOPAS.

With `strict=False` and `diagnostics=[]` the writer writes the file anyway, with the closest statement TOPAS has, and names each term in `diagnostics` as [`EXPORT_SETTING_CHANGED`](diagnostics-projects.md#export_setting_changed).
An exact Voigt becomes the TCHZ pseudo-Voigt with the same widths.
A polarisation outside the range becomes the nearest `LP_Factor`.
Everything else on the list is left out.
The magnetic-only width with extinction stays refused.

(sec-topas-omits)=
### Terms a TOPAS file omits

rietx multiplies the intensities of a flat plate in transmission by sec θ, since the illuminated volume grows as the plate tilts.
The file does not state that factor, so `write_topas_inp` with `pattern=` refuses the geometry.
The message gives the factor's size over your range, 1.99 between 10° and 120° 2θ.
With `strict=False` and `diagnostics=[]` the file is written without it, and [`EXPORT_SETTING_CHANGED`](diagnostics-projects.md#export_setting_changed) says so.
A refinement in TOPAS without the factor returns displacement parameters that are too low, by about 0.9 Å² over that range with Cu Kα.
Over 5° to 60° with Mo Kα the shift is 0.13 Å².

For a source with rietx's own dispersion table the file states no f′ or f″, for one emission line or for several.
TOPAS computes with its own table.
A pair you give in `Dispersion.overrides` is written for its species as `load f0_f1_f11_atom f1 f11 { … }` (Technical Reference, version 5, § 9.6).
With `source.dispersion = None` every species is written with zeros.
rietx gives a Kβ line its own pair ([One structure factor per emission line](#int-per-line)), and what TOPAS gives it has not been checked.

A March-Dollase preferred orientation is written in every file, as its equation under `scale_pks`.
The equation is the Technical Reference's (version 5, § 11.5.4): the mean of (r² cos²α + sin²α/r)^(−3/2) over the planes equivalent to a reflection, with α from `str_hkl_angle`.
r and the axis mean in TOPAS what they mean in rietx, and r can refine there.
[](foreign-names.md) says which forms `read_topas_inp` takes back.

A spherical-harmonics texture is written with `instrument=`, since it depends on the angle between the scattering vector and the specimen's axis.
It is rietx's own series over `H`, `K` and `L`, also under `scale_pks`, and each coefficient can refine in TOPAS.
The numbers in the series are for the cell in the file.
A cell that moves by one part in 10⁴ changes the texture's terms by about one part in 10³.
`read_topas_inp` reports the series and does not read it back.

The written equations were checked against rietx's own factors to a part in 10¹⁰.
No file with either one has been run in TOPAS.

A `str` written without `instrument=` does not state a phase's magnetic-only widths, its extinction, a spherical-harmonics texture or a peak equation.
TOPAS then computes the phase without them.
[`TOPAS_FIELD_NOT_WRITTEN`](diagnostics-projects.md#topas_field_not_written) names each one.
It also names a phase whose `Phase.intensities` is `"pawley"` or `"extracted"`, in either kind of file, since TOPAS computes the peak intensities from the atoms in the file.
A whole input writes the extinction, the magnetic-only widths and the texture, so of a phase it names only the restraints and rigid bodies.

With `instrument=` and no `pattern=` the file is the `str` blocks with their peak shape, for a pattern you already have in TOPAS.
A line in its header says what else it does not hold: the data, the wavelengths, the background, the polarisation, the zero shift, the displacement, the transparency, the axial divergence and the calculation step.
`TOPAS_FIELD_NOT_WRITTEN` names each of these that is away from its off state, and an absorption correction, a surface roughness, a harmonic, an extra component or a peak equation on the instrument.
Pass `pattern=` to write the ones TOPAS has a statement for.

The refine flags are the stored `Parameter.vary` ones, or the fit's own under `free=`, and those of the instrument's parameters are written too.
`TOPAS_FIELD_NOT_WRITTEN` names a flag that the file cannot state, such as a wavelength's.
TOPAS does not refine that parameter.
TOPAS's `bkg` takes one flag for every Chebyshev coefficient, so a held coefficient beside a free one is refined there, and the same code names it.

The writer also refuses what the `.inp` grammar cannot carry: a phase name with a double quote or a line break, a site label or species with whitespace or a single quote (which opens a TOPAS comment), and a non-finite value.

## FullProf input files

`write_fullprof_pcr(structure, path, instrument=instrument)` writes a `.pcr` that FullProf runs.

FullProf will not run a file without widths and a radiation, so these come from `instrument=`:

- the wavelengths, with `Job = 1` for a neutron source;
- the widths as FullProf's TCH pseudo-Voigt (`Npr = 7`), each phase's own sample broadening added, and FullProf's X and Y letters swapped onto rietx's strain and size terms;
- on an X-ray file, rietx's own anomalous dispersion, as one LINE-12 `nam f′ f″ 2` per `Typ`. Without it FullProf applies its own f′ and f″, which were measured against FullProf 8.20 to differ from rietx's away from Cu Kα.

Without `instrument=` the file states Cu Kα1 and Kα2 and a default `ProfileTCHZ()`'s widths, since zero widths stop FullProf.
The dispersion is then taken at Cu Kα, so an element with an absorption edge there, such as Eu, is refused until an instrument with its own wavelength is passed.
A `.pcr` states one f′ and f″ per `Typ`, so a source whose second line has a pair of its own (Kβ, or Ho at Cu Kα) is refused, or under `strict=False` written with the first line's and reported as [`EXPORT_SETTING_CHANGED`](diagnostics-projects.md#export_setting_changed).
A dispersion override, or `dispersion=None`, is refused at write, because this module's reader would refuse the file.
With `strict=False`, `dispersion=None` is written as f′ = f″ = 0 for every species, which FullProf computes with, and [`EXPORT_NOT_READ_BACK`](diagnostics-projects.md#export_not_read_back) says so.

The fitted 2θ range, the background and every control and output switch are protocol that `to_structure` never reads into a `Structure`.
The writer fills them with placeholders to keep the file complete.
A `.pcr` is positional, so every line the reader expects has to exist even where a `Structure` carries nothing for it.

A manual background's points are written, and the file's 2θ range is theirs.
In place of any other kind the file holds two points at height 10, each with codeword 0, so FullProf keeps the background flat at 10 and does not refine it.
[`EXPORT_FIELD_NOT_WRITTEN`](diagnostics-projects.md#export_field_not_written) says so whenever an `instrument=` is given, at either `strict`.
FullProf also has polynomial and Chebyshev backgrounds, and the writer does not translate a fitted background into them.
Before you refine in FullProf, set a background there: your own points, or one of its polynomials.
The file is read by position, so do not change `Nba` alone.
For points, `Nba` is their number, one line each.
For a polynomial, set `Nba` to its code, delete the point lines, and add the coefficients after the zero-shift line.
They go six to a line, each line followed by a line of their six codewords: one such pair for `Nba = 0`, two for `-3`, and four for the Chebyshev series `-5`.

A phase whose `Phase.intensities` is `"pawley"` or `"extracted"` is written with the atoms the model holds, and FullProf computes its peak intensities from them.
`EXPORT_FIELD_NOT_WRITTEN` names such a phase, with or without an `instrument=`.
rietx refines the intensities of a `"pawley"` phase, and FullProf's mode with refined intensities is `Jbt = 2`.
It holds those of an `"extracted"` phase and refines the scale, which in FullProf is `Jbt = 3` with the intensities in a reflection file (`Irf = 2`).
The held intensities are `Phase.extracted_intensities`: one |F|² per reflection on an arbitrary scale, with the multiplicity, the Lorentz-polarisation factor, the specimen absorption and the surface roughness divided out.
Which form FullProf expects in a `Jbt = 3` file has not been checked, so look it up in its manual before you convert the table.
A phase you fitted with `mode="pawley"` or `mode="lebail"` is not named, because the structure does not record the mode.

FullProf's `Occ` is a site's occupancy times its multiplicity over the general position's (FullProf manual, p. 102).
rietx's reader takes `Occ` as the fully occupied value, so by default a partly occupied site is refused.
With `strict=False` it is written as occupancy × m/M, and `EXPORT_NOT_READ_BACK` says so.
Each free parameter gets its own codeword number, `10·n + 1`.
A value the space group ties to one free parameter shares that number, with the tie's coefficient as the multiplier.
A tetragonal `b` shares `a`'s number, and a 4h site's `y` shares its `x`'s.
A bound on a free lattice parameter or a free `Biso` is written as an `Nre` hard limit on that codeword number, in Å, degrees and Å² as rietx holds them.
FullProf holds the parameter inside the limit in least squares, and `to_structure` reads it back as the same `min` and `max`.
A bound no limit can carry is named by [`FULLPROF_LIMITS_NOT_WRITTEN`](diagnostics-projects.md#fullprof_limits_not_written): one on a held parameter, a one-sided bound, a bound on a cell entry the space group ties or fixes, and a bound on a rhombohedral cell restated on hexagonal axes.
Parameters of one kind in one phase that share a bound and a reason are named in one row.
Its `where` lists each parameter, and its message names them in words, such as the lattice parameter a, b, c of fluorapatite.

`write_zero_shift=True` writes `instrument.zero_shift` as the `.pcr`'s `Zero`, in degrees 2θ with rietx's sign, as measured against FullProf 8.20.
Without it a non-zero zero shift is refused.

Written in FullProf's own terms, each measured against FullProf 8.20 to the floor of the comparison:

- on a Bragg-Brentano instrument, a specimen displacement s as `SyCos` = −(2s/R)·(180/π) and a transparency t as `SySin` = −t·(180/π), in degrees 2θ (FullProf manual, equations 3.37 and 3.38), R the goniometer radius;
- an X-ray polarisation K as `Ilo = 3`, `Cthm = 1` and `Rpolarz = 1 − K` (equation 3.26), which is rietx's [K + (1 − K)cos²2θ]/(sin²θ cos θ) up to a constant;
- preferred orientation as March-Dollase, `Nor = 1`, with `Pref1` = r and the axis as `Pr1`–`Pr3`.

Refused by name, because the file would state a different profile from rietx's:

- an exact Voigt shape, a Stephens strain block, axial divergence and harmonics;
- a third emission line;
- a specimen displacement or transparency away from Bragg-Brentano, and a capillary offset;
- absorption and surface roughness;
- a declared extra component, such as a hump or a peak;
- a [peak equation](#sec-peak-equations), on a phase or on the instrument;
- a spherical-harmonics texture, and extinction;
- an anisotropic site, because `to_structure` declines to assume FullProf's convention for the anisotropic β values on the way in.

With `strict=False` and `diagnostics=[]` the writer writes the file anyway and names each term in `diagnostics` as [`EXPORT_SETTING_CHANGED`](diagnostics-projects.md#export_setting_changed):

- an exact Voigt becomes FullProf's TCH pseudo-Voigt with the same widths;
- axial divergence is written as FullProf's `S_L` and `D_L` with `AsyLim` = 180°, so it acts at every angle. FullProf computes the asymmetry its own way, and on fluorapatite at S/L 0.03 and H/L 0.02 its peaks differ from rietx's by up to 3.6 % of the largest peak, below 40° 2θ;
- an anisotropic site is written with its equivalent isotropic B, 8π² times U(eq);
- the first two emission lines are kept;
- a zero shift without `write_zero_shift=True` is written as zero;
- every other term on the list is left out.

A `.pcr` written here gives codewords to the phase scales and the structure alone.
[`EXPORT_FIELD_NOT_WRITTEN`](diagnostics-projects.md#export_field_not_written) names any other free parameter, such as a width or the zero shift, and FullProf holds it until you free it there.

These stay refused under `strict=False`: a first line of weight 0, a negative second weight (a negative `Ratio` is FullProf's flag for a second U, V, W block), and a non-finite wavelength, weight or width.
A blank phase name, a line break in a name, a comment marker (`!`, `#` or `<--`) in a name, label or species, and whitespace in a label or species are refused, since each would shift every later field of the positional file.

## GSAS experiment files

`write_gsas_exp(structure, path, title=)` writes a `.EXP` with no histograms, which is what a GSAS experiment file looks like before any data is loaded.
The instrument, the wavelengths, the profile and background coefficients, the excluded regions and the phase scale are not written.
Neither are a phase's sample broadening, preferred orientation and extinction, which GSAS keeps with a histogram.
GSAS keeps a texture with the phase, and this writer does not write those records.
[`EXPORT_FIELD_NOT_WRITTEN`](diagnostics-projects.md#export_field_not_written) names each of those four that the structure carries, with its value where it is one number.
It names a peak equation too, since rietx does not translate one into GSAS's terms.
It also names a phase marked `"pawley"` or `"extracted"`, as the FullProf writer does.

A `.EXP` is read by column rather than by token.
A value whose shortest exact decimal fits its ten columns crosses untouched.
One that does not is written to the precision the field holds, and [`GSAS_EXP_VALUE_NARROWED`](diagnostics-gsas.md#gsas_exp_value_narrowed) names it once for the file.
The displacement is always in that second class: GSAS stores `Uiso` and rietx stores `Biso`, and the 8π² between them turns a two-character `Biso` into a `Uiso` no ten-column field holds exactly.
Ten columns keep it to about seven significant figures, five orders below the esd a refinement reports, and two figures better than the six decimals GSAS itself writes.

GSAS states one refine flag for a whole cell and one for a site's three coordinates, each meaning "refine as symmetry permits".
A structure whose six cell flags, or three coordinate flags, disagree is written free, and [`GSAS_EXP_REFINE_FLAG_MERGED`](diagnostics-gsas.md#gsas_exp_refine_flag_merged) names the group.
The file then still says the cell refined, and you learn which held parameter it frees.

Refused by name:

- more than 9 phases, or more than 999 sites in one phase, the limits of the format's own records;
- an anisotropic site, since no file here settles GSAS's off-diagonal convention;
- a blank site label, and a label with whitespace at either end or longer than eight characters;
- a non-finite value.

## GSAS-II phase CIF

`write_gsas2_phase_cif(structure, path)` writes the CIF GSAS-II's own importer reads.
Its cell, symmetry items and sites are those of [every CIF from rietx](exports.md#the-structure-block): displacements are U, and an anisotropic site is `Uani` with the `_atom_site_aniso_` loop.
It leaves out the formula, since GSAS-II names a phase after `_chemical_formula_sum` where a file states one, and the phase would lose its own name.

The setting is in the operations.
GSAS-II resolves a bare two-origin symbol such as `F d -3 m` to origin choice 2 and calls choice 1 a setting not compatible with it.
gemmi, and so rietx, resolves the same string to choice 1.
A suffix such as `:2` would tell gemmi, but GSAS-II 5.6.3 set a suffixed symbol to `P 1`.
So `_space_group_name_H-M_alt` holds the bare symbol, and both programs check it against the `_space_group_symop_operation_xyz` loop.
GSAS-II moves an origin-1 phase to origin 2, and `Structure.from_cif` takes the setting the loop states.

GSAS-II misreads one origin-1 phase: `P n -3`, whose atoms it leaves in place, so their multiplicities come out wrong.
Restate that phase in origin 2 before you write it.
It also has no equal of nine rarely used settings, such as `P 21 n m` and `C 2 2 2a`, and imports them wrongly or not at all.
Both were found by running its importer at version 5.6.3 and at the source of 2026-12-25, on one test structure in each of 557 settings.

[`GSAS2_CIF_SETTING_IN_OPERATORS`](diagnostics-gsas.md#gsas2_cif_setting_in_operators) names a phase whose symbol is ambiguous.
No phase CIF states the refine flags, the phase scale or the sample broadening, so a GSAS-II project built from one starts with its own.
[`GSAS2_CIF_FIELD_NOT_WRITTEN`](diagnostics-gsas.md#gsas2_cif_field_not_written) names what else the structure carries and the CIF cannot state: a Stephens block, a preferred orientation, a texture, extinction, restraints, a rigid body or a peak equation.
It also names a phase whose `Phase.intensities` is `"pawley"` or `"extracted"`, since GSAS-II computes the peak intensities from the atoms in the file.
A structure with none of these, or with each at the value that changes nothing, writes without it.
GSAS-II takes those by hand, on the phase's Data tab: a March-Dollase r and an extinction unchanged, and a Stephens coefficient [divided by its integer](foreign-models.md#size-strain-march-dollase-and-extinction).

GSAS-II keeps an isotope as a per-type choice in the phase's General data, which no CIF tag reaches, and its importer reads `7Li` as hydrogen and says so only on its console.
So an isotope other than deuterium is refused by name: write the element, then choose the isotope in GSAS-II.
`2H` is written `D`, the one isotope label GSAS-II takes, and [`GSAS2_CIF_DEUTERIUM_AS_D`](diagnostics-gsas.md#gsas2_cif_deuterium_as_d) names every such site, since GSAS-II's D has b = 6.681 fm against the 6.671 fm (Sears) rietx uses.

A label or species that is blank or holds whitespace, and a non-finite value, are refused, since a CIF loop carries a label and a species as bare values.

## Fields no writer carries

No `to_structure` builds these from its file, so no writer writes them back for the reader to find:

- the emission profile and the instrument geometry, except where a TOPAS or FullProf writer is given `instrument=`. `topas.to_instrument` and `fullprof.to_instrument` read the widths back, and no geometry;
- cell and site bound windows, except the `min` and `max` a TOPAS file written with `free=` states.

## What an export keeps

In the GUI, File › Export › For another program… writes these files with `strict=False`.
Its window lists each setting the file leaves out or states approximately, one short line each.
This section gives the whole list for each program, and its link in the window opens the program's part.
Exact means the other program computes the same thing from the file, measured where the sections above say so.
The Python diagnostics name the same settings in full sentences.

### An export to TOPAS

A whole input, with the data beside it from the first to the last fitted point.

- Exact: the phases, cells, sites and refine flags with their ties; the emission lines; the zero shift; on Bragg-Brentano, the displacement and the transparency; the Chebyshev and P-spline backgrounds; the TCHZ widths and the sample broadening (Technical Reference § 5.2); axial divergence; extinction; a March-Dollase preferred orientation and a spherical-harmonics texture, from their equations and not from a run of TOPAS; an f′ and f″ you chose; excluded regions inside the range.
- Approximate: an exact Voigt, as the TCHZ pseudo-Voigt with the same widths; a polarisation K outside 1/2 to 1, as the nearest `LP_Factor`; an ion rietx's table lacks, as the neutral atom rietx computes.
- Left out: a Stephens strain block, a monochromator box, a peak tail, any other background, a displacement or transparency away from Bragg-Brentano, a capillary offset, absorption, surface roughness, a harmonic, an extra component, a peak equation; rietx's own f′ and f″ table, for which TOPAS uses its own; the restraints and rigid bodies; the refine flag of a wavelength.

### An export to FullProf

- Exact: the phases, cells, sites, B and refine flags as codewords; two emission lines and their ratio; the zero shift; the widths as TCH pseudo-Voigt (`Npr = 7`); on Bragg-Brentano, the displacement and the transparency as `SyCos` and `SySin` (FullProf manual, equations 3.37 and 3.38); the polarisation as `Rpolarz` (equation 3.26); a March-Dollase preferred orientation; rietx's anomalous dispersion; a bound on a free lattice parameter or B as a hard limit.
- Approximate: axial divergence, as `S_L` and `D_L`, which FullProf computes its own way; an exact Voigt, as TCH pseudo-Voigt; an anisotropic site, as its isotropic B; more than two emission lines, as the first two; an ion rietx's table lacks, as the neutral atom rietx computes; a rhombohedral cell, on hexagonal axes with every value held; the peak intensities of a phase fitted without a structure, which FullProf computes from its atoms.
- Left out: the fitted 2θ range and the excluded regions; any background but a manual one, in whose place the file holds two points at height 10; a harmonic; a displacement or transparency away from Bragg-Brentano; a capillary offset; absorption; surface roughness; an extra component; a monochromator box; a peak tail; a Stephens strain block; extinction; a texture; a peak equation; the restraints and rigid bodies; the refine flags of the widths, the preferred orientation and the instrument; a bound on a held parameter (manual p. 126).

A partly occupied site is written as `Occ` = occupancy × m/M (manual p. 102), and dispersion turned off as f′ = f″ = 0.
FullProf computes both as rietx does, so the window does not list them.
rietx's own FullProf reader declines such a file, and [`EXPORT_NOT_READ_BACK`](diagnostics-projects.md#export_not_read_back) says so.

### An export to GSAS-II

A phase CIF and an `.instprm` beside it.

- Exact: the phases, cells and sites, with B written as U, and an anisotropic site as `Uani`; the setting, stated in the symmetry operations; the wavelengths and the doublet ratio; the polarisation; the zero shift; the widths `U`, `V`, `W`, `X` and `Y`; the geometry.
- Approximate: axial divergence, as one `SH/L` where S/L and H/L differ; an `SH/L` below 0.002, which GSAS-II floors there; an exact Voigt, whose widths are written and whose shape is not; an ion rietx's table lacks, as the neutral atom rietx computes; a rhombohedral cell, on hexagonal axes with every value held.
- Left out: a geometry the project does not state, which GSAS-II fills in from the number of wavelengths; the fitted 2θ range and the excluded regions; the refine flags, the phase scale and the sample broadening, which a CIF cannot state; a Stephens strain block, a preferred orientation, a texture, extinction, a peak equation, restraints and rigid bodies; the background, absorption, the displacement and the transparency, which an `.instprm` has no items for; an f′ and f″ you chose; a monochromator box, a peak tail and an extra component.

### An export to GSAS

A `.EXP` with no histogram and a `.prm` beside it.

- Exact: the phases, cells and sites, with `Uiso` from B to about seven significant figures; the cell and coordinate refine flags; two emission lines and their ratio; the polarisation; the widths as `PRCF` type 3; S/L and H/L.
- Approximate: the zero shift, as `ICONS` `ZERO` in centidegrees, the unit GSAS-II reads (`GSASIIfiles.py`, 5.8.4), which GSAS itself has not confirmed; a cell or coordinate group whose flags disagree, freed whole; an exact Voigt, whose widths are written and whose shape is not; more than two emission lines, as the first two; an ion rietx's table lacks, as the neutral atom rietx computes; the peak intensities of a phase fitted without a structure, which GSAS computes from its atoms.
- Left out: the fitted 2θ range and the excluded regions; the phase scale, the sample broadening, a preferred orientation and extinction, which GSAS keeps per histogram; a texture, which GSAS keeps with the phase; a peak equation, restraints and rigid bodies; the background; the displacement, the transparency and absorption; an f′ and f″ you chose; a monochromator box, a peak tail and an extra component; the instrument's refine flags.
