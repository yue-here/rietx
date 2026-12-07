# WP-1453 — both directions name the lower cost

Milestone: unscheduled · Status: 🔄 2026-12-06 — option 1 (`SeriesResult.direction_costs`), its test and the skill paragraph merged in PR #1926; option 2 waits on the joint ruling with #1402's B2
Track: A long run is not one fit
Depends on: — (1420 soft: its fixture may serve this one)
Priority: P3 2026-12-06 — tier kept: option 1 shipped in PR #1926, and what remains, option 2, waits on the maintainer's joint ruling with #1402's B2

## Goal

When the forward and backward chains disagree, the series result says, per
pattern, which pass reached the lower cost. A caller can ask for the better
one.

## Context

**What the package does now** *(superseded in part, 2026-11-16, checked
against the tree at `bc77a934e`: WP-2003 removed `SEQUENTIAL_PATH_DEPENDENT`
and its 3σ bar).* `direction="both"` runs the chain each way and lists every
path's gap at every pattern, unthresholded, as `SeriesResult.direction_gaps`:
one `DirectionGap` row per path and pattern, carrying both values, the signed
gap, the gap over the combined esd and both kept rungs
(`schemas/sequential.py:496`). The docstring still says "The reported entries
are the forward ones" (`src/rietx/sequential.py:1317-1318`). Its writer,
`_direction_gaps` (`sequential.py:3444`), compares parameter values and never
costs. The backward chain itself rides on the result as `series.backward`
(WP-1076), so each pattern's backward `Statistics` is already readable at
`series.backward.entries[j].statistics`; what nothing does is put the two
costs side by side or say which is lower.

Within one pattern the ladder already ranks attempts. `_prefer` and
`_better` (`sequential.py:2393-2418`) rank a diverged fit below a finished one,
rank a truncated attempt below a completed one, and then go on Rwp. A
backward pass is two more attempts at the same pattern, and nothing ranks
them against the forward one.

**Two limits on that argument.** Each pass sets its own WP-1301 holds and
cell windows, so the two passes search different feasible sets. A lower cost
is still the better fit to the data, but the two are not one problem solved
twice. And nobody has shown that `SequentialRefinement`'s own passes
disagree in cost. The evidence below comes from a hand-written chain. Task 1
measures the package's.

**The evidence.** A 2026-09-24 transcript review read an agent session on a
private synchrotron in-situ series of 48 patterns: `in-situ series 1` in the
private `yue-here/rietx-corpus-map`, which says where the data and the
transcript live. Quote only fit qualities and counts (CONTRIBUTING, WP-1450).
The phases came and went along the series, so the agent wrote its own chain
rather than use `SequentialRefinement` (WP-1420's `### Inherited` has that
half). It compared three solutions per pattern by hand: forward, backward
and a cold refit.

Neither direction won everywhere. Over the 27 patterns the agent compared,
the lower-BIC pass was the forward one at 13 and the backward one at 14. The
two differed by more than 10³ in BIC at 15 of the 27, inside the transition
windows and outside them. At one pattern the forward pass's χ²_red was 2.4×
the backward's, and at another the backward's was 1.5× the forward's. That
chain pruned phases, so the two passes sometimes fitted different phase
sets, and the agent ranked on BIC. With one phase list, χ² compares
directly.

