# WP-2358 — One preset calibrates every instrument on a calibrant, and refines λ where a monochromator sets it

Milestone: unscheduled · Status: ✅ 2026-12-24 — one preset, `instrument_calibrate`, calibrates a tube, a synchrotron or a reactor beam (PR #2581), and its axial-ratio tie joined it in PR #2592
Track: The specimen is not an angle, and the neutron follow-through
Depends on: 2148 soft (an internal standard mixed into the sample)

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
  `params/vector.py:3615` at `a8988d7b0`). WP-1134 gave it the `WAVELENGTH_CALIBRATION`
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
   SRM 640c has real broadening of its own. *Corrected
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
  reason. *Corrected 2026-12-23 from the certificates:* NIST states one use
  for the 640 and the 660 series, line position and line shape. SRM 674b and
  676a are internal standards for quantitative analysis whose cells are
  certified too. So the stated use does not decide design point 3.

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
- **R3, a tube's name fixes λ (ruled 2026-12-23, Yue: "Go with your leans").** An instrument
  created from an anode's name (`radiation="CuKa"`) has its λ fixed (`vary=False`). A typed
  wavelength stays undecided, so the preset refines it. Neither a new `Source` field nor an
  instrument argument to `resolve_plan` is added. A hand plan frees a tube's λ after one
  `set_vary` call. `debye_scherrer` accepts an anode's name too, for a lab capillary.
- **R4, the names (ruled 2026-12-23, the same answer).** `rx.Structure.from_standard("SRM 640c")`
  returns the certified standard with its cell fixed. `lab_sample_refine` is renamed
  `sample_refine`. The old name raises naming the new one, by the ruling of 2026-11-23 on renames
  (`docs/rulings.md` § Names and stored files). `lab_calibrate` keeps its own ruling: it warns.
- **A standard brings its own width (ruled 2026-12-23, the same answer).** An entry carries the
  crystallite size and strain its certificate states, held fixed during the calibration, so the
  instrument does not absorb them. What a certificate does not state stays zero and the entry
  says so. The width is set where λ is known, when the calibration starts, and the result
  records it.
- **Which cell pins λ beside a free cell (ruled 2026-12-23, the same answer, on PR #1575).** Only
  one the caller fixed. An undecided cell does not, and λ then stays put. WP-2148 builds it.
- **The axial ratios (design point 2).** Settled by Claude 2026-12-09 under the
  maintainer's 2026-11-30 ruling on #1910 (WP-2012): S/L = H/L tied where no slit
  height is declared, a declared one held. Built 2026-12-24: WP-2012's
  `Stage.tie_axial_ratios="auto"`, asked for by the plan's `lines_axial` stage. The
  maintainer named the option on 2026-12-23.
- **The LaB6 acceptance gate (settled 2026-12-22, handover log).** Brought 2026-12-09 with the measurements; see the
  handover entry.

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

- [x] Practice survey: how TOPAS, FullProf and GSAS-II calibrate λ, zero and
      the resolution on a synchrotron standard; which parameters each frees
      together; which standard serves λ and which the resolution. Add 11-BM's
      and one other beamline's published procedure. Save it to
      `docs/practice.md` under its own heading. Done 2026-12-09:
      § Calibrating λ, zero and the resolution on a synchrotron standard.
- [x] Calibrant survey (2026-12-09, at filing): `docs/practice.md`
      § Named calibration standards, and a user's own.
- [x] Measure design points 1-3 on both families. Record ρ, esds and λ
      against each reference in this file's handover. Done 2026-12-09 (2nd session).
- [x] Bring R3 (how λ is known to be a constant) and R4 (the names) with
      those numbers and the survey. Briefed 2026-12-09 (2nd session); rulings pending.
- [x] The two anode constructors fix λ, and `debye_scherrer` takes an anode's name (R3).
- [x] The standards library, `rx.Structure.from_standard` (R4): entries for the NIST SRMs a user is likeliest to
      hold (the 640, 660, 674 and 676 series), each with its certified cell,
      temperature, uncertainty, certificate and certified uses (line
      position, line shape, quantitative intensity). Each builds a phase with
      the cell held, and with the certificate's size and strain fixed (ruled 2026-12-23).
      The data file states its status where it ships.
- [x] A user's own calibrant: a cell and a space group, atoms optional. Without
      atoms the calibration runs Pawley. A malformed one is refused before any
      work, naming the field (Rule 4).
- [x] `instrument_calibrate`: classmethod, `PLAN_PRESETS`, `PLAN_INFO`,
      `help.py`, the closing stage and the solver's stop as `lab_calibrate`.
      Its modes include `"pawley"`, where the Biso stage has nothing to free
      and intensities are Pawley's. On a lab doublet it reproduces
      `lab_calibrate`'s numbers bit for bit (`tests/test_v02_core.py`'s
      calibration and `examples/guides/calibrate.py`).
      `tests/test_acceptance_si640c.py` keeps its own plan; a new test runs
      the preset on both synchrotron families.
- [x] `lab_calibrate` deprecated: the name runs `instrument_calibrate` and
      warns once; `test_api_choices.py` and the manual's plans page follow.
      `lab_sample_refine` becomes `sample_refine`; the old name raises naming the new one (R4).
- [x] The fit records whether it freed or held λ, and why. `_audit` row,
      `help.py` entry if a code is added; the text is reader output for the
      maintainer before merge.
- [x] Every site listed under "Where a user is sent" names
      `instrument_calibrate`: messages, help, manual pages, skill rows, the
      GUI (`npm --prefix gui test` and a rebuilt dist).
- [x] The calibrate guide gains a synchrotron section, its code a script in
      `examples/guides/` run by `tests/test_examples.py`.
- [x] `tests/validation_matrix.py` rows: the two families, tier `cross_code`,
      the topic not yet validated.
- [x] Tests: the preset lands λ within the reference envelope on both
      families; the λ decision on each constructor (anode, typed wavelength,
      hand-built source); the record of a freed or held λ; a user's own
      calibrant by Pawley. Obs/calc/diff PNGs to
      `tests/output/`.
- [x] Skill: rename the existing `lab_calibrate` mentions. Add at most one
      routing row, keyed by `instrument_calibrate`, and only if the package's
      own output cannot carry it. Measure the skill's
      size against `tests/skill_caps.py` before and after.

## Acceptance

On `11BM_Si640c.xy` and `11BM_LaB6_660a.fxye`, `instrument_calibrate` with
the library's calibrant refines λ, and each row reports its mismatch from the beamline's
stated λ in ppm, with the fit's esd and the asymmetry model beside it and no pass bar
(settled 2026-12-22, handover log). A pin on rietx's own value catches drift. On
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

### 2026-12-24 — the axial tie joins `instrument_calibrate` (ghostshift runner, stack 7, PR #2592)

A calibration on an instrument that declares no slit height now refines the two axial ratios as one
number, on a synchrotron as on a tube. This is the task the entries below left to WP-2012. It came with
the merge of the two branches, and no code was written for it.

*Measured* (win32/x86-64, `[dev]`, 2026-12-24). λ in ppm from the stated value, by the preset:

| scan, 2θ range | H/L held at 0 | S/L = H/L | predicted 2026-12-09 |
|---|---|---|---|
| Si 640c, 2-50° | +18.5 (9.1), Rwp 0.0896 | +30.3 (7.3), Rwp 0.0905 | +30.4 |
| LaB6 660a, 3-60° | −10.0 (1.3), Rwp 0.0808 | −7.1 (1.1), Rwp 0.0810 | −7.1 |
| Si 640c, 5-50°, the guide's fit | +19.0 (1.5), Rwp 0.0710 | +30.6 (1.2), Rwp 0.0722 | none |

- Both answers land where the 2026-12-09 entry said they would. The silicon one moves towards XND's +41.4,
  and the LaB6 one towards the beamline's own value. Neither reference is a certificate.
- Rwp is worse by 0.0002 to 0.0012 with the tie on these two scans. On NIST SRM 660c, a tube, it is better
  by 0.010 (WP-2012). So the tie rests on the ruling of 2026-11-30 and on GSAS-II's practice, and not on Rwp.
- Re-pinned: the two rows of `test_acceptance_calibrate.py`, their claims in the validation matrix, and the
  guide's page. `test_on_a_tube_it_reproduces_the_plan_it_replaces_bit_for_bit` writes the tie into
  the old stage list, so it still checks that a tube's wavelength changes nothing.

*Closed.* The question on looks in the entry below stays open for the maintainer: the GUI's import form
offers no anode for a capillary, and the plan menu keeps both renamed plans under "Lab". WP-2148 decides
when one fixed phase is enough.

### 2026-12-23 (3rd session) — the review's findings fixed: 674b's sizes, the tube's quiet line, sizes on a bank, and the wavelength decision

