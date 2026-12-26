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

## Tasks

- [x] `POLARIZATION_DEFAULT_CONTRADICTED`: K held at 0.99 or 0.5 against the wavelength,
      `Source.kbeta` or the file's optics. pdCIF now states its monochromator, and an `.xrdml`
      graphite reflection its angle.
- [x] `PATTERN_FIXED_INCIDENCE`: a reader names a scan of 2θ alone.
- [x] `WAVELENGTH_DIFFERS_FROM_FILE`; `sampleMode` in the wizard's proposal; the temperature from
      pdCIF and `.xrdml`.
- [x] The import wizard fills its `2θ monochromator` box from the file.
- [x] The manual: 2θ₀ = 2·asin(R·δ/L) for an overfilled specimen, and dead time.
- [x] A specimen length and the overspill term sin θ/sin θ₀ below 2θ₀ (FullProf's `Sent0`;
      Dinnebier & Scardi 2023, eq 52-53): `Geometry.divergence_slit_deg` and
      `Geometry.specimen_length_mm`. Built ahead of the maintainer's answer on the branch
      `ahead-overfill`. The field names and the two new stored fields are theirs to approve.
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
- **The wavelength comparison needs a tube's line on one side.** `generality-review` failed a 1 %
  cut on two tuned beams, since any value there is a choice.
- **A pdCIF tag is taken from another block only where the file holds one pattern.** The checker
  changed this call: with two patterns the other block's crystal may belong to the second.
- **Two crystals in the beam give no angle**, and a file that says `Capillary` draws no
  fixed-incidence note. Both came from the checker.
- A pdCIF's wavelength still stays out of `metadata`, because the wizard's proposal would change.

The overspill term, settled the same day with a second blind `decision-check` that agreed on all
five calls:

- **The user states a slit opening and a specimen length, and never θ₀.** The opening is on the slit
  and the holder's well can be measured. θ₀ has to be worked out, and it changes with every slit.
  Alternative: the angle, as FullProf has it.
- **A disc is typed as its mean length across the beam's width.** The diameter reads 2.8 % high for
  a 25 mm disc under a 10 mm beam. Alternative: a field for the shape and one for the beam's width.
- **A length without an opening is refused, and so is either beside an automatic slit.** An opening
  alone is a record and corrects nothing.
- **A `.pcr`'s `Sent0` becomes a length where the instrument passed in states the opening**, and
  `Sent0 = 0` clears one, as `SyCos` does. Otherwise `FULLPROF_INSTRUMENT_DIFFERS` names it.
- **A saved instrument profile keeps the opening and drops the length**, a fact of the specimen.

## Acceptance

`.venv/bin/python -m pytest tests/test_stated_facts.py tests/test_beam_optics.py tests/test_overspill.py`

## Handover log

- **2026-12-26** — created, and every built item landed in one session.
  Newly firing on the repository's own files: `PATTERN_FIXED_INCIDENCE` on `rigaku_powder.rasx`
  (ω fixed at 10°) and on `panalytical_mesh.xrdml`. The LaB6 printout is unchanged.
  - *Gap:* the wizard's capillary form takes one wavelength and no anode, so a tube capillary's
    doublet cannot be proposed there.
  - *Gap:* no real `.ras`, `.brml` or `.raw` that states a monochromator after the specimen is
    held, so those readers say nothing of one.
- **2026-12-26, the overspill term** (branch `ahead-overfill`, on top of `stated-facts-1226`). On a
  simulated 5.71 wt% gypsum, 1° slit, R = 240 mm, `mccusker_default`: 4.68(6) without the term and
  5.75(3) with it at 20 mm, 4.03(10) and 5.72(3) at 15 mm. The data came from the exact fan
  geometry, and the factor from the textbook equation. A length typed 1 mm short gives 5.84(3).
  The hunt's gypsum was in I 1 2/a 1, whose glide does not match its coordinates. The right symbol
  is I 1 2/c 1, and the size of the error is the same.
  - *Fixed on the way:* `RefinementResult.absorption` counted an automatic slit's sin θ as
    absorption (WP-2424), so its equivalent ΔBiso was wrong where µt was also declared.
  - *Gap:* not yet validated. No public pattern with a measured specimen length, or of one specimen
    at two slits, was found.
  - *Gap:* `Sent0` follows the FullProf manual's equation and has not been run in FullProf.
  - *Gap:* no GUI control.
