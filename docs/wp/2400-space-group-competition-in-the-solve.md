# WP-2400 — space-group competition in the solve (S9)

Milestone: unscheduled · Status: ⬜
Track: Data and metadata in, a structure out
Depends on: 1997 (the solve's public entry point and #2076's lowest-common-list fix); 2346 soft (the descent audit, the nested half of #677 item 7)
Priority: P4 2026-12-20 — P3 by its row (a workaround covers it: solve each candidate group in its own run and compare by hand), down a rung: nothing can start until WP-1997's entry point lands and #677's open questions 1 and 3-5 are ruled

## Goal

A direct-space solve given several candidate space groups solves them in competition on one
cost and reports which the data separate. A structure grade of `high` then means the group was
competed, not "high, given this group".

## Context

Issue #677 holds the whole design; read it first. It is S9 of the structure-solution cut in
#562 (chunks S0-S9, WP-1515). In brief:

- **Candidates** come from the extinction screen: every unrefuted extinction class the data do
  not separate from the leading one. Members are deduplicated to distinct groups, and only the
  maximal member of each class is solved from scratch (#677 items 1-2).
- **One cost for every candidate** (#677 item 3, amended 2026-12-08 under #2076): the quadratic
  form is built once on the candidates' lowest common reflection list. A candidate the list
  cannot hold is refused by name. Per-group Le Bail floors are never compared (item 4).
- **The ranking statistic is settled**: ΔBIC at the winner's own N/f² with a tie of 6
  (`SOLVE_TIE_DELTA_BIC`). Settled by Claude on 2026-12-08 and checked blind; recorded in
  WP-2346 § Context. It replaces #677 item 5's N_clump with a tie of 10.
- **Verdicts and the report** (#677 items 6 and 10): a beaten leader is demoted with its rival
  named; leaders within the tie carry an unresolved verdict that names the reflections that
  would decide it; each candidate carries `space_group_confidence`, and `best_or_none()`
  returns a structure only for a competed group.
- **Budget** (#677 item 9): at most 3 classes and 6 groups, past which the result says the
  candidates were truncated.
- **The extraction retry** (#677 § Extraction is part of the entry point): rerun an
  unconverged extraction once before refusing it.
- **The acceptance table** (#677 § Acceptance against a reference model): four outcomes for a
  solve compared with a reference model. This is S8's scoring half.
- Seams on `main`: `SolveCost` (`src/rietx/solve/cost.py`), whose `from_model` builds the
  orbit layout whenever it gets a `group`, unread until this WP exists (WP-1997's 2026-12-06
  entry); `subgroups.maximal(group)` (`crystallography/representation/subgroups.py`) for the
  maximal members.

**Who decides.** Structure solution is not delegated to the contributor, so its open calls
are the maintainer's: #677's open question 1 (the caveat and field names, new public names),
3 (the bounds), 4 (the outcome partition) and 5 (the retry trigger). Questions 3 and 5 set
thresholded verdicts, a trigger in `docs/rulings.md` § Triggers. The statistic (question 2)
and the radii (question 6) are settled.

### Inherited

## Non-goals

- Symmetry descent from a parent solution, nested groups only: WP-2346.
- Upward merging, preferred orientation and Z′ (WP-1997 § Non-goals).
- A full posterior over extinction symbols: v2+.
- A derivative lattice with a different cell (#677 item 1's out-of-scope case).

## Tasks

- [ ] Rulings on #677's open questions 1 and 3-5, recorded here as `Decided YYYY-MM-DD: …`
- [ ] Candidates from the screen, deduplicated to groups, maximal members picked (#677 items 1-2)
- [ ] The race on one cost over the lowest common list, with the leaders ranked by ΔBIC at N/f², tie 6
- [ ] Verdicts, `space_group_confidence` and the competition table on the result; `best_or_none()` gated on a competed group
- [ ] The extraction retry at the entry point
- [ ] The acceptance-outcome table (S8's scoring half)
- [ ] Tests: #677's synthetic acceptance (Imma against Immm in a generic and an orthohexagonal cell; a centrosymmetric/polar pair that merges; a mutant using the raw channel count fails) + obs/calc/diff PNGs to `tests/output/`
- [ ] Skill: a reference row for `space_group_confidence` and the unresolved verdict, since an agent reads them before quoting a group

## Acceptance

#677's synthetic cases pass: in the orthohexagonal cell, where the screen abstains, the right
group wins by ΔBIC above the tie, and a same-class pair merges.

```sh
.venv/bin/python -m pytest tests/test_solve_space_group_race.py -q
.venv/bin/python -m ruff check src tests examples
```

## References

- David (2004), *J. Appl. Cryst.* 37, 621: the correlated-intensity cost and N_clump (#677 item 5 cites its eqs 20-22).
- Kass, R. E. & Raftery, A. E. (1995). *J. Am. Stat. Assoc.* 90, 773-795 (the ΔBIC bands).
- Issues #677, #562, #2076; WP-1997, WP-2346, WP-1515.

## Handover log

- **2026-12-20** — created, from the 2026-12-20 issue triage (issue #677). Checked against the
  tree at `286820c77`: none of `space_group_not_competed`, `space_group_confidence` or a
  multi-group race exists under `src/`, and `solve/cost.py` still refuses an unconverged
  extraction. No open WP owns it: WP-1997 and WP-2342 fence S9 out in their Non-goals, and
  WP-2346 fences out everything but the nested descent. Filed now rather than "when cut"
  (WP-1997's 2026-12-06 entry), because the issue-review skill files a WP wherever no open WP
  owns the work; settled by Claude under that rule and checked blind. Next: the maintainer's
  rulings on #677's open questions 1 and 3-5.
