# 7l. Neutron data

Load it when any pattern in the job was measured with neutrons. A time-of-flight
bank also needs [`tof.md`](tof.md), and a moment or a magnetic reflection
[`magnetic.md`](magnetic.md).

*A reference file of the `rietx` skill. The body it belongs to is [`SKILL.md`](../SKILL.md); section numbers are the ones the body cites.*

**Build a one-wavelength instrument with
`rx.Instrument.constant_wavelength_neutron(wavelength, fwhm_deg=…)`.** Give the
observed width: the default is a synchrotron line, about ten times too narrow.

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
| `NEUTRON_RESONANT_ABSORBER` | Quote an occupancy or a displacement parameter on that site **without first checking this wavelength is away from the resonance**. The neutron twin of `DISPERSION_NEGLECTED`; it fires for any non-X-ray source, TOF included, and reports where it cannot refuse. `warning` where the element itself absorbs ≥ 1000 barn (Cd 2520, Eu 4530, Sm 5922, Gd 49700), `info` otherwise (Yb 35, whose resonance lives in the minority ¹⁶⁸Yb at 2230). A wavelength-resolved fit may not use one thermal value at all |
| `HARMONIC_FRACTION` | Transfer the fitted per cent to another pattern, or read it as a property of the specimen. At `warning` level (past 15 %) do not read it as a measurement of the beam at all; the tick marks against the unfitted peaks are what to check |
| `HARMONIC_ABSENT` | Read it as a failure of the correction. It is a *result* |
| `HARMONIC_HELD` | Quote the harmonic fraction at all. Free `instrument.source.lines.*.weight` in a stage **after** the profile and the scale have settled |
| `MODULATION_WITH_PROPAGATION_VECTOR`, `MODULATION_MORE_THAN_ONE_VECTOR`, `MODULATION_T0_MISSING`, `MODULATION_T0_FORBIDDEN`, `MODULATION_WAVE_FUNCTION_NOT_BUILT` | Fit a `Phase.modulation` the model refused. Each is an error at construction; `rietx.help(code)` names what to declare |
