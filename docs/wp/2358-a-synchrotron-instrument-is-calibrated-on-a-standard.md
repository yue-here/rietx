# WP-2358 — A synchrotron instrument is calibrated on a standard: λ, zero and the resolution, by a preset a user can find

Milestone: unscheduled · Status: ⬜
Track: The specimen is not an angle, and the neutron follow-through
Depends on: 2148 soft (an internal standard mixed into the sample)
Priority: P2 2026-12-09 — a silent wrong answer on a path few fits run: `lab_calibrate` on a synchrotron standard converges, never refines λ, and no code says so; every later cell inherits the λ error by the same fraction; a hand-written plan is the workaround and no page describes it

## Goal

A user with monochromatic synchrotron data calibrates λ, the zero shift and the
instrument resolution on a standard with one preset plan. They save the result
with `save_instrument_profile` and refine samples against it. The calibrate
guide, `PLAN_INFO`, the help entries and every message that sends a user to
`lab_calibrate` name the route that fits the source in hand.

## Context

**What the tree has, checked at `403444d17`.**

- `RefinementPlan.lab_calibrate` (`strategy/staged.py:789`) holds the
  certified cell and frees, in stages: scale and background; zero and
  `sample_displacement`; W; U, V, X, Y; emission-line weights and `axial_sl`;
  Biso. It runs the closing stage and stops on the solver's 1e-9
  (WP-2222, WP-2317 R6). It never frees λ. That is right on a lab anode,
  where λ is a physical constant.
- A free λ beside a held cell is admissible in a single-pattern fit since
  WP-1128 (`ParameterTable.check_wavelength_against_cell`,
  `params/vector.py:3589`). WP-1134 gave it the `WAVELENGTH_CALIBRATION`
  record. `save_instrument_profile` stores the source, so a refined λ travels
  with the profile.
