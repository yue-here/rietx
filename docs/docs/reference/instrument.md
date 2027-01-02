# The instrument

This page gives the fields of `Instrument` and of everything inside it: the radiation source, the geometry, the instrumental peak width, the background and declared extra peaks.

[Patterns and structures](data.md) gives the other two objects a refinement needs.
The [instrument parameter map](parameters-instrument.md#instrument) gives the name, unit and typical range of each refinable instrument parameter.
[Instrument preset fields](settings.md#instrument-preset-fields) describes each constructor argument.

Every object on this page refuses a field it does not know, and checks its bounds when it is built.
Every `Parameter` default is left to the plan (`vary=None`), and so is a bare number, unless a row says otherwise.

## Instrument

`Instrument` is everything about the measurement except the sample.

| Field | Type | Default | Meaning |
|---|---|---|---|
| `Instrument.source` | `Source`, `NeutronSource` or `TOFSource` | required | the radiation, chosen by its `kind` |
| `Instrument.geometry` | `Geometry` | a capillary with no aberrations | how the specimen sits in the beam |
| `Instrument.zero_shift` | `Parameter` | 0.0 deg, unbounded | a constant 2θ offset, the one position error every geometry has |
| `Instrument.profile` | `ProfileTCHZ` | see [Peak width](#peak-width) | the instrument's contribution to every peak's width |
| `Instrument.background` | `BackgroundChebyshev`, `BackgroundPSpline`, `BackgroundFixedPlusChebyshev` or `BackgroundManual` | four Chebyshev terms at 0 | the curve under the peaks |
| `Instrument.extra_components` | list of `HumpComponent` and `PeakComponent` | `[]` | declared peaks added on top of the background |
| `Instrument.peak_equations` | `list[PeakEquation]` | `[]` | a position term in the angle, added to every phase's peaks ([Peak equations](data.md#peak-equations)) |
| `Instrument.schema_version` | `str` | the running schema version | the schema it was written under; without one, or older than 0.64, every `vary` reads as `None` |

A source and a correction derived for the other radiation are refused together.
`Geometry.surface_roughness` on a neutron source raises, because a thermal neutron beam penetrates centimetres of the specimen where an X-ray beam penetrates microns.

## Constructors

Five constructors build a plausible instrument.
They differ in which aberrations exist at all, and none of them frees anything.

| Constructor | Geometry | Radiation | Other arguments |
|---|---|---|---|
| `Instrument.debye_scherrer` | capillary | one wavelength you pass, or an anode name as `radiation` | `polarization` (default 0.99 with a wavelength, 0.5 with an anode), `ka2_ratio` (default 0.5), goniometer and capillary radii, packing fraction, µR |
| `Instrument.bragg_brentano` | flat plate, reflection | an anode name (default `"CuKa"`), Kα1 and Kα2 | goniometer radius (default 217.5 mm), `ka2_ratio` (default 0.5), monochromator angle, µt, thickness |
| `Instrument.flat_plate_transmission` | flat plate, transmission | an anode name (default `"CuKa1"`, Kα1 alone) | µt, thickness, packing fraction, `ka2_ratio` |
| `Instrument.constant_wavelength_neutron` | capillary | one neutron wavelength | goniometer and capillary radii, µR, `fwhm_deg`, `harmonics` |
| `Instrument.tof_neutron_bank` | capillary | a time-of-flight bank's DIFC and angle | DIFA, TZERO, DIFB, flight paths, capillary radius, a `ProfileTOF` |

```python
from rietx import Instrument

synchrotron = Instrument.debye_scherrer(wavelength=0.4139090)
lab = Instrument.bragg_brentano(radiation="CuKa", monochromator_two_theta=26.6)
assert [line.wavelength.value for line in lab.source.lines] == [1.5405929,
                                                                1.5444274]
assert round(lab.source.polarization.value, 4) == 0.5557
assert lab.source.kbeta == "monochromator"
```

`monochromator_two_theta` sets the polarisation fraction K to 1/(1 + cos²2θ<sub>m</sub>), and declares that Kβ is removed.
26.6° is graphite (002) at Cu Kα.
The same crystal sits near 12.1° at Mo Kα, where K is 0.511, so compute the angle for the anode in use.
Without a monochromator, K is 0.5.
A crystal before the specimen polarises the beam by the same formula, and no preset sets K for it: 0.559 for Ge (111) at Cu Kα1, 27.3°.
Type it in `source.polarization.value`.
A Rietveld fit that held K at 0.5 or 0.99 against the wavelength, `Source.kbeta` or the optics its pattern file lists warns with [`POLARIZATION_DEFAULT_CONTRADICTED`](diagnostics-refinement.md#polarization_default_contradicted) and gives the number to type.

The anode names are `AgKa`, `CoKa`, `CrKa`, `CuKa`, `FeKa` and `MoKa`, and each has a Kα1-only form such as `CuKa1`, for a beam monochromated before the sample.
`Capabilities.anodes` lists them for the version you run.

An anode name fixes the wavelength (`vary=False`), because an emission line is a property of the element.
A wavelength typed as a number stays undecided, so a plan of your own that lists λ refines it.
`instrument_calibrate` leaves the wavelength alone where the source's lines equal an anode's tabulated lines exactly, however the instrument was made.
On a laboratory capillary, name the anode: `Instrument.debye_scherrer(radiation="CuKa1")`.

`Instrument.debye_scherrer` applies no capillary absorption until you give a capillary radius or µR.
Its capillary offsets can refine only once you give the goniometer radius.

## X-ray source

`Source` is a constant-wavelength X-ray source, `kind="xray_cw"`.

| Field | Type | Default | Meaning |
|---|---|---|---|
| `Source.lines` | `list[EmissionLine]` | required | one entry per emission line, at least one |
| `Source.polarization` | `Parameter` | 0.5, in [0, 1] | the fraction K of {eq}`corr-lp`; 0.5 is an unpolarised beam |
| `Source.kbeta` | `"filter"`, `"monochromator"`, `"mirror"` or `None` | `None` | what stands in the beam as far as Kβ goes |
| `Source.dispersion` | `Dispersion` or `None` | on | anomalous scattering, {eq}`int-friedel` |
| `Source.harmonics` | `list[Harmonic]` | `[]` | declared λ/n orders; refused on this radiation ([Monochromator harmonics](#monochromator-harmonics)) |
| `Source.kind` | `"xray_cw"` | `"xray_cw"` | the discriminator |

`Source.kbeta` decides whether the contamination screen looks for Kβ and tungsten Lα lines.
`None` means undeclared, and the screen runs.
`"monochromator"` skips both searches.
`"filter"` and `"mirror"` are recorded and change nothing, because the screen still finds an injected leak at 2 % of Kα behind either.
The screen reads the field where it is handed the source: `pick_peaks` and `diagnose(source=)`.
The GUI's import wizard fills `kbeta` from the file's header.
A monochromator after the sample gives `"monochromator"`, otherwise a filter gives `"filter"` and a mirror `"mirror"`.
A file that lists a monochromator before the sample stays `None`.

`Source.primary_wavelength` is the first line's wavelength as a float, and every d-spacing is quoted against it.
`Source.wavelength_parameters` is the list of live wavelength `Parameter` objects, one per line, for code that writes a wavelength.

### Emission lines

| Field | Type | Default | Meaning |
|---|---|---|---|
| `EmissionLine.wavelength` | `Parameter` | required | λ in Å, positive |
| `EmissionLine.weight` | `Parameter` | 1.0, at or above 0 | intensity relative to line 0 |

A bare number is accepted for the wavelength, so `EmissionLine(wavelength=1.5406)` builds one bounded below at 1e-3 Å and left to the plan.
Line 0's weight is locked at 1, because it is degenerate with the phase scales.
The presets give a Kα2 line a weight of `ka2_ratio`, in [0, 1].
Each line diffracts at its own Bragg angle, so a doublet's splitting grows with tan θ {eq}`pos-doublet` and is never a fixed 2θ offset.

### Wavelength refinement

`instrument_calibrate` is the only preset plan that frees `EmissionLine.wavelength` or `NeutronSource.wavelength`, and only against a standard whose cell is fixed.
Bragg's law {eq}`pos-bragg` fixes only the product of λ with the reciprocal cell, so on one pattern a free λ is a flat direction while every cell is free.
With one phase's whole cell fixed by you (`vary=False`, or `Refinement.hold`), λ refines on one pattern beside the other phases' free cells.
That is how a beamline's wavelength is calibrated: a standard of certified cell, such as NIST SRM 640c silicon, holds the scale the cell would otherwise trade against λ.
Every other cell in the pattern must then be free, or fixed by you too.
Nothing an earlier stage refined may be fixed in λ's stage, be it a cell, the zero shift or a width: it was fitted with the starting λ and carries that error.
A row refined together with λ beside the standard is measured, and a later stage may fix it.
The esd of λ then leaves that row's uncertainty out, so keep the row free if you quote the esd.
What an earlier stage refined is remembered within one `fit` call: a row refined in one call and left fixed in the next is not counted.
Beside anything else that stays put, a plan's stage leaves λ fixed, and `WAVELENGTH_NOT_FREED` names it and the call that decides it.
A fit with λ set to refine is refused before the first stage if its plan would do that, or would leave λ beside a free cell with no whole cell fixed by you.
A joint fit lets a cell be where the plan's earlier stages find its phase absent from the data; a single-pattern fit refuses it there too.
In a joint fit all of this holds for every pattern linked to λ's by a shared cell.

Two kinds of fit refine λ without that condition.
On one pattern where no cell is free, λ refines against every cell as it stands.
In a joint fit where another pattern's wavelength is held, λ refines against that one.
If something beside λ stayed put there that nobody vouches for, `WAVELENGTH_UNDECIDED` names it: the esd of λ does not include that error.
Beside a standard whose cell you fixed, that can be the other pattern's wavelength, if you did not fix it and it did not refine, or if it was refined beside something undecided and then fixed.
`WAVELENGTH_CALIBRATION` names every cell λ was measured against, with its value.
A solve that finds both free refuses, naming the degeneracy:

```python
from rietx import Instrument, Structure
from rietx.examples import examples_dir
from rietx.params.vector import ParameterTable

wavelength = "instrument.source.lines.0.wavelength"
structure = Structure.from_cif(examples_dir() / "fluorapatite.cif")

held = ParameterTable(structure, Instrument.debye_scherrer(wavelength=1.5406))
assert held.set_vary([wavelength], True) == [wavelength]   # no cell is free
held.check_wavelength_against_cell()                        # a solve accepts it

free = ParameterTable(structure, Instrument.debye_scherrer(wavelength=1.5406))
free.set_vary(["phases.0.cell.a"], True)
assert free.set_vary([wavelength], True) == []              # skipped beside a free cell

held.set_vary(["phases.0.cell.a"], True)
try:
    held.check_wavelength_against_cell()
except ValueError as exc:
    assert "cannot both be free" in str(exc)
else:
    raise AssertionError("a free λ beside a free cell was accepted")
```

An instrument built from an anode name has a fixed λ, and a plan of your own that lists it reports `HOLD_BLOCKED_PLAN`.
`instrument_calibrate` passes over a tube's λ without that finding, and `StageResult.blocked_by_hold` lists it.
To refine it anyway, free it first with `Refinement.set_vary("instrument.source.lines.0.wavelength", None)`.

Patterns of one specimen fitted together share one cell, and that breaks the degeneracy too.
With no cell fixed by you, hold one wavelength and free at most N − 1 of N, holding the wavelength of the pattern that determines the cell best.
Each free wavelength then needs its pattern's cell shared with a pattern whose wavelength is held.
Beside a standard whose cell you fixed, every wavelength can refine, on the condition above.
With a time-of-flight bank in the fit a fixed cell is not enough, and one wavelength must be held: calibrate λ on the scans without the bank first.
[How to fit several patterns of one specimen together](../guides/joint.md) shows the procedure.

Only line 0's wavelength can refine.
The ratio between lines of one source is atomic physics: the Kα1/Kα2 pairs come from one column of the NIST tabulation, known to about 20 ppm.
A secondary line's wavelength is therefore locked, as line 0's weight is.
It does not follow line 0: while line 0 refines, it keeps the value you gave it, and an error there pulls line 0 with no warning.

On an X-ray source, a λ/2 harmonic can only be a second `EmissionLine` at its own fixed wavelength.
That wavelength does not follow line 0 as it refines.
A `Harmonic` declared on a neutron source is derived from the fundamental and follows it.

### Anomalous dispersion

`Dispersion` is on by default.

| Field | Type | Default | Meaning |
|---|---|---|---|
| `Dispersion.table` | `"cromer_liberman"` | `"cromer_liberman"` | where f′ and f″ come from: the Cromer-Liberman tabulation to 70 keV, and its continuation computed from EPDL2025 cross-sections to 200 keV |
| `Dispersion.overrides` | `dict[str, tuple[float, float]]` | `{}` | measured (f′, f″) per element, such as `{"Zn": (-3.1, 0.5)}` |

f′ and f″ are constants of the element and the wavelength, looked up once when a stage compiles, and never refined.
An override key is a bare element symbol, because f′ and f″ are core-level effects.
An override for an element that no atom of the model is changes nothing, and the fit warns, naming it.
Near an absorption edge the table is wrong in principle, since f″ there depends on the compound.
A wavelength inside an absorption-edge interval of the table raises, and an override lifts that refusal for its element.
Each emission line takes f′ and f″ at its own wavelength.
Two lines that differ by less than 0.5 % of Z, as most Kα doublets do, share one structure factor ([One structure factor per emission line](#int-per-line)).
A Kβ line declared with `source.lines.append(rx.EmissionLine(...))` therefore scatters with its own.
An override is one pair for every emission line, so beside a Kβ line it also holds that element's f′ and f″ equal on both.
`RefinementResult.radiation.dispersion` records the pairs a fit used.
`dispersion=None` declines the correction, reproduces the numbers of versions before 1.0 exactly, and reports [`DISPERSION_NEGLECTED`](diagnostics-corrections.md#dispersion_neglected).

## Neutron source

`NeutronSource` is a constant-wavelength neutron source, `kind="neutron_cw"`.
It is a class of its own because almost every field of an X-ray source has no meaning for neutrons.

| Field | Type | Default | Meaning |
|---|---|---|---|
| `NeutronSource.wavelength` | `Parameter` | required | λ in Å ([Wavelength refinement](#wavelength-refinement)) |
| `NeutronSource.harmonics` | `list[Harmonic]` | `[]` | declared λ/n monochromator orders ([Monochromator harmonics](#monochromator-harmonics)) |
| `NeutronSource.kind` | `"neutron_cw"` | `"neutron_cw"` | the discriminator |

Read-only properties let code written for an X-ray source run unchanged.

| Property | Value |
|---|---|
| `NeutronSource.lines` | the fundamental, then one line per declared harmonic; the fundamental's weight is 1 |
| `NeutronSource.primary_wavelength` | the wavelength as a float |
| `NeutronSource.wavelength_parameters` | the live wavelength `Parameter`, in a one-element list |
| `NeutronSource.polarization` | 1.0, fixed |
| `NeutronSource.dispersion` | `None` |

`NeutronSource.lines` builds new objects at each access.
A write through `lines[0].wavelength` is lost, so write a refined wavelength through `wavelength_parameters`.

K = 1 because a monochromator does not polarise neutrons the way the Thomson cross-section polarises X-rays.
The Lorentz-polarisation factor {eq}`corr-lp` then reduces to the Lorentz factor 1/(sin²θ cos θ), and no separate correction code exists.
K is fixed by force, so `Refinement.set_vary` cannot free it.

There is no anomalous dispersion.
The neutron analogue is a complex scattering length near a nuclear resonance.
It belongs to a few nuclides rather than to the source, so there is no field to set, and `DISPERSION_NEGLECTED` stays quiet.

The scattering amplitude is the only part of the calculation that changes.
A nucleus is a point scatterer on this scale, so its scattering length b is one number per species, independent of Q, and it may be negative.
[The neutron scattering length](../theory/intensities.md#the-neutron-scattering-length) gives the amplitude and its source.
A species with no tabulated scattering length raises when the model compiles, naming the species.

`Instrument.constant_wavelength_neutron` builds a capillary geometry, so the cylindrical absorption correction and the capillary offsets apply unchanged.

```python
from rietx import Instrument

bt1 = Instrument.constant_wavelength_neutron(wavelength=2.0780, fwhm_deg=0.3)
assert bt1.source.kind == "neutron_cw"
assert bt1.source.polarization.value == 1.0
assert bt1.source.dispersion is None
```

Pass `fwhm_deg`, the peak width you see in the pattern, in degrees.
It sets `ProfileTCHZ.w` to the square of that width and leaves `x` at its default, so the starting profile is a Gaussian of that width at every angle.
Left out, it is 0.5°. `None` raises, and so does a number that is no width, such as zero or a negative one.

The evaluation windows of each stage are sized from the starting width, so a fit started far too narrow can miss the lines and stop at a wrong answer.
From 0.5° none of 384 test fits did, over 24 measured patterns whose narrowest lines are 0.2° to 1.0° wide.
From about 0.03°, the width the X-ray constructors start at, 94 did, and 88 of those had `status` `converged` and `usable` true.
No measured pattern with lines under 0.18° has been tried. On calculated patterns with 0.10° lines, every fit from 0.5° ended where one started at the true width did.

`sample_refine` and `series_sample_refine` hold the instrument's widths.
They would keep 0.5° and could not fit a sharper line, so give them a [calibrated profile](../guides/calibrate.md).

The width bounds are an X-ray instrument's.
No width has a chosen ceiling. Each stops at the width of the 2θ axis, 180° for `x` and `y` and 180² deg² for `u`, `v` and `w`, which no peak reaches.
`u`, `v` and `y` have no chosen floor either, so a long-wavelength neutron line's model builds: on the ILL D1B Co₃O₄ set at λ = 2.52 Å the published model has V = −0.501.
The neutron constructor builds its profile with `ProfileTCHZ.coarse`, which builds all five widths from values.

```python
from rietx.schemas.instrument import ProfileTCHZ

try:
    ProfileTCHZ(u=1.576)
except ValueError as refusal:
    assert "ProfileTCHZ.coarse" in str(refusal)
else:
    raise AssertionError("a bare width is refused")
d1b = ProfileTCHZ.coarse(u=1.576, v=-0.501, w=0.475)
assert d1b.v.min == -(180.0 ** 2) and d1b.w.max == 180.0 ** 2
```

`Geometry.surface_roughness` is refused on a neutron source, because neither roughness model has a regime where the beam penetrates centimetres.

## Time-of-flight bank

`TOFSource` is one detector bank of a neutron time-of-flight diffractometer, `kind="neutron_tof"`.
The whole moderator spectrum reaches the specimen, and a bank at a fixed angle separates the reflections by arrival time.
The source has no wavelength.
A reflection's position comes from its d-spacing through the bank's calibration, {eq}`pos-tof`: TOF = DIFC·d + DIFA·d² + TZERO + DIFB/d.

`Refinement.fit` refines one bank in Rietveld mode.
[Time-of-flight patterns](data.md#time-of-flight-patterns) lists what is still refused on one, each by name.

| Field | Type | Default | Meaning |
|---|---|---|---|
| `TOFSource.difc` | `Parameter` | required | the linear term in µs/Å, at least 1 |
| `TOFSource.difa` | `Parameter` | 0 | the quadratic term in µs/Å², usually small and often negative |
| `TOFSource.tzero` | `Parameter` | 0 | the constant offset in µs |
| `TOFSource.difb` | `Parameter` | 0 | GSAS-II's 1/d term, in µs·Å |
| `TOFSource.two_theta_bank_deg` | `float` | required | the bank's fixed scattering angle, in (0, 180)° |
| `TOFSource.l1_m` | `float` or `None` | `None` | primary flight path in m, a record of the file |
| `TOFSource.l2_m` | `float` or `None` | `None` | secondary flight path in m, a record of the file |
| `TOFSource.profile_tof` | `ProfileTOF` | all zero | the GSAS type-3 peak-shape coefficients |
| `TOFSource.incident_spectrum` | `IncidentSpectrum` | `ITYP` 0, no spectrum | the moderator spectrum the bank's data still carries |
| `TOFSource.kind` | `"neutron_tof"` | `"neutron_tof"` | the discriminator |

A bare number is accepted for each of the four constants.
No preset plan frees them, because a constant read from an instrument-parameter file is a calibration.
The bank angle is a float and never refines, because it is already folded into the refined DIFC.

The GSAS manual writes the offset `ZERO`, GSAS-II writes `Zero`, and Mantid writes `TZERO`.
The field takes Mantid's spelling, because it is the only one that cannot be confused with `Instrument.zero_shift`.
That field is a 2θ offset in degrees.
The readers map all three.

DIFB is carried because dropping it would be silent.
Neither the GSAS manual nor Mantid documents a fourth term, and GSAS-II evaluates one.
A reader of the three-term relation would put the peaks of a GSAS-II project that sets `difB` in the wrong place, with nothing said.

| Member | Value |
|---|---|
| `TOFSource.polarization` | 1.0, fixed, as for `NeutronSource` |
| `TOFSource.dispersion` | `None` |
| `TOFSource.harmonics_supported` | `False`: there is no monochromator to pass an order |
| `TOFSource.continuous_spectrum` | `True`: `capabilities()` does not report this source as one wavelength |
| `TOFSource.tof_from_d` | the flight time in µs for a d-spacing in Å |
| `TOFSource.d_from_tof` | the d-spacing for a flight time |

With DIFA or DIFB non-zero the relation has no useful closed-form inverse.
`d_from_tof` iterates by successive substitution, and raises rather than return an unconverged value.

### Time-of-flight peak shape

`ProfileTOF` holds the GSAS type-3 coefficients: `ProfileTOF.alpha0`, `ProfileTOF.alpha1`, `ProfileTOF.beta0`, `ProfileTOF.beta1`, `ProfileTOF.sig0`, `ProfileTOF.sig1`, `ProfileTOF.sig2`, `ProfileTOF.gam0`, `ProfileTOF.gam1` and `ProfileTOF.gam2`.
Each is a term of a polynomial in the reflection's d-spacing, where `ProfileTCHZ` uses the angle:

$$
\alpha(d) = \alpha_0 + \alpha_1/d, \quad
\beta(d) = \beta_0 + \beta_1/d^4, \quad
\sigma^2(d) = \sigma_0^2 + \sigma_1^2 d^2 + \sigma_2^2 d^4, \quad
\gamma(d) = \gamma_0 + \gamma_1 d + \gamma_2 d^2 .
$$

All ten default to 0, and no preset plan frees them, because an instrument-parameter file's profile is a calibration refined against a standard.
The three `sig` terms are variances and are bounded below at 0.
A bare number becomes a `Parameter` with the field's unit and bounds.
A stage frees them like any other parameter in a bank's table.
The forward model evaluates them ([Time-of-flight: the back-to-back exponentials](../theory/profiles.md#time-of-flight-the-back-to-back-exponentials)).
While every Lorentzian width is zero and held (the three `gam` terms and each phase's `lor_size` and `lor_strain`), a stage compiles the back-to-back pair convoluted with a Gaussian (GSAS type 1), and otherwise with a pseudo-Voigt (type 3).
An all-zero profile, and a σ²(d) or γ(d) that goes negative over the fitted range, are refused by name.

### Incident spectrum

`IncidentSpectrum` is the moderator spectrum a bank's data still carries, and whether it carries one is a fact about the file.

| Field | Type | Default | Meaning |
|---|---|---|---|
| `IncidentSpectrum.itype` | `int` | 0 | the GSAS `ITYP` function number; 0 is no spectrum |
| `IncidentSpectrum.coefficients` | `list[Parameter]` | `[]` | the file's `ICOFF` block, with the file's esds on `stderr` |
| `IncidentSpectrum.tof_min_us` | `float` or `None` | `None` | start of the flight-time window the spectrum was fitted over, in µs |
| `IncidentSpectrum.tof_max_us` | `float` or `None` | `None` | end of that window, in µs |

The file gives the window in milliseconds, and the reader converts it.
A type the GSAS manual does not define is refused by number.
Types 1 and 2 take 11 coefficients and types 3 to 5 take 12, and a list of another length is refused rather than padded.
The default, type 0 with no coefficients, is what a reduction that already divided by a vanadium measurement leaves.
ISIS GEM, SNS NOMAD and POWGEN write it.
A LANSCE-style file writes `ITYP 1` with a full `ICOFF` block.
`read_gsas_tof_iparm` holds to the documented layout, and refuses a block whose fifth pair (P<sub>10</sub>, P<sub>11</sub>) is non-zero.
`rietx.io.legacy.read_lansce_iparm` carries such a block as written.
The forward model evaluates the spectrum, the fifth pair as P<sub>10</sub>·exp(−P<sub>11</sub>·T⁵), and multiplies the calculated Bragg sum by it, never the background ([The incident spectrum of a time-of-flight bank](../theory/corrections.md#the-incident-spectrum-of-a-time-of-flight-bank)).

### Building a bank

`Instrument.tof_neutron_bank` is the constructor, with the same shape as `Instrument.constant_wavelength_neutron`.
A multi-bank experiment is several instruments, one per bank, because DIFC, the angle and the whole profile differ per bank.

A bank's parameter table carries its own rows: `instrument.source.difc`, `instrument.source.difa`, `instrument.source.tzero`, `instrument.source.difb`, `instrument.source.profile_tof.*` and `instrument.source.incident_spectrum.p*`.
It does not carry the constant-wavelength rows whose roles these play: `instrument.profile.*` (the widths), `instrument.zero_shift` (the zero) and the two specimen position aberrations.
A pattern naming one of those matches nothing on a bank, and `vary=True` written on one of them is refused by name.

```python
from rietx import Instrument

# a synthetic bank at 90°: DIFC ≈ 505.555·L·sin θ for a total path L in m
bank = Instrument.tof_neutron_bank(
    difc=12000.0, difa=-1.5, tzero=-5.0,
    two_theta_bank_deg=90.0, l1_m=30.0, l2_m=3.5)
assert bank.source.kind == "neutron_tof"
assert round(float(bank.source.d_from_tof(bank.source.tof_from_d(3.1355))), 4) == 3.1355
```

`read_gsas_tof_iparm` fills a bank in from a GSAS instrument-parameter file.

## Monochromator harmonics

A crystal monochromator set to pass λ also reflects the higher orders of the same planes.
The beam therefore carries a small λ/n component for every order that is not extinct, {eq}`pos-harmonic-mono`.
At a given 2θ that component diffracts from planes of spacing λ/(2n sin θ), so its peak from a given hkl sits at lower 2θ than the fundamental's, {eq}`pos-harmonic-d`.
Left out of the model, it is intensity where the model puts none.

Declare it with `Harmonic`, on the source or through the constructor, naming the orders the monochromator passes:

```python
from rietx import Instrument
from rietx.schemas.instrument import Harmonic

# NIST BT-1's Cu(311) passes λ/2
bt1 = Instrument.constant_wavelength_neutron(
    wavelength=1.54040, fwhm_deg=0.3, harmonics=[2])
assert [line.wavelength.value for line in bt1.source.lines] == [1.54040, 0.77020]
# a harmonic's λ is derived, so it is never free even when the fundamental is
assert [line.wavelength.vary for line in bt1.source.lines] == [None, False]

# general in n
thirds = Instrument.constant_wavelength_neutron(1.54040, harmonics=[2, 3])
assert len(thirds.source.lines) == 3
assert thirds.source.harmonics == [Harmonic(order=2), Harmonic(order=3)]
```

The order has no default, because which orders pass depends on the monochromator's crystal.
Cu(311) and graphite pass λ/2.
In the diamond structure of Si and Ge, a reflection on all-odd indices has its second order extinct, so Si(111), Ge(311) and Ge(733) pass λ/3 and no λ/2.
`harmonics=True` is refused with that message.

| Field | Type | Default | Meaning |
|---|---|---|---|
| `Harmonic.order` | `int`, ≥ 2 | none, required | n in λ/n |
| `Harmonic.weight` | `Parameter` | 0.01, at or above 0 | intensity relative to line 0, as for any emission line |
| `Harmonic.wavelength_factor` | `float` | derived | 1/n, the factor on the fundamental wavelength |

The weight starts at 1 %, below every value reported for a real beamline, so the fit has to move it to reach one.
A weight that refines far above a few per cent says the peaks it fills are not harmonic peaks.
Free the weights with `instrument.source.lines.*.weight` once the profile and the scale are settled, never in the first stage.
The refined weight, with its esd, is the fraction of the fundamental, and [`HARMONIC_HELD`](diagnostics-corrections.md#harmonic_held) says when it was never freed.

`Source.harmonics_supported` and `NeutronSource.harmonics_supported` say whether a radiation accepts a declaration at all: `False` and `True`.
The refusal reads them, and so does `RadiationCapability.harmonic_contamination`, the answer `capabilities().radiations` gives.
Both classes have a `harmonics` field, so read support from the flag.

A harmonic is an emission line and not a phase.
The usual workaround is an extra phase with a doubled lattice parameter, which gets the positions right and the intensities wrong.
A cell 2a has d′ = 2d, so λ diffracts from it where λ/2 diffracts from the real d, but its structure factors belong to a cell that does not exist.
A line at λ/n diffracts the same hkl list with the same |F|², because |F|² depends on the reflection through sin θ/λ = 1/2d and not on the wavelength that reaches it.
So positions and intensities come out together, for one refinable number.

An empty list is off, and gives the spectrum the source always had, bit for bit.

Three declarations are refused.

- An `order` of 1. n = 1 is the fundamental, and a second copy of line 0 is degenerate with the phase scales.
- A repeated order. Two lines at one wavelength with two weights for one physical component are a flat direction.
- Any harmonic on an X-ray source. Declare the λ/n component as a plain `EmissionLine`, which takes its own f′ and f″. The refusal's message says so.

Whether a monochromator passes a harmonic at all is arithmetic on its reflection.
Cu(311) doubles to the allowed (622), so the second order passes.
A diamond-structure crystal cut on all-odd indices, such as Ge(733), cancels its own second order.
[Monochromator harmonics](../theory/peak-positions.md#monochromator-harmonics) has both.

## Geometry

`Geometry.kind` is `"unstated"`, `"debye_scherrer"`, `"bragg_brentano"` or `"flat_plate_transmission"`, and it decides which other fields apply.
A fit on an unstated geometry applies no geometry correction and warns with [`GEOMETRY_UNSTATED`](diagnostics-refinement.md#geometry_unstated).
A field that belongs to another geometry is refused.

Every geometry:

| Field | Type | Default | Meaning |
|---|---|---|---|
| `Geometry.kind` | one of four strings | `"unstated"` | which geometry, or that none was stated |
| `Geometry.goniometer_radius_mm` | `float` or `None` | `None` | R in mm; required for `bragg_brentano`, and what {eq}`pos-capillary` divides by |
| `Geometry.axial_sl`, `Geometry.axial_hl` | `Parameter` | 0.0, at or above 0 | Finger-Cox-Jephcoat axial divergence: the specimen and receiving-slit half-lengths over R |
| `Geometry.packing_fraction` | `float` | 0.6, in (0, 1] | the solid fraction of the specimen, used to estimate µR and µt |

A capillary, `kind="debye_scherrer"`:

| Field | Type | Default | Meaning |
|---|---|---|---|
| `Geometry.capillary_offset_along_beam` | `Parameter` | 0.0 mm, unbounded | the sin 2θ half of {eq}`pos-capillary`, positive downstream |
| `Geometry.capillary_offset_across_beam` | `Parameter` | 0.0 mm, unbounded | the cos 2θ half, positive toward increasing 2θ |
| `Geometry.mu_r` | `float` or `None` | `None` | µR of the packed specimen, {eq}`corr-rouse`; 0 is off |
| `Geometry.capillary_radius_mm` | `float` or `None` | `None` | the bore radius in mm, used to estimate µR |

A flat plate, `kind="bragg_brentano"` or `kind="flat_plate_transmission"`:

| Field | Type | Default | Meaning |
|---|---|---|---|
| `Geometry.sample_displacement` | `Parameter` | 0.0 mm, unbounded | the specimen surface off the goniometer axis, as cos θ, {eq}`pos-displacement` |
| `Geometry.sample_transparency` | `Parameter` | 0.0, at or above 0 | penetration into the specimen, as sin 2θ, {eq}`pos-transparency` |
| `Geometry.mu_t` | `float` or `None` | `None` | µt of the specimen, {eq}`corr-fp2` and {eq}`corr-fp3a` |
| `Geometry.thickness_mm` | `float` or `None` | `None` | the specimen thickness in mm, used to estimate µt |
| `Geometry.divergence_slit` | `"fixed"` or `"automatic"` | `"fixed"` | an automatic slit's intensities are multiplied by sin θ, {eq}`corr-auto-slit`; `bragg_brentano` only |
| `Geometry.surface_roughness` | `RoughnessSuortti`, `RoughnessPitschke` or `None` | `None` | low-angle intensity loss, {eq}`corr-suortti` or {eq}`corr-pitschke`; `bragg_brentano` and X-rays only |

A transmission plate has no displacement or transparency model: only `Instrument.zero_shift` moves its peaks.
No position correction carries a default bound, and the transparency and the axial ratios keep their floor of 0.
Before 1.10, `Instrument.zero_shift` was held to ±0.5°, a displacement and each capillary offset to ±1 mm, and the transparency to 0.05.
Where a scan cannot separate a position error from the cell, the fit reports [`FLAT_DIRECTION`](diagnostics-refinement.md#flat_direction), but its esd may not grow to show it (WP-2017 group I), with or without a bound.
On 11-BM NAC over 2-24° 2θ with the zero shift and both capillary offsets free, 1.9.0's bounded fit put the cell 1097 ppm from its reference with an esd of 2610 ppm.
The unbounded fit lets the offsets slide to +4.86 and +2.12 mm, puts the cell 5111 ppm away with an esd of 2544 ppm, and both fits reported the same two `FLAT_DIRECTION` findings.
The bound acted as a prior that the mount is aligned, which held on 11-BM, and left the esd as wide.
That prior is a fact about your instrument, so state a bound yourself where you know the mount.

### Divergence slit

An automatic divergence slit keeps the irradiated length constant, and its intensities are a fixed slit's times sin θ.
State it with `Geometry.divergence_slit = "automatic"` and fit the data as measured.
rietx never sets the field from a file.
A scan that another program converted to a fixed slit can still name the slit it was measured with, and then the correction would be applied twice.
So the reader reports the slit ([`PATTERN_MEASURED_WITH_AUTOMATIC_SLIT`](diagnostics-files.md#pattern_measured_with_automatic_slit)) and the field is yours to set.
A saved instrument profile keeps the field, so use one profile per slit setting.
[An automatic divergence slit](../theory/corrections.md#an-automatic-divergence-slit) gives the equation and what it leaves out.

A fixed slit's beam grows longer than the specimen below 2θ₀ = 2·asin(R·δ/L), with δ the slit's opening in radians, R the goniometer radius and L the specimen's length along the beam.
A 1° slit at R = 240 mm overfills a 20 mm specimen below 24°.
Lines below 2θ₀ are measured too weak, by sin θ/sin θ₀, and rietx has no term for it.
Start the fitted range above 2θ₀, or measure with a narrower slit.
In a simulated mixture of 5.71 wt% gypsum, whose strongest line lies at 11.6°, leaving the overfilled range in gave 4.57(9) wt%.
Correct the counts for the detector's dead time before reading the file: losing 10 % of the strongest line lowered Biso by 0.1 Å² in a simulated corundum.

### Absorption

The absorption coefficients are plain floats rather than parameters, and their off states differ.
A capillary is off at µR = 0.
A flat plate in reflection is off at µt = ∞, and leaving `mu_t` unset states that.
A specimen thicker than the penetration depth needs no correction, because the correction is then exactly degenerate with the scale.
So `mu_t` unset differs from `mu_t = 0`, and `mu_t = 0` under `bragg_brentano` is a specimen of no thickness and raises.
Under transmission, `mu_t = 0` is legal and means a non-absorbing plate.
A transmission plate applies the sec θ growth of its illuminated volume whether or not `mu_t` is set.

µR cannot be refined because it is exactly a combination of the phase scale and the displacement parameters.
µt is ill-conditioned against the same parameters, and the specimen's thickness and composition give it.
[Capillary (cylindrical) absorption](../theory/corrections.md#capillary-cylindrical-absorption) and [flat-plate absorption](../theory/corrections.md#flat-plate-absorption) give the factors.

`estimate_mu_r` computes a starting µR from a structure's composition and the geometry.
An X-ray source reads the McMaster cross-sections.
A `NeutronSource` reads the Sears neutron cross-sections of {eq}`corr-mu-neutron`, which weigh hydrogen and the light elements very differently.
It returns `None` rather than raising when it cannot answer:

- the geometry is not a capillary, or has no capillary radius;
- an element is outside the tabulation, a wavelength straddles an absorption edge, or the energy is outside 2-120 keV;
- a neutron species is missing from the Sears table, or is a resonant absorber (Cd, Sm, Eu, Gd or Yb, refused at every wavelength);
- the source kind has no table, as for a time-of-flight bank.

A refinement does the same calculation when `mu_r` is left `None`, and estimates µt from `thickness_mm` the same way.
A declared `mu_r` or `mu_t` is used on every source.

### Capillary offsets

Both capillary offsets default to zero, and no preset plan frees them.
At a synchrotron with a crystal analyser the displacement error is eliminated, so freeing them is a deliberate act.
Setting or freeing either without `goniometer_radius_mm` is refused, because {eq}`pos-capillary` divides by R.

### Surface roughness

`RoughnessSuortti` and `RoughnessPitschke` model the low-angle intensity a rough flat specimen loses.
Each is exactly no correction at its default values.

| Field | Default | Bounds | Meaning |
|---|---|---|---|
| `RoughnessSuortti.a` | 0.5 | [0, 1] | the intensity fraction that survives at grazing incidence; 1 − a bounds the loss |
| `RoughnessSuortti.b` | 0.0 | [0, 5] | the depleted layer's optical depth; sets where in angle the loss falls |
| `RoughnessPitschke.c` | 0.0 | [0, 4] | the strength; 0 is no correction |
| `RoughnessPitschke.tau` | 0.05 | [0, 0.3] | the dimensionless roughness τ |

`RoughnessSuortti.b` gives the same loss at two values, one on each side of a peak, and past about 3 the correction does nothing.
`RefinementResult.roughness_intensity_decrease` is the largest fraction of intensity the correction removes at any reflection, so it reads near zero on either dead branch.
`Identifiability.roughness_absorption` is the fraction of each roughness parameter's effect that the displacement parameters can reproduce, and the reverse.
Read it beside the esds, which already carry that overlap.
[`ROUGHNESS_UNCONSTRAINED`](diagnostics-corrections.md#roughness_unconstrained) reports a Suortti correction that ended exactly off.
[`ROUGHNESS_OUTSIDE_REGIME`](diagnostics-corrections.md#roughness_outside_regime) reports a τ above sin θ of the lowest reflection, and [`ROUGHNESS_PAST_TURNOVER`](diagnostics-corrections.md#roughness_past_turnover) one between half of it and all of it.
`RoughnessSuortti.kind` and `RoughnessPitschke.kind` name the model, so a saved instrument comes back as the model it was.

## Peak width

`ProfileTCHZ` is the instrument's contribution to every peak's width.
Its five widths are in degrees 2θ.

| Field | Type | Default | Meaning |
|---|---|---|---|
| `ProfileTCHZ.u` | `Parameter` | 0.0 deg², in [−180², 180²] | Gaussian tan²θ term, {eq}`prof-caglioti-g` |
| `ProfileTCHZ.v` | `Parameter` | 0.0 deg², in [−180², 180²] | Gaussian tan θ term |
| `ProfileTCHZ.w` | `Parameter` | 1e-3 deg², in [1e-8, 180²] | Gaussian constant term |
| `ProfileTCHZ.x` | `Parameter` | 1e-3 deg, in [0, 180] | Lorentzian 1/cos θ term, {eq}`prof-caglioti-l` |
| `ProfileTCHZ.y` | `Parameter` | 0.0 deg, in [−180, 180] | Lorentzian tan θ term |
| `ProfileTCHZ.shape` | `"tchz_pv"` or `"voigt"` | `"tchz_pv"` | the pseudo-Voigt, or the exact convolution |

Match the physics and not the letters.
GSAS and FullProf swap the X and Y assignments, so match a value copied from another program by its angular dependence.
Size broadening goes as 1/cos θ and strain as tan θ.
Swapping them gives a different width function.

`x` is bounded below at 0, because as θ → 0 the Lorentzian width is `x` itself.
`w` stops at 1e-8 deg², the variance under which the Gaussian width is clamped and every width column is zero, {eq}`prof-caglioti-floor`.
A stored `w` bound below that is raised to it when the object is built.
`u`, `v` and `y` have no floor of their own, and each stops at the mirror image of its ceiling.
What has to stay positive is the total Γ<sub>G</sub>² and the total Γ<sub>L</sub> over the measured range, {eq}`prof-lorentzian-floor`.
The default solver holds both at every reflection, and under `solver="trf"` [`RESOLUTION_NOT_POSITIVE`](diagnostics-refinement.md#resolution_not_positive) reports where either fell below.
Read a negative `u`, `v` or `y` as a statement about the fitted resolution curve, and check the width it gives at both ends of the range.

A width is a `Parameter` carrying its own bounds, and a bare number for any width is refused by name.
The message names two ways out: `ProfileTCHZ.coarse(...)`, which builds all five widths from values, or an explicit `Parameter(value, min, max)`.
A `Parameter` that leaves its bounds out takes the default box, and a value outside it is refused.

`shape` is chosen when the model compiles and does not refine.
Both shapes use the same five widths, so switching shape never changes the parameter table.

## Background

`Instrument.background` holds one of four background models, discriminated on `kind`.
[Background models](background.md) gives each model's fields and how to choose one.

## Extra components

`Instrument.extra_components` is a list of declared peaks, each added on top of whichever background model is in use.
It composes with all three models and leaves their design matrix untouched.
The empty default is off.

The list's type is a union with two members, discriminated on `HumpComponent.kind` and `PeakComponent.kind`.

| Member | `kind` | For | Guide |
|---|---|---|---|
| `HumpComponent` | `"hump"` | a broad Gaussian, for scattering with no Bragg peaks behind it | [How to add a hump to the background](../guides/hump.md) |
| `PeakComponent` | `"peak"` | a sharp pseudo-Voigt that no phase explains, such as a sample holder's line | [How to fit a peak from the sample holder](../guides/holder.md) |

Ask a version which members it has:

```python
import rietx as rx

caps = rx.capabilities()
print(caps.features["extra_components"], caps.extra_component_kinds)
```

```text
True ['hump', 'peak']
```

`Capabilities.extra_component_kinds` is read from the union itself, so it cannot miss a member.

A component is a declaration and never code.
It is stored state, so it survives a save, a history checkout and a replay like any other field.
A member holding an expression over this package's own parameter names would fit the seam, because text serialises and both traced backends differentiate an expression tree.
A member holding a Python function would not fit, because it does not serialise, it does not trace, and it has no JSON form.
No expression member exists yet.

| Field | Default | Bounds | Meaning |
|---|---|---|---|
| `HumpComponent.position` | required | none | the hump's apparent 2θ, or its flight time in µs on a bank |
| `HumpComponent.height` | 0.0 counts | ≥ 0 | its peak value; 0 is off |
| `HumpComponent.fwhm` | 5.0 deg | ≥ `HUMP_FWHM_MIN` (0.1°) | its width in 2θ, or in µs on a bank |
| `HumpComponent.label` | `None` | | free text, never part of a parameter's name |
| `PeakComponent.center` | 0.0 deg | finite `min` and `max` required | the line's apparent 2θ for the primary emission line |
| `PeakComponent.area` | 0.0 counts·deg | ≥ 0 | the integrated intensity; 0 is off |
| `PeakComponent.fwhm` | 0.1 deg | [0.005, 0.5] by default; finite bounds required | the width in 2θ |
| `PeakComponent.eta` | 0.5 | [0, 1] | the Lorentzian fraction of the pseudo-Voigt |
| `PeakComponent.all_lines` | `True` | | place an image of the line at every emission line |
| `PeakComponent.label` | `None` | | free text, never part of a parameter's name |

A hump's position has no bound, because it is not a Bragg position and the fitted range belongs to the pattern rather than the instrument.
A stored document that omits a hump's position opens with it at 0.0°, the default it had before 1.11.
A peak's `center` and `fwhm` need finite bounds, because they size the window the peak is evaluated over, frozen when a stage compiles.
The window spans the centre's bounds and reaches out by a multiple of `fwhm.max` that grows with `eta.max`, about 16 at η = 1.
At the default `fwhm.max` of 0.5° that is about ±8°, so state the bounds you believe.
A window holding no fitted channel is refused, naming the peak.
With `all_lines` set, each emission line's image is scaled by that line's weight times the ratio of its Lorentz-polarisation factor to the primary line's, so `area` is the primary line's area.
A declared peak adds no reflections, so it leaves the observation count `effective_observations` unchanged.
A width bound at 0 is raised to the member's floor when the object is built, because each profile divides by its width.

A declared component is inert until a stage frees it.
A height or area of 0 gives the same pattern as no component at all.
The parameters are named by place in the list, as `instrument.extra_components.0.position` is the first component's position, so a new label never moves a refined value.
Deleting a component renumbers the later ones, and `Refinement.edit` moves each tie, restraint and free path on them to the new number.
It tells a component by its values and its label.
A list changed in `ref.instrument` itself is refused at the next fit where a tie or a restraint names an entry that moved, so change a copy and pass it to `edit(instrument=...)`.
Where two components are alike and one carries a tie or a restraint, deleting either is refused until a `label` tells them apart, set in an edit of its own.
Most presets free `instrument.background.*` in their first stage, and that pattern does not reach them.
`mccusker_structural` frees declared components in its `extra_components` stage, and nothing in the package adds one.
`save_instrument_profile` leaves them out, because a component belongs to the specimen and its holder.

`RefinementResult.hump_width_ratios` holds each hump's fitted width divided by the instrumental width at its position ([Hump widths](#hump-widths)).
On a time-of-flight bank a hump narrower than {{ HUMP_MIN_WIDTH_MULT }} instrumental widths raises [`HUMP_TOO_NARROW`](diagnostics-corrections.md#hump_too_narrow) instead.

:::{note}
Before 1.4.0 the field was `background_peaks` and the class `BackgroundPeak`.
A project, history tree or `.rxt` written then still opens, and its saved plan still frees the hump it froze.
The stored parameter names are migrated on read as well as the values, because a value under a vanished name fails loudly while a pattern under one quietly stops matching.
Code that assigns the old attribute raises.
:::

### Hump widths

`RefinementResult.hump_width_ratios` holds each declared hump's fitted width divided by the instrument's peak width at the hump's position.
Both are full widths at half maximum, and the instrument's leaves out every phase's size and strain broadening.
The table is keyed by the hump's width parameter, such as `instrument.extra_components.0.fwhm`.

The scattering a hump stands for is usually many peak widths wide.
A value near 1 is as sharp as a reflection, and the hump may sit on a line of a phase you have not declared.
rietx sets no limit, because a real feature can be a few peak widths wide.

An entry is `None` where the instrument's width cannot be evaluated at that angle.
The table is empty where no hump is declared, and `None` on a time-of-flight bank, where [`HUMP_TOO_NARROW`](diagnostics-corrections.md#hump_too_narrow) reports a narrow hump.
A joint fit has one table per pattern, on `PatternResult.hump_width_ratios`.
