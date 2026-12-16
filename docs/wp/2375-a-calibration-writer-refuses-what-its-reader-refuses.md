# WP-2375 — A calibration writer refuses what its reader refuses

Milestone: unscheduled · Status: 🔄 2026-12-16 — claimed by @yue-here
Track: Coming from another code
Depends on: —
Priority: P3 2026-12-16 — a raise at read with a workaround (the native profile file); the default-bounds case needs a fit that left Y negative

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
| `profile.u`, `.v` or `.y` past the default box (U = 10⁶ deg², Y = 500°) | reader refuses | read (the reader widens the box) |
| `geometry.axial_sl` < 0 | reader refuses | reader refuses when the sum S/L + H/L is negative |
| `source.polarization` outside [0, 1] | reader refuses | reader refuses |
| second line's weight < 0 | writer already refuses (0 < w ≤ 2) | reader refuses |
| primary wavelength < 10⁻³ Å | reader refuses | read |

The `.prm` reader builds on `Instrument.debye_scherrer` and assigns each value
inside that preset's bounds, so its box is the preset's. The `.instprm` reader
builds its own schema objects: W and X at or above zero, the doublet ratio and
the axial halves at or above zero, the polarisation in [0, 1].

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

- Changing what the readers refuse, or the 2θ = 180° reach of the Lorentzian
  check.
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
- [x] The remaining sibling rows are refused: the `.prm` writer holds each
      written value to the `debye_scherrer` preset's bounds, read off the
      preset (`_refuse_outside_prm_box`), and the `.instprm` writer checks
      the polarisation, the doublet weight and the axial sum.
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

- **2026-12-16** — filed and started in one session. No open WP owns the
  instrument-profile writers' refusals: 2002 and 1118 are closed, and 1911
  covers the structure writers against the other program's reader. Checked
  against `main` at `2e2ceb3a7`.
