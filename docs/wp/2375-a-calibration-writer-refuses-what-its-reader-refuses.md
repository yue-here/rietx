# WP-2375 — A calibration writer refuses what its reader refuses

Milestone: unscheduled · Status: ✅ 2026-12-16 — both GSAS calibration writers refuse what their readers refuse; the `.prm` reader widens its box as its sibling does; PR #2292
Track: Coming from another code
Depends on: —

## Goal

`write_gsas_prm` and `write_gsas2_instprm` refuse, before any file is written,
every instrument their own readers refuse on the way in. The refusal names the
argument and the fix. A file either of them writes is a file rietx reads back.

## Context

**The rule.** `src/rietx/io/CLAUDE.md` § Project writers: "Refuse on the way
out whatever the reader refuses on the way in, and refuse it where the value is
still in hand rather than leaving the file on disk to fail in someone else's
program." It adds: "The reader's own refusals are the list to work from."

**The defect.** PR #1113 (WP-2002, merged 2026-10-23) removed the floor on the
Lorentzian strain coefficient Y. It taught the readers to refuse an (X, Y) pair
whose Lorentzian FWHM X/cosθ + Y·tanθ goes negative below 2θ = 180°
(`caglioti.lorentzian_negative_above`; `_refuse_negative_lorentzian` in
`io/instrument_profile.py`, called from `_build_instrument` and
`_instprm_instrument`; a second copy in `io/recipe.py` for the recipe reader).
The two writers in `io/instrument_profile.py`, `from_instrument` (`.prm`) and
`from_instrument_gsas2` (`.instprm`), got no matching check. An audit of merged
pull requests against the folder rulebooks found it on 2026-12-16, by call
sites only.

**Reproduced on `main` at `2e2ceb3a7`** (`[dev]` venv, darwin/arm64).
`Instrument.debye_scherrer(wavelength=0.41)` with `profile.x = 0.02` and
`profile.y = -0.05` has a Lorentzian width that is negative above
2θ = 47.156°. Both values sit inside the default bounds (Y ∈ [−180, 180]°).

| writer | wrote the file | its reader, on that file |
|---|---|---|
| `write_gsas_prm` | yes | `read_gsas_prm` raises `ValueError` ("negative above 2θ = 47.156°") |
| `write_gsas2_instprm` | yes | `read_gsas2_instprm` raises the same |
| `save_instrument_profile` | yes | `load_instrument_profile` reads it back; the native reader makes no such refusal |

A fit can reach this pair with no widened bound. LM holds the width at or
above zero only at the fitted reflections, and the readers check to the end of
the 2θ axis, since a calibration is applied to patterns the reader has not
seen. So a fit to 2θ = 60° can end on a pair that crosses zero at 100°.

**The siblings, measured the same way.** A caller can widen any bound by hand.
Each row below is a value an `Instrument` then holds, a writer writes and its
reader refuses. None is reachable inside the default bounds.

| value held | `.prm` | `.instprm` |
|---|---|---|
| `profile.x` < 0 | reader refuses (schema range) | reader refuses by name |
| `profile.w` < 0 | reader refuses (schema range) | reader refuses by name |
| `profile.u`, `.v` or `.y` past the default box (U = 10⁶ deg², Y = 500°) | reader refused; it now widens its box (below) | read (the reader widens the box) |
| `geometry.axial_sl` < 0 | reader refuses | reader refuses when the sum S/L + H/L is negative |
| `source.polarization` outside [0, 1] | reader refuses | reader refuses |
| second line's weight < 0 | writer already refuses (0 < w ≤ 2) | reader refuses |
| primary wavelength < 10⁻³ Å | reader refuses | read |

The `.prm` reader builds on `Instrument.debye_scherrer` and assigns each value
inside that preset's bounds, so its box is the preset's. The `.instprm` reader
builds its own schema objects: W and X at or above zero, the doublet ratio and
the axial halves at or above zero, the polarisation in [0, 1].

**One row is closed from the reader's side** (2026-12-16, the blind check's
pick, adopted). The `.prm` reader refused a width past the default box only
because it assigns into a preset, which validates on assignment. The
`.instprm` reader and the recipe reader both widen the box on purpose: "the
box is a lab-pattern seed and the file is the caller's claim". So the `.prm`
reader now widens too, through one assignment both GSAS readers share
(`_hold_width`), and the writer refuses nothing there. A floor that is the
width's own domain (W and X at zero) is never moved. Nor is a bound moved
for a non-finite value: the `.instprm` reader read `U:inf` as an infinite
width before this change, and now refuses it naming the file.

