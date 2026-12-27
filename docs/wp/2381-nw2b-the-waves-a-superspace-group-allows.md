# WP-2381 — The Fourier waves a (magnetic) superspace group allows, per site, harmonic and kind

Milestone: unscheduled · Status: ✅ 2026-12-27 — built and merged from outside as PR #2470; not yet validated, since no measurement is involved
Track: Data and metadata in, a structure out
Depends on: 1992 (the groups it reads, merged as PR #1060)

## Goal

`crystallography/superspace/` gains the allowed-subspace builder (the candidate list beside it
lives in `representation/`, see Files). Given a (3+1)D
(magnetic) superspace group as an operator list, a site of the average structure, a
harmonic n ≥ 1 and a kind (`magnetic` for a moment, an axial vector; `displacive` for a
displacement, a polar vector; `occupational` for an occupation, a scalar), it returns the
real (cos, sin) Fourier coefficients the group allows on
the site's representative. It also returns, for every member of the site's orbit, those
coefficients as a linear map of the free parameters. Beside it sits the list of
candidate groups the builder applies to: for a parent, a line of q and a kind, the
groups the irreps give, each with its parameter counts on every orbit a site's parent orbit
splits into, and no pick. An irrep that cannot be built is named, and the list then says it is
incomplete.

## Context

**What this is.** #678 (2026-10-02) has a chunk for "magnetic superspace operators and
the allowed-subspace function (M-11b)". The maintainer accepted its group half on
2026-10-08, cut as WP-1992 (✅ 2026-11-01). WP-1992's non-goals leave out "the
allowed-subspace function" (the chunk's second half). This WP is that half, proposed on
#678 (2026-12-17, ask 2) and cut by the contributor. Its ground is two texts on #678: the
2026-10-08 comment gives each chunk its own WP, numbered when it is cut, and the ruling of
2026-12-22 allows the library PRs of ask 4, which names this chunk (N-W2b), beside the
superspace PR while they touch different files. The review of #2470 (2026-12-26) confirms it.
No open WP owns it. WP-1418's `### Inherited` records the M-11a/M-11b split (decided
2026-09-30) but not the build. WP-1992 is closed, and its non-goal is why this WP exists.

**Why it matters.** A Fourier model built on the little group G_k alone leaves free the
relative phases between orbits that the k → −k operations relate. CaFe₄As₃ was refined
with 7 parameters where the superspace group allows 4 (Perez-Mato et al. 2012, Table 4).
The constraint is the group's, so a refinement has to read it from the operators. The
first moment number from an incommensurate fit needs this builder and the magnetic Fourier structure factor.

