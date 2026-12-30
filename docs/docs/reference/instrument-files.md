# Instrument files

This page gives the instrument files rietx reads and writes: its own JSON instrument profile, the GSAS-I `.prm` and GSAS-II `.instprm` of a constant-wavelength instrument, a TOPAS `TCHZ_Peak_Type` profile, a FullProf `Npr = 7` profile, and the GSAS-I `.iparm` and GSAS-II `.instprm` of a time-of-flight bank.

A constant-wavelength reader on this page returns an `Instrument` whose calibration terms are fixed (`vary=False`): the zero shift, the peak widths, the axial divergence and the line weights.
The specimen displacement and transparency, the wavelength and the background are left to the plan (`vary=None`).
The TOPAS profile fixes only what it reads, the five profile terms, and leaves the rest of the instrument you pass as it was.
The FullProf profile and the GSAS-II project fix every term they read, the wavelength included.
An instrument-parameter file is a calibration refined against a standard, so it is data rather than a starting guess.
Freeing the zero shift or a bank's DIFC beside a free cell reopens the correlation the calibration was made to remove.
[The instrument](instrument.md) gives the fields each reader fills.
[How to calibrate an instrument on a standard and reuse it](../guides/calibrate.md) gives the procedure the profile file serves.

Each reader and writer takes `diagnostics=`, the TOPAS profile (`topas.to_instrument`) included: where it raises a W between 0 and 1e-8 to the Γ_G² floor, or widens the min/max box of the instrument you pass to take a value, it says so as [`TOPAS_PROFILE_ADJUSTED`](diagnostics-projects.md#topas_profile_adjusted).
The FullProf profile (`fullprof.to_instrument`) reports the same two changes as [`FULLPROF_PROFILE_ADJUSTED`](diagnostics-projects.md#fullprof_profile_adjusted), and the GSAS-II project (`gsas2.to_instrument`) a moved bound as [`GSAS2_GPX_PROFILE_ADJUSTED`](diagnostics-gsas.md#gsas2_gpx_profile_adjusted).
All three codes also name a width that goes negative outside the range the file fits.
A `.prm`, an `.instprm` and a saved profile state no such range.
They are read where the Gaussian variance goes negative at some angle, with no note.
A fit whose pattern reaches that angle reports [`RESOLUTION_NOT_POSITIVE`](diagnostics-refinement.md#resolution_not_positive).
Pass a list and the reader's assumptions and dropped fields come back in it.
Pass none and the read is silent and returns the same instrument.
[Diagnostics: reading files](diagnostics-files.md) gives every code this page names.

## Instrument profile

`save_instrument_profile` writes an instrument as a JSON file, and `load_instrument_profile` reads it back with its calibration terms fixed.

```python
import json
import tempfile
from pathlib import Path

import rietx as rx

folder = Path(tempfile.mkdtemp())
rx.save_instrument_profile(rx.Instrument.bragg_brentano(radiation="CuKa"),
                           folder / "cu_ka.json")
print(sorted(json.loads((folder / "cu_ka.json").read_text())))
instrument = rx.load_instrument_profile(folder / "cu_ka.json")
print(instrument.geometry.kind, instrument.profile.w.vary)
```

```text
['created_utc', 'instrument', 'instrument_profile', 'schema_version']
bragg_brentano False
```

`instrument_profile` is the format tag, and a file without it is refused.
`schema_version` is the package schema the file was written under.
A misspelled field raises a `ValueError` that names the file and the field it is close to.
Any other key at the top level, such as a note you add, is left alone.

The file leaves out what belongs to one specimen rather than to the diffractometer:

- the background, which comes back as a fresh default `BackgroundChebyshev`;
- the extra components, including a holder peak;
- the specimen displacement and transparency, which come back at 0;
- surface roughness, µR with the capillary radius, and µt with the thickness, which come back absent.

`load_instrument_profile` takes `diagnostics=`.
A profile saved by an earlier release can store a parameter with no range, where that release's field had none.
Reading it restores the field's range and reports [`DECLARED_RANGE_RESTORED`](diagnostics-refinement.md#declared_range_restored).
A stored value outside the restored range is left as stored and reported as [`DECLARED_RANGE_NOT_RESTORED`](diagnostics-refinement.md#declared_range_not_restored).
A profile with no `schema_version` predates the stamp and is read as the oldest.

A time-of-flight bank is refused by both functions, because its parameters would not come back held.

The GUI writes and reads the same file from the Model panel, with `Save profile…` and `Load profile…`.
Saving puts the file in the project's `exports/` directory.
It needs a model and no fit, since the profile describes the instrument as it stands.

## GSAS-I .prm

`read_gsas_prm` reads a GSAS-I instrument-parameter file (Larson & Von Dreele, *GSAS*, LAUR 86-748) and `write_gsas_prm` writes one.
It is the text file an APS 11-BM mail-in measurement ships beside its pattern.

```python
import tempfile
from pathlib import Path

import rietx as rx

folder = Path(tempfile.mkdtemp())
rx.write_gsas_prm(rx.Instrument.debye_scherrer(wavelength=0.4139090),
                  folder / "beamline.prm", header="LaB6")
notes = []
instrument = rx.read_gsas_prm(folder / "beamline.prm", diagnostics=notes)
print(instrument.geometry.kind, instrument.source.lines[0].wavelength.value)
for note in notes:
    print(note.code)
```

```text
unstated 0.413909
GSAS_PRM_FIELD_DROPPED
GSAS_PRM_FIELD_DROPPED
```

### Reading a .prm

The reader takes one bank of two histogram types, each with GSAS profile function 3:

- `HTYPE PXCR`, constant-wavelength X-ray, read onto a `Source`;
- `HTYPE PNCR`, constant-wavelength neutron, read onto a `NeutronSource` at the file's `LAM1`.

Every record is read by column, in the columns the GSAS manual gives.
The coefficients convert as follows.

| File field | rietx field | Conversion |
|---|---|---|
| `LAM1` | `Source.lines` entry 0 | none, Å |
| `LAM2` with `KRATIO` | `Source.lines` entry 1, its `EmissionLine.weight` | none; `KRATIO` is the Kα2/Kα1 intensity ratio |
| `POLA` | `Source.polarization` | none |
| `GU`, `GV`, `GW` | `ProfileTCHZ.u`, `ProfileTCHZ.v`, `ProfileTCHZ.w` | × 8 ln 2 × 10⁻⁴: a Gaussian variance in centidegrees² to a Gaussian FWHM² in degrees² |
| `LX`, `LY` | `ProfileTCHZ.x`, `ProfileTCHZ.y` | × 10⁻², centidegrees to degrees |
| `S/L`, `H/L` (`PRCF` positions 7 and 8) | `Geometry.axial_sl`, `Geometry.axial_hl` | none, ratios |

A neutron source has one wavelength and no polarisation.
So a `PNCR` file's `POLA` and `KRATIO` are read and not applied, and a non-zero `LAM2` is refused.

A bank may offer several profile functions as numbered sets `PRCF1`, `PRCF2` and further, and `profile_set=` names the one to read.
Without it the reader reads set 1, as GSAS-II's importer does, and reports [`GSAS_PRM_PROFILE_SET_DEFAULTED`](diagnostics-files.md#gsas_prm_profile_set_defaulted) when the file offers more than one.

Refused by name, each with its reason:

- a file declaring more than one bank;
- `HTYPE PNTR`, a time-of-flight file, whose message points to `read_gsas_tof_iparm`, and any other histogram type;
- a profile function other than 3, under either type, because each function has its own coefficient layout; the refusal names a type-3 set when the file offers one;
- a file with no set 1;
- a `LAM2` with no `KRATIO`, since the conventional 0.5 would be the reader's number and not the file's;
- a non-zero `ZERO`, whose unit GSAS itself has not confirmed; the message gives both readings and the way through below;
- a non-zero `IPOLA`, the polarisation type;
- a non-zero `GP` (position 4) or a non-zero coefficient past position 8;
- a value outside the range `Instrument` holds, such as a negative `GW` or a `POLA` on a 0-100 scale, refused naming the file.

To read a file with a non-zero `ZERO`, set the field to 0 in the file without moving the other columns.
Then set `Instrument.zero_shift` to the offset in degrees with the same sign, or leave it at 0 and refine it.
GSAS-II's importer reads the field as centidegrees, so it takes a `ZERO` of 0.04 as 0.0004°. In degrees the same field is 0.04°.

A finite `GU`, `GV`, `GW`, `LX` or `LY` past the default range of its width widens that range, as the `.instprm` reader does.
A negative `GW` or `LX` is still refused, since zero is the width's own floor.

[`GSAS_PRM_FIELD_DROPPED`](diagnostics-files.md#gsas_prm_field_dropped) names, once per record, the fields dropped at their identity value: `IPOLA`, the refine flags and `IDAMP` on `ICONS`, `GP` and the coefficients past position 8 on `PRCF`, and the ignored `IRAD` and `ITYP` records.

A `.prm` states no geometry, and `HTYPE PXCR` covers both Bragg-Brentano and Debye-Scherrer.
So the instrument comes back with `geometry.kind` at `"unstated"`.
A fit on it applies no displacement, transparency, capillary offset or absorption correction, and warns [`GEOMETRY_UNSTATED`](diagnostics-refinement.md#geometry_unstated).
State the geometry on the instrument you read:

<!-- api-doc: no-exec — one line on the instrument the example above read -->
```python
instrument.geometry.kind = "debye_scherrer"     # a capillary, as at 11-BM
```

For a flat plate in reflection, set `geometry.goniometer_radius_mm` first and then `geometry.kind = "bragg_brentano"`.
Setting the kind keeps the `S/L` and `H/L` the file gave.
A new `Geometry` starts both at 0, an instrument with no axial divergence.

A GSAS `.LST` refinement output has no reader.
A GSAS `.EXP`, a TOPAS `.inp` and a FullProf `.pcr` are whole refinements, read by `read_project_model` ([How to read another program's files](../guides/foreign.md)).

### Writing a .prm

`write_gsas_prm(instrument, path, header=, diagnostics=, strict=)` writes what the reader reads back: the wavelengths with `KRATIO`, the polarisation, `GU`, `GV`, `GW`, `LX` and `LY` converted back into centidegrees, and `S/L` and `H/L`.
`GP` and the coefficients past position 8 are written at 0.
The file is written in latin-1, the encoding the reader decodes.

The refine flags are not written, and the `PRCF` header's flag columns are left blank, as a real calibration file leaves them.
No `.prm` states the geometry beyond `S/L` and `H/L`, and reading one back gives an unstated geometry.
GSAS-II's importer picks Bragg-Brentano for two wavelengths and Debye-Scherrer for one, and the notice below names the geometry where that pick is wrong for your instrument.
[`GSAS_PRM_FIELD_NOT_WRITTEN`](diagnostics-files.md#gsas_prm_field_not_written) names what this instrument loses by that: a specimen displacement, transparency, offset or absorption, a true-Voigt peak shape, an extra component or a peak equation.
[`GSAS_PRM_VALUE_NARROWED`](diagnostics-files.md#gsas_prm_value_narrowed) names values cut to fit their column, since a `.prm` is read by column.

Refused by name:

- a non-zero `zero_shift`, because `ZERO`'s unit is not established and a `ZERO` wrong by 100× puts every peak in the wrong place; set it to 0 and refine it in the receiving program;
- a neutron source, because what a `PNCR` file's `POLA` and `KRATIO` should hold is spelled by one real file only;
- a third emission line, since `ICONS` holds `LAM1` and `LAM2`;
- a second line whose weight is outside 0 < w ≤ 2, the range a `KRATIO` means;
- a value `read_gsas_prm` refuses, so that every file written reads back: a negative `profile.w` or `profile.x`, an `x` and `y` whose Lorentzian width X/cos θ + Y·tan θ is negative anywhere below 2θ = 180°, and a wavelength, a polarisation or an axial ratio outside the bounds of `Instrument.debye_scherrer`, the preset the reader builds on;
- a time-of-flight bank, and any non-finite value.

With `strict=False` and `diagnostics=[]` the writer writes two of these anyway and names each as [`EXPORT_SETTING_CHANGED`](diagnostics-projects.md#export_setting_changed).
A third emission line is left out and the first two are kept.
A zero shift is written as `ZERO` in centidegrees, the unit GSAS-II's import reads it in (`GSASIIfiles.py` in GSAS-II 5.8.4 divides the field by 100). GSAS itself has not confirmed that unit.
The rest stay refused.

A fit can end on an `x` and `y` the pair rule refuses, because the fit keeps the width positive only at the reflections it fitted.
The refusal names the 2θ where the width turns negative.
Raise `profile.y` to −`profile.x` or above, or keep the calibration in rietx's own file with `save_instrument_profile`, which stores the pair as it stands.

## GSAS-II .instprm

GSAS-II keeps a project in a binary `.gpx` and ships a calibration as a small text file of `key:value` lines.
`read_gsas2_instprm` reads one and `write_gsas2_instprm` writes one.

```python
import tempfile
from pathlib import Path

import rietx as rx

folder = Path(tempfile.mkdtemp())
notes = []
rx.write_gsas2_instprm(rx.Instrument.bragg_brentano(radiation="CuKa"),
                       folder / "lab.instprm", diagnostics=notes)
print([note.code for note in notes])
notes = []
instrument = rx.read_gsas2_instprm(folder / "lab.instprm", diagnostics=notes)
print(instrument.geometry.kind, len(instrument.source.lines))
print([note.code for note in notes])
```

```text
['GSAS2_INSTPRM_VALUE_FLOORED']
bragg_brentano 2
['GSAS2_INSTPRM_FIELD_NOT_READ']
```

### Reading an .instprm

The reader dispatches on the file's `Type` line.
`PXC` (X-ray) and `PNC` (neutron) are constant-wavelength types, read onto `Source` and `NeutronSource`.
`PNT` is a time-of-flight bank, read as [Time-of-flight instrument files](#time-of-flight-instrument-files) describes.

| File item | rietx field | Conversion |
|---|---|---|
| `Lam`, or `Lam1` and `Lam2` | the emission lines | none, Å |
| `I(L2)/I(L1)` | the second line's `EmissionLine.weight` | none |
| `Polariz.` | `Source.polarization` | none; read for an X-ray bank, inert on a neutron bank |
| `U`, `V`, `W` | `ProfileTCHZ.u`, `ProfileTCHZ.v`, `ProfileTCHZ.w` | × 8 ln 2 × 10⁻⁴: a Gaussian variance in centidegrees² to a Gaussian FWHM² in degrees² |
| `X`, `Y` | `ProfileTCHZ.x`, `ProfileTCHZ.y` | × 10⁻², centidegrees to degrees |
| `Zero` | `Instrument.zero_shift` | none; degrees, a constant added to the calculated 2θ |
| `SH/L` | `Geometry.axial_sl` and `Geometry.axial_hl` | split evenly |
| `Diff-type` | `Geometry.kind` | `Bragg-Brentano` or `Debye-Scherrer` |
| `Gonio. radius` | `Geometry.goniometer_radius_mm` | none, mm |

`SH/L` is GSAS-II's combined (S+H)/L.
An even split is the only reading one number admits, and [`GSAS2_INSTPRM_CONVENTION_ASSUMED`](diagnostics-files.md#gsas2_instprm_convention_assumed) reports it.
GSAS-II refines `SH/L` without a bound and draws any value below 0.002 as 0.002, so a negative one is read as 0.002.

On broad peaks the two programs draw one `SH/L` differently.
GSAS-II sums the axial integral over a number of points that falls as the Lorentzian width grows (`psvfcjo.for`).
Where that width in degrees exceeds the peak's axial spread, one point is left, and the peak moves 2.5 times as far as the integral moves it.
rietx evaluates the integral, so it needs an `SH/L` 1.59 times larger to draw GSAS-II's peak.
Five public laboratory projects with `SH/L` at 0.025 needed 1.56 to 1.6 times that value.
Refine `axial_sl` and `axial_hl` together before you compare a fit with GSAS-II's.

A file stating no `Diff-type` comes back with `geometry.kind` at `"unstated"`, as a `.prm` does, and a fit on it warns [`GEOMETRY_UNSTATED`](diagnostics-refinement.md#geometry_unstated).
Set `geometry.kind` before you fit or write the instrument.
GSAS-II picks one instead: Bragg-Brentano for a doublet, Debye-Scherrer otherwise.
A value outside the default range of a width widens that range rather than being clipped.
A `W` below the floor the Gaussian width is clamped at is read onto the floor ([Peak width](instrument.md#peak-width)).

Several banks in one file are a selection: pass `bank=`, the number `#Bank n:` states, or the read refuses and names the numbers it found.
A bank number stated twice is refused, and three of the twelve files in GSAS-II's own tutorial corpus do that.

Refused by name as well:

- an energy-dispersive or unknown `Type`;
- a non-zero `Z`, because `ProfileTCHZ` has no constant Lorentzian term; `Z` is zero in all 95 constant-wavelength histograms of GSAS-II's tutorial corpus;
- a non-zero `Azimuth`, which changes what `Polariz.` means;
- a negative `W` or `X`, because those widths are bounded at zero here, and a negative `Y` whose Lorentzian width goes below zero before 180°; GSAS-II bounds none of its width coefficients, and two of the four constant-wavelength files in that corpus converged to a negative `X`;
- a `PNC` bank stating the `Lam1`/`Lam2` pair, and a `Lam2` with no `I(L2)/I(L1)`;
- a file stating neither `Lam` nor `Lam1`;
- a `Diff-type` other than the two GSAS-II names.

A negative `U`, `V` or other `Y` is read, since those coefficients may be negative.
[`GSAS2_INSTPRM_VALUE_DEFAULTED`](diagnostics-files.md#gsas2_instprm_value_defaulted) names a declared item the file omits, except `Z` and `Azimuth`, which reach no parameter here.
Such an item comes back at this package's default.
[`GSAS2_INSTPRM_FIELD_NOT_READ`](diagnostics-files.md#gsas2_instprm_field_not_read) names items the `Instrument` has no place for, such as `Bank`.

### Writing an .instprm

`write_gsas2_instprm(instrument, path, diagnostics=, strict=)` writes what the reader reads back: the wavelengths and the doublet ratio, the polarisation, `U`, `V`, `W`, `X` and `Y` converted back, `SH/L`, `Zero` in degrees and the geometry as `Diff-type`.
`Z` is written at 0.
Each value is written as its Python `repr`, so it reads back exactly.
The refine flags are not written, because an `.instprm` states none.

`axial_sl` and `axial_hl` are written as their sum, since GSAS-II models one number where this package holds two.
An uneven pair is reported as [`GSAS2_INSTPRM_VALUE_MERGED`](diagnostics-files.md#gsas2_instprm_value_merged), and reads back as two equal halves.
GSAS-II floors `SH/L` at 0.002 when it evaluates a profile.
A smaller sum is written as it stands, still modelled as 0.002 by GSAS-II, and reported as [`GSAS2_INSTPRM_VALUE_FLOORED`](diagnostics-files.md#gsas2_instprm_value_floored).
No round trip through this package can show that floor.
An `.instprm` has no items for the background, the absorption, the displacement or the transparency.
[`GSAS2_INSTPRM_FIELD_NOT_WRITTEN`](diagnostics-files.md#gsas2_instprm_field_not_written) names what this instrument loses by that: an absorption, displacement or transparency away from what reading back gives, or a peak shape, extra components or a peak equation the format cannot state.

Refused by name: a `flat_plate_transmission` geometry, which `Diff-type` cannot name; an unstated geometry, which GSAS-II would fill in by its wavelength rule; more than two emission lines; a harmonic on a neutron source; a time-of-flight bank; and a non-finite value.
A value `read_gsas2_instprm` refuses is refused too, so that every file written reads back: a negative `profile.w` or `profile.x`, an `x` and `y` whose Lorentzian width is negative anywhere below 2θ = 180° (as [for a `.prm`](#writing-a-prm)), an X-ray polarisation outside 0 to 1, a negative weight on the second line, and a negative `axial_sl + axial_hl`.

With `strict=False` and `diagnostics=[]` an unstated geometry is written with no `Diff-type` and named as [`EXPORT_SETTING_CHANGED`](diagnostics-projects.md#export_setting_changed).
GSAS-II then reads a file with one wavelength as Debye-Scherrer and one with two as Bragg-Brentano, and the message says which.
The rest stay refused.

The structure half of what GSAS-II imports is a phase CIF from `write_gsas2_phase_cif`.

## A TOPAS TCHZ profile

A TOPAS input often states its instrument profile as one `TCHZ_Peak_Type(…)` call: six (name, value) pairs.
`rietx.io.projects.topas.to_instrument` reads that call from a parsed `.inp` into an `Instrument`, together with the secondary radius and the source.

```python
import tempfile
from pathlib import Path

import rietx as rx
from rietx.io.projects import topas

path = Path(tempfile.mkdtemp()) / "lab.inp"
path.write_text("""xdd "lab.xy" xye_format
  Rp 217.5 Rs 240
  lam ymin_on_ymax 0.001
    la 0.66 lo 1.540596 lh 0.5
    la 0.33 lo 1.544493 lh 0.5
  LP_Factor(26.4)
str
  phase_name "LaB6"
  space_group "P m -3 m"
  a 4.15689 b 4.15689 c 4.15689 al 90 be 90 ga 90
  TCHZ_Peak_Type(pku, 0.004, pkv, -0.002, pkw, 0.003, pkz, 0.001, pkx, 0.008, pky, 0.02)
  site La x 0 y 0 z 0 occ La 1 beq 0.5
  site B x 0.1975 y 0.5 z 0.5 occ B 1 beq 0.5
""", encoding="utf-8")
model = topas.read_topas_inp(path)
instrument = topas.to_instrument(model, rx.Instrument.bragg_brentano(radiation="CuKa"))
print({name: round(getattr(instrument.profile, name).value, 6) for name in "uvwxy"})
print(instrument.geometry.goniometer_radius_mm)
print([(line.wavelength.value, line.weight.value) for line in instrument.source.lines])
print(round(instrument.source.polarization.value, 4))
```

```text
{'u': 0.005, 'v': -0.002, 'w': 0.004, 'x': 0.02, 'y': 0.008}
240.0
[(1.540596, 1.0), (1.544493, 0.5)]
0.5548
```

The instrument you pass supplies the geometry kind and whatever the file does not state.
The file supplies U, V, W, X and Y, and the radius, the emission lines and the polarisation where it states them.
These parameters come back with `vary=False`.

The lines are the file's `la` and `lo` values.
The one marked `lo_ref`, or else the one with the largest `la`, comes first with weight 1, and each other line has its `la` over that one's.
An X-ray file's `LP_Factor(c)` sets the polarisation, K = 1/(1 + cos² c).
The lines of the instrument you pass stay in five cases, so pass an instrument of the right radiation:

- the file names its tube with a macro such as `CuKa5(…)`, whose lines TOPAS keeps in its own library;
- an `la` or `lo` does not read, or the largest `la` is zero;
- the file's datasets state different lines and neither `dataset=` nor `phase=` chooses one;
- the profile has `no_th_dependence`, where TOPAS reads `lo` as an angle;
- one is X-ray and the other neutron, or a neutron file states several lines.

A line's natural width (`lh`, `lg`) is left out, because an emission line has no width here.
The peaks come out narrower than TOPAS's by that width.
At 0.5 mÅ it is about 0.02° for Cu Kα at 60° 2θ.

The six values are read by position, never by the names the file gives them.
Those names are labels, and tutorial inputs call the fourth pair `pkx` in some files and `pkz` in others.
What each position does was measured against TOPAS 6's own computed pattern:

| value | what TOPAS adds | where it lands here |
|---|---|---|
| 1, 2, 3 | U·tan²θ + V·tanθ + W to Γ_G² | `profile.u`, `profile.v`, `profile.w` |
| 4 | Z/cos²θ to Γ_G² | U and W both: Z/cos²θ = Z·tan²θ + Z, so U + Z and W + Z give the same width at every angle |
| 5 | a tanθ term to Γ_L | `profile.y` |
| 6 | a 1/cosθ term to Γ_L | `profile.x` |

The Technical Reference prints the signature as `(u, uv, v, vv, w, wv, x, xv, y, yv, z, zv)`.
Taken by position, that order does not reproduce what TOPAS computes, so it is not used here.
In the reference's formula the tanθ Lorentzian term is X and the 1/cosθ one is Y, the opposite of this package's letters for the same physics.

The secondary radius is the `Rs` keyword, a `Radius(r)` call, or the second value of a `Radius(rp, rs)` call.
It is the radius the reference divides a specimen displacement by, so it becomes `geometry.goniometer_radius_mm`.
Both were measured in TOPAS 6 on a specimen displaced by 0.1 mm: the peak shifts gave 200 mm for `Radius(100, 200)` and for `Rp 100 Rs 200`, and 100 mm with the values exchanged ([issue #1650](https://github.com/yue-here/rietx/issues/1650)).
A file that states no `Rs` leaves the instrument's own radius in place.
Set it to your goniometer's: that TOPAS installation used 173 mm there, where the Technical Reference says 217.5.
`radius_mm=` states the radius instead of reading it.

A file with several datasets can state a profile and a radius for each, and an instrument describes one pattern.
`dataset=` reads one dataset's, counting the file's `xdd` blocks from 0.
`phase=` reads the call of that phase, or the dataset-level call of the dataset it sits in.
The instrument then gives every phase that width, so name the narrowest phase.
Put the difference of a broader one on that phase of the structure: value 6 in `lor_size`, value 5 in `lor_strain`.

`to_instrument` refuses, naming the file:

- a `phase=` that names no phase of the file, or a `dataset=` that the file doesn't open;
- an input with no call, a call that does not have twelve arguments (TOPAS 6 itself stops on a ten-argument one), or a value that is not a finite number;
- calls stating different values, naming what tells them apart: datasets (`dataset=` chooses), phases (`phase=` chooses), or a phase's own call against a dataset-level one;
- a negative W (value 3 plus value 4), which this package's profile bounds at zero. TOPAS 6 takes the absolute value of a negative Gaussian variance (measured in three zero-cycle runs, [issue #1650](https://github.com/yue-here/rietx/issues/1650)), and `ProfileTCHZ` has no such term, so the widths would be wrong;
- a negative X, which the profile also bounds at zero. What TOPAS does with a negative X has not been measured;
- a Gaussian variance U·tan²θ + V·tanθ + W that turns negative inside the range the dataset fits, from its `start_X` to its `finish_X`, or anywhere below 2θ = 180° where it states neither (a coefficient that is zero to rounding does not count), for the reason given for W, the message giving the angle, and a Lorentzian width X/cosθ + Y·tanθ that does;
- with neither `dataset=` nor `phase=`, a file where only some datasets or phases state the call, or only some datasets state a radius, since no dataset or phase of the file then states the instrument that would come back;
- unless `radius_mm=` is passed: two different secondary radii, an `Rs` or a `Radius(…)` whose value does not resolve to a number, or a radius that is not positive.

## A FullProf profile

A FullProf `.pcr` states its wavelengths, its zero shift and the peak widths of each phase.
`rietx.io.projects.fullprof.to_instrument` reads them into an `Instrument`, for the peak shape `Npr = 7` (the Thompson-Cox-Hastings pseudo-Voigt).
Here rietx writes a `.pcr` and reads its instrument back:

```python
import tempfile
from pathlib import Path

import rietx as rx
from rietx.examples import examples_dir
from rietx.io.projects import fullprof

lab = rx.Instrument.bragg_brentano(radiation="CuKa", monochromator_two_theta=26.6)
lab.profile.x.value, lab.profile.y.value = 0.02, 0.05
path = Path(tempfile.mkdtemp()) / "fap.pcr"
rx.write_fullprof_pcr(rx.Structure.from_cif(examples_dir() / "fluorapatite.cif"),
                      path, instrument=lab)

model = rx.read_fullprof_pcr(path)
stated = model.phases[0].profile
print("file  X", stated["x"].value, " Y", stated["y"].value)
instrument = fullprof.to_instrument(model, rx.Instrument.bragg_brentano(radiation="CuKa"))
print("rietx x", instrument.profile.x.value, " y", instrument.profile.y.value)
print(round(instrument.source.polarization.value, 4))
```

```text
file  X 0.05  Y 0.02
rietx x 0.02  y 0.05
0.5557
```

The instrument you pass supplies the geometry and the absorption.
The file supplies the terms below, and each comes back with `vary=False`.
It also supplies the background, where it gives one as points.

| FullProf | rietx |
|---|---|
| `Lambda1`, `Lambda2`, `Ratio` | the wavelengths, and the weight of the second X-ray line |
| `Zero` | `zero_shift`, in degrees with the same sign |
| U, V, W, `GauSiz` | `profile.u` is U + `GauSiz`, `profile.v` is V, `profile.w` is W + `GauSiz` |
| X, the tanθ Lorentzian term | `profile.y` |
| Y, the 1/cosθ Lorentzian term | `profile.x` |
| `S_L`, `D_L` | `geometry.axial_sl`, `geometry.axial_hl` |
| `Cthm`, and `Rpolarz` where `Ilo = 3` | `source.polarization`, X-ray only |
| `SyCos`, `SySin` | `geometry.sample_displacement`, `geometry.sample_transparency`, on a `bragg_brentano` geometry |

`GauSiz` adds to both U and W because 1/cos²θ is tan²θ + 1.

FullProf's widths are the instrument's and the sample's together, and the file does not say how they divide.
`to_instrument` puts the whole width on the instrument.
A crystallite size refined from there is the size of what the phase adds to the file's width, so do not quote it.
To measure a size, [calibrate the instrument on a standard](../guides/calibrate.md).

[`FULLPROF_INSTRUMENT_TERM_NOT_REPRODUCED`](diagnostics-projects.md#fullprof_instrument_term_not_reproduced) names a term the instrument computes differently from the file.
FullProf computes the axial asymmetry of `S_L` and `D_L` its own way, and only below its `AsyLim` angle.
On FullProf's fluorapatite example (`S_L` 0.03, `D_L` 0.02) the two calculations differ by 3.6 % of the largest peak, and by more at wider slits.
rietx has no form for the empirical asymmetry `Asy1` to `Asy4` (equation 3.29 of its manual).
`to_instrument` leaves it out, and the warning says how far it moves the top of the file's own peaks at each end of the range the file fits.
The file's `Zero` was refined beside that asymmetry, so refine the zero with the cell: `ref.set_vary("instrument.zero_shift", True)`.
On the curve FullProf computes for its PbSO₄ example, the cell comes out 0.03 % too large with the zero held, and 0.005 % too small with it refined.
Refining `axial_sl` and `axial_hl` too fits that curve better and moves the cell by 0.06 %, so refine them on a standard.
Where the file's absorption `muR` and the `mu_r` of the instrument you pass differ, the difference is reported and yours is kept.

A background given as points (`Nba` of 2 or more) comes back as a [`BackgroundManual`](background.md#manual-background) with straight lines between the points, as FullProf draws it.
Every height is left to the plan (`vary=None`), and every preset plan refines them.
To keep a point at the file's height, set it fixed with `ref.set_vary("instrument.background.h0", False)`.
The file's own refine codes stay on `FullProfModel.background`.

The points must cover what you fit.
A pattern that runs past them is refused at the fit, so give `two_theta_limits`.

In these cases the instrument you pass keeps its background, and the same warning says why:

- the file gives a function of 2θ, which `Nba` of 0, −1, −3, −4 or −5 selects;
- the points stop short of the range the file fits, because FullProf's manual does not say what the background is outside them;
- two points share one 2θ.

For a polynomial or a Chebyshev series, the warning names the `BackgroundChebyshev` that draws the same curves, with as many terms as the file uses.
[`FULLPROF_TIE_DROPPED`](diagnostics-projects.md#fullprof_tie_dropped) names background points that shared one codeword.

`dataset=` picks one pattern of a multi-pattern file, counted from 0.
`phase=` names the phase whose widths to read.
The instrument then gives every phase that width, so name the narrowest phase.
Give each broader phase the difference as a width of its own, on that phase of the structure:

| the broader phase's term, less the chosen phase's | goes on |
|---|---|
| Y | `lor_size` |
| X | `lor_strain` |
| W + `GauSiz` | `gauss_size` |
| U − W | `gauss_strain` |

A difference in V has no place on a phase, and none of the four goes below 0.
A phase drawn with another phase's width takes the wrong scale.
On a published four-phase pattern the main phase comes out at 71.7 % by weight with one width for all, and at 68.6 % with a width each; FullProf gives 67.9 %.

## A GSAS-II project

A GSAS-II `.gpx` holds the instrument parameters of each histogram beside the model.
`rietx.io.projects.gsas2.to_instrument` reads those of one constant-wavelength histogram into an `Instrument`:

<!-- api-doc: no-exec — reads my_project.gpx from the working directory; tests/test_projects_gsas2_instrument.py runs the same calls -->
```python
import rietx as rx
from rietx.io.projects import gsas2

model = rx.read_gsas2_gpx("my_project.gpx")
notes = []
instrument = gsas2.to_instrument(
    model, rx.Instrument.bragg_brentano(radiation="CuKa"), diagnostics=notes)
structure = gsas2.to_structure(model)
```

Pass a `bragg_brentano` instrument for GSAS-II's Bragg-Brentano and a `debye_scherrer` one for its Debye-Scherrer.
A project with several histograms needs `dataset=`, counted from 0, and the refusal lists them.
The file supplies the terms below, and each comes back with `vary=False`.

| GSAS-II | rietx |
|---|---|
| `Lam`, or `Lam1`, `Lam2` and `I(L2)/I(L1)` | the wavelengths, and the weight of the second X-ray line |
| `Polariz.` | `source.polarization`, X-ray only. A non-zero `Azimuth` is refused |
| `Zero` | `zero_shift`, in degrees with the same sign |
| `U`, `V`, `W`, `X`, `Y`, `SH/L` | the profile, by the [conversion of an `.instprm`](#gsas-ii-instprm) |
| `Shift`, µm | `geometry.sample_displacement`, mm, times the ratio of your goniometer radius to the file's |
| `SurfRoughA`, `SurfRoughB` | the `a` and `b` of [`RoughnessSuortti`](instrument.md) |
| `Absorption` | `geometry.mu_r`, on a `debye_scherrer` geometry |

GSAS-II keeps the sample's size and strain apart from the instrument's widths.
`to_structure` puts them on the phase, so the structure and the instrument together have GSAS-II's widths.

Seven published laboratory patterns were drawn from their projects this way, the lattice strain (`HStrain`) added to the cell by hand, and compared with the curves GSAS-II stored.
The summed difference is 2 to 5 % of the curve.
Most of it is the axial asymmetry, which GSAS-II draws up to 1.59 times larger on broad peaks: with both axial terms multiplied by 1.59 it is 0.5 to 1.8 %.

[`GSAS2_GPX_INSTRUMENT_TERM_NOT_REPRODUCED`](diagnostics-gsas.md#gsas2_gpx_instrument_term_not_reproduced) names what is left out:

- a capillary's `DisplaceX` and `DisplaceY`. GSAS-II's versions read them by factors 2 apart, and a project does not say which one wrote it. Refine `geometry.capillary_offset_across_beam` and `geometry.capillary_offset_along_beam` with the cell;
- a `Transparency`, since no project with one was found to measure its unit on.

The background stays the one you pass, because the file's coefficients depend on the points it fitted.

A surface roughness with `SurfRoughA` above 1 makes the low angles stronger, where a rough surface makes them weaker.
Two of the seven projects have it at 1000.
It is read as the file states it, because the file's scale and B were fitted with it, and [`GSAS2_GPX_ROUGHNESS_UNPHYSICAL`](diagnostics-gsas.md#gsas2_gpx_roughness_unphysical) gives the factor.
Refit without it before you quote B or a phase fraction.

`to_instrument` refuses, naming the file and what to change:

- phases whose widths differ, with no `phase=`;
- a peak shape other than `Npr = 7`;
- a size or strain model that adds width to some reflections;
- an instrument of the other radiation, a neutron pattern with a second wavelength, or a refined wavelength that differs from `Lambda1`;
- `SyCos` or `SySin` on a geometry other than `bragg_brentano`, or a positive `SySin`, which is a negative transparency;
- an `Ilo` other than 0 or 3, because rietx does not compute those Lorentz-polarisation factors;
- a Gaussian variance or a Lorentzian width that turns negative inside the 2θ range the file fits.

[A FullProf joint refinement](foreign-files.md#a-fullprof-joint-refinement) builds every pattern of a multi-pattern file in one call.

## Time-of-flight instrument files

A GSAS data file's `BANK` record carries binning constants and no calibration.
A time-of-flight pattern without its instrument-parameter file is an axis in microseconds with no way back to a d-spacing.
Two readers fill a [Time-of-flight bank](instrument.md#time-of-flight-bank), and neither format has a writer.

<!-- api-doc: no-exec — it reads instrument files the user supplies -->
```python
import rietx as rx

banks = rx.read_gsas_tof_iparm("bank_calibration.iparm")   # {1: Instrument, ...}
bank = rx.read_gsas2_instprm("Bank 2.instprm")              # source.kind "neutron_tof"
d = bank.source.d_from_tof(pattern.tof_us())
```

No preset plan frees a bank's calibration, because an instrument-parameter file is a calibration refined against a standard, and freeing DIFC beside a free cell reopens the flat direction a free wavelength does.
A bank refines through `Refinement` like a scan ([Time-of-flight: the back-to-back exponentials](../theory/profiles.md#time-of-flight-the-back-to-back-exponentials) gives its peak shape).
A joint fit takes several banks, or a bank beside a scan ([Joint refinement](joint.md#time-of-flight-banks)).

### GSAS-I .iparm

`read_gsas_tof_iparm` reads a GSAS-I `.iparm`, `.prm` or `.inst` whose `HTYPE` begins `PNT`, and returns one `Instrument` per bank, keyed by the bank number.
Several banks are what a time-of-flight instrument is, so none is picked.

| Record | Read onto |
|---|---|
| `ICONS`: DIFC, DIFA, ZERO | `TOFSource.difc`, `TOFSource.difa`, `TOFSource.tzero`; `TOFSource.difb` is 0, GSAS-I having no such field |
| `BNKPAR`: DIST, TTHETA | `TOFSource.l2_m` and `TOFSource.two_theta_bank_deg`; TTHETA is required |
| `FPATH1`, one number for the file | `TOFSource.l1_m` on every bank. The manual does not list this record; SNS files write it, so it is read as one number and anything else on it is refused |
| `I ITYP`: ITYP, TMIN, TMAX | `IncidentSpectrum.itype` and its window, converted from ms to µs |
| `ICOFF` and `IECOF` | `IncidentSpectrum.coefficients`, with the esds on `stderr` |
| `PRCF` set 1 | `ProfileTOF` |

The reader holds to the layout the GSAS manual documents and refuses anything else by name:

- The first `PRCF` set is the default whatever its profile function, and it is the only set read. A later set of any type is skipped with [`GSAS_IPARM_PROFILE_DECLINED`](diagnostics-files.md#gsas_iparm_profile_declined).
- A type-1 default set must carry the documented 12 coefficients and a type-3 set 21. A block of another length is refused, never padded or truncated. The manual describes no shorter block for these functions. To read a short one, find out from its writer which terms it holds, then write the full count in the manual's order with zero for each term left out.
- The coefficients are read in the order the manual lists their names. The manual never states the record order, so [`GSAS_IPARM_PROFILE_READ`](diagnostics-files.md#gsas_iparm_profile_read) says the order is an assumption. The cut-off `CTOF` is read and not used.
- A non-zero anisotropic or peak-shift coefficient is refused rather than dropped.
- A negative `sig-0` or `sig-1` is refused. A negative `sig-2` is tested on the variance it gives, σ²(d) = sig-0 + sig-1·d² + sig-2·d⁴, over the bank's d range, which is the `I ITYP` time window mapped through DIFC, DIFA and ZERO.
  It is read where σ² stays positive over that range, and [`GSAS_IPARM_PROFILE_READ`](diagnostics-files.md#gsas_iparm_profile_read) says where σ² turns negative.
  It is refused where σ² turns negative inside the range, and where the bank has no `I ITYP` window to give one.
- A non-zero fifth coefficient pair of an `ITYP` 1 or 2 incident spectrum is refused, since the documented layout stops short of it. `ITYP` 10, whose spectrum is in another file, is refused too.
- A non-zero `POLA`, `IPOLA` or `KRATIO` on `ICONS` is refused, naming its columns, since the manual says they are absent for neutron data.
  Each field may be blank or zero, which the record's Fortran format reads identically.
- A bank with no `PRCF` set keeps its calibration and gets an all-zero `ProfileTOF`, reported as `GSAS_IPARM_PROFILE_DECLINED`.
  So does a bank whose default set uses profile function 2, 4 or 5, which this package does not evaluate, whether or not the file writes the set's number.
  A fit refuses that profile by name, so it stops instead of running on a profile nobody read.
- A `PRCF` set written without its set number, as ISIS files write it, is read as set 1 where it is the bank's only set, reported as [`GSAS_IPARM_SET_NUMBER_ASSUMED`](diagnostics-files.md#gsas_iparm_set_number_assumed).
  Beside a numbered set, or beside a second unnumbered set, it could be either, so it is declined.

Fields with no place in the schema, such as the incident spectrum's `CHKSUM` and `IECOR`, are reported as [`GSAS_IPARM_FIELD_DROPPED`](diagnostics-files.md#gsas_iparm_field_dropped).

### Column overrun

The file is read by column, so a value written one field too wide would be cut short.
`61.20` placed in columns 30-34 leaves `61.` in TTHETA's columns 23-32.
Every record the reader parses is therefore checked at each field boundary.
Where the last column of one field and the first column of the next are both filled, and the next field still holds a blank, a number has run across the boundary.
No right-aligned file produces that, so the record is refused with its key, both fields' columns and the raw text.
A blank field still reads as zero.

Two kinds of misplaced value cannot be seen this way.
One is an overrun that ends exactly on a field boundary: `       61.` then `6000000000` is the same text as two full-width fields.
The other is a value moved wholly into the wrong field, which reads as a well-formed number in the wrong slot.
The check also refuses a full field followed directly by a left-aligned one (`      2.5061.20`), although Fortran would read it.
Right-align the second value.

One overrun is read.
A record's last value may run into the columns after it, which belong to no field.
Where the extra characters are zeros and leave the number unchanged, the value is read and [`GSAS_IPARM_TRAILING_ZEROS_READ`](diagnostics-files.md#gsas_iparm_trailing_zeros_read) names the record.
The HRPD instrument file writes `CTOF` as `0.001000` in columns 26-33, one column past `CTOF`'s 23-32, and it reads as 0.001.
A zero that runs into the next field's columns is still refused, because it could be that field's digit.
An `.instprm` is `key:value` lines, so none of this applies to it.

### Legacy LANSCE layout

A legacy layout departs from a published format in a way its documentation does not describe, in files a facility wrote.
The strict reader refuses one.
`rietx.io.legacy.read_lansce_iparm` accepts the three departures of `.iparm` files written at LANSCE, each reported as [`GSAS_IPARM_LEGACY_LAYOUT`](diagnostics-files.md#gsas_iparm_legacy_layout):

1. A type-1 `PRCF` set with 8 coefficients in place of the documented 12, read as the first eight of the twelve and named in the manual's order.
2. A non-zero fifth pair in an `ITYP` 1 or 2 incident spectrum, carried as written.
3. A `BNKPAR` value written one field too wide. That one record, and no other, is re-read by whitespace tokens, and the report quotes its raw text and the value taken.

The slot order was checked against GSAS-II v5.8.2 run as a black box, one sentinel value at a time, and no GSAS-II source was read.
A file carrying none of the three departures is passed to `read_gsas_tof_iparm` and comes back unchanged.
The two readers do not dispatch to each other, so you opt in by calling the legacy reader.

### GSAS-II time-of-flight .instprm

`read_gsas2_instprm` reads a file whose `Type` line states `PNT` as one time-of-flight bank.
It reads one bank per file, so `bank=` is refused for such a file.

| File item | rietx field |
|---|---|
| `difC`, `difA`, `difB` | `TOFSource.difc`, `TOFSource.difa`, `TOFSource.difb` |
| `Zero` | `TOFSource.tzero` |
| `2-theta` | `TOFSource.two_theta_bank_deg` |
| `alpha` | `ProfileTOF.alpha1` |
| `beta-0`, `beta-1` | `ProfileTOF.beta0`, `ProfileTOF.beta1` |
| `sig-0`, `sig-1`, `sig-2` | `ProfileTOF.sig0`, `ProfileTOF.sig1`, `ProfileTOF.sig2` |
| `Z`, `X`, `Y` | `ProfileTOF.gam0`, `ProfileTOF.gam1`, `ProfileTOF.gam2` |

`Type`, `2-theta` and `difC` are required.
`difB` is read because dropping it would move every peak of a project that sets it, with nothing said.
GSAS-II's documentation gives `Z`, `X` and `Y` no law.
Run against GSAS-II 5.8.4's own simulation, its Lorentzian width is γ = Z + X·d + Y·d² in µs, which is the bank profile's `gam0 + gam1·d + gam2·d²`.
A non-zero one is reported as [`GSAS2_INSTPRM_LORENTZ_READ`](diagnostics-files.md#gsas2_instprm_lorentz_read).
The widths then equal GSAS-II's, but the peak shapes differ by up to 3.3e-3 of peak height where γ is about 40 % of the width, the largest share measured. The difference grows with that share.
The same difference applies to `gam-0`, `gam-1` and `gam-2` read from a GSAS `.iparm` file.
A key with no published time-of-flight law (`beta-q`, `sig-q`) or a constant-wavelength key (`SH/L`, `Polariz.`, `Lam`) is accepted only at exactly zero, reported as dropped, and refused otherwise.
`Bank`, `fltPath` and `Azimuth` are reported as [`GSAS2_INSTPRM_FIELD_DROPPED`](diagnostics-files.md#gsas2_instprm_field_dropped).
Any other key is refused, spelled out, and so is a repeated key.
