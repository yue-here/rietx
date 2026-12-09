# WP-2349 — a site orbit and a reflection list cost what the group needs

Milestone: unscheduled · Status: ✅ 2026-12-09 — both halves landed with their guards, every orbit and reflection list bit-identical; PR #2126
Track: A large cell
Depends on: —

## Goal

`site_orbit` finds a site's distinct images with one array comparison, and
`generate_reflections` images each hkl through the group's distinct
rotations only. A high-symmetry structure then reads, tabulates and compiles
in a time set by its atoms and reflections. Each half lands with its guard.

## Context

**The defect** (WP-2347's audit, site A4, measured 2026-12-08). Both halves
are in `src/rietx/crystallography/symmetry.py`.

- *Orbits.* `site_orbit` step 4 walks every operation of the group and
  compares its image with every image kept so far, in Python:
  `for i in range(order): ... for q in images: ...`. That is O(|G|·m) numpy
  calls on three-element arrays per atom, for a group of order |G| and a
  site of multiplicity m. It runs per atom, several times per CIF read
  (`cif.py`, `twins.py`), per `ParameterTable` build and per stage compile.
  `wyckoff.stabilizer_rotations` calls `site_orbit` for the stabiliser alone
  and pays for the images too.
- *Reflections.* `generate_reflections` builds
  `images = np.einsum("mij,nj->mni", rot_int, block)` over **every**
  operation's rotation, then stacks `-images` for Friedel. An F-centred
  cubic group has 192 operations and 48 distinct rotations, so the stack is
  four times the size it needs, twice over. `lattice_coincidences` in the
  same file already deduplicates (`np.unique(rot_t.reshape(len(rot_t), 9),
  axis=0)`).

**Measured** (repo `.venv` `[dev]`, Python 3.12, Linux x86_64, 4 cores, one
run each, on a synthetic 40-atom Fm-3m CIF).

- `structure_from_cif` took 29 s, 25 s of it in 198 `site_orbit` calls.
- `compile_model` took 8.3 s (6 s in `site_orbit`). A `ParameterTable` build
  took 3.9 s.
- A vectorised orbit gave the same multiplicity in 2.7 ms against 67 to
  150 ms per atom.
- Deduplicated rotations: Fm-3m at a = 25 Å went from 1.27 to 0.27 s, and
  Fd-3m at λ = 0.4 Å from 3.26 to 0.77 s, with bit-identical `hkl` and
  multiplicity.
- The read also holds WP-2347's B7: `twins.applied_twin_merges` and
  `cif._sites_listed_twice` call `site_orbit` uncached per (merge, atom)
  and per same-species pair (18.9 s and 3.7 s of the same read). Fixing the
  orbit shrinks each call; the repeated calls stay.

**The fix.**

1. *Orbits.* Compute all |G| images at once
   (`(all_rot @ snapped + all_tran) % 1.0`), compare them pairwise with the
   periodic distance already used (`min(d, 1 − d) ≤ coincide`), and keep the
   first operation of each class, in operation order, so `images` and `keep`
   come out as today. `_snapped_stabilizer` already holds the stabiliser, so
   `wyckoff.stabilizer_rotations` can call it directly and skip the images.
   The stabiliser and the images must still come from one set of operations
   (issue #215, in `stabilizer_rotations`' docstring): keep both readers on
   `_snapped_stabilizer`.
2. *Reflections.* Reduce `rot_int` to its distinct rows of Rᵀ ∪ −Rᵀ before
   the einsum, as `lattice_coincidences` does. The multiplicity is the
   number of distinct images, so it does not change. The Rᵀ action is the
   module docstring's trap: check the result against the present function
   over every gemmi setting, as the einsum's own comment did, since a wrong
   action keeps the orbit count right in every crystal system.

**The guards** (WP-2347 § The guard, site by site, and § Decisions, 3;
restated).

- *Reflections: a count.* First lift the line that builds `rot_int` into a
  named helper, in a commit of its own that changes no behaviour. The row
  asserts that the helper returns no more rotations than the distinct
  members of Rᵀ ∪ −Rᵀ for Fm-3m. It fails on that commit (192 against 48)
  and passes when the dedup lands, which is the "shown failing on the
  unfixed tree" that `tests/CLAUDE.md` § Guards that go quiet asks for.
- *Orbits: a runaway ceiling.* Vectorising the loop changes no call count,
  so nothing can be counted. The row runs `site_orbit` over a set of general
  positions in Fm-3m under a wall-clock ceiling several times its fixed
  serial time and well under its unfixed one (2.7 ms against 67 to 150 ms an
  atom, so a ceiling at the geometric mean leaves a factor of 5 to 7 on each
  side).
  Before landing it, compare its serial time with the ceiling: if the
  ceiling is not several times larger the row is a load sensor
  (`tests/CLAUDE.md` § Budgets in tests). Run it once on the unfixed tree,
  where it fails, and say so.
- Clear `symmetry.py`'s process-wide `lru_cache`s inside each row
  (`_group_arrays` among them), or its result depends on test order.

**The before and after.** WP-2347 task 2 gives `examples/bench_refinement.py`
a `--session` mode and a `--sweep` over a ladder of sizes. This WP adds a
high-symmetry rung on a real F-centred structure (the bench takes real
structures only), and times its CIF read itself, since a bench `Setup`
holds built models. If that mode has not landed, time the read, the table
build and the compile by hand, alone on an idle machine.

**Rule tiers.** A speed change under DESIGN-RULES Rule 5 *Arithmetic
accuracy*, and no number moves: `SiteOrbit` (stabiliser, snapped position,
multiplicity, images, kept operations) and the reflection list (`hkl`,
multiplicity, order) are equal before and after. Verify both over every
gemmi setting for the reflections, and over general and special positions
in at least one group per crystal system for the orbit.

## Non-goals

- B7's repeated `site_orbit` calls in `twins.py` and `cif.py` (one cached
  orbit per atom through `structure_from_cif`). They stay in WP-2347's
  inventory until a read is still slow after this WP.
- The magnetic and distortion-mode orbit code (WP-2347 B6, B8). That path is
  WP-1327's and WP-1419's.
- `reflection_orbits` and `lattice_coincidences`' per-hkl Python sets
  (WP-2347 Tier C).

## Tasks

- [x] Lift the `rot_int` build into a helper (no behaviour change) and add
  the count row, failing.
- [x] The rotation dedup. The row passes; `hkl` and multiplicity are equal
  over every gemmi setting.
- [x] The orbit ceiling row, shown failing on the loop.
- [x] The vectorised orbit, with `SiteOrbit` equal on general and special
  positions. `stabilizer_rotations` reads `_snapped_stabilizer`.
- [x] The high-symmetry rung and the before and after (read, table build,
  compile) in the handover entry.
- [x] Tests: the two guard rows and the two equality sweeps. Quote the fast
  selection's count move (+N) and the ceiling row's serial seconds.
- [x] Skill: none. No call an agent makes changes.

## Acceptance

- Both guard rows pass, and the handover entry says each failed on the
  unfixed tree.
- The 40-atom Fm-3m read, table build and compile, before and after, are in
  the handover entry with their platform and venv.

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m pytest tests/test_acceptance_indexing.py   # the reflection list feeds every engine
.venv/bin/python -m ruff check src tests examples
```

## References

- International Tables for Crystallography Vol. A (Hahn ed., 2005) § 8.3.2:
  a site's multiplicity is |G| / |G_x|.
- WP-2347 (the audit, the guard's form, § Decisions, 3) and its first
  handover entry (the measurements above).
- WP-1324 and WP-1991 (what an orbit is, and a site and its own image as one
  atom), issue #215 (the stabiliser and the orbit from one set of
  operations).

## Handover log

### 2026-12-09 — both halves landed with their guards; every orbit and reflection list is bit-identical; PR #2126

A high-symmetry structure now reads, tabulates and fits in a time set by
its atoms and reflections rather than by its group's order. On a real
Fm-3m structure (HKUST-1, six sites) a parameter-table build fell from
about 0.27 s to under 0.01 s, and a full structural fit at 2θ ≤ 40° from
7-9 s to 2-2.5 s, with Rwp and every refined value and esd the same to the
last bit. Nothing a user reads moves: every reflection list and every site
orbit was compared with the build it replaced in all 564 gemmi settings.
What is left slow on a synthetic 40-atom read (0.65-0.71 s) is the repeated
orbit calls this WP's non-goals leave to WP-2347's inventory (B7).

*Done.*
- `symmetry._laue_rotations` (lifted first, in a commit that changed
  nothing) holds the distinct members of Rᵀ ∪ −Rᵀ. `generate_reflections`,
  `reflection_orbits` and, after the review, `satellites._laue_images` read
  it. Fm-3m images hkl through 48 rotations where it took 384.
- `symmetry._coset_images` is `site_orbit`'s step 4: all |G| images and one
  periodic |G|×|G| comparison, in row blocks under `_ORBIT_CHUNK_ELEMENTS`.
  Where the comparison is an equivalence it keeps each class's first
  member, which is what the walk kept. Otherwise it runs the walk's rule one
  class at a time.
- `wyckoff.stabilizer_rotations` reads the snap through
  `site_stabilizer_indices` and builds no images.
- `examples/bench_refinement.py`: the case `hkust1-structural` (COD 4002052,
  F m -3 m, a = 26.27 Å, O1 on the 192-fold general position) and its
  ladder at 2θ ≤ 40, 60 and 80°. `_simulated_pattern` is the large cell's
  pattern builder taking the phase.
- `tests/test_symmetry_cost.py`: the count row, the ceiling row, the two
  equality sweeps (the trap sample in the fast tier, all 564 marked slow)
  and a non-transitive case for the fallback.

*The guards, each shown failing on the unfixed tree.*
- The count row failed on the lift commit with "imaged hkl through [384]
  rotations; the distinct members of Rᵀ ∪ −Rᵀ number 48", and passes since
  the dedup.
- The ceiling row (15 ms a general position, best of three passes over
  twenty) failed on the walk at 64.8 ms a site, and passes at about 1 ms.
  Its whole serial call takes 0.10 s. The 15 ms sits near the geometric
  mean of WP-2347's Linux pair (2.7 ms against 67-150 ms), a factor of 4.5
  or more each side there, and about 12 below and 4-7 above here.

*Measured* (worktree `.venv`, `[dev]`, Python 3.12.10, darwin/arm64, one
BLAS thread for the bench; other ghostshift runners shared the machine, so
the before and after are separate processes run back to back, and the
ranges are not idle-machine figures).
- `site_orbit` on a general position of Fm-3m: 70-107 ms before, 0.9-1.3 ms
  after (twenty sites, five passes).
- HKUST-1 (`tests/data/cod_4002052.cif`), three repeats, caches cleared
  each: read 0.31-0.32 s → 0.05-0.07 s; `ParameterTable` 0.26-0.27 s →
  0.001-0.003 s; `compile_model` at 2θ 3-60° 0.42-0.51 s → 0.04-0.13 s.
- The synthetic 40-atom Fm-3m CIF (a = 25 Å, random general positions,
  WP-2347's A4 shape, generated in the runner's scratch and not
  committed): read 3.96-3.98 s → 0.65-0.71 s; table 3.28-3.37 s →
  0.005-0.010 s; compile 3.40-3.56 s → 0.10-0.18 s. An earlier, lighter-load
  before run read 1.47, 1.28 and 1.34 s, so the before figures move with
  load by more than 2×; WP-2347's Linux reading was 29, 3.9 and 8.3 s.
- `bench_refinement.py --session --sweep --cases hkust1-structural`,
  three repeats, before → after, seconds:

  | 2θ max | table | fit | report | summary |
  |---|---|---|---|---|
  | 40 | 0.26-0.33 → 0.00-0.01 | 7.28-9.17 → 1.87-2.46 | 0.74-1.08 → 0.38-0.59 | 2.01-2.34 → 0.44-0.59 |
  | 60 | 0.28-0.34 → 0.00-0.01 | 9.59-11.13 → 3.07-3.46 | 1.49-2.24 → 0.94-1.14 | 2.85-3.00 → 1.04-1.30 |
  | 80 | 0.26-0.30 → 0.00-0.01 | 12.41-13.15 → 4.22-4.70 | 2.79-2.86 → 1.89-2.39 | 4.40-4.90 → 2.24-2.47 |

  `parameters` and `set_vary` went from 0.26-0.37 s to 0.01-0.02 s at
  every rung.
- Identity at the fit: the 2θ ≤ 40° case fitted once in each tree gave Rwp
  0.14769389321616946 and 51 refined values and esds equal to the last
  digit.

*Tests* (same venv and platform, `-n auto`, with other runners' suites
before it on the machine).
- Fast selection: 17 375 passed, 497 skipped, 31 xfailed and 1 failed, in
  840 s. The failure was the WP index, stale from closing this WP, and
  `tests/test_docs_consistency.py` passes since it was regenerated (64
  passed, 1 skipped).
- The fast selection grew by exactly the new file's 5 rows: 17 890 items
  collected here against 17 885 on `origin/main` (17 820 collected from a
  snapshot, plus the 65 of `test_docs_consistency.py`, which cannot collect
  outside a git checkout). The file's two `all-564` rows are `slow`.
- The added rows' seconds, from that run's junit: the orbit sweep's sample
  8.25 s under the suite's load (3.4-3.8 s serially), the reflection sweep
  0.61 s, the ceiling row 0.20 s, the other two under 0.05 s; 9.10 s in
  all. The orbit sweep joins the fast tier's tail on purpose: it is the
  fast tier's only check that the orbit is the walk's, bit for bit. It was
  trimmed to two jitters (exact, past the tolerance) for the sample; the
  nightly row keeps three.
- Serially, all seven rows: the two `all-564` sweeps 21.2 s and 2.5 s.
- `tests/test_acceptance_indexing.py` with `test_satellites_acceptance.py`,
  `-n 4`: 58 passed in 1010 s.
- `python -m tests.reader_output`: exit 0, unchanged against the
  merge-base. CI's other lint steps (ruff, the tutorials' format, Vale, the
  skill caps and surface, the audit delta, the rulebook limits, the code
  references) are clean, Vale's warnings all on lines this branch did not
  write.
- The counts above are the branch's before `origin/main` was merged in (26
  commits, WP-2355's bench ladders among them; the bench and the v1.14
  record conflicted and keep both sides). On the merged tree the bench,
  docs-consistency, this WP's and WP-2355's cost files pass: 114 passed,
  1 skipped.
- The full selection did not run: no number moves, and the slow rows this
  change reaches (the two `all-564` sweeps, the indexing and satellite
  acceptance) ran above.

*Review.* `/code-review high --fix` found five. Applied: the comparison's
memory, which grew as |G|²×3 floats and reaches about 2 GB an atom for an
`OperatorGroup` supercell child of order 5184 (now row blocks), and a
spacing typo. Applied after reading it: the satellite sibling (above).
Declined: `stabilizer_rotations` no longer reaches `site_orbit`'s
`ORBIT_NOT_A_MULTIPLICITY` guard, so an inconsistent site would raise at
compile rather than at the table build. The docstring calls the guard
unreachable, and the stabiliser comes from the same snap either way.

*Deliberately not generalised.* `indexing/fom._laue_rotations` already
deduplicates. B7's repeated calls in `twins.py` and `cif.py` stay a
non-goal: they are most of what remains of the synthetic read.

*Rule tier.* A speed change under DESIGN-RULES Rule 5 *Arithmetic
accuracy*; no number moves, so no row in `_audit.py` and no generality
judge.

Next: none for this WP once the PR merges; it closes with it. If a
high-symmetry read is still slow, B7 is the next site (WP-2347's
inventory).

- **2026-12-08** — created from WP-2347 task 1. No open WP owns the cost:
  the open WPs that name `site_orbit` (1418, 1419, 1997) use it and do not
  change it.
