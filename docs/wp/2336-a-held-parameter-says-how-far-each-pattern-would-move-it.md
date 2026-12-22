# WP-2336 — A held parameter says how far each pattern would move it

Milestone: series · Status: ✅ 2026-12-08 — every pattern of a series says how far its data would move each held parameter, `SeriesEntry.held_shift_over_esd` (PR #2093)
Depends on: 2300 (the held declaration, shipped); 2301 soft (the preset that holds a calibration)

## Goal

A series that holds a parameter reports, on every pattern, how many esds that pattern's data
would push the held value if it were freed. The number sits on the series result with no
threshold, so a user can see when a held calibration no longer fits a pattern.

## Context

**The ruling.** On 2026-12-05 the maintainer answered WP-2301's open call with "own WP on
held parameter". This is that WP. It cites issue #1556 § 5, which asked the question.

**Why the number is needed.** A series can hold a parameter on every pattern through
`rx.Declaration(held=[...])` (WP-2300, PR #2032), and the preset `series_sample_refine`
holds a calibrated zero shift and profile this way (WP-2301, PR #2036). *(Superseded in
part, 2026-12-08: the preset holds the instrument by never freeing it, not through a
declared hold, so `SeriesEntry.held_values` is `None` under it and so is this WP's field.
The guide's ramp gets the number by declaring the hold beside the preset, which moves no
value.)* Each pattern's esds
are then conditional on the held values. They count that pattern's noise and leave out the
calibration's own error. `docs/docs/guides/series.md` says so in one sentence. Issue #1556
§ 5 measured the size of the effect on a synthetic LaB₆ ramp (7 patterns, 150 noise
replicates, zero and profile held at pattern 0's fitted values; the reporter's numbers, not
rerun here):

| | free on every pattern | held after pattern 0 |
|---|---|---|
| spread of (cell error / cell esd), patterns 1-6 | 0.79-0.93 | 2.30-2.43 |
| error correlation between neighbouring patterns | −0.09 to 0.04 | 0.85-0.90 |

An honest esd gives a spread near 1. So with the calibration held each pattern's cell esd is
about 2.4× too small, and the esd of a mean over the series about 5.5× too small, because the
calibration's error moves every pattern's cell the same way. Today `SeriesResult` has no row
for a held parameter beyond its value (`SeriesEntry.held_values`), and `HOLD_BLOCKED_PLAN`
is info only.

**The statistic.** At each pattern's answer, build the Jacobian column of each held path. One
Gauss-Newton step from the answer, with every free column refitted, gives how far that
pattern's data would move the held value. Divided by its esd, the step is the signed square
root of Rao's score statistic for one column. It needs one extra Jacobian column per held
path and no refit. `Refinement.suggest` (`refine.py`, WP-1050) already computes the
one-column gain this way: it projects the free columns out of the candidate column and the
residual (Frisch-Waugh-Lovell) and takes Δχ² = (j̃ᵀr̃)²/(j̃ᵀj̃). WP-1325's next-term test
generalises the same gain to k columns. Reuse that code rather than writing a second one, and
check the sign and the χ²_red scaling against a refit on a fixture where the held value is
known to be off.

**The rules that shape it.**
- Series rule 5 ([series.md § The rules](../milestones/series.md#the-rules)): a detectable
  failure mode is reported as a number in a field on every pattern, with no threshold, no
  diagnostic code and no action. A value nobody measured is `None`.
- DESIGN Rule 4, a new output: an agent can write the next call from it without a rerun, and
  an unmeasured value is `None`, never a default that reads as an answer.
- It is a new result field, so its **name is the maintainer's** to give (his trigger for a
  name on the main user surface with no standard term; the 2026-11-23 naming delegation
  covers the series declarations and the joint call only, `docs/rulings.md` § Delegations).
  Bring the name with the field built and measured.
- Its kind of ambiguity is the third (DESIGN Rule 1): whether a held calibration still fits
  depends on the experiment, so the package reports the number and stops.
- Tier: physics (the score statistic is a textbook test), with no constant of rietx's own.

## Non-goals

- Inflating a pattern's esds for the held calibration's error. That changes every held
  series' numbers and is a separate call.
- A threshold, a diagnostic code or an automatic release of the held parameter (series
  rule 5).
- The joint call: a common parameter there is refined, so it has esds of its own.

## Tasks

- [x] The statistic per held path per pattern, computed at the answer from one extra Jacobian
      column, reusing `suggest`'s projection. Verified against a one-step refit on a fixture
      with a known calibration error.
- [x] The field on the series result, `None` where nothing was held or the column could not
      be built. Named `held_shift_over_esd`, settled by Claude under Rule 5 *Conflicts* and
      *Convention*, checked blind (handover entry of 2026-12-08, the second).
- [x] Tests: the issue #1556 § 5 LaB₆ ramp, calibration held with a known error, the
      statistic's size across patterns; a series with nothing held gives `None`.
- [x] `help.py` entry, audit row, manual (`guides/series.md` beside the conditional-esd
      sentence) and the Theory tab's equation with its source.
- [x] Skill: the `references/series.md` row naming the field, or "none" and why.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_sequential.py tests/test_manual_api.py
.venv/bin/python -m sphinx -W -q -b html docs/docs docs/docs/_build/html
```

## References

- Issue #1556 § 5 (the measurement and the candidate).
- Rao, C. R. (1948), *Proceedings of the Cambridge Philosophical Society* 44,
  50-57: the score test.
- WP-1050 (`Refinement.suggest`, the one-column gain); WP-1325 (the k-column form).

## Handover log

- **2026-12-08** — (ghostshift runner) the field's name settled, WP closed. PR #2093.

  *Settled by Claude under Rule 5 Conflicts and Convention, checked blind.* The field keeps
  the name `held_shift_over_esd`. Rule 5 *Conflicts*: a name follows the term the literature
  and the IUCr dictionaries use. The number equals the first-cycle shift/esd by construction,
  and McCusker et al. 1999 §7 and the IUCr core item `_refine_ls.shift_over_su_max` name that
  quantity. Rule 5 *Convention*: rietx already spells it `Statistics.max_shift_over_esd`. A
  name the literature settles is Claude's to settle, since the naming trigger needs "no
  standard term". The earlier line here, "the name is the maintainer's", was Claude's own
  text and not a ruling. A `decision-check` agent, given the evidence and the options
  without the pick, agreed and called it clear. The alternatives were `held_pull`, particle
  physics' word, and `held_score`, since Rao's statistic is conventionally the unsigned
  square. This call was the batch's one-in-ten sample shown to the maintainer.

  *Done.* Task 2 ticked with these grounds; the WP closed and its narrative moved to the v1.14
  record; `main` merged in.

- **2026-12-08** — built and measured; the field's name waits on the maintainer (a
  ghostshift runner, PR #2093).

  A series that declares a parameter held now says, on every pattern, how many esds that
  pattern's data would move the held value if it were freed. The number is exact for one
  least-squares cycle: a real refit freeing the zero shift moved it by the predicted number
  of esds to within 0.03 %. On the synthetic LaB₆ ramp, a zero shift held 2×10⁻⁴° off reads
  −15 to −19 on all seven patterns, while held at the truth it reads −2.1 to +1.6. So a
  calibration that no longer fits is visible from one field without a rerun. The field is
  built under the working name `held_shift_over_esd`; the name is the maintainer's, and the
  brief below asks for it.

  *Done.* `optimize.statistics.one_parameter_shifts` (the signed step over its esd), sharing
  `one_parameter_gains`' projection through `_column_products` (gains bit-identical: same
  `num*num/denom`). `Refinement._probe_table`/`_probe_state` are `suggest`'s probe
  extracted, so `Refinement._held_shift_over_esd` scores the same state `suggest` does: each
  caller-held path unheld and freed alone in a probe table beside the free set, one
  Jacobian build, no solve. `SeriesEntry.held_shift_over_esd: dict[str, float | None] |
  None`, written in `_chain` beside `held_values` and renumbered the same way; a probe the
  model refuses (`ValueError`) leaves each held path in the model `None` with a warning and
  costs the pattern nothing (Rule 1), and any other exception raises. Tests: two identity
  tests in `test_suggest.py` (against explicit lstsq, both sides of the χ² cap; a dead and
  an absorbed column read `None`), five in `test_sequential.py` (the ramp held 2×10⁻⁴° off
  and at the truth, with JSON round trip and plots; the refit check, with a held cubic `b`
  reading `None`; a held wavelength beside a held cell; the refused and the raising probe;
  nothing held reads `None`). Help entry, audit row (tier 1,
  ambiguity 3), the guide's held block (`examples/guides/series.py`, asserted), the
  reference row, the Theory tab's `est-held-shift` equation, and one clause in the skill's
  held-parameter row.

  *Review* (`/code-review high --fix`, six findings). Applied: a held wavelength beside a
  held cell read `None` (the cell was freed first and `set_vary` declined the wavelength;
  freed first now, as `suggest` does, with a test); the keying claim (site DOFs are keys
  here and not in `held_values`); the fallback keyed holds absent from the model; `None`'s
  third reason, a failed measurement. Declined: skipping the probe after a stop (25-36 ms,
  and it would need its own `None` reading); the probe compiles at restraint weight 1, not
  the last stage's. That one is pre-existing in `suggest` and moves nothing unless a plan's
  last stage sets `restraint_weight_scale`; no open WP owns `suggest`, so it is recorded
  here for whoever next touches the probe.

  *Generality* (the `generality-review` judge, condensed). (1) The audit row, tier 1,
  ambiguity 3: **holds**; a tier-1 row goes to the maintainer beside the author's. (2a) The
  capped-χ² esd: **holds**; `lm._SHIFT_CHI2_CAP`'s row argues only from the stopping test
  and should name this second consumer. (2b) The fallback: **weak**, since it caught every
  `Exception`, recorded nothing and had no test. Answer: narrowed to `ValueError` (the class
  `attach_stationary_intervals` catches), a warning names the exception, and a test drives
  both the caught and the raising branch. (2c) The help and skill reading ("a unit or two"
  fits, "tens" means recalibrate): **weak**, since the noise floor grows with √χ²_red and a
  misfit elsewhere can project onto the held column. Answer: the help entry, guide and
  schema comment now say the scatter grows as √χ²_red and name the second cause; the skill
  clause names the field and defers to its help entry.

  *Measured* (`[dev]` venv, macOS arm64, machine shared with other runners). Predicted
  against a refit freeing the path, each read in the same esd convention, pattern 0 of the
  ramp: zero shift off by 0, 5e-5, 2e-4, 5e-4, 2e-3, −2e-3° → ratio 1.0000, 1.0000, 0.9999,
  0.9997, 0.9952, 0.9953; W off by 0, +10, +50, −30 % on pattern 2 → 1.0001, 0.9936, 0.9774,
  1.0051. The first convention tried, the reported esd (Bérar-Lelann factor, χ²_red
  uncapped), gave 1.0015 at the truth but 0.756 at 5e-4° and 0.27 at 2e-3°: the wrong held
  value's misfit raised χ²_red to 1.6 and 7.8 and widened the esd, so the number saturated
  near 30 while the true shift was 120 esds. Hence the shift test's esd (χ²_red at no more
  than 1, no Bérar-Lelann factor), which is also `Statistics.max_shift_over_esd`'s. The
  guide's ramp with the zero shift declared held reads −1.2, −1.28, 1.1, 1.35, −0.18, −2.03,
  −1.74, cells identical to the undeclared run. Cost: 25-36 ms per pattern beside a 540-606 ms
  cold staged fit (5-7 %), paid only where something is held.

  *Gates* (`[dev]` venv, macOS arm64, `origin/main` d53513d9b merged). Fast selection,
  through `serial.py`: 17334 passed, 497 skipped, 31 xfailed, 0 failed. The previous run
  had five failures, all this branch's: the GUI help-key fixture (regenerated; vitest 1176
  passed), the new Theory heading belonging to no feature (it joins `sequential_series`
  in `features.py`), and `reference/series.md` 216 characters over its 50000 cap (the new
  row and seven sentences elsewhere tightened, no fact dropped; 49985 now). Seven added
  tests take 3.84 s. ruff, ruff format and Vale (CI's steps) clean; Sphinx `-W` exit 0.

  *Gotchas.* The preset `series_sample_refine` holds the instrument by never freeing it, so
  `held_values` and this field are `None` under it (Context corrected in place). A held
  instrument Y reads `None` on the guide's ramp: the free sample Lorentzian strain absorbs
  its column, which is the "data cannot separate it" case. Each held path is scored alone
  with the other held paths still held, not jointly (WP-1325's k-column gain would be the
  joint form).

  *Settled by Claude* (for the maintainer's sample). (1) The esd convention, under Rule 5
  *Convention* and the measurement above: the shift test's esd, against the reported esd.
  (2) Scope is the caller's declared holds only, under the WP's Goal; scoring what a preset
  never frees would hand every preset reader a new field and is left for a WP if wanted.
  (3) A probe failure maps each held path to `None` rather than raising, under Rule 1's
  protection of finished work (`attach_stationary_intervals`' precedent). (4) Per-pattern
  placement on `SeriesEntry` beside `held_values`, under *Convention*. (5) One number per
  path, not also the shift in the parameter's units, since the held value is on
  `held_values` and the help text says what the number means. A blind `decision-check`
  agent, given the evidence and options without these picks, chose the same in all five
  (clear calls on 1, 2 and 4, leans on 3 and 5) and named no trigger.

  **The decision for the maintainer: the field's name.** It goes to him because it names a
  new field on the series result, and the 2026-11-23 naming delegation covers only the
  series declarations and the joint call (`docs/rulings.md` § Delegations). The number is
  exactly the shift/esd of the first least-squares cycle of a fit that frees the held
  parameter. rietx already reports that quantity for free parameters as
  `Statistics.max_shift_over_esd`, with the same esd (McCusker et al. 1999 §7; the IUCr core
  dictionary's `_refine_ls.shift_over_su_max`, checked). Options, each read as
  `entry.<name>["instrument.zero_shift"]`: `held_shift_over_esd` (built; the field's own
  term in rietx's spelling); `held_pull` (particle physics' word for a nuisance parameter's
  (fitted − nominal)/σ, which issue #1556's reporter used, and no crystallographer's);
  `held_score` (Rao's statistic is conventionally the unsigned square, a χ²₁, so the name
  invites the wrong reading). Recommendation, a clear call: `held_shift_over_esd`, because the
  number equals shift/esd by construction and rietx already spells that term. What would flip
  it: a ruling that a parameter that was not refined must not borrow a convergence term.

  *Next:* the maintainer names the field. If he keeps the working name, tick task 2 with
  his words and close the WP. If he renames it, the rename touches `SeriesEntry`, `help.py`,
  `_audit.py`, the reference row, the guide, the theory paragraph, the skill row and three
  tests (`grep -rn held_shift_over_esd`).

- **2026-12-05** — created (a ghostshift runner, closing WP-2301). The maintainer ruled
  "own WP on held parameter" on WP-2301's open call (issue #1556 § 5). No open WP owns it:
  WP-2300 and WP-2301, the two that carried the question, are closed, and WP-1050 and WP-1325,
  which hold the score machinery, closed earlier. Facts above checked on `4cb936409`.

  *Next:* build the statistic and measure it on the LaB₆ ramp, then bring the field's name to
  the maintainer.
