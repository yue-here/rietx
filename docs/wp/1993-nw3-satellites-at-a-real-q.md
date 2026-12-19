# WP-1993 — N-W3: satellites at a real q, to order m, with (h k l m) rows

Milestone: unscheduled · Status: 🔄 2026-12-07 — N-W3a (`satellite_positions`, positions at a real q) merged as PR #1871, under A2 as ruled; N-W3b (the (h k l m) rows) remains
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
- [ ] The (h k l m) rows, dedup, absences and coincidence merge.
- [ ] Tests: the 1326 fixtures bit-identical at m = ±1; the three de Wolff conditions; the negative control
- [ ] Skill: none expected while the package stays unexported; say why at handover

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
