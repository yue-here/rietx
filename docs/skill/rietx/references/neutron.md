# 7l. Neutron data

Load it when any pattern in the job was measured with neutrons. A time-of-flight
bank also needs [`tof.md`](tof.md), and a moment or a magnetic reflection
[`magnetic.md`](magnetic.md).

*A reference file of the `rietx` skill. The body it belongs to is [`SKILL.md`](../SKILL.md); section numbers are the ones the body cites.*

**Build a one-wavelength instrument with
`rx.Instrument.constant_wavelength_neutron(wavelength, fwhm_deg=…)`.** Give the
observed width. Left out, the fit starts at 0.5°, and a plan that holds the
instrument (`sample_refine`) keeps it: load a calibrated profile for one.

**The preset holds the axial divergence at 0** (`instrument.geometry.axial_sl` and
`axial_hl`), and no stage of `mccusker_structural` frees it. Take the values from a
refined standard (`load_instrument_profile`).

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
| `MODULATION_WITH_PROPAGATION_VECTOR`, `MODULATION_MORE_THAN_ONE_VECTOR` | Fit a `Phase.modulation` the model refused. Each is an error at construction; `rietx.help.explain(code)` names what to declare |
