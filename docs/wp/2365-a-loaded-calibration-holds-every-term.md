# WP-2365 — A loaded calibration holds every term it carries

Milestone: unscheduled · Status: ✅ 2026-12-09 — the three calibration readers hold every parameter; PR #2152
Depends on: —

## Goal

`load_instrument_profile`, `read_gsas_prm` and `read_gsas2_instprm` return every
parameter the instrument carries with `vary=False`, as their docstrings, the
calibration guide and the root `CLAUDE.md` (§ Instrument ⊕ sample profile split)
already say. A field the schema gains later is held with the rest.

## Context

**The defect.** `io/instrument_profile._iter_parameters` named eleven fields:
the zero shift, the polarisation, the line weights, the displacement and
transparency, the two axial ratios and U, V, W, X, Y. All three calibration
readers freeze through it. Measured on `main` at `d1d7be0a4` by a script that
sets `vary=True` on every parameter, saves and loads:

| calibration | parameters still free after `load_instrument_profile` |
|---|---|
| Bragg-Brentano, Cu Kα doublet, a `shift` peak equation | `source.lines.0.wavelength`, `source.lines.1.wavelength`, `peak_equations.0.coefficients.a`, `.b` |
| Debye-Scherrer, goniometer radius set | `source.lines.0.wavelength`, `geometry.capillary_offset_along_beam`, `geometry.capillary_offset_across_beam` |
| CW neutron, λ/2 harmonic | `source.wavelength`, the two capillary offsets |

The harmonic's weight was held: `NeutronSource.lines` hands out the harmonic's
own `weight` object. A hand-written profile carrying `extra_components` or a
`surface_roughness` block (the writer strips both) left those free too.

**What a caller saw.** `Refinement.parameters()` listed the coefficient as
`vary=True`. `fit(plan=...)` clears every flag first (`refine._prepare_table`),
so a plan fit was unaffected. The incremental verbs were not:
`set_vary(["phases.*.scale"], True)` then `run_stage(scale)` refined
`instrument.peak_equations.0.a` beside the scale, and `set_vary` on the cell
left a loaded λ free beside it. Before the first stage the model's own flags
are the declared free set (`Refinement._working_table`), and the first hold,
tie or `set_vary` records them.

