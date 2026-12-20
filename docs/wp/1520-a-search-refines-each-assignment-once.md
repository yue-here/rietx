# WP-1520 — a search refines each line assignment once (gated: build only if assignments repeat)

Milestone: unscheduled · Status: 🔄 2026-12-20 — counted: repeats carry 0.05-3.9 % of the refine time in 2-D units and 76-83 % on the real monoclinic unit; the gate's reading goes to Mike
Track: A long run is not one fit
Depends on: — (1509 measured the cost and built the replay harness this reuses)
Priority: P4 2026-12-20 — was P3: cost only (repeats are half a real monoclinic unit's wall, ≤ 2 % of a 2-D unit's); nothing starts until Mike reads the gate

## Goal

Answer "how often does an indexing search solve the same cell refinement
twice?" with a count, and if the answer is often, have each engine solve a
given line assignment once per unit and reuse the fit. Every finished search
stays bit-identical.

## Context

**What 1509 left.** After WP-1509, `qspace.refine_candidate` is the largest
cost in every real 2-D dichotomy unit. It is work a leaf needs, but it is not
known to be work a leaf needs *more than once*. Profile, serial, 50 Hz, `[dev]`,
Linux x86-64, 4 cores, py3.12, numba 0.67.0, numpy 2.5.3 on OpenBLAS 0.3.34:

| unit | wall | leaves | `refine_candidate` |
|---|---|---|---|
| brucite hexagonal | 106.7 s | 81 % | 42 % |
| brucite trigonal | 97.0 s | 86 % | 44 % |
| corundum hexagonal | 80.6 s | 85 % | 46 % |
| corundum trigonal | 82.7 s | 87 % | 46 % |
| corundum tetragonal | 236.5 s | 72 % | 40 % |

Real 4-D data is leaf-bound too once the traversal is compiled (WP-1508:
bethanechol set F's 30 s manual-mode unit spent 67 % in leaves). Trial and
error's synthetic monoclinic unit is 339.7 s after 1509, down from 346.5 s. Its
scoring sets are too small for 1509's index (2456 rows), so its `_score` loop is
where its time still goes.

**Why an exact memo exists.** Without a shift, `refine_candidate(q, q_esd, hkl,
system=…)` is one weighted `lstsq` plus `_covariance`, `cell_from_af` and
`cell_esds`. It is a pure function of its arguments, and inside one unit
`q_all` and `sigma` are fixed. So `(line_index.tobytes(), assigned.tobytes(),
system)` determines the fit. `refine_with_shift` is likewise pure in the fit,
the assignment and the unit's fixed inputs. A cache keyed that way returns
the same doubles by construction. No platform claim is involved, unlike
WP-1509's product and WP-1519's stack.

**Where repeats could come from** (read off the code; counted 2026-12-20, see
that handover entry):
- **`dichotomy._accept`'s anneal.** Up to `MAX_ASSIGN_PASSES` + 2 = 6 passes per
  leaf per centring. The early exit fires only after the schedule (`extra ≥ 4`)
  and compares `line_index` alone, so a schedule pass whose assignment did not
  change solves the same system again. The refinement reads the raw σ, never
  the pass's floor. *Superseded in part 2026-12-20:* since WP-2066 a list with
  lines above the driven window closes with up to `MAX_ASSIGN_PASSES` passes at
  σ, so up to 8 passes. Counted, this source is almost all of the 2-D units'
  repeats and 5 % of bethanechol F's.
- **One leaf, several centrings**, where two centrings assign the same lines
  the same hkl.
- **Sibling leaves converging on one cell.** WP-1509 found 7000 raw candidates
  holding 761 distinct cells on bethanechol F's cut unit. But corundum's
  finished tetragonal unit held 4942 lattices in 5037 candidates, so this
  source varies by an order of magnitude between units.
- **`trial_error._score`.** Distinct exact solutions (`solution_key`) that
  settle onto one assignment by the second pass. **`svd`'s loop** runs three
  passes plus a final fit.

The count decides everything. If repeats are rare the cache is overhead, and
this closes 🛑 with the numbers, as WP-1508's gate did for the 2-D traversal.

**Traps.**
- **A shared fit must not be mutated downstream.** `CandidateFit` rides inside
  each `EngineCandidate`; `found_by` lives on the candidate, but check every
  writer before handing one object to two candidates, or hand out copies.
- **The key is the assignment, not the line set.** `_accept`'s exit compares
  `line_index` only; two passes can match the same lines to different hkl.
- **Memory.** A few KB a fit; trial_error may score ~10⁵ solutions a unit. Size
  the cache from the measured count. An LRU changes hits, never answers.
- **The bar is WP-1509's**: finished units replayed to their digests, down to
  the hkl and line-assignment bytes. The harness is `tests/unit_replay.py`
  (WP-1519): `capture DIR`, then `replay DIR UNIT`. The digest is sha256 of
  `np.array([[*cell, n_indexed] …], float64).tobytes()`. **A digest belongs to
  a platform** (WP-1518: none of 1509's Linux digests reproduced on macOS
  arm64), and WP-1518, WP-2066 and later work have moved them since, so take
  the digests from the current tree on the machine that holds them. The
  2026-12-20 handover entry lists this tree's on Windows x86-64.
- **A unit cut by its budget is not held by the digest bar.** A faster unit
  reaches more boxes in the same seconds, so its candidate list moves. The
  default slice cuts real monoclinic units (bethanechol F at 30 s).
- Compare timings at one BLAS thread setting: default-thread OpenBLAS made the
  leaves' small products slower than one thread (1509: 82-94 s against 91-112 s
  on the same tree).