**Other writers under `io/`, checked.** `write_recipe_tables` writes result
tables no rietx reader reads back. `write_fullprof_pcr` and the TOPAS writers
write the pair, and no rietx reader reads an instrument profile out of a
`.pcr` or an `.inp` on `main`, so no reader refusal exists to mirror. What
FullProf and TOPAS do with a negative Lorentzian width is a question about the
other program's reader, which is WP-1911's kind.

**Why a new WP.** WP-2002 and WP-1118, which own the code, are closed. WP-1911
is open on the structure writers and the facts a round trip cannot see. Parts
B to D of it wait on the maintainer. This defect is the opposite kind: the
round trip sees it, and a written rule settles the fix.

**Tier.** No heuristic. Each refusal mirrors a reader refusal that exists, on
the reader's own bound, so nothing here is a new threshold. The kind of
ambiguity is Rule 1's first: the written rule names the action.

## Non-goals

- Changing what the readers refuse about the Lorentzian pair, or the
  2θ = 180° reach of that check. (Amended 2026-12-16: the first draft fenced
  out every reader change. The `.prm` reader's box is the one exception,
  § Context.)
- The native profile file. `load_instrument_profile` reads the pair back, so
  `save_instrument_profile` owes no refusal.
- The `.pcr` and TOPAS writers (above).
- `geometry.goniometer_radius_mm` at or below zero. Both readers take it back.
  Whether the schema should hold one is a schema question.

## Tasks

- [x] Reproduce: write the pair with each writer and read it back (the table
      above).
- [x] The Lorentzian pair, a negative W and a negative X are refused by
      `from_instrument` and `from_instrument_gsas2`, by name, before any text
      is built (`_refuse_widths_the_reader_refuses`).
- [x] The remaining sibling rows are refused: the `.prm` writer holds the
      wavelengths, the polarisation and the axial pair to the
      `debye_scherrer` preset's bounds, read off the preset
      (`_refuse_outside_prm_box`), and the `.instprm` writer checks the
      polarisation, the doublet weight and the axial sum.
- [x] The `.prm` reader widens its box for a finite width past it, through
      the assignment the `.instprm` reader uses (`_hold_width`), which no
      longer admits a non-finite value.
- [x] Tests (`tests/test_calibration_writer_refusals.py`): the failing call
      for each writer, a round trip for a legal negative-Y pair, both fixes
      the message names, and a symmetry test over the probe's rows (the
      writer refuses, or the reader reads the file back), each row held to
      its measured outcome. No refinement runs, so no figure.
- [x] Docs: each writer's docstring and `reference/instrument-files.md` list
      the refusals; a release note is staged. `io/CLAUDE.md` gains nothing:
      the rule existed, and the symmetry test is the check it lacked.
- [x] Skill: none. The refusal's own message carries the fix. The generated
      `api-io.md` lists both writers from their signatures, which did not move.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_calibration_writer_refusals.py tests/test_gsas_prm.py tests/test_gsas2_instprm.py
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

## Handover log

