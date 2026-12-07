# WP-1924 — A monoclinic search stays inside its ceiling and its memory

Milestone: unscheduled · Status: 🔄 2026-12-07 — memory bounded, stops honoured; the scheduling re-measure (2026-11-03) led to the share rule, accepted 2026-11-17 and built in #1700; open: the two items in `### Inherited` that arrived after (the caps' benchmark rows, WP-2238; trial_error's in-loop dedup and the time share, WP-2110)
Track: A long run is not one fit
Depends on: 1959 (the grid compiled, this WP's last task); 1520 soft (the same units' leaf cost)
Priority: P2 2026-10-08 — a defect that fires wrongly: a declared ceiling overrun and a multi-GB peak on a clean 61-line monoclinic pattern, with the workaround of capping the volume and the systems by hand; the reporter's 9 GB and 25.8 GB are the reason it is not P3

## Goal

A monoclinic search of a clean pattern for a V ≈ 224 Å³ cell finishes inside a stated time and memory bound on a laptop. A declared `total_budget_seconds` holds to within one unit's slice, and the peak resident set is a number the docs state per engine.

## Context

**Issue #780 (mustachefeeling, 2026-10-06, Linux x86 WSL2, 1.7.0.dev0).** Synthetic lab pattern, 62 usable lines, V = 224 Å³, `SearchSpec(systems=("monoclinic",), max_volume=600, budget_seconds=900)`, `preset="full"`. `dichotomy` and `trial_error` report `INDEX_SEARCH_INCOMPLETE` at 900 s, only `svd` finds the lattice, wall 1967 s, peak RSS 9.0 GB. A second dataset (≈5300 Å³ hexagonal, private) reached 25.8 GB at 31 min.

**Measured on 2026-10-08** (5d1f5f67, `[dev]`, macOS arm64, numba on; `scratchpad` scripts `repro-780.py`, `mem-780.py`). Synthetic P 1 2/m 1, a = 4.541, b = 4.884, c = 10.198 Å, β = 98.22° (V = 224 Å³), 61 lines to 55° 2θ, `systems=("monoclinic",)`, `max_volume=600`, `preset="full"`, `validate=False`, ceilings 15-120 s. The slice cannot show the 900 s behaviour. It shows the shape:

| engine | ceiling | wall | peak RSS |
|---|---|---|---|
| dichotomy | 15 s | 16 s | 2.4 GB |
| dichotomy | 30 s | 32 s | 2.1 GB |
| dichotomy | 60 s | not recorded | 1.9 GB |
| trial_error | 60 s | 41 s | 0.44 GB |
| svd | 15 s | 19 s | 0.22 GB |
| svd | 30 s | 32 s | 0.28 GB |
| svd | 45 s | 56 s | 1.9 GB |
| svd | 60 s | 110 s, then 38 s | 2.5 GB, then 0.66 GB |
| all three | 120 s | 108 s | 2.6 GB |

Dichotomy reaches about 2 GB inside 15 s and then holds: a fast allocation, not growth with time. svd's peak varies by 4× between two runs of one setting and overran its ceiling by 50 s once and 11 s once. All three engines still return the lattice's reduced cell as candidate 0 (svd alone at 60 s) with `INDEX_SEARCH_INCOMPLETE` on dichotomy and trial_error. `tracemalloc` slows the run so far that the peak does not appear (200 MB traced, 0.5 GB RSS), so use RSS and a sampling profiler, not `tracemalloc`.

Not yet established: what dichotomy holds at 2 GB; whether the 9 GB is that allocation scaling with the 900 s budget or the candidate harvest `dedup_groups` describes (thousands of raw candidates per unit); whether svd's overrun is search, post-processing (supercell checks, Bravais opinion) or a deadline read at too coarse a boundary. The reporter's claim that published dichotomy implementations take seconds (Boultif & Louër 2004) is for a different algorithm's box budget and is not evidence about this one. `indexing/CLAUDE.md` already says the package is silent rather than slow, and "buy responsiveness with ordering and reporting, never by shrinking the box".