**Why a cut unit's cost matters** (folded 2026-12-20 from WP-2066's
inherited notes). On a private orthorhombic-F lab list (#1258) WP-2066's
extra leaf work cost 19 % more time per box, and within 60 s the search no
longer reached the truth. A dichotomy leaf now replays the swap images of C
and refines each survivor, so it does more `_accept` work than when § Context's
profile was taken. `tests/repro_780.py` (issue #780's synthetic monoclinic
case) is a leaf-bound fixture with a known cell.

## Non-goals

A faster solve for the same system. A closed-form 2×2 normal equation would beat
`lstsq` on a 2-D metric but changes the last bits and every digest, which is a
different bar and the maintainer's decision. `engines.TrialIndex` in svd's
assign-and-refine loop and in `priors._check_one`: both still scan whole trial
sets, but svd costs seconds a run (the dossier's Coelho-gate rule) and a prior
is checked once per stated cell. 1509's 15 000-row floor exists because small
sets were measured slower. Revisit only with a profile showing either one.
Dedup (WP-1518, WP-1519).

## Tasks

- [x] **Count first.** Instrument the replay (a counter keyed as above; no
      behaviour change) on the five 2-D units, synthetic monoclinic,
      trial_error's corundum hexagonal and synthetic monoclinic units, and
      bethanechol set F's manual-mode unit. Record calls, distinct keys and the
      share of `refine_candidate` + `refine_with_shift` time the repeats
      carry. **Gate:** build if repeats are ≥ ~20 % of that time on the real
      units; otherwise close 🛑 with the table.
- [ ] A per-unit cache in each engine that repeats, keyed on the assignment;
      replay every unit to its digest on both traversal paths
      (`RIETX_COMPILED=0` too).
- [ ] Tests: the cached and uncached searches equal on the fast synthetic cases
      (candidates, hkl, line indices, leaf order), and a case built so two
      passes share `line_index` with different hkl, which a line-set key would
      wrongly merge. Make each fail once on purpose.
- [ ] Re-profile the units; `tests/test_acceptance_indexing.py` once on the
      final tree; `tests.bethanechol_benchmark --modes manual`, run alone,
      before and after.
- [ ] Skill: none expected (no call an agent makes changes); say so at close.

## Acceptance

Gate reading recorded with its counts. If built: every finished unit's digest
unchanged on both paths, and the units re-profiled.

```sh
.venv/bin/python -m pytest tests/test_indexing_kernels.py tests/test_indexing_engines.py -n auto --dist loadgroup
RIETX_COMPILED=0 .venv/bin/python -m pytest tests/test_indexing_kernels.py tests/test_indexing_engines.py -n auto --dist loadgroup
.venv/bin/python -m pytest tests/test_acceptance_indexing.py -n auto --dist loadgroup
.venv/bin/python -m ruff check src tests examples
```

## References

WP-1509 (the profile, the harness, the digests); WP-1508 (the gate this copies,
and set F's leaf share); WP-1030 (why the centred pass replays at the leaf).

## Handover log

- **2026-12-20** — the count, by a ghostshift runner; nothing built, and the
  gate's reading goes to Mike. PR #PRNUM (docs only).

  An indexing search solves the same cell refinement twice almost never in a
  2-D unit and most of the time in a monoclinic one. In the five real 2-D
  dichotomy units and both trial_error units, repeated fits carry 0.01-3.9 % of
  the refinement time, about 2 % of the wall at most. In bethanechol set F's
  manual-mode unit, real data searched as monoclinic, they carry 76-83 % of the
  refinement time and 43-51 % of the unit's wall. Two synthetic monoclinic
  dichotomy units agree (83 %, 85 %). So the WP's gate, written as one
  threshold "on the real units", passes on the one real 4-D unit and fails on
  the five 2-D ones. Which reading holds is an indexing call (Mike's, by
  `docs/rulings.md`), so this session stopped at the numbers.

  *Measured* (Windows 11 x86-64, Ryzen 3900X, Python 3.12.16, numpy 2.5.5,
  `[dev]`, compiled tier on, one BLAS thread, tree `154a2f97`; the machine was
  shared with other sessions, so the walls are loaded and quoted once each).
  Method: `tests.unit_replay capture`, plus bethanechol F's manual spec and
  `tests/repro_780.py`'s case captured the same way, then each unit replayed in
  one process with `refine_candidate` wrapped in every engine module's
  namespace (src untouched). The key is every argument's bytes (q, σ, hkl, 2θ
  with dtype and shape, system, λ, shift template, max_iter), so a repeat
  returns the same doubles by construction, and the count is an upper bound on
  the WP's `(line_index, assigned, system)` key. A repeat's time is what an
  exact per-unit cache saves, less the cache's own cost (not measured).
  `refine_with_shift`'s refits are inside the count (16 calls, all in the trial_error synthetic unit;
  shift templates are absent from the other specs). Script:
  `~/.cache/ghostshift/rietx/wp-1520/count.py` (scratch, not committed).

  | unit (engine) | run | wall s | fits | distinct | repeats | fits / wall | repeats / fit time | repeats / wall |
  |---|---|---|---|---|---|---|---|---|
  | brucite hexagonal (dichotomy) | finished | 30.5 | 25 980 | 25 967 | 13 | 47 % | 0.05 % | 0.03 % |
  | brucite trigonal (dichotomy) | finished | 28.8 | 27 288 | 27 273 | 15 | 49 % | 0.06 % | 0.03 % |
  | corundum hexagonal (dichotomy) | finished | 78.7 | 77 753 | 74 723 | 3 030 | 51 % | 3.9 % | 2.0 % |
  | corundum trigonal (dichotomy) | finished | 83.7 | 80 020 | 76 882 | 3 138 | 51 % | 3.9 % | 2.0 % |
  | corundum tetragonal (dichotomy) | finished | 194.9 | 194 975 | 187 468 | 7 507 | 49 % | 3.8 % | 1.9 % |
  | corundum hexagonal (trial_error) | finished | 5.3 | 5 286 | 5 261 | 25 | 55 % | 0.5 % | 0.3 % |
  | bethanechol F manual (dichotomy) | cut at 30 s | 31.2 | 17 383 | 4 424 | 12 959 | 57 % | 76 % | 43 % |
  | bethanechol F manual (dichotomy) | cut at 120 s | 128.0 | 144 129 | 24 760 | 119 369 | 61 % | 83 % | 51 % |
  | synthetic monoclinic, direct (dichotomy) | finished | 15.2 | 1 871 | 301 | 1 570 | 6.7 % | 83 % | 5.6 % |
  | #780 monoclinic (dichotomy) | cut at 30 s | 30.7 | 19 752 | 2 931 | 16 821 | 34 % | 85 % | 29 % |
  | synthetic monoclinic via `index_pattern` (trial_error) | cut at 30 s | 30.5 | 26 050 | 26 046 | 4 | 45 % | 0.01 % | 0.01 % |

  *Where the repeats come from* (a second counter, three 30 s cuts): the share
  of repeat time whose first solve was in the same `_accept` call, that is one
  leaf at one centring. Corundum hexagonal 97 % (the anneal's schedule passes,
  § Context's first source). Bethanechol F 5 % (1 798 of 34 450 repeats).
  #780 0 % (10 of 16 380). So on the monoclinic units 95-100 % of the repeat
  time is a fit some other leaf, centring or swap image already solved. A
  skip inside `_accept`'s loop would recover about 2 % of a 2-D unit and almost
  nothing of a monoclinic one; only a unit-wide cache reaches the repeats that
  matter. Peak memory of the counted process: 258 MB on bethanechol F at 30 s
  and 120 s, 759 MB on the three-unit run.

  *Digests on this machine* (uninstrumented results, since the wrapper returns
  the real fit): brucite hexagonal `f6c20ee7`, trigonal `16a9d360`; corundum
  hexagonal `0f0e5b61`, trigonal `09da8212`, tetragonal `2bb1b4c3`; synthetic
  monoclinic direct `04d9ad7a`; corundum hexagonal trial_error `45f43610`.
  None was compared with a Linux run.

  *Gate verdict: split, so not read.* "≥ ~20 % on the real units" passes on
  bethanechol F (76-83 %) and fails on the five 2-D units (0.05-3.9 %). The
  gate does not say whether it means every real unit, any, or the pool. A
  build also moves what indexing returns on budget-cut units (a faster unit
  reaches more boxes in its 30 s slice), which the WP's digest bar does not
  cover. Both reasons stop the build here. *Inherited* was folded into
  § Context and the traps (the leaf-share re-measures are answered by the
  table's "fits / wall" column; WP-1518's and WP-1519's digests and harness
  went into the bar trap), and § Context's pass count is marked superseded in
  part (WP-2066 raised it to 8).

  *Gotchas.* The machine's memory pressure killed two background replay runs
  (not this process: 258 MB). The finished-unit rows come from the first run,
  which died during the trial_error synthetic unit; that unit and bethanechol
  F were re-run in the foreground with a budget. This runner skipped
  `/wp-start` step 4b (the early draft claim PR) and opened the PR at
  handover. The blind check ruled 4b binds runners too, since the shift's
  claim ref on origin is invisible to a contributor on a fork.

  *Settled by Claude under the written rules, checked blind:* Status 🔄
  (TEMPLATE.md's vocabulary: a task is done, and 🛑 would read the gate);
  Priority P4, was P3 (TEMPLATE.md's rubric, "down a rung when nothing in it
  can start, waiting on a decision nobody has taken"; this session's own pick
  was to keep P3, and the checker's reading of the rule was adopted).

  Next: Mike reads the gate. (a) If a pass on the real monoclinic unit is
  enough, build task 2 for dichotomy only, as a per-unit cache keyed on the
  assignment. Decide then whether 2-D units carry it (its hit rate there is
  0.05-3.9 %, so it is overhead unless its cost is below that) and accept that
  cut units return different lists. (b) If the gate means every real unit,
  close 🛑 with this table, and file the monoclinic repeats as their own WP
  with bethanechol F and #780 as fixtures.

- **2026-09-28** — filed from WP-1509's *Next* (item 3: `refine_candidate`'s
  per-pass `lstsq`, and the index in svd and priors, fenced here with the
  reason).