Three reviews of PR #2581 found that some calibrations were wrong or said the wrong thing, and this session
fixed them. The largest was SRM 674b. The build turned the crystallite sizes on its certificate into peak
widths, 1° wide for rutile, and the same certificate shows its lines are much narrower. Those widths
are gone. A standard with a stated size could not be fitted on a time-of-flight bank at all, and now it
can. A calibration could also refine the wavelength against a cell nobody had stated, if the caller had
only changed the plan's iteration limit. It no longer does. Each result now says when a certificate set a
peak width, and a laboratory calibration no longer reports the tube's fixed wavelength.

*Done.*
- **SRM 674b's sizes are quoted and not applied.** Table 6 puts half the rutile by mass in crystallites
  under 3.6 nm. Table 5 lists separate intensities for rutile 301 at 69.00° and 112 at 69.80°, which
  lines about 1° wide could not give. The text calls the grains equi-axial and not aggregated, and Table 7
  finds a median particle near 1 µm. No measured 674b pattern was compared. The size-distribution formula and its two fields in the data file are deleted.
- **A size carries its unit.** It is written in degrees on a scan and in 1/Å on a time-of-flight bank. In a
  joint fit with a bank it is written in the bank's unit, whichever pattern comes first. Where a joint
  fit declares the size per pattern, each pattern gets it at its own wavelength.
- **A series writes it for every pattern.** Found here: the size was carried from pattern to pattern as a
  fitted value, so a pattern on another wavelength would have kept the first one's degrees.
- **A new wavelength writes the size again**, through `edit(instrument=…)` or `set_values`, unless the
  caller has set or freed it. The record is a private attribute, so a project reopened from disk
  keeps the size as written and no longer follows a new wavelength. The manual says so.
- **A copy made too early warns.** `model_dump` of a standard that has not met an instrument warns that the
  copy loses the size.
- **`STANDARD_WIDTH_HELD`** (info, new) names the phase and the widths its certificate set.
- **The wavelength decision reads what the stages free**, and ignores iteration limits and tolerances. It also
  runs when the preset's own wavelength stage is run by hand. A plan with other `turn_on` lists is the
  caller's own and runs as given.
- **A tube's wavelength is passed over quietly.** Its lines must equal an anode's tabulated lines exactly, so
  an instrument saved before names fixed them counts too. `StageResult.blocked_by_hold` keeps the
  record. A typed wavelength the caller fixed is still reported.
- **A joint fit holds only the undecided wavelengths.** It used to take out one the caller had set to refine,
  and then refuse the fit. The warning lists every undecided one by its pattern's path.
- **`WAVELENGTH_HELD` has new words.** It names the open cell. For a mixture it says to calibrate on the
  standard alone, where the old text would have fixed the sample's cell at a guess.
- **`NIST_SIZE_K` stays 1.** NIST's own Python code, shipped in GSAS-II as
  `NIST_profile/profile_functions_class.py`, broadens by a Lorentzian of half-width λ/(2L cos θ) radians, which
  is a full width of λ/(L cos θ). Its comment says the scale is TOPAS's. The generality review's
  2/π belongs to an integral breadth, and these certificates quote a full width.

*Measured* (win32/x86-64, `[dev]`). On the synthetic LaB6 pattern of the tests, with a free cell, the preset with
a changed iteration limit moved the wavelength by 497 ppm before the fix and by 0 after. The reviewers' probes
were run before and after: every finding reproduced, and none does now.

*What the pages print.* `examples/guides/calibrate.py` and tutorial 04 print the same diagnostics as `origin/main`
again. Two outputs still differ, on the FullProf and GSAS-II switching pages. They list the fixed rows of a model
just read, and that list now names the tube's two wavelengths. That follows from fixing them on the
instrument (R3).

