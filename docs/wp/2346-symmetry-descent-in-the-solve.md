# WP-2346 — symmetry descent in the solve, from a parent solution

Milestone: unscheduled · Status: ⬜
Track: Data and metadata in, a structure out
Depends on: 1997 (#2076's fix: a cost whose reflection list holds every candidate)
Priority: P4 2026-12-08 — P3 by its row (a workaround covers it: refine a child by WP-1419's candidate route, or build it by hand, from the solved parent), down a rung: nothing can start until #2076's list fix lands in WP-1997 and #677's comparison statistic is ruled

## Goal

From a solved parent, the solve proposes each lower-symmetry child, polished
from the parent's answer rather than searched from scratch, and prefers a
child only when it beats the parent by the comparison statistic's margin.
On the parent's own data no lowering is preferred.

## Context

From issue #2086 (mustachefeeling, 2026-12-08), a proposal with a measurement
and no code in the repo (the reporter ran a script outside it). It is #677's
item 7, the descent, with the mode amplitudes added.

**Checked against the tree at `9b9880b64`** (the issue measured
`be05e4760`).

- A subgroup is reached today only through `composition=` in that group,
  searched from scratch, and the enumeration is refused above
  `MAX_SITE_ASSIGNMENTS` (20 000, `crystallography/site_classes.py`). Run
  here for Sr₈Ti₈O₂₄ (a 2×2×2 perovskite cell): 245 assignments in Pm-3m,
  2.74 × 10⁷ in P4/m, 1.8 × 10⁹ in P4/mmm, 6.28 × 10¹⁵ in Pmmm, as the issue
  states.
- A child is scored on the cost's own reflection list, which cannot hold it
  (#2076, folded into WP-1997 with its fix).
- `_answer_order` (`solve/workflow.py`) ranks every candidate by χ²_data
  alone. A child contains every parent structure, so it ties or wins on χ²,
  and a χ²-only descent always lowers the symmetry.
- `subgroups.maximal` (`crystallography/representation/subgroups.py`, PR
  #1189) gives each maximal subgroup with its setting change in exact
  arithmetic; `distortion_candidates`
  (`crystallography/magnetic/isotropy.py`) gives a parent's displacive
  isotropy children at a k. The magnetic solve's descent audit,
  `MAGNETIC_SUBGROUP_PREFERRED` (`strategy/magnetic.py`), is the pattern
  #677 item 7 names.

No open WP owns it: WP-1997 fences space-group competition (S9, #677) out,
no S9 WP has been cut, and WP-1419 refines a child on its mode amplitudes but
searches nothing.

**The proposal.** (1) Each maximal child held by the cell is polished from
the parent's answer plus a small symmetry-breaking perturbation (#677 item 7).
(2) For the parent's isotropy children, the search coordinates are the mode
amplitudes, started at and near zero. (3) Each child is compared with the
parent by the statistic of #677's open question 2, and preferred only when it
wins by that margin; otherwise the descent is reported as not supported. The
reporter's options: status quo; (a) step 1 only; (b) steps 1 and 2; and for
the verdict, χ² order or #677's statistic.

**His measurement**: simulated CW-neutron patterns (1.54 Å, Poisson noise),
costs on a P1 list, 8 seeds per row, verdict by ΔBIC against the parent under
both conventions compared on #677. SrTiO₃-type Pm-3m → I4/mcm (an R-point
octahedral tilt of 0.30 Å) and a P2₁/c toy → P-1 (0.15 Å along one Γ mode):
the true child first in 8/8 on child data; no lowering preferred on parent
data in 8/8 and 7/8 (tilt) and 8/8 and 8/8 (toy). Amplitudes recovered at
0.296-0.306 Å and 0.141-0.157 Å. The one lowering preferred on parent data was
a 0.08 Å mode inside its convention's tie. χ² order alone preferred a lowering
in 16 of 16 parent-data seeds.

**Why the verdict matters.** A mode search is known to favour too low a
symmetry: inactive modes take small correlated amplitudes, whose inclusion
gives a distortion symmetry that is too low (Kerman et al. 2012, *Acta Cryst.*
A68, 222, § 4). So every test carries a parent-data arm, and no child is
preferred on χ² alone (Rule 1: the data rank the children, and a pick needs a
margin every competent refiner accepts).

**Open, for the session that starts this WP.**

- The verdict's statistic and tie are #677's open question 2, put to the
  maintainer on 2026-10-05 and never ruled by him. On 2026-12-08 the reporter proposed
  on #677 the convention the package already has, ΔBIC at the winner's own
  N/f² with a tie of 6 (`SOLVE_TIE_DELTA_BIC`), measured against N_clump with
  a tie of 10 on two pairs where the two ranked alike in 31 of 32 seeds.
  **Settled by Claude on 2026-12-08** under the maintainer's 2026-11-07 rule that a measured draw is decided by rietx convention (Rule 5 *Convention*): the ranking is ΔBIC at the winner's own N/f² with a tie of 6 (`SOLVE_TIE_DELTA_BIC`, Kass & Raftery 1995's "strong" band). Checked blind by the `decision-check` agent, which agreed (a clear call). The alternatives were N_clump with a tie of 10, or bringing it to him. The tier-3 approval of the constant at its new seat comes with the WP that builds it, so the 2026-10-19 approval for the magnetic solve is not widened. His comment's limit holds
  for the verdict text: a ranking that prefers the parent reads "these data do
  not support the extra freedom", never "there is no distortion".
- Who decides step 2. Distortion modes are delegated to the reporter
  (`docs/rulings.md` § Triggers, 2026-11-21), and the solver is not. Whether
  that delegation covers the solver's use of mode amplitudes is not stated,
  and widening a ruling goes to the maintainer.

### Inherited

## Non-goals

- Competition between non-nested groups (the rest of S9, #677's items 1-6).
- Upward merging (#677 item 7's upward direction).
- A child the cost's list cannot hold: refused by name under #2076's fix.

## Tasks

- [ ] Step 1: each maximal child held by the cell, polished from the parent's
      answer plus a symmetry-breaking perturbation, on a cost whose list holds
      every candidate
- [ ] The verdict, on #677's statistic once ruled; the parent-preferred text
      states what the data do not support
- [ ] Step 2, once its decider is named: the isotropy children searched on
      their mode amplitudes, started at and near zero
- [ ] Tests: a simulated child with stated mode amplitudes ranks first and
      its amplitudes are recovered within a stated tolerance; on the parent's
      own data no lowering is preferred; a child the list cannot hold is
      refused by name; no child is preferred on χ² alone
- [ ] Skill: none while `solve_structure` is unexported; then a row in the
      solver's reference naming the descent and its verdict

## Acceptance

The issue's acceptance arms pass as tests.

```sh
.venv/bin/python -m pytest tests/test_solve_engine.py -q
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

## References

- Issue #2086; #677 (item 7 and open question 2); #2076 (the list); #562.
- Kerman, S. et al. (2012). *Acta Cryst.* A68, 222-234,
  doi:10.1107/S0108767311046241 (as the issue cites it; not read here).
- WP-1997 (the solver on main), WP-1419 (a child refined on its mode
  amplitudes), WP-1919 (maximal subgroups).

## Handover log

- **2026-12-08** — created, from the 2026-12-08 second issue triage (issue
  #2086). Checked against the tree at `9b9880b64`: the assignment counts
  reproduce; `_answer_order` ranks by χ²_data alone; `maximal` and
  `distortion_candidates` exist. No open WP owns it: WP-1997 fences S9 out and
  no S9 WP exists; WP-1419 refines rather than searches. Rated down a rung
  while #2076's fix and #677's statistic are outstanding. Next: wait for
  both, then step 1.
