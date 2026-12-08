# WP-2336 — A held parameter says how far each pattern would move it

Milestone: series · Status: 🔄 2026-12-08 — claimed by ghostshift runner
Depends on: 2300 (the held declaration, shipped); 2301 soft (the preset that holds a calibration)
Priority: P3 2026-12-05 — a report beside an esd the docs already call conditional; refining the parameter is the workaround, and the field's name waits on the maintainer

## Goal

A series that holds a parameter reports, on every pattern, how many esds that pattern's data
would push the held value if it were freed. The number sits on the series result with no
threshold, so a user can see when a held calibration no longer fits a pattern.

## Context

**The ruling.** On 2026-12-05 the maintainer answered WP-2301's open call with "own WP on
held parameter". This is that WP. It cites issue #1556 § 5, which asked the question.

**Why the number is needed.** A series can hold a parameter on every pattern through
`rx.Declaration(held=[...])` (WP-2300, PR #2032), and the preset `series_sample_refine`
holds a calibrated zero shift and profile this way (WP-2301, PR #2036). Each pattern's esds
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
- [ ] The field on the series result, `None` where nothing was held or the column could not
      be built. Its name from the maintainer, recorded here with his words.
- [x] Tests: the issue #1556 § 5 LaB₆ ramp, calibration held with a known error, the
      statistic's size across patterns; a series with nothing held gives `None`.
- [ ] `help.py` entry, audit row, manual (`guides/series.md` beside the conditional-esd
      sentence) and the Theory tab's equation with its source.
- [ ] Skill: the `references/series.md` row naming the field, or "none" and why.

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

- **2026-12-05** — created (a ghostshift runner, closing WP-2301). The maintainer ruled
  "own WP on held parameter" on WP-2301's open call (issue #1556 § 5). No open WP owns it:
  WP-2300 and WP-2301, the two that carried the question, are closed, and WP-1050 and WP-1325,
  which hold the score machinery, closed earlier. Facts above checked on `4cb936409`.

  *Next:* build the statistic and measure it on the LaB₆ ramp, then bring the field's name to
  the maintainer.
