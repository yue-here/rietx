# WP-2358 — One preset calibrates every instrument on a calibrant, and refines λ where a monochromator sets it

Milestone: unscheduled · Status: ⬜
Track: The specimen is not an angle, and the neutron follow-through
Depends on: 2148 soft (an internal standard mixed into the sample)
Priority: P2 2026-12-09 — a silent wrong answer on a path few fits run: `lab_calibrate` on a synchrotron standard converges, never refines λ, and no code says so; every later cell inherits the λ error by the same fraction; a hand-written plan is the workaround and no page describes it. R3 and R4 wait on the maintainer, after measurements this WP makes first

## Goal

Every user calibrates with one preset, `instrument_calibrate`, whatever the
radiation. On a synchrotron it refines λ, the zero shift and the resolution;
on a lab tube it does what `lab_calibrate` does today. The standard comes from
a library of named calibrants that builds its phase with the certified cell
held, or from the user's own cell. The result saves with
`save_instrument_profile`, and samples refine against it. `lab_calibrate`
still runs, as `instrument_calibrate` with a deprecation warning. The guide,
`PLAN_INFO`, the help entries and every message that names a calibration plan
name `instrument_calibrate`.

## Context

**The aim, stated by the maintainer 2026-12-09.** A thin interface suited
to agents. It lets an agent run a calibration correctly in few calls, it
changes nothing else, and it costs the skill few tokens. Three limits
follow:
- The preset and the calibrant library are conveniences over what a user
  can already do by hand: build the standard, hold its cell, write a plan,
  fit, `save_instrument_profile`. That route stays supported and the guide
  shows it beside the preset. No other plan, default or fit changes
  behaviour, apart from `lab_calibrate`'s deprecation.
