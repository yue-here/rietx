# WP-2344 — the d below which reflections stop being separable, reported beside an extraction

Milestone: unscheduled · Status: ⬜
Track: Render what the fit already knows
Depends on: — (1997 soft: the `SolveCost` it would also report on)
Priority: P3 2026-12-08 — a report over quantities the fit already computes; today a user works the d out by hand from the profile widths

## Goal

A Pawley or Le Bail result and a `SolveCost` carry, per pattern, a table of
how separable the reflections are in bins of d. It never cuts data, and no
fitted number changes.

## Context

From issue #2078 (mustachefeeling, 2026-12-07), a proposal with no code.

**Checked against the tree at `be05e4760`.** Nothing reports where overlap
sets in. `SolveCost.from_pawley` (`solve/cost.py`) and the cost's `records`
exist where the issue names them.

**The package already computes the literature's statistic.**
`optimize.statistics.effective_observations` is Altomare et al. (1995),
*J. Appl. Cryst.* 28, 738-744: per reflection, the fraction of its area on
which it is the strongest of the reflections overlapping it (1 alone, 0 for
the weaker of an exactly coincident pair), summed to `M_ind` and reported as
`RefinementResult`'s `n_effective_observations`. The issue proposes a new
statistic instead: per reflection, the count of distinct neighbours within
half the local FWHM, binned by d, with coincidences counted apart. Rule 5's
*Conflicts* clause says a number follows the literature's term, so the first
choice is the Altomare per-reflection fraction binned by d, the issue's count
a departure that must name what the fraction gets wrong. Exact coincidences
are where the two differ: Altomare counts the weaker of a coincident pair as
0, and the issue excludes them, since no resolution separates them.

**A thresholded summary is a trigger.** The issue's single "separable d" is
the largest d at which a bin's mean crosses a threshold (a mean neighbour
count of one). A verdict on a tuned threshold over a fit quantity goes to Yue
(`docs/rulings.md` § Triggers, 2026-11-16), and his expectation is a field the
caller reads. So the per-bin table is the output, and any single d comes to
him with the threshold's source.

**Not a cutoff.** A default d_min for the solve comes only if a measurement
shows the solve degrades when low-d data are kept (the issue's own fence).

### Inherited

## Non-goals

- A d_min default or any data cut.
- The indexing path's own separability codes (`PEAK_NOT_SEPARABLE` and kin).

## Tasks

- [ ] The per-reflection Altomare fraction exposed beside `M_ind`, and binned
      by d; or, if it fails the issue's acceptance, the measured reason to depart
- [ ] The table on a Pawley and a Le Bail result and on a `SolveCost`
- [ ] Tests: the table equals a brute-force computation over the reflection
      list on a public pattern; a simulated small cell with narrow peaks shows
      no overlap in any bin; every fitted number is identical with and without
      the report
- [ ] Skill: a reference row naming the field, for judging a solve or an
      extraction

## Acceptance

The issue's three acceptance arms pass as tests.

```sh
.venv/bin/python -m pytest tests/test_data_support.py -q
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

## References

- Issue #2078. Altomare, A., Cascarano, G., Giacovazzo, C., Guagliardi, A.,
  Moliterni, A. G. G., Burla, M. C. & Polidori, G. (1995), *J. Appl. Cryst.*
  28, 738-744.
- WP-1071 (the observation count), WP-1997 (the solve cost).

## Handover log

- **2026-12-20** — the decision funnel on PR #2116 (a ghostshift runner, docs only, PR #2432).
  The three helpers behind `DataSupport.shells` become private:
  `optimize.statistics.effective_fractions`, `effective_shells` and the constant
  `DATA_SUPPORT_SHELLS` (which keeps its audit row, as private constants do). *Settled by
  Claude under DESIGN-RULES Rule 5, Direction* ("nothing is built before a case needs it"): no
  caller outside the package uses them, and private helpers are the module's shape (for
  example `_effective_from_census`). A blind `decision-check` agent picked the same, a clear
  call. Alternatives: keep all three public (each name then needs Yue's ruling, 2026-12-02);
  keep only the constant public. *Still with Yue:* the class name `DataSupportShell`. On the
  rebase the schema note moves from 0.63 to 0.64, since 1.14.0 shipped 0.63.

- **2026-12-08** — created, from the 2026-12-08 issue triage (issue #2078).
  Checked against the tree at `be05e4760`: no surface reports where overlap
  sets in, and `effective_observations` already holds the Altomare (1995)
  per-reflection fraction this would bin. No open WP owns it: WP-1071, which
  built the count, is closed, and WP-1997's tasks are the solver's machinery.
  Next: the first task, measured against the issue's brute-force count.