**The decision, settled by the docstring.** The docstring and the code
disagreed; the docstring is right. The calibration workflow's intent is that
a calibrated instrument is held while samples refine, and Yue ruled exactly
that on 2026-12-06 (WP-2341 Q3, verbatim: "Clearly, we should hold them on
load. Otherwise, why would we even do a calibration?").

**The fix.** `_iter_parameters` walks the model's fields and yields every
`Parameter` outside `background`, so nothing is listed by name. The background
stays out because the loader replaces it with a fresh default for the next
measurement. The two writers (`from_instrument` for `.prm`,
`write_gsas2_instprm`) read the same function to say "every refine flag reads
back as vary=False", which is now true of more flags.

**WP-2341 (PR #2129, open).** That PR makes `vary` three-valued and adds
`_calibration_parameters`, which filters `_iter_parameters` by object identity
to leave displacement and transparency to the plan. It wraps this function
and does not replace it, so it inherits the wider walk unchanged. The two
diffs touch neighbouring lines of `instrument_profile.py` (its new function
sits just above `_iter_parameters`), so whichever merges second resolves one
small textual conflict. Under #2129 a term left `True` is refined by every
fit, so this fix is what keeps B1 from carrying the gap.

**Tier.** No heuristic: the loader acts on the written contract, and the
kind of ambiguity is Rule 1's first (a calibration is held; GSAS-II and
FullProf deliver one fixed, `docs/practice.md` § Fixed parameters,
strategies and loaded calibrations).

## Non-goals

- Whether `save_instrument_profile` should zero the capillary offsets as it
  zeros the displacement. The offsets are where the capillary sits, which may
  be the mount's rather than the goniometer's. The loader now holds them at
  the calibrated value, which is what the file stores.
- The `.prm` and `.instprm` writers drop `peak_equations` without naming them
  in their `*_FIELD_NOT_WRITTEN` diagnostics. A writer omission, a different
  class.
- `fit(plan=None)` raising `AttributeError`; WP-2341 carries that fix.

## Tasks

- [x] Walk every `Parameter` in the instrument, background aside, in
      `_iter_parameters`; correct the loader's docstring and the bank refusal's
      comment, whose stated reason expired with the walk.
- [x] Test: three calibrations that free every unlocked instrument row the
      table registers, saved and loaded, leave none free; the setup is held
      to the table so a row the schema gains fails it.
- [x] Skill: none. The skill and the manual already say the loader returns
      every parameter fixed, which is now true.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_v02_core.py -k loaded_profile_holds
.venv/bin/python -m ruff check src tests examples
```

## Handover log

- **2026-12-10** — the decision funnel's pass over PR #2152 (a ghostshift runner, no code).
  (1) Holding every calibrated term on load is not a new default for Yue. His ruling of
  2026-12-06 (WP-2341 Q3, "Clearly, we should hold them on load") is this case, the loader's
  docstrings already promised it, and plan fits replace the flags, so the default path does
  not move. Settled by Claude under Q3; a blind `decision-check` agreed (clear call).
  (2) Capillary offsets are per-sample terms. Settled by Claude, a lean, adopting the
  checker's version under the 2026-12-04 rule, because it found a fact the author missed: in
  today's two-valued `vary`, "held" and "per sample" load the same way, and the live gap is
  the value. `save_instrument_profile` resets displacement and transparency, but not the
  offsets, so one mount's offset is carried into the next sample. Grounds: root CLAUDE.md's
  position correction by geometry (the along-beam offset plays transparency's part on a
  capillary), and GSAS-II 5.8.4, which keeps DisplaceX and DisplaceY among the Sample
  parameters (`GSASIIstrIO.py:3790`, `GSASIIpwdGUI.py:405`). Q3 covers calibration terms,
  so this applies it within its stated scope.
  Follow-ups, not built here: `save_instrument_profile` resets the capillary offsets as it
  does displacement; WP-2341 task B1 (PR #2129) adds them to the per-sample terms it leaves
  to the plan. Merge this PR before #2129's B1, which rewraps the same walk.

- **2026-12-09** — A calibration loaded from a profile file, a GSAS `.prm` or a
  GSAS-II `.instprm` now comes back with every term held, as the docstrings and
  the guide already said. Before, a calibration that refined the wavelength,
  the capillary offsets or a peak equation's coefficients came back with those
  still free. A plan fit cleared them, but a caller who edited the free set by
  hand and then ran one stage refined them again on the sample. The fix walks
  the instrument's fields instead of listing them, so a field the schema gains
  is held too. Next: none here; WP-2341's task B1 builds on it (its
  `### Inherited`). PR #2152.
  - *Done*: `8ad292b55` filed; `338c886ed` the walk and the test; `ac88dd3ea`
    the review's two fixes (docstring reflow and qualification; an inert setup
    line with a wrong comment removed from the test).
  - *Measured* (`[dev]` venv, darwin/arm64, another session's suite running):
    the new test fails on `main`'s source (3 of 3, each listing the rows
    above) and passes here. Fast selection 17568 passed, 497 skipped,
    31 xfailed; no local `main` baseline was run, so the +3 is CI's to
    confirm. The added test costs 0.06 s for its 3 cases. Ruff clean. Vale:
    0 errors (306 warnings, none on lines this branch wrote; it wrote no
    manual prose). `tests.reader_output` exit 0: a reader of a standard fit
    receives the same text.
  - *Review* (`/code-review high --fix`): no correctness finding. Two notes
    declined: the `.prm`/`.instprm` writers' "every refine flag reads back as
    vary=False" clause now fires on a free coefficient in a block those
    writers drop whole (the peak-equation omission is a non-goal above);
    `tests/test_gui_server.py`'s export test uses `_iter_parameters` as its
    own oracle, which predates this WP and is now backed by the table-based
    test here.
  - *Gotchas*: `fit(plan=...)` resets every flag before the first stage
    (`refine._prepare_table(restore=False)`), so a plan fit never showed the
    defect. The incremental verbs read the model's flags as the declared free
    set until the first stage (`Refinement._working_table`), which is where it
    showed.
