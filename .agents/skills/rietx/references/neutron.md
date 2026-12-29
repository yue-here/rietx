# 7l. Neutron data

Load it when any pattern in the job was measured with neutrons. A time-of-flight
bank also needs [`tof.md`](tof.md), and a moment or a magnetic reflection
[`magnetic.md`](magnetic.md).

*A reference file of the `rietx` skill. The body it belongs to is [`SKILL.md`](../SKILL.md); section numbers are the ones the body cites.*

**Build a one-wavelength instrument with
`rx.Instrument.constant_wavelength_neutron(wavelength, fwhm_deg=…)`.** Give the
observed width: the default is a synchrotron line, about ten times too narrow.

**Fit the axial divergence in the Pawley step (§10) unless a calibration gives
it** (Finger, Cox & Jephcoat 1994, *J. Appl. Cryst.* 27, 892):
`ref.tie("instrument.geometry.axial_hl", "instrument.geometry.axial_sl")`, then
free `axial_sl`. The preset holds both at 0, `mccusker_structural` never frees
them, and the cell absorbs the error. Wide peaks hide the asymmetry.

**A GoF of 5 to 10 can be correct on monitor-normalised data, where the
difference curve is already good.** Such a file's σ is smaller than √y. Keep the
file's σ.

**A joint X-ray and neutron fit keys every correction to its own pattern**: f₀
with f′/f″ on the X-ray one, and b, a locked polarisation and the magnetic term on
the neutron one. `DISPERSION_NEGLECTED` and `SPECIES_FALLBACK_NEUTRAL` are X-ray
findings. Pattern h's radiation is
`JointRefinement.fitted_instruments[h].source.kind`. §8.30 says where each finding
lands.

**For a moment, stop when no direction you quote was held or turned by a stage**:
read the modulus `moment.dof0`, `StageResult.held` and `moment_turned`, or
`ref.summary(deliverable="magnetic")`.

## Codes

| code | what you must not assume, and what to do |
|---|---|
| `NEUTRON_RESONANT_ABSORBER` | Quote an occupancy or a displacement parameter on that site **without first checking this wavelength is away from the resonance**. The neutron twin of `DISPERSION_NEGLECTED`; it fires for any non-X-ray source, TOF included, and reports where it cannot refuse. A wavelength-resolved fit may not use one thermal value at all |
| `NEUTRON_STRONG_ABSORBER` | Quote a scale or a displacement parameter before the specimen's µR or µt is on the geometry. Cd, Eu, Sm or Gd is in the structure. Silent once either is declared, and on a TOF bank |
| `HARMONIC_HELD` | Quote the harmonic fraction at all. Free `instrument.source.lines.*.weight` in a stage **after** the profile and the scale have settled |
