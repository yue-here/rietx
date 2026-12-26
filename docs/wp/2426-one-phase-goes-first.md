# WP-2426 — A mixture's weak phase does not take the strong phase's lines

Milestone: unscheduled · Status: 🔄 2026-12-26
Track: What fires, and what stays silent
Depends on: —
Priority: P2 2026-12-26 — a weak phase's fraction can be wrong by half or more with no code

## Goal

A preset fits a mixture whose strongest phase has a starting cell 0.3 to 1 % off without losing a
weak phase whose cell was right. A result says how far each cell moved.

## Context

The eighth hunt for wrong numbers (2026-12-26, finding F1) planted 2 wt% minor phases. Every preset
freed all the cells in one stage. The strong phase's lines were then unexplained, and the weak
phase's cell walked onto them. The fit could end with a small GoF and no code on the phase.

WP-2080 (issue #1214) is the same mechanism along a series. Its ruling (2026-11-16) fences an
automatic retry on a GoF ratio, and says nothing on the order of phases inside one fit. No ruling
in `docs/rulings.md` and no staging WP does either. `docs/practice.md` § Which phase of a mixture
goes first holds the survey.

A warm refit collapses to one stage (WP-2002), so a series past its first pattern is unchanged.

## Tasks

- [x] `Stage.one_phase_first`, on the `cell` stage of every preset but `pawley_default`.
      `StageResult.first_phase` records the phase.
- [x] `RefinedParameter.start`, a field that prints nowhere.
- [ ] The maintainer rules on the default. Then `approved=` goes on the audit row of
      `StageResult.first_phase`; `tests/test_audit_table.py` is red until it does.
- [ ] The maintainer rules on the names `one_phase_first`, `first_phase` and `start`.

## Decisions

Built by Claude, 2026-12-26. The default waits on the maintainer. The first round built A, and a
blind check preferred B, so B is what ships here.

**The design (B).** The stage runs as it would without the option. Where that moved a line further
than the line's own FWHM, the stage runs a second time on a copy of the fit. The second run tries
each phase's cell alone, starts from the one with the lowest χ², and frees every
cell from there. It is kept where both runs ended with the same free set and its χ² is lower. Both
ends are read on the same channels and σ (`forward.windows_over`). Where the plain run is kept the
fit is the plain one bit for bit, and `first_phase` is `None`.

**What the χ² comparison is.** It ranks two starts of one model, on one data set, with one free
set. A multi-start search does the same. The rule against an Rwp comparison as evidence is about
choosing a correction, a default or an action. The evidence for this default is the count of cells
that ended off their known values, below, and no χ² enters it on the planted patterns.

Measured on Windows x86-64. A is the first round's version: the same choice of phase, with no
plain run beside it. *Wrong* is a weak phase's cell over 0.2 % off or a strong one's over 0.1 %. On
the real mixtures the test is the weight fractions. Every start of a mixture gives one set of
fractions, except the fits counted wrong, and those are further from the weighed composition.

| planted | start | today | A | B |
|---|---|---|---|---|
| 1 wt% | strong cell off, 8 offsets | 24 of 352 | 0 | 0 |
| 2 wt% | strong cell off 0.3, 0.5, 1 % | 29 of 528 | 1 | 1 |
| 2 wt% | strong cell off, 8 offsets | 17 of 352 | 1 | 1 |
| 5 wt% | strong cell off | 4 of 264 | 0 | 0 |
| 10 wt% | strong cell off | 1 of 264 | 0 | 0 |
| 30 wt% | strong cell off | 12 of 264 | 12 | 12 |
| 2 wt% | weak cell off | 14 of 176 | 14 | 14 |
| 2 wt% | both off, four seeds | 32 of 440 | 39 | 24 |
| 30 wt% | both off | 2 of 88 | 0 | 0 |
| three phases, three compositions | strongest off, or all off | 10 of 108 | 3 | 3 |
| 2 wt%, 0.7 Å capillary | strong cell off | 2 of 36 | 0 | 0 |
| 2 wt%, Le Bail | strong cell off | 5 of 24 | 2 | 1 |
| 2 to 30 wt%, Pawley, not asked for | strong cell off | 0 of 72 | 0 | 0 |
| CPD-1a to 1h, 2 and 4, real | corundum off 0.2 to 1 %, 14 offsets | 1 of 140 | 1 | 0 |
| every set above | right starting cells | 0 of 292 | 0 | 0 |

The counts in the B column come from runs without the gate, with the gate applied to the record.
The final code was then run on 1 300 of the 4 122 fits, among them every fit wrong under any column,
every real one and every Le Bail one. No verdict changed. 19 fits moved, each to today's answer,
because the gate now skips them.

- **The real capture.** CPD-1c with corundum 0.6 % long ends at 0.17 wt% fluorite for 1.36 weighed.
  It is right with B, and it is a test.
- **What A lost and B keeps.** CPD-4 with corundum 1 % short: a weaker phase leads under A and takes
  corundum's lines, GoF 5.06 for 2.82. B keeps the plain run. That answer is the one a right start
  gives, corundum 75 for 50 weighed: CPD-4 is the round robin's microabsorption mixture.
- **The one fit B loses.** Fluorapatite with 2 % quartz, fluorapatite's cell 1 % short. At the cell
  stage the second run is far lower (χ² 7 591 for 793 024), and the plain run recovers in a later
  stage. It ends at GoF 1.249 for 0.995.
- **Le Bail.** Of 126 fits 73 end more than 1 % lower in GoF with B and 6 end higher, the worst at 2.309 for
  1.822. The strong cell's start is 0.3 to 0.5 % off in all 6.
- **Time.** Paired runs of 316 planted fits, B over today: 33 % more with a cell off and nothing with right
  cells. A took 4 % and 15 %. Le Bail with a cell off takes 51 % more (A 46 %), and the real
  mixtures about 67 %.

**When the second run is made.** One FWHM is the separation at which two equal peaks are told
apart, so a line that moved less is on the peak it started on. McCusker et al. (1999) ask that the
observed and calculated positions "match well" before the profile is refined and give no number.
With no gate the wrong counts are the same, and right starts pay 16 to 35 %. The smallest shift of
a repaired fit is 1.96 FWHM, the next 3.54. A further 448 fits with small offsets (0.05 to 0.2 %,
capillary 0.01 to 0.07 %) hold none that the gate skipped and that ended elsewhere. It is
*(Chosen: WP-2426, 2026-12-26 — the FWHM as the resolution of two peaks)*.

**Tried to save time.**
- Trying alone only the phases whose lines moved: 24 % fewer trials, and the phase that led was one
  of them in 99 of 99 repairs. Rejected on the blind check's reason: a strong phase that stays put
  while a weak one takes its lines is the start wanted, and this would drop it.
- A cap on the trials' iterations: at 4 it moved 6 fits of 60 by over 1 % in GoF and at 8 one, and
  either saves 7 %. Rejected.
- The pair only where two phases' lines overlap: at the right cells, 43 of 44 patterns (22 pairs, two
  geometries) already have lines of both phases within one FWHM, so it would save nothing. Rejected.