**Files:** two new modules and the tests, plus one section in
`docs/docs/theory/superspace.md`. The builder is `src/rietx/crystallography/superspace/constraints.py`.
The candidate list (`candidate_groups`, returning a `CandidateGroups` of `WaveCandidate`s) is
`src/rietx/crystallography/representation/wave_candidates.py`, because it reads
`representation/incommensurate.py` (`line_irreps`, `line_order_parameter`,
`n1_superspace_group`, `isotropy_superspace_groups`) and
`tests/test_incommensurate_irreps.py::test_superspace_does_not_import_representation`
forbids any import of `representation/` from `superspace/`. `WAVE_KINDS` is written out in
`superspace/`, with a test holding it to `ORDER_PARAMETER_KINDS` plus "occupational". Beside
those it changes only the manual page, `features.NOT_FEATURES` (the new Theory heading),
two `_audit.py` rows and a release note.
It touches neither `schemas/structure.py` nor the forward model. The package stays
unexported, so no name joins the derived API surface. (As built in #2470.)

**The rule it implements** (restated; Perez-Mato, Ribeiro, Petříček & Aroyo 2012,
eqs (5)–(7); Petříček, Fuksa & Dušek 2010, eqs (12)–(13)). Write a modulation as
A_μ(x₄) = Σ_n [A_μ,ns sin 2πn x₄ + A_μ,nc cos 2πn x₄], with x₄ = q·(L + r_μ), the full
basic position (the T form #678's conventions settled). An operation (R, θ | t, τ) with
q·R = ε q + H_R that takes atom ν to atom μ + l imposes

  A_μ(ε x₄ + τ₀ + H_R·r_ν) = T(R, θ) A_ν(x₄),  τ₀ = τ + q·t,

with T = θ·det(R)·R for an axial kind (a moment), R for a polar kind (a displacement)
and 1 for a scalar kind (an occupation). The operations that keep a site fix its
representative's free coefficients (a nullspace). The others generate each orbit
member's coefficients, which give the sign patterns published tables print. ε = −1
exchanges sin and cos signs, and a shift c rotates the (cos, sin) pair of harmonic n by
2πnc. Rotations act on a vector field untransposed (root CLAUDE.md: Rᵀ is for hkl).
`wyckoff.coordinate_basis` and `wyckoff.axial_basis` are the commensurate (n = 0)
analogues and follow the same convention.

**Two consequences the tests pin.** Under any group containing {1′|000½}, an axial kind
has odd harmonics only, and a polar or scalar kind has even harmonics only (Perez-Mato
2012, the consequence stated after eq. (20); Petříček 2010 § 4.2). The axial and polar
patterns of one site can be complementary component by component: on Wyckoff 4b of Stokes & Campbell (2022), Fig. 4, D has
(cos, sin) = (0, s), (c, 0), (0, s) where M has (c, 0), (0, s), (c, 0).

**Arithmetic.** τ, ε and H_R are exact (`superspace.operators` keeps them as `Fraction`s), but cos 2πnc and
H_R·r on a general position are real. So the nullspace needs a rank cut. Reuse an
audited cut whose evidence covers this use (`incommensurate.LINE_ATOL` is tier 1, and
its row says "nothing else reads it"). Otherwise add a new row at its honest tier with
measured gap evidence, as `LINE_ATOL`'s row has. Never `unaudited` (`tests/audit_delta.py`).

**Settings.** Published tables use more than one axis setting: Colin et al. (2025) print
Cmcm and Amma. A site and a group in different basic settings are refused by name unless
a transform is given (`SuperspaceTransform`). A site position that is not on the orbit
the caller names is refused. An irrep is identified by its characters, never by a label
(rietx's labels need not be ISODISTORT's mY1 or mLD1).

**The candidate list is rule 1's second kind** (DESIGN-RULES): it enumerates the groups
and their counts, and it carries no `.best`. Absences and a score belong to candidate scoring, a later chunk of #678.

**Tier of the rules it adds:** physics only (symmetry). At most one numeric cut, audited
as above. This is verification against published symmetry tables, an exact identity
(DESIGN-RULES rule 2). No measurement is involved, so the topic ships *not yet
validated*. Validation is the magnetic structure factor's, on a refined moment.

**Licensing:** papers only (#678 § Prior art). The ISO(3+d)D tables forbid
redistribution, so the tests pin published cases and ship no table.

**What reads it:** The waves on `Atom` (wired to these bases) and the
magnetic Fourier structure factor. The rank-generic form is what a later (3+d)D
operator list would feed (#2330), and nothing here builds d > 1.

## Non-goals

- The schema (`Phase.modulation`, waves on `Atom`, the refusal of a declared wave the
  group forbids), which is the modulation schema's. This WP returns an empty basis, and refusing by name
  is that schema's.
- The structure factors (magnetic and nuclear), the class function (#678's A4, `magnetic/isotropy.py`)
  and the forward seam (WP-2380).
- n = 0, the average structure, whose constraints are `wyckoff`'s; a cone's uniform
  component is the magnetic structure factor's.
- Absences, scoring or ranking the candidates; more than one modulation vector
  (#2330); crenel, sawtooth, ADP or rotation waves.

## Tasks

- [x] The builder: group (operator list) + site + n + kind → the representative's free
      (cos, sin) basis and every orbit member's coefficient map; setting and orbit
      refusals by name.
- [x] The candidate list (in `representation/wave_candidates.py`): parent + line + kind → the groups `line_irreps` with
      `n1_superspace_group` or `isotropy_superspace_groups` gives, each with per-site,
      per-harmonic counts over the split orbits; each irrep left out named; no pick.
- [x] The rank cut: reuse or a new audited row (Context § Arithmetic).
- [x] Manual: a section in `docs/docs/theory/superspace.md` with the invariance equation
      and its `{source}` line naming the new function, cited through `references.bib`
      (`perezmato2012` and `stokes2022` are there; add the others the section cites).
- [x] Tests (`tests/test_superspace_constraints.py`): the acceptance rows below and their
      planted arms.
- [x] Skill: none expected while the package stays unexported; say why at handover.

## Acceptance

Published cases, each a check that can fail:

1. **Stokes & Campbell (2022), Fig. 4**, MSSG 20.1.15.3.m34.2, A2₁′2′2(0,0,γ)000, built
   from the printed operators: the first-harmonic D and M (cos, sin) patterns on 8c, 4b
   and 4a, every orbit member's signs included.
2. **Colin et al. (2025), Table 1**, `Cmcm.1′(0,β,0)s0ss` from the printed operations:
   Ho on 8f has M_x cos and sin zero, and M_y and M_z cos and sin free (4 parameters).
3. **CaFe₄As₃** (Pnma, k = (0, δ, 0), the irrep the paper's Table 4 uses): 4 free
   parameters on M_y over the four Fe 4c sites with the moments along y (Perez-Mato et al.
   2012, p. 21: "only four parameters", after the experiments' restriction to y), not the 7
   a G_k-only model has (8 minus 1 global phase). Each site keeps M_x sin, M_y cos and
   M_z sin by symmetry (eq. (22)), 12 over the four sites before the restriction to y;
   Table 4's signs (+, +, −, −) are pinned per site. The in-phase reading is also in
   Gallego et al. 2016, § 4.
4. **NaFeSi₂O₆** (C2/c, k = (0, 0.78, 0)): 2 parameters under one irrep and 4 under the
   other, not 3 and 7 (Gallego et al. 2016, § 4).
5. **Odd and even harmonics:** under a group containing {1′|000½}, an axial kind has an
   empty basis at every even n, and a polar or scalar kind at every odd n.
6. **Candidates:** for Cmcm at (0, β, 0) the list holds the four groups `main` builds
   today, and Colin et al.'s group is `equivalent` to exactly one of them. On P4/mmm at
   (0, 0, γ) a moment on the general position (n = 1) has totals from 6 to 48, equal to a count
   made from the group's operations without the list. On P4/m at (0, 0, γ) the list holds the
   groups of the two real irreps, names the two conjugate ones, and reads incomplete.
7. **A ¼ internal shift:** Perez-Mato et al. 2012's Cr pair, I4221′(00γ)q00s and its
   q̄00s partner (Table 6, eqs (32)–(35), Table 7), read on the site at n = 1, 2 and 3 for
   both hands: (M₁ sin, −M₁ cos) and (M₃ sin, M₃ cos) as printed, n = 2 empty, the q̄
   group reversed.

Planted arms: an axial kind treated as polar admits Fig. 4's forbidden 4b components; a
θ dropped from one generator changes a count; a site given in another basic setting is
refused.

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup tests/test_superspace_constraints.py tests/test_magnetic_superspace.py tests/test_audit_table.py tests/test_manual.py
.venv/bin/python -m ruff check src tests examples
```

## References

- Perez-Mato, J. M., Ribeiro, J. L., Petříček, V. & Aroyo, M. I. (2012). *J. Phys.:
  Condens. Matter* **24**, 163201. https://doi.org/10.1088/0953-8984/24/16/163201
- Petříček, V., Fuksa, J. & Dušek, M. (2010). *Acta Cryst.* A**66**, 649–655.
  https://doi.org/10.1107/S0108767310030527
- Stokes, H. T. & Campbell, B. J. (2022). *Acta Cryst.* A**78**, 364–370.
  https://doi.org/10.1107/S2053273322003898
- Gallego, S. V., Perez-Mato, J. M., Elcoro, L., Tasci, E. S., Hanson, R. M., Aroyo, M. I.
  & Madariaga, G. (2016). *J. Appl. Cryst.* **49**, 1941–1956.
  https://doi.org/10.1107/S1600576716015491
- Colin, C. V., Tao, Q., Opagiste, C., Ballou, R., Rosen, J., Ouisse, T. & Petříček, V.
  (2025). *Acta Cryst.* B**81**, 37–46. https://doi.org/10.1107/S2052520624011053
- Manuel, P. et al. (2010). *Phys. Rev. B* **81**, 184402 (the 7-parameter CaFe₄As₃ model).
  https://doi.org/10.1103/PhysRevB.81.184402
- Issues #678 (the asks of 2026-12-17), #258, #2330.

## Handover log

- **2026-12-27** — closed. PR #2470 merged on 2026-12-26 (`1e3fa2a8ce`) and every task is ticked. The topic stays not
  yet validated: its checks are published symmetry tables, which verify it. Written by a ghostshift runner on the working stack.
  *Next:* PR #2528 renames `ModulationVector` in `wave_candidates.py` to `ModulationLine`. Left out of this WP:
  `magnetic_representation` and `candidates` still read a bare two-origin symbol in silence.
- **2026-12-26** — PR #2470 is out of draft, with `main` merged and the last review's findings
  fixed. No count changed. For a group built directly, with another centring listed before the
  identity, `allowed_waves` put a centring image of the site first in `orbit`, where the record
  promises the site itself; an occupation wave read from it had the opposite sign. The site is
  now first in any order. Four refusals and the near-special warning named a wrong cause or a
  fix that could not work, and are reworded: a named orbit position that is off the orbit is now
  refused with its distance from the nearest member, so printed rounding can be told from
  another orbit. Skill: none, the package stays unexported.
  Whether this WP may be cut (#678 ask 2) is put to @yue-here with the PR. Next: review.
- **2026-12-25** — five wrong or missing answers are fixed (PR #2470). A bare symbol with two
  origin choices was read at the first in silence: with the origin-2 coordinates papers print for a
  ZrCuSiAs-type compound, `P 4/n m m` gave the three sites multiplicities 4, 4 and 8 where they have
  2, 2 and 2. Both functions now warn and quote the multiplicities under each choice. The whole
  orbit of a site in a centred cell can be named, as a table may print it; it was refused. So was the
  orbit the function itself returns for a site less than `SITE_TOL` (1e-4) off a special position,
  whose members lie closer together than the tolerance: a name now means the nearest member. A
  tolerance that is negative, not a number, or ½ and more is refused by name; the first two never
  returned. `candidate_groups` refuses a group stated as its operation list, which it read by
  label. A site printed to three decimals, such as (0.333, 0.667, ¼) in P6₃/mmc, was counted as
  6 images where the atom has 2, in silence. It still is, since the site is not moved, and both
  functions now warn, by the rule the CIF reader uses (`symmetry.site_twin_merge`). The counts were
  checked by a second route that shares no function with this one (random
  waves on every atom, each operation applied in real space): 22 356 checks over 38 parent and line
  pairs and 189 other groups, none wrong. Left: `magnetic_representation` and `candidates` still read a
  bare two-origin symbol in silence, which is a separate change. The topic stays not yet validated.
- **2026-12-26** — review of #2470: no defect in the code, and the chunk may be its own WP.
  § Context now cites ask 4 and the 2026-12-22 ruling as the ground for the cut, here and in
  WP-2380, in place of "owner of the machinery" (the 2026-12-17 entries keep the old words).
  The `TWIN_COORD_TOL` audit row now carries its second use, the near-special warning in
  `constraints.py`. Next: the maintainer's merge, then the class's new name in #2528.
- **2026-12-24** — two faults in `candidate_groups` are fixed (PR #2470), so its counts can be
  compared between candidates. Before, a group that splits a site's orbit was credited with the
  parameters of one part only: on P4/mmm (0, 0, γ), a moment on the general position, n = 1, all
  eleven groups read 6. The totals are 6 (four groups), 12 (three), 24 (three) and 48 (one), and
  each split orbit now has its position, multiplicity, own count and the tolerance to read the
  position back at (a snapped position can snap again at the default). They were checked against
  `allowed_waves` summed over orbits found from the group's operations and against the group's
  mean character, on five lines (P4/mmm at two, P4, P6, Pnma), five sites, three kinds, n = 1
  and 2. Second, one irrep that cannot be built no longer refuses the whole line: the result is
  a `CandidateGroups` whose `left_out` names each such irrep and why, and whose `groups` raises
  while anything is missing (`built` holds the rest). P4/m (0, 0, γ) gives two groups and names
  the two conjugate irreps. A line where none can be built (P2₁/c at (½, β, ½)) is still
  refused. Both choices are @mustachefeeling's (2026-12-23). Skill: none, the package stays
  unexported. Next: building the paired irreps (their order parameter spans both) is not planned
  here; the PR waits on the answer to #678 ask 2 before it leaves draft.
- **2026-12-23** — the two numbers the builder chose are recorded here, and both are tagged in
  `superspace/constraints.py`; their evidence is in their `_audit.py` rows (tier 1 each).
  `PROJECTOR_RANK_CUT` = 0.5: the stabiliser's Reynolds projector is idempotent, so any cut
  between 0 and 1 returns the same subspace. `incommensurate.LINE_ATOL` was not reused, because
  its evidence measures a different matrix. `BASIS_ZERO_TOL` = 1e-9: the zero test of the
  reduction to row-echelon form, the value `representation.order_parameter._rref` uses. A
  magnitude-ratio pivot rule was tried first and dropped: it returned two bases for one span.
  Also on this date, #2470 takes these two WP files over from draft #2333. Next: decide how
  `candidate_groups` counts a parent site that splits into several orbits, and what it does when one
  irrep of a line cannot be built (both done 2026-12-24).
- **2026-12-22** — draft PR yue-here/rietx#2470 implements this WP. Measured there:
  acceptance row 3's "four parameters" holds after the moments are restricted to y (p. 21),
  so row 3 is amended and a ¼-shift row (7) added, since no printed P4 or P6₃ table was
  held. `kind` takes `magnetic`, `displacive` and `occupational`, following
  `ORDER_PARAMETER_KINDS`. Next: Yue's answer to #678 ask 2, then the draft leaves draft.
- **2026-12-17** — created by the contributor, as owner of the machinery, from #678's
  superspace row and the 2026-12-17 post (ask 2). A reader now has the half
  of that row that WP-1992 left out written down: the builder that turns a superspace group
  into the Fourier coefficients a site may carry, with six published cases that can fail.
  No open WP owns it: WP-1992 (✅) left it out by name, and WP-1418's Inherited entry
  records the M-11 split, not the build. Checked against `main` at `dce392764`: no
  allowed-subspace function exists under `superspace/` or `representation/`. Next: the
  builder and the Fig. 4 row first.