**The table predates WP-1940** (2026-10-10, PR #864). The dichotomy traversal now runs on numpy alone, its numba twin deleted. On WP-1508's synthetic monoclinic list the numpy loop takes about 200 s where the compiled one took 10 s, so a box-bound monoclinic search spends far more of its ceiling in the traversal. Re-measure before building on the table. A compiled port would go into the `rietx-kernels` crate, held to the numpy loop leaf by leaf (`indexing/CLAUDE.md`).

**Issue #895 (2026-10-11): Stop waits up to about 5 s a candidate in the ambiguity sweep.** It is one form of "a deadline read at too coarse a boundary". Checked at `d80ca5f4` and again at `e1d19359`: `consensus.enumerate_ambiguity` reads `cancel` once per candidate, and `cancel` is the run's `Deadline`, which wraps the caller's token (`workflow.py`). The work between reads is `ambiguity.ambiguity_partners`, a loop over 55 `derivative_cells` with `predicted_lines` per child, and it takes no `cancel`. Measured on synthetic 40-line lists (Cu Kα, `[dev]`, macOS arm64): one candidate's sweep takes 0.19 s cubic, 1.5 s tetragonal, 3.0 s orthorhombic and 3.8-4.9 s monoclinic or triclinic. The slowest single child is 8-233 ms. `consensus.supercell_checks` takes no `cancel` at all. A read per derivative cell bounds the wait at the slowest child, and `Deadline.expired` is a monotonic-clock read. One rule: a sweep the token stops leaves its candidate out of `ambiguity_checked` and returns no partial list, since an empty list reads as "no partners", a clean answer. No test called `enumerate_ambiguity` directly before this WP.

### Profile (2026-10-12)

Measured at `e1d19359`, `[dev]`, macOS arm64, on a machine shared with five other sessions at load 110-180. Memory is the process's physical footprint, sampled every 20 s and read as its lifetime peak (`proc_pid_rusage`), with each phase boundary logged. macOS leaves compressed pages out of the resident set, so under this load the resident set read 57 MB while the footprint read 1.9 GB. Every clock below is CPU seconds, because the load gave a run about a fifth of a core. `tests/repro_780.py` rebuilds the case; `--cpu-clock` counts its ceiling the same way.

**Dichotomy.** The allocation was phase 2's setup in `_search_one` (`dichotomy.py:995` at `e1d19359`). It gathered every survivor list's rows at once, `n_dof` floats an index, into a dict held until the unit returned. The lists come from the grid's last stage (`_grid_pass`, `:797`). Each surviving box there keeps its own int64 list, shared only by its few children. On #780's case the grid ends after 161 705 boxes and 157 s of CPU, with 273 871 cells, 22 689 lists and 165 million indices. That is 1.29 GB of lists and 5.2 GB of gathered rows. The footprint climbed from 1.9 GB to 6.79 GB in the two minutes after the grid finished, and held there. The size is the index count times 8 + 8·`n_dof` bytes. The index count grows with the grid: steeply with `max_d_axis`, and with `max_volume` until the axis bounds cap the volume. Over d ∈ [3, 11] Å it is 0.63 M at 150 Å³, 2.1 M at 300 Å³, 3.6 M at 600 Å³ and 4.1 M at 1200 Å³. At 600 Å³ it is 12.6 M to 14 Å and 26.5 M to 17 Å. The grid's own CPU over those domains, one run each at load 110-180: 0.7, 1.2, 1.4 and 1.5 s by volume, and 1.4, 5.5 and 13.9 s by axis bound. The budget does not enter: a unit that finishes its grid holds the allocation whatever its ceiling.

**svd.** Neither the 0.2-2.5 GB spread nor the 11-50 s overrun reproduces. At 120 s of CPU svd made 11 200 calls, kept 53 candidates and peaked at 0.26 GB. Its unit overran its slice by 0.2 s, one block of 200 trials between clock reads. Ranking took 0.2 s, consensus 0.1 s and the supercell checks 0.1 s. The 2026-10-08 runs had numba on, and nothing measured here says what moved them.

**The ceiling holds, and it starves the engine that finds the cell.** Since WP-1940 the grid alone costs 157 s of CPU on this case. Dichotomy runs first in each system, so under any ceiling below that it takes the whole run. At 120 s of CPU it reached 131 912 boxes, and svd and trial_error never started. The run returned no candidate. svd alone finds the lattice in 27 s of CPU. This is a scheduling question, left as the last task.

### Unbounded routes with the unit limit lifted (#780 follow-ups, 2026-10-14 and 2026-10-30)

The reporter's figures, not re-run here: the 2026-10-30 pattern is private and grows to tens of GB. Each mechanism below was confirmed by reading the tree at `d35ffeda7`. Setup on 2026-10-30: one triclinic benchmark pattern, `SearchSpec(budget_seconds=1e9, total_budget_seconds=18000)`, `preset="full"`, compiled tier on, run at `e016f187d` (Linux x86_64, 1 thread) and diagnosed at `44de0f62a` (macOS). The default 30 s `budget_seconds` cuts every route short, so they reach a caller who raises it, and each ends in an OOM kill instead of a result.

1. **The grid frontier is capped by cells, never by rows.** `_grid_pass` caps `len(nxt)` at `MAX_GRID_CELLS` (400 000), and each child shares its parent's `kept` list, so the resident size is the sum of the distinct parents' lists. Triclinic, dichotomy alone: 1.8 GB at `budget_seconds=60`, 3.1 GB and rising at 180; the full run reached 18.4 GB at 103 min and was killed. The first grid pass overflowed at 215 s after 135 811 boxes; its 400 010 cells referenced 43.9 GB if each list were counted per cell. After an overflow `_search_one` still runs phase 2 on the truncated frontier.
2. **`found` is unbounded inside a unit.** `DEDUP_EVERY` runs between systems in `search_dichotomy`, never inside `_search_one` (trial_error dedups inside its loop at `len(found) > 2000`). Orthorhombic on the same pattern: 6 819 accepted leaves in 300 s, 6 816 distinct, about 11 KB each pickled; one orthorhombic unit reached 7 GB at 70 min.
3. **A cancel waits on an unguarded dedup.** `_search_one` honours the token, then `search_dichotomy` dedups the whole harvest and `rank_candidates` may dedup again; `dedup_groups` takes no token. 0.11, 0.29, 1.05 and 10.7 s at 500, 1 000, 2 000 and 6 819 candidates, about n² for distinct lattices. On Linux the process grew 7.2 → 8.2 GB for minutes after the cancel.
4. **Budget reads are minutes apart in trial_error.** One base can run for minutes between reads: 282 s on a 60 s budget, identical at 180 s. On 2026-10-14 the reporter measured trial_error's monoclinic unit at 998 s and 1 372 s against a 600 s budget, and dichotomy's orthorhombic unit at 780 s.

*Decided 2026-10-30 by the maintainer* (issue reply issuecomment-6536104575): phase 2 keeps running on a truncated frontier for now. Once a row bound caps its memory it costs time only, which the budget bounds. The reporter is asked to count the overflowed units whose phase 2 accepted the true cell; if none did, the unit stops at overflow. Whether dichotomy's orthorhombic acceptance is loose is not judged; the reporter is asked for the unindexed-line distribution over the accepted leaves, the best ten's M₂₀ and the search window in effect.

*Answered 2026-10-31 by the reporter* (folded from Inherited on 2026-11-03): 6 of 49 overflowed dichotomy units accepted the true lattice, all monoclinic, two inside the default 30 s budget, so phase 2 keeps running on a truncated frontier, as the maintainer confirmed the same day. None of the 28 triclinic overflows did: 18 could not hold the truth (volume ceiling), 5 lost it from the truncated frontier, 5 did not reach it in 600 s. The one monoclinic unit that reached the truth leaf and rejected it was #1258, fixed by WP-2066. On orthorhombic acceptance (276 lines, triclinic truth) 6 402 distinct lattices were accepted in 300 s, best M₂₀ 6.18 against 2243 for the truth; whether that is loose remains the maintainer's judgement. Private pattern, not re-run.

**The scheduling question after WP-1959** (2026-10-14). At load ~3 the grid cost 57 s of CPU, not the Profile's 157 s (load 110-180). WP-1959 compiled the box test and refused boxes outside the obliquity bound, and on #780 dichotomy now returns the cell at an 8 s CPU ceiling. svd still never starts under such ceilings, because dichotomy holds the whole ceiling until its unit completes, so the run's candidate has no second finder and cannot reach `high`. The reporter's 2026-10-14 measurements (numpy grid, before WP-1959) put the starvation in the per-unit budget equalling the run's ceiling, and propose capping each (engine × system) unit at a share of `total_budget_seconds` (per-engine thirds, or the 30 s slice, which behaved the same on ten lists). A d cut and fewer driving lines left dichotomy's grid unchanged (273 871 survivors under every rule). Two follow-ups they placed outside this WP: the consensus list's 12-cell cap can drop a cell its only finder ranks first (devitrite, COD 1535730), and trial_error's monoclinic unit reached 9.2 GB on glutaric acid-isonicotinamide Form II (COD 1567181). *Superseded in part 2026-11-03* (the re-measure, handover entry of that date): with the unit budget at the ceiling, dichotomy holds it only when the truth's system is searched alone; over all seven systems svd's orthorhombic unit holds it and the run reaches no monoclinic unit. The two follow-ups are #1375 and #1376.

### Inherited

- **2026-11-16, from [2007](2007-indexing-codes-constants-and-gates.md) (part 1, PR #1591): the
  default-mode benchmark this WP owed.** `python -m tests.bethanechol_benchmark`, whole protocol, on
  `bc77a934e` (a shared Linux x86_64 workstation, one pinned core, Python 3.12): default **−3** (Bb, E, F
  rank 1; Db rank 2), manual −2, global −5 over 20 runs, ceiling +8, 3735 s. Against the 2026-10-13
  default −6 on the same machine class it is no worse, so this WP's 2026-10-31 verdict stands. It was
  not alone: the machine carried load 12-23 from other sessions, another bethanechol run until about 12:35Z
  and a test suite, and the budgets are wall-clock, so a quiet machine can only find more.

- 2026-12-05, from the run that fixed #1374's nightly row (PR #2047, merged
  as `d7e84cac6`). That run read svd's orthorhombic unit at 43.5 s of CPU
  under a 30 s budget with the share disabled, and filed it as an overrun.
  Re-measured on `d7e84cac6` (macOS arm64, `[dev]`, CPU clock, one BLAS
  thread), the 43.5 s is a double count. svd's retry shares its unit's
  `Budget`, so `svd.<system>.trim.seconds` is the unit's clock since it
  started and already holds `svd.<system>.seconds`. On #1374's CASES
  monoclinic list over all seven systems, 30 s ceiling, share disabled: the
  ladder read 15.8 s, the retry's clock 27.7 s, and the unit's measured CPU
  27.7 s. `test_1374_cases_monoclinic_all_systems_finds_the_cell` sums the
  two clocks per unit, which gives 43.5. The unit alone on the same list
  keeps its budget: 10.26 s of CPU against 10 s, and 30.11 s against 30 s.
  svd reads its budget once per volume rung and once per perturbation round,
  200 trials apart at orthorhombic (Coelho's N₁). The longest gap was 0.67 s
  of CPU at 10 s and 0.92 s at 30 s, and 1.4-1.5 s under a load average of
  82. So svd meets the Goal's "within one unit's slice". What is wrong is the
  test's sum. Its `max < ceiling / 2` assertion still separates the two
  rules, since 27.7 s exceeds 15 s. On a core where the orthorhombic ladder
  finishes inside its 10 s share and finds nothing, the retry runs to the
  share and the sum reads up to twice the unit's clock. By that arithmetic,
  not observed, the row fails wrongly on a core 1.5 to 3 times faster than
  this Mac. `test_acceptance_indexing._clock_cut` compares each clock with
  the budget on its own, which is right for a cumulative clock. Probes:
  `~/.cache/ghostshift/rietx/file-svd-deadline/`.
- 2026-11-29, from WP-2238: `MAX_HARVEST` and `MAX_GRID_BYTES` are search heuristics
  under `generality.md` § The rule ("A search heuristic closes on a benchmark"), so the
  judge's `holds` can approve them in place of the maintainer. Neither passes yet. Each
  needs a benchmark row: how often each cap fires on cases with known cells, what it saves,
  a synthetic case that reaches it, and whether the benchmark chose the value (held-out
  cases if so). The approval dates now on both rows have no ruling text behind them, only
  this WP's handover lines.
- 2026-11-16, from WP-2110 (PR #1586, merged 2026-12-05 as `2c44e57e7`), for
  the time share. On bethanechol set F in manual mode, a trial_error unit on a
  600 s CPU budget read 617 s. Its in-loop dedup (`len(found) > 2000`, once
  per base) ran on every base, on up to 17 000 raw candidates, and kept 4 980
  distinct ones. That step reads no budget, so one base's dedup is a stretch
  the per-`_score` read cannot cut. Measured on a Linux x86-64 workstation,
  with `--cpu-clock`. WP-2110's `MAX_SEEN` does not bound `found`.

## Non-goals

- Shrinking the metric box to buy speed (`indexing/CLAUDE.md`).
- The leaf cost of `refine_candidate` (WP-1520, gated on a count).
- The reporting of the candidate's setting (the 779 WP).

## Tasks

- [x] Profile one dichotomy unit for memory with a sampling tool, not `tracemalloc`, on the monoclinic fixture above. Name the allocation, its size as a function of box count and of `max_volume`, and whether it is released.
- [x] Do the same for svd's 0.2-2.5 GB spread, and find where the 11-50 s past the ceiling is spent.
- [x] Fix what the profile names, keeping every finished search bit-identical (`python -m tests.unit_replay`, digests per platform; 1519's harness).
- [x] #895: read `cancel` at the child boundary in `ambiguity_partners` and `supercell_checks`, with a test that a cancelled token stops a sweep within one child's work and leaves the candidate unchecked. Done for `ambiguity_partners`. `supercell_checks` keeps no token: it runs over the reported list (≤ 12 candidates), 10-16 ms of CPU a pair, 0.1 s on #780's run, and the gate has no unasked state for it (2026-10-12 handover).
- [x] Add a peak-RSS figure to `estimate_ceiling` or to the result's budget diagnostic if the profile shows it is predictable from the spec, so a caller can see it before a run. Not added: the frontier's size is the number of grid boxes the lines let survive, which only running the grid shows. The spec bounds it only through `MAX_GRID_CELLS` and the search set's size, a ceiling of gigabytes that would mislead more than help. After the fix #780's case peaks at 0.72 GB (2026-10-12 handover).
- [x] Tests: a bounded-memory guard that fails on the allocation, declared with its measured spread (a pass margin under 10× is a load sensor). Quote platform and extras with every count.
- [x] Scheduling: under a whole-run ceiling shorter than dichotomy's grid, svd and trial_error never start and the run returns nothing (§ Profile). Decide how the scheduler draws a unit's share of the ceiling, or which engine opens a system, and keep finished searches bit-identical. *Decided 2026-10-13 by the maintainer:* compile the grid again rather than reorder engines; the work is WP-1959, and this box ticks when it lands. Ticked 2026-10-31: WP-1959 landed 2026-10-14; the narrower question it left is the last task below.
- [x] The grid frontier is bounded by the bytes of its survivor lists as well as by its cells; an overflow takes the existing capped path (`complete=False`, "outgrew a size cap"). Finished searches replay to their digests. Done 2026-10-31: `MAX_GRID_BYTES` = 1 GiB of distinct lists per stage, tier 3 approved by the maintainer.
- [x] A dichotomy unit's harvest is bounded inside `_search_one`; reaching the bound takes the capped path. Finished searches replay to their digests. Done 2026-10-31: `MAX_HARVEST` = 20 000 accepted leaves, tier 3 approved; the unit's count rides in `stats["<system>.harvest"]`.
- [x] A cancel is honoured within seconds after a unit stops: the harvest's dedup and ranking read the token. Done 2026-10-31: `dedup_groups(cancel=, keep=)` ends its walk once the token is set and `keep` candidates are walked; dichotomy's between-system dedup and every engine's final `rank_candidates` pass the token. The in-loop dedups of svd and trial_error hold a unit `Budget`, not the token, and are left alone.
- [x] trial_error reads its budget inside one base's work, so a unit stops within seconds of its slice; check dichotomy's phase 2 the same way. Done 2026-10-31: a read before each `_score` (the long step: 42 s of scoring against a 1.3 s solve in one synthetic triclinic base); a 60 s triclinic unit now stops at 60.17 s, longest gap 1.52 s. Dichotomy's phase 2 has no gap over 0.32 s on any public case, so it is unchanged; the reporter's dichotomy overrun is not reproduced.
- [x] `test_1374_cases_monoclinic_all_systems_finds_the_cell` reads each unit's largest clock, not the sum of `seconds` and svd's cumulative `trim.seconds` (Inherited 2026-12-05). The test changes and the stat does not, since `_clock_cut` reads it correctly. Done 2026-12-05 in PR #2049 (2026-12-05 handover).
- [x] Scheduling on the kernel path: re-measure whether a declared ceiling should cap each unit at a share (the reporter's 2026-10-14 proposal), so a second engine can corroborate inside it. Done 2026-11-03: on 15 synthetic rows a share (a third of the ceiling, or the 30 s slice) is never worse than a unit budget equal to the ceiling, finds the cell in 3 of the 5 rows where that returns nothing and adds a finder in 9 of the other 10. Which rule draws the share is a new tier-3 scheduling rule, so it went to the maintainer as #1374 rather than into the code.
- [x] Skill: the indexing reference row for a monoclinic or hexagonal search with a large volume bound (cap the volume, search one system at a time, read `INDEX_SEARCH_INCOMPLETE` per engine), tagged Measured or Hypothesis.

## Acceptance

```sh
.venv/bin/python -m tests.repro_780 120         # peak memory and wall within the stated bound
.venv/bin/python -m pytest tests/test_indexing_scheduler.py tests/test_indexing_engines.py -n auto --dist loadgroup
.venv/bin/python -m pytest tests/test_acceptance_indexing.py -n auto --dist loadgroup
.venv/bin/python -m ruff check src tests examples
```

## References

- Boultif & Louër (2004), *J. Appl. Cryst.* 37, 724 (DICVOL04).
- WP-1508, WP-1509, WP-1519 (the unit replay harness), WP-1520.

## Handover log

### 2026-12-07 — the record brought up to date; the WP stays open

This branch (#1373) proposed closing the WP on 2026-11-03. Since then the share rule was accepted (2026-11-17) and built in #1700, and the bethanechol default-mode run this WP owed was done under WP-2007 (Inherited, 2026-11-16). The `Status:` line and the 2026-11-03 entry's *Next* now say so. Two items reached `### Inherited` after the close was proposed: WP-2238's benchmark rows for `MAX_HARVEST` and `MAX_GRID_BYTES` (2026-11-29), and WP-2110's note that trial_error's in-loop dedup reads no budget (2026-11-16). Both WPs name this one as the owner, and a closed WP may not carry `### Inherited`, so the WP stays 🔄 and this branch no longer adds a milestone section. The 2026-10-31 Inherited entry is the one folded into § Unbounded routes; the other four are kept as main has them.

*Next.* (1) The two open Inherited items, or the maintainer moves them to issues and the WP closes. (2) The orthorhombic acceptance in § Unbounded routes (6 402 lattices accepted, best M₂₀ 6.18 against 2243 for the truth) is still the maintainer's judgement, and it is what keeps issue #780 open besides this WP. (3) #1375, re-run on current `main` first.

### 2026-12-05 — #1374's CASES row reads each unit's largest clock (PR #2049)

The row now takes each unit's largest clock, as `_clock_cut` does, and the skip's spend before monoclinic sums those. No other reader in `tests/`, `src/`, `docs/*.py` or `examples/` adds two clocks of one unit. Measured on macOS arm64, `[dev]`, CPU clock, one BLAS thread, load 120-135, with the clock scaled to imitate a core speed. With the share disabled the row fails at 24.6 s against the 15 s bar. With the share it skips at x1 (23.4 s spent before monoclinic at this load) and passes at x0.5 and x0.33. At x0.33 the orthorhombic ladder read 7.2 s and its retry 10.3 s, so the old sum read 17.5 s and would have failed the row: the case the Inherited note predicted by arithmetic. Probe: `~/.cache/ghostshift/rietx/main-health-2047-clock/rowcheck.py`.

### 2026-11-21 — review round on #1700 (the per-unit share, #1374)

Yue's review of 2026-11-21 accepted the share rule and the reworded `INDEX_SEARCH_INCOMPLETE` remedy for a shared unit. The accepted rule adds one sentence to `INDEX_BUDGET_EXHAUSTED`; the remedy rewrite is reader text beyond that sentence, so it went to Yue under the 2026-11-01 ruling, and **Yue accepted it on 2026-11-21**. The two `slow` rows' margins are now stated in their docstrings (macOS arm64, CPU seconds). Linux x86_64 was measured on 2026-11-23 on an i9-14900K under WSL2 (the numbers match the Mac's: the #780 row's limiting finder, dichotomy, needs 8 s of its share).

Round 2 (Yue, 2026-11-23): the #780 row's dichotomy margin of 2.5 to 3.3 was under tests/CLAUDE.md § Budgets, and the nightly runner's core speed is unmeasured, so the row's ceiling went from 60 s to 120 s. The share is then 40 s and dichotomy's margin 5 (8 s of CPU against 40 s); the row's docstring says so. Both finders stay in the assertion. Revert check on 2026-11-24 (macOS arm64, CPU-clocked, one thread): at 120 s with the share the row passes and the cell has both finders; with the share disabled (`unit_share_seconds` returning `None`) the run finds the cell by dichotomy alone, so the second assertion fails. The CASES row is unchanged.

### 2026-11-03 — the scheduling re-measure

When a caller sets the per-unit time limit as high as the whole run's ceiling, one unit that does not finish takes the whole ceiling, and the run ends with one engine's answer or with none. The compiled grid has not removed this. It has moved it: over all seven systems the unit that holds the ceiling is now svd's orthorhombic one, and the run never reaches the monoclinic truth. Giving each unit a share of the ceiling, either a third or the default 30 s, was never worse on 15 synthetic rows. It found the cell in 3 of the 5 rows where today's behaviour returns nothing, and it added a second or third finder in 9 of the other 10. Default `quick` runs are not affected. Which rule should draw the share is a new scheduling rule and the maintainer's call, so it is issue #1374, not code. This branch changes no code. PR #1373.

*Done.*
- The last task is re-measured and ticked. Inherited was folded into § Unbounded routes as the reporter's 2026-10-31 answer and deleted. The § "scheduling question after WP-1959" paragraph carries a dated "superseded in part" note.
- Three issues filed, because no open WP owns them (`grep -rln` over `docs/wp/`): #1374, the share rule, with the table below, three options ranked and the bethanechol check this WP still owes; #1375, the reported 12-cell cap dropping a single finder's rank 1 (devitrite); #1376, trial_error's monoclinic unit at 9.2 GB (glutaric acid–isonicotinamide). #1375 and #1376 carry the reporter's 2026-10-14 figures, not re-run.
- #1258, which triage listed under this WP, is WP-2066's: its fix merged as PR #1301 and WP-2066 has closed. The issue was still open on 2026-11-03.

*Measured* (`[dev]`, macOS arm64, compiled tier on, one BLAS thread, `main` at `4099cbd07`; load 3-137 from other sessions, so every ceiling is CPU seconds through `tests.repro_780.cpu_clock`):
- Harness outside the tree: one `index_pattern(preset="full", validate=False)` per process. Arm a sets `budget_seconds = T`, b sets it to T/3 and d to 30 s. Lists: #780's (`max_volume=600`), and `tests/test_indexing_engines.CASES` monoclinic and orthorhombic with `spec_for`'s domains. "mono" is the truth's system alone, "all" is all seven.
- Truth's rank and finders (D dichotomy, S svd, T trial_error; "–" no candidate), in the order a / b / d. d is a at T = 30.
  - #780 mono: 30 s 1D / 1DS; 60 s 1D / 1DS / 1DS; 120 s 1D / 1DS / 1DS. Left alone (T = 600), dichotomy's unit finishes at 332 s, svd at 81 s and trial_error at 186 s, and all three find it.
  - #780 all: 30 s – / –; 60 s – / – / –; 120 s – / 1D / 1DS.
  - CASES monoclinic mono: 30 s 1DS / 1DST; 60 s 1DS / 1DST / 1DST; 120 s 1DST in all three.
  - CASES monoclinic all: 30 s – / 1D; 60 s – / 1DS / 1DS; 120 s 1DS / 1DST / 1DST.
  - CASES orthorhombic all: 30 s 1DS / 1DST; 60 s 1DS / 1DST / 1DST; 120 s 1DS / 1DS / 1DST.
- The ceiling holder under a over all systems is svd's orthorhombic unit: 17, 49 and 112 s of the 30, 60 and 120 s ceilings on #780's list. Dichotomy's orthorhombic unit takes under 1 s.
- Peak footprint was 0.82 GB or less in all 41 runs.
- Acceptance line 1, `python -m tests.repro_780 120` (wall clock, load 10): wall 120.9 s, peak 0.77 GB, candidate 0 the true cell, found by dichotomy alone.
- `python -m tests.reader_output`: exit 0, unchanged against `4099cbd07`.

*Not run.*
- The acceptance's pytest lines, and `tests/test_acceptance_indexing.py`: no engine or test changed on this branch, and the 2026-10-31 entry ran them on that session's tree.
- `tests.bethanechol_benchmark`: an hour, alone, on a machine that reached load 137 today. It is in #1374.

*Gotchas.*
- `budget_seconds = total_budget_seconds` is how `tests/repro_780.py` runs. Read its single-finder answer as the starvation, not as the engines' reach.
- svd's `<system>.seconds` is its first pass. When that pass finds nothing, the silence retry runs on the same budget, and `<system>.trim.seconds` is then the unit's clock. Adding the two counts the first pass twice (on #780 all at 120 s: 63 s and 112 s).

*Next.* (1) Done: the maintainer accepted the share rule (#1374) on 2026-11-17 and #1700 built it (the 2026-11-21 entry above). (2) Done: the bethanechol default-mode run (Inherited, 2026-11-16, from WP-2007). (3) #1375 and #1376, each re-run on current `main` first.

### 2026-10-31 — dichotomy's memory bounded when the unit limit is lifted, and a stop honoured inside the dedup and inside one trial_error base

A caller who raises the per-system time limit can no longer drive dichotomy into an out-of-memory kill. The grid now stops at 1 GiB of stored survivor lists, and one crystal system stops after 20 000 accepted cells. Either limit returns what the search has, marked incomplete, where the reporter's runs reached 18.4 GB and 7 GB and returned nothing. A stop request no longer waits minutes on the final dedup, and the dedup stops only where the rest could not change the ranked list, so a run that hits the `quick` ceiling ranks exactly what it ranked before. trial_error now reads its time limit between the solutions of one base, so a 60 s unit stops at 60 s instead of minutes later. Every finished search returns the same candidates bit for bit. Nothing here was re-run on the reporter's private pattern.

*Done.* The issue-780 follow-ups of 2026-10-30 were triaged into this WP (PR #1243, docs) and answered on the issue; the maintainer's two decisions are in § Unbounded routes. Inherited was pruned into that Context section and four new tasks; the scheduling box was ticked (WP-1959 landed). Four tasks landed:
- `MAX_GRID_BYTES` (1 GiB of distinct survivor lists per grid stage) beside `MAX_GRID_CELLS`; overflow takes the existing capped path. Audit row tier 3, approved by the maintainer 2026-10-31.
- `MAX_HARVEST` (20 000 accepted leaves a unit); reaching it with boxes still on the stack ends the unit as capped. The count rides in `stats["<system>.harvest"]`. Audit row tier 3, approved 2026-10-31.
- `dedup_groups(cancel=, keep=)`: once the token is set, the walk ends at the first candidate indexing fewer lines than the first `keep` leaders. `rank_candidates` passes its shortlist size and reads the token only with a shortlist and no corroborated candidate; dichotomy skips its between-system dedup once stopped and leaves it to the ranking. The ranked list a stopped run returns is the unstopped one (test, three shortlist sizes).
- trial_error's `_search_system` reads its Budget before each `_score` (a lane; see *Measured*).

*Review.* `/code-review high --fix` returned eight findings. Fixed: the first stop rule counted candidates walked, so a ceiling-bound `quick` run ranked a smaller, differently chosen pool (findings 1 and 2, the serious ones; rewritten as above and committed in `6c4e2abbd`); a unit whose last leaf reached the cap with an empty stack read incomplete (4); `rank_candidates` computed its shortlist size twice (7). The harvest test no longer assumes one candidate per leaf (5). Declined: svd's and trial_error's in-loop dedups still take no token, because they hold a unit `Budget`, which has no truth value to read (3); a capped unit with no deadline still pays its final dedup unbudgeted, about 90 s at 20 000 distinct lattices by n² scaling, inferred (6); a list counted when a box adds no child, unreachable while `_stage_edges` returns at least two edges (8).

*Measured* (`[dev]`, macOS arm64, compiled tier on, one BLAS thread for replays):
- 13 captured units (brucite and corundum through `index_pattern`, synthetic monoclinic; dichotomy and trial_error, `tests.unit_replay`) replay to their baseline digests after the caps and the dedup stop, and again after the trial_error read (the lane's replay). Baseline at `1f2e48e7a`'s parent: brucite dichotomy hexagonal `657ce7b2`, trigonal `1d987525`; trial_error both `f14bfc55`; corundum dichotomy cubic `e3b0c442`, hexagonal `3b8953a4`, tetragonal `d8114113`, trigonal `5c29892e`; trial_error cubic `e3b0c442`, hexagonal `6f277e25`, tetragonal `e8addc35`, trigonal `397c20a8`; synthmono dichotomy `30473892`. The review round's fixes change no path an unstopped finished search takes.
- trial_error's longest gap between budget reads, before: 5.6 s (synthetic monoclinic, 75 lines), 29.0 s (wide monoclinic, 151 lines, 413 s wall on a 400 s budget), 45.0 s (triclinic P-1, 41 lines, 431.7 s on 400 s), of which scoring 41.8 s and the batch solve 1.3 s. After, at a 60 s budget with three jobs running: triclinic 60.17 s wall, longest gap 1.52 s; wide monoclinic 60.25 s, 0.65 s. Dichotomy's phase 2 had no gap over 0.32 s on any public case (synthetic monoclinic 0.22 s, orthorhombic 0.017 s, captured corundum tetragonal 0.32 s), so it is unchanged; the reporter's dichotomy overrun (780 s on 600 s) is not reproduced.
- Line counts of a synthetic harvest's lattices: cubic with four lines allowed unindexed spans 14 to 10; tetragonal's seven all index 32. So the dedup stop saves work only where line counts differ; inside one count it walks on.
- Fast selection on the final tree (`6c4e2abbd`, main merged, nothing to merge), `[dev]`, macOS arm64, load 17-38 with no other suite running: 12 694 passed, 288 skipped, 32 xfailed in 19:05. This session added four tests, all passes, no new skip.
- `tests/test_acceptance_indexing.py` on the same tree: 44 passed in 13:16.
- Added tests' cost (local junit, one run): the stopped-dedup test 0.30 s, the trial_error read 0.20 s, the frontier bytes 0.13 s, the harvest cap 0.11 s; 0.75 s in all, `tests/test_indexing_engines.py`.

*Lanes.* One lane (`session_usage.py lanes 43767e25`):

| lane | est | requests | main at dispatch | lane base | re-read | main requests | left in main | main edits after | redo | model | lane $ | main $ | in-session $ | saved $ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| trial_error-budget-reads | 25 | 48 | 264K | 74K | 0K of 26K | 3 | 12K | 0 | 0 | opus-5-5 | 2.73 | 0.29 | 4.55 | +1.52 |

Actual over estimated requests 1.92; saved 13 % of the session. Baseline replay, selective policy, at this session's 285K peak: −3 % (0-300K band, 64 sessions).

*Generality.*

The `generality-review` judge's sections, unedited, with the author's answer under each verdict that is not `holds`. The judge read the tree before the review round, so its third section judges the first dedup stop rule, since rewritten.

**`rietx.indexing.dichotomy.MAX_GRID_BYTES` (constant, tier 3, 1 GiB)**

**Verdict: weak.** The case for having a byte cap is strong. The evidence for the value 1 GiB is one synthetic case with about 3× headroom, and no test holds that headroom.

| Question | Author's answer (where) | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | "an overflow ends the grid as MAX_GRID_CELLS' does" (`_audit.py`, row `evidence`) | Once the next grid stage holds more than 1 GiB of distinct survivor lists, the grid stops early and returns the boxes it has built so far. Phase 2 still runs on that truncated set (maintainer's 2026-10-30 decision, WP § Unbounded routes). Which part of the domain survives is decided by build order, not by quality. The caller did not ask for the domain to be cut. | clear |
| 2. Ambiguity kind | Not stated (a constant row needs none) | The act of stopping at a resource limit and reporting the search incomplete is kind 1. It is one of Rule 1's protections of expensive work ("keeps the best attempt"): nobody prefers an out-of-memory kill, which loses everything, to a partial result marked incomplete. The value is not kind 1, because the right ceiling depends on the machine. | act: kind 1; value: open |
| 3. Case against | none given | A refiner on a 64-128 GB workstation running a complete triclinic search would set the ceiling higher. They cannot: it is a module constant, not a `SearchSpec` field. The warning's remedy for a capped unit is "Narrow the search … since more time changes nothing there" (`engines.incomplete_diagnostic`), so it never offers raising the cap. Whether phase 2 on a 1 GiB-truncated grid still finds the true cell is unmeasured; the maintainer asked the reporter for that count. | real, moderate |
| 4. Case for | "A search whose grid would outgrow it is reported incomplete rather than killed by the OS" (row `grounds`) | Measured cost of having no byte bound (WP § Unbounded routes, item 1): the reporter's triclinic run reached 18.4 GB at 103 min and was killed. The cell cap (400 000 cells) never caught it, because sibling boxes share one list and the cell count does not bound distinct lists. That is the reporter's private pattern, not re-run here. | strong |
| 5. Tier and source | tier 3, "rietx's own choice, a memory bound on a laptop" (`grounds`), approved 2026-10-31 | Tier 3 fits. No program default was cited or checked. `docs/practice.md` has no section on indexing memory, and I could not find one in the repository. It is not `invariant`: it changes the answer for any search above the cap that would have finished on a larger machine, and no test asserts its margin. Both tests (`test_the_grid_frontier_is_bounded_by_its_lists_bytes`) set the cap to a tiny value. | tier 3 correct |
| 6. Dataset families | "#780's monoclinic case holds about a third of it" (`grounds`); "finished units replay to their digests (tests.unit_replay)" (`evidence`) | My arithmetic from WP § Profile agrees with "a third": 165 M indices × 2 bytes (uint16) ≈ 0.31 GiB. That is one synthetic case. The replay datasets are brucite and corundum, both from one IUCr round-robin source (one family), plus a synthetic monoclinic list. Replay checks bit-identity below the cap. It verifies the code and says nothing about where the cap sits. The case where the cap fires is the reporter's private triclinic pattern. Count: one family plus synthetic, against the three the rule asks for. Headroom is about 3× on #780, and halves if a larger peak list forces uint32 indices. | weak |
| 7. What records that it fired | "INDEX_SEARCH_INCOMPLETE 'outgrew a size cap'" (`evidence`) | `search_complete[system] = False` and the warning both fire. Neither says which cap fired: grid cells, grid bytes, harvest or trial set. No stats key records the bytes held. | partial |

What would change the verdict: a test asserting the headroom on two more unrelated datasets, or a `SearchSpec` override, plus the reporter's count of overflowed units whose phase 2 still accepted the true cell.

*Author:* a `SearchSpec` override adds a name to the search's public surface, which is the maintainer's to decide, so it is not added; the value carries the maintainer's 2026-10-31 approval, and a stat naming which cap fired is left for the session that next touches the diagnostic.

**`rietx.indexing.dichotomy.MAX_HARVEST` (constant, tier 3, 20 000 leaves)**

**Verdict: weak.** The case for bounding a unit's harvest is strong. The case against this form of bound is also real. It counts raw leaves, copies included, and stops the search. The package's own trial_error engine instead removes duplicates inside its loop and keeps going.

| Question | Author's answer (where) | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | "Reaching it ends the unit as a size cap does, ``complete = False``" (`dichotomy.py` comment at `MAX_HARVEST`) | At the 20 000th accepted leaf the unit returns what it has and stops searching. Phase 2 visits boxes best first, so the kept leaves are the earliest-found. | clear |
| 2. Ambiguity kind | Not stated | As with item 1, the act is kind 1 (keep the work done rather than grow for hours). The count is the package's own choice. | act: kind 1 |
| 3. Case against | none given | The cap counts raw leaves, and a raw harvest is mostly copies. The `dedup_groups` docstring records 761 distinct lattices among bethanechol's 7 000 raw candidates. So a copy-heavy unit stops at 20 000 leaves holding perhaps 2 000 lattices and about 220 MB (20 000 × ~11 KB, the WP's pickled size). The memory failure it targets was 7 GB, about 30× higher. A less-deciding alternative is in the tree: trial_error "dedups inside its loop at `len(found) > 2000`" (WP § Unbounded routes, item 2). Deduping inside the unit would bound copies without stopping the search, and a cap would then be needed only on distinct lattices. Users who raise the per-unit budget under `preset="full"`, as the skill's large-volume advice implies, are the ones most likely to hit it. The warning's remedy ("Narrow the search … smaller max_volume …") never mentions a loose acceptance tolerance (`n_unindexed`, the number of lines a cell may leave unindexed). The WP leaves the looseness of dichotomy's acceptance unjudged. | real |
| 4. Case for | "Nothing else bounds a unit's harvest … 6 816 of 6 819 orthorhombic leaves in five minutes on one long list, 7 GB at 70 min" (`dichotomy.py` comment) | Measured on the reporter's private pattern: the harvest grows without limit, and deduping 6 819 distinct lattices costs 10.7 s, roughly as n². Extrapolating that n² (my inference, not measured), 20 000 distinct lattices would take about 90 s to dedup. So the cap also bounds time after the search. | strong |
| 5. Tier and source | tier 3, "rietx's own choice, a memory and dedup-time bound" (`grounds`), approved 2026-10-31 | Tier 3 fits. No program default was cited or checked, and I found none in the repository. It is not `invariant`: no test asserts the margin. `test_a_dichotomy_unit_stops_at_its_harvest_cap` sets the cap to 1. | tier 3 correct |
| 6. Dataset families | "about three times the largest finished harvest measured (a bethanechol unit's 7 000 leaves)" (`grounds`) | The 7 000 is recorded: `engines.dedup_groups`' docstring cites WP-1509's bethanechol set F dichotomy unit. A second figure in the same docstring is corundum's tetragonal unit, 5 037 candidates (4× headroom). That makes two families: one organic dataset and one round-robin pattern. The record does not say whether bethanechol's unit had finished or was cut by its budget. If it was cut, 7 000 is a floor and the 2.9× headroom is smaller under a raised budget. I cannot tell from the record. | weak |
| 7. What records that it fired | "the unit's count rides in `stats[\"<system>.harvest\"]`" (WP Tasks) | Yes: `stats["<system>.harvest"] == 20000` plus `search_complete` False and `INDEX_SEARCH_INCOMPLETE` "outgrew a size cap". The harvest stat is the only way to tell this cap from the grid caps. | holds |

What would change the verdict: whether bethanechol's 7 000-leaf unit had finished, and a measurement of what an in-unit dedup does to the harvest on bethanechol and corundum. If copies dominate there, a cap on distinct lattices would be the defensible form.

*Author:* an in-unit dedup does not group exactly as one pass over the whole harvest does (a later, better candidate can lead a group an earlier pass already closed), so it would move finished searches above 2 000 leaves, bethanechol's 7 000 among them; the raw cap moves no search below 20 000. Whether bethanechol's unit had finished is next session's to check.

**Not in the table: `engines.dedup_groups(cancel=, keep=)`**

**Verdict: weak.** Stopping the dedup soon after a cancel is unanimous and its cost is measured. What the stopped walk keeps departs from the package's own shortlist rule. It reaches default runs whenever the `quick` ceiling binds, and nothing records that it happened.

| Question | Author's answer (where) | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | "Once ``cancel`` is set the walk ends as soon as it has walked ``keep`` candidates … the groups returned are the full pass's first groups" (`dedup_groups` docstring) | After a stop, only the first `keep` candidates in the dedup's walk order (most lines indexed, then lowest χ²_red) can enter the answer. `rank_candidates` passes keep = 4 × 60 = 240 under the default `max_candidates=12`. Dichotomy's in-call dedup passes `DEFAULT_EVERY`'s 2 000 (`DEDUP_EVERY`). Under `quick`, `search_cancel` is a `Deadline` (`workflow.py:903-909`), so this runs on the default path for the unit the ceiling stops. | clear |
| 2. Ambiguity kind | Not stated | Stopping is kind 1. Choosing which candidates survive the stop is a pick from a ranking, so kind 2. | mixed |
| 3. Case against | none given | (a) The walk order is not the pre-rank's order. `rank_candidates` shortlists by "most indexed lines first, then smallest volume", and its docstring says why: "the truth cannot be shortlisted out by its own supercell". The stopped walk breaks ties on lines by χ²_red instead. A supercell can tie the truth on lines and beat it on χ², so the truth can fall outside the first 240 when more than 240 candidates share the top line count. (b) `keep` counts candidates walked, copies included, not lattices. With bethanechol's 9:1 copy ratio, 240 walked gives about 26 lattices, so the docstring's "keeps as many candidates as the shortlist scores" (`rank_candidates`) overstates what survives. (c) `dedup_groups` is exported publicly with `keep=0` as the default. A caller who passes a set token and no `keep` gets `[]`, which reads as "no lattices". (d) None of this was measured on a stopped run. The 13-unit replay runs without a token, so it never takes this path. | real |
| 4. Case for | "10.7 s at 6 819, so a token set while it runs waited minutes on a long harvest" (`dedup_groups` docstring); "On Linux the process grew 7.2 → 8.2 GB for minutes after the cancel" (WP item 3) | Measured: 0.11, 0.29, 1.05 and 10.7 s at 500, 1 000, 2 000 and 6 819 candidates. A second measured cost is in `VALIDATION_RESERVE_FRACTION`'s row: on 11-BM NAC, "the panel scoring after the search's stop took the reserve: 4 s overrun + 6.5 s consensus" and nothing validated. Work after a ceiling eats the validation reserve, so honouring the stop protects validation. No refiner wants Stop to wait minutes. | strong |
| 5. Tier and source | none (not a table row) | If it were rowed, the walk order and `keep` would be tier 3, rietx's own. `DEDUP_EVERY` (unaudited, on the baseline) gains a second meaning, the number of candidates kept after a stop, and its row does not say so. No program default was checked. | — |
| 6. Dataset families | WP item 3, the reporter's triclinic pattern | One private family for the timing. No family at all for what a stopped run returns compared with before. | none for the effect |
| 7. What records that it fired | none given | No field records that the dedup was cut, or how many of N candidates it walked. The unit's `INDEX_SEARCH_INCOMPLETE` "stopped" and `INDEX_BUDGET_EXHAUSTED` show that the ceiling hit, not that the ranking pool shrank. `stats["candidates.raw"]` still reports the full raw count. | missing |

What would change the verdict: a stopped-run comparison on bethanechol default mode, or on corundum under `quick`, showing the truth survives the stopped walk; or the stopped walk taking its candidates in the pre-rank's order, with a count of candidates walked recorded in `stats`.

*Author:* this judged the first stop rule, which the review also flagged; `6c4e2abbd` replaced it. The walk now stops only at the first candidate indexing fewer lines than `keep` leaders already held, so every lattice at the leading line count reaches the volume tie-break, `keep` counts lattices, `keep = 0` never stops, and dichotomy no longer passes `DEDUP_EVERY`. The ranked list a stopped run returns is asserted equal to the unstopped one, so the pool does not shrink and nothing needs recording.

**Not in the table: trial_error `_search_system` reads its Budget before each `_score`**

**Verdict: holds.** The case for is measured and close to unanimous: a budget the caller set, or the default 30 s per unit, is honoured within a second and a half instead of minutes. The case against is an unmeasured change to what default runs return.

| Question | Author's answer (where) | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | "The read changes no arithmetic, so a finished search is the same bits" (`trial_error.py` comment) | It decides nothing new. It enforces the unit budget, which also carries the run's token (`Budget.expired` reads `cancel`), inside a base instead of between bases. A unit that used to overrun now stops with fewer scored solutions. | clear |
| 2. Ambiguity kind | Not stated | This enforces a number the caller supplied or the package defaulted, so the question is whether the read is honest, not which kind of ambiguity. Kind 1 if anything: a budget is meant to hold. | n/a |
| 3. Case against | none given | `budget_seconds` defaults to 30 s per unit. On default runs the old overrun (282 s on a 60 s budget, WP item 4) was in effect extra search time, and a cell found during it is now lost. No bethanechol or indexing-acceptance run on this branch is given to show nothing moved. That benchmark's default-mode score (−6, 2026-10-13 entry) is exposed to this. A second knock-on: `VALIDATION_RESERVE_FRACTION`'s evidence includes a "4 s overrun" this change shortens, so that row's evidence may now be stale. | weak but unmeasured |
| 4. Case for | "a 60 s triclinic unit now stops at 60.17 s, longest gap 1.52 s" (WP Tasks); "one synthetic triclinic base scored for 42 s, its batch solve took 1.3 s" (code comment) | Measured on one synthetic case. The reporter measured overruns of 998 s and 1 372 s against 600 s. The WP's goal is a ceiling held "to within one unit's slice". | strong |
| 5. Tier and source | none (not a table row) | It needs no row of its own. The decision sits in `SearchSpec:budget_seconds` and `DEFAULT_BUDGET_SECONDS`, both unaudited, and their meaning tightened: 30 s no longer means "30 s plus the current base". | — |
| 6. Dataset families | one synthetic triclinic base; the reporter's private pattern | Timing only. No family measured for an answer change. | n/a for a read |
| 7. What records that it fired | "the clock rides the cut return" (test `test_trial_error_reads_its_budget_between_the_solutions_of_one_base`) | `search_complete[system] = False`, `INDEX_SEARCH_INCOMPLETE` "did not finish … within N s per system", and `stats["<system>.seconds"]`. | holds |

What would change the verdict: a bethanechol default-mode run on this branch scoring below −6 on the same machine class, with the lost set traced to a trial_error unit that used to overrun.

*Not run.* The full suite: no finished search moves (replay), and the indexing acceptance ran on the merged tree. `tests.bethanechol_benchmark` (an hour, alone): the trial_error read shortens units that used to overrun under the default 30 s limit, so a default-mode score could move; the judge asks for that run.

*Gotchas.* The dedup stop is exact only because the walk sorts most lines first and the pre-rank does too; a change to either order breaks it, and the test asserts ranked-list identity rather than the mechanism. A `Budget` is not a token: `bool(budget)` is always true.

*Next.* (1) The scheduling re-measure (last open task): whether a declared ceiling should give each engine a share, so a second engine can corroborate inside it; it needs the maintainer's view of the fairness rule. (2) Run `tests.bethanechol_benchmark` alone and compare default mode with the 2026-10-13 −6 on the same machine class. (3) If the reporter sends the count of overflowed units whose phase 2 found the true cell, apply the 2026-10-30 decision. (4) Two follow-ups with no owner, recorded in § Unbounded routes: the consensus list's 12-cell cap can drop a single-finder cell, and trial_error's monoclinic unit reached 9.2 GB; file them if this WP closes first.

### 2026-10-13 (2nd session) — the handoff's checks run on the merged tree: acceptance green, bethanechol unmoved

The checks the handoff left for this PR all came back clean. Current `main` merges in without a conflict, CI is green on the merged head, and the indexing acceptance passes on it. The bethanechol benchmark, run alone on an idle machine, matches its last record in manual mode set for set. It misses set F in default mode, but `main` misses it identically on the same machine, so the miss belongs to the search budget and not to this branch. What stays open is the scheduling task, which waits on the maintainer's choice of fairness rule.

*Done.* Merged `origin/main` (`f5ffc23`) into the branch as `ed4e9a9`, with no conflict to resolve and the WP index unchanged by `wp_index.py`. No code was written this session, and no checklist item landed. The scheduling task stays open.

*Measured* (`[dev]` with the `rietx_kernels` wheel, no jax or torch, Linux x86_64, 4 cores, a cloud container with nothing else running, load 1.3-2.1):
- CI on `ed4e9a9`: lint, fast py3.11 1-2/2, py3.14 1-2/2, jax 1-2/2 and `ci-ok` all passed (15:56-16:11 UTC). `docs` was skipped, as on the previous head.
- `ruff check src tests examples` clean. `test_docs_consistency.py` with `test_indexing_consensus.py`: 67 passed in 200 s.
- `main` moved again during the handover (`6e2f9a8`, #961, TOF). Its indexing changes are `require_two_theta` entry guards in `extinction.py`, `peaks.py`, `pick.py` and `workflow.py`, and the last of those auto-merged beside this branch's edit. On that final merged tree, `test_docs_consistency.py`, `test_indexing_scheduler.py`, `test_indexing_engines.py` and `test_indexing_consensus.py` ran 167 passed in 6:54, and ruff is clean. The acceptance file and the benchmark below ran on the `ed4e9a9` tree and were not repeated on this one.
- `tests/test_acceptance_indexing.py` on the merged tree: 44 passed, 0 skipped, 24:27 wall. This is the rerun the handoff asked for after finding 1. The macOS run before the review fixes was 41 passed and 3 skipped. Which three skip on macOS was not checked.
- `python -m tests.bethanechol_benchmark` on the merged tree, run alone: **global −9** over 20 runs (ceiling +8), **manual −3**, **default −6**. Manual matches WP-1518's 2026-09-28 record set for set: Bb, E and F at rank 1, Db at rank 2. Default finds Bb and E at rank 1 and misses the other eight; of those, only Db and F are reachable. One set took 96-111 s in manual mode and 278-565 s in default.
- Default F, the one reachable set that missed in default mode, run on its own on both trees. `main` (`f5ffc23`) took 561.7 s and the branch 528.9 and 539.8 s. All three missed in the same way: the nearest candidate is the same wrong P orthorhombic cell (7.103, 8.2435, 17.2079 Å) at rank 11, 71 160 ppm off, and orthorhombic, monoclinic and triclinic report `search_complete=False`. The budget runs out before monoclinic finishes, and the branch changes none of it.

*Not done.* `/code-review` was not run again. This session wrote no code, and the merge needed no resolution. The branch's diff had already been through `high --fix` (`282ac1cd`) and `medium`, which found seven issues, all fixed. The full suite was not run: the change replays bit-identically, and CI's fast matrix plus the acceptance file both ran on the merged tree.

*Gotchas.* The Aa default run printed `RuntimeWarning: invalid value encountered in matmul` at `indexing/qspace.py:410` (`cov_af = basis.T @ cov… @ basis`). That module is not in this branch's diff, and the F runs on `main` did not print it. Aa on `main` was not run, so whether `main` prints it too is open. The benchmark's per-run budget is wall clock, so a default-mode score is a statement about the machine. Compare one with a baseline from the same box, as done for F above.

*Next.* (1) The scheduling task: pick between the cheapest engine opening each system and a `rietx-kernels` port of the grid's box test (the previous entry sets out both). The default-mode bethanechol misses above are budget-bound in the same way, so whichever lands should rerun default mode against the −6 above on the same class of machine. (2) Post the #780 and #895 replies; #780 stays open until (1) lands. (3) Once (1) lands, the WP can close.

### 2026-10-13 — the frontier's memory fixed, Stop inside the ambiguity sweep, and a ceiling that starves svd

A monoclinic search no longer needs gigabytes. #780's multi-GB peaks came from one step: once dichotomy's grid finished, phase 2 copied the rows of every surviving grid cell at once and kept them until the search ended. On the issue's 224 Å³ case that was 6.8 GB. The same search now holds about 0.6 GB, and every finished search returns the same candidates bit for bit. Stop now takes effect within one derivative cell of the ambiguity sweep (#895). The profile also found a defect the WP did not know about. Since the dichotomy traversal lost numba, its grid alone costs 157 s of CPU on this case, so a whole-run ceiling shorter than that ends before svd starts and returns nothing, although svd alone finds the cell in 27 s.

*Done.* Tasks 1-6 and #895 are ticked; the scheduling task is new and open. The profile is in § Context. `tests/repro_780.py` rebuilds the case: its peak is the physical footprint on macOS, and `--cpu-clock` counts a ceiling in CPU seconds. Dichotomy now gathers a grid cell's rows when it pops the cell and keeps the survivor lists in the narrowest unsigned type (`_row_index_type`, uint16 here). `ambiguity_partners(cancel=)` reads the token before each derivative cell and returns `None` when stopped; `enumerate_ambiguity` then leaves the candidate out of `ambiguity_checked`. `supercell_checks` keeps no token, because it runs over at most the 12 reported candidates (10-16 ms of CPU a pair, 0.1 s on #780's run) and the gate has no unasked state for it. Task 4 adds no figure: the frontier's size is the number of grid boxes the lines let survive, which only the grid shows. The skill's `INDEX_BUDGET_EXHAUSTED` row (`references/abstention.md`) says to read `engines_run` and gives the large-volume advice. `tests/CLAUDE.md` gained the rule that memory on macOS is the footprint. `/code-review high --fix` found no correctness bug and landed four fixes in `282ac1cd`: the grid's gather cache is released before phase 2, the guard traces phase 2 alone (15 s to 5 s), and two comments described the old sweep. It declined two: one gather per cell is the intended trade, and the guard's "about a second of grid" was measured at lower load.

*Measured* (`[dev]`, with memray and py-spy installed into the venv by hand by `uv pip install memray py-spy` and used for no figure here, macOS arm64, a machine at load 70-225 for the whole session, so CPU seconds wherever a clock matters):
- #780's case, dichotomy alone. Before: 6.79 GB of footprint once the grid finished, held. After: 0.72 GB peak at 300 s of CPU, 0.58-0.61 GB through phase 2 (1.34 M boxes, no candidate yet).
- Seven dichotomy units replay to their digests, macOS arm64: brucite hexagonal `af186da4` and trigonal `ceb84493`, corundum cubic `e3b0c442`, hexagonal `05aa58a2`, trigonal `2907adc0` and tetragonal `6471da88`, synthmono `30473892`.
- The per-cell gather's CPU, two runs each beside each other: synthmono 203.0-219.1 s before, 211.6-225.3 s after; corundum trigonal 180.0-185.4 s before, 183.6-190.3 s after.
- The acceptance repro at 120 s of wall, two runs: 129.0-129.2 s of wall at load 151-172, 14.0-14.7 s of CPU, 0.22-0.23 GB, no candidate. All engines at 120 s of CPU: 131 912 boxes, svd never started, 0.34 GB. svd alone at 120 s of CPU: 11 200 calls, 53 kept, 0.26 GB, 0.2 s over its slice; at 27 s of CPU it had the lattice first.
- One ambiguity sweep on #780's cell: 0.87 s of CPU over 55 children, the slowest child's lines 47 ms.
- Fast selection, two runs at load 3-150 taking 19-38 min: before merging main 9306 passed, 181 skipped, 3 xfailed and 1 failed; after the review fixes, on main merged in, 9343 passed, 181 skipped, 1 xfailed. The one failure was `test_three_cells_a_side_build_in_no_more_than_a_moment`, a timing row that passes alone. The three added tests cost 2.94, 2.65 and 1.54 s locally (junit, `tests.added_test_times`).
- `tests/test_acceptance_indexing.py` before the review fixes: 41 passed, 3 skipped, at load ~120. `test_indexing_scheduler.py` and `test_indexing_engines.py` with the consensus and kernel files: 143 passed, 1 skipped, and the two slow monoclinic recovery rows failed on `search_complete` at load 225. Run alone they passed. trial_error's row is code this branch does not touch.

*Not run.* `tests.bethanechol_benchmark`: an hour of wall that must run alone, and this machine was shared all session. The full suite: the change is bit-identical by replay, and the indexing acceptance ran on its own.

*Gotchas.* Under this machine's load the resident set read 57 MB against 1.9 GB of footprint, so read memory through `memory_bytes`. A wall ceiling under load searches less and peaks lower, so compare peaks with `--cpu-clock`. The 2026-10-08 svd spread and overrun do not reproduce, and nothing measured here says what moved them.

*Handoff (2026-10-13).* A `/code-review medium` pass on #930 returned seven findings, quoted here as the coordinator sent them:
1. "`src/rietx/indexing/consensus.py:574` `_partners` turns a refused sweep (ValueError/RuntimeError/LinAlgError) into `[]`, and `enumerate_ambiguity` then appends the candidate to `ambiguity_checked`, so a sweep that never ran grades as 'asked, no partners' and the gate can still say 'high'." Fixed in `2307968e`: a refusal returns `None` and the loop moves on; `test_a_candidate_whose_sweep_refuses_stays_unasked` fails on the old code with `[0, 1]` against `[1]`.
2. "`tests/repro_780.py:49` `peaks()` and `WAVELENGTH` re-implement `tests.test_indexing_engines.synthetic_peaks(system, sg=, cell=, two_theta_max=)` and its `LAM`." Fixed in `0d886f05`; the list is bit-identical to the old one.
3. "`docs/skill/rietx/references/abstention.md:38` ... claims 'the grid cost 10× more CPU at 17 Å than at 11 Å', which the WP records nowhere." Fixed in `8a8f3659` by recording the numbers in § Profile, tag kept Measured: the grid's CPU at d ∈ [3, 11] Å was 0.7, 1.2, 1.4 and 1.5 s at 150, 300, 600 and 1200 Å³, and at 600 Å³ 1.4, 5.5 and 13.9 s to 11, 14 and 17 Å (one run each, load 110-180). The skill text is unchanged, so its copies need no re-sync.
4. "WP file lines 87-94: wall-clock times quoted as single figures ... quote as ranges with the load." Fixed in `8a8f3659`.
5. "`tests/repro_780.py:156` `cpu_clock()` replaces the whole `time` module inside `engines` with a namespace exposing only `monotonic`." Fixed in `0d886f05`: a module subclass forwards every name and overrides `monotonic`.
6. "`tests/repro_780.py:194` `os.getloadavg()` does not exist on Windows." Fixed in `0d886f05`; it prints `n/a`.
7. "WP handover line 87 and the PR body say '[dev] with memray and py-spy added as dev tooling' but pyproject.toml is unchanged." Fixed in the WP (`8a8f3659`) and in the PR body with this handoff. No `[profile]` extra was added.

Pending at handoff. The indexing acceptance rerun on the fixed tree was still running, because finding 1 changes what the gate reads. Run it first: `.venv/bin/python -m pytest tests/test_acceptance_indexing.py -n auto --dist loadgroup`. Then confirm CI with `gh run list --branch wp1924-monoclinic-ceiling`. The touched files pass: `test_indexing_consensus.py`, the frontier guard, `test_portability.py` and `test_docs_consistency.py`, 82 passed (`[dev]`, macOS arm64). `tests.bethanechol_benchmark` is still unrun and must run alone before the WP closes.

*Next.* (1) The scheduling task. Two answers, and the maintainer's view of the ceiling's fairness rule decides between them. One lets the cheapest engine open each system: results merge in registry order, so finished searches stay bit-identical, but the streamed order and `INDEX_BUDGET_EXHAUSTED`'s wording need checking. The other ports the grid's box test into `rietx-kernels`, held to the numpy loop leaf by leaf. It recovers the grid's speed and shrinks the window in which a ceiling starves svd, without removing it. (2) Run `python -m tests.bethanechol_benchmark` alone before the WP closes. (3) Post the #780 and #895 replies drafted in the session report.

- **2026-10-08** — created, from the 2026-10-08 issue triage (issue #780). Checked against the tree at 5d1f5f67: `git log --since=2026-10-06 -- src/rietx/indexing` shows only #726, #747 and WP-1545 work, none on memory or the deadline; no PR cites #780. Reproduced as a bounded slice only (ceilings 15-120 s; the 900 s run and the 9 GB were not attempted): dichotomy 1.9-2.4 GB inside 15 s, svd up to 2.5 GB and past its ceiling by 11-50 s. No open WP owns it: 1520 is the leaf cost of `refine_candidate` and gated on a count, 1334 and 1335 are refinement stages and reports, 1508 is closed (the traversal compiled, memory never measured).
