# 7k. The time-of-flight family: a bank, its calibration, and what follows λ along it

Load it when the pattern is a neutron time-of-flight bank (`pattern.tof` set, `source.kind` `"neutron_tof"`), or a code below fired.

*A reference file of the `rietx` skill. The body it belongs to is [`SKILL.md`](../SKILL.md); section numbers are the ones the body cites. The signatures are in [`api-tof.md`](api-tof.md).*

**A bank is one histogram on its own axis.** The abscissa is a flight time in µs; every reflection arrives at the bank's one fixed angle, separated by d. Positions follow T = DIFC·d + DIFA·d² + TZERO + DIFB/d (`instrument.source.difc` …); the peak is a back-to-back exponential pair convoluted with a Gaussian or pseudo-Voigt, widths polynomial in d (`instrument.source.profile_tof.*`); the Lorentz factor is d⁴·sin θ. A one-bank fit is Rietveld or Pawley; its result carries `tof`, never `two_theta`. `two_theta_limits` (on `fit`, `run_stage`, `suggest` and `plot`) is in degrees 2θ on a scan and in µs on a bank.

**The calibration is never in the data file** (the readers are in `api-tof.md`; a `Type: PNT` file's `Z`, `X`, `Y` fill `profile_tof.gam0`-`gam2`). It comes back **held**: a standard's DIFC freed beside a free cell reopens the λ-versus-cell flat direction. Free a constant only against a held, certified cell.

**A bank has no constant-wavelength rows.** `instrument.profile.*`, `instrument.zero_shift` and the two sample aberrations are not in its table (issue #442): a glob naming them matches nothing, and `STAGE_FREED_NOTHING` says so; free `instrument.source.profile_tof.*` and `instrument.source.tzero`. The four sample widths refine, but `lor_size` holds K/L in Å⁻¹ and `gauss_size` its square (a white beam states no λ), stored as `1/A`; a non-zero size in `deg` (a lab fit's) is refused, naming K/L = (π/180)·value/λ. Seed one as `Parameter(value=..., unit="1/A")`: a bare `Parameter` takes `deg`.

**What one channel holds is a declaration** (`pattern.intensity_basis`, `PATTERN_INTENSITY_BASIS_UNKNOWN`): the bases differ by W(T), a slope a displacement parameter pays for, and `fit`, `run_stage`, `predict` and `suggest` refuse a bank left at `None`.

**A coarse stage is not the answer.** On a pseudo-Voigt bank every declared stage but the last sizes the Lorentzian tail at `RefinementPlan.intermediate_lorentz_window_tol` (1e-2), the last and closing stage at 1e-4 (`StageResult.lorentz_window_tol`). Quote only the answer's numbers, `RefinementResult`'s.

**Several banks are one joint fit** (`JointRefinement`, `rx.refine_joint`): an instrument and a pattern per bank, plus a scan of the same specimen if wanted. Calibration, profile, scale and background are per bank; structure, extinction and sample widths shared. A bank without an esd column is refused unless `weights=` is given. With the cell free, hold the highest-angle bank's DIFC and its `profile_tof.alpha1` (α₁/d moves peaks ∝ d as DIFC does: `FLAT_DIRECTION`), and free the others' DIFC by scoped path (`pattern.1.instrument.source.difc`); all N free is refused.

**Refused on a bank, by name:** Le Bail; Pawley in a joint fit or on one phase beside Rietveld ones (Pawley also holds the incident spectrum); `refine_sequential`, the project container, peak picking and indexing, March-Dollase and Stephens (written in deg 2θ), a spherical-harmonic texture, soft restraints, a magnetic moment or propagation vector, a scalar `Geometry.mu_r` or `Geometry.mu_t`, an all-zero `ProfileTOF`, a σ²(d) or γ(d) polynomial negative over the fitted range, and a P-spline air term. Absorption and extinction are **not** refused: they apply per reflection at λ_hkl = 2·d·sin θ_bank, from `capillary_radius_mm` and the composition.

## Codes

| code | what you must not assume, and what to do |
|---|---|
| `TOF_CHANNEL_WIDTH_APPLIED` | (info) Read a displacement parameter without knowing whether W(T) was modelled. It was (`'counts'`: GSAS's W in I_o = I'_o/(W·I_i), from the pattern's **own** abscissa). If the export already divided by the bin width, declare `'density'`: a varying W applied twice biases Biso the other way |
| `PATTERN_SIGMA_FROM_DENSITY` | (info, HDF5 reader) Quote χ² or an esd without knowing where σ came from. The signal is a count per µs with no esds, so σ = √max(y·W, 1)/W, Poisson on y·W, W the spacing of the channel centres. Any other density gets `PATTERN_INTENSITY_SCALED` and no σ. If the channels hold counts and only the unit says per µs, set `intensity_basis='counts'` and `sigma=None` |
| `SPECIMEN_ABSORPTION_TOF` | (info) Read a displacement parameter without knowing whether absorption was modelled. It was, over the quoted µR range (Sears cross-sections). Absent means no `capillary_radius_mm`, which biases Biso on a strong absorber. No `AbsorptionCorrection` record: it holds one µR at one wavelength, and a bank has neither |
| `ABSORPTION_MU_R_OUT_OF_RANGE` | (on a bank) Read the **pair** quoted: µ follows 1/v, so one specimen can be inside the Rouse domain at the short-wavelength end and outside it at long d, where the transmission factor is extrapolated. Constant-wavelength row: §7 |
| `PAWLEY_OFF_DATA_UNDETERMINED` | (info, Pawley on a bank) Look for a named line in the intensity list: it is outside the fitted flight times and is not listed; the message gives its value and esd |
| `HUMP_TOO_NARROW` | (on a bank) Quote a declared hump's parameters. They are µs; `value` is its FWHM over the bank's instrument FWHM there. A hump given no width keeps `fwhm = 5.0` (5 µs), firing wherever the bank's FWHM exceeds 1.25 µs: give `fwhm` in µs. Constant-wavelength row: §7 |
| `BANK_MISFIT_ABOVE_OTHERS` | (warning) Read the pooled statistics as every bank's. Find the named bank's misfit (window, profile, background, a missing phase) before quoting shared numbers; down-weighting it still biases them |
| `BANK_SIGMA_SUSPECT` | (warning) Read the bank's share of the fit as earned: its scatter off the reflections is not its esd column. Growth with lag is misfit, not σ |
| `BANK_REFERENCE_NOT_HIGHEST_ANGLE` | (warning) Read the cell's scale as pinned: hold the backscattering bank's DIFC (McCusker et al. 1999) |
| `BANK_WEIGHT_SHARES` | (info) Assume a bank weighs by its points: χ² follows points, Bragg weight does not |
| `BANK_LEAVE_ONE_OUT` | (info, opt-in `fit(leave_one_out=True)`) The shared shifts in joint esds name the bank the answer compromises with |
