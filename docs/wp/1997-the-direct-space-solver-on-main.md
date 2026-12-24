# WP-1997 — the direct-space solver on main: site classes, kernels, chemistry, engine and entry point

Milestone: structure-solution · Status: 🔄 2026-12-22 — the four solver defects #2081, #2077, #2075, #2076 fixed in PR #2108; the site classes (PR #1013), the solve kernels' crate source (PR #1015), the chemistry terms (PR #1016), the engine (PR #1153) and the entry point's machinery (PR #1262) landed from outside; `rietx-kernels` 1.4.0 is published and the floor raised (PR #1419); the grade, the defaults, racing and the engine's attribution rows remain
Depends on: 1902 (shipped, the cost); 1901 soft (the map, needed only by completion); 1940 (shipped, the kernel crate)
Priority: P2 2026-10-17 — a feature the open milestone was opened for, and three outside PRs (#1013, #1015, #1016) wait on this number

## Goal

`solve_seed` takes a verified cell, a space group and a composition, and returns
a ranked list of structure candidates with their evidence. It has no
`.structure`, and its one gated singleton is `best_or_none()`. It runs on the
cost WP-1902 built, over the Wyckoff classes of the group, with the chemistry
terms reported beside χ², and its inner loops are in `rietx-kernels`.

## Context

**Where this comes from.** Issue #562 (@mustachefeeling) scoped the work and
WP-1515 recorded the scoping. WP-1515 builds nothing, and its non-goal says
nothing from the contributor's spike merges as it stands. The spike predates
WP-1940 and is about 2 100 commits behind `main`. So each chunk below is
rebuilt on `main`, one PR each, branched off `main` and none stacked.

**The cut.** The contributor proposed it on #562 on 2026-10-16, and the
maintainer cut this WP for it on 2026-10-17.
1. The site classes (#1013), a prerequisite the 2026-09-30 review placed before
   the engine.
2. The solver's compiled kernels (#1015), WP-1515's S4 restated as the solver's
   own throughput kernel.
3. The chemistry terms (#1016), WP-1515's S3.
4. The engine, WP-1515's S2a.
5. The entry point, WP-1515's S2b.

The first three are open as PRs, each saying "WP number pending". The last two
are not yet opened.

**What is on `main`.** `solve/cost.py` (WP-1902): the profile χ² as a quadratic
form in the intensity vector, χ²(I) = c − 2rᵀI + IᵀMI with M = ΩᵀWΩ, floored by
its own least-squares solve, and refusing by name a magnetic phase, a
Rietveld-mode model, a satellite and a poor extraction. The engine calls it. It
never calls `predict()` in its loop.

**The design that is decided** (#562, 2026-09-30, and WP-1515's Inherited
entries at the time):
- The answer is a list. `high` needs agreement across independent seeds, and
  every grade ships provisional under a versioned thresholds contract, like
  `indexing_thresholds_version`. The prototype's blind-contrast threshold is
  proposed, not validated, and the Kabova et al. (2025) bars are "worthy of
  close inspection" and not pass bars.
- Special positions and Wyckoff-class enumeration are in from the start
  (amendment (b)). The enumeration reuses `symmetry.site_orbit` and
  `wyckoff.site_constraints`, so there is one orbit authority.
- A prior-off control arm of at least two seeds runs every time. If its leader
  is structurally different and at least 10 % better in χ², the prior-on leader
  is capped at `low` (amendment (c), `prior_excludes_better_fit`).
- The ladder is planned and has no burn-in. Its top temperature is the
  χ²/χ²_floor spread of random structures, and its replica count comes from
  Earl & Deem (2005), eq. 3, at C_v = n_par/2. The contributor's paired
  measurement on a synthetic P2₁/c set at 600 k evaluations per seed gave
  ≥ 17/20 seeds at 18 and 24 DOF and ≥ 15/20 at 30. The regression arm is the
  fixed ladder, reproducing the earlier numbers bit for bit. Swap acceptance is
  recorded per pair and not gated. Nothing is promised above about 30 DOF.
  These numbers are from a private prototype and are targets until the engine
  PR measures them on a public set.
- A term is reported beside χ² and never folded into it. The numpy path stays
  as the fallback and the oracle for every kernel (WP-1115's rules).

**Seams that cross chunks.**
- `model/compiled.py` gets the three entry points in #1015, with the names in a
  new `SOLVE_NAMES` beside `KERNEL_NAMES`, since nothing in `src/` calls them.
  The engine's first caller moves them into `KERNEL_NAMES` and raises
  `KERNEL_FLOOR` to 1.4 in the same change. It also carries the release note
  that rietx needs rietx-kernels 1.4.
- The kernel's contact term loops over the 27 cells around the minimum image,
  which holds every contact only while r₀ is under 1.5 plane spacings. #1015
  refuses past that bound by name, with the wording of `site_clash` in #1016.
  The engine dispatches between them and treats both refusals alike.
- A new kernel bumps the crate's minor. The `kernels-v1.4.0` tag follows
  `docs/RELEASING.md` § The kernel wheel, and the maintainer pushes it.
- The answer type moves `SCHEMA_VERSION`, which WP-1343 and PR #522 also
  contest. The entry point waits for the maintainer's call on timing. A solve
  `Capabilities` field is a registry arm, not a `features` boolean.
- #1016 carries #675's radii tables (Shannon, Pyykkö and Pauling) and its
  `ATTRIBUTION.md` rows. #675 closes as merged into #1016.

### The four solver defects of 2026-12-08

**2026-12-08, from the issue triage: four solver defects, each reproduced at
`be05e4760`** (macOS arm64, `[dev]`, the issues' own synthetic scripts, numbers
matching the issues to every printed digit). All four should be fixed before
`solve_structure` is exported. #2076 and #2081 share a seam (which reflection
list and which Ω columns a cost carries), so #2081 goes first.
- **#2081: `SolveCost.from_model` drops the column of every reflection the held
  structure extinguishes exactly.** It reads Ω's factor as intensity over the
  held |F|² and zeroes it where that |F|² is 0 (`cost.py`, `omega_lines`'
  `ref > 0`), so a held atom on a special position or at a pseudo-translating
  coordinate empties those columns. Noise-free Imma data on an Immm list with
  Sr held at (0, ¼, z): 4 of 85 columns empty and a floor of 84.18 where it
  should be 0; the generic-position and `blind_structure` arms give 0 empty
  columns and floor 0. Under `nuisance="pawley"` the nuisance phase keeps 81
  of 85 columns. Which reflections drop is decided by rounding (34 of the 38
  extinguished ones sum to ~1e-28 and survive). `from_pawley` blinds its
  structure and is unaffected. `_refuse_silent_absence` checks satellites and
  off-line-0 nuisance reflections, not this. The issue's options: (a) a third
  refusal case there, read-only, so every accepted cost stays byte-identical
  (the shape #648 gave the other two); (b) read the factor from the compile
  without the held atoms (a new accessor beside `_total_f2`, re-running the Ω
  acceptance test); (c) a new signature that blinds, duplicating
  `from_pawley`. Also a defect of WP-1902's cost (✅), placed here because
  this WP owns the solver on main and #2076's fix rests on it.
- **#2076: the group race scores every candidate on the cost's own
  reflection list.** `workflow.py` builds each candidate's `Scattering` on
  `cost.hkl` and `_group_phase` changes only the symbol, so a candidate whose
  Laue group is below the cost's, or which allows a reflection the list lacks,
  gets a wrong χ², and the race ranks every group's candidates by χ² in one
  list. Reproduced: a P4/m truth scores χ²/floor 1.008 on a P1 list and 1.440
  on a P4/mmm list (a P4/mmm-symmetric positive arm agrees to 1.6e-14); a
  race of [Pna2₁, P112₁] on a Pna2₁ cost, data from P112₁, leads with a
  1.087 structure that beats both the truth (1.175) and its mirror (1.172) on
  that list, while on the P112₁ list the truth scores 1.080 and the race's
  leader 1.079. No check on `space_groups=` compares a candidate with the
  cost's list. The reporter posted "Ruled by Mike, 2026-12-07" for option
  (b): refuse a candidate unless the cost's Laue group is contained in its
  own and every reflection it allows is in the list, naming the remedy, and
  race several groups on one form built on their lowest common list
  (provisional: revisit if a 100-plus-atom case costs more than 5× per
  evaluation there). Solver decisions are not among the paths delegated to
  Mike (`docs/rulings.md`: magnetic and distortion modes), so that reads as
  the contributor's proposal and the session working this settles it under
  the funnel. The refusal half is Rule 4's new-API test (a call the code
  cannot honour raises before any work, naming the fix). The race-form half
  may instead refuse a multi-group race until S9 (#677) exists, which the
  WP's non-goals fence; it amends #677 item 3 either way. Groups compare as
  operations in one cell, never by symbol.
- **#2077: a composition whose site assignment has no free parameter stops
  the run.** Every random structure is the same one, so the spread
  `random_spread` reads is 0 and `Ladder.planned` raises `t_top 0.0 must be
  positive and span 30.0 above 1` (`tempering.py`) before any search, naming
  neither the composition nor a fix, and the run's other assignments are never
  searched. In P4/m, `{"Sr": 1, "O": 1}` has 12 assignments, all fixed;
  `{"Sr": 1, "O": 2}` has 28, 20 fixed. A declared `units=` set with no free
  parameter raises the same way. The fixed truth of the CsCl-type toy scores
  χ²/floor 1.0057 when scored once. The issue's fix: score a fixed assignment
  once (cost plus clash term) and enter it in the race as a candidate, since
  refusing it would drop the truth here; a composition whose assignments all
  have a free parameter returns today's candidates bit for bit.
- **#2075: the solve reads a time-of-flight neutron source as X-ray.**
  `Radiation.from_instrument` (`moves.py`) sets `neutron = src.kind ==
  "neutron_cw"`, while the forward model treats every flight-time bank as
  neutron. Latent: no `SolveCost` can be built from a bank (it needs the
  derivative bases, which the bank model refuses), so it bites the day one can
  (#193's rungs). Either fix closes it: read every neutron kind as neutron, or
  refuse a source kind the solve has not been checked against. Acceptance: a
  test over every source kind compares `.neutron` with the forward model's
  own choice.

### Inherited

- **2026-12-22, from WP-2345 (several patterns in one search, PR #2460).** `solve_structure` takes
  lists for `cost=` and `instrument=`, with `weights=`. Two things fall here.
  (1) At export, the solver's skill reference gains a row naming the joint terms: the two lists,
  `weights=`, `SolutionResult.patterns` and `StructureCandidate.pattern_chi2_ratio`.
  (2) Before export, weigh a cost that carries its own fitted source, so no instrument list can be
  given in the wrong order. `SolveCost` already records the probe and the wavelength.
  No cost is compared with `phase`'s own cell, with one pattern or several.
- **2026-12-09, from WP-2343 (pore content).** A `FreeSite` on a position with no free
  coordinate is held by the search (`solve/moves.py:262`), so a pore centre on such a
  position already enters the solve cost as fixed content, at the occupancy and B declared.
  A pore centre on a position with a free coordinate has no way to be held, and its
  occupancy and B never refine during a search. Whether either matters waits on Yue's
  choice of form in WP-2343. Nothing to do until the ruling.
- **2026-12-06, from WP-1515's close: notes for the S9 (#677) and S8 WPs when
  they are cut.** Both are this WP's non-goals and neither has a WP yet. (1) From WP-2109's close
  (2026-11-07): `SolveCost.from_model` builds the orbit layout whenever it gets a
  `group`, and `from_pawley` always passes one, so every extraction pays for
  orbits nothing reads until S9 exists. S9 decides whether to build them at
  first use. The contributor's PR #1420 comment of 2026-11-05 raised this and a
  redundant `group=` argument; neither has a ruling. (2) From WP-1919's close
  (2026-11-01): #677 step 7 can start from `subgroups.maximal(group)`
  (`crystallography/representation/subgroups.py`, PR #1189), which gives each
  maximal subgroup with its (P, p) to the standard setting in exact arithmetic.
  Issue #677 holds the whole design and its six open questions. (3) For S8,
  the corpus, from the 2026-09-30 review of #562: grades are validated on a
  public held-out set frozen before the run; a corpus file fetched "at test
  time only" means a network fetch in the suite, and the precedent is that a
  file with no grant is not vendored; COD (CC0) and IUCrData (CC-BY) each need
  a `tests/data/README.md` row.
- **2026-11-29, from WP-2238: search constants close on a benchmark.**
  `generality.md` § The rule ("A search heuristic closes on a benchmark") lets the judge
  approve a solver constant that only shapes the search, and a `rietx.solve` default too,
  on three conditions. A race round's length is judged with the race's discard, and the
  race winner keeps the full rule. `MAX_SITE_ASSIGNMENTS` is a search heuristic but does
  not pass yet: its row gives only the largest case seen (4 000). It needs how often the
  cap fires on known-answer kits, a synthetic case that reaches it (a 315-atom
  one-species R -3 m cell does), and whether the kits chose the value.
- **2026-10-05, from WP-1515 (#677): space-group competition is a later WP.**
  `high` is for now "high, given this group". The #677 design (candidates from
  the unrefuted extinction classes, group leaders compared by ΔBIC on χ²_CI at
  N_clump, `space_group_confidence`, an extraction retry, a four-outcome
  acceptance table) is not part of this WP. The radii half of #677 lands in
  #1016.
- **2026-11-01, from WP-1991 (PR #1274): a site-assignment test's wall-clock
  budget is a load sensor.** `tests/test_site_classes.py::
  test_an_unplaceable_species_does_not_enumerate_the_others` asserts the call
  returns within 15 s. It took 12.2 s alone and 18.0 s in the fast suite under
  `-n auto` (macOS arm64, `[dev]`), where it failed once on a branch that does
  not touch site classes. `tests/CLAUDE.md` § Budgets in tests asks for a
  budget several times the serial cost, or a count-based assertion.
  *Fixed 2026-12-22 by WP-2413*: the cost was a cubic sum in `count_site_assignments`, now
  0.64 s against the 15 s. Delete this item on arrival.

## Non-goals

- Charge flipping (WP-1515's S6a and S6b) waits for a public case that defeats
  direct space.
- The difference-Fourier map is WP-1901, and completion by difference Fourier
  (S5) needs it. The contributor asked on #562 whether direct space may land
  before 1901, and that order is the maintainer's to rule on. The engine does
  not need the map until S5.
- A general compiled |F|² kernel. `structure_factor.py` is untouched.
- Rigid-body fragment moves (the rigid-bodies milestone's R0 and R1). Free-atom
  moves come first.
- Space-group competition, preferred orientation and Z′ (S9, #677), mixed
  occupancy in the enumeration, and reducing assignments by the affine
  normaliser.
- The GUI run kind and candidates panel (S7b), and the acceptance corpus and
  scoreboard (S8). Each gets its own WP when its chunk is cut.
- Nothing from the contributor's spike merges as it stands.

## Tasks

Each item is one PR off `main`. Check off as they land.

- [x] Site classes (#1013): `crystallography/site_classes.py`, `site_classes()`,
      `site_assignments()`, an exact count and a named refusal past
      `MAX_SITE_ASSIGNMENTS`, checked across all 564 gemmi settings
- [x] Solve kernels (#1015): `kernels/src/solve.rs`, rietx-kernels 1.4.0, three
      entry points in `model/compiled.py`, `tests/test_solve_kernels.py`; after
      merge, the `kernels-v1.4.0` tag
- [x] Chemistry terms (#1016): `solve/chemistry.py`, `Composition`, the
      minimum-image contact term, the coordination prior and `CandidateCost`;
      #675's radii tables; #675 closes as merged
- [ ] Engine: sites from the site classes, moves, and the planned parallel
      tempering on WP-1902's cost, calling the kernels with the numpy functions
      as fallback and oracle; the prior-off control arm (amendment (c));
      candidates clustered across seeds, symmetry-equivalent and enantiomer
      solutions as one; `SOLVE_NAMES` into `KERNEL_NAMES`, `KERNEL_FLOOR` to
      1.4, the release note; `ATTRIBUTION.md` rows for DASH (MIT), FOX (GPL-2),
      GALLOP (GPL-3), Superflip, the TOPAS reference § 10.23, Kabova and Earl &
      Deem
- [ ] Entry point: `solve_seed`, the answer type with no `.structure`, the
      provisional grades and their versioned thresholds contract, the events,
      and the #998 checkpoint, resume and progress
- [ ] Racing replaces the halving race's fixed drop (Yue, 2026-10-31, on
      #1262): several independent seeds per site assignment in round 0, and an
      assignment dropped only when its best J is worse than the leader's beyond
      the seed-to-seed spread, measured on a composition where round 0 is close.
      The first task of the solver PR after the entry point. `solve_structure`
      stays unexported from `rietx` until it lands
- [ ] Tests (unit; the acceptance rows above) + the ladder's measurement on a
      public synthetic set
- [x] #2081: `SolveCost.from_model` refuses by name a reflection whose column the
      compiled atoms leave empty (the issue's option (a), read-only)
- [x] #2077: an assignment with no free parameter is scored once and listed,
      never handed a ladder
- [x] #2075: the solve's radiation reads every neutron source kind as neutron,
      checked against the forward model's own choice per kind
- [x] #2076: a candidate group checked against the cost's reflection list
      (settled under the decision funnel, or written up for Yue)
- [ ] Skill: none until the entry point is public, then its routing row (root
      CLAUDE.md § skill)

## Acceptance

The commands the three open PRs state, on the PRs' own platforms:

```sh
.venv/bin/python -m pytest tests/test_site_classes.py tests/test_docs_consistency.py -n auto --dist loadgroup
.venv/bin/python -m pytest tests/test_site_classes.py::test_every_setting_matches_spglib -m slow -n 0
.venv/bin/python -m pytest tests/test_solve_kernels.py -q
.venv/bin/python -m pytest tests/test_solve_chemistry.py tests/test_solve_cost.py -n auto --dist loadgroup
.venv/bin/python -m ruff check src tests examples
```

The engine and entry-point PRs add their own rows here when they are opened.
Their bars are WP-1515's: simulated structures recovered within 0.10 Å by at
least two of four seeds, symmetry-equivalent solutions clustered as one, no
`.structure` on the result, `best_or_none()` is `None` for one finder, and a
cancelled run returns what it has.

## References

- Issue #562, and its 2026-10-16 comment with the cut. Issues #677 and #998.
- WP-1515 (the scoping), WP-1902 (the cost), WP-1901 (the map), WP-1940 (the
  kernel crate).
- PRs #1013, #1015, #1016, and #675 (the radii tables, folded into #1016).
- David (2004), *J. Appl. Cryst.* 37, 621: the Rietveld and correlated-intensity
  costs (abstract read only).
- Earl & Deem (2005), *Phys. Chem. Chem. Phys.* 7, 3910, § 2.3: replica ladders.
- Favre-Nicolin & Černý (2004), *Z. Kristallogr.* 219, 847 (FOX is GPL-2:
  concepts only).
- Spillman & Shankland (2021), *CrystEngComm* 23, 6481 (GALLOP is GPL-3:
  concepts only).
- Kabova et al. (2025), *Acta Cryst.* C81, 559: proposed bars, to be checked
  against the paper's text before they become constants.

## Handover log

- **2026-12-23** — PR #2556. The solve cost's χ² floor now cuts the rank of its overlap
  matrix on columns scaled to unit length (`solve/cost.py::_floor_intensities`). Before, the cut
  read unscaled columns, so a declared texture, which only rescales columns, could change how many
  directions it kept. Raised by the runner on issue #2531 (list reflections further past the
  data), whose wider list made three FAP rows of `tests/test_solve_cost.py` fail. Ghostshift runner.
  - *Reach on main.* Only an extreme declared texture reaches it. NAC over the test's own limits
    at a March-Dollase r of 0.15 lost one direction of 52, and its floor moved by 2.2e-4 of
    itself. At r = 0.2 one trimmed range moved by 2.3e-4. FAP at r = 0.2, 0.3 and 2.5 moved by
    up to 1.1e-10. Between r = 0.4 and 1.5, and on 60 random range ends at r = 0.6, nothing moved
    above 1e-12. With the scaled cut every one of these agrees to 7e-15.
  - *The claim that scaled columns make every row agree* holds for the rank. With the list
    20° past the data, all FAP textures keep 242 directions, and the floors still spread by about
    1e-10 of themselves (3e-4 before). Those are real directions the data barely measure, with
    scaled eigenvalues of 1e-9 to 1e-11. So #2531 will still meet the 1e-12 bar of the three FAP
    rows, and has to restate that bar rather than the cut.
  - *The cut* is `NUISANCE_RCOND` (1e-12), already the module's own. Machine epsilon times N, as
    `np.linalg.lstsq` takes it, was tried first and is too low: M₀ − V·Vᵀ cancels, and its
    rounding reaches 7e-14 on the scaled diagonal.
  - *Test.* `test_the_floor_s_rank_cut_does_not_follow_the_texture` fails with the old line put
    back. `tests/test_solve*.py`: 319 passed (macOS arm64, `[dev]`, Python 3.12). No pinned
    number moved. `intensities` stays the minimum-norm solution and has no reader in `src/`.
  - No release note: the solver is not exported.

- **2026-12-22** — PR #2108 taken over by a second ghostshift runner and brought up to main.
  The four solver defects of 12-07 and 12-08 all still occurred on main, so all four fixes
  stay. They now also hold for a search over several patterns, which main gained in PR #2460
  after this branch was written. A race that names a space group one of the patterns cannot
  score is refused, and the message says which pattern. A review found that the same check
  refused some valid groups by chance and let some wrong ones through. Both are fixed. The
  question about the checkpoint file is withdrawn, because the file no longer changes.
  - *Reproduced on main* (`f9ef3fb51`, macOS arm64, `[dev]`). #2081: 4 of 85 columns empty,
    floor 84.18 on noise-free data. #2077: `ValueError: t_top 0.0 must be positive`, from
    one pattern and from two. #2075: a time-of-flight bank read as X-ray where the forward
    model reads it as neutron; its CIF said `x-ray`. #2076: a P4/m structure scores
    1.92 × floor on a P4/mmm list and 1.01 on a P1 list.
  - *Merge.* `refine.py` and `io/exporters.py`: both sides' imports, main's `?` for an
    unstated geometry beside this branch's `NEUTRON_SOURCE_KINDS`. `solve/workflow.py`: main's
    joint path with this branch's `score` unit and list check inside it. This file: the
    defects' text stays under Context, and main's two new `### Inherited` items stay, less
    the third part of WP-2345's, done here.
  - *Several patterns.* `_refuse_list_misfits` reads every `JointCost.costs` list and names
    the pattern. A `score` record fills `chi2_patterns`, so its candidate has
    `pattern_chi2_ratio`. `patterns.mispaired` reads `NEUTRON_SOURCE_KINDS`. #2081's refusal
    acts when each cost is built, so it needed nothing.
  - *`/code-review high --fix`*, four findings, three fixed, each with a test that fails
    without the fix:
    - The list check wanted every member of a candidate's orbit in the list. On a cell
      refined in the lower group the members split in d, and one can fall past the range's
      edge. P m m m on a P 1 2/m 1 list (β = 89.98°) was refused at 14 of 200 upper limits,
      with a message saying the lower group extinguishes the reflection. Each member is now
      read at its own d.
    - The check read the list's own first and last d. An extinguished outermost reflection
      lies past them: P 6/m passed on a P 6₃/m list whose (0, 0, 1) is in the pattern.
      `SolveCost.d_range` now states the d the fitted points reach.
    - `blind_structure`, the remedy the #2081 refusal names, kept a phase's declared
      `intensities` (WP-2321), so the blind compile read those and the refusal came back.
      The same gap made `from_pawley` score the true structure at 702 × floor where the
      solved phase was declared `"pawley"`.
    - Not fixed: fixed assignments that differ by an allowed origin shift are listed apart,
      so a leader's `margin_to_next` can be 0 against its own copy (SrO in P4/m, ranks 1 to
      4). Merging them is the affine-normaliser non-goal. `StructureCandidate`'s docstring
      says so.
  - *Settled by Claude* (a blind `decision-check` made the same pick): a `score` unit is not
    written to the checkpoint, and a resumed run scores it again. Grounds: the file saves
    search time, and one evaluation takes 0.001 s; a resume already replans every ladder.
    The file then holds what Yue ruled `/2` to hold on 2026-12-22, so the string stays.
    Alternatives: write the records under `/2`, which breaks the constant's own rule ("a
    change to what it holds is a new string"), or under `/3`. Both are stored-format changes
    and would have gone to him. The old ground, that `/1` was never released, is false since
    1.14.0. `SolutionResult`'s JSON still carries `score` records; that is the reader-output
    call settled on 2026-12-10, and an older file still loads.
  - *Release note*: `2108.files-that-change.md`, the time-of-flight CIF alone, since the
    solver is unexported.
  - *Other PRs.* #2230 (Mike's follow-ups to #1262) changes `solve/workflow.py` and
    `tests/test_solve_entry.py` too. It merges cleanly with main today and will conflict in
    `workflow.py` once this lands. #2464 merges cleanly with this branch.
  - *Verified* (macOS arm64, `[dev]`): fast suite (`-m "not slow"`) on main
    `4b132fb21` merged in: 19653 passed, 590 skipped, 31 xfailed, 0 failed. Every solve test
    file with its slow rows, plus the time-of-flight, exporter, riding-hydrogen,
    docs-consistency and audit-table files, one merge earlier (main `02b3beb7c`): 638 passed,
    9 skipped. The four solve files main's later merges could reach, the time-of-flight file
    and docs-consistency, slow rows included, again on `4b132fb21`: 288 passed, 9 skipped.
    The branch's 17 added tests cost 21.0 s in that fast run, 11.4 s of it the
    mixed-composition solve and its resume, which needs a whole search to have a race to resume.
  - Next: merge #2108, then #2230 on top of it. After that the open tasks above, the grade
    and the defaults first.

- **2026-12-10** — the decision funnel's pass over PR #2108 (a ghostshift runner, no code).
  The three reader-visible additions stand as written: `ExtractionRefused("empty_column")`,
  the `SolveRefused` for a group the cost's list cannot hold, and `UnitKind` "score" with
  its `None` fields. Settled by Claude under the reader-output delegation
  (`docs/rulings.md` § Delegations, 2026-11-22) and Rule 4, since each refusal names its fix
  before any work. A blind `decision-check` agreed (clear call), and found "score" has its
  writer. It routed two calls away, as the batch already had. The checkpoint string (/1 or
  /2) waits on Yue as a stored-format change; the checker's lean is (b), the rule
  `solve/workflow.py` states. The time-of-flight CIF's radiation label is Mike's, under the
  2026-12-09 trigger; it corrects a wrong `x-ray`, so no choice is open there.

- **2026-12-08** — PR #2108, by a ghostshift runner. The four solver defects filed on
  2026-12-07 and 12-08 are fixed (#2081, #2077, #2075, #2076). A cost built from a
  structure that leaves a reflection with no intensity is now refused by name. Before,
  its quadratic form silently carried no information there. A composition whose site
  assignment has no free coordinate now lists that structure with its exact χ². Before,
  the run raised before any search. A time-of-flight bank now reads as neutron in the
  solve and in the refinement CIF. The CIF half was live: a TOF fit's CIF said x-ray.
  A candidate space group the cost's reflection list cannot hold is refused before any
  work, naming the remedy. Before, it got a wrong χ² and could lead the race. One
  question is left for Yue, about the checkpoint format (below).
  - *Done.*
    - #2081 (option (a), read-only): `solve.cost._refuse_empty_columns` refuses
      `ExtractionRefused("empty_column")` for an in-range reflection whose column
      `omega_lines` would drop, on the solved phase and on a `"pawley"` nuisance phase.
      It tests the drop's own condition, so a zero scale is caught beside |F|² = 0.
      Every accepted cost is byte-identical (tested over the generic and blind arms).
    - #2077: a search with `space.n_par == 0` is one `score:<group>[:a<i>]` unit,
      `UnitKind` `"score"`, with `t_top`/`rng_seed` None. It is never raced or laddered.
      Its candidate has `n_finders` 0 and no control evidence, ranked by χ² with the rest.
    - #2075: `schemas.instrument.NEUTRON_SOURCE_KINDS` is the one set. The solve's
      `Radiation`, the CW compile, both CIF exporter sites, the riding-H picker,
      `exporters._dispersion` and `refine._species_fallback_diagnostics` read it.
      The test compares each kind of the schema's source union with the compile's choice.
    - #2076: `workflow._refuse_list_misfits`, called before `_searches`. A candidate
      passes when every orbit the list merged lies inside one of its orbits, and every
      reflection it allows over the list's d range (at the cost's own G*) is in the list.
      Both are tested on operations in one cell, so a setting is judged by what it is.
    - `/code-review high --fix` found two defects, both committed with a test or a
      reason: the d range was read at `phase.cell` rather than the cost's G* (a 0.1 %
      cell offset refused a group the list holds), and `merge_seed_results` listed a
      pooled race or score unit as not run.
  - *Settled for you* (blind decision check agreed with every pick):
    - C1, #2081: refuse on the empty column, not only on |F|² ≤ 0. Grounds: fix the
      class; the narrower test certifies a cost `omega_lines` still empties.
    - C2, #2077: score a fixed assignment once and list it, rather than race it with a
      constant J (which can cut chains still descending) or refuse it (drops the truth
      at χ²/floor 1.0057). Grounds: the issue's acceptance and Rule 1's second kind.
    - C4, #2075: one set read everywhere, rather than the solve alone or a refusal of
      unchecked kinds. Grounds: Rule 5 Convention, a convention found wrong is changed
      everywhere; the CIF sibling was live.
    - C5, #2076: containment on operations, rather than refusing any group that differs.
      Grounds: Rule 4; a higher-symmetry candidate on a lower list scores to 1.6e-14.
    - C6, #2076: no further code for the race form. A multi-group race runs when the
      caller passes a cost extracted on the lowest common list, which the refusal names.
      Alternatives: refuse every multi-group race until S9, or build the form inside
      `solve_structure` (a new signature, S9's work). Grounds: the WP's non-goal and
      Rule 5 Direction. This does not rule on #677 item 3, which stays Mike's proposal
      with its open questions with Yue.
  - *Question for Yue* (stored-format trigger; withdrawn 2026-12-22, see that entry): the checkpoint and the merged
    `SolutionResult` JSON now may hold a `"score"` record with `t_top` and `rng_seed`
    null. The format string stays `rietx-solve-checkpoint/1` (option (a)), since no
    release has written the format and no old file can hold a fixed assignment (old code
    raised first). The alternative (b) bumps it to `/2`, which `workflow.py`'s own rule
    ("a change to what it holds is a new string") asks for; the first shipped string
    would then be `/2` and `docs/releases/unreleased/1262.new.md` needs editing. Answer
    (a) or (b).
  - *Measured* (`[dev]` venv, macOS arm64): `{Sr:1, O:1}` in P4/m: 12 score units,
    truth at χ²/floor 1.0057, 0.2 s. `{Sr:1, O:2}`: 20 score units and a race over 8,
    5.6 s. Two free-only compositions give the same `comparable_json` sha256 on this
    branch and on main. #2076: P4/m truth scores 1.44 × floor on a P4/mmm list against
    1.008 on a P1 list; both are now refused or run as the containment says.
    Fast suite on the final code (`-m "not slow"`): 17348 passed, 497 skipped, 31 xfailed,
    0 failed. The run before the `_NAMED` fix had 17347 passed and 1 failed (the audit row).
    The added tests cost 8.5 s in one local run, 7.3 s of it the mixed-composition solve.
  - *Not generalised:* symmetry-equivalent fixed assignments (origin shifts) are listed
    as separate candidates with equal χ² (the affine-normaliser reduction is a non-goal).
    The CW-only TOPAS and FullProf writers keep their `neutron_cw` tests, since each
    refuses a TOF source. `strategy/magnetic.py` is Mike's path.
  - *For S9* (space-group competition): the refusal steers callers into nested-group
    races, and on χ² alone the subgroup ranks first (Mike measured P2₁ over P2₁/c on 8 of
    8 seeds, #2076). A cross-group pick needs its penalty before any `best_or_none`.
  - Next: Yue answers the C3 question. Then the open tasks above, the grade and the
    defaults first.

- **2026-12-07** — PR #1262, S2b, merged at 23:59Z on 2026-12-06 as `1f57c0a7a`, after
  six review rounds and a merge gate. A caller can now run the direct-space solver end to
  end through one function, watch its progress on the event stream, stop it, and resume
  it from a checkpoint. The answer carries the engine's evidence and no grade, and nothing
  is exported from `rietx`. The PR closed issue #998 (progress, checkpoint and resume) and
  is part of #562. This entry was written by a ghostshift runner in the close-only PR #2061.
  - *Done.* `solve.workflow.solve_structure` (the task's `solve_seed`) and its answer type,
    which has no `structure` field; the `solve_*` events, at event schema version 4;
    the checkpoint format `rietx-solve-checkpoint/1` with resume; and
    `capabilities().solve_engines`. It is machinery only: `audit_delta` reported no row
    changed, and no search setting has a default.
  - *Not ticked.* The Entry point task stays open. The grade (`confidence`, the caveats,
    `best_or_none`), the presets, every search default and the versioned thresholds
    contract left the branch before it opened. They return as one heuristic PR, each with
    its audit row and measurement, listed in #1262's body under "Machinery only". The
    Engine task also stays open: `ATTRIBUTION.md` has none of its six rows.
  - *Open, not blocking.* Michael's three round-2 follow-ups stay his, in their own PRs: a
    stop that writes the in-flight seed's checkpoint, a solve branch in `rietx events`'
    summary, and a `tests/shard_times.json` row for `tests/test_solve_entry.py`. Two
    review notes are optional: `_group_phase` compares space-group symbols as strings, and
    a candidate's `space_group` carries the caller's spelling rather than the phase's.
  - *Next.* The Racing task, the first of the solver PR after the entry point, by its own
    text; `solve_structure` stays unexported until it lands. Then the heuristic PR that
    brings back the grade and the defaults. WP-1901's two deferred edits to
    `rietx.solve` were waiting on this merge and are now free.

- **2026-11-05** — PR #1419 raises the `rietx-kernels` pin and `KERNEL_FLOOR` to 1.4, now that 1.4.0 is on PyPI, moves `SOLVE_NAMES` into `KERNEL_NAMES` and adds the release note. That clears those clauses of the Engine task, and the rest of that task stays open.

- **2026-10-31** (`/pr-review`, a ruling on #1262, S2b) — **the assignment race ships as successive halving, approved at tier 2, and racing follows.** #1262's `race_assignments` runs every site assignment one unit at `race_sweeps`, keeps the better half by best J, and doubles the sweeps each round, warm-starting each survivor (successive halving; Karnin et al. 2013, Jamieson & Talwalkar 2016). `_assemble` builds candidates only for the winner, so a dropped true assignment makes every structure in the answer wrong. Measured on NAC by the PR: round 0 decisive, J 1.2-1.4 against ≥ 8.4. Not measured: a composition where round 0 is close. Halving drops half every round whatever the margin, and the race runs one seed per assignment, so no run-to-run spread exists to judge a margin against. Yue approved the action row `RaceRecord.winner` at tier 2 with that risk named in its `grounds`, and made racing the next solver PR's first task (§ Tasks) rather than holding #1262 for it; `solve_structure` stays unexported until then. Asked whether hyperparameter-tuning libraries such as TPE apply: no, since TPE chooses which configuration to try next and every assignment is tried; the survey is `docs/practice.md` § Dropping candidates in a search race. Also ruled on #1262: a checkpoint resume is refused across any package-version difference.

- **2026-10-31** (`/pr-review`) — S2a, the engine's moves, tempering and clustering, merged from outside as PR #1153 (`6a92826e`) after two rounds, split under #1224 ("a machinery PR adds no tier-3 row") at head `1519537e5`. `solve/moves.py` holds `FreeSite` on a Wyckoff class from `site_classes`, `FragmentUnit` placed by the map `crystallography.bodies` uses, a site exchange between two same-class sites of different species, and |F|² held to `CompiledModel._total_f2` at ≤ 1e-13 relative for X-ray, X-ray with dispersion and neutron. `solve/tempering.py` holds the planned geometric ladder, swaps counted per neighbour pair, and `polish`. `solve/cluster.py` holds `equivalences` (the Euclidean normaliser derived from the group's own operations, matching International Tables A Part 15 indices), `align`, `cluster` and `rank`. Nothing is exported from `rietx`. Bar 1 (a rigid 14-atom acridine-shaped fragment in P2₁/n) recovers 4 of 4 seeds within 0.10 Å (0.005 Å), and bar 2 (NAC from its own Pawley intensities) 4 of 4 (0.017 Å), on the compiled and numpy paths alike. Both bars also ask at least 2 seeds within 0.10 Å before the polish, since an accept-every-move walk followed by the polish recovered the rigid fragment 11 to 14 times in 16. The site exchange was not in the cut. NAC reached 11 of 16 seeds at 20 000 sweeps without it and 16 of 16 at an exchange probability of 0.1. The split removed nine tier-3 rows. The engine now chooses no search setting, so `span`, `step`, `exchange`, `swap_every`, `n`, `tol` and `maxiter` are required arguments (a missing one is a `TypeError`, an impossible one a `ValueError`), and the provisional grade with its four thresholds is gone. They return with S2b, each as a tier-3 row for its own ruling. `SWAP_EVERY`, `N_RANDOM`, the clustering RMSD and the three grade thresholds were never varied, so S2b owes a measurement for each. The PR adds three tier-1 rows (`_ISOMETRY_RTOL`, `_TAU`, `REFRESH_EVERY`), and `tests.audit_delta` reports 0 new at `unaudited`. `rank` returns the evidence with no grade and no `.structure`. Given `control=`, each entry carries `control_rmsd_ang` and `control_chi2_data`, the numbers amendment (c)'s rule reads. The review kept bars 1 and 2 as asserting tests and this PR's acceptance. They are `slow`, and each docstring now gives the measured rate (16 of 16) beside the bar (at least 2 of 4). Round 1 items, all fixed: `Solution.control` had no writer and was dropped; the f2 test and bar 2 declare their dispersion and run over the compiled and numpy paths; counts handed to numpy are `intp` for wasm32; three citations were added; `polish(maxiter=)` is required; `Ladder.planned` refuses a non-positive `step` by name. The compiled parametrisations of the f2 test and bar 2 have not run since `bb0c25e46`, because the published rietx-kernels is 1.3.0 and both benches skip them. Bar 1 on the compiled path passed under a local 1.4.0 build before round 2. Left open in the Engine task: orchestration (running seeds and control seeds, racing assignments, merging seed results) is S2b's; `SOLVE_NAMES` into `KERNEL_NAMES`, `KERNEL_FLOOR` to 1.4 and the release note (the PR carries none); the `ATTRIBUTION.md` rows (none is in the PR); the coordination prior is reported per candidate and not steered in the move loop. The `kernels-v1.4.0` tag is still the maintainer's. #998's checkpoint half waits on S2b. No task is ticked. Gate (the six PRs of this round merged together onto main `766c3505d`; macOS arm64, `[dev,jax]`, Python 3.12): fast 12 884 passed, 223 skipped, 32 xfailed; slow 435 passed, 18 skipped, 16 xfailed, with one GUI-boot socket timeout under load that passed alone in 5 s; ruff and the `-W` manual build clean.

- **2026-10-24** — PR #1016 merged (`d71b8127`, review round 5), by `/pr-review`;
  #675 closed as folded into it (its files are on main byte for byte).
  *Done*: the chemistry terms. `solve/chemistry.py` (`Composition`, the
  minimum-image contact term, the coordination prior, `CandidateCost`) and #675's
  radii tables (`crystallography/radii.py`, three `.dat` files, attributed). The
  composition gate reads a part occupancy as written, or as the nearest p/q with
  q ≤ 12 inside its printed rounding (`occupancy_fraction`), so 0.33 is ⅓ and
  0.5 is ½ and nothing else. That rule was the round-4 review's suggestion.
  *Ruled* (2026-10-24): `OCCUPANCY_MAX_DENOMINATOR` stays at tier 3, approved on
  the judgement ground while only tests call `require`. The mechanical ground
  (three published part-occupied structures from unrelated laboratories and
  materials, each accepted at its composition and refused when mis-stated) is
  owed before a default path calls `require`. The maintainer's commit
  `25772efd` on the branch wrote the ruling into the row.
  *Gotchas*: the S2 engine writes occupancy 1.0 on every site it places, so only
  a caller's model meets the fraction reading; nothing in S2a or S2b calls
  `Composition.check` or `require` yet.
  *Measured*: the whole suite on a stack including it, and the fast selection on
  the final stack `bb654fd0` (11 655 passed, macOS arm64).
  Next: the `kernels-v1.4.0` tag, then the engine.

- **2026-10-17** — created at the maintainer's request for the #562 chain; #1013, #1015 and #1016 are open against it, reviews in progress. Next: review each PR against this file.
- **2026-10-23** — PR #1013 (head `019a0adc`) merged as `a1a1aa7d` and PR #1015 (head `0542346c`) as `bcdf80e0`, by `/pr-review`, in one gate with #1102.
  *Done.* The site-classes task is checked. `site_classes()` and `site_assignments()` are on main, refusing past `MAX_SITE_ASSIGNMENTS` with the exact count. The solve kernels' source is in the crate as rietx-kernels 1.4.0, with its three entry points in `model/compiled.py`.
  *Not done.* The solve-kernels task stays open until the `kernels-v1.4.0` tag is pushed and the wheel published. That is the maintainer's release step (`docs/RELEASING.md` § The kernel wheel), and this review did not take it. Until then every `@needs_solve` test skips against the published 1.3 wheel. Nothing in rietx calls the kernels yet.
  *What the review established.* For #1013: an operator list whose special positions leave the 1/24 grid is refused (`SITE_CLASSES_GRID`) by two checks. (a) `_has_fixed_point` decides exactly, by integer row reduction of R − I, whether an operation fixes any point, and refuses one whose fixed points miss the grid. That covers an inversion at x = t/2 and a 3-fold at (2t/3, t/3). (b) A 1/48 scan looks for a point several operations share. Check (b) has no test of its own, because every current case trips (a) first. `MAX_SITE_ASSIGNMENTS` is tier 3, approved 2026-10-21, with grounds rewritten to what the evidence supports. For #1015: `check_cells` refuses a `g` that is not symmetric or not positive definite. The names sit in `SOLVE_NAMES` beside `KERNEL_NAMES`, and `KERNEL_FLOOR` stays 1.3. A 1.3 wheel still loads, and the three wrappers decline. The engine PR moves the names into `KERNEL_NAMES`, raises the floor, and carries round 1's notes: the N = 0 early return before the argument checks, `sig3` above 1000, references on the wrappers, a test that `SOLVE_NAMES` empties, and the numba spike's provenance line.
  *Held.* #1016 (chemistry) waits on the maintainer's ruling on its composition tolerance. Its tolerance reads an occupancy's precision from its shortest decimal form, so a one-decimal value forgives 0.05 per atom. On a 192-fold site, 0.3 then passes 6.4 atoms short of Z = 64, while 0.32 is refused, and a plain 0.5 lets Z = 88 and Z = 104 both match 96 atoms. A float cannot say whether its file printed 0.5 or 0.500.
  *Gate.* Main `3e0dc6f7` with #1102, #1015 and #1013 stacked (`35b9eff5`), macOS arm64, `[dev,jax]` with the published rietx-kernels 1.3.0, nothing else running. Fast suite: 11 322 passed, 195 skipped, 27 xfailed and 2 failed. Whole `-m slow`: 404 passed, 12 skipped, 14 xfailed and 4 failed. All six failures fail identically on main alone. CI's Kernels workflow built and tested the 1.4.0 wheel on #1015's head on five platforms. After the last merge, `git diff 35b9eff5 origin/main` was empty.
