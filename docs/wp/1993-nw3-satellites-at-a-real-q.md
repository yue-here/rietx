# WP-1993 — N-W3: satellites at a real q, to order m, with (h k l m) rows

Milestone: unscheduled · Status: 🔄 2026-12-24 — all tasks done: N-W3a (`satellite_positions`) merged as PR #1871, its set follow-up as PR #2254, N-W3b (`satellite_rows`, the (h k l m) rows) as PR #2300; the refusal follow-ups of #2300 landed as PR #2498, their siblings are in PR #2605, and closing the WP and issue #678's N-W3 chunk waits on the maintainer
Track: Data and metadata in, a structure out
Depends on: — (N-W1 landed as PR #682; 1992 soft, the same package)
Priority: P3 2026-10-16 — library code with a contributor ready to build it; the k-search (#795, WP-1418) and both future forward models read it

## Goal

`crystallography/satellites.py` generates satellite reflections at a real
(irrational) modulation vector q, to a stated harmonic order m, as
(h k l m) rows with their absences derived from the superspace operators.
Every existing rational-q fixture stays bit-identical at m = ±1.

## Context

Issue #678 (mustachefeeling, 2026-10-02), chunk N-W3. A satellite is a
reflection at H + m·q, where H is a reciprocal-lattice vector of the
average cell and m an integer harmonic.

Decided on #678, 2026-10-08: N-W3 opens after TOF T-1 merges, which it did
on 2026-10-13 (PRs #911, #961). Cut 2026-10-16 from the issue triage, with
WP-1992 (N-W2's group half). Modulated structures stay behind ROADMAP § v2+
apart from these two library chunks.

#678's acceptance for N-W3: every 1326 fixture bit-identical at m = ±1; de
Wolff's (c/s), (6₃/h) and W^{P4bm}_{qq1̄} conditions derived from the
operators; the 1326 negative control still fails.

**Decision owed at this WP's start: amendment A2** (#678, comment of
2026-10-06). It splits N-W3 in two:

- N-W3a (S): `satellite_positions(space_group, cell, λ, range, q,
  harmonics)`, the distinct positions at a real q. The k-search and both
  forward models read this one call.
- N-W3b (M): the (h k l m) rows, the dedup under the (3+1)D point group,
  the labelled absences and the commensurate coincidence merge.

The 2026-10-08 reply deferred all six amendments to the cut. A2 is the one
that changes this WP's shape. The others belong to later chunks (see
Non-goals).

Checked at `138d55dc`: `crystallography/satellites.py` exists and serves the
commensurate magnetic track (WP-1326); N-W1's operators are in
`crystallography/superspace/`.

**Decided 2026-12-05 (Yue): A2 is accepted, so N-W3 splits in two.** His word
on item 5 of the shift brief was "go"; his whole reply was "1. c 2. go 3. go
4. no. 5. go." N-W3a is the satellite positions at a real q, which Mike's
PR #1871 builds. N-W3b is the (h k l m) rows, their dedup under the (3+1)D
point group, the labelled absences and the commensurate coincidence merge.
The ruling is posted on #678. This paragraph records the decision the first
task asks for. The task boxes are left as Mike's branch has them, so that
branch merges clean.

### Inherited

- **2026-12-19, from the issue triage (#2330, a proposal on scope): several modulation
  vectors on one magnetic phase, constrained through the irreps, with no (3+d)D group
  catalogue.** #678's item 7 fences d > 1 and coupled modulation; this asks for the fence to
  lift in one narrow form, after N-W5 and the candidate pass. Nothing is asked before then,
  bar the stored form of `Modulation.q` the 2026-12-01 entry above already holds for the
  maintainer. Three steps: positions and Pawley rows for declared harmonic vectors (m, n),
  each vector on its own stratum; N-W5's structure factor summed over waves, each wave
  constrained on its own line by the (3+1)D machinery, star mates tied through their
  order-parameter direction; and the isotropy subgroup of the superposed irreps, which fixes
  the relative phases by symmetry. The physics the report rests on: with every vector
  incommensurate, each magnetic satellite depends on one wave alone, so wave amplitudes and
  the rms moment per site are measured, while one relative phase between irreps is
  invisible and sets the maximum moment. The reporter reproduces Colin et al. (2025, *Acta
  Cryst.* B81, 37, SI Table S2: subgroups 6 and 7 refine to the same GOF 5.04 and Rwp 7.18)
  and computes that the invisible phase moves the maximum from 11.05 to 14.50 μ_B at the same
  rms 6.16 μ_B (not re-run here; no code on `main` carries a second vector). So the report
  would give amplitudes and the rms as measured, and the maximum as a range or as the values
  a stated group leaves. Nuclear modulation with two vectors, a commensurate vector beside
  an incommensurate one, and non-linear ties stay fenced. **Two questions, both Yue's:** may
  more than one vector leave #678's fence in this form (scope, and the v2+ fence, are his,
  as on #1452's rung), and is step 1 scheduled with #1452's rung or after it. Placed here
  because step 1 extends this WP's positions and the #1452 rung recorded above.

- **2026-12-19, from the issue triage (#2304, a bug with no wrong number yet):
  `satellite_reflections` names a parent H off the reciprocal lattice on I, F and R
  lattices.** Where 2k is lattice-integral, Q = H − k is written as (H − 2k, m = +1) with no
  test that H − 2k meets the centring condition. Reproduced at `46aab583f` (Windows,
  `[dev]`): `satellite_reflections("I m -3 m", (4, 4, 4, 90, 90, 90), 1.5406, 60.0, (0, 0,
  ½), two_theta_min=5.0)` gives 10 rows, all at m = +1, and five name a parent with h + k +
  l odd: (1 0 0), (0 0 1), (1 1 1), (2 1 0), (2 0 1). The same Q as (1 0 0) + k is (1 0 1) −
  k, whose parent is on the lattice. The reporter counts 1 061 of 41 709 rows in 18 of
  WP-1326's 133 fixture cases (not re-run). Position, d and multiplicity are right, and
  nothing reads the parent for a structure factor today, so no fit number is wrong; the
  function's docstring calls `hkl` "the parent reciprocal-lattice vector H", which these rows
  are not. This WP's N-W3b rows (`satellite_rows`, PR #2300, open) return these rows on the
  lattice as (H, −1) and pin the count. **Where the fix goes:** with the first code that
  reads the parent for a structure factor, which must read N-W3b's rows or repair this
  function first; WP-1326, the function's owner, is closed, so the note sits with the rows.

- **2026-12-01, from the issue triage (#1452, a proposal): a profile-only rung reads this
  WP's rows.** Mike proposes a Le Bail/Pawley fit whose satellite rows come from N-W3a at a
  real q, to a stated order cap |m| ≤ m_max, with q refined and no structure factor. It
  would return the cell and q with esds, intensities per (hklm), and the residual per
  order. The order cap follows JANA's powder module (Dušek et al. 2001, *J. Appl. Cryst.*
  34, 398, p. 399). The issue's evidence is four public modulated sets run on `a84379aac`;
  its numbers are the reporter's and are not reproduced here. Mike ruled the two
  magnetic-path questions on the thread (2026-11-13, under #1075): the rung may land before
  N-W4's full schema only as N-W4's own `Modulation.q`, the A3 door, with no precursor
  field; and the real-q path sits beside `Phase.propagation_vector`, every rational
  first-order fixture bit-identical. Two calls stay the maintainer's: whether the rung is
  scheduled under the v2+ fence at all, and the stored form of `Modulation.q` if it lands
  before N-W4 (a stored format). Questions 2 (default m_max) and 3 (per-order widths, N-W8)
  are open. Checked against the tree at `adc4fcd79`: `K_MAX_DENOMINATOR` is 64
  (`representation/irreps.py`); `superspace/operators.ModulationVector` (q as a rational part
  plus free directions) exists, but no `Phase` field carries a real q. This WP's N-W3a
  positions are the rung's first piece either way, so nothing here changes until the
  scheduling call is made.

## Non-goals

- The structure factor at a satellite (N-W5, N-W6) and satellite widths (N-W8).
- Amendments A1 (WP-1418), A3 (N-W4), A4 (N-W5), A5 (N-W10) and A6 (N-W8).

## Tasks

- [x] Decide A2 with the maintainer and record it here as `Decided YYYY-MM-DD`.
      *(Decided 2026-12-05, in Context; ticked 2026-12-07.)*
- [x] Satellite positions at a real q (N-W3a).
- [x] The (h k l m) rows, dedup, absences and coincidence merge.
- [x] Tests: the 1326 fixtures bit-identical at m = ±1; the three de Wolff conditions; the negative control
- [x] Skill: none. `rietx` does not export the call and no fit reads it, so an agent
      driving a refinement has no field, verb or code to learn from it yet.

## Acceptance

```sh
.venv/bin/python -m pytest tests/ -k "satellite or superspace" -q
.venv/bin/python -m ruff check src tests examples
```

## References

- de Wolff, Janssen & Janner (1981), *Acta Cryst.* A37, 625.
- Stokes, Campbell & van Smaalen (2011), *Acta Cryst.* A67, 45.
- Issues #678, #258, #795.

## Handover log

- **2026-12-24** — A refused call now names the function the caller wrote, and an argument that
  function takes. Three calls used to advise a value they have no argument for. The two
  follow-ups the 2026-12-22 entry left had already landed, so this session looked for the same
  fault nearby (a ghostshift runner, PR #2605).
  - *Already done.* PR #2498 (Michael Gaultois, merged 2026-12-23 as `4895ed56f`) gave the shared
    readers a caller's name and deleted `_as_named`. `satellite_rows`' refusals name it, and each
    keeps its cause. That PR wrote no entry here, so the 2026-12-22 *Next* below is out of date.
  - *Done: siblings of the first follow-up.* `line_irreps` refused in the name of
    `little_group_on_line`, and `indexing.kvector.score_kvector` in the name of
    `satellite_d_spacings`. Each now names itself. `satellite_reflections`,
    `satellite_d_spacings` and `score_kvector` take `k`. For a denominator too large to code they
    spoke of `q` and advised a float λ, which none of them takes. They now name `k` and ask for a
    shorter ratio. `_check_code_width` and `_row_orbits` had `satellite_positions` as a default
    caller, and now require the name.
  - *Changed with them.* `satellite_d_spacings` checks every k before it builds the parent grid.
    No number changed, and no exported name.
  - *Not generalised.* `little_group_on_line` and the other line calls read a bare vector through
    the superspace parser, whose refusal says "a superspace group needs at least one
    incommensurate component in q". It names `q`, and no function. A scan of `src/` for refusals
    that open with another name gave 51 hits outside these modules, some of them field names.
    The ones in the magnetic modules are mostly private helpers naming the public call they
    serve. The rest were not read.
  - *Measured* (Windows 11, Python 3.12, `[dev]`): the satellite, superspace,
    incommensurate, magnetic-irrep, k-vector and k-search files, slow rows included, gave 792
    passed and 1 xfailed. The fast suite (`-n 4`, 1 h 4 min, beside other runs) gave 22393
    passed, 633 skipped, 36 xfailed and 2 failed. Both failures were in
    `tests/test_validation_matrix.py`: no feature claimed the new manual page's headings. With
    the feature registered that file gives 1432 passed. The fast suite was not run again after
    that fix and the merge of `main` that followed it. On the merged tree 15 files (satellite,
    k-search, manual, audit, help, skill, API-choice and matrix) gave 2416 passed and 1 skipped.
  - *Next.* Nothing to build here. Issue #2304 waits for the first code that reads a parent index
    for a structure factor. Closing this WP and issue #678's N-W3 part is the maintainer's.

- **2026-12-22 (2nd entry)** — Fitting an incommensurate structure's cell and repeat vector is
  now approved work. A full modulated structure is not (docs only, PR #2521).
  - **Ruled by Yue, 2026-12-22:** "Go with your leans", his answer to a brief on issue #678
    whose lean was the first step only. The step is N-W4a in the issue's table of 2026-12-17:
    a profile-only `Phase.modulation`, the cell and the modulation vector refined with esds,
    Pawley rows at a real q (#1452), and no structural model.
  - Its stored form holds a list of vectors and refuses more than one by name for now.
  - Not approved: the waves on `Atom` and what follows them (N-W4b, N-W5, N-W6, N-W10). Mike's
    correction of 2026-12-22 on #678 says that format still lacks crenel sites, Legendre
    displacement terms and the stored superspace group. N-W4a stores none of these.
  - *Next.* N-W4a needs its own WP, cut with its build. No open WP owns it. PR #2333 cuts the
    forward seam (WP-2380) and the subspace builder (WP-2381), and neither is this step.

- **2026-12-22** — A caller can now give the harmonic orders and the modulation value of a
  satellite call as a Python set. Before, `harmonics={1, 2}` was refused with a message that
  asked for a set. PR #2254 is on `main`, and it answers the first follow-up of #1871's review.
  Entry by a ghostshift runner, docs only, in PR #2468.
  - *Done* (PR #2254, Michael Gaultois, merged as `38dcdb93e`): `irreps._declared_items` turns
    a tuple, list, array, set or generator into its items. A scalar, a string or a mapping
    stays one item, so `main`'s refusals of those still fire. `irreps._declared_lambdas`
    accepts a set of one λ. It refuses a set of several, because a set has no order to pair
    its values with `q.free`. `satellite_positions`, `little_group_on_line` and
    `extended_little_group_on_line` read their arguments through these.
  - *Checked for this entry* on `main` at `2b8410c57` (Windows 11, Python 3.12, `[dev,jax]`):
    `satellite_rows` shares the readers and gains the same behaviour. On `P 4/m m m` at
    (0, 0, 0.3), sets and tuples give the same 97 rows.
  - *Not built by #2254:* a warning for a float λ on a low-denominator rational. It needs a
    threshold and so an audit row.
  - *Why the WP stays open.* Every task is ticked, but two follow-ups have no other owner. The
    shared readers still write `satellite_positions` into their refusals, and
    `satellite_rows` renames it through `_as_named`. That wrapper also hides the original
    exception (`from exc.__cause__`). The Inherited section holds issue #2304 and the
    scope questions of #2330 and #1452 as well.
  - *Next.* One small PR: a caller argument for the shared readers, which removes `_as_named`
    and the lost exception with it. Issue #2304 waits for the first code that reads a parent
    index for a structure factor. Then the maintainer closes the WP or moves what is left.

- **2026-12-20** — PR #2300 merged (a ghostshift runner, bookkeeping-only PR #2443).
  N-W3b is on `main`: `satellites.satellite_rows` gives satellite reflections as integer
  (h k l m) rows with their multiplicities, d-spacings and what the superspace operators
  allow at each row. Both halves of N-W3 are now on `main`, so every task here is ticked.
  The package does not export the call, so no user-facing call changed.
  *Done.* Merged on 2026-12-20 as `3df347175`. No task box changed in this PR: the
  2026-12-16 entry had ticked them all. Status line dated and set to "tasks done".
  The WP stays 🔄 and issue #678 stays open: closing both is the maintainer's call.
  *Measured* (the reviewer, independent of the PR's own tests): an FFT oracle that
  symmetrises random noise in 4D agreed with the allowed/absent answers over 28 superspace
  groups, 625 rows each, 0 mismatches; a brute-force enumeration matched counts,
  multiplicities and d-spacings on I, C and F lattices, 16 of 16; the full suite, fast and
  slow, on the merged tree: 20 447 passed, 0 failed (macOS arm64, `[dev,jax]`).
  *Next* (the follow-ups #2300 names, none built here): give the refusals shared with
  `satellite_positions` a caller argument (#2254 landed 2026-12-22, so this is ready); fix
  `satellite_reflections`' off-lattice parent index (issue #2304) before any forward model
  reads it; `_as_named` drops the original exception from the chain, also ready
  now. Then the maintainer closes the WP, or files these as a follow-up WP.

- **2026-12-16** — N-W3b built: `satellites.satellite_rows(space_group, cell,
  wavelength, two_theta_range, q=None, lambdas=None, harmonics=(1,))` gives the
  satellites as integer (h k l m) rows (`SatelliteRows`: `hklm`, `multiplicity`
  by enumeration, `d`, `members`), so the forward models and the k-search have
  rows to read. *Done:* one orbit engine (`_row_orbits`) serves positions and
  rows, and `_position_orbits` is its d column; `space_group` is a
  `SuperspaceGroup` (orbits under its (3+1)D point group, H over its
  reciprocal superspace lattice, what its operations allow at each row) or a
  3D group with a declared `q` (orbits under its Laue group, as
  `satellite_reflections`; the `*_allowed` fields are `None`);
  `superspace_allowed(group, hklm)` derives, in integer arithmetic, whether a
  density, a magnetic structure factor and its part perpendicular to Q may be
  non-zero, and `kind` labels a row nuclear, magnetic, mixed or absent; no row
  is dropped for an absence; a `Fraction` λ merges the indices on one Q into
  one row whose `members` lists them (m = 0 for a main reflection), a float
  merges nothing; `_satellite_orbits` takes its orders as an argument whose
  default is `_ORDERS`; the Theory tab has the condition h·v + mδ ∈ ℤ.
  *Measured* (`tests/test_satellite_rows.py`, 31 tests, macOS arm64, `[dev]`):
  on the 133 WP-1326 cases d and multiplicity are `satellite_reflections`'s
  bit for bit and in order; de Wolff's (c/s) L + m = 2n and (6₃/h)
  3L + m = 6n (Table 3, p. 634) and H + K + m = 4n at H = K for the element
  (5.13) of W^{P4bm}_{qq1̄} (p. 635) come out of the operators on a grid of
  4 374 rows, and the catalogued groups holding those elements obey them;
  the three answers agree with a numerical projector on 9 catalogued groups
  and the same 9 with {1′|000½}; NbTe₄ P4/mcc(½,½,0.691), Cu Kα₁, 5-140°: 156
  rows (2 080 Q) at m = ±1 and 356 rows (4 230 Q) to m = ±2, each row's
  multiplicity and d equal to a brute force over the integer grid, on both
  entries; P m m m at γ = ½: 32 merged rows against 64 for a float 0.5; the
  P b c a control is still 41 against 51. Twelve planted faults (R for Rᵀ,
  M dropped, δ dropped, no merge, glides on the parents, a wrong
  multiplicity, tr(R) for tr(R) − 1, θ ignored, centrings ignored, the
  off-lattice index passed through, the main-reflection member dropped, no
  Friedel merge) each turn 1 to 10 of the 31 red. *Gotchas:* on a centred
  lattice `satellite_reflections` can name a parent outside the reciprocal
  lattice: it writes Q = H − k as (H − 2k, +1) whenever 2k is integral,
  without the centring test (1 061 of 41 709 rows, 18 of the 133 cases, I, F
  and R lattices). The position, d and multiplicity are right and nothing
  reads the index for intensity today. `satellite_rows` returns those rows as
  (H, −1); `satellite_reflections` is unchanged, and the fix belongs with
  whatever first reads its parents for a structure factor. At a commensurate
  section the Q of one orbit are equivalent only under the operations the
  section keeps, so a forward model at one t₀ passes the group it works in;
  the phase each member carries there is the structure factor's. The refusals
  shared with `satellite_positions` are renamed by a wrapper so that #2254,
  which edits those readers, merges clean; give them a caller argument after
  it lands. Two rows of NbTe₄ at m = ±2 have d one ulp apart on Linux and
  equal on macOS, and `_order_by_d` keeps such a pair in input order
  (WP-2315), so a test asserts the order under `_D_TIE_REL`, never bit-strict.
  *Suite* (Linux x86-64, Python 3.12, `[dev]` venv whose metadata still says
  1.14.0.dev0, `-n 8 --dist loadgroup`): `-m "not slow"` 18 810 passed, 376
  skipped, 31 xfailed, 9 failed; the 9 (`test_skill`'s version test and the 8
  tutorials) fail the same way on `main` at `23130f555` in that venv. This
  WP's acceptance selection: 365 passed, 17 skipped, 1 xfailed, 0 failed.
  *Next:* the forward seam, then N-W5 and N-W6 read these rows. A
  warning for a float λ on a low-denominator rational is a threshold and is
  not built here.

- **2026-12-07** — PR #1871 merged (a ghostshift runner, close-only PR #2065). N-W3a is
  on `main`: `satellites.satellite_positions` gives the satellite positions of a phase at
  a modulation vector that may be incommensurate, so the k-search and the future forward
  models have one position call to read. The package does not export it, so no user-facing
  call changed. N-W3b, the (h k l m) rows, is what remains.
  *Done.* Merged on 2026-12-07 as `717262c6b`, after round 1 (`8adc0eaa8`, the entry
  below). Task 1 ticked: the A2 decision is recorded in Context as `Decided 2026-12-05`,
  and the 2026-12-05 bookkeeping entry changed no box. Status line dated.
  *Next.* N-W3b: the (h k l m) rows, their dedup, absences and coincidence merge, and the
  two follow-ups the round-1 entry names (a set for `harmonics` and `lambdas`; a warning
  for a float λ on a low-denominator rational).

- **2026-12-05** — round 1 on #1871 (Yue). *Done:* a `Fraction` λ beside a
  float is folded into the exact part (q_r += λ_j·f_j) before the real path;
  a float λ that puts q in L* goes through `check_propagation_vector`, so it
  is refused as k = 0 like `Fraction(0)`; `_position_orbits` sorts with
  `_order_by_d`; a `Fraction` whose orbit codes would not fit int64 raises a
  `ValueError` naming its denominator (`_check_code_width`), on both paths;
  the `_ORDERS` evidence line cites 375-377; the A2 proposal text is gone and
  the Status line says N-W3a is in #1871; the Theory tab states Q = H + m·q
  at a real q and at declared harmonics. *Next:* N-W3b. Not done, not for
  this PR (Yue's follow-ups): a set for `harmonics` and `lambdas`, and a
  warning for a float λ on a low-denominator rational (N-W3b's merge).

- **2026-11-27** — N-W3a built: `satellites.satellite_positions(space_group,
  cell, wavelength, two_theta_range, q, lambdas=None, harmonics=(1,))` gives
  the positions Q = H + m·q of a phase at a modulation vector that may be
  incommensurate, one d per Laue orbit, so the k-search's real-q form (K3)
  and the forward models have one position call to read. *Done:* `q` is a
  `ModulationVector` or its text, refused as a vector of numbers; `lambdas`
  declared, never inferred; an all-`Fraction` q takes today's exact path,
  so at `harmonics=(1,)` it returns `satellite_d_spacings` bit for bit;
  a float λ takes the real path, an exact orbit merge on integer codes with
  the free part read as generic; `harmonics` the declared |m|, both signs;
  `_parent_grid` gained `margin` (default unchanged) for |m·q_i| ≥ 1;
  `_ORDERS` unchanged. *Measured* (`tests/test_satellite_positions.py`, 35
  tests): every WP-1326 k (133 cases over 17 group/cell/window fixtures)
  bit-identical, and the real path's merge with no free part bit-identical
  too; NbTe₄ P4/mcc(½,½,0.691), Cu Kα₁, 5-140°: 156 positions at m = ±1
  and 356 to m = ±2, equal to a brute force with the 4/mmm orbit read off
  by hand; with the c glides applied to the parents the brute force finds
  fewer. *Gotchas:* a float λ at a commensurate value (0.5) keeps the
  coinciding ±q positions apart (64 against 32 on P m m m), as the
  docstring says. *Next:* N-W3b.

- **2026-10-16** — created, from the 2026-10-16 issue triage (issue #678).
  The maintainer decided to cut N-W2's group half and N-W3 now that T-1 has
  merged. Checked against the tree at `138d55dc`: `satellites.py` exists for
  the commensurate track. No open WP owns it: WP-1326 owns commensurate
  satellites. Next: the A2 decision.

- **2026-12-05** — bookkeeping only, in WP-2062's PR #2035: Yue's ruling on A2
  is recorded in Context ("go": A2 accepted, N-W3 splits into N-W3a and
  N-W3b). No task box or header changed. This entry sits below the older one
  so that PR #1871, which adds its own entry at the top, merges clean. Next:
  #1871 can leave draft as N-W3a alone; N-W3b follows.