- Skipping the plain run needs its end, which nothing gives without running it.

**The same free set.** A phase the data stop seeing is held, so two runs can end with different
sets, and the freer one is lower for nothing. That happened in 31 of 1 262 comparisons, and no
repair needed it.

**Joint fits.** The choice is made before the stage, on copies and one compile, because the joint
stage has no function to run twice. It therefore compares one solve each, before the holds and cell
resets, where the single fit compares two whole stages. On two-pattern fits with the strong cell
off, the option repaired both of three phases and of a second pattern that holds none of the weak
phase: of 8 fits, 3 ended wrong today and none with it. Its two right starts are bit for bit the same.

**Rejected in the first round, each measured.**
- One more stage for the largest phase by calculated intensity: it can pick the wrong phase, since
  a strong phase 1 % off fits a small scale. PbSO4 with 2 % quartz was lost that way.
- Descending order, one stage each: no better on three phases (3 and 4 wrong), and a stage each.
- Weak phases held until the widths are free: no better, and more iterations.

**The change of each cell is a field and prints nowhere.** The first round printed it in
`summary(deliverable="qpa")`. The maintainer's rulings settle it: "Attention is a cost. A number is
a record field" (2026-10-23), and a number goes in a field and "prints nowhere new" (2026-11-21).
`docs/docs/guides/qpa.md` says how to read it.

**The blind check.** A `decision-check` read the evidence on a tree without the change, and never saw
the picks. It agreed on the gate, the strict comparison with one free set, the uncapped trials, the
field that prints nowhere and the joint fit. It differed on which phases are tried alone, and its
pick was taken. It asked for the real mixtures to be judged on weight fractions, for two more joint
cases, and for the reading of the Rwp rule above to go to the maintainer, since WP-2080 (issue
#1214) cited that rule against a retry on a GoF ratio. All three were done. It would also record
that a second run was made and lost. `first_phase` stays `None` there, because the answer started
from no one phase, and that is what the field says.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_one_phase_first.py tests/test_acceptance_qpa_roundrobin.py -n auto --dist loadgroup
```

`docs/wp/2426-batch/` holds the scripts. `REC=<dir> python grid.py 0 220` takes about a minute and
gives one pair of the grid, and `table.py <dir>` counts what a directory holds. The arms are `base`
(today), `one-gain` (A, as a stage of its own) and `real` (what ships).

## Handover log

### 2026-12-26

A built and measured on `ahead-major-first`, on top of stack 23, then replaced by B on
`ahead-major-first-2`. The default waits on the maintainer, and `test_audit_table.py` is red until
the audit row has a date.
The 33 strategy, preset, series, joint and acceptance files pass with their slow rows (2 147 passed,
4 xfailed, `[dev]`, Windows x86-64), and no acceptance number moved. The history test the first
round had to change is back to its text on the base branch. The printed output is unchanged.
