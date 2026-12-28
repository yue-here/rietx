# WP-2326 — A TOPAS instrument reads in whole: a negative Gaussian variance, `Radius(a, b)` and the source

Milestone: unscheduled · Status: 🔄 2026-12-28 — the radius and the source read (PR #2683); the absolute-value option is the maintainer's, `lh` waits on a TOPAS run
Track: Coming from another code
Depends on: 1455 (PR #1646: `TCHZ_Peak_Type` and the radius read into an `Instrument`)
Priority: P4 2026-12-28 — P3 by the rubric, one rung down: what is left waits on a ruling (an absolute-value option) and on TOPAS runs (`lh`)

## Goal

`rietx.io.projects.topas.to_instrument(read_topas_inp(path), …)` reads a TCHZ call whose
Gaussian variance goes negative, a `Radius(a, b)` with a ≠ b, and the file's own source,
each in the form TOPAS's own output shows, or refuses it by name with the reason measured.

## Context

Issue #1650 (mustachefeeling, 2026-11-17), what WP-1455 leaves. WP-1455 (PR #1646, open)
maps the six `TCHZ_Peak_Type(…)` slots by position, as TOPAS 6 computes them (the black-box
runs of #732, now fixtures), and reads the secondary radius. Each item below needs a
measurement against TOPAS's own output, not a decision.

1. **A negative Gaussian variance.** When slots 3 + 4 (W + Z) are negative, Γ_G² goes
   negative at low angle. `to_instrument` refuses this, as the `.instprm` reader refuses a
   negative W. Two agent sessions on a private in-situ series met the case and replaced the
   Gaussian terms by (0, 0, 10⁻⁶) by hand, on the unchecked belief that TOPAS clamps the
   variance near zero. One zero-cycle TOPAS run with W + Z < 0, beside the same case with the
   Gaussian clamped, settles what TOPAS draws, and so whether a reader may repair the case
   (and record it, `src/rietx/io/CLAUDE.md`) rather than refuse it.
   *(Measured 2026-12-22, #1650: TOPAS 6 takes the absolute value, in three runs. An opt-in for it
   on the TCHZ profile is proposed there, and is the maintainer's to rule. A negative Γ_L,
   2026-12-25: TOPAS puts the signed value in the width formula and holds the mixing at zero, a
   shape `ProfileTCHZ` has not. That refusal stands.)*
2. *(Done 2026-12-28.)* **`Radius(a, b)` with a ≠ b.** The Technical Reference prints `Radius(rp, rs)`, but the TCHZ
   macro's printed signature proved not to be its argument order, so the reader does not take
   `Rs` by position. Such a call is kept on `TopasModel.radius_unread` and refused. One
   zero-cycle run with a specimen displacement and Rp ≠ Rs shows which argument the
   displacement divides by. `Rs` as a keyword, `Radius(r)` and `Radius(r, r)` already read.
3. *(Done 2026-12-28.)* **The source.** `to_instrument` takes the source and geometry from the `Instrument` the
   caller passes. The file's emission lines and `LP_Factor` are already on `TopasModel`, and
   the writer's `LP_Factor(c)` ↔ K mapping is measured (cos² c = (1 − K)/K). Building the
   source too completes #732's "`read_topas_inp(...).to_instrument()`". Reading back the
   writer's own `pv_fwhm`/`pv_lor` equations is WP-1911's, not this WP's.

Licensing: TOPAS is closed, so its behaviour is measured as a black box and from its
Technical Reference, never from code (root CLAUDE.md). The runs need a TOPAS licence, which
the reporter holds (#732's fixtures).

Checked against the tree at `adc4fcd79`: `TopasModel` is on main (`io/projects/topas.py`);
`to_instrument` and `radius_unread` are not (they are #1646's).

Tiers: a repair, if item 1 earns one, is a reader action recorded by a `Diagnostic`, tier 1
once measured.

### Inherited

- **2026-12-25, a bug hunt: the same refusal meets a `.pcr` rietx wrote.** A simulated rutile
  pattern over 20-100° 2θ, fitted with `mccusker_structural`, ended at U = −2.4e-4,
  V = 7.9e-4, W = 3.8e-3 deg². Γ_G² is negative above 161.2°, 61° past the last channel.
  `write_fullprof_pcr` writes these widths and `fullprof.to_instrument` refuses the file.
  `read_gsas_prm`, `read_gsas2_instprm` and `load_instrument_profile` read the same three back
  without a word. The fit is right either way, since no peak is drawn there. The check reaches
  180° on purpose, because a calibration is applied to patterns the reader has not seen
  (WP-2375 § Context), so it was left. Item 1 decides one rule for every reader: refuse inside
  the file's own range, and past it either refuse or read and say so.
  Of the 61 profiles counted in #1650, 5 are negative only outside their range.
  *(2026-12-26: done for the two project readers. The `.pcr` and `.inp` readers judge a width in
  the range the file fits and note a dip outside it, as `read_gsas_tof_iparm` does over its time
  window. The `.prm`, `.instprm` and saved-profile readers still read a Gaussian dip without a
  note. They have no diagnostic code for it, and the name is Yue's to pick.)*

## Non-goals

- The writer's profile equations (WP-1911).
- TOPAS's parametric (WP-2105) and texture (WP-1973) inputs.

## Tasks

- [ ] Item 1: the zero-cycle pair from TOPAS, committed as fixtures with their inputs; then
      repair-and-record or keep the refusal, with the measurement in the message.
- [x] Item 2: read `Radius(a, b)` by the measured order (issue #1650, 2026-12-25): b is Rs.
- [x] Item 3: the source from the file's emission lines and `LP_Factor`, against the
      writer's measured mapping, with a round trip through the writer. *(An instrument is still
      passed, since a file names no geometry. `scale="rietx"` takes the reference `la` too.)*
- [ ] Item 4, the natural width of an emission line (`lh`, `lg`), left out today. In one TOPAS run
      of a TCHZ profile with `lh` at 0.5 mÅ, see whether 2·lh/λ·(180/π) adds to the Lorentzian tanθ
      term. If it does, `to_instrument` can add it to Y for lines of one lh/λ.
- [ ] Fixtures from the #1650 runs, which their author offers: the two radii, an `la` other than 1,
      `lh`. Until then items 2 and 3 rest on the issue's numbers and on runs 10 and 11.
- [x] Tests; the fast count moves by exactly the tests added.
- [x] Skill: the reader's row in the foreign-file reference, if a refusal it names changes;
      else none, said at handover.

## Acceptance

The `topas` reader tests pass with the three new fixtures, each case reading as TOPAS draws
it or refused with the measured reason.

## References

- Issues #1650, #732; WP-1455 (PR #1646).

## Handover log

- **2026-12-28 (ghostshift runner, 9db21f-win)** — PR #2683. A TOPAS file's radius and source now
  come back with its peak widths. A `Radius` with two values was refused, and its second value is now
  read as the goniometer radius. The file's own wavelengths replace those of the instrument passed.
  The converted scale no longer comes out wrong by the area of the first emission line. A negative
  Gaussian variance is still refused.

  *Done.* (1) `Radius(rp, rs)` reads `rs`. (2) `to_instrument` sets the file's `la`/`lo` lines, held,
  the reference line first at weight 1, as `fullprof.to_instrument` and `gsas2.to_instrument` do.
  Lines are sorted by `lam` card and dataset (`_emission_profiles`). (3) `to_structure(scale="rietx")`
  multiplies by the reference line's `la`. (4) `TopasModel.wavelength` is None under
  `no_th_dependence`. (5) `Lam` has its own row in the registry, since #1650 shows that it moves the
  angle of the polarisation factor and is no calculation setting.

  *What moves for a user.* `to_instrument` is in no release, so (1) and (2) move nobody's fit. (3)
  moves a released number, the starting scale of a file whose `la` is not 1. Every phase moves by one
  factor, so fractions and a refined fit stay. `TopasModel.goniometer_radius_mm` for `Radius(a, b)`
  was a in 1.14.0 and is b.

  *Measured.* Runs 10 and 11, read onto a Mo instrument, give TOPAS's own `Y_calc` within the
  existing 1e-2 bar. On main, `la 2` and `la 1` in place of `la 1` and `la 0.5` left the scale at
  1e-4, and it is 2e-4 now. Fast suite,
  Windows, `[dev]`, with main at 408e363d3 merged: 28575 passed, 655 skipped, 30 xfailed. The 7 new
  tests take 1.6 s there.

  *Settled by Claude, checked blind by a decision-check agent, which picked the same on all six.*
  (a) Read b rather than wait for a fixture, on #1650's measurement both ways. (b) The file's lines
  replace the caller's, on the siblings' convention. A keyword for it and an optional `instrument`
  were the alternatives, and a file names no geometry. (c) Where the lines do not read as one profile
  (a tube macro, an unread value, datasets that differ), the caller's stay. This is documented and
  gets no new warning. Refusing would refuse a file main reads. (d) The scale takes `la`. (e) `lh` is
  left out and the manual says so, since no TOPAS run shows how it adds to a TCHZ width. (f) `Lam`
  stays ignored.

  *Code review (high, --fix).* Fixed: the `No_Th_Dependence` macro, the wavelengths' unit and floor,
  a moved neutron bound now reported, the skill's text. Declined: a warning where the caller's lines
  stay or the `la` factor is left out (a new message, (c) above). Open: an instrument whose second
  line has a weight above 1 is written with no `lo_ref`, so the reader takes that line as the
  reference and the scale reads back times its weight. Writing `lo_ref` needs a TOPAS run first.

  *Generality.* No row or constant was added, so no judge ran.

  *Next.* (1) The fixtures, then `lh` (task 4). (2) The maintainer's ruling on the absolute value.

- **2026-12-26 (ghostshift runner, c4aacd-win)** — A `.pcr` rietx writes after an ordinary fit
  reads back, whatever its widths do past the data. Items 1 to 3 (the TOPAS runs) are untouched and
  still need the reporter's TOPAS licence. *Reproduced* on `2f50c061b1`: U = −2.4e-4, V = 7.9e-4,
  W = 3.8e-3 deg² is refused by `fullprof.to_instrument`. `read_gsas_prm`, `read_gsas2_instprm` and
  `load_instrument_profile` read the same three without a word. *Done*: `_held_widths.negative_spans`
  and `judge_spans`, one rule for both project readers. The range is `Thmin` to `Thmax` or the
  fitted-range line of a `.pcr`, less an excluded region at either end, and `start_X` to `finish_X`
  of an `.inp`. A dip that closes below the range is now outside it too.
  *Settled by Claude, checked blind*: (1) refuse inside the range and read outside it, on
  `recipe.py`'s and the time-of-flight reader's precedent. (2) The 5 to 100° `write_fullprof_pcr`
  states without a pattern is a placeholder, so it counts as no range. (3) The note reuses
  `FULLPROF_PROFILE_ADJUSTED` and `TOPAS_PROFILE_ADJUSTED`, widened. `RESOLUTION_NOT_POSITIVE` was the
  first draft; the check found its row is a warning, and one code keeps one level.
  *Differs from the check*: it leaned to reading an `.inp` with no range. This keeps the refusal,
  since 46 of the 61 profiles counted in #1650 go negative inside the range they fit,
  where TOPAS draws the absolute value. That and the Lorentzian refusal of the `.prm` and `.instprm`
  readers wait on Yue with the code's name.

- **2026-12-01** — created, from the 2026-12-01 issue triage (issue #1650). Checked against
  the tree at `adc4fcd79`: as in Context. No open WP owns it: WP-1455 closes ✅ with #1646
  and names these three as left over; WP-1911 (the writer) and WP-2105 (parametric input)
  read other blocks of the file.
