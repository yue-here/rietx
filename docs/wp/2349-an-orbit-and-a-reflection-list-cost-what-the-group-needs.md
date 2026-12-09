# WP-2349 — a site orbit and a reflection list cost what the group needs

Milestone: unscheduled · Status: 🔄 2026-12-09 — claimed by a ghostshift runner
Track: A large cell
Depends on: —
Priority: P3 2026-12-08 — a cost-only item with no user at the wall: a 40-atom Fm-3m CIF takes 29 s to read, measured on a synthetic file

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

### Inherited

(none)

## Non-goals

- B7's repeated `site_orbit` calls in `twins.py` and `cif.py` (one cached
  orbit per atom through `structure_from_cif`). They stay in WP-2347's
  inventory until a read is still slow after this WP.
- The magnetic and distortion-mode orbit code (WP-2347 B6, B8). That path is
  WP-1327's and WP-1419's.
- `reflection_orbits` and `lattice_coincidences`' per-hkl Python sets
  (WP-2347 Tier C).

## Tasks

- [ ] Lift the `rot_int` build into a helper (no behaviour change) and add
  the count row, failing.
- [ ] The rotation dedup. The row passes; `hkl` and multiplicity are equal
  over every gemmi setting.
- [ ] The orbit ceiling row, shown failing on the loop.
- [ ] The vectorised orbit, with `SiteOrbit` equal on general and special
  positions. `stabilizer_rotations` reads `_snapped_stabilizer`.
- [ ] The high-symmetry rung and the before and after (read, table build,
  compile) in the handover entry.
- [ ] Tests: the two guard rows and the two equality sweeps. Quote the fast
  selection's count move (+N) and the ceiling row's serial seconds.
- [ ] Skill: none. No call an agent makes changes.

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

- **2026-12-08** — created from WP-2347 task 1. No open WP owns the cost:
  the open WPs that name `site_orbit` (1418, 1419, 1997) use it and do not
  change it.