- What an agent must know goes in the package's own output first:
  `PLAN_INFO`, `help.py`, the λ record's message and the refusals. The
  skill carries at most one routing row (root CLAUDE.md, the `docs/skill/rietx/`
  bullet; WP-1338's cheapest place). No new skill body text.
- Its value over a hand refinement is four defaults, each measured: the
  certified cell held; λ refined on a monochromator and held on an anode
  (30 ppm on Si 640c when missed); the two axial ratios kept identifiable
  (WP-2012; design point 2 measures how); the closing stage (WP-2222). A
  fifth is open until design point 3 is measured: whether the standard's own
  broadening refines. Anything beyond these needs its own case.

**What the tree has, checked at `403444d17`.**

- `RefinementPlan.lab_calibrate` (`strategy/staged.py:789`) never frees the
  cell, so the certified value stays where the user set it. It frees, in
  stages: scale and background; zero and
  `sample_displacement`; W; U, V, X, Y; emission-line weights and `axial_sl`;
  Biso. It runs the closing stage and stops on the solver's 1e-9
  (WP-2222, WP-2317 R6). It never frees λ. That is right on a lab anode,
  where λ is a physical constant.
- A free λ beside a held cell is admissible in a single-pattern fit since
  commit `f8e213e38` (`ParameterTable.check_wavelength_against_cell`,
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
reaches a synchrotron user too. The name also appears in nine manual pages
(`grep -rl lab_calibrate docs/docs`); five skill files
(`SKILL.md`, `references/api.md`, `series.md`, `diagnostics.md`,
`diagnostics-indexing.md`); `schemas/plan.py:210`; `gui/preview.py:15`;
`gui/src/lib/model.ts` (a GUI rebuild); `examples/guides/series.py`; and
tutorials 03, 03b and 04 (edit the `.py`, regenerate the `.ipynb`).
Renaming the existing skill mentions costs the skill no tokens.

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
   SRM 640c is a line-position standard with real broadening. *Corrected
   2026-12-09:* the SRM 660 series is not free of broadening. 660c's
   certificate gives a domain size of about 0.8 µm (information value). On
   the lab 660c pattern, holding that size during calibration lowers the
   instrument's X from 0.0280° to 0.0183° (WP-2232). Giving it all to the
   instrument makes a 1000 Å sample read 14 % too large. A third option is
   to hold the standard's stated size while the instrument is fitted.
   At synchrotron resolution the standard's share is larger than on a lab instrument. The
   bundled 11-BM `.prm` files give every width to the instrument from an
   SRM 660a fit (`tests/data/11bm_gsas.prm`, `11bm_lab6_gsas.prm`), so the
   beamline follows `lab_calibrate`'s convention.
4. *Held by declaration.* The polarisation fraction (POLA 0.99 at 11-BM) and
   the emission-line weights (one line) are not refined.

**The likeliest misuse.** With one preset the silent case above goes away
only if the preset decides correctly whether λ is free (R3). A wrong decision
either frees λ of a physical constant or holds a monochromator's λ. Either
way the fit records which it did and why (`WAVELENGTH_CALIBRATION` or a new
code; this WP's call). The second likeliest misuse is a standard whose cell is
left free. A calibrant from the library cannot be. A phase the user builds
by hand, with its cell free beside a free λ, is refused today by
`check_wavelength_against_cell`. With λ held, nothing refuses it, and zero and
the cell trade along a ridge. Measure whether that case needs a refusal or a
warning.

**The calibrant library.** No calibrant concept exists in the tree. Today the
user builds the standard's phase and holds its cell by hand
(`examples/guides/calibrate.py`: `calibration.hold("phases.0.cell.*")`).
The survey is `docs/practice.md` § Named calibration standards, and a user's
own (2026-12-09). Its findings:
- Only the image calibrators ship a library: GSAS-II (`ImageCalibrants.py`),
  pyFAI and Dioptas. The powder programs checked (FullProf, RIETAN-FP, MAUD)
  ship none. There the user fits the standard as an ordinary phase with its
  cell fixed "at a certificated value" (RIETAN-FP manual § 3.11.3). So a
  powder calibrant library follows image-calibration practice.
- An entry is a name mapped to a cell or a d-spacing list. GSAS-II and pyFAI
  keep each certificate edition (660a, 660b, 660c) as its own name, because
  the certified cell changed between editions.
- A user's own calibrant needs only a cell (GSAS-II's `UserCalibrants.py`,
  pyFAI's `Cell`) or a d list (pyFAI, Dioptas).
- No program checked stores the certified uncertainty, a line-position or
  line-profile flag, or a temperature correction. rietx's entry carries
  the certificate's stated uses because they decide whether the standard's
  own broadening refines (design point 3). That is a departure, and its
  reason. The uses are more than two kinds: SRM 640 certifies line
  positions, SRM 660 line positions and shapes, and SRM 674b and 676a
  intensities for quantitative analysis.

Points the design turns on:
- The minimum a user's own calibrant needs. A cell and a space group suffice
  for a Pawley calibration, where intensities are free. A Rietveld
  calibration needs atoms too.
- The certified temperature. NIST certifies at 22.5 °C; a scan at 295 K
  differs by about 4 ppm on LaB6. No program checked corrects for it; GSAS-II
  writes the temperature into the entry's name. Recording the temperature
  and correcting nothing follows practice. A correction would need each
  standard's thermal expansion with its source.
- A library file enters the wheel, so it states its status where it ships
  (root CLAUDE.md § Licensing). NIST certificate values are U.S. Government
  works.

**Tier.** Holding a certified cell and refining λ and zero on a monochromatic
source is physics (Bragg) and practice. Every stage beyond that rests on the
measurements above and the practice survey. No preset's stage list has an
`_audit` row today. The rows this WP adds are the λ freed-or-held decision,
any new diagnostic code, and the calibrant library's entries if the table
treats a certified value as a seat.

**References for the tests.** Two families, both 11-BM capillary:

- `11BM_Si640c.xy`: SRM 640c certificate cell 5.4311946(92) Å held; λ against
  XND 1.42 (cross-code, `tests/data/README.md` § Single-histogram
  refinable-wavelength acceptance data).
- `11BM_LaB6_660a.fxye` (scan 3844): SRM 660a certificate cell 4.1569162(97) Å
  held. λ against the `.prm`'s 0.4131280 Å, which the beamline calibrated on
  LaB6 itself (header `Calibration from: …/11bmb_3843.calib`, the adjacent
  scan). That makes the cell circular for a cell test (`tests/data/README.md`
  § v0.5 capillary absorption acceptance data) and usable for a λ test (cross-code). A prediction
  to write down before the fit: with λ held, rietx's cell lands 16 ppm below
  the certificate. The data fix λ/a, so with the certified cell held, λ
  should land about 16 ppm above 0.4131280 Å. It would be 12 ppm if the cell
  were first corrected from 22.5 °C to the scan's 295 K, which this WP does
  not do.

Both are development data (Rule 2): `test_acceptance_si640c.py` and
`test_acceptance_capillary.py` have run on them. No sealed synchrotron
standard exists in the tree. The preset therefore ships not yet validated,
recorded in `tests/validation_matrix.py`.

**CW neutron.** The physics is the same: a monochromator λ, one line, λ
refinable since WP-1134. The preset applies mechanically. Its line shape
belongs to WP-2324, and no neutron acceptance is in scope here.

## Rulings

- **R1, the preset's name and shape.** It is a name on the main user surface,
  and the field has no standard term. GSAS-II calls the action "Calibrate";
  TOPAS and FullProf ship no plan presets. Options: a new preset beside
  `lab_calibrate`; a radiation-neutral name that also covers CW neutron; or
  `lab_calibrate` made source-aware (a departure from static plans). The
  sample-side plan's name (`lab_sample_refine` on a synchrotron) rides with
  it. **Ruled by the maintainer 2026-12-09: `instrument_calibrate`.** It names
  what is calibrated, matches `save_instrument_profile`, and avoids "lab"
  read as LaB6.
- **R2, the shape. Ruled by the maintainer 2026-12-09.**
  - One preset serves every instrument. `lab_calibrate` is deprecated: the
    old name runs `instrument_calibrate` and warns once.
  - The preset takes no radiation option. It reads the radiation from the
    instrument, so the fact has one authority. The precedent is
    `strategy/staged.py`'s `_MODE_SUBSTITUTES`, where a preset name runs as
    another preset according to a fact the fit already knows.
  - A library of named calibrants supplies the standard. An entry builds the
    standard's phase with its certified cell held, carries its certificate,
    and says what the certificate certifies it for.
  - A user can bring their own calibrant and enter their own cell.
  - A structure-free fit on a calibrant uses Pawley (DESIGN-RULES Rule 5).
- **R3, how the preset knows λ is a constant (open).** `Source` does not
  record whether λ came from an anode table or a monochromator. A field on
  `Source` is a stored-format change. A rule read off the lines misfiles a
  lab Kα1 instrument behind a Johansson monochromator. Bring the choice with
  the measurements. The lead proposal, shown to the maintainer 2026-12-09:
  the user already types the radiation once, in the instrument constructor.
  A synchrotron user types a wavelength
  (`Instrument.debye_scherrer(wavelength=0.412359)`); a lab user names an
  anode (`Instrument.bragg_brentano(radiation="CuKa")`). The constructor
  knows which it was given and writes it into the new `Source` field. The
  preset reads that field when the fit resolves it, and adds or omits the λ
  stage. `resolve_plan` takes only the plan and the mode today and has
  about a dozen callers (`refine`, `sequential`, `joint`, `project`,
  `report`, the GUI's session and text document, indexing's extinction
  screen). Either each one passes the instrument, or the choice moves later,
  to where the fit compiles against the instrument. Name the seam in R3. A user who builds a `Source` by hand sets the
  field or is refused by name.
- **R4, the calibrant names (open).** The library's call, the user's own
  calibrant (the maintainer's working name: "custom calibrant"), and whether
  `lab_sample_refine` takes a new name are names on the main user
  surface. Bring them together, after the calibrant survey, with each
  entry's fields.

## Non-goals

- Area-detector geometry (distance, beam centre, tilt) and image integration.
  pyFAI, Dioptas and GSAS-II's image module own them, upstream of a 1D
  pattern. rietx reads 1D patterns.
- An internal standard in a mixture, with the sample's cell free: WP-2148.
- Energy-dispersive data, and TOF (fenced as T-5).
- A calibration from fitted peak positions (GSAS-II's `DoCalibInst` route).
  rietx calibrates by whole-pattern fit.
- Refining the polarisation fraction.
- Neutron line shapes: WP-2324.

## Tasks

- [ ] Practice survey: how TOPAS, FullProf and GSAS-II calibrate λ, zero and
      the resolution on a synchrotron standard; which parameters each frees
      together; which standard serves λ and which the resolution. Add 11-BM's
      and one other beamline's published procedure. Save it to
      `docs/practice.md` under its own heading.
- [x] Calibrant survey (2026-12-09, at filing): `docs/practice.md`
      § Named calibration standards, and a user's own.
- [ ] Measure design points 1-3 on both families. Record ρ, esds and λ
      against each reference in this file's handover.
- [ ] Bring R3 (how λ is known to be a constant) and R4 (the names) with
      those numbers and the survey.
- [ ] The calibrant library: entries for the NIST SRMs a user is likeliest to
      hold (the 640, 660, 674 and 676 series), each with its certified cell,
      temperature, uncertainty, certificate and certified uses (line
      position, line shape, quantitative intensity). Each builds a phase with
      the cell held. The data file states its status where it ships.
- [ ] A user's own calibrant: a cell and a space group, atoms optional. Without
      atoms the calibration runs Pawley. A malformed one is refused before any
      work, naming the field (Rule 4).
- [ ] `instrument_calibrate`: classmethod, `PLAN_PRESETS`, `PLAN_INFO`,
      `help.py`, the closing stage and the solver's stop as `lab_calibrate`.
      Its modes include `"pawley"`, where the Biso stage has nothing to free
      and intensities are Pawley's. On a lab doublet it reproduces
      `lab_calibrate`'s numbers bit for bit (`tests/test_v02_core.py`'s
      calibration and `examples/guides/calibrate.py`).
      `tests/test_acceptance_si640c.py` keeps its own plan; a new test runs
      the preset on both synchrotron families.
- [ ] `lab_calibrate` deprecated: the name runs `instrument_calibrate` and
      warns once; `test_api_choices.py` and the manual's plans page follow.
      Whether `lab_sample_refine` is renamed rides with R4.
- [ ] The fit records whether it freed or held λ, and why. `_audit` row,
      `help.py` entry if a code is added; the text is reader output for the
      maintainer before merge.
- [ ] Every site listed under "Where a user is sent" names
      `instrument_calibrate`: messages, help, manual pages, skill rows, the
      GUI (`npm --prefix gui test` and a rebuilt dist).
- [ ] The calibrate guide gains a synchrotron section, its code a script in
      `examples/guides/` run by `tests/test_examples.py`.
- [ ] `tests/validation_matrix.py` rows: the two families, tier `cross_code`,
      the topic not yet validated.
- [ ] Tests: the preset lands λ within the reference envelope on both
      families; the λ decision on each constructor (anode, typed wavelength,
      hand-built source); the record of a freed or held λ; a user's own
      calibrant by Pawley. Obs/calc/diff PNGs to
      `tests/output/`.
- [ ] Skill: rename the existing `lab_calibrate` mentions. Add at most one
      routing row, keyed by `instrument_calibrate`, and only if the package's
      own output cannot carry it. Measure the skill's
      size against `tests/skill_caps.py` before and after.

## Acceptance

On `11BM_Si640c.xy` and `11BM_LaB6_660a.fxye`, `instrument_calibrate` with
the library's calibrant refines λ inside the envelope of its references. On
`tests/test_v02_core.py`'s lab calibration it reproduces `lab_calibrate`'s
numbers bit for bit.
`lab_calibrate` runs it and warns. A user's own calibrant with a cell and a
space group only calibrates by Pawley. Every fit says whether λ was freed or
held.

```sh
.venv/bin/python -m pytest tests/test_acceptance_si640c.py tests/test_acceptance_capillary.py tests/test_acceptance_srm676a.py tests/test_v02_core.py
.venv/bin/python -m pytest tests/test_audit_table.py tests/test_help.py tests/test_examples.py tests/test_tutorials.py tests/test_api_choices.py tests/test_validation_matrix.py tests/test_manual_api.py tests/test_skill_surface.py
.venv/bin/python -m pytest tests/test_skill.py   # the skill size caps (tests/skill_caps.py)
npm --prefix gui test   # the GUI mentions the plan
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
  fence for a held standard in a mixture, and WP-2324 owns neutron line
  shapes. The two-plan measurement above was run on `403444d17` with the
  acceptance file's own structure and instrument. Same day, the maintainer
  ruled the name (R1) and the shape (R2): one preset, `lab_calibrate`
  deprecated, the radiation read from the instrument, a calibrant library
  and a user's own calibrant, Pawley for a structure-free calibration. The
  calibrant survey went into `docs/practice.md`. Next: the synchrotron
  calibration survey (task 1), then the three measurements, then R3 and R4.