*The blind decision check* of the eight calls below, plus the warning's wording as a ninth.
- Agreed: call 1 (K = 1), call 3 as an interim, call 5 and call 6.
- Changed: call 2 (674b's widths are dropped), call 4 (a tube's line is quiet) and call 9 (the warning's words).
- Call 8 keeps its design and gains the warning on an early copy.
- Declined: a notice for `lab_calibrate` in a saved text document. That reader has no channel for a
  finding, and the fit it leads to says what happened to the wavelength. The release note says the old
  name runs the new plan.

**Settled by Claude, checked blind 2026-12-23**, beyond the calls above.
1. Every phase's cell must be fixed before the preset refines λ. This is an interim that WP-2148 widens, and
   no reading of the ruling. Grounds: the preset never frees a cell, so a sample's open cell sits at its
   typed value and would pull λ. Alternative: one fixed phase is enough, which the physics allows.

**Settled by Claude in this session, not checked blind.**
1. The new finding's name, `STANDARD_WIDTH_HELD`. Grounds: `WAVELENGTH_HELD` and `INSTRUMENT_WIDTH_HELD` use the
   same words. Alternative: `CERTIFICATE_WIDTH_HELD`.
2. In a series each pattern starts from the certificate's size, never the last pattern's. Alternative: carry it, which
   is wrong wherever the wavelength changes.

*Generality.* The review's text, with an answer under each part that was weak or failed. Its paths were in this
worktree, "cert" is the text of the NIST certificates, and it ran nothing.

**WAVELENGTH_HELD (new warning: the calibration left λ where it was)**

**weak.** The case for warning is stronger. The row's physics covers one of the three situations where it fires.

| Question | Author's answer | What I found | Verdict |
|---|---|---|---|
| 1, 2 Decision, kind | "the wavelength is measurable only against a cell somebody states", ambiguity 1 (`_audit.py:4110`) | Reports that λ was held although the preset lists it. For one phase with an unfixed cell, Yue's ruling covers it (2026-12-23, "λ then stays put"). | holds there |
| 3 Against | "Dissent: none found" | Two dissenters. (i) A standard mixed into a sample: phase 0 fixed, phase 1 open. The message says "no fixed cell measures it", which is false (`test_every_phases_cell_is_asked` builds this case). WP-2148's physics says the fixed phase pins λ. (ii) A joint fit on one certified cell, where λ is held by package choice, not by Bragg's law. | weak |
| 4 For | "held 30 ppm wrong … Rwp moved by 0.0007" | Matches the WP table (0.0830 against 0.0823). The residual cannot show the error, so a warning earns its place. "30 ppm wrong" overstates it: the preset itself gives +18.5(9.1), XND +41, against a header with no stated uncertainty. | holds |
| 5, 6 Tier, families | tier 1, "no threshold" | No number is involved, so families do not apply. For a mixture or a joint fit the source is a design choice, not physics. | weak |
| 7 Record | the code itself | In a joint fit `where` omits the pattern and `value` quotes only the first open λ. `WAVELENGTH_CALIBRATION` writes `pattern.<h>.` (`refine.py:14715`). | weak |

Would change it: a true message for the mixture, the joint branch's own reason in the row, and `pattern.<h>.` paths.

*Answer:* All three done: the message names the open cell, the audit row gives the mixture and the joint fit their own reasons, and a joint fit's paths name the pattern.

**WAVELENGTH_HELD.suggestion**

**fails** for a mixture and holds for a standard alone. The case against is stronger.

| Question | Author's answer | What I found | Verdict |
|---|---|---|---|
| 1, 2, 5 | "names the one call that lets the wavelength refine in each case", tier 1, ambiguity 1 | The call is `set_vary('phases.*.cell.*', False)`, which fixes every phase, the unknown sample included. | fails |
| 3 Against | none given | Followed on a standard plus a sample, it fixes the sample's cell at an unmeasured value. λ then refines against both cells and the warning disappears. | fails |
| 4 For | the call works | On a standard alone the text is right, and `from_standard` is the better route. | holds |
| 6, 7 | value 2 (sites) | Two sites exist. Families do not apply. | holds |

Would change it: name only the standard's phase, and say to calibrate on the standard alone.

*Answer:* Done: with several phases the text says to calibrate on the standard alone, and it never names every phase's cell.

**rietx.crystallography.standards.NIST_SIZE_K (= 1.0, turns a certificate's size into a peak width)**

**weak.** It is supported for SRM 640c only, and one stated ground is wrong for 640e.

| Question | Author's answer | What I found | Verdict |
|---|---|---|---|
| 1, 2 | "the source's own convention" | Sets the fixed Lorentzian width of 640d, 640e, 640f, 660a and 660c. Arithmetic, once NIST's convention is known. | holds |
| 3 Against | alternative 0.9 (handover, call 1) | (i) Cert 640e and 640f say "mean volume-weighted domain size". For a Lorentzian that means K = 2/π = 0.64, the conversion this module applies to 674b (`lorentzian_size`). The file reads one phrase two ways. (ii) Cert 640e takes its size from NIST's own Python code, not TOPAS. (iii) Sizes read back use 0.9. | weak |
| 4 For | 640c gives "1.03(8)" | Checked: right, and it rules out 0.64 there. But 640c's width is stored in degrees, so K never acts on it. 660a's certificate also used TOPAS. | partly |
| 5, 6 | tier 2, TOPAS `CS_L` | The TOPAS formula is confirmed (`docs/practice.md:2596`). No independent width is cited for any entry that uses K. On 660c at Cu, K = 0.64, 0.9 or 1 gives 0.0070, 0.0099 or 0.0110° (my arithmetic). A 1000 Å sample is about 0.08° wide, so the choice moves its size by up to about 5 %. | weak |
| 7 | none given | See `with_own_width`. | weak |

Would change it: the definition of size in NIST's code, or a fitted 1/cos θ width in degrees for 640e, 640f or 660c.

*Answer:* Answered by NIST's code: its size is a full width's length, so K = 1 for all five entries. No fitted width of theirs was compared.

**(a) `lorentzian_size` (SRM 674b's size distribution becomes one fixed width)**

**weak.** The formula is right. The case against fixing the result is stronger.

| Question | Author's answer | What I found | Verdict |
|---|---|---|---|
| 1, 2 | "the Lorentzian with the same integral breadth" (handover, call 2) | At Cu Kα it fixes about 0.34° (ZnO), 1.03° (TiO2), 0.06° (Cr2O3) and 0.17° (CeO2) (my arithmetic). Offered as kind 1. | weak |
| 3 Against | "TiO2's is the least certain" | NIST fitted a log-normal profile, not a Lorentzian (Cert 674b). Matching the area does not match the half-width: by my rough estimate TiO2 comes out about half again too wide and Cr2O3 about 20 % too narrow. Widths only add, so the instrument cannot give the excess back. Dissenter: anyone using 674b as NIST states, as an internal standard for weight fractions. They would free the size, since a wrong fixed width biases the standard's scale. | weak |
| 4 For | the ruling "a standard brings its own width" | With no width, the instrument absorbs a nanocrystal's broadening, which is worse. The ruling speaks of the size a certificate states; this one is derived. | partly |
| 5, 6 | Stokes & Wilson 1942, Popa & Balzar 2002, "cited from memory" | The quantiles match Cert Table 6 and the derivation checks. The test sums the same formula, so it verifies the arithmetic only. No 674b pattern was fitted: zero families. | weak |
| 7 | the docstring says to free it "where that misfits" | none found in a result. | weak |

Would change it: one 674b pattern fitted fixed and free, or seeding this width and leaving it open (`vary=None`).

*Answer:* Removed. 674b's certificate contradicts the sizes, so nothing is fixed from them.

**(b) `_cells_not_fixed`, `settle_wavelength`, `settle_joint_wavelengths` (take λ out of the plan)**

**weak.** The single-standard case holds on the ruling. The mixture and the joint fit are the author's extensions.

| Question | Author's answer | What I found | Verdict |
|---|---|---|---|
| 1, 2 | "takes an undecided one out where some cell is not fixed" | Only the registered preset is touched, and a λ the caller set to refine stays. The caller must now fix the cell. | holds |
| 3 Against holding | "one fixed phase is enough, which WP-2148 owns" (call 3) | The ruling says a cell the caller fixed pins λ. The code asks for every cell. | weak |
| 4 For holding | the ruling; "an undecided cell holds λ" | The preset never frees a cell, so an open sample cell sits at its typed value and would pull λ. Holding is defensible there, but the author does not give that reason. | holds |
| 3, 4 Joint fit | "holds every undecided λ" (call 5) | No measurement given. The fence refuses all N free, not N − 1, so holding all is more than it requires. Cost to the caller: one fit per pattern. | weak |
| 5, 7 | reported by three codes | Where λ is fixed, `HOLD_BLOCKED_PLAN` is info level. On a reloaded profile its list is cut before it reaches λ, and the fit ends `converged` with λ 100 ppm wrong (WP, check 2). | weak |

Would change it: Yue's word on the mixture and the joint fit, or WP-2148's single rule for what pins λ.

*Answer:* The mixture is recorded as an interim that WP-2148 widens. A joint fit now holds only the undecided wavelengths.

**(c) `with_own_width` (writes the standard's size into the model)**

**weak.** The action is ruled. Its reach is wider than the ruling, and no result records it.

| Question | Author's answer | What I found | Verdict |
|---|---|---|---|
| 1, 2 | "written where the phase meets an instrument" | It runs whenever a `Refinement` or `JointRefinement` is built, and on `edit`, for any purpose. The ruling says "held fixed during the calibration" and "when the calibration starts". | weak |
| 3 Against | practice "Split" (WP, question 3) | 11-BM and FullProf give every width to the instrument. As an internal standard under `sample_refine`, the standard's size cannot refine. A JSON copy made before the fit keeps size 0 and fixed, silently. `edit(instrument=…)` with a new λ leaves the old width. | weak |
| 4 For | X 0.0023 to 0.0006°, Y 0.0149 to 0.0063° on 640c | Without it, a 1000 Å sample reads 14 % too large (WP-2232). λ does not move. | holds |
| 5, 6 | the ruling | Checked on no sample of known size, which the WP names as what would flip it. | weak |
| 7 | the ruling: "the result records it" | none found: no code or field says a certificate set this width. | fails |

Would change it: a line in the result naming the standard and its widths, and a refusal or notice on the JSON and λ-edit paths.

*Answer:* The result now names the width, an early copy warns, and a new wavelength writes the size again. A sample of known size is still unmeasured.

**Reworded rows: STRAIN_SEED_PPM, INSTRUMENT_WIDTH_HELD.suggestion, PlanSpec:shift_over_esd_tol, LOW_ANGLE_ASYMMETRY_UNCALIBRATED.suggestion**

**holds.** Each changes a plan's name and nothing else; no case against was found.

| Question | Author's answer | What I found | Verdict |
|---|---|---|---|
| 1 to 7 | renames | Tier, value, ambiguity, grounds and approval are unchanged in all four hunks. No old name remains in `_audit.py`. The new preset still sets `shift_over_esd_tol=None`, as that row says. | holds |

Would change it: a value or tier differing from main.

**Agent skill, by Rule 4's test for a new row**

**holds.** One row is new, `WAVELENGTH_HELD`: "Quote a cell refined on this calibration as absolute", under "What it means you must not do". It names a code, so it passes.

| Question | Author's answer | What I found | Verdict |
|---|---|---|---|
| New and changed rows | "rename the existing mentions" (WP, Tasks) | Otherwise renames and generated API lines, with one exception. The `INSTRUMENT_WIDTH_HELD` row also lost "fires on 4 of the 8 `rietx compare` standards". That was a run on rietx's own data, so Rule 3 supports the cut, but the handover does not mention it. | holds |

Would change it: a row stating a rule measured only on rietx's own data.

The skill row the review mentions, `INSTRUMENT_WIDTH_HELD`, lost "fires on 4 of the 8 `rietx compare` standards" in
the 2nd session. Rule 3 cuts a line whose only evidence is a run on rietx's own data.

*Siblings, left alone.*
- A Rietveld fit on a phase without atoms fits a placeholder atom's intensities under every plan. Only
  `instrument_calibrate` refuses it. **Closed 2026-12-24** (branch `cell-only-phase-rows`): `fit`, `run_stage`,
  `evaluate`, `predict`, `suggest`, a joint fit and a series refuse it by name, through one list,
  `schemas.structure.fitted_without_atoms`, which the GUI reads too. A phase at scale 0 with `vary=False` still
  runs, for its tick marks. *Settled by Claude under Rule 1 and a blind check.* The placeholder's |F|², intensity,
  cell mass, R_Bragg, bonds and µR are no longer reported, and no CIF or foreign file writes the atom. Left as they
  were: µ(λ) on a time-of-flight bank, and whether the 3D picture should draw the atom. *The GUI's curves without a
  fit, closed the same day* (branch `gui-preview-cell-only`): in Rietveld mode the preview, a step the window moves to
  and History's comparison drew the carbon's peaks, up to 325 000 counts over data of 19 700 on `fap`. The phase now
  adds nothing to them and keeps its ticks (`refine._draw_without_atoms`), `replay` refuses it as `evaluate` does, and the
  Pattern graph's title line names it. Left: a Pawley or Le Bail phase before its first fit is previewed at the flat
  starting intensities, with atoms or without. The scale slider of a phase with no atoms moves nothing. A
  time-of-flight step redrawn from history still draws the atom, and only a history from before the refusal holds one.
- The size is written at the primary line's wavelength, and the size report reads it at the longest line's. On Cu Kα
  the two differ by 0.25 %.

*Still open.*
- The tie S/L = H/L waits on WP-2012's plan channel.
- WP-2148 decides when one fixed phase is enough.
- For the maintainer, on looks: the GUI's import form offers no anode for a capillary, and the plan menu
  keeps both renamed plans under "Lab".

*Gates.* win32/x86-64, `[dev]`, worktree venv, 0 commits behind `origin/main` `3567b5ee9`. A run over 67 fast files gave 4481 passed, 10 skipped and
35 failed. CI had been cancelled by each new push until then, and its first complete run found five more
failing files. Two causes came from the 2nd session: tests that list a model's fixed rows, or free a tube's wavelength,
did not know that an anode's name now fixes it (`test_floating_origin.py`, `test_qpa_multimodal.py`,
`test_exponential_tail.py`, `test_pawley.py`, `test_viz.py`), and one GUI fixture was stale. The rest came from
this session's own text. All are fixed, and every file that failed passes when run again: 3254 passed with 2
failures then fixed, 352 passed (with the slow `test_acceptance_calibrate.py`), 231 passed. vitest 1296 passed.
Ruff is clean, and Vale reports no error. The fast and full suites did not run here as a whole, so CI on
the last push is the first complete answer.

*Second review.* It read `37b547435` and found four things. Three are dealt with and one is declined.
- **Leave-one-out on a standard could raise.** `fit(leave_one_out=True)` stopped with "the starting structures
  disagree on phases.0.lor_size" for some sets of wavelengths, such as 0.41, 0.6199 and 0.8 Å, and beside a
  time-of-flight bank. The certificate's size was written again on some of the refit's copies, one last digit
  off the others. The copies now drop the certificate's record. The reviewer's probe over 900 refit starts
  went from 135 refused to none. `JointRefinement` is built from copies nowhere else in `src/`.
- **A series dropped a size its hook had freed.** A size freed through `constrain` restarted from the
  certificate at each pattern. It now carries like any other value, also where the fit put it at zero.
- **`JointRefinement.set_values` on a wavelength keeps the old size.** The factor that shares a size between
  patterns is set when the object is built, so any shared size is affected, a certificate's or not. The fix
  would rebuild the table. `docs/docs/reference/data.md` says to build the joint fit again.
- **Declined: `branch()` after a refined wavelength moves the size in its last digits.** The shift is far below
  any test the package makes.

The full slow selection passed at `37b547435` on win32, `[dev]`: 1062 passed, 40 skipped, 19 xfailed,
1 xpassed, 47 minutes. It has not run on the fixes above. A second decision-check agreed with the code name
`STANDARD_WIDTH_HELD`, though it was not fully blind. It also agreed that a series writes the size for each
pattern while the size is the certificate's.

*Next.* After the merge, WP-2117 or WP-2012 brings the tie, and this WP closes.

### 2026-12-23 (2nd session) — built: `instrument_calibrate`, the standards library, and the wavelength

A user can now calibrate a synchrotron, a reactor beam or a laboratory tube with one plan. They name a
NIST standard, and rietx supplies its certified cell and holds it fixed. If they typed the
wavelength as a number, the fit measures it against that cell. On an X-ray tube the wavelength stays at
the emission line. On two 11-BM scans the measured wavelength lands 19 ppm above and 10 ppm below the
one the beamline states. The way the peak asymmetry is modelled moves the silicon answer by
more than that, so one scan gives a wavelength to a few tens of ppm. PR #2581.

*Done.* Every open task, bar the axial-ratio tie.
- Anode constructors fix λ, and `debye_scherrer(radiation="CuKa1")` works.
- `rx.Structure.from_standard("SRM 640c")`, twelve entries in `src/rietx/data/nist_srm.json`,
  listed by `capabilities().standards`.
- `instrument_calibrate` (`strategy/staged.py`) lists λ in its zero stage.
  `strategy/calibration.py` takes it out when the table has a cell the caller did not fix.
- `lab_calibrate` runs it with a `FutureWarning`. `lab_sample_refine` raises, naming `sample_refine`.
- The guide `calibrate.md` has two new sections, a synchrotron and a standard of your own. Its
  laboratory fit numbers and printed diagnostics did not move.
- Two switching pages (GSAS-II, FullProf) print which rows are fixed after a read. That list was
  empty and now names the tube's two wavelengths. It is the one page output that changed.
- The series guide calibrates a synthetic pattern on a typed wavelength, so the new plan refined it and
  moved the guide's lattice parameters by under 0.2 esd. Its starting model now fixes the wavelength,
  since the patterns are made at exactly that one, and every number on the page stays.

*Measured* (win32/x86-64, worktree venv `[dev]`, 2026-12-23). λ in ppm from the stated value.

| scan, 2θ range | fit | λ (esd) | Rwp |
|---|---|---|---|
| Si 640c, 2-50° | preset, P-spline background | +18.5 (9.1) | 0.0896 |
| Si 640c, 5-50° | preset, 12 Chebyshev terms | +19.0 (1.5) | 0.0710 |
| Si 640c, 5-50° | the same by Pawley, no atoms | +19.5 (1.4) | 0.0692 |
| Si 640c, 5-40° / 5-30° | by Pawley | +22.1 (1.4) / +28.7 (2.1) | 0.0607 / 0.0563 |
| Si 640c, 7.7-50° | preset | +10.9 (1.8) | 0.0694 |
| Si 640c, 5-50° | S/L fixed at its start | +58.5 (0.9) | 0.0771 |
| LaB6 660a, 3-60° | preset | −10.0 (1.3) | 0.0808 |

- The range and the asymmetry model move λ by several esd each. XND finds +41.4 on the silicon scan.
- Holding the standard's own size and strain does not move λ. On 640c the instrument's Lorentzian X falls
  from 0.0023 to 0.0006° and Y from 0.0149 to 0.0063°, so a size read against the old profile
  counted most of the silicon's own width as the instrument's.
- On a tube the plan gives the same values, esds and Rwp to the last bit as the old stage list
  written out by hand (`tests/test_instrument_calibrate.py`).

*Not done.* The preset holds H/L where the user set it, at 0 by default. The tie S/L = H/L for an
undeclared slit height waits on WP-2012's plan channel, and its note there says so. On these scans the
tie moves λ by +11.7 and +2.9 ppm (2026-12-09 entry). SRM 660 and 660b are refused, because
their certificates have not been read.

*Conflict in this file.* The previous entry says an undecided cell on a standard alone "still
calibrates λ". The ruling after it says only a fixed cell does, and that λ then stays put. The build
follows the ruling and warns.

**Settled by Claude, checked blind in the 3rd session** (this session could start no subagent).
1. `NIST_SIZE_K = 1.0` turns a certificate's size into a width. Grounds: the 640 and 660 certificates read
   size from the FWHM term in 1/cos θ, and 640c's two printed numbers give K = 1.03(8). Alternative:
   the package's 0.9, a width 10 % narrower.
2. 674b's four powders get a width from the certificate's size distribution (10, 50 and 90 % by mass),
   as the Lorentzian with the same integral breadth. Alternative: no width. TiO2's is the least
   certain, and `own_width=False` drops it. The two papers behind the formula were cited from memory;
   the formula was checked numerically. **Reversed in the 3rd session: no width.**
3. An undecided cell holds λ and warns, as `WAVELENGTH_HELD`. Grounds: the 2026-12-23 ruling.
   Every phase's cell must be fixed. Alternative: one fixed phase is enough, which WP-2148 owns.
4. A λ the user fixed is reported by the existing `HOLD_BLOCKED_PLAN`, since that code already says
   a plan met a fixed value. Alternative: a second new code. **Changed in the 3rd session: a tube's
   line is quiet.**
5. A joint fit holds every undecided λ under this preset and warns. Alternative: refine all but one, a plan
   the user can still write.
6. A Rietveld calibration on a phase without atoms is refused, naming Pawley. Grounds: such a phase
   carries one placeholder atom, so its intensities mean nothing.
7. A saved text document naming either old plan opens without a word. Grounds: nobody is writing the
   name now. Alternative: warn there too.
8. The size a standard brings lives in a private attribute until a fit begins, so no stored
   format changes. A standard written to JSON before any fit loses it, and since the 3rd session warns.

**For the maintainer, on looks.** The GUI's import form does not offer an anode for a capillary. The
plan menu keeps both renamed plans under "Lab", though they now serve every wavelength.
Both work as they are. A new group name or form field waits for a look.

*Review.* No `/code-review` agent ran, since this session could start none. The author's own read found one
defect: a joint calibration asked only the first pattern's wavelength. It now asks every one.

*Gates.* win32/x86-64, `[dev]`, on the tree merged with `origin/main` `3567b5ee9`: 3523 passed, 1 skipped over 38 test files (the touched ones, the manual, the examples, the tutorials, the audit table, the API surface). After it only the guide's snippet and this text changed, and its test passes. The two new slow rows pass. vitest 1296 passed. Ruff is clean. Vale reports no error. The fast and full suites did not run.

*Next.* The lead's blind check of the eight calls, the generality review of the `_audit.py` rows, the
blind read of the reader diff, and the slow tests named in the PR. After the merge, WP-2117 or WP-2012
brings the tie, and this WP closes.

### 2026-12-23 — R3's two checks and the certificates; R3 and R4 in one brief

Still nothing built. Fixing a tube's wavelength where the instrument is created works on `main`,
and it needs no new stored field. NIST's certificates corrected two things in the 2026-12-09
table: its silicon standards are certified for line shape as well as position, and the alumina
cell copied from GSAS-II is 55 ppm short. Yue answered the three questions below the same day (§ Rulings). PR #2564,
docs only. It contains PR #2521's commits until that merges.

**Measured** (`main` at `9b436537f`, which has PR #2464; win32/x86-64, worktree venv; the
acceptance files' models, dispersion off, the cell held at `vary=False`). The hand plan is
`lab_calibrate` with λ added to its zero stage. λ is in ppm from the declared value, with its
esd. Scripts and per-fit JSON are scratch, `~/.cache/ghostshift/rietx/wp-2358/`.

*Check 1, can a hand plan still free an anode's λ when the constructor fixes it?* Only after one
call. The pattern is NIST's SRM 660c on Cu Kα (`nist_srm660c_100a.cif`), its block's cell held.

| λ's setting | λ (ppm) | Rwp | what the fit says |
|---|---|---|---|
| undecided, as today | +11.8(3.3) | 0.0860 | `WAVELENGTH_CALIBRATION` |
| fixed, as proposed | 0, held | 0.0868 | `HOLD_BLOCKED_PLAN` (info), naming λ |
| fixed, then `set_vary(λ, None)` or `True` | +11.8(3.3), identical | 0.0860 | `WAVELENGTH_CALIBRATION` |

The fixed row reproduces the plan without λ exactly. So wrongly freeing λ costs 12 ppm on this lab
pattern, and the fit reports it.

*Check 2, can a loaded profile be recalibrated?* Yes, after one call. Each fresh calibration was
saved, loaded, and its λ set 100 ppm wrong.

| 11-BM scan | fresh | loaded, run as it is | loaded, after `set_vary("instrument.*", None)` |
|---|---|---|---|
| LaB6 660a | −9.99(1.30), Rwp 0.081 | +100 held, Rwp 0.404 | −9.99(1.30), Rwp 0.081 |
| Si 640c | +18.68(5.81), Rwp 0.081 | +100 held, Rwp 0.265 | +18.68(5.81), Rwp 0.081 |

- Without the call the fit ends `converged`. Its one message is at info level, and the message's
  list is cut off before it reaches λ.
- Freeing λ alone also finds the value, with the esd 3.6 to 4.4 times too small, because zero and
  the widths stay fixed.
- The same call on a saved Cu Kα profile frees Cu Kα1 too (+11.8(3.3) ppm again). The setting
  cannot tell a physical constant from a saved calibration once it is cleared.

*How much already leans on freeing an anode's λ.* With the two anode constructors patched to fix
λ, 3 of 3762 tests fail in the 53 files that touch a wavelength,
a joint fit or the refine setting. All three free Cu Kα's λ on purpose, to check a printed line or
a derivative, and all three pass unpatched. No example, guide or shipped plan does it.

*The rule read off the lines exists already.* `gui/imports.py` `_by_wavelength` matches a typed λ
to an anode's Kα1, Kα2 or weighted mean within 500 ppm. It reads 1.5406, 1.5418, 0.7093, 0.7107
and 0.5594 Å as tubes, and every 11-BM and neutron λ in `tests/data` as none. The 2026-12-09
objection to that rule, a Kα average typed as one line, is therefore already met.

**The certificates**, read 2026-12-23 from `tsapps.nist.gov/srmext/certificates/<n>.pdf`
(superseded editions under `certificates/archives/`). All are at 22.5 °C and k = 2, except 640c
and 660a, whose 95 % intervals leave out systematic error. The length scale is Cu Kα throughout
(λ = 1.5405929 Å where a certificate prints it, which is rietx's value). This table replaces the
2026-12-09 one.

| entry, issue date | certified cell (Å) | uncertainty | NIST's stated use | its own broadening (information values) |
|---|---|---|---|---|
| 640c, 2000-09-13 | 5.4311946(92) | 2 ppm | line position and shape | 1.4 µm; strain 0.0086(6)° tan θ |
| 640d, 2010-05-26 | 5.43123(8) | 15 ppm | line position and shape | 0.6 µm; no strain |
| 640e, 2015-10-29 | 5.431179(80) | 15 ppm | line position and shape | 0.4 µm; no strain |
| 640f, 2019-02-26 | 5.431144(80) | 15 ppm | line position and shape | 0.4 µm; no strain |
| 640g, 2024-02-27, on sale | 5.431109(80) | 15 ppm | line position and profile breadth | not read |
| 660a, 2000-09-13 | 4.1569162(97) | 2 ppm | line position and shape | 2.0 µm; no strain |
| 660c, 2015-10-29 (read 2026-12-09) | 4.156826(80) | 19 ppm | line position and shape | 0.8 µm; no strain |
| 674b, 2017-11-15, CeO2 | 5.41153(30) | 55 ppm | internal standard for quantitative analysis | median crystallite 32 nm by mass |
| 674b, ZnO | a 3.24987(30), c 5.20674(30) | 92, 58 ppm | same | 16 nm |
| 674b, TiO2 | a 4.59395(30), c 2.95891(30) | 65, 101 ppm | same | 4 nm; strain 1.7 × 10⁻⁴ |
| 674b, Cr2O3 | a 4.95859(30), c 13.59651(30) | 61, 22 ppm | same | 122 nm; strain 1.0 × 10⁻⁴ |
| 676a, 2015-11-04 | a 4.759355(80), c 12.99231(15) | 17, 12 ppm | internal standard for quantitative analysis | not given |

- Parentheses hold the certificate's own interval, not an esd.
- *Not checked:* 660 (a scanned image this machine could not render) and 660b (NIST's page is
  missing). Their 2026-12-09 cells stay GSAS-II's.
- The cells of 674b and 676a are certified, since 2017 and 2012. GSAS-II's table is 55 ppm low
  on 676a's a, 41 ppm low on its c and 22 ppm high on CeO2.
- 674b is four powders sold as one set, so its name alone picks no cell.

**The cell that may calibrate a wavelength (PR #1575).** R3's options agree with the rule the
lead recommends there. Both read one setting: `False` means somebody decided, and `None` means
nobody did. A standard's cell pins λ beside a free cell only when it is `False`, and R3 option 1
holds an anode's λ by the same value. So whatever hands over a certified cell must write
`vary=False` on its lengths and never leave them undecided. `Refinement.hold` writes the same
value on `main`. In a calibration on the standard alone no other cell is free, so an undecided
cell typed by the user still calibrates λ, and the record should name that cell and its value.

**Settled by Claude, blind-checked 2026-12-23.** A fresh reader given the evidence without these
picks chose the same option in all five, each time as a clear call. It added three details. An
entry's docs quote NIST's stated use, and say that 674b and 676a are fine powders whose own width
would enter the instrument. An entry stores its certificate's issue date and temperature. SRM 660
and 660b stay out of the library until their certificates are read, and the error says so.
1. No field on `Source` says where λ came from, and `resolve_plan` does not take the instrument.
   Settled by Claude under DESIGN-RULES Rule 5 (*Convention*): the refine setting already stores
   the fact and travels with the model. Alternative: the 2026-12-09 field, a stored-format change.
2. No entry carries a use class, and the preset does not switch on one. Settled by Claude under
   the certificates: NIST gives the 640 and 660 series one stated use, so the "position only"
   class was a wrong recollection. Alternative: a class of our own.
3. Every library cell comes from its certificate, with its uncertainty, never from another
   program's table. Settled by Claude under Rule 2 (the reference is the measurement).
4. `"SRM 674b"` alone is refused, listing its four powders. An entry names one, as
   `"SRM 674b CeO2"`. Settled by Claude under Rule 1 (an input that leaves a choice open).
5. A user's own calibrant is an ordinary `Structure` with its cell fixed, so it needs no second
   name. Settled by Claude under Rule 5 (*Convention*): since PR #2464 a `Structure` carries its
   fixed cell into any plan. Alternative: a `Calibrant` class.

**The brief: R3 and R4**

Three questions. The first decides how the preset behaves. The second is two names. The third
decides what a calibration does with the standard's own peak width.

**Source.** This work package's open rulings R3 and R4, written by your Claude session on
2026-12-09 and reserved for you there. The numbers are from today.

**Question 1. When an instrument is created from a tube's name, should its wavelength be fixed?**

*Decision.* Whether `Instrument.bragg_brentano(radiation="CuKa")` marks its wavelength as fixed.
It comes to you because it changes a default for every user, and because your limit for this work
was that no other plan changes behaviour.

*Why it matters.* The one calibration preset must refine λ at a synchrotron and leave it alone on
a lab tube. A tube's λ is a property of the copper atom. A synchrotron's is set by a crystal
angle, and nobody knows it exactly until a standard is measured. On our 11-BM silicon scan,
leaving λ alone puts an error of about 19 ppm into every cell refined later (12 to 59 ppm,
depending on how the low-angle peak asymmetry is modelled). Freeing it on NIST's own copper-tube
scan moved it 12 ppm, though the tube's line had not moved. Importance: moderate.

*Aim.* Your aim for this work: a correct calibration in few calls, with the radiation stated once.

*Options.*
1. **The tube's name fixes λ; a typed wavelength stays undecided.** The preset lists λ, and the
   fixed setting stops it on a tube. For the user, `bragg_brentano(radiation="CuKa")` holds λ and
   `debye_scherrer(wavelength=0.4124)` refines it. A person's own plan that frees λ on a tube
   would be stopped too, with a message, until they call `set_vary` on λ. After that the answer
   is identical (measured). `debye_scherrer` would also accept a tube's name, as the other two
   X-ray constructors do. Without that, a lab capillary user who types 1.5406 gets λ refined, and
   the fit says so. No stored change. Easy to undo.
2. **The preset decides from the number.** A wavelength within 0.05 % of a tube's line counts as
   a tube. This catches the typed 1.5406 and leaves every hand plan alone. It costs a tolerance
   and a condition stored inside the plan. It holds λ, wrongly, at a beamline tuned to a tube's
   wavelength. How often that happens was not measured.
3. **Do nothing.** The preset never refines λ, and a synchrotron user writes a plan by hand.

*Practice.* GSAS-II gives a Kα doublet no wavelength flag at all, and gives a single wavelength a
flag that starts off (its source, read 2026-12-09). FullProf and TOPAS leave λ to the user (their
manuals). None refines λ unasked. rietx already locks the second line of a doublet as a physical
constant, and already fixes a whole calibration when it is loaded, by your ruling of 2026-12-06.

*Recommendation.* Option 1, a lean. The crux is whether the package may fix something the user
did not. The user did state it, by naming the tube, so the wavelength is known. Option 2 loses
because it guesses from a number what the user has already said. If you want hand plans on lab
tubes untouched, option 2 is the pick.

**Question 2. What are the two names?**

*Decision.* The call that hands you a standard, and whether the matching plan for samples is
renamed. Names on the main user surface are yours.

*Why it matters.* An agent types these on every calibration, and a name it cannot guess costs a
search. Importance: minor. A rename stays cheap while the users are few.

*Options for the call.* Each returns an ordinary structure with its certified cell fixed. An
unknown name is refused with the list of known ones.
- `rx.Structure.calibrant("SRM 640c")`, beside `Structure.from_cif`.
- `rx.Structure.standard("SRM 640c")`. The IUCr powder dictionary says "standard" and never
  "calibrant" (searched). It can be misread as "the usual structure".
- `rx.Calibrant.named("SRM 640c")`, the 2026-12-09 pick. Its reasons were a use class and a held
  cell, and today's findings remove both.

*Options for the sample plan.* Keep `lab_sample_refine`, or rename it `sample_refine`.

*Practice.* pyFAI and GSAS-II both say "calibrant". No program checked has a sample plan of this
kind.

*Recommendation.* `rx.Structure.calibrant`, a lean: it is your own word, it follows
`Structure.from_cif`, and it adds no class. The IUCr's word loses only on the misreading. Whether
agents misread it was not tested; a small blind test could flip this. Rename to `sample_refine`,
a lean: you dropped "lab" from the calibration plan's name because it reads as LaB6 and is wrong
at a synchrotron, and both hold here. The cost is about 30 files that mention it.

**Question 3. Should the standard bring its own peak width?**

*Decision.* Whether a library entry carries the crystallite size and strain NIST states for it,
held fixed during calibration. It comes to you because it sets what the new preset does by
default, and practice is split.

*Why it matters.* No standard is perfectly sharp. NIST puts LaB6 660c at about 0.8 µm. Calibrate
on it today and the instrument absorbs that width, so a sample whose size is 1000 Å reads about
14 % too large (measured 2026-12-09, WP-2232). The effect grows with resolution. At 0.41 Å the
0.4 µm of silicon 640e or 640f broadens a peak by about 0.005°, twice the whole Lorentzian width
we fitted at 11-BM. The fit cannot warn you, because it is equally good either way. Importance:
moderate for sizes and strains, and none for cells.

*Aim.* A saved calibration that describes the instrument alone, for people who measure size and
strain.

*Options.*
1. **The entry carries NIST's stated size and strain, fixed.** The instrument gets only the rest.
   The user sees both numbers on the structure and can set them to zero. NIST calls them
   information values, so they are approximate.
2. **The instrument takes everything**, as `lab_calibrate` does today. Do nothing.

*Practice.* Split. When NIST calibrates its own diffractometer on LaB6 660c it fits the powder's
size as a separate term and keeps it out of the instrument (SRM 640e certificate, p. 2). 11-BM's
files and FullProf's manual give every width to the instrument. TOPAS was not checked.

*Recommendation.* Option 1, a lean. The crux is whether an approximate stated size beats assuming
none. Assuming none is the one value NIST's measurement rules out. A user's own calibrant states
no size, so it behaves as today. What would flip it: a sample of known size reading worse with
NIST's numbers than without.

**What the blind check changed in the three questions.** It sends all three to Yue too.
- *Question 1.* The same pick. A tube's wavelength typed as a number (1.5406 for a lab capillary)
  stays undecided and is refined, so the preset's help says so and shows the refined value.
- *Question 2.* `rx.Structure.from_standard("SRM 640c")`, a form this entry did not list. "Standard"
  is the IUCr dictionaries' word, and "calibrant" appears in none of them, which DESIGN-RULES Rule 5
  (*Conflicts*) decides on. It follows `Structure.from_cif`, and it cannot be misread as a structure
  in its standard setting. The lead takes this pick over `calibrant`. `sample_refine` stands: its
  sibling `series_sample_refine`, which Yue named on 2026-12-05, has no "lab" either.
- *Question 3.* The same pick, with a condition on the build. The size coefficient is stored in
  degrees and goes as K·λ/L, so `from_standard` alone cannot fill it. The width is set when the
  calibration starts, where the wavelength is known. If that proves heavy, the entry states the size
  and the caller sets it.

**Yue's answer, 2026-12-23: "Go with your leans".** It covers question 1 (option 1), question 2
(`from_standard` and `sample_refine`) and question 3 (option 1), and the rule on PR #1575, whose
answer was posted there the same day. § Rulings holds each.

**Next.** (1) The build, in the Tasks' order, starting with the constructors. (2) Its axial-ratio
part waits on WP-2012's tie.
It also tells a user who calibrates from a loaded profile to clear its settings first, since
check 2 shows such a run changing nothing and ending `converged`.

### 2026-12-22 — the LaB6 gate settled; R3 and R4 wait for PR #2464

Nothing is built yet. The check on LaB6 will report how far the calibrated wavelength lands
from the beamline's, without a pass mark. The two questions for Yue are held, because the work
on refine flags may answer one of them more simply (docs only, PR #2521).

- **The LaB6 gate. Settled by Claude under DESIGN-RULES Rule 2** (a validation result reports
  the mismatch, "never only a pass"), with a blind `decision-check` whose pick this is. The row
  reports −7.1(1.1) ppm with its asymmetry model, a pin on rietx's own value catches drift, and
  the no-axial-term fit is asserted against its written prediction (+16 ppm). Passed over: a
  10 ppm tolerance, proposed after the −7.1 was seen, and the first "envelope of its
  references", which has one outside reference. Not checked: whether the `.prm`'s λ was
  calibrated under the same asymmetry model.
- **R3 (how λ is known to be a constant) waits. Settled by Claude with the same blind check.**
  Its options predate `vary`'s three values (WP-2341). The checker added one: the anode
  constructor writes λ as fixed, a typed wavelength stays undecided, and the preset lists λ.
  That needs no new field, tolerance or seam. To check first: a hand plan can still free an
  anode's λ, and a loaded profile, which arrives fixed, can be recalibrated.
- **R4 (the calibrant names) goes with R3.** The checker's added option:
  `rx.Structure.calibrant("SRM 640c")`, no `Calibrant` class, and a user's own calibrant as a
  `Structure` with its cell fixed. The table's certified uses for SRM 674b and 676a are recall,
  so fetch both certificates before the brief.

**Next.** PR #2464 merges; then R3's two checks and the two certificates; then R3 and R4 in
one brief.

### 2026-12-09 (2nd session) — the survey and the three design measurements; R3 and R4 brought

We now know what a synchrotron calibration on these two 11-BM scans can and cannot
pin down. Refining λ beside the certified cell works on both, with λ determined to
1-6 ppm. Which value it lands on depends more on the low-angle asymmetry model than on
anything else: the choices in practice move λ by 26 ppm on LaB6 and 40 ppm on Si. The
capillary offsets cannot be freed beside λ, since λ's esd grows 10 to 80 times and the
diagnostics fire. Silicon SRM 640c carries about six times the tan θ Lorentzian width of
LaB6 660a on the same beamline, so a line-position standard would hand its own strain to
the instrument under today's convention. Nothing of the preset is built yet: its λ
decision, its names and its library wait on R3 and R4, briefed below. PR #2146.

**Done.**
- Practice survey: `docs/practice.md` § Calibrating λ, zero and the resolution on a
  synchrotron standard (GSAS-II 5.8.4 source, TOPAS 9 reference, FullProf and RIETAN-FP
  manuals, the 11-BM pages, a rietx row). The papers by Wang 2008, Lee 2008, Thompson 2009
  (Diamond I11) and Wallwork 2007 are not in the corpus. The ESRF and I11 procedures are
  therefore "not found". Its findings that bear on R3: no program decides from the
  radiation whether λ refines; GSAS-II gives a Kα doublet no λ flag at all and a single λ a
  flag that is off on load (`GSASIIpwdGUI.py:2980-3009`); 11-BM calibrates λ and zero
  itself on a Si + Al2O3 mix and serves the profile from LaB6 660a.
- Design points 1-3, measured on both families (below). Tasks 3 and 4 ticked.

**Measured** (worktree venv `[dev]`, darwin/arm64, CPython 3.12.10, compiled tier on; the
scripts and per-fit JSON are scratch, `~/.cache/ghostshift/rietx/wp-2358/`). Each fit is
`lab_calibrate`'s stages with λ added to its zero stage, unless the row says otherwise.
Models: the acceptance files' own `_structure()` and `_instrument()`, dispersion off,
Si 2-50° with a P-spline background, LaB6 2-60° with Chebyshev 8 and the cell set to the
SRM 660a certificate 4.1569162 Å. λ is in ppm against the scan's own λ (the Si header
0.412359 Å, the LaB6 `.prm` 0.4131280 Å), with its esd. Obs/calc/diff PNGs:
`tests/output/wp2358/`.

| fit | Si λ (ppm) | Si Rwp | LaB6 λ (ppm) | LaB6 Rwp |
|---|---|---|---|---|
| `lab_calibrate`, λ held | held | 0.0830 | held | 0.0820 |
| + λ, S/L free, H/L at 0 | +18.7(5.8) | 0.0814 | −10.0(1.3) | 0.0812 |
| + λ, S/L = H/L tied | +30.4(4.7) | 0.0823 | −7.1(1.1) | 0.0814 |
| + λ, no axial term | +58.5(3.2) | 0.0866 | +16.0(0.8) | 0.0881 |
| ≥ 8° only, S/L free | +11.8(2.2) | 0.0714 | −4.6(1.4) | 0.0774 |
| ≥ 8° only, tied | +21.7(1.7) | 0.0716 | −7.2(1.3) | 0.0772 |
| ≥ 8° only, no axial term | +41.0(0.9) | 0.0724 | +9.3(0.7) | 0.0786 |
| + λ + along-beam offset | −197(101) | 0.0807 | +69(12) | 0.0806 |
| + λ + both offsets | −652(454) | 0.0806 | +66(60) | 0.0806 |

The references: on Si, the header (0) and XND 1.42 with its A_T2 asymmetry (+41.4(0.9)).
On LaB6, the `.prm` (0) and the filing's prediction of +16 from the cell arithmetic. The
prediction holds exactly, but only for the fit with no axial term (+16.0). With FCJ the
LaB6 λ lands 7 to 10 ppm below the `.prm`. So the Acceptance line "λ inside the envelope of
its references" holds on Si for either FCJ form and fails on LaB6 for both.

- *Design point 1, the capillary offsets.* With the along-beam offset free, ρ(λ, offset) is
  +0.998 (Si) and +0.995 (LaB6), and `HIGH_CORRELATION` fires. With both, ρ(zero,
  across-beam offset) is −0.9998 and `FLAT_DIRECTION` fires. λ's esd grows from 5.8 to 101
  ppm on Si and from 1.3 to 12 ppm on LaB6. ρ(λ, zero) without offsets is −0.92 to −0.95.
  The radius declared was 1000 mm; ρ and λ do not depend on it.
- *Design point 2, the axial ratios.* Tying S/L = H/L instead of holding H/L at 0 moves λ by
  +11.7 ppm on Si and +2.9 ppm on LaB6. Dropping the axial term moves it +40 and +26 ppm
  further. ρ(zero, S/L) is +0.91 to +0.95 in every fit. GSAS-II's single SH/L is the tie:
  `pypowder.for:146` passes SH/L/2 as both S/L and H/L. `lab_calibrate`'s docstring says
  H/L held at 0 is "close to GSAS-II's single SH/L"; the source says otherwise.
- *Design point 3, the standard's own broadening.* Giving the Lorentzian to the standard
  (Si `lor_size`, `lor_strain`; instrument X, Y at 0) reproduces the instrument-owned fit to
  the last printed digit, on both families. The data cannot say who owns it. The widths:
  Si X 0.00234(16)°, Y 0.0147(12)°; LaB6 X 0.00249(4)°, Y 0.00225(26)°. Si's tan θ term is
  6.5 times LaB6's. NIST's information value for SRM 640c's own strain is 0.0086(6)° tan θ,
  so most of the difference is the standard. Handed to the instrument, about 0.012° tan θ
  (a microstrain near 5 × 10⁻⁵) would be subtracted from every sample fitted later.
- *The likeliest misuse, the cell free with λ held.* It is the exact mirror of the λ fit:
  a −18.7(5.8) ppm against the Si certificate, +10.0(1.3) on LaB6, zero unchanged.
  ρ(a, zero) is +0.95 and +0.94, below the 0.98 guard. The fit is well determined.
- Fit times on a machine shared with three other runners: 9 to 140 s per fit.

**Gotchas.**
- `RESOLUTION_UNCONSTRAINED` fires on every Si fit that gives the Lorentzian to the
  instrument and stays silent when the same fit gives it to the standard, with identical
  U, V, W. The code reads which owner holds the width. Not chased here.
- `test_acceptance_si640c.py`'s plan (tied, Si's own Lorentzian, no instrument X, Y)
  lands +30.4 ppm. The tied row above reproduces it, so the instrument-or-standard choice
  does not move λ.

**Settled by Claude.** A blind `decision-check` agent, given the evidence without the
pick, chose the same for 1, 2 and 4 and called each a clear call. It was not shown the
ruling on #1910 and sent the axial question to the maintainer; item 3 rests on that
ruling.
1. The preset never frees the capillary offsets beside λ. Grounds: the measurement above,
   and practice (McCusker et al. 1999 § 5: an analyser removes displacement error; 11-BM
   merges with zero at exactly 0°; GSAS-II's flags are off on load). Alternative: free the
   along-beam offset when a radius is declared.
2. A hand plan that frees the standard's cell with λ held gets no refusal and no warning.
   Grounds: the measurement (well determined, and the mirror of the λ fit), and practice
   (refining a standard's cell against a known λ is how a calibration is checked). The
   blind check added a third ground: the same fit is `lab_sample_refine`'s cell stage, so
   a refusal or a warning would fire on every sample refinement. Alternative: warn that λ
   was left uncalibrated.
3. The preset ties S/L = H/L where no slit height is declared, and holds a declared one.
   Grounds: the maintainer's 2026-11-30 ruling on #1910 (WP-2012's Priority line), which
   covers an analyser instrument because it declares no height. Building the tie in a plan
   is WP-2012's open task; this preset waits on it. Alternative: hold H/L at 0 as
   `lab_calibrate` does today.
4. Nothing of the preset, the library, the deprecation or the renames was built. A preset
   without the λ decision would repeat the defect this WP exists for, under a name that
   promises every instrument. Alternative: ship a λ-less `instrument_calibrate` now.

**R3. How the preset knows λ is a constant, and where it reads that.**

**The decision.** How `instrument_calibrate` tells a λ that is a physical constant (an
anode's emission line) from one a monochromator sets, and at which point in a fit it reads
the answer. Sent to you because the WP reserves it, and because one option is a
stored-format change.

**Why it matters.** The preset must refine λ on a synchrotron and hold it on a lab tube.
Held on a synchrotron, λ's calibration error passes unchanged into every cell refined
later against the saved profile. On the Si scan that error is 19 to 58 ppm depending on
the asymmetry model (above), and this header already carries the beamline's own
calibration. Freed on a lab tube, λ absorbs the goniometer's position errors and the saved
profile carries a wrong constant. Today `Source` records the lines and nothing about where
they came from, so a plan cannot tell the two apart. Importance: moderate (a silent cell
error of tens of ppm, on every sample calibrated this way).

**Aim.** Your 2026-12-09 aim for this WP: one preset that calibrates correctly in few
calls, with the radiation read from the instrument and stated once.

**Options for the fact.**
- *(a) A field on `Source`* naming where λ came from, written by each constructor and
  reader. `Instrument.bragg_brentano(radiation="CuKa")` writes "anode",
  `Instrument.debye_scherrer(wavelength=…)` writes "monochromator", a hand-built `Source`
  without it is refused by name. Cost: a stored-format change (project files, saved
  instrument profiles and history nodes carry `Source`). Old files read; an older rietx
  refuses a new file. The readers cannot fill it from the file: 11-BM's `.prm` says
  `HTYPE PXCR`, the same as a lab file, so a reader would need option (b)'s rule anyway.
  Undoable with a migration.
- *(b) Read it off the lines.* Two lines (a Kα doublet) mean an anode, as GSAS-II has it. One
  line within about 100 ppm of a tabulated anode line (Cr to Ag Kα1) means an anode. Any
  other single line means a monochromator. Neutron CW sources say so by their kind already.
  No stored change. Measured: it classifies every instrument file in `tests/data` the
  readers open (four 11-BM files, each 26 % from the nearest anode line; two neutron).
  Its failure is a hand-typed λ. Rounded values pass (1.5406 Å is 4.6 ppm from Cu Kα1,
  0.7093 Å is −24 ppm). A Kα *average* typed as one line (1.5418 Å, +784 ppm; 0.7107 Å,
  +1950 ppm) reads as a monochromator and λ would be freed. That instrument is already
  mis-modelled, since one line stands for a doublet. A synchrotron tuned onto an anode line
  would read as an anode; how often that happens is not measured.
- *(c) Both*: the field, filled by (b)'s rule where a reader or a user does not state it.
  (a)'s cost plus (b)'s failure cases for every file.
- *(d) Do nothing*: hold λ always and add a code saying it was held. The silent case
  becomes loud, but a synchrotron user still writes their own plan.

Dropped: a radiation argument on the preset (your R2 rules it out).

**Options for the seam.** A plan is a static list today, and `resolve_plan(plan, mode)`
turns a preset name into it at twelve call sites without seeing the instrument (`refine`
twice, `sequential`, `joint` twice, `project`, `report`, the GUI's session three times and
text document once, indexing's extinction screen).
- *(i)* `resolve_plan` takes the instrument and every caller passes it. A plan built by
  calling `RefinementPlan.instrument_calibrate()` directly would need the instrument as an
  argument too. No stored change; twelve edits.
- *(ii)* The preset always lists λ in its position stage, and a plan-level flag (a new
  field on `RefinementPlan` and its stored mirror `PlanSpec`) tells the stage runner to drop
  λ where the fact says it is a constant, and to record that. No caller changes; the GUI
  preview shows the λ stage with its condition. A stored-format addition to plans.
- *(iii)* Lock λ in the parameter table for every anode source. Rejected by your "changes
  nothing else" limit: it would stop any hand plan that frees λ on a lab source today.

**Practice.** No program decides from the radiation whether λ refines (survey above,
checked in GSAS-II's source and the TOPAS, FullProf and RIETAN-FP manuals). GSAS-II comes
closest: a Kα doublet structurally has no λ flag, and a single λ has a flag that starts off.
Option (b)'s doublet rule is GSAS-II's practice. Its single-line rule and any automatic
freeing go beyond practice, as your R2 ruling asks.

**Recommendation.** (b) with seam (ii). A lean. The crux is whether a stored field earns
its cost when no file format the readers open can fill it: (a) still needs (b)'s rule at
every reader, so (b) alone is one rule applied in one place, and the fit records which way
it went (`WAVELENGTH_CALIBRATION` when freed, a new code when held, naming the rule's
reason). Between the seams, (ii) changes no caller and keeps the decision where the
instrument is known. (i) loses on twelve edits and on the classmethod needing an argument.
What would flip it: evidence that users often type a Kα average as one line, or that a
beamline runs at an anode energy. Either favours (a), where the user states it.

**R4. The calibrant names, and each entry's fields.**

**The decision.** The names of the calibrant library's call, of a user's own calibrant, and
whether `lab_sample_refine` is renamed. Sent to you because these are names on the main
user surface and the field has no standard term.

**Why it matters.** Today a user builds the standard by hand and holds its cell
(`examples/guides/calibrate.py`). The library makes that one call, and its entries carry
the certificate. A name an agent cannot guess costs it a search on every calibration. A
rename later is cheap, since rietx's users are few and in direct contact. Importance: minor
for the names. The entry's use class is moderate, because it decides design point 3.

**Aim.** A thin interface for agents: a calibration in few calls, few skill tokens.

**Options for the call** (each shown as the call a user writes):
- `rx.calibrant("SRM 640c")` returns the standard as a `Structure` with its cell held;
  `rx.calibrants()` lists the entries. pyFAI's shape (`get_calibrant`, a factory of names).
- `rx.Structure.calibrant("SRM 640c")`, beside `Structure.from_cif`. Keeps the top level
  small.
- `rx.Calibrant.named("SRM 640c")` returning an entry object (`.structure()`,
  `.certificate`, `.uses`), with `rx.Calibrant(cell=…, space_group=…, atoms=None)` as a
  user's own. pyFAI's `Calibrant` class and GSAS-II's `UserCalibrants.py` hold both kinds in
  one shape.

**The user's own calibrant.** Your working name is "custom calibrant". The third option
gives it the same type as a library entry. The first two would need a second call, for
example `rx.calibrant(cell=…, space_group=…)` with keywords instead of a name.

**Entry keys.** The certificate's own spelling, "SRM 640c", with no aliases (Rule 5).
GSAS-II writes `'Si    SRM640c'`, pyFAI `Si_SRM640e`.

**`lab_sample_refine`.** Keep it, or rename it to pair with `instrument_calibrate`
(for example `sample_refine`). No program checked has a preset of this kind.

**Each entry's fields**, with the values read from GSAS-II 5.8.4's `ImageCalibrants.py`
(the certificates themselves checked only for 640c, 660a and 660c):

| entry | material, group | a (Å) | expanded uncertainty | certified for |
|---|---|---|---|---|
| SRM 640c | Si, Fd-3m | 5.4311946 | 0.0000092 (checked) | line position (recall) |
| SRM 640d / 640e / 640f | Si, Fd-3m | 5.43123 / 5.431179 / 5.431144 | not checked | line position (recall) |
| SRM 660 / 660a / 660b / 660c | LaB6, Pm-3m | 4.15695 / 4.1569162 / 4.15689 / 4.156826 | 660a 0.0000097, 660c 0.000008 (checked) | line position and line shape (660c checked) |
| SRM 674b | CeO2, Fm-3m | 5.411651 | not checked | quantitative analysis (recall) |
| SRM 676a | Al2O3, R-3c | a 4.759091, c 12.991779 | not checked | quantitative analysis (recall) |

Every NIST value is certified at 22.5 °C (checked for 660c, recalled for the rest). Fields:
name, material, space group, cell, its uncertainty, temperature, certificate reference,
certified uses, and atoms for a Rietveld fit. The certificates are public NIST PDFs; the
build session fetches the five unchecked rows.

**Design point 3 rides on the use class.** On a line-profile standard (the 660 series)
the instrument takes every width, as `lab_calibrate` and 11-BM's `.prm` do. On a
line-position-only standard (640, 674b, 676a) the measurement above says its own
Lorentzian cannot be told from the instrument's. Practice keeps such a standard out of the
profile: FullProf builds its resolution file from "a standard pattern with no sample
broadening", and 11-BM calibrates λ on Si and the profile on LaB6. A lean: on a
line-position standard the preset refines the standard's own Lorentzian, holds the
instrument's X and Y at their declared values, and says the Lorentzian resolution was not
calibrated. It changes what the new preset does on half the library, so it is yours.

**A held cell needs WP-2341.** A hold lives on the `Refinement` today, so a `Structure`
handed back by the library cannot carry it. WP-2341 is changing `vary` to refine, fixed or
left to the plan; a cell marked fixed would survive any plan. The library waits on it, or
on a `Refinement`-side helper.

**Recommendation.** The third option, `rx.Calibrant.named("SRM 640c")` with
`rx.Calibrant(cell=…, space_group=…)` for a user's own; keep `lab_sample_refine`. A lean.
The crux: one type for both kinds of calibrant, as pyFAI and GSAS-II have it, against
the smallest call. An agent learns one constructor for both, and the entry object carries
the certificate and the use class where the preset can read them. The first option loses
on needing two shapes for the two kinds. A value judgement on naming remains yours.

**The acceptance gate on LaB6.**

The Acceptance line says λ lands "inside the envelope of its references". On LaB6 the
references are the `.prm` λ and a prediction that holds only for a fit without an axial
term. Under the tied FCJ the preset lands at −7.1(1.1) ppm, 6 esd outside. A proposal for
the build session: the LaB6 row checks λ against the `.prm` with a tolerance of 10 ppm,
stated with the asymmetry convention, and records the no-axial-term fit beside it. Yours
because it sets how close a calibrated λ must be.

**Next.** (1) The maintainer rules R3, R4 and the LaB6 gate. (2) WP-2012's tie channel
lands, or this WP builds it there. (3) WP-2341 lands, for the held cell. (4) Then the
build: library, the user's own calibrant, the preset with the λ rule and its record, the
deprecation, the renames, the guide, the validation rows and the tests, in the order of
the Tasks list.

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
