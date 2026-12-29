# WP-2425 — A fact the file or the call states is not contradicted in silence

Milestone: unscheduled · Status: 🔄 2026-12-26
Track: The specimen is not an angle, and the neutron follow-through
Depends on: 2424 (the reader that names a slit, and the note a declared fact settles)
Priority: P2 2026-12-26 — common laboratory optics that move Biso with a good fit

## Goal

Where the caller or the file states a fact that changes intensities or peak positions, and the fit
used a value rietx supplied that disagrees, the result says so and gives the number to type.

## Context

The seventh hunt for wrong numbers (2026-12-26) simulated ordinary laboratory facts and fitted them
as a user would. The specimen was corundum 91.2, rutile 1.49 and NaCl 7.36 wt% at Cu Kα, 20-120°,
with Al Biso 0.30 and O 0.35 Å². The plan was `mccusker_structural`.

| fact | what rietx supplied | measured |
|---|---|---|
| lab Kα1 capillary, typed as `debye_scherrer(1.5406)` | K = 0.99, a synchrotron's | Al 1.25(3) at GoF 1.39; over 15-80°, 1.97(2) at GoF 1.061 |
| graphite monochromator after the specimen | K = 0.5 | Al 0.127(10), GoF 1.075 against 1.047 |
| the same on NIST SRM 660c, 20-100° | K = 0.5 | La B 0.26 against 0.49(10) with K set |
| Ge (111) before the specimen | K = 0.5 | Al 0.12(1) |
| 2θ scan at 1, 3 and 10° incidence, thick plate | the symmetric model | Al 0.25, 0.19, −0.15; GoF 1.05, 1.06, 1.31 |
| 1° slit, R = 240 mm, 20 mm specimen | nothing | gypsum 4.57(9) for 5.71 wt%; 3.89(11) at 15 mm |
| dead time, strongest line losing 2, 10, 25 % | nothing | Al 0.26, 0.18, −0.01 |
| Co data under the Cu preset | the caller's wavelength | Rwp 0.80, no code naming the wavelength |

`docs/wp/1047-vendor-pattern-formats.md` § Non-goals fences seeding the polarisation from vendor
metadata. Nothing here seeds a fit. The import wizard fills in a form the person sees.

### Inherited

- **2026-12-28, from WP-2427** (it writes the field descriptions, and fixes nothing it finds). Four places where a result or
  a call contradicts what the caller stated, or says a value nobody measured. Each was run on Windows, on synthetic
  data. The entries in `schemas/results.py` and `schemas/structure.py` describe today's behaviour, so change them with the code.
  - `BondRestraint`, `TetherRestraint`, `AntiBumpRestraint` and `AngleRestraint` drop a `translation` given with no
    `op_index`, and say nothing. NaCl's Na-Cl bond with `translation=(1, 0, 0)` was restrained at 2.821 Å, the nearest
    image. With `op_index=0` as well it is 9.354 Å. `PlanarityRestraint` and `TorsionRestraint` refuse the same input.
  - A plate in transmission with no thickness known gets `AbsorptionCorrection.intensity_fraction_of_optimal` = 0.0.
    That reads as "this plate gives no intensity", and `None` is the honest value.
  - Where that plate's µt cannot be estimated, `ABSORPTION_ESTIMATE_UNAVAILABLE` says the pattern was fitted with no
    absorption correction. The factor for the plate's tilt, sec θ, is still applied.
  - `rietx.replay` of a fit whose µR rietx estimated returns `mu_r_source` = `given`. The step's instrument already
    holds the number, and `refine.py` passes the source on only for an estimate that failed.

## Tasks

- [x] `POLARIZATION_DEFAULT_CONTRADICTED`: K held at 0.99 or 0.5 against the wavelength,
      `Source.kbeta` or the file's optics. pdCIF now states its monochromator, and an `.xrdml`
      graphite reflection its angle.