- `tests/test_acceptance_si640c.py` already calibrates λ on real synchrotron
  data with a hand-written plan (`_plan`): scale and background; U, V, W; the
  standard's `lor_size` and `lor_strain`; FCJ with S/L tied to H/L; zero; λ with
  Biso. The data are APS 11-BM's published SRM 640c scan (`11BM_Si640c.xy`,
  2-50° 2θ, header λ 0.412359 Å). The reference is XND 1.42 on the same scan:
  λ +41.4 ppm against the header, esd 0.9 ppm, ρ(λ, zero) = −0.897. rietx's
  full-range fit gives +30.4 ppm. The 11 ppm gap is the asymmetry convention
  (FCJ against XND's A_T2), measured in that file's docstring.
- `Source` records lines and no anode. `Instrument.debye_scherrer(wavelength=…)`
  takes a bare λ and `Instrument.bragg_brentano(radiation="CuKa")` an anode
  name, but the built object does not say which. A plan cannot tell from the
  source whether λ is known.

**Measured 2026-12-09 at `403444d17`.** The acceptance file's `_structure()`
and `_instrument(FULL_LIMITS)` on `11BM_Si640c.xy`, fitted twice:

| plan | status | Rwp | GoF | λ against header | zero (°) | codes |
|---|---|---|---|---|---|---|
| `lab_calibrate` | converged | 0.0830 | 1.363 | 0 (held) | +0.00069 | `CAPILLARY_OFFSET_UNAVAILABLE`, `RESOLUTION_UNCONSTRAINED` |
| acceptance `_plan` | converged | 0.0823 | 1.351 | +30.4 ppm | −0.00013 | `CAPILLARY_OFFSET_UNAVAILABLE`, `WAVELENGTH_CALIBRATION` |

Rwp moves by 0.0007, so Rwp cannot tell the user that λ was left out. Zero
moves by 0.0008° to absorb part of the λ error. No code under
`lab_calibrate` says λ was held. By Bragg's law, a held λ wrong by a fraction
δ moves every cell length later refined against the profile by δ. On this scan
the header carries the beamline's own calibration, so the 30 ppm gap is partly
protocol. A beamline that writes the monochromator's nominal energy into the
header would leave a larger gap. That size was not measured here.

**Where a user is sent to `lab_calibrate` today.** `refine.py:4660, 9003,
9059, 9935`; `help.py:3800`; `report/layer2.py:908, 1072`;
`indexing/diagnostics.py:399, 1064`; `PLAN_INFO["series_sample_refine"]`'s
`when_to_use`; `docs/docs/guides/calibrate.md` and
`examples/guides/calibrate.py` (lab only, simulated pair). Every one of these
reaches a synchrotron user too.

**Design points the stage list turns on.** Each is measured on the two
families below before the preset is written.

1. *λ and the capillary offsets.* λ shifts a peak as tan θ. The along-beam
   capillary offset (WP-1073) shifts it as sin 2θ. Their ratio is 2cos²θ,
   which runs from 2.0 to 1.64 over 2-50° 2θ, so the two columns are nearly
   collinear on typical synchrotron data. Measure ρ and the esds with each
   freed. GSAS-II lets the user free `DisplaceX`/`DisplaceY` beside `Lam`
   (checked (source), `GSASIIpwd.DoCalibInst`); whether a preset should is
   the measurement's call. The offsets need the goniometer radius
   (`CAPILLARY_OFFSET_UNAVAILABLE` fires without it).
2. *The axial ratios.* WP-2012 ruled that H/L stays at its declared value
   because S/L and H/L are interchangeable. The acceptance plan ties them
   equal instead. An analyser-crystal instrument has no receiving slit, so
   the declared H/L needs a meaning there. Measure S/L alone against the tie.
3. *The standard's own broadening.* `lab_calibrate` gives every width to the
   instrument, which is right for a line-profile standard (SRM 660 series).
   The acceptance plan frees Si's own `lor_size` and `lor_strain`, because
   SRM 640c is a line-position standard with real broadening. At synchrotron
   resolution the standard's share is larger than on a lab instrument. The
   bundled 11-BM `.prm` files give every width to the instrument from an
   SRM 660a fit (`tests/data/11bm_gsas.prm`, `11bm_lab6_gsas.prm`), so the beamline follows `lab_calibrate`'s
   convention.
4. *Held by declaration.* The polarisation fraction (POLA 0.99 at 11-BM) and
   the emission-line weights (one line) are not refined.

**Misuse, both ways.** The new preset on a Kα doublet frees λ of a physical
constant. Refuse it before any work, naming `lab_calibrate` (Rule 4, a new
API). `lab_calibrate` on a single-line source is the silent case measured
above. A lab Kα1 instrument behind a Johansson monochromator also has one
line, so line count cannot be the refusal. The fix is a record that λ was held
at its declared value, naming the synchrotron route. Its kind (Rule 1) and
whether it is a new code or a `WAVELENGTH_CALIBRATION` variant are this WP's
call.

**Tier.** Holding a certified cell and refining λ and zero on a monochromatic
source is physics (Bragg) and practice. Every stage beyond that rests on the
measurements above and the practice survey. The preset's stage list takes
`_audit` rows like `lab_calibrate`'s.

**References for the tests.** Two families, both 11-BM capillary:

- `11BM_Si640c.xy`: SRM 640c certificate cell 5.4311946(92) Å held; λ against
  XND 1.42 (cross-code, `tests/data/README.md` § Single-histogram
  refinable-wavelength acceptance data).
- `11BM_LaB6_660a.fxye` (scan 3844): SRM 660a certificate cell 4.1569162(97) Å
  held. λ against the `.prm`'s 0.4131280 Å, which the beamline calibrated on
  LaB6 itself (header `Calibration from: …/11bmb_3843.calib`, the adjacent
  scan). That makes the cell circular for a cell test (`tests/data/README.md`
  § the capillary section) and usable for a λ test (cross-code). A prediction
  to write down before the fit: with λ held, rietx's cell lands 16 ppm below
  the certificate, about 4 ppm of it from 295 K against 22.5 °C. So with the
  cell held, λ should land about 12-16 ppm below 0.4131280 Å.

Both are development data (Rule 2): `test_acceptance_si640c.py` and
`test_acceptance_capillary.py` have run on them. No sealed synchrotron
standard exists in the tree. The preset therefore ships not yet validated,
recorded in `tests/validation_matrix.py`.

**CW neutron.** The physics is the same: a monochromator λ, one line, λ
refinable since WP-1134. The preset applies mechanically. Its line shape
belongs to WP-2324 and WP-2056, and no neutron acceptance is in scope here.

## Rulings needed

- **R1, the preset's name and shape.** It is a name on the main user surface,
  and the field has no standard term. GSAS-II calls the action "Calibrate";
  TOPAS and FullProf ship no plan presets. Options: a new preset beside
  `lab_calibrate`; a radiation-neutral name that also covers CW neutron; or
  `lab_calibrate` made source-aware (a departure from static plans). The
  sample-side plan's name (`lab_sample_refine` on a synchrotron) rides with
  it. **Ruled by the maintainer 2026-12-09: `instrument_calibrate`.** It names
  what is calibrated, matches `save_instrument_profile`, and avoids "lab"
  read as LaB6.
- **R2, what follows from R1 (open).** Read plainly, one
  `instrument_calibrate` serves every instrument and replaces `lab_calibrate`.
  It must then know whether λ is a constant (an anode) or a measurement (a
  monochromator). `Source` does not record which, so this needs a declared
  field (a stored-format change) or a rule read off the lines. The sample
  plan `lab_sample_refine` would be renamed with it. Bring the mechanism to
  the maintainer with the measurements, and confirm the replacement reading
  then.

## Non-goals

- Area-detector geometry (distance, beam centre, tilt) and image integration.
  pyFAI, Dioptas and GSAS-II's image module own them, upstream of a 1D
  pattern. rietx reads 1D patterns.
- An internal standard in a mixture, with the sample's cell free: WP-2148.
- Energy-dispersive data, and TOF (fenced as T-5).
- A calibration from fitted peak positions (GSAS-II's `DoCalibInst` route).
  rietx calibrates by whole-pattern fit.
- Refining the polarisation fraction.
- Neutron line shapes: WP-2324, WP-2056.

## Tasks

- [ ] Practice survey: how TOPAS, FullProf and GSAS-II calibrate λ, zero and
      the resolution on a synchrotron standard; which parameters each frees
      together; which standard serves λ and which the resolution. Add 11-BM's
      and one other beamline's published procedure. Save it to
      `docs/practice.md` under its own heading.
- [ ] Measure design points 1-3 on both families. Record ρ, esds and λ
      against each reference in this file's handover.
- [ ] Bring R2 (one preset or two, and how it knows λ is a constant) with those numbers.
- [ ] The preset: classmethod, `PLAN_PRESETS`, `PLAN_INFO`, `help.py`, the
      closing stage and the solver's stop as `lab_calibrate`. Refuse a doublet
      source before any work. `tests/test_acceptance_si640c.py` keeps its own
      plan; a new test runs the preset on both families.
- [ ] `lab_calibrate` on a single-line source records that λ was held and
      names the synchrotron route. `_audit` row, `help.py` entry if a code is
      added; the text is reader output for the maintainer before merge.
- [ ] Every site listed under "Where a user is sent" names the route that
      fits the source in hand.
- [ ] The calibrate guide gains a synchrotron section, its code a script in
      `examples/guides/` run by `tests/test_examples.py`.
- [ ] `tests/validation_matrix.py` rows: the two families, tier cross-code,
      the topic not yet validated.
- [ ] Tests: the preset lands λ within the reference envelope on both
      families; the doublet refusal; the held-λ record. Obs/calc/diff PNGs to
      `tests/output/`.
- [ ] Skill: a routing row keyed by the preset's name, saying which standard
      calibrates what on a synchrotron.

## Acceptance

On `11BM_Si640c.xy` and `11BM_LaB6_660a.fxye` the preset refines λ inside the
envelope of its references, with the certified cell held. `lab_calibrate` on a
single-line source says that λ was held. The preset on a Kα doublet raises
before any work.

```sh
.venv/bin/python -m pytest tests/test_acceptance_si640c.py tests/test_acceptance_capillary.py
.venv/bin/python -m pytest tests/test_audit_table.py tests/test_help.py tests/test_examples.py
.venv/bin/python -m ruff check src tests examples
```

## References

- NIST SRM 640c and SRM 660a certificates (the held cells).
- `tests/test_acceptance_si640c.py`'s docstring (XND 1.42 numbers, the FCJ
  against A_T2 gap).
- McCusker et al. (1999), *J. Appl. Cryst.* 32, 36-50, eq. 4 (capillary
  offsets, WP-1073).
- GSAS-II 5.8.4 source, `GSASIIpwd.DoCalibInst` (which parameters its
  calibration frees).

## Handover log

- **2026-12-09** — created at the maintainer's request (synchrotron users
  need a calibration route). No open WP owns it: WP-2148 owns the wavelength
  fence for a held standard in a mixture, and WP-2324 and WP-2056 own neutron
  line shapes. The two-plan measurement above was run on `403444d17` with the
  acceptance file's own structure and instrument. Next: the practice survey,
  then the three measurements.