- **2026-12-16** — A calibration rietx writes for GSAS or GSAS-II is now
  always one rietx can read back. Before, a fit could end with a Lorentzian
  width that turns negative beyond the fitted range, both writers wrote that
  instrument, and both readers then refused the file. The writers now stop
  first and say which two numbers are at fault, where the width turns
  negative, and two ways out. The cost: an instrument in that state can no
  longer be exported to GSAS-II from rietx, although GSAS-II itself would read
  the file and clamp the width. That follows the io rulebook's rule as
  written, and the maintainer may prefer a warning (*Settled by Claude*, 5).
  Next: none on this WP once PR #2292 merges; the follow-ups are at the end.
  - *Filed here because* no open WP owns the instrument-profile writers'
    refusals. 2002 and 1118 are closed. 1911 covers the structure writers
    against the other program's reader. Checked against `main` at `2e2ceb3a7`.
  - *Done*: `46912674f` filed and claimed. `7a70444e0` the writer refusals,
    the tests, the manual and the release note. `0de9b26b0` a reflow. The
    last code commit: the `.prm` reader widens its box through `_hold_width`,
    the `.prm` writer's box check drops the width rows, and a non-finite width
    in an `.instprm` is refused.
  - *Measured* (`[dev]` venv, darwin/arm64, another session's suite running
    beside the first run). Reproduction on `main` at `2e2ceb3a7`: x = 0.02°,
    y = −0.05° (width negative above 2θ = 47.156°) is written by both writers
    and refused by both readers; the native profile file round-trips it. The
    new test file run against `main`'s source (a `git archive` snapshot on
    `PYTHONPATH`): 23 of the first commit's 41 cases fail, the 18 that pass
    being the legal pairs and the rows already refused or read. Fast
    selection on `7a70444e0`: 18621 passed, 570 skipped, 31 xfailed, in
    19 min 42 s under load. Fast selection on the final tree (`f02341b41`): 18635 passed, 570
    skipped, 31 xfailed, in 23 min 0 s under load; the 14 more are the
    cases the last code commit added, and no skip is new.
    No local `main` baseline was run, so the delta is CI's to confirm. The
    added tests cost 0.18 s for 7 tests, 55 cases, one file
    (`tests.added_test_times`, the final run's local junit, one run's
    figure). Ruff
    clean. `tests.reader_output` exit 0: a reader of a standard fit receives
    the same text. The full selection was not run: no fit, residual or
    measured number is touched.
  - *Review* (`/code-review high --fix`): four findings. Fixed: the `.prm`
    pair refused a width its sibling reader accepts (the blind check's point
    too); the `.instprm` reader read `U:inf` as an infinite width
    (pre-existing, found on the line the shared assignment replaced); a test
    comment naming a field the rows lack. Declined: the export to GSAS-II
    that the pair refusal now blocks, which the rule asks for (*Settled by
    Claude*, 5).
  - *Settled by Claude*, checked blind by the `decision-check` agent given
    the evidence and options without the picks (`docs/rulings.md`, step 3).
    1. A new WP, against folding into 1911. Ground: `wp/TEMPLATE.md`'s fold
       rule; no open WP owns the work. The checker agreed, a clear call.
    2. Every measured sibling row is closed, against the pair alone. Ground:
       the io rulebook, "The reader's own refusals are the list to work
       from". The checker agreed, a clear call, citing also the ruling of
       2026-10-21 that bounds are the caller's to set.
    3. Explicit refusals, each naming its argument and a fix, against a
       generic re-parse of the written text by the reader. Ground: Rule 4's
       test for an API and the neighbouring refusals' shape. The checker
       agreed, a lean. The symmetry test is the drift check.
    4. A width past the default box: the author picked a writer refusal. The
       checker picked widening the `.prm` reader's box, a lean, on a fact
       the author had not weighed: the `.instprm` and recipe readers widen on
       purpose, so the `.prm` reader was the one breaking the convention
       (Rule 5). Adopted, under the funnel's rule for a missed fact.
    5. The pair is refused at write, against writing it with a warning.
       Ground: the io rulebook's rule and the task's brief. Not in the blind
       batch, since the rule states the action. A competent reviewer could
       still go the other way: GSAS-II reads the file and clamps the width,
       so the refusal blocks an export that works in the target. The other
       design is a reader that reads the pair and reports it, with a writer
       that reports it too. That would amend WP-2002's reader refusal, so it
       is the maintainer's.
  - *Generality*: no judge dispatched. The branch does not touch
    `rietx._audit`, and every literal it adds restates a bound the reader
    already holds (0, [0, 1], the 2θ = 180° end of the axis).
  - *Gotchas*: `save_instrument_profile` followed by
    `load_instrument_profile` keeps a widened bound and its value, bar a
    negative W, which comes back at the Γ_G² floor (1e-8). So the messages
    offer the native file only where it holds the value as it stands. A pair
    on the edge, y = −x, round-trips, because both terms go through the same
    conversion.
  - *Follow-ups, not built*: (a) WP-1911's `### Inherited` now carries the
    `.pcr` and TOPAS writers, which write the pair unchecked for programs
    whose handling of it is unmeasured. (b) The recipe reader keeps a second
    copy of the widening rule (`recipe._widen`) and of the pair check. They
    raise that reader's own exception type, so they were left apart. (c) The
    five audit flags the session-start hook raised (WP-1918, 1947, 1950,
    2006, 2073 owing a handover repair) are other sessions' and were not
    touched.
