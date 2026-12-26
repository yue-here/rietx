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
- [x] `RefinedParameter.start`, and the largest change of each phase's cell in `summary()`.
- [ ] The maintainer rules on the default. Then `approved=` goes on the audit row of
      `StageResult.first_phase`; `tests/test_audit_table.py` is red until it does.
- [ ] The maintainer rules on the names `one_phase_first`, `first_phase` and `start`.

## Decisions

Proposed by Claude, 2026-12-26. The default waits on the maintainer. The `decision-check` saw the
tree with the picks in it, so it was not blind. It asked for the audit row at tier 2, for
`pawley_default` left alone, and for softer wording, and all three were taken.

**The design.** The stage solves each visible phase's cell alone from one start on one compile,
starts from the solve with the lowest χ², and then frees every cell as before. With one phase to
choose from, the fit is the plain one bit for bit. A held cell, or one the stage does not free, is
not a candidate.

Measured on Windows x86-64, planted laboratory patterns, 22 pairs and two presets. *Wrong* is a
weak phase's cell over 0.2 % off or a strong one's over 0.1 %.

| planted | start | before | after |
|---|---|---|---|
| 2 wt% | strong cell off 0.3, 0.5, 1 % | 29 of 528 | 1 of 528 |
| 2 wt% | strong cell off, 8 finer offsets, `mccusker_default` | 17 of 352 | 1 of 352 |
| 1 wt% | strong cell off, 8 finer offsets, `mccusker_default` | 24 of 352 | 0 of 352 |
| 2 wt% | weak cell off | 14 of 176 | 14 of 176 |
| 2 wt% | both off, four seeds | 32 of 440 | 39 of 440 |
| 5 wt% | strong cell off | 4 of 264 | 0 of 264 |
| 10 wt% | strong cell off | 1 of 264 | 0 of 264 |
| 30 wt% | strong cell off | 12 of 264 | 12 of 264 |
| 30 wt% | both off | 2 of 88 | 0 of 88 |
| three phases, three compositions | strongest off, or all off | 10 of 108 | 3 of 108 |
| 2 wt%, 0.7 Å capillary | strong cell off | 2 of 36 | 0 of 36 |
| 2 wt%, Le Bail | strong cell off | 5 of 24 | 2 of 24 |
| 2 to 30 wt%, Pawley | strong cell off | 0 of 72 | 0 of 72 |
| CPD-1a to 1h, 2 and 4, real | corundum off 0.2 to 1 %, 14 offsets | 1 of 140 | 1 of 140 |

- **Both cells off is no better.** With the 12 capillary fits, of 452 the wrong fits with no code
  on the phase fell from 12 to 1, and those with `PHASE_UNCONSTRAINED` rose from 21 to 40. Eight
  fits became right and 16 became unseen (sign test p = 0.15).
- **The real capture.** CPD-1c with corundum 0.6 % long ends at 0.17 wt% fluorite for 1.36 weighed.
  It is right with the option, and it is a test.
- **Two fits get worse.** CPD-4 with corundum 1 % short, and fluorapatite with 2 % quartz at −1 %.
  The strong phase is too far off to lower χ² alone, a weaker phase leads, and it takes the lines.
  CPD-4 ends at corundum 17 for 50 wt%, GoF 5.06 for 2.82, with `RESOLUTION_UNCONSTRAINED`.
- **Time.** Between 3 and 14 % more, and 15 to 40 % more for a Le Bail plan.

**Rejected, each measured.**
- One more stage for the largest phase by calculated intensity: it can pick the wrong phase, since
  a strong phase 1 % off fits a small scale. PbSO4 with 2 % quartz was lost that way.
- Descending order, one stage each: no better on three phases (3 and 4 wrong), and a stage each.
- Weak phases held until the widths are free: no better, and more iterations.
- The lowest χ² and the largest intensity must agree: fluorapatite is right, CPD-4 is not, and
  PbSO4 with 2 % quartz at −1 % stays wrong as before. It takes 8 to 20 % longer than the shipped
  rule.

**The runner-up, for the maintainer.** The stage also runs from its own start, and the lead is kept
only where it ends no higher. CPD-4 is then right (0 of 56 real fits wrong on four mixtures, 1 with
the shipped rule), and the fluorapatite stays wrong (1 of 352). It takes 33 % longer than the
shipped rule on the planted pairs and 69 % on the real mixtures.

**The sentence.** `summary(deliverable="qpa")` prints the largest change of each phase's cell since
the call began. It sets no threshold. A refit starts from the last answer, so it reads near zero.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_one_phase_first.py tests/test_acceptance_qpa_roundrobin.py -n auto --dist loadgroup
```

`docs/wp/2426-batch/` holds the scripts. `REC=<dir> python grid.py 0 220` takes about a minute and
gives one pair of the grid, and `table.py <dir>` counts what a directory holds.

## Handover log

### 2026-12-26

Built and measured on `ahead-major-first`, on top of stack 23. The default waits on the maintainer.
No acceptance number moved in the 33 files run with their slow rows. One text golden gained the new
sentence (`nac_termination_golden.txt`). `test_history_step_findings.py`'s held-phase test names
the plain cell stage, because it needs the landing that stage gives.