**A public series** (issue #1556 § 1, 2026-11-15, folded from Inherited). On
the 11-BM CuCr₂O₄ + CuO ramp (`tests/data/seqrefine_cucr2o4/`, 17 patterns,
6.8-288.7 K, `direction="both"`) the reporter measured the relative Rwp
difference, forward minus backward, on the same points: up to 1.4e-3 (OH_49),
7.5e-4 (OH_41) and −8.3e-4 (OH_53). With CuO's cell held the two chains agree
to 1.4e-8 or better on 16 of 17 patterns, so the weak minor phase's cell
carries the history, not the cold start. The reporter proposes option 1 as a
χ² pair on each `DirectionGap` (Σw·Δ² on the same points), offering
`forward_chi2` and `backward_chi2` and leaving the names to the maintainer
(the issue's question 1, open). χ² is unchanged by any exact equivalence, so
the pair needs no ruling on the issue's § 2.

**The package's own passes, measured** (task 1, 2026-11-16, `[dev]`, darwin
arm64, tree `bc77a934e`). Issue #267's two-basin construction as WP-1420's
PR #1401 builds it (`tests/test_identity_point_seed.py` helpers, the
`tests/repro_1420.py chains` loop): a Cu `F m -3 m` parent and its
`I 4/m m m` subgroup, present from p004 at 0.15, 0.25 and 0.40 of the
parent's scale, seven noise draws (20260904 and 1-6), each sign of the true
distortion, so 42 series. The subgroup starts at the identity point,
`carry=("*",)`, `direction="both"`, defaults otherwise. Measured before
WP-1420's probe rung, which was never built (its tasks 2-5 went to issue
#1402). The cost is Σw·Δ² = `Statistics.chi2`·(N − P) per pattern and pass;
N was the same in both passes on all 336 pattern pairs.

- **They disagree, and only across basins.** At 36 of the 168 present
  pairs (p004-p007; 9 of 42 series, three per fraction) the two passes sat
  on opposite sides of the identity point. Σw·Δ² differed there by 3.6-6.8 %
  at 0.15, 11-15 % at 0.25 and 33-39 % at 0.40, taken over the lower
  (forward) pass's Σw·Δ², always at equal P. The relative Rwp gap, 1.8e-2 to
  1.5e-1, is taken over the higher (backward) pass's Rwp; at equal N, Rwp
  goes as √(Σw·Δ²), so over the forward pass it is 1.8e-2 to 1.8e-1, and a
  39 % cost gap is an 18 % Rwp gap there. The lower-cost pass was on the
  true side in 36 of 36, and it was the forward pass every time: the backward chain's
  cold start at p007 from the identity point fell to the wrong side in all
  42 series, as WP-1420 measured for cold fits. `direction_gaps` already
  saw these patterns (cell `|gap_esd|` 29-56 there); what it cannot say is
  which side is lower.
- **Agreement is not correctness.** At the other 132 present pairs both
  passes sat on the same wrong side, at costs equal to 1.7e-6 relative or
  better. A cost comparison is silent there, exactly as the value gaps are.