- [x] `PATTERN_FIXED_INCIDENCE`: a reader names a scan of 2θ alone.
- [x] `WAVELENGTH_DIFFERS_FROM_FILE`; `sampleMode` in the wizard's proposal; the temperature from
      pdCIF and `.xrdml`.
- [x] The import wizard fills its `2θ monochromator` box from the file.
- [x] The manual: 2θ₀ = 2·asin(R·δ/L) for an overfilled specimen, and dead time.
- [ ] A specimen length and the overflow term sin θ/sin θ₀ below 2θ₀ (FullProf's `Sent0`;
      Dinnebier & Scardi 2023, eq 52-53). Waits on the maintainer.
- [ ] A term for fixed incidence: 2 sin β/(sin α + sin β) with β = 2θ − α, and its displacement
      form (Rowles & Buckley 2017, *J. Appl. Cryst.* 50, 240). Waits on the maintainer.
- [ ] Whether rietx sets K itself. It amends WP-1047's fence and a default. Waits on the maintainer.

## Decisions

Settled by Claude under `docs/rulings.md` § Delegations (what a reader receives), 2026-12-26, with
a blind `decision-check` on eight calls. It agreed on seven. The names of the three codes are the
maintainer's.

- **A typed wavelength is a tube's within 1e-4.** Printed spellings lie within 70 ppm and a
  calibrated 1.5401 Å lies 320 ppm off. A typed 1.54 is missed. Alternative: the wizard's 5e-4.
- **A Kα1-only preset left at K = 0.5 warns**, `flat_plate_transmission`'s own default included.
  The checker leaned the same way and named a changed default as the alternative.
- **An example crystal is named only where it moves K by 0.03**, so Mo and Ag are silent. An angle
  the file states is always reported.
- **The wavelength comparison needs a tube's line on both sides.** `generality-review` failed a 1 %
  cut on two tuned beams, and on the second pass a tuned beam against a tube's, since any value
  there is a choice. The two anodes are now compared by name. Cost: a synchrotron pattern under a
  tube preset is not named. Alternative: keep that case with the maintainer's approval of the 1 %.
- **A monochromator at K = 0.5 is named only at a tube's line.** The second pass found that a beam
  tuned to 1.2 Å was told graphite's K, by a formula for an unpolarised source. Alternative: name
  it without a number.
- **A pdCIF tag is taken from another block only where the file holds one pattern.** The checker
  changed this call: with two patterns the other block's crystal may belong to the second.
- **Two crystals in the beam give no angle**, and a file that says `Capillary` draws no
  fixed-incidence note. Both came from the checker.
- A pdCIF's wavelength still stays out of `metadata`, because the wizard's proposal would change.

## Acceptance

`.venv/bin/python -m pytest tests/test_stated_facts.py tests/test_beam_optics.py`

## Handover log

- **2026-12-26, names** — Yue, on the new names: "looks reasonable but double check for agent ambiguity first". Three fresh agents read the names alone, and Claude
  chose these replacements from what they misread. No release had the old ones, so nothing migrates. Entries below keep them.
  - `PATTERN_FIXED_INCIDENCE` is now `PATTERN_SCAN_AT_FIXED_INCIDENCE`.
  - `POLARIZATION_DEFAULT_CONTRADICTED` and `WAVELENGTH_DIFFERS_FROM_FILE` stand.

- **2026-12-26** — created, and every built item landed in one session.
  Newly firing on the repository's own files: `PATTERN_FIXED_INCIDENCE` on `rigaku_powder.rasx`
  (ω fixed at 10°) and on `panalytical_mesh.xrdml`. The LaB6 printout is unchanged.
  - *Gap:* the wizard's capillary form takes one wavelength and no anode, so a tube capillary's
    doublet cannot be proposed there. *Closed 2026-12-28 by WP-2369 (PR #2678).*
  - *Gap:* no real `.ras`, `.brml` or `.raw` that states a monochromator after the specimen is
    held, so those readers say nothing of one.