- **Off the onset the passes fit different parameter sets.** At p000-p003,
  where the subgroup is absent, P differed between the passes in 39 of 56
  (draw, sign, pattern) cases (WP-1301 holds the subgroup in one pass and not
  the other). The count is the same at every fraction, because the
  pre-onset patterns do not depend on the fraction: p000-p003 are
  byte-identical across the three, so the 117 of 168 pairs over all three
  fractions are those 39 cases counted three times, not 117 independent
  ones. Σw·Δ² differed by up to 1.15e-3 relative (relative Rwp ≤ 5.7e-4).
  The pass with more free parameters was lower at 86 of the 117 pairs and
  higher at 31; that split too is over the 39 cases three times, though not
  identically, since the backward cost there moves with the fraction (the
  PR #1594 review's rerun found 28/11 at 0.15 and 27/12 at 0.40).
  These noise-level differences are the size of #1556's CuCr₂O₄ ones
  (relative Rwp ≤ 1.4e-3), and a lower cost at a different P is not a better
  fit, which is "Two limits" above, now measured.

**The design question.** A per-pattern best mixes the two passes, so the
returned trajectory is no longer one chain. Each entry is still a converged
optimum of its own pattern. The options:

1. Report only. Each `SEQUENTIAL_PATH_DEPENDENT` finding carries the two
   costs, and the entries carry the backward cost beside the forward one.
   *(2026-11-16: the finding is now a `DirectionGap` row, one per path, so a
   per-pattern pair there repeats on every path's row at that pattern; and
   the entries' backward cost is already reachable through `series.backward`.)*
2. `keep="lower_cost"` returns the better pass per pattern and marks which
   one it took.
3. A cold rung at every pattern the two passes disagree on, ranked by
   `_prefer` with the other two.

Option 1 changes no fitted number and could land first. Its new field needs
its writer named at review (root CLAUDE.md, a declared name is a claim).

### Inherited

- **2026-12-07, from the issue triage (issue #1556 §§ 2 and 4, still unowned).** § 1 (the
  cost pair) landed here as PR #1926 and § 5 is WP-2336's. Two sections had no owner.
  Checked against the tree at `cbd3f05d1`: `direction_gaps` still compares raw values. (§ 2)
  Two exactly equivalent answers read as a gap: largest |gap|/esd 10 695 raw against 0.00
  after global time reversal on the synthetic MnF₂ moment ramp, 45.2 against 2.76 on the LLB
  Ba₂FeSbSe₅ ramp, and 5.76 against 2.10 under b ↔ c on the 11-BM CuCr₂O₄ + CuO ramp
  (reporter's numbers, not re-run). The issue proposes mapping each backward row by the
  element that makes it match and recording the element on the row; time reversal is cheap,
  b ↔ c needs the affine normaliser, which `solve/cluster.equivalences` lacks. The
  `direction_gaps` help entry would then stop calling the spread an uncertainty. (§ 4) At a
  symmetry point (CuCr₂O₄ at b = c, OH_53) the free fit's esd means nothing (0.0248 Å
  with `FLAT_DIRECTION` against 0.00027 Å tied); the proposal marks such a point not
  measured, so steps and gaps there read `None` with a reason. Both are the issue's
  questions 1 (second half) and 4, unanswered.

- **From WP-1420 (2026-12-07, close-only PR #2065): #1401 has merged, so the copied
  helpers can go.** `tests/test_identity_point_seed.py` is on `main` since `2b0ad3dc1`.
  `tests/test_series_direction_cost.py` carries its own copies of `_cell`, `_phase`,
  `_subgroup`, `_parent` and `_instrument`, which the 2026-11-30 entry made because #1401
  was open. Import them from the merged file instead, after checking the two copies still
  agree.

## Non-goals

- Choosing between different models. With different phase sets the
  comparison needs an information criterion, and WP-1417 owns ΔBIC at powder
  channel counts. 1417 closed with ΔBIC at N/f² and `report.compare_freed`
  for nested pairs, which refuses two models with different phase sets; a
  hand comparison takes each `Statistics.chi2` (reduced) back to Σw·Δ² at its
  own N − P before `report.delta_bic`.
- Changing how a single chain seeds its successor.

## Tasks

- [x] Measure whether the package's own passes disagree in cost: a synthetic
      series with a known two-basin pattern, run with `direction="both"`.
      The WP-1420 fixture (issue #267) may already be one. If the passes
      never disagree in cost, close this WP on that measurement.
      *(2026-11-16: they do, in 9 of 42 series, so the WP stays open;
      § Context, "The package's own passes, measured".)*
- [x] Option 1: the two costs **once per pattern, beside the
      `direction_gaps` rows**, not repeated on every row (ruled by the
      maintainer, 2026-11-21: a cost belongs to a pattern's fit, not to one
      path's gap). A projection of the costs `series.backward` already
      carries, saying which pass is lower and by how much, with the
      `SCHEMA_VERSION` bump it needs. *(2026-11-16: was "the costs on the
      finding and on the entry"; WP-2003 removed the
      `SEQUENTIAL_PATH_DEPENDENT` finding, and the entry's backward cost is
      already reachable through `series.backward`.)*
      *(2026-11-30: `SeriesResult.direction_costs`, one `DirectionCost`
      per pattern, written by `sequential._direction_costs`; schema 0.63.)*
- [ ] ~~Decide whether option 2 or 3 ships~~ **Deferred** (ruled
      2026-11-21): option 2 is to be ruled together with #1402's B2 (the
      automatic two-start probe) on one set of measurements, both being
      automatic picks between basins of one failure. #1402's own ruling is A
      now and B1 after WP-1419, "and see what comes up as we develop".
      Nothing to build here until that joint ruling.
- [x] Tests: the fixture reports the right pass at the right pattern.
      *(Waits on PR #1401's `tests/test_identity_point_seed.py` helpers,
      unmerged on 2026-11-16, which build the fixture and which the task 1
      probe imported: land #1401 first, or copy the helpers.)*
      *(2026-11-30: `tests/test_series_direction_cost.py`, the helpers
      copied from #1401, still open.)*
- [x] Skill: `references/series.md`'s `direction="both"` paragraph says
      which pass to quote when the two disagree.

## Acceptance

On the fixture, at each disagreeing pattern the series result names the
pass with the lower cost and quotes both costs, on the `DirectionGap` rows
or the per-pattern pair, whichever the ruling on option 1 picks.
*(2026-11-21: the ruling picks the per-pattern pair, once per pattern beside
the rows.)* *(2026-11-16: was "the finding at the disagreeing pattern"; WP-2003 removed
`SEQUENTIAL_PATH_DEPENDENT`.)*

```sh
.venv/bin/python -m pytest tests/test_sequential.py -q
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

## References

- WP-0505 (the chain), WP-1051 (the ladder), WP-1127 (`_prefer`'s truncation
  rule), WP-1301 (the holds), WP-1417 (ΔBIC).

## Handover log

- **2026-12-06** — **Repair: PR #1926 merged with three commits the log did not
  record** (a ghostshift runner, PR #2056). Option 1, its test and the skill paragraph
  are on main since 2026-12-04, so a caller of `direction="both"` now reads each
  pattern's two costs and which chain is lower. The WP stays open on one item: option 2
  waits on the maintainer's joint ruling with #1402's B2, and nothing here can be built
  before it. The entry below reconstructs the three commits; this one checks every
  ticked task against the tree.
  *Checked on `a3caf756b`:* task 2, `DirectionCost` (`schemas/sequential.py`),
  `SeriesResult.direction_costs`, its one writer `sequential._direction_costs`, and
  `SCHEMA_VERSION` 0.63. The tests task, `tests/test_series_direction_cost.py`, seven
  tests. The skill task, `references/series.md`'s `direction="both"` bullet, which says
  to quote the chain `lower` names unless the two `*_n_free` differ. Task 3 (option 2
  or 3) stays unticked and deferred. PR #1401 is still open, so the copied
  `tests/test_identity_point_seed.py` helpers cannot be deduplicated yet.
  *Measured* (`[dev]`, darwin arm64, this worktree's venv, `-n auto --dist loadgroup`):
  `tests/test_sequential.py` and `tests/test_series_direction_cost.py` together, 166
  passed in 38 s. The acceptance's fast selection was not run, since the WP does not
  close and this branch changes only WP files.
  *Next:* the maintainer's joint ruling on option 2 and #1402's B2. If it declines
  option 2, this WP closes on that ruling; if it takes it, option 2 is built here.

- **2026-12-01** — (reconstructed post hoc) **PR #1926's last three commits, after the
  2026-11-30 entry.** A diverged fit's cost no longer reads as a ranking, and the test
  no longer depends on which basin a fixed noise draw lands in on a given platform.
  - *Done.* `b9db6dc6c` (2026-11-30): a non-finite χ² gives no cost. A NaN gap compares
    false both ways, so `lower` would have read `"backward"` for a diverged attempt;
    `_entry_cost` now returns `None` there, and the hand-built test carries the case.
    `6f4d54e33` (2026-11-30): `tests/test_magnetic.py` re-pinned at schema 0.63.
    `9c5d2e2f7` (2026-12-01): `S_y` in backticks in `help.py`, the schema docstrings and
    `guides/path.md`, for Vale. The test now takes the first draw of a fixed list
    (`DRAWS`) that disagrees and the first that agrees.
  - *Gotchas.* That last change supersedes the 2026-11-30 entry's "draw 20260904
    disagrees, draw 3 agrees". CI on Linux py3.11 (run 46540380867, on `6f4d54e`) put
    both draws in the other basin, so a fixed draw is not a fixed outcome across
    platforms. The PR also carried `42cebc005`, which pins the time-of-flight schema
    test at 0.63; it has no `WP-1453:` prefix.

- **2026-11-30** — **Option 1 built: each pattern's two costs, once per pattern, beside
  the gaps.** `SeriesResult.direction_costs` holds one `DirectionCost` per pattern both
  chains fitted, paired by label: each chain's S_y = Σw·Δ² (read back as
  `Statistics.chi2 · max(N − P, 1)`), the signed gap forward minus backward, the gap over
  the lower S_y, `lower` (`"forward"`, `"backward"`, `"equal"`), both free-parameter counts
  and both kept rungs, largest relative gap first, no threshold. Its one writer is
  `sequential._direction_costs`, called beside `_direction_gaps`. The gap is `None` where
  either entry has no statistics or the two fits counted different `n_points`. The summary
  prints one line naming the largest gap. Schema 0.62 → 0.63 (1.13.0 shipped 0.62); a
  help entry, an `_audit` row (tier 1, ambiguity 3, as `direction_gaps`), a section of
  the path guide (`guides/path.md`; `reference/series.md` sits 16 characters under its
  50 000-character cap, so its field row waits for that page's split), the skill
  paragraph (no net growth: the file sits at its budget) and two release-note fragments. PR #1401 is still open, so the test copies its
  `tests/test_identity_point_seed.py` helpers; they can be deduplicated once it merges.
  *Measured* (`[dev]`, darwin arm64, branch off `1be51bedf`; the WP-1420 construction,
  seven draws × two signs × three fractions, 42 series, about 2-5 s a series): ten
  series sit on opposite sides of the identity point after the onset, 37 pattern pairs,
  and the lower S_y is the true side at all 37, by 4.0-7.0 % of the lower S_y at 0.15,
  13-17 % at 0.25 and 33-37 % at 0.40. A case the 2026-11-16 run did not have: in six
  series (draw 5, both signs, every fraction) the forward chain stays at the identity
  point and the backward chain sits on the wrong side, lower by 2.4-17.5 %, so a lower
  cost ranks the two fits and does not find the basin. Same-side pairs after the onset
  agree within 1.0e-4 of S_y but one (0.15, sign +1, draw 2, p004) differs by 9.3e-3 at
  equal P. Before the onset P differs by up to 3 and S_y by up to 2.1e-3.
  The test runs sign −1 at 0.15: draw 20260904 disagrees (forward lower by 307-386 χ²
  units at p004-p007), draw 3 agrees (within 0.06). On `origin/main` it fails at import
  (`cannot import name 'DirectionCost'`).
  *Not done:* option 2, deferred. Each cost is under its own fit's σ, which differs
  between the two only where a measured background widened σ at a different scale
  (WP-1309); the field says so and does not detect it.
  *Next:* the maintainer's joint ruling on option 2 and #1402's B2; then this WP closes.

- **2026-11-28** — **Repair, close-only bookkeeping** (ghostshift runner; PR #1886). PR #1594
  merged on 2026-11-23 and left the session-start scan flagging this WP. The flag came from
  dates alone. The PR's last commit, `78f8f999b`, was committed on 2026-11-22 and wrote the
  2026-11-21 entry below, so that entry already records it. No work is missing from the log,
  and this repair reconstructs nothing. It changes the Status line, which still said the
  rulings were owed. The WP stays open. Option 1, its test and the skill paragraph are not
  started.
  *Checked on `origin/main` at `300853e90`:* PR #1594 merged at 2026-11-23 10:40 UTC. PR #1401
  is still open, so `tests/test_identity_point_seed.py` is not on main.
  *Next:* task 2, option 1, in `_direction_gaps`, as ruled on 2026-11-21. Then the test task:
  land #1401 first or copy its helpers. Then the skill paragraph. Option 2 waits on the joint
  ruling with #1402's B2.

- **2026-11-21** — **Rulings recorded** (maintainer's review of PR #1594;
  the PR merges as it stands, since it records a measurement and decides
  neither). (1) Option 1 ships as **one cost pair per pattern beside the
  `direction_gaps` rows**, not on every row; a projection of what
  `series.backward` carries, with the `SCHEMA_VERSION` bump. (2) Option 2 is
  **deferred**, to be ruled with #1402's B2 on one set of measurements.
  (3) The WP-file edits (pruned Inherited, "superseded in part" on Context)
  are accepted. *Next:* task 2 (option 1) in `_direction_gaps`; the test
  task waits on #1401's `tests/test_identity_point_seed.py` helpers, and if
  #1401 merges first the probe script can be committed beside them.

- **2026-11-16** — **The package's own two passes do disagree in cost,
  and where they do, the cheaper one was right every time.** On the
  two-basin series from issue #267, 9 of 42 runs had the forward and
  backward chains settle in opposite basins over the last four patterns,
  and there the weighted residual picked the true basin in all 36 patterns, by
  3.6 to 39 % of the cheaper pass's Σw·Δ². So this WP does not close on
  task 1. Two limits came with it:
  in most runs both chains settled in the same wrong basin, which no cost
  comparison can see; and before the onset the two chains often fit
  different numbers of parameters, so a lower cost there is not a better
  fit. Nothing in the package changed. PR #1594.
  *Done:* the Inherited prune (the #1556 entry folded into Context as "A
  public series"; the WP-1417 note into Non-goals; the 2026-09-24 warning
  discharged, since WP-1420's probe rung was never built and its tasks went
  to issue #1402). Context's first paragraph is marked superseded in part:
  WP-2003 removed `SEQUENTIAL_PATH_DEPENDENT`, the gaps are
  `SeriesResult.direction_gaps` rows, and the backward costs are already
  reachable through `series.backward`. The Priority line's code name was
  updated to match; its tier was left alone. Task 1 ticked, with the
  numbers in § Context, "The package's own passes, measured".
  *Measured:* `[dev]`, darwin arm64, `bc77a934e`, run locally (two processes,
  1.9-3.2 s a series; 84 short series in all). The probe is
  `tests/repro_1420.py chains` from PR #1401's branch extended to read
  `statistics.chi2·(N − P)` per pattern from `series.entries` and
  `series.backward.entries`. It was not committed, because it imports PR
  #1401's unmerged `tests/test_identity_point_seed.py`.
  *Not done, and why:* option 1. It adds a field to `DirectionGap` (a
  `SCHEMA_VERSION` bump), and issue #1556's question 1, whether and under
  what names, is open with the maintainer. Tasks 3-5 follow from the ruling.
  *Questions for the maintainer:* (1) Option 1: should the per-pattern cost
  pair land, and where? On every `DirectionGap` row (#1556's
  `forward_chi2`/`backward_chi2`), where it repeats once per path at each
  pattern, or once per pattern beside the rows. (2) Option 2 or 3. Option 2
  would have returned the true basin at all 36 disagreeing patterns here,
  but it needs an equal-P condition (the 39 pre-onset cases, 117 pairs over
  the three fractions) and a floor
  under which two costs count as tied (pre-onset differences reach 1.15e-3
  in Σw·Δ², the size of #1556's whole range). Option 3's cold rung from the
  declared start would not have helped where it was measured: here the
  backward chain's own cold start at p007 landed in the wrong basin in 42 of
  42 series, and WP-1420's cold grid (PR #1401) found a cold single fit of
  p004 or p007 from the identity point on the wrong side in 42 of 42. No cold
  fit at p005-p006 was measured. Recommendation: option 1 first; then
  option 2 limited to equal
  P with a floor measured from noise draws; option 3 only as #1402's
  two-sided start, if that issue's option B is taken.
  *Next (superseded 2026-11-21 by the entry above):* the maintainer's ruling on the two questions above. Then option 1
  in `_direction_gaps` (its one writer), the test on this construction at
  0.15 (the smallest gap, 3.6 %), and the skill paragraph.

- **2026-09-24** — created from the review of an agent session on a private
  series. The forward-only return and the value-only comparison were checked
  against the tree at `2d42303a`. The pass counts and χ² ratios were
  re-read from the session's saved tables. Next: task 1.
