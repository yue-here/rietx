# WP-1419 — a child structure refined on its mode amplitudes

Milestone: magnetic · Status: 🔄 2026-12-25 — the block tests' refits run at the tested fit's settings, merged from outside as PR #2647 (`60d452945`); #1998's follow-ups merged from outside as PR #2275 (`34159f957`); C1's mode basis (PR #950) and C2's `distortion_candidates` (PR #996) landed from outside, on C0a #842 and C0b #889, with #1002's `primary` fix (PR #1022); task 2 is next; chunk 4's first half (`RefinementResult.distortion_totals`) merged from outside as PR #1238 (`4a93e858`); `distortion_candidates` states a centred parent's children instead of raising, from outside as PR #1275 (`c1bc1975`, #1247); #996's follow-ups (refusals beside the answer) merged as PR #1135 (`f2ca3bc9`); C3a's mode-amplitude block merged as PR #1107 (`e016f187`); C2's derived cell (`Phase.parent_cell`) merged from outside as PR #1108 through #1528 (`8764de9e`), 2026-11-10; C3b's candidate route merged from outside as PR #1533 (`2545fdfd2`), 2026-12-03; the block tests' records (pre-restart rows, statuses, untested list, reduced-child retest, collinearity) merged from outside as PR #1916 (`45e87c26a`), 2026-12-05; the stated parent cell as the amplitude reference merged from outside as PR #2024 (`a05d5cad3`), and a centred parent's smaller child stated as PR #2046 (`f7cc67329`, #2026), 2026-12-07; a complex irrep checked against a printed AMPLIMODES table as PR #2008 (`dde20c7f9`), 2026-12-05; one pairing with its margin as PR #1998 (`1dc7d769b`) and `DistortionTotal.driving` renamed `primary` as PR #2058 (`fd9a5f4d9`, #2020), 2026-12-13; the totals read off the fitted structure, with `DISTORTION_LATTICE_SHIFTED`, as PR #2011 (`a8193e957`), 2026-12-14, and its message glossed as PR #2222 (`e16325a43`), 2026-12-20; a test's Howard & Stokes 1998 credit narrowed to the tilt children as PR #2226 (`e2dbf130e`), 2026-12-20; #1533's follow-up 4, a public inverse of `metric.child_metric` (`metric.strain_amplitudes`), as PR #2225 (`97de64548`), 2026-12-20; C4b (the verdict) remains
Depends on: 1418 (the mode vectors: irreps, projection, isotropy subgroups);
1327 soft (the operator-list phase both would share)
Priority: P2 2026-12-05 — was P3: 1418's mode vectors landed (C1, PR #950), so this line's own "P2 when they land" applies; and #2026 is a raise that costs every double-perovskite user a workaround (`mode_amplitudes` with the fit's covariance), the rubric's P2 row

## Goal

A commensurate superstructure at a zone-boundary k is refined as its parent
plus symmetry-adapted displacement amplitudes, one refinable amplitude per
free mode, with the child's coordinates derived when parameters are applied.
A child whose group no Hermann–Mauguin symbol names in its own cell is stated
by its operator list and labelled honestly, and a child cell whose metric
constraints are not ties or fixed angles is refined on the coordinates of
its invariant metric subspace. Every tabulated setting is bit-identical.

## Context

Issues #286 (2026-09-08, with its comment on unnamed child groups) and #293
(2026-09-09), and #256's rung M-10. Every number was measured on the
reporter's fork (`distortion-modes`, then `operator-list-phase` and
`operator-list-basis`), on a tree carrying working 1326–1329 and isotropy
machinery. Nothing below is on `main`, and both issues ask for a design
decision before any PR. This WP records the shape and the triage's answers;
the maintainer's decisions are the ones that count.

### The problem (#286)

A commensurate *nuclear* superstructure has no refinable home. The only
route is a child restatement with free coordinates, and that fails in a way
Rwp does not show. Ba₂FeSbSe₅ (Pnma, k = (½, 0, ½), a 71.9° superstructure
peak that appears below T_s ≈ 240 K and is not magnetic): the P2₁/m child
with 90 added free coordinates at 100 K reaches Rwp 0.0733 → 0.0661 at
ΔBIC −444. At 1.5 K the same freedom moves one Fe by 2.8 Å at 3.2σ and
reports `converged`. And 28 free child Biso *alone*, with no superstructure
and no moment in the model, take Rwp 0.118 → 0.076: they manufacture the
intensity the model is being tested for.

### The proposal, and three choices in it

Child coordinates as parent-derived base plus Σ A_ν e_νj, one refinable
amplitude per symmetry-adapted mode, the mode vectors from the isotropy
machinery (1418's M-6/M-7 with Γ_V). A `DistortionMode` block on
`Phase.distortion_modes` (irrep label, direction, k, per-atom mode vectors,
`amplitude: Parameter`) and a `displacive_statement(parent, k, irrep=,
direction=)` builder returning the child with its cell held, the isotropy
subgroup's symbol, one mode per free amplitude of the direction, and the
per-parent-site Biso tie list.

1. **The engine hook is the affine constraint block, not the forward
   model.** x = x⁰ + Σ A_ν e_νj is affine, and so is `ParameterTable`'s C,
   so an amplitude is a synthetic entry like a Wyckoff DOF and
   `model/forward.py` does not change. Exact. The cost is where the column
   lands: `_STRUCTURAL_PATH` matches one atom and an amplitude reaches many,
   so it falls to `_peak_chain_column`, 22 extra `phase_peaks` per Jacobian
   for 22 amplitudes. Measured: 1600 s for 4000 iterations on an 800-point
   pattern, stopping at `max_iter`. The fix is a `d_f2_d_xyz` contraction
   over a mode's per-atom coefficients, an analytic branch with its reach
   declared in `_column_extras` (root CLAUDE.md § Invariants).
2. **The amplitude's unit.** An irrep fixes a mode up to scale. The fork
   normalises each mode so unit amplitude moves the furthest atom by 1 Å,
   reports the normalisation on the evidence row, and bounds the amplitude
   at ±0.5 Å. The alternative, the irrep's own normalisation and a
   dimensionless amplitude, makes every reported number uninterpretable
   without the cell and the basis. AMPLIMODES (Perez-Mato, Orobengoa &
   Aroyo 2010) is the convention to compare against before choosing.
3. **"One amplitude per irrep direction" is not available.** Per Wyckoff
   orbit one direction carries several free amplitudes (6 on a general 8d
   site, 4 on each 4c site for S2(a,b) at this k; 32 across the seven Pnma
   orbits), and one orbit's free-index numbering has no relation to
   another's. The refinable object is the *basis* of a direction. The
   single-parameter statement is "one named mode", a weaker claim.

**The 65 K acceptance.** For each of the four common directions, the full
basis and then every single amplitude alone, against a parent reference
sharing its free set (N = 779):

| direction | child | modes | ΔBIC (basis) | χ²/pt at 71.9° | best single amplitude |
|---|---|---|---|---|---|
| reference | Pnma | — | 0 | 180.14 | — |
| S1(a,b) | P2₁ | 22 | +33.9 | 56.68 | ΔBIC +1.4, 168.05 |
| S2(a,b) | P2₁/m | 32 | −47.8 | 54.69 | ΔBIC −1.8, 173.65 |
| S3(a,b) | Pm | — | *refused* | — | — |
| S4(a,b) | P-1 | 22 | +50.9 | 42.93 | ΔBIC +29.4, 151.41, A = 0.311 ± 0.083 Å |

The 22-amplitude basis beats the 84-coordinate child on the window figure
(42.9 against 62.6) and on BIC (+50.9 against −444), which is the case for
the feature. It also shows the limits: no amplitude is individually
supported inside a full-basis fit (0/22, 0/32, 0/22) though six of S4's are
when refined alone, so the gain is collinear and
`DISTORTION_MODE_UNSUPPORTED` fires on all; ΔBIC is in the tens; and 42.9 is
3.5× the pattern's own GoF² of 12.2. The nuclear part of the magnetic group
(P2₁/m) is the worst of the three testable directions: the superstructure and
the magnetic order share the k and nothing else. (1417's caveat on ΔBIC at
N = 779 is mild; note it anyway.)

### The unnamed child group (#286's comment)

A superstructure at a zone-boundary k routinely lands in a group no
Hermann–Mauguin symbol names in the child cell (a parent glide's ½ along a
doubled axis is a ¼ in the child). The fork's `magnetic_supercell` symbol
check refused every such child, which removed S3(a,b) above and every P2₁
isotropy subgroup in a doubled cell: about a quarter of the candidate space.
The proposal: a phase may carry `symmetry_operations` (xyz triplets), and
`space_group` then becomes a **label** with a bracket as the marker,
`"Pm [unnamed in 2a,b,a+c]"`: the closest standard type, the cell that makes
the symbol wrong, and the fact that the symbol does not generate the group.
A plain symbol beside a list must generate it exactly, so a caller who states
the symmetry twice is told when the two differ instead of having one
silently preferred. No Wyckoff letter and no setting-assumed warning, both
withheld rather than empty. A `CHILD_GROUP_UNNAMED` diagnostic says which
operations the symbol got wrong and what is unavailable in consequence.

On `main`, every phase resolves its symbol through gemmi
(`crystallography/symmetry.py`), and 1327's `Phase.magnetic_symmetry` is the
one operator-list mechanism planned. One mechanism should serve both. This
is a `SCHEMA_VERSION` bump and the maintainer's decision.

### The metric subspace (#293)

`cell_constraints(sg)` states what a setting leaves free as `ties` and
`fixed_angles`, and is the one authority (root CLAUDE.md § Invariants). For
an operator-list phase the fork derives them from the rotation set: the
invariant subspace of the direct metric under Rᵀ·G·R = G, read off into the
same two dictionaries. Measured: the derivation reproduces the tabulated
constraints on ten named settings (cubic, tetragonal, hexagonal, both
trigonal axis choices, all three monoclinic unique axes, triclinic, P- and
C-orthorhombic) and lets 37 of the 39 unnamed children of an all-space-group
k-sweep build.

The two that refuse are the point. A doubling along two axes of a primitive
parent (Pnma at k = (0, ½, ½), Ba₂FeSbSe₅, Maier, Gaultois et al. 2021)
gives a child lattice that is centred; its primitive cell a, 2b, b+c is
oblique because b ≠ c, and no primitive basis of that lattice is
rectangular. The invariant subspace has dimension 4 (monoclinic), but two of
its relations have the form G₂₃ = G₂₂/2, c′·cos β′ = b′/2: linear in the
metric, a length times a cosine in (a, b, c, α, β, γ). The read-off returns
six free against a subspace of dimension four, and the fork refuses by name
rather than under-constraining. P6mm at k = (0, 0, ½) is the other case.

The proposal: for such a phase, refine the m coordinates of the invariant
subspace, G = Σ gᵢ·Bᵢ, and derive a, b, c, α, β, γ at parameter-apply time,
with esds propagated through the same map. `Cell` keeps its six `Parameter`s
as the visible quantities; a `MetricConstraints` (basis, m, the initial gᵢ)
sits beside `CellConstraints`, produced by the same derivation, reached only
when the two-dictionary read-off misses a relation (2 of 39 children, 0 of
the tabulated settings). The alternative, a centred child cell with a
centring vector so ordinary ties apply, needs centring support in orbit
generation and the reflection list for a case the primitive description
already handles everywhere but the metric. The metric form is also what a
superspace cell will want (#258).

**Triage answers (2026-09-15) to #293's three questions.** (1) Yes, as an
extension in the pattern 1419's amplitudes already use. (2) Beside
`CellConstraints`, since `ParameterTable` is its only caller. (3) Fallback
only, so every named setting is unchanged. One rule to carry from root
CLAUDE.md: the acceptance is that the true metric of each child *lies in
the span* of the derived subspace, never that the dimension is right, since
the transposed rotation set is a group too and passes any dimension count.

### Inherited

- **2026-12-27, from the issue triage (#2641, a false refusal): `fit` refuses a model whose mode amplitudes put an atom
  1·10⁻⁴ to 4·10⁻⁴ from a special position.** Reproduced at `c00d000f8d` (Windows, `[dev]`) on the LaMnO₃ statement of
  `tests/test_displacive_statement.py`, with `mccusker_structural`. `set_values` on one amplitude moved O4 to
  y = 0.2501, 0.25027 and 0.2504. Each was stored as 0.25, and `fit` raised `ValueError`. At 0.25001, 0.2506 and 0.251 the fit ran.
  The message tells the caller to set the amplitudes, which they had just done.
  *Cause.* `Refinement._merge_twins` moves a site onto a special position within `TWIN_COORD_TOL` (5·10⁻⁴), and it
  does so for a site whose coordinates come from its modes. The parameter table then finds that the coordinate
  and the amplitudes disagree. The reporter proposes to leave a mode-placed atom out of the merge (not built).
  Who meets it: a search from random amplitudes (2 of 21,600 starts in the reporter's census). *The call is Mike's.*
  **Fixed 2026-12-28** as the reporter proposed: `merge_site_twins` leaves an atom that a mode moves alone, as it
  does a rigid body's atoms. Settled by Claude: the amplitudes are the coordinate's one writer (`DistortionModes`),
  so the merge had no value it could keep. An atom no mode moves is still merged.
  The comment on #2641 leaves this call to Mike, and his answer is still owed.
- **2026-12-23, ruled by Mike on
  [#1075](https://github.com/yue-here/rietx/issues/1075#issuecomment-7982896688): the distortion
  block test charges the block's own size, and its refits change too.** He builds it as his own PR
  after #2523. (1) `m` in the ΔBIC is the block's own number of modes, so a column held outside
  the block costs nothing. (2) The restricted, restart and reduced-child refits take no phase hold
  the caller's fit did not take. Where a hold would have fired, both refits are made and the lower
  χ² stands. (3) A block the full fit held stays untested, and the reason names the hold. (4) The
  restart loop gets a cap. The charge alone is not enough: on one simulated child ΔBIC reads
  −42.9 today, +4.0 with the charge corrected and −3.7 with no hold (his measurements, on
  `02b3beb7c`). He leaves two readings to [2018](2018-the-clash-table-measured.md), read in the
  code and not measured: `rigid_body_misfit` and the split-site check refit through a plain
  `_trial`, so a hold taken there could raise χ² the same way; and a restricted fit in
  `compare_freed` that held a phase can have too high a χ², which `chi2_ordered` does not show.
- **2026-12-22, from [2414](2414-a-refusal-reaches-the-client-that-sent-it.md): seed 16's
  collinearity differs by rounding, not by platform. What the test then asserts is Mike's
  call.** `test_after_a_restart_each_row_reads_the_restarted_fits_covariance[16]` fails on
  Windows: S7 reads 0.9906791 against the recorded 0.9835043 ± 0.003
  ([2385](2385-the-dev-workflow-on-a-windows-desktop.md) holds the task). On that one machine
  (Windows 11, Python 3.12.16, `[dev]`, one BLAS thread), one start value (the instrument's W,
  or the phase scale) was multiplied by 1 + k·1e-14, k = ±1, ±3, ±7, 20. S7 ran from 0.98248 to
  0.99068 over the 15 starts. The macOS (0.98350) and Linux (0.98522) numbers lie inside that
  range. Only the unnudged start falls outside the test's band. The 15 answers are one minimum:
  χ²_red spans 1.021435 to 1.021439. S7's three amplitudes differ by under 0.004 of their esds,
  while the first one's esd runs from 0.90 to 1.12. The fit stops at slightly different points on a nearly
  flat direction, where 1 − R² is a small difference. The test's first assertion, that the row equals the
  restarted fit's own covariance exactly, holds on Windows, and it is the one that carries the
  test's claim. The positive arm is as exposed: the gap to the caller's S7 is 0.0092 at the
  unnudged start, under its bar of 0.01, and 0.0135 or more at the other 14. Options: drop the
  recorded S7 number for seed 16 and keep the exact assertion; set its band from this
  range (about ±0.01) and lower the arm's bar; or do nothing, and the slow tier stays red on Windows.

- **2026-12-20, from the issue triage (#286): Mike's ruling on C4b, the
  per-block verdict, is recorded here.** Ruled by Mike on #286 (2026-11-27),
  answering the 2026-10-22 questions 1-4 under the 2026-11-22 delegation of
  distortion modes to him. (1) The gate is each block's ΔBIC with the block
  held at zero, at N_eff = N/f²; T² and Λ are reported and decide nothing.
  (2) The bar is `SOLVE_TIE_DELTA_BIC` (6.0) itself;
  `DISTORTION_SUPPORT_DELTA_BIC` and `DISTORTION_SUPPORT_ALPHA` are dropped.
  (3) No warning ships: no `DISTORTION_MODE_UNSUPPORTED`. (4) The verdict
  goes on C4a's `DistortionBlockTest` row as
  `Literal["supported", "undecided"] | None` with a `reason`, and
  `DistortionSupport` is dropped; `None` means no verdict was given. Each row
  also carries the raw cost, the divisor, Λ and its p, a collinearity number
  with `collinearity_partners`, and the pre-restart and reduced-child rows
  (the reduced child runs by default for ΔBIC ≤ 0 and Λ p ≥ 0.05). The
  on-request magCIF release of the file group's freedoms rides on 4b.
  Landed: the numbers-only machinery PR #1916, and PR #2024 (amplitudes read
  against the stated parent cell, per Mike's 2026-12-04 comment). Remains:
  the verdict and reason, their help entries, the magCIF release call, the
  analytic column, and their tests. Mike said he would file one issue on a
  single verdict spelling across `SupercellCheck`, the moment family and
  these rows. Checked at `286820c77`: no `undecided` in `src/`.

- **2026-12-17, from [2374](2374-the-agent-written-tests-measured.md) (the planted-error
  measurement of the agent-written tests): six results of the distortion-mode code no fast
  test checks, and two wordings of one message (PR #1998, #2011, #2058).** WP-2374 planted
  small errors, one at a time, in the lines PR #1998, PR #2011 and PR #2058 wrote and ran
  every fast test that executes each line. Each error below changes a result or a message,
  and no test fails. These are missing tests: no defect was found in the code. The judge's
  reading of each, and the test that would catch it, are in
  `2374-measure/rulings/rulings-*.json` under the fault id. Line numbers are those of
  `4e4e190eb`. Checked on main at `28b7054f2` (2026-12-17): every faulted line is still
  there and none is caught by a test changed since (how: WP-2374's handover entry of that
  date).
  - `_nearest_other` (`crystallography/representation/distortion.py`, 1998-02, -05; two
    different missing inputs). On a child cell in a strongly skewed setting, with a plane
    spacing under 1 Å, `ModeDecomposition.pairing_margin` can read 0.1 to 0.3 Å too large,
    so a pairing near a tie reads as safe. Missing: a `[[2, 12, 0], [0, 1, 0], [0, 0, 1]]`
    row in `test_the_margin_is_the_geometrys_on_a_child_cell_far_from_reduced`, expecting
    3.4 Å; and a one-atom P 1 child of the 4 Å cubic Fe parent on axes (1,1,0), (0,−1,1),
    (0,0,−1) with the atom moved 0.1 Å along −x, expecting 3.8 Å.
  - `fitted_reading` and `_record_cell` (same file; 2011-04, -05, -06, medium confidence).
    Every test has exactly two species, small displacements and translations of 0 or ½.
    Three inputs are never reached: a one-element phase (the fault raises `ValueError` while
    the fit report is built), an atom displaced a quarter of a child-cell edge or more with
    no lattice translation (a spurious `DISTORTION_LATTICE_SHIFTED`), and a child group with
    ⅓, ¼ or ⅙ translations, such as an R-centred one (the same spurious code on every fit).
    Missing: `fitted_reading` on each, asserting `shifted == {}`.
  - `distortion_totals` (`report/distortion.py`, 2058-01). `DistortionTotal.primary` can be
    inverted, because the tests check only that it is a bool. Missing: each
    `DistortionTotal.primary` equals `IrrepModes.primary` of the same irrep, on the K3 case.
  - Message text (2011-01 and -03, 2011-07), both in `_lattice_shifted`
    (`report/distortion.py`): the plural in "N listed atoms", and which atoms the message
    says were paired with another image.

- **2026-12-05, from the issue triage (#2026, a defect, reproduced): `displacive_statement`
  raises on a centred parent whose child cell is smaller than the conventional one.** The
  reporter's case is a P2₁/n double perovskite from Fm-3m, child a and b along the parent's
  face diagonals, P = [[½, −½, 0], [½, ½, 0], [0, 0, 1]], det P = ½. Reproduced at
  `e40199d9f` with the issue's own script: `mode_amplitudes` returns, and
  `displacive_statement` raises `RuntimeError: the parent lattice vectors in the child cell
  miscount; this is a bug`. The cause, read in the code: `_lost_translations`
  (`crystallography/representation/distortion.py:1155`) enumerates integer parent vectors
  only. An F parent's conventional cell holds four lattice points, so the child cell holds
  |det P| × 4 = 2 and the loop finds 1. The count check raises, and the coset list would be
  short even without it. The reporter's likely fix: enumerate t + c over the parent's
  centring vectors and expect |det P| × (number of centring vectors) cosets; the two callers
  (`_parent_actions` at :1188, and :1844) then act with the whole parent lattice.
  `mode_amplitudes` already counts these right, so it is the reference for the count. Scope:
  every double perovskite stated on its Fm-3m aristotype (P2₁/n, I2/m, R-3, I4/m children),
  and likely other F-, I- and C-centred parents with a child cell smaller than the
  conventional one. The workaround is `mode_amplitudes` with the fit's covariance, which the
  reporter used on a public Mn₂NiReO₆ WISH series. Mike's open PR #2024 carries the function
  unchanged. This entry re-rates the Priority line. The fix is on the distortion-mode path,
  which is Mike's since 2026-11-21.
  *Answered 2026-12-07:* PR #2046 merged as `f7cc67329` and closed #2026.
  `_lost_translations` now counts a centred parent's classes, and an integral P's list is
  unchanged.
- **2026-12-05, from the issue triage (#2021, a measured report with Mike's provisional
  ruling): a model on mode amplitudes can have several minima the data barely separate.** On
  a synthetic X-ray SrZrO₃ Pnma pattern (Cu Kα, 1 000 counts), a fit on mode amplitudes lands
  on the planted structure or on one with the two R-point blocks exchanged (one seed: R4+
  0.01 Å and R5+ 1.13 Å, against the planted 1.17 and 0.07). Both are true minima, and on
  most seeds every landing carries the same diagnostic codes. The exchanged one ranks first
  on 4 of 10 and 6 of 12 noise seeds at 1 000 counts, and 0 of 6 at 3 000. The eight
  block-sign starts symmetry gives do not cover the minima; uniform random starts reach all
  four. On LaMnO₃ (X-ray, 300 to 30 000 counts) the exchanged minimum appeared in 24 of 25
  patterns and ranked first in one (300 counts). Not re-run here: the census is the
  reporter's, on synthetic data only. Checked at `e40199d9f`: no multi-start search exists
  for mode amplitudes (`MomentMinimum` is in `strategy/magnetic.py`, for moments only).
  **Ruled by Mike, provisional:** an on-call search in `solve_magnetic`'s `MomentMinimum`
  shape (class starts, hold-then-release starts, seeded uniform starts; landings merged at 3
  combined esds; per landing χ², ΔBIC at N/f², block A_τ with esds, codes, "reached by k of
  n", a geometry column beside χ²; no pick). A tie row at ΔBIC 6 comes in its own later PR.
  One `info` at fit close fires only on fits started from `displacive_statement`'s generic
  seed, and ships with the search call. Restraints stay the user's remedy. Revisit triggers
  are in the issue. Yue's part is the stored format: the new call's record (schema) is
  reviewed in the PR that adds it. A LaMnO₃ census in ΔBIC at N/f², with the geometry column
  on its Jahn–Teller octahedra, is owed.
- **2026-12-05, from the issue triage (#2020, a naming proposal with Mike's ruling):
  `DistortionTotal.driving` and `primary` are one test under two words.**
  `IrrepModes.primary`, `ModeAmplitude.primary` and `DistortionTotal.driving` all say
  whether a block's own isotropy group is the child's group. That is Perez-Mato, Orobengoa &
  Aroyo (2010, p. 561)'s symmetry sense of "primary", which can disagree with the energetic
  sense (Campbell et al. 2006, p. 610): LaMnO₃ Pnma's R4+ and M3+ read False, and BaTiO₃
  Amm2's GM5− reads True. **Ruled by Mike:** keep `primary`; both docstrings say "primary
  from the symmetry viewpoint (Perez-Mato et al. 2010 § 2), not § 4's energetic sense, which
  this flag cannot decide", and that all False on Pnma means the primaries are coupled
  (Campbell et al. 2006 § 4.6). `DistortionCandidate.driving` (the irrep a candidate was
  built from) stays. The minimal sets of blocks whose isotropy groups intersect to the
  child's group come later, with #1962. Checked at `e40199d9f`: the ruled docstring wording
  is not on `main` (`schemas/results.py:1048` cites Perez-Mato p. 561 without the
  symmetry-viewpoint sentence). Held for Yue, in the 2026-12-05 triage batch: renaming the
  stored field `DistortionTotal.driving` to `primary` (a stored-format change, with refusal
  of the old name in one release), and whether `DistortionCandidate.driving` (a frozen
  dataclass at `crystallography/magnetic/isotropy.py:2160`, not stored) should read
  `built_from`.
  *Answered 2026-12-13:* PR #2058 merged as `fd9a5f4d9` and closed #2020 on Yue's
  ruling there: `DistortionTotal.driving` is renamed `primary`, with the old name refused
  and a stored one read, and `DistortionCandidate.driving` keeps its name.
- **2026-11-28, from the issue triage (#1829, a proposal): report the mirror-well
  Δχ² for a distortion block.** A mode amplitude or a strain whose sign only a
  weak symmetry breaker sets converges to whichever well its start points at,
  and comes back `converged` with a tight esd. The proposal: after a fit with
  a distortion block, for each parent operation g the child has lost, evaluate
  χ² at the block's image D(g)A (de-duplicated, every other parameter at its
  fitted value, no refit), and report the smallest Δχ² and
  Δχ²/(χ²_red·f²) beside the amplitude with the operation that gives it. One
  diagnostic fires below a stated level, with an `_audit` row; a small Δχ²
  means "sign not determined by the data", never "no distortion". Rule 1's
  second kind: it reports and does not pick. The reporter's evidence is on
  Mike's open PR #1533 (C3b, the candidate route) at `e4a5bbb26`, on a
  synthetic LaMnO₃ Pm child at k = (½ ½ 0) in CW neutron. Freed from 0, the
  strain lands at +0.00200 in 6 of 6 seeds with esd 5e-6, while the two wells
  differ by about 0.1 in total χ². Mn mode 9's sign follows the noise seed,
  3 of 6 wrong, one 6.8 esd from the truth. Not re-run here, since the block
  is on #1533's branch and not on `main` (checked at `02341ffdb`: no
  mirror-image test exists; `distortion_block_tests` refits with a block held
  at 0, not at its image). That verb, which already compares a block's χ² on
  a caller's request, is one seat on offer. Placed here because it reads this
  WP's block. Its shape, placement and threshold are distortion-mode calls, which
  are Mike's since 2026-11-21, so the issue's "your call" goes back to him
  rather than being ruled here. It waits on #1533 merging.
- **2026-11-23, from WP-2220 (closed; PR #1717): the restart test still orders at `FTOL`
  relative.** Yue ruled on 2026-11-20 that a nested comparison's ordering flag
  (`report.layer2._chi2_ordered`) allows the fuller fit an absolute margin of 2 cost units
  (`NESTED_COST_MARGIN`, the lower edge of Kass & Raftery's "positive evidence" band).
  `distortion_block_tests` triggers its restart when a restricted χ² sits below the full one
  by more than `optimize.lm.FTOL` (1e-9) relative, and reads the data χ², not the minimised
  cost. WP-2220 left it alone, since the ruling named only `chi2_ordered` and a restart
  trigger is a different job. Whether the restart takes the same margin is a distortion-mode
  decision, so it is Mike's.

- **2026-11-01, from WP-2067: the purpose table reads every `distortion_modes`
  path as one that moves atoms.** `purposes._ATOM_DRIVERS` lists
  `phases.*.distortion_modes.*` whole. So a warning naming an amplitude keeps
  its level under `structure`, `qpa` and `magnetic`, the purposes that list the
  coordinates. If the metric-subspace task puts a cell-driving path under
  `distortion_modes`, narrow the glob to `…modes.*.amplitude`. Otherwise a
  warning on a strain parameter reads as a warning under `magnetic`, which does
  not list the cell. Then list the strain path under `cell` and `phase_id` too.
  Those purposes list the cell and no `distortion_modes` path, so a warning on
  it reads as info there. `tests/test_data_support.py::test_the_count_reads_what_a_column_reaches`
  checks only the paths `structural_free_paths` counts, so it cannot catch
  either case.
- **2026-11-01, from WP-1418 (#1197, PR #1296): the magnetic cell is now
  right-handed, and that moves two things this WP reads.** `isotropy._reduce_basis`
  swaps its first two vectors when their determinant is negative, so
  `magnetic_cell` and every candidate built on it is stated in a cell with
  det P > 0. (1) The 48 refusals PR #1108's 430-pair sweep met ("bns_number …
  is not the group this statement carries", all P4₂ parents at k = (0, 0, ½))
  came from the left-handed cell naming the mirror type; re-run the sweep on a
  tree with #1296 before treating any of them as #1108's. (2)
  `distortion_candidates` reads the same cell, and a chiral child was the
  mirror crystal: P 3₁ at k = (0, 0, ½), S1(a) was stated as "P 31" with
  det P = −2 and is now P 3₂ with det P = +2
  (`test_a_chiral_child_keeps_the_parents_handedness`). The probe's draws
  moved with the cell, so the unlucky seeds were re-found (R: 55, 83, 111,
  167, 198 of 0-199; M: 291 of 0-379).

- **2026-10-16, from the issue triage (#1002): `IrrepModes.primary` compares
  operation counts only.** `_isotropy`
  (`crystallography/representation/distortion.py`, checked at `138d55dc`)
  returns `len(data.rotations) == n_child_ops`. spglib reports only the
  operations preserving the input cell, so a component whose isotropy group
  is a supergroup still reads as primary. Measured by the reporter: the S4
  component in the I4/mmm child of S6 #1 at R reports `Fm-3m (225)` and
  `primary = True` (32 rotations against the child's 32). Fix: compare the
  space-group number or the operation sets. `DistortionCandidate.primary`
  (#996, open) matches the irrep label and does not read this flag, so the
  defect shows only in `IrrepModes.primary`. Not reproduced here.

- **2026-10-11, from the issue triage (#418, in PR #889): C0b is open as the
  reporter's PR.** PR #889 (opened 2026-10-11, fork) moves isotropy's
  kind-neutral half (`order_parameter_space`, `isotropy_directions` and their
  linear algebra) into `crystallography/representation/order_parameter.py`.
  The moved code is byte-identical apart from docstring cross-references, and
  there are no shims. Everything built on `magnetic/operators.py` stays in
  `magnetic/`. It cites #286 and #565 for context only and changes neither.
  The claims match #418's decision. Checked against the tree at d80ca5f4: no
  `representation/order_parameter.py`. The 2026-10-08 entry below applies:
  the 1.6.0 wheel already shipped `isotropy.py`, so the move is a break and
  belongs in the 1.8.0 staging file. PR #889 touches no file under
  `docs/releases/`.

- **2026-10-08, from WP-1546 (the 1.7.0 cut): the modules C0a and C0b move
  have shipped.** PR #842 moved `irreps.py` and `modes.py` without shims on
  the premise that neither had been released. The 1.6.0 wheel on PyPI ships
  both, and `isotropy.py` too. So each move is a break for code importing the
  old path, and the release notes must record it the day it lands. The 1.7.0
  notes record C0a under Code to check. C0b's move of `isotropy.py` belongs in
  the 1.8.0 staging file.
- **2026-10-08, from the issue triage (issue #286, the reporter's comment of
  2026-10-06): the mode vectors carry no physical length today.** Decision 2
  above chooses the amplitude's unit. The reporter measured why it cannot
  be left to the basis. `basis_vectors` Gram–Schmidts the projected vectors
  in `crystal_metric(space_group)`, the Reynolds average of a generic metric
  whose scale is whatever `wyckoff._compatible_lattice` returns. The
  subspaces do not depend on that metric. The lengths do: on one structure,
  Σ|e|² over the child cell for a unit-amplitude mode varied by about 3×
  across the k points tried. Nothing refines an amplitude yet, so no number
  on `main` is wrong. The reporter proposes AMPLIMODES' convention as the
  answer to decision 2: Σ mult·|ε|² = 1 over a primitive cell of the
  **child** lattice, displacements in Å, orthogonal in the same sum
  (Perez-Mato, Orobengoa & Aroyo 2010, *Acta Cryst.* A66, 558, eqs. 3-4).
  Normalising over the parent's primitive cell differs by √(index). They
  also propose a helper such as `normalise_in_cell(basis, lattice)` and a
  known-answer test: a perovskite tilt amplitude in Å against a published
  decomposition, with AMPLIMODES/ISODISTORT used only as black boxes.
  Checked against the tree at `5d1f5f67`: `basis_vectors`
  (`crystallography/magnetic/modes.py:973`) and `crystal_metric` (`:338`)
  exist as named. The factor of 3 was not re-measured. The choice between
  this and the furthest-atom-moves-1-Å rule above stays this WP's decision.

- **2026-10-05, from the issue triage (issue #679, recorded in
  [1418](1418-the-magnetic-structure-is-determined.md)):** PR #680 makes a
  displacive candidate's group the stabiliser of its own field. The
  Ba₂FeSbSe₅ S3(a,b) child then states an order-4 group and 12 atoms, not
  the order-2 sign-consistent subgroup and 24 atoms the bullet "The declared
  operator list and the group are two different objects" was written from.

- **2026-09-28, from [1338](1338-the-skills-own-gates.md): `references/diagnostics.md` is closed to growth.**
  Every skill file now has a ceiling and a budget below it
  (`tests/skill_caps.py`), and the budget fails a change that grows a file
  past it. `diagnostics.md` (35 111 B) and `diagnostics-indexing.md`
  (35 124 B) sit over their 34 600 B budget, so a row this WP adds there
  comes with an equal cut in the same change, or goes to the file a reader
  meets the code in (the criterion in the `REFERENCE_MAX_BYTES` comment).
  CI's lint job reports each changed file's headroom on the draft PR.

**From WP-1417, 2026-09-27: read § The problem's ΔBIC figures at N/f²
before building on them.** They come from #286 and do not say which N
they were charged at. At raw N a serially correlated powder residual
lets ΔBIC bless almost any gain, and a block of 22-90 modes pays
22-90 × ln N. `report.compare_freed(parent_fit, child_fit)` returns
ΔBIC at N/f², the raw-N figure and each freed amplitude's t-ratio, so
the acceptance can say how many amplitudes are measured one at a
time.

**2026-09-23, from the issue triage (issue #418).** The reporter proposes
moving the representation analysis that PR #389 landed today (`irreps.py`,
`modes.py`, and the `kind`-neutral half of `isotropy.py`) out of
`crystallography/magnetic/` into a symmetry package of its own. Magnetism
becomes one consumer of it and displacive modes the other. A new entry,
`distortion_candidates(parent, k, sites, ...)`, returns per irrep and
direction the child group, (P, p) and each orbit's displacement basis. It is
checked against Howard & Stokes (1998) *Acta Cryst.* B**54**, 782 (R₄⁺ (a,0,0)
→ I4/mcm, (a,a,0) → Imma, (a,a,a) → R-3c; Γ₄⁻ (a,0,0) → P4mm). [Corrected
2026-12-20, after PR #2226: that paper lists the R₄⁺ tilt children only.
Γ₄⁻ (a,0,0) → P4mm is not in it. P4mm follows from the point group 4mm, which
m-3m leaves a polar vector along [100].] Mode-amplitude
refinement is a stated non-goal, so the proposal is this WP's front half.
Checked against the tree at `644dff84`. The three modules hold 4152 lines,
with one mention of "moment" in `irreps.py` and fourteen in `modes.py`.
v1.5.0 shipped only `operators.py` under `magnetic/`, so the three modules
have never been in a release, and moving them breaks no user's import. The
proposed `distortion_candidates` and this file's `displacive_statement`
builder are one object from two directions and must not land as two. The
reporter asks three things and will not start before the answers: v1.6 or
v2+, the package name with or without shims, and whether the entry point
lands with the move or after it. Issue #426's spglib-to-moyo migration
([1452](1452-spglib-to-moyo.md))
touches the same files and is also sequenced after the magnetic PRs; the two
need an order.
**Decided 2026-09-23**, answered on #418: v1.6, as this WP's front half,
with `distortion_candidates` and `displacive_statement` landing as one
object; a clean break with no shims, since the modules never shipped; and
the move first as its own PR, the entry point after it with this WP.

**2026-09-21, from the issue triage — #361's route (b) is a rung of this
WP.** "A child structure refined on its mode amplitudes *and* its moments":
in the displacive child the parent's k = (½,0,½) is k = 0 of the supercell,
so a two-irrep moment superposition is one child irrep with two magnitudes,
refined on 1327's k = 0 moment path over this WP's child. Three things it
needs, measured missing on the fork: the displacive and magnetic builders
sharing one asymmetric unit (the anti-translation exposed rather than
absorbed as a centring), `candidates(kind="magnetic")` accepting an
operator-list parent, and per-site moments with their determinability. The
general primitive, a direct-sum moment basis over several irreps, is 1327's
(its § Inherited, same date). Checked at `4ee4e7f5`: nothing of it is on
`main`.

**From WP-1432 (2026-09-19) — the re-basing defect is fixed.** A tie
whose target is a coordinate DOF now means the same thing after the tenth
write-through verb as after the first, so an amplitude refined through one can
be read back from the variable that names it. Three facts reach this WP. A
second `fit()` on one `Refinement` reports what the first did, which is the
shape a mode-amplitude session runs. `replay` carried the same defect alone and
now rebases too, so a recorded node answers for the model it recorded. And the
anchor settles one rebuild after the declaration and stays put, so a workflow
may declare its ties once and go on editing.

**2026-09-18 — the four rulings #286 asked for before the PRs are cut**, made
on `main` at `84eddb17` against a fork integration branch measured at
`b130bfd4`. Every number below is `main`'s own; the fork's were not reproduced.

- **Milestone: v1.6, opened today.** The seven magnetic WPs are § v1.6 and
  their `Milestone:` lines say so. The order stands as set on 2026-09-16:
  1418's M-6 and M-7 first, then 1327's verb with M-9, then this WP alone. The
  record's § Acceptance carries two rows belonging to this WP — the two lists,
  and the absolute amplitude with its seed — written at the open so they can
  fail.
- **The TOF half splits out of the chain, and #193 is the next fence decision
  rather than a refusal.** `main`'s v2+ fence holds neutron TOF behind #193,
  and 1418's § Non-goals already excludes it, so the two halves cannot ride
  into review in one chain. The magnetic half has a milestone and goes first.
  Three of #286's four questions are consequences of the merge and lapse with
  the split: the `read_gsas2_instprm` collision, `src/rietx/io/CLAUDE.md`'s 58
  lines of TOF rules, and where the TOF evidence lives. **The fence has been
  built through**, which is the case for reopening it: #193's public record
  stops at a 2026-09-05 scoping comment saying "no code and no request for a
  date", while the fork carries a working implementation reaching at least T-1
  and T-2 (`CompiledTOFModel`, `io/instrument_tof.py`, measured Δd/d and a
  GSAS-I PRCF1 corroboration). None of it is visible: the fork's public
  branches carry no TOF branch and the integration branch was not pushed. The
  ask returned on 2026-09-18 is that the TOF half be pushed as its own branch
  with the rungs it reaches named, and the milestone decision is then taken on
  the code. *Decided 2026-09-24 (issue triage, on #193):* the branch is
  `tof-cleanroom-20260923`, and the fence holds until v1.6 closes. The
  decision is then taken on that branch in the reporter's cuts, with the
  legacy-layer location and the NPDF fixtures' provenance decided alongside
  the first cut. *2026-09-27 (issue triage):* the reporter's comment of
  2026-09-25 acknowledges that ruling and adds two items for the T-2/T-3
  cut. (7) TOPAS v6, run as a black box, reproduces the branch's type-3
  back-to-back exponential ⊗ Gaussian, Lorentzian and Voigt peaks in shape,
  area, centre and tail side; the one residual, ~1.5e-3 of peak height, is
  TOPAS's own 1e-3 exponential cut-off and renormalisation (a numerical
  model with that cut matches TOPAS to 4e-5). (8) A staged window tolerance:
  `TOF_WINDOW_AREA_TOL` = 1e-4 makes a Lorentzian-branch evaluation 12-24×
  slower, so the proposal is a coarser, renormalised tolerance in early
  stages and 1e-4 in the last, each stage's recorded, passing only if every
  final parameter sits within 0.1 esd of the all-1e-4 fit on every seed.
  Changing the window between stages and never inside one is what the
  frozen-per-stage invariant allows, and recording what a stage ran at is
  WP-1123's `StageResult.ftol` rule. Both ride with that cut, not before it.
- **2026-09-18, second ruling: magnetic entry points do not enter `api.md`.**
  This supersedes the § In / § Out split below, which is parked rather than
  done. The maintainer's call is that magnetic refinement is uncommon enough
  that its names must not sit in the file every session about to call rietx
  loads whole. So a magnetic verb renders to a generated
  `references/api-magnetic.md`, `api.md` stays the everyday index, and
  `tests/test_skill.py`'s coverage gate now reads the union of `api*.md` — a
  glob, so the PR that creates the technique index has no list to remember to
  edit. Two things this is **not**. It is not the authored
  `references/magnetic.md` the 2026-09-16 ruling assigned the heuristics and
  diagnostic rows; that file stays, and only the generated index is pinned
  byte for byte against `make_api_index.py`. And it is not a byte-cap fix that
  happens to help the reader, but the reverse: the cap follows from the
  context cost. The rule is in root CLAUDE.md § skill, the generator's
  docstring and the gate's comment. **It also removes the cap pressure this WP
  inherited**: `api.md` is 36 280 B of 39 000 on `main`, the chain's ~3 374 B
  of new names is magnetic and TOF, and with magnetic rendering elsewhere and
  TOF fenced, `api.md` grows by roughly nothing. Estimated rather than
  measured, the integration branch not being visible from here.
- **`references/api.md` is split, not re-capped.** *(Parked 2026-09-18 by the
  ruling above. Kept because `api.md` will outgrow the wall again on its own,
  and this is where the seam was measured.)* `API_INDEX_MAX_BYTES` is
  39 000 against a **40 kB** physical wall — Bash truncates above it to a 2 kB
  preview, which is the whole derivation — so a raise buys a few hundred bytes
  in front of a bar that cannot move. On `main` today the file is 36 280 B, up
  191 B since `b130bfd4`, so the chain's +3 374 B lands at roughly 39 650 B and
  654 B over. The seam is measured and it is § In (8 840 B) plus § Out
  (2 379 B), 31 % of the file and the two sections every reader and writer
  since WP-1118 has grown: `references/api-io.md` leaves `api.md` near 25 kB
  with 14 kB of room. It costs nothing in routing, because `SKILL.md`'s table
  already routes two of its three `api.md` rows to `§ In` and `§ Out` by name;
  those cells get shorter. The generator's `SECTIONS` table and `test_skill.py`'s
  `API_INDEX` single-file assumption are the two edits. Not the chain's to
  carry: it lands as a maintainer commit and the PRs rebase onto it.
- **`src/rietx/io/CLAUDE.md` gets a cap bump, not a second file.** A second
  always-loaded file under `io/` auto-loads only with a subtree, and the TOF
  readers sit beside the CW ones rather than under one, so the file would be
  loaded by nothing. `main` is at 484 lines against 485, so *any* io rule needs
  a bump — 1328's magCIF reader included, and that one is in this milestone.
  The bump is ordinary: make it in the commit that says so, with its paragraph
  in `docs/milestones/process.md` § The caps diary, as this session's own
  ROADMAP bump did.
- **Measured evidence does not go in a shipped milestone record.** Protocol
  rule 4 sends counts and timings to the WP handover entry; rule 5's milestone
  destination is the **in-flight** record's narrative, and § "Additions this
  milestone makes" is for release notes. v1.4 is shipped. So the Δd/d numbers,
  the GSAS-I PRCF1 corroboration and the Mantid GEM bin-width check belong to
  the TOF WP, which does not exist because TOF is fenced — they stay on the
  fork until it does.
- **`read_gsas2_instprm`, for when the fence moves: one reader on `Type`.**
  `.instprm` is one suffix under one program, and the file states which
  quantity it holds. `io/instrument_profile.py` already reads `Type`, already
  keys `CW_TYPES`/`HISTOGRAM_TYPES` as shared data, and already refuses a
  flight-time bank *by name* saying it "puts a different quantity on the x axis
  than PatternData holds". That refusal is the branch. A `_tof` suffix makes
  the caller choose from a suffix that is identical either way, which is the
  one thing § Dispatch says this subtree never does. If the two halves return
  different types the dispatch moves one level up and the answer discriminates
  on `kind`, never on shape (WP-1110); if a TOF profile and source can be union
  members, there is one return type and no question.

From the 2026-09-16 `/pr-review` round on issues #286 and #293, measured on
`main` at `f1d89cb0` and posted to both threads. Nothing here was measured on
the reporter's fork.

- **An amplitude's Jacobian column is exactly zero at A = 0, and so is the
  whole block.** The lost parent translation carries the mode field to its
  negative, so the pattern is an even function of the amplitude vector and its
  gradient at the origin vanishes for every mode at once. Measured on a toy
  zone-boundary superstructure (P1, a = b = 4 Å, c = 8 Å, an antiphase Sr pair
  at ¼ and ¾): dχ²/du is −2.9e-8 at u = 0 against −1.57e7 at u = 0.005, and
  χ²(u) is symmetric in u to 2.4e-15. Three consequences for the tasks below.
  A = 0 is a local *maximum* of fit quality along the mode, so an amplitude
  needs a seed rule of its own, in the shape `Stage.strain_seed` has for
  Stephens coefficients (`Stage.seed` reaches softplus entries only, and an
  amplitude is signed). The `d_f2_d_xyz` contraction is then a correctness
  question as well as a speed one: the toy escaped A = 0 only because the
  peak-chain column is a finite difference, so an exact analytic column would
  remove the ability to start from the parent. And the acceptance needs a case
  that *starts* at the parent, which the A = 0 control does not cover.
- **A single amplitude's sign is a domain label, not a measurement.** Two runs
  seeded at ±0.005 converged to ±0.01251 with Rwp agreeing to fifteen digits.
  Perez-Mato, Orobengoa & Aroyo (2010) §7 says the same from the other end: the
  lost translation maps the structure to its antiphase domain and flips the
  primary mode's sign alone. Only relative signs inside a basis are measured.
  Anything printing an amplitude states the convention, or it is the confident
  wrong singleton the FitReport rule forbids.
- **A mode cannot drive coordinates, and the DOFs it must drive re-base under
  it.** `tie` on `phases.0.atoms.0.z` is refused (*symmetry outranks a user
  tie*), so the expansion has to be written on `…dof.k`. A coordinate DOF is a
  displacement from the stored coordinate and returns to zero on every table
  build, while a variable keeps its value, so a variable driving one re-applies
  itself at every write-through verb: z ran 0.26 → 0.27 → 0.28 → 0.29 → 0.30
  over four unrelated `set_values` calls with `vars.A` fixed at 0.01. Seeded at
  0.005, an antiphase pair ended at +0.02251 and −0.01751, so the child stops
  being the symmetry-adapted structure the amplitude names. A second `fit()` on
  the same `Refinement` reported **A = 0.0** while the structure still carried
  u = 0.0200. **So an amplitude has to be absolute**, in the `Atom.aniso` and
  Stephens pattern, or the parent base has to be pinned in the mode record.
  The underlying defect is WP-1432's and is not this WP's to fix.
- **The reported quantity is the per-irrep amplitude, not the basis
  components.** AMPLIMODES normalises each mode within a primitive cell of the
  child lattice in absolute units (eq 3) *and* orthonormalises the basis
  (eq 4), the second of which is free across irreps and across parent orbits
  and needs an explicit orthogonalisation within one orbit's several free
  amplitudes. Eq (6)–(7) then give A_τ = (Σ_m A²_{τ,m})^½ with a unit direction
  {a_{τ,m}}. A_τ is basis-independent and the individual A_{τ,m} are not, which
  reframes § The 65 K acceptance's "0 of 22 individually supported": that test
  asked a question the arbitrary basis chose. Gate `DISTORTION_MODE_UNSUPPORTED`
  on A_τ, with its esd through the block covariance in `model/geometry.py`'s
  J·Cov·Jᵀ pattern.
- **§ The 65 K acceptance's S3(a,b) row is superseded.** #286's 2026-09-15
  23:53 comment retracts the refusal after fixing the ε bookkeeping, and the
  02:42 comment qualifies what replaced it: ΔBIC −179.1 → +21.0 → +57.0 at a
  4× cap, Rwp 0.0622 → 0.0547 → 0.0535, the 71.9° window 182.4 → 23.8 → 19.0,
  still 0/32 individually supported, still stopping on the iteration cap, and
  the 46.7° window getting *worse* (25.3 → 48.8 against 40.1 for the parent)
  while 57 ordinary Bragg positions lose more than 20 % of the 71.9° peak
  height. Neither "rejected" nor "supported" is safe for S3(a,b). Fold the row
  in rather than quoting the old one.
- **The declared operator list and the group are two different objects.** The ε
  fix reduces a displacive child's declared list to the sign-consistent
  stabiliser of its mode field, a strict subgroup. The full child group still
  has to drive reflection generation, multiplicities and the metric derivation
  of § The metric subspace, since reading `cell_constraints` off the reduced
  list refines the cell with more freedom than the crystal has. Whatever shape
  the operator-list phase takes with 1327, it carries both.
- **The bracketed label costs an audit.** `Phase.space_group` is read at 80
  sites in 23 modules, including five foreign-format writers (fullprof, gsas,
  gsas2, topas, recipe) and four GUI modules. gemmi raises on the label
  (`ValueError: Unknown space-group name: Pm [unnamed in 2a,b,a+c]`), so the
  bracket fails loudly, which is the safety property working. WP-1103's
  third-member rule applies: audit the readers before the field lands, and the
  exporters refuse rather than write a symbol they cannot honour.
- **The metric fallback is measured unreachable from any tabulated setting, and
  its trigger is a count comparison.** Over all 564 gemmi settings the
  two-dictionary read-off agrees with the invariant-subspace dimension 564/564,
  every span test passes (worst residual 7.5e-16) and `cell_constraints` refuses
  none. On the refusing side, a Pnma doubling at k = (0,½,½) rebuilt from the
  transform alone (a′ = a, b′ = 2b, c′ = b + c) gives G₂₃/G₂₂ = 0.5 exactly, and
  the read-off's shortfall depends on which parent operation survives: 4, 5 or
  6 free against a 4-dimensional subspace. A fallback keyed on "the read-off
  found nothing" misses the middle case. Detail and the three answers are in
  #293's thread.

- **2026-10-11, from the issue triage (#286): the reporter's comment of
  2026-10-08 proposes the three reserved decisions, four chunks and two
  questions, with no reply yet.**
  - Unit: AMPLIMODES normalisation, Σ mult·|ε|² = 1 over a primitive cell of
    the child lattice in Å, reported as A_τ (the 2026-09-16 thread answer
    already agreed this). New are two clauses: normalise and project in the
    unstrained reference metric Pᵀ·G_parent·P, with strain a separate Γ-point
    term, and a polar child's origin zeroes the global translation. Measured on
    `gsas2_bt1_lamno3.cif` against Pm-3m: R4+ 1.19, R5+ 0.09, X5+ 0.55, M2+
    0.34, M3+ 0.90 Å, against Perez-Mato et al. 2010 Table 13's 1.19, 0.09,
    0.56, 0.36, 0.90. The strained child metric moves one irrep by up to
    0.04 Å. The furthest-atom unit is 2.0-2.8× by irrep, so it becomes a
    derived column and the fork's ±0.5 Å bound goes.
  - Hook: the affine block built in one pass (480 `tie` calls cost 202 s, the
    block milliseconds). No analytic contraction: 73 ms a Jacobian for 22
    amplitudes on a 40-atom child, 0.79 s at 160 atoms. The seed comes from the
    builder, so no `Stage` field is needed while `api.md` is at its cap.
  - Cell: `magnetic_supercell` refuses 5 of 36 displacive children of a Pnma
    parent (C-centred types in a primitive doubled cell). The proposal derives
    the child's cell through a `DerivedBlock` (WP-1804) plus Γ strain
    amplitudes held at zero, replacing #293's `MetricConstraints`.
  - Chunks, one PR each: (1) modes in Å in the reference metric, acoustic
    modes removed, `mode_amplitudes`; (2) the derived cell; (3)
    `Phase.distortion_modes` and `displacive_statement` with a schema bump,
    NaTaO₃ P4/mbm M3+ 0.38 Å and BT-1 LaMnO₃ as positive arms; (4) reporting,
    `DISTORTION_MODE_UNSUPPORTED` gated on Hotelling's T² (a null 22-mode
    block passes a 2σ gate on A_τ every time).
  - Question 1, for the maintainer: is the unit accepted with its two
    clauses? Question 2: may the acceptance row "Ba₂FeSbSe₅ S4(a,b) refines to
    the fork's figures" become "A_τ and T² on the shipped BT-1 LaMnO₃
    pattern", since the private run used the furthest-atom unit at raw-N ΔBIC
    and predates #680?

  Checked against the tree at 7d9be3cb: no `distortion_modes`,
  `displacive_statement` or `DISTORTION_MODE_UNSUPPORTED` under `src/` or
  `tests/`; `crystallography/representation/{irreps,modes}.py` exist (PR
  #842). The refusal count and timings were not re-measured. Whether PR #448
  or #680 settled the 2026-09-16 "field spelling" question for a phase
  carrying both operator lists was not checked, and chunk 2 may depend on it.

- **Decided 2026-10-11 (#286): the unit and the acceptance row.** The
  AMPLIMODES unit is accepted with both clauses: modes are normalised and
  projected in the unstrained reference metric Pᵀ·G_parent·P, with strain a
  separate Γ-point term, and a polar child's origin removes the global
  translation. The acceptance row "Ba₂FeSbSe₅ S4(a,b) refines to the fork's
  figures" becomes "A_τ and Hotelling's T² on the shipped BT-1 LaMnO₃
  pattern", against Perez-Mato et al. 2010 Table 13 (R4+ 1.19, R5+ 0.09,
  X5+ 0.56, M2+ 0.36, M3+ 0.90 Å). The old row's run used the furthest-atom
  unit at raw-N ΔBIC and predates #680, and the new one is public and
  rerunnable.

- **Decided 2026-10-22 (#286): chunk 3 splits in two, and 3a opens now.**
  The reporter asked on 2026-10-21 to split chunk 3, neither half stacked.
  **3a** is the amplitude block: `Phase.distortion_modes`, absolute
  amplitudes driving the coordinates through C, the builder's seed, the
  per-parent-site Biso ties, and `displacive_statement` of a *given* child
  through `distortion_basis`. It opens off `main` now, beside #996 and
  before chunk 2. **3b**, a small follow-up opening after #996 and chunk 2
  merge, carries `displacive_statement` from a `DistortionCandidate` and the
  derived cell's strains in the seed rule. The reason is chunk 4: its
  reporting (A_τ with its esd, Hotelling's T², `DISTORTION_MODE_UNSUPPORTED`)
  is designed by measuring on the block's API, so the block should be the
  one that ships. The 2026-10-08 order was a sizing of the work, not a
  dependency, and 3a needs nothing from #996 or chunk 2. Checked against the
  tree at `4ca36160`: `distortion_basis` is on `main`
  (`crystallography/representation/distortion.py`, from #950), and there is
  no `distortion_modes`, `displacive_statement` or
  `DISTORTION_MODE_UNSUPPORTED` under `src/` or `tests/`. Two costs to
  expect. 3a carries chunk 3's `SCHEMA_VERSION` bump (main at 0.59), which
  `/pr-review` step 4 syncs against whichever schema PR lands near it. And
  #996 touches `representation/distortion.py`, `magnetic/isotropy.py`,
  `_audit.py` and `references/api-magnetic.md`, files 3a will likely share,
  so whichever merges second may need a sync or a rebase.

- 2026-10-31, from the issue triage (issue #286): chunk 4 is split under
  #1224's machinery-before-heuristics rule (reporter, 2026-10-29 and
  2026-10-30). C4a is the quantities. It gives each irrep block's A_τ with its
  esd, and T² as a reported number with no p-value. It adds `DistortionTotal`,
  and a restricted refit per named block that reports ΔBIC, Λ with its p, and
  both χ². It also gives A_det, with the support bar as a required argument.
  C4a is open as PR #1238. It builds question 5 (where `distortion_support`
  lives) as a `Refinement` method, pending a ruling. C4b is the verdict: the
  ΔBIC > 6 bar, `DISTORTION_MODE_UNSUPPORTED` and its scope rule. It waits on
  the reporter's 2026-10-22 questions 1-4, which are unanswered. Q1 replaces
  the "Hotelling T² gate" this WP recorded on 2026-10-11. The reason: T²
  against χ²_m called a zero-truth block at p < 0.05 on 0.47-0.63 of seeds. Q2
  puts the bar at 6 rather than 0. Q3 sets the warning's scope. Q4 adds a
  verdict field, against `FreedComparison`'s precedent. The 2026-10-23
  follow-up says A_det keeps its "uncalibrated on misfit" label for good. On a
  planted misfit it misses the 50 % point by −10 % and +34 %. Checked against
  the tree at d87c8cc91: `distortion_support` and
  `DISTORTION_MODE_UNSUPPORTED` do not exist, and C3a is on main (PR #1107).
  The reporter's figures were not re-run.

- 2026-10-31, from the issue triage (issue #1247): `distortion_candidates`
  raises `RuntimeError: a candidate operation does not map the parent's atoms
  onto themselves in the magnetic cell; this is a bug` for every centred
  parent. The reporter's sweep over the first ITB setting of all 230 types
  found 1318 of 1318 calls on I, F, C, A and R lattices failing, and every P
  lattice stated. Cause, read from the code: `_standard_child`
  (`magnetic/isotropy.py:2276`) lists each atom once per `site_orbit` image,
  whose images already include the centrings, then adds every
  `candidate.cell.translations` shift (`:2301-2308`). At k = 0 those shifts
  are the centrings again, so each position appears more than once and
  `image_of` finds two hits (`:2318-2321`). The reporter's dedupe modulo the
  magnetic cell makes all 4940 calls of the sweep state a child that passes
  the exact setting check. Checked against the tree at d87c8cc91: rocksalt
  NaCl (`F m -3 m`) raises at k = 0 and at k = (1/2, 1/2, 1/2), reproduced
  with the issue's snippet (`scratchpad/lane-B/r1247.py`). The tests use only
  the primitive cubic perovskite. The fix turns a self-declared bug into
  candidates, so it changes what a released call does and owes a release note
  under § Changed, as PR #1135 did.

## Non-goals

- Moment modes (SARAh-style basis-vector amplitudes): 1327 owns
  `Atom.moment`, and the projection engine is 1418's.
- Superspace and incommensurate k (#258, fenced).
- Deciding the schema of an operator-list phase apart from 1327.

## Tasks

- [ ] Decide, with the maintainer: the amplitude unit (Å-normalised against
      AMPLIMODES' convention), the engine hook (affine block first, analytic
      contraction when measured slow), and the operator-list phase shared
      with 1327.
- [x] `Phase.distortion_modes` and `displacive_statement`; the child's
      coordinates derived through C; the Biso ties per parent site.
- [ ] ~~`DISTORTION_MODE_UNSUPPORTED` and~~ `CHILD_GROUP_UNNAMED` as
      `GuardFinding`s with `help.py` entries; their skill rows in
      `references/diagnostics.md` § 7 per #287's ruling.
      (`DISTORTION_MODE_UNSUPPORTED` retired: C4b ships no unsupported-block
      warning, Ruled by Mike, 2026-11-23.)
- [x] The metric subspace: `MetricConstraints` as the fallback, esds
      propagated, the span test on all 39 children and the ten settings
      bit-identical.
- [ ] The analytic column with declared reach, if the affine route is
      measured too slow; cross-backend rows.
- [ ] Manual Part 2: the mode expansion and the metric parameterisation with
      *Source* lines; Part 1 chapter.
- [ ] Tests, including a synthetic zone-boundary superstructure whose
      published amplitude is recovered, with PNGs to `tests/output/`.
- [x] With a Pawley phase in the fit, find why a refit that frees nothing misses the fit's χ²
      ([#2648](https://github.com/yue-here/rietx/issues/2648), found in PR #2647). Then ΔBIC is
      compared with a χ² the refit reproduces. `Refinement.evaluate` misses it in the same way, so
      the fault is wider than the block tests.
  - *Mike's numbers, not re-run here* (four simulated SrTiO₃ children with no tilt and a weak
    Pawley NaCl phase beside them): the fit's χ² was 3037.6, 3006.1, 3154.4 and 3011.5, and
    `evaluate` gave 3048.8, 3005.7, 3168.6 and 3014.8. ΔBIC read +0.4 and +2.0 on two of them,
    where −7 to −8 is right.
  - *The issue's small case, re-run 2026-12-25* (CeO₂ and NaCl, Windows, Python 3.12): with both
    phases Rietveld the two χ² agree to every printed digit. With NaCl fitted by Pawley the fit
    read 4010.529 to 4010.626, by where W started, and `evaluate` 4010.524 to 4010.526. After
    the same stage ran twice the two agree at 4010.524.
  - *Cause not known.* Holding the Pawley phase's cell leaves the difference (Mike).
  - *Found and fixed 2026-12-27, PR #2653 (WP-2062):* such a fit skipped the last sizing of its peak windows. *Run
    2026-12-30 at `4240f87aa2` by the issue triage:* the fit's χ² and `evaluate`'s agree to every printed digit in all nine rows of
    the issue's script. Two separate fits can still differ by about 2 in χ² from the windows alone. Sharing the
    magnetic windows between two compared fits is left to Mike's session (WP-2317, entry of 2026-12-26).

## Acceptance

On the shipped BT-1 LaMnO₃ pattern against Pm-3m, A_τ reproduces Perez-Mato
et al. 2010 Table 13 within 0.03 Å, the bar `test_lamno3_reproduces_table_13`
holds the shipped decomposition to, and Hotelling's T² is reported for the
block (decided 2026-10-11, #286; the bar ruled by Yue 2026-10-31 on #1238,
replacing "within its esds": the pattern is at 50 K and Table 13 at 300 K, so
an esd bar measures the temperature difference, and M2+ sits 3.8 esd off at
0.3334(69) Å against 0.36);
every A = 0 control equals |det P|² × parent; the ten named settings and
every shipped fixture are bit-identical.

```sh
.venv/bin/python -m pytest tests/test_params.py tests/test_params_surface.py tests/test_distortion_modes.py -q
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
```

## References

- Issues #286 (and its comment), #293, #256 § M-10.
- Perez-Mato, J. M., Orobengoa, D. & Aroyo, M. I. (2010), *Acta Cryst.*
  A**66**, 558 (AMPLIMODES); Campbell, B. J., Stokes, H. T., Tanner, D. E. &
  Hatch, D. M. (2006), *J. Appl. Cryst.* **39**, 607; Kerman, S. et al.
  (2012), *Acta Cryst.* A**68**, 222.
- Maier, S., Gaultois, M. W. et al. (2021), *Phys. Rev. B* **103**, 054115
  (Ba₂FeSbSe₅).
- The fork: `mustachefeeling/rietx` at `distortion-modes` (31 tests) and
  `operator-list-basis`, as a reference implementation only.

## Handover log

### 2026-12-25 — a block test refits under the settings of the fit it is read against (PR #2647)

The test that asks whether a distortion is needed no longer reports a tilt that is not there after a
fit with its own peak windows or restraint weight. It holds the distortion at 0, refits, and compares
the two χ². The refit ran at the default windows and weight whatever the fit had used, and the
difference was counted as the tilt's. Four kinds of fit were affected: another window width on the
last stage, another restraint weight there, a closing stage asked for, and a magnetic width freed,
which runs a closing stage unasked. A nuclear fit at the default settings gives the numbers it gave
before.

- *Done.* The test's three refits (block held, restart, reduced child) take the stage WP-2418's
  `refit_stage` builds, in the one-stage `_RestartPlan` that `Refinement.evaluate` runs. They do
  not take a coarse `ftol` or `lorentz_window_tol` from the fit's last stage. Neither enters how a χ²
  is measured, and a restart has to finish what they left short of the minimum. PR #2629 left this
  file to us.
- *Measured* (simulated neutron patterns of SrTiO₃'s I 4/m c m child with no tilt, three seeds, macOS,
  Python 3.12, on `main` `89a9936e1`). ΔBIC of the tilt, which should be about −ln N_eff:

  | the fit's plan | before | after |
  |---|---|---|
  | `mccusker_structural` | −7.6 to −7.8 | the same |
  | with `closing_window_tol=1e-3` | 58.9 to 106.3 | −7.4 to −7.8 |
  | last stage `window_slack_deg=0.5` | 9.0 to 38.4 | −7.4 to −7.7 |
  | last stage `window_slack_deg=3` | 53.8 to 109.8 | −7.4 to −7.8 |

  With a restraint on one Biso and the last stage at `restraint_weight_scale=0`, one of the patterns
  read +73.6 before and −7.7 after.

  A real block stays found: LaMnO₃'s Γ child with planted modes and the closing stage read 115.8 to
  118.4 before and 106.5 to 114.7 after. A refit that frees nothing now has the fit's own χ² to
  1e-12 (`tests/test_distortion_block_machinery.py`). Ten default calls on four children give the
  same numbers as before.
- *Found, not changed.* With a Pawley phase fitted beside the child, a refit that frees nothing misses
  the fit's χ² by up to 14, before and after this change, and `evaluate` misses it in the same way.
  On two of four simulated patterns with no tilt, ΔBIC then read +0.4 and +2.0. The cause is not
  known.
- *Left.* `solve_magnetic` builds its reference fit with a bare stage too. That fix is a pull request
  of its own, since the magnetic solver is being changed elsewhere. Task 2 is unchanged.

### 2026-12-23 — a parent whose atoms carry an irrep only as a translation is answered (#2509)

`distortion_candidates` now answers for apatite's Ca site at k = 0, where it used to stop
the whole call with "this is a bug". When every atom moves by the same vector, the crystal
is not distorted. An irrep that these atoms carry only in that way has no child, so its
candidates come back refused, saying so, and every other candidate is stated as before.

- *Cause.* The mode basis takes the uniform translation out at Γ (the unit ruled on #286).
  One atom on 4f of P 6₃/m holds E1u once, and that one copy is the translation. The probe
  moves the atoms along every mode the isotropy group allows, so E2g and Bu gave the right
  group, and the missing E1u component raised. In h.c.p. the probe already refused the same
  irrep as `DISTORTION_CHILD_LARGER`.
- *Done (PR #2544).* `isotropy._only_translates` compares two character inner products, the
  irrep's in all the atoms' displacements and in the polar vector. Equal counts refuse the
  candidate before the probe, under `DISTORTION_CHILD_LARGER`, with `draws` empty. A
  candidate the probe refused for this cause keeps its code and has the new message.
- *Measured.* One-atom parents over all 230 groups at Γ, 796 sites of up to 48 atoms a cell
  (24 in twelve cubic groups): `main` raised in seven groups (P 6/m, P 6₃/m, P 6/m m m,
  P 6/m c c, P 6₃/m c m, P 6₃/m m c, F d -3 c) and this tree in none. (0, 0, z) raises as
  (1/3, 2/3, z) does. The irreps refused as a translation match a second count, from the
  atoms each operation leaves in place, at every site.
  The test's counts are written by hand from a factor-group analysis. 2H-MoS₂'s are the
  published 18 modes, and its two orbits are the control.
- *Settled by Claude* under #286's ruling and PR #1135's refusal shape: the existing code,
  over a fourth one. A blind check picked the same, and sent the call to Mike.
- *Ruled by Mike,* 2026-12-23, on
  [#1075](https://github.com/yue-here/rietx/issues/1075#issuecomment-7984006339): one code. The
  meaning and what the reader does next are the same, and an empty `draws` tells a refusal made
  by counting from one made by the probe.
- *Found, not changed.* `test_distortion_block_machinery.py::test_after_a_restart_each_row_reads_the_restarted_fits_covariance[16]`
  (slow) fails on Windows, on `main` `b8232a77a` too: 0.99068 against 0.98350 ± 0.003. Its
  own comment records the macOS to Linux split of the same number. Main has since moved the
  test to seed 39 (PR #2527), and it passes here.
- *Checked* with `main` `8ca0f1d03` merged in (Windows 11, Python 3.12, `[dev]`). Slow rows of
  the distortion, displacive and isotropy files: 55 passed, 1 xfailed. Fast suite on a local
  merge of this branch, #2543 and #2554: 20 470 passed, 619 skipped, 31 xfailed.
- Next: nothing here waits for Mike. Task 2 is unchanged.

### 2026-12-23 — PR #2275 lands #1998's three follow-ups, and one warning beyond them

Mike's PR #2275 merged on 2026-12-23 as `34159f957`, after review. rietx pairs each atom of a child
structure with a site of its parent before it reads the mode amplitudes. On a strongly skewed child cell
it could measure the distance to the wrong copy of that site and refuse a good structure. It now measures
to the copy nearest in Å. Where two readings of one structure are equally good, a fit now says so and
leaves the choice to the person. C4b, the verdict, remains.

- *Done.* The pairing of `mode_amplitudes` and `displacive_statement` takes the nearest image in the
  reference metric. The refusal of a field its own modes do not reach opens with `CHILD_FIELD_UNREACHED`.
  `DISTORTION_READING_UNDECIDED` (warning) names what was open where a shifted reading exists and is not
  settled. The totals are then the refined parameters' own, and the suggestion gives the `set_values`
  call that takes the shorter vector. `_RESIDUAL_TOL` has its audit row.
- *Measured.* The review's two skewed one-atom cells were refused on `main` at 8.089 and 8.006 Å and now
  decompose (PR body). The full suite ran on the tree that `main` reached with #2328 and #2342 (Windows,
  Python 3.12, `[dev,jax]`): 21211 passed, 384 skipped, 49 xfailed, 1 xpassed, 2 failed. Neither failure
  is this PR's. `test_after_a_restart_each_row_reads_the_restarted_fits_covariance[16]` fails on Windows
  without it, at the same value, and waits on Mike (#1075). The other was the skill's size budget, which
  #2328 and the PRs merged beside it passed together.
- *Next.* Mike has two follow-ups from the review, neither blocking: the new warning's wording, and one
  refusal that misstates a distance at a tie. PR #1622 needs one docstring paragraph merged by hand
  against this. Post-merge bookkeeping by a ghostshift lead, PR #2521.

### 2026-12-23 — PR #2028 gives the mode amplitudes a map of their domains

A distorted structure can be written with some of its mode amplitudes reversed in sign and still
be the same crystal, seen in another domain. Two fits that differ only that way agree. rietx can
now list which sign patterns are equivalent, so such a pair need not be read as two answers.
`AmplitudeAction.domain_map()` returns the list as numbers. It gives no verdict and changes no
fit. Mike's PR #2028 merged on 2026-12-23 through #2561. Entry from that merge round, docs only (PR #2567).

- *Done.* A frozen `DomainMap` (`crystallography/representation/distortion.py`): each parent
  operation's action on each irrep block, the block's sign where the action is ±1, and the
  products of signs that no operation changes. `representatives` holds one sign pattern per
  class, made as it is read. It is `None` where a block has no sign, with the reason beside it.
  The source is Perez-Mato, Orobengoa & Aroyo (2010), *Acta Cryst.* A66, 558, § 7. The Theory
  tab carries the equations. Verified by exact identities, and not yet validated.
- *Ruled by Mike, in the PR.* The method's shape, and that the patterns are made as they are read.
- *Measured.* On a P 1 child with 2²⁵ classes, peak memory fell from 9.82 GB to 0.18 GB and the
  time from 57 s to 1.3 s (the PR, Linux x86_64). The review ran 1650 tests passed and 1 xfailed
  on Windows.
- *Not in it.* Displacive amplitudes only. A magnetic one needs the axial law and the
  time-reversal signs in `AmplitudeAction.act` first.
- *Next.* C4b, the verdict, as before.

### 2026-12-20 (3rd session) — PR #2225 gives `child_metric` a public inverse

Mike's PR #2225 merged on 2026-12-20 as `97de64548`, after review. A child's cell is
the parent's cell carried through P plus a strain its group allows. `metric.child_metric`
builds the child's metric from the strain amplitudes. The new public
`metric.strain_amplitudes` reads the amplitudes back off a child's metric, and returns
the residual, the part of the strain its basis cannot span. Before it, `_parent_cell_of`
did that read-back itself through two private helpers of `metric`. It now calls the
public function, and its outputs are bit-identical. Nothing changes for a user. This
pays follow-up 4 of #1533's round 1, item 3 of the 2026-12-03 entry's "Open for Mike".
C4b, the verdict, remains. Post-merge bookkeeping by a ghostshift runner, close-only
PR #2442.

- *Done.* #2225 (`fu/owed-1533`, Mike) merged as `97de64548`, merged by Yue. Two
  commits: `7446c96a4` adds `strain_amplitudes(parent_cell, p_matrix, g_child, basis,
  fixed_angles=None)` beside `child_metric` and moves `_parent_cell_of`'s read-back into
  it, and `1493c9c1e` cites Campbell, Stokes, Tanner & Hatch (2006) § 4.5, p. 611 in its
  docstring. `_parent_cell_of` keeps its own refusal ("the cell does not have the
  symmetry its group states"), judging the returned residual against `_RANK_TOL`. On `main`
  no `src/` file calls `metric._inner` or `metric._normalised_frame` from outside
  `metric`. `tests/test_parent_cell.py` gains
  `test_strain_amplitudes_inverts_child_metric` (13 strain children, amplitudes back to
  1e-15) and `test_strain_amplitudes_reports_what_its_basis_cannot_reach`. No release
  note or manual entry is owed: `tests/api_surface.py` keeps `rietx.crystallography` off
  the documented surface. No task box moves.
- *Not touched by #2225.* Items 1 and 2 of the 2026-12-03 entry (the order of
  `Also in 0.63` notes in `docs/contracts/schema.md`, and `CHILD_VARY_RESET`'s
  suggestion when no reset row has a carrier) stay open as recorded there.
- *Open, for Mike* (distortion modes are his to decide; nothing here decides them). The
  review's one follow-up: `strain_amplitudes` refuses a singular P by an exact
  `np.linalg.det(p) == 0.0` (`crystallography/metric.py` line 286). That is right for
  the integer and rational P every caller passes today. A float P that is nearly
  singular would pass, and `inv` would amplify its rounding. Whether to add a tolerance
  is his call.
- *Measured by the review* (Windows 11, Python 3.12, the review bench's `[dev,jax]`
  venv, the branch merged onto `main` `071899ebd` as `b59bc792d`). Fast suite: 19338
  passed, 351 skipped, 31 xfailed, 3 failed. Slow suite: 1034 passed, 8 skipped, 18
  xfailed, 1 xpassed, 1 failed. All four failures also fail on plain `main` on Windows
  (`test_one_writer.py` twice, one `test_gui_agent_panel.py` case, and
  `test_distortion_block_machinery.py::...covariance[16]`). `tests.audit_delta`: no row
  changed. `tests.reader_output`: unchanged. This entry's PR ran only the docs checks.
- *Next.* C4b, the verdict, per the 2026-12-20 `### Inherited` record of Mike's
  ruling.

### 2026-12-20 (2nd session) — PR #2226 narrows a Howard & Stokes 1998 credit to the tilt children

Mike's PR #2226 merged on 2026-12-20 as `e2dbf130e`, after review. Howard & Stokes
(1998), *Acta Cryst.* B54, 782, treats octahedral tilts. A test credited it with the
Γ₄⁻ polar children of Pm-3m (P4mm, R3m, Amm2) as well as the R₄⁺ tilt children
(I4/mcm, Imma, R-3c). The test now credits the paper with the tilt children only. It
states the polar three as point-group arithmetic: m-3m leaves 4mm, 3m and mm2 for a
polar vector along [100], [111] and [110]. No assertion changed, so nothing the test
pins moved. This file made the same misattribution in its `### Inherited` section, and
this entry corrects it. Two other citations of the paper in Mike's code are unchecked
and stay open for him. C4b, the verdict, remains. Post-merge bookkeeping by a
ghostshift runner, close-only PR #2438.

- *Done.* `40999e890` edits `tests/test_distortion_candidates.py` only: the module
  docstring, the test's docstring, and its name. `test_the_perovskite_children_are_howard_and_stokes`
  is now `test_the_perovskite_tilt_and_polar_children`, and nothing else referred to
  the old name. No source is cited for the polar three. #2226's description names
  Stokes & Hatch's *Isotropy Subgroups of the 230 Crystallographic Space Groups* and
  Howard & Stokes (2005), *Acta Cryst.* A61, 93, as likely sources, neither checked. No
  task box moves.
- *Corrected here.* The 2026-09-23 issue-triage note in `### Inherited` (issue #418)
  said the proposed `distortion_candidates` is checked against Howard & Stokes (1998)
  for Γ₄⁻ (a,0,0) → P4mm too. That note now carries a dated bracket saying the paper
  lists the tilt children only. `### Inherited` is a mailbox that sessions edit, so the
  correction is in place. This log stays append-only.
- *Open, for Mike* (distortion modes are his to decide; nothing here decides them).
  The review of #2226 could not open the paper on its machine, so neither is checked.
  1. `crystallography/representation/order_parameter.py` cites Howard & Stokes 1998
     at line 134 for "a displacement ignores 1'" (a time-reversal point), and at line
     349 for the displacement enumeration. The review doubts the tilt paper makes
     either point. If it does not, the source is probably Stokes & Hatch (1988) or
     Campbell et al. (2006).
  2. `crystallography/magnetic/isotropy.py` line 2486 credits the paper with the
     R₄⁺ three only. The review judged that right, so it needs no change.
- *Measured by the review* (Windows 11, Python 3.12, the review bench's `[dev,jax]`
  venv, #2234 and #2226 merged in turn onto `main` `445bee7de` as `e9480424b`).
  `tests/test_distortion_candidates.py` passed, slow rows included. Fast suite: 19232
  passed, 369 skipped, 31 xfailed, 0 failed. Slow suite: 1034 passed and 1 failed, the
  known Windows-only `test_distortion_block_machinery.py::...covariance[16]`.
  `tests.reader_output` exited 0. This entry's PR ran only the docs checks.
- *Next.* C4b, the verdict, per the 2026-12-20 `### Inherited` record of Mike's
  ruling. The two citations above are Mike's to check when he next has the paper.

- **2026-12-20** — PR #2222 merged from outside, with four earlier PRs of Mike's that
  had no entry here (a ghostshift runner, close-only PR #2424). A fit on mode amplitudes
  can land with some atoms a whole lattice translation from the structure the amplitudes
  describe. The crystal and χ² are those of an ordinary landing. Since #2011 the reported
  totals are read off the fitted structure, and `DISTORTION_LATTICE_SHIFTED` (info) names
  each translated atom. Since #2222 that message explains its two terms the first time it
  uses them. `mode_amplitudes` now pairs atoms the way `displacive_statement` does and says
  how firm the pairing was (#1998). `DistortionTotal.driving` is now `primary` (#2058). A
  complex irrep is now checked against a printed AMPLIMODES table (#2008). C4b, the
  verdict, remains.
  - *Done.* #2222 (`fu/owed-2011`, Mike) merged as `e16325a43` on 2026-12-20, merged by
    Yue after one review. Its two commits are #2011's round-3 follow-ups. `716b4ed10`
    names `DISTORTION_LATTICE_SHIFTED` (§7) in `references/magnetic.md`'s mode-amplitude
    paragraph, in all three skill copies. `1d4faa3d3` glosses "child fractions" and
    "paired with another image of its species" once per message, and
    `test_the_message_glosses_its_two_terms_once` fails on the old code. The review
    corrected one premise of the description. The code shipped in 1.14.0, but a gloss
    still needs no release note under `CONTRIBUTING.md` § Release notes.
  - *Done, owed here before today.* #2011 merged as `a8193e957` (2026-12-14). It adds
    `fitted_reading` (`crystallography/representation/distortion.py`), which decomposes
    the fitted structure onto the modes at fit close. `a_tau`, `largest_displacement`,
    `esd` and `t2` come from that reading where it differs from the parameters, and
    `DISTORTION_LATTICE_SHIFTED` gives both sets of block norms with a `set_values`
    suggestion. On the LaMnO₃ reproducer the shifted landings read 9 to 49 Å blocks
    before it. After it, their reported totals match their unshifted partners to 1e-4 Å. #1998 merged as
    `1dc7d769b` (2026-12-13): one pairing routine `_pair` for both callers, a refusal
    where the child's own modes cannot reach the paired field, and
    `ModeDecomposition.pairing_margin` in Å. #2058 merged as `fd9a5f4d9` (2026-12-13)
    and closed #2020 on Yue's ruling there. Reading `.driving` raises with a "did you
    mean" hint, and a stored `driving` key opens as `primary`.
    `DistortionCandidate.driving` keeps its name. #2008 merged as `dde20c7f9`
    (2026-12-05). It reproduces the KNiCl₃ K3 decomposition printed by Perez-Mato et al.
    (2010)'s supplement, which pays the "Owed: a complex irrep (convention 6)" of the
    2026-12-04 entry. The #2020 note in `### Inherited` is marked answered. Status line
    extended. No task box moves. Not run here: docs only.
  - *Follow-ups from #2222's review.* `references/magnetic.md` is 34 596 B against its
    34 600 B budget in `tests/skill_caps.py`, so 4 B are left. Mike's open #2297 (the
    `anti_translation_ties` docs row) adds a row to that file. It now needs 511 B of
    cuts instead of 502 B, unless Mike's open #2063 (the split of the magnetic page)
    lands first.
  - *Next.* C4b, the verdict, per the 2026-12-20 `### Inherited` record of Mike's
    ruling. The missing tests WP-2374 found in #1998's, #2011's and #2058's lines stay in
    `### Inherited`.

- **2026-12-07** — PRs #2046 and #2024 merged from outside (a ghostshift runner,
  close-only PR #2065). Two changes reach a user of mode amplitudes. A double perovskite
  stated on its Fm-3m aristotype, or any centred parent whose child cell is smaller than
  the conventional one, is now stated instead of raising "this is a bug" (#2026). And
  amplitudes are now read against the stated parent cell by default, as AMPLIMODES and
  ISODISPLACE read them, with the Γ1 strain against that cell printed beside A_τ. On a
  strained child this moves A_τ by the strain, about 1 % on SrZrO₃. `reference="average"`
  keeps the old reading. C4b, the verdict, remains.
  *Done.* #2046 merged as `f7cc67329` (one commit, `8131dbaf8`, 2026-12-05). #2024 merged
  as `a05d5cad3`. Its commits after the 2026-12-04 entry: `c488d5f69` (2026-12-06, round
  2: the Theory equations for the reference metric and the Γ1 strain, the parameter-table
  page under its cap, the temperature series recorded in that entry), `cae7e40c2` (the
  page's twin under its cap on the merged tree) and `d4b370403` (round 1 item 2:
  `distortion_candidates` reads the parent cell as its table reads it). The #2026 note in
  `### Inherited` is marked answered. Status line extended. The session-start hook
  flagged this WP because the round commits of 2026-12-06 had no entry; this entry is that
  record. Not run here.
  *Next.* C4b, the verdict, on the 2026-10-31 entry's questions that remain. The #2021
  multi-start search and the #2020 naming question stay in `### Inherited`.

- **2026-12-05** — the block tests' machinery merged from outside as PR #1916 (merge
  commit `45e87c26a`) after two review rounds. `distortion_block_tests` now keeps each
  restart's pre-restart rows, both fits' statuses, the list of blocks it did not test and
  why, and a collinearity number with its three largest partners. By default it also
  retests a flat single block in a child reduced to the supported blocks (Kerman et al.
  2012 § 3.5's inclusion step; `reduced_retest=False` skips it). Every added number is a
  record. None of them gates a word, so C4b, the verdict, still remains.
  - *Ruled by Mike on PR #1916* (distortion-mode audit rows are his since Yue's
    2026-12-03 ruling): `DISTORTION_REDUCED_RETEST_P` = 0.05 at tier 3, and the
    `reduced_retests` action at tier 2. He also ruled that `SOLVE_TIE_DELTA_BIC`'s
    2026-10-19 approval covers its second use, picking the reduced child's members, since
    ΔBIC > 6 is the bar he ruled for C4b's "supported". That bar was question 2 of the
    2026-10-31 entry below, so question 2 is now answered.
  - *Gates* on the merged tree before the merge (`main` at `90519cbc2` with this PR and
    PR #1613, macOS arm64, Python 3.12, a `[dev]` venv): fast suite 16 847 passed, 480
    skipped, 31 xfailed, 0 failed; full `-m slow` 990 passed, 25 skipped, 18 xfailed,
    1 xpassed, 0 failed.
  - *Open, on Mike's side:* round 1's three reader-output questions (`status_full` and
    `max_shift_over_esd_full` repeated on every row, `untested` listing every strain path,
    the nested `untested` inside each retest); a raise inside a retest losing the completed
    rows; the collinearity equation in the Theory tab beside T², Λ and A_det; the shared
    `c1_seed2` fixture without an `xdist_group`; measured spreads for the two margins of
    about 2. The two audit rows cite "the bar Mike ruled" without a link to where.

- **2026-12-04** — the amplitude reference (branch
  `fix/distortion-parent-reference`). Three rulings, each Ruled by Mike on 2026-12-04:
  1. *The stated parent cell is the default Å reference.* `mode_amplitudes`,
     `displacive_statement`, `distortion_basis` and `reference_metric` default to
     `reference="parent"`, the parent's cell carried through (P, p) and read through
     `_tied_cell` (ties within `SYMMETRY_LENGTH_RTOL`, refused beyond). The reference is
     fixed for the record's life (`reference_cell`). `"average"` stays the explicit choice
     for a parent with no measured cell. `Phase.parent_cell` is unchanged: it is the
     parent-symmetric part of the child's cell, refined, and it is not the reference. The
     Γ1 strain between the two is reported per parent axis with its esd, computed from
     `reference_cell` and `parent_cell.cell`; no stored field is added.
     `_from_candidate` accepts `"parent"`.
  2. *With a fixed reference, A_τ = ‖A‖ of the refined amplitudes.* Nothing is
     re-decomposed at fit close, and the strain is printed beside A_τ
     (`DistortionTotal.reference_strain`, `reference_strain_esd`).
  3. *The derived child cell starts from the parent-symmetric part of the stated child's
     cell*, which is the stated parent cell where the child is built at the parent's
     metric. The amplitude reference is a separate fixed cell (ruling 1).
  - *Conventions*: each numbered convention in `representation/distortion.py`'s
    docstring now ends with the test that fails if it flips. Owed: a complex irrep
    (convention 6) against a published table.
  - *Measured*: under `"parent"` the 300 K LaMnO₃ and the SrZrO₃ structures of
    Perez-Mato et al. (2010)'s supplementary tables reproduce all five printed A_τ at the
    last digit; under `"average"` they miss by up to 0.0014 and 0.0130 Å. Table 13's
    M2+ on the 50 K fixture is 0.3365 against 0.36 at the stated 3.9475 Å parent (gap
    0.0235, bar 0.03). The temperature series ran (2026-12-04): a public Mn₂NiReO₆ WISH series
    (90–150 K, 8 steps; Solana-Madruga et al. 2020, <https://doi.org/10.1039/d0cc04756b>; data
    <https://doi.org/10.7488/ds/2926>, CC BY 4.0). Amplitudes under a fixed parent, stated at the
    150 K scan's own cell, and under each step's own Γ-average differ by at most 0.014 esd. The
    strain against that parent is at most 0.09 %, so the check had little power. The fit route
    (`displacive_statement`) refused this Fm-3m parent (#2026); those amplitudes come from
    `mode_amplitudes` with the fit's covariance.
  - *Next*: C4b.

- **2026-12-03** — C3b merged from outside as PR #1533 (merge commit `2545fdfd2`)
  after seven review rounds. A child can now be stated straight from one of
  `distortion_candidates`' entries. Every displacive statement now states its cell through
  its parent's (`Phase.parent_cell`), and its Γ strains start held.
  This closes chunk 3. C4b, the verdict half of chunk 4, is what remains; its 2026-10-31
  note says what it waits on. No task in the checklist names the candidate route, so none
  is ticked.
  - *Gates* run by the merging shift (a `[dev]` venv, macOS arm64, Python 3.12). Fast
    suite: 16 656 passed, 480 skipped, 31 xfailed, 0 failed. Full suite: 17 633 passed,
    491 skipped, 49 xfailed, 1 xpassed, 0 failed.
  - *Open for Mike*, from round 7. None held the merge.
    1. In `docs/contracts/schema.md` the merge put #1533's two `Also in 0.63` notes
       before `main`'s. The house order puts `main`'s first. Nothing reads the order, so
       the fix can ride with his next PR that touches the file.
    2. When no reset row has a carrier, `CHILD_VARY_RESET`'s suggestion repeats the
       message's "fixed by the child's group" clause and gives no step to take. That
       branch should return `suggestion=None`.
    3. Round 1's follow-up 4, a public inverse of `metric.child_metric`, stays his, as
       scheduled.
  - *Unblocked*: the 2026-11-28 item under `### Inherited` (the mirror-well Δχ², #1829)
    waited on #1533 merging. Its shape, placement and threshold are Mike's.
  - *Next*: items 1 and 2 with Mike's next PR here; then C4b.

- **2026-11-24** — repair, by a ghostshift runner, PR #1817. The session-start hook
  flagged this WP because a `WP-1419:` commit of 2026-11-21 was newer than the last entry
  (2026-11-19). Two entries below are reconstructed from `git log`: the 2026-11-21 one,
  and the 2026-11-17 one for PR #1532, which landed with no entry and which the hook could
  not see, since its date was older than the 2026-11-19 entry. No task and no Status line
  changed. Mike's PR #1533 (C3b, the candidate route) is open and in flight, so it is not
  recorded here. *Next*: #1533's review under `/pr-review`. Since the 2026-11-21 ruling,
  a question on this WP goes to Mike on #1075, including #1532's open choice on the
  null-strain bound.

- **2026-11-21** (reconstructed post hoc) — PR #1767 (Yue's session), one commit
  `acfae54d`, merged the same day. It is docs only and touches `docs/milestones/magnetic.md`
  alone, adding § Who decides. That section records two ownership rulings. The magnetic
  path has been Mike's since 2026-11-04 (#1075). Yue's words on 2026-11-21 give him this
  WP's distortion-mode work too: "let mike own the distortion modes work". That covers
  `distortion_candidates`, `Phase.parent_cell`, `RefinementResult.distortion_totals` and
  what follows from them. The section marks the terms as Claude's reading, for Yue to
  correct. On that reading Mike holds the work and its design decisions, and Yue keeps
  releases, stored formats, deletions and anything that reaches a fit with no distortion
  model. No task in this file is ticked by it.

- **2026-11-19** — Ruled by Yue 2026-11-19, in chat, answering a shift's
  brief on PR #1533 (C3b): approved. From release 1.13, under schema 0.62, a
  phase saved under 0.61 fails to open when its `distortion_modes` and its
  `parent_cell` name different parents or different (P, p) transforms. The
  refusal says how to restate the phase. Nothing else in this WP changes.
  Next: #1533's review and merge under `/pr-review`.

- **2026-11-17** (reconstructed post hoc) — C2's follow-ups from the #1108 review were
  merged from outside as PR #1532 (merge `2069fe91`). Its six `WP-1419:` commits are dated
  2026-11-11, one of them a release note for the writers' refusal. They answer the 2026-11-10 entry's "Owed to this WP" list as follows.
  - Built: `gui/symmetry.py`'s `held_causes` names the derivation for a parent-cell
    child's cell. It no longer skips the whole phase for an unnamed child, so that phase's
    atoms get their causes too.
  - Built: a stage naming both `phases.<i>.cell.*` and `phases.<i>.parent_cell.cell.*`
    stays silent, as the `biso`/`adp.*` pair does.
  - Built: the TOPAS, GSAS and FullProf writers refuse `Phase.parent_cell` by name.
    `crystallography.symmetry.refuse_parent_cell` sits beside `refuse_distortion_modes` at
    all five sites.
  - Built: `STAGE_PATH_NOT_FREE`'s three coverage lists name the cell arm.
  - Built: `_parent_strain_held_diagnostics` moves out of `DIAGNOSTIC_SCOPES`' "deliberately
    not computed" heading.
  - Built: a joint-fit `PARENT_STRAIN_HELD` test, shown to fail.
  - Measured, not changed: the null-strain bound of 1e-4. On the test's noise draw, 20
    independent starts all land at |s| = 1.81557e-5, with a spread of 3.0e-10. That value
    is the draw's own least-squares minimum. Twelve other draws reach at most 3.33e-5. The
    numbers are in the test's docstring. The PR left one choice to the maintainer: keep the
    bound, or widen it toward 3.3e-5. No answer is recorded in this file.
  - Left: the joint fit's cell-glob report goes to WP-2028, whose `### Inherited` already
    owns wiring `_site_glob_diagnostics` into `multi.py`.
  - Dropped: the `Refinement.edit()` drift item and WP-2010's referent line. The PR found
    both already recorded in the 2026-11-10 entry.

  No task here is ticked. The PR's own gate ran on Mac arm64 (Python 3.12, `[dev,jax]`):
  fast suite 14 721 passed, 248 skipped, 32 xfailed, 0 failed; ruff, `sphinx -W`, Vale and
  `audit_delta` clean (1 changed, evidence text only). The commits do not record the
  merge's own gate.

- **2026-11-10** (`/pr-review`) — C2 merged from outside as PR #1108, landed through #1528 (`8764de9e`) after seven review rounds. `main` had moved 218 commits past the PR's last sync, and its fork branch could not be pushed from the session, so #1528 carried #1108's 45 commits unchanged plus three on top, and GitHub marks #1108 merged. A child phase now states its cell as `Phase.parent_cell`: the parent's group, the (P, p) transform, the parent's cell and one amplitude per Γ strain the child's group allows. The child's metric is G′ = Pᵀ(G + 2LEL)P, built by a second `DerivedBlock` kind (`params/parent_cell.py`), and the child's six cell entries are locked outputs. `phases.*.cell.*` frees the parent's edges and never a strain, and `PARENT_STRAIN_HELD` (tier 3, approved 2026-10-27) reports the held strain on every such stage. `magnetic_supercell` builds the 5 of 36 displacive LaMnO₃ Pnma children, and P4/mmm 63.466, that it refused before. Schema `Also in 0.61`. This ticks the metric-subspace task in the derived-cell form (2026-10-11's chunk 2, replacing #293's `MetricConstraints`). The span test covers 242 children and 11 settings, and the 95 children that build both ways predict bit-identically.
  - **The three commits on top.** `4de9bd62` merges main. Main's WP-2087 had already split the parameter map, so #1108's own `parameters-tof` page was dropped and its strain row kept in the Cell group. Both `STAGE_PATH_*` suggestion counts are now 3. `9694589b` puts `phases.*.parent_cell.strain.*` in `test_help.NOT_OPT_IN`, for WP-2087's opt-in test, which landed after the PR's last sync. `da3a2d30` trims `theory/estimation` back under the 50 000-character cap: the PR's `{cite}` in `peak-positions` renumbers Sphinx's global citation ids. That gotcha is general: a citation added early in the Theory tab can push any page sitting near the cap over it.
  - **Not done, by design.** 3b (the derived cell on the candidate route, and a seed rule that covers strains). Whether `phases.*.cell.*` should free a strain once that seed rule exists is decided in 3b. Theory text beyond G′ is chunk 4's.
  - **Owed to this WP, from the review.** Round 2 item 3: `Refinement.edit()` and a hand-edited `.rex` cannot move the parent's cell alone, because the drift check refuses an edit it cannot attribute to one side. Round 6: a stage naming both `phases.0.cell.*` and `phases.0.parent_cell.cell.*` still warns `STAGE_PATH_NOT_FREE`. The joint-fit arm of the cell-glob report comes with WP-2028. Foreign writers drop `parent_cell` silently, and should refuse it as `refuse_distortion_modes` does. Round 7: `STAGE_PATH_NOT_FREE`'s three coverage lists (`help.py`, `reference/parameter-table.md`, the skill's `references/surprises.md`) omit the cell arm. `_parent_strain_held_diagnostics` sits under `DIAGNOSTIC_SCOPES`' "deliberately not computed" heading in `multi.py`. No test runs `PARENT_STRAIN_HELD` on a joint fit. Round 1's non-blocking notes: no measured strain stands behind a refined one yet, so WP-2010's referent line applies (not yet validated). `gui/symmetry.py`'s `held_causes` names the child group's ties, not the derivation. The null-strain bound of 1e-4 is only 5.6× above a value a solver change already moved.
  - **What ran.** CI's fast matrix was green on `da3a2d30`. On the merged tree (Linux x86-64, Python 3.12, `[dev,jax]`):
    - ruff: clean.
    - `-m slow` over `test_parent_cell`, `test_magnetic_supercell` and `test_cross_backend`: 14 passed, 5 skipped, 2 xfailed.
    - `test_manual`, `test_manual_api` and `test_gui_manual`: 92 passed.
    - `sphinx -W`: clean.
    - `audit_delta`: 6 added, 0 at `unaudited`.
    - `reader_output`: unchanged.
    - GUI vitest: 717 passed. `svelte-check`: 0 errors.

    The local fast suite at `-n auto` lost workers to the container's memory cgroup, so CI's matrix is the fast-tier evidence. Round 7's whole `-m slow` run on `d408a6ec` merged with main `26322798` gave 946 passed, 1 failed (#1424, which fails on main too).

- **2026-11-01 (2nd session)** (`/pr-review`) — chunk 4, first half, merged from outside as PR #1238 (`4a93e858`). `RefinementResult.distortion_totals` holds one `DistortionTotal` per irrep block of a phase on mode amplitudes. Each carries A_τ with its esd and label, T², `driving`, the sign convention and the largest displacement. It is `None` on a joint fit. The per-block tests verb refuses a `detectability_probe` unless it is finite and positive. Three audit rows came with it, all tier 1 and held by the generality judge: `EVEN_EXPONENT`, `LINEAR_EXPONENT` and the `DistortionBlockTests.restarts` action. The branch was synced with main once before merge (the schema-history note, `c3f78eba`). No task is ticked by it. Open, owed to this file: PR #1108 (C2, a child's cell through its parent's) has round 2 resolved and waits on a rebase. Its `TECHNIQUE_FIELDS["rx.Phase"]` entry collides with #1238's. #1108's item 3 is a follow-up for this WP and is owed here when #1108 merges. What ran: the PR was replayed in a stack with the other round's merges onto `main` `276fe91d` and run at `635d25e3` (Mac arm64, Python 3.12, `[dev,jax]`). Full suite 14 161 passed, 235 skipped, 50 xfailed, 0 failed. The manual `-W` build was green. `main` now equals that tree.

- **2026-11-01** (`/pr-review`) — the centred-parent failure merged from outside as PR #1275 (`c1bc1975`), closing #1247. It is the defect that WP-1919's 2026-10-31 entry reported: `distortion_candidates` raised "a candidate operation does not map the parent's atoms onto themselves" for every centred parent. Now it states the children. The parent atoms' images are deduplicated by type and position, and two parent atoms that share a position are both kept. No task in the list is ticked by it. Follow-up, not blocking: only rocksalt at Γ asserts which children come back. Rocksalt at L, MoSi2, C2/m and R-3m assert counts and index only, and the L case bypasses the public call. What ran: the PR was replayed in a stack of nine with the other round's merges onto `main` `276fe91d` and run at `635d25e3` (Mac arm64, Python 3.12, `[dev,jax]`). Full suite 14 161 passed, 235 skipped, 50 xfailed, 0 failed. The manual `-W` build was green.

- **2026-10-30** (`/pr-review`) — C3a merged from outside as PR #1107 (`e016f187`) after three rounds. `displacive_statement(parent, child, (P, p))` states a child as its parent plus one absolute amplitude per symmetry-adapted mode, and `Phase.distortion_modes` carries the record. The parameter table derives each moved atom's coordinates from the amplitudes as base + Σ A·v, so no anchored DOF exists for those atoms. Amplitude columns take the whole-model finite-difference column (`_peak_chain_column`), with a cross-backend row. Round 3 found the ±seed test asserting what it is for, |A₊ + A₋| ≤ 1e-3 esd, with 8.0e-7 esd measured on both platforms in its docstring, and the missing journals and three uncited functions now cite Perez-Mato, Orobengoa & Aroyo (2010). 0.60 stays as the schema number. A sync commit `2da66e61` (keep both 0.60 notes beside #1123's, in `schemas/common.py` and `docs/releases/1.11.0.md`) was pushed to the contributor's branch before the merge, and main after it is content-identical to the gated tree `307eff83`. Not done, by design: the derived cell and the candidate route, which are 3b and wait on C2's chunk. Follow-up raised in round 1 and owed by the contributor: `optimize.statistics.data_support` counts structural parameters with the glob `phases.*.atoms.*` (`STRUCTURAL_PARAMETER_GLOB`), so a phase refined on mode amplitudes counts only its Biso. Ticked: `Phase.distortion_modes` and `displacive_statement`. Gate (a stack of eleven PRs on main `b40bc994`, tree `307eff83`; macOS arm64, `[dev,jax]`, Python 3.12): 13 217 passed, 216 skipped, 48 xfailed, 0 failed, with ruff, the `-W` manual build and the GUI ladder green.

- **2026-10-29** (`/pr-review`) — #996's follow-ups merged from outside as PR #1135 (`f2ca3bc9`): `distortion_candidates` returns a candidate whose child it refuses, with `refusal` (a `DistortionRefusal`) and `child`, `transform` and `basis` `None`, where 1.10.0 raised `ValueError` for the whole call. A draw keeping fewer operations than the isotropy group reads `DISTORTION_CHILD_SMALLER`, and the code is chosen from every draw. This changes what a released call does, so its note is under 1.11.0 § Changed. C2's derived cell (#1108) and C3a's amplitude block (#1107) are still open PRs with review items.

- **2026-10-22** — PR #996 (outside contributor, chunk C2 of #286's proposal)
  merged as `d01ae735`. `magnetic.isotropy.distortion_candidates(parent, k,
  sites=None)` lists each displacive candidate of `candidates(kind="displacive")`
  once per (irrep, direction) across the parent's sites, each with its child
  `Phase` in a spglib-standard setting, (P, p) in #950's convention, and #950's
  `distortion_basis` of that child (`driving` is the built-from irrep, `rest`
  the secondaries). `ModeBasis` gains `parent_atoms`; `distortion.py` memoises
  the small irreps and site representations. It does not tick a task here: it
  is what `displacive_statement` (task 2, chunk 3) takes. Multi-k children
  (Pnma) are out: `candidates` intersects no isotropy groups across k. The
  child's setting is spglib's; the PR body flags that a caller wanting Pbnm or
  ISODISTORT's setting re-sets it from (P, p), and leaves to the maintainer
  whether the setting should be the caller's to name. Gotchas the review
  found. The setting is reached by a symmetrised random probe read by spglib
  and checked back operation by operation. One draw keeps an accidental
  operation now and then (at R on O, seeds 142, 146, 190, 194 of 0-199; at M,
  seed 41 of 0-79), which raised a false `DISTORTION_CHILD_LARGER`. So the
  probe takes up to `_PROBE_DRAWS = 3` independent draws, the first being the
  old single draw bit for bit. `_PROBE_SYMPREC`/`_PROBE_RMS` (tier 1),
  `_PROBE_SEED` (`invariant`) and `_PROBE_DRAWS` (tier 1) carry tests. Left
  for the contributor's follow-up PR: `DISTORTION_CHILD_LARGER` fires on `!=`,
  so fewer operations read as more; one refusal aborts every other candidate
  of the call; when every draw fails only the last draw's refusal is
  reported; neither refusal has an audit row (raise prefixes, not codes);
  `_refuse_shared_sites` runs again per child. Gated on `main` `4ca36160`
  with the PR merged (`f639ecbf`, content-identical to `main` after the
  merge). The fast suite gave 11121 passed, 133 skipped, 2 xfailed, and the
  whole `-m slow` suite gave 322 passed, 14 skipped, 1 xfailed (Linux x86-64,
  `[dev,jax]`, Python 3.12, `-n 3`). *Next:* task 2, on these candidates.
- **2026-10-21** — PR #1022 (outside contributor) merged as `ad72b3d5`. It
  fixes the defect § Inherited carries from issue #1002, which it closed.
  `IrrepModes.primary` now holds only when a component's isotropy group has
  the child's space-group number *and* its in-cell operation count. The
  child's own number and count come from spglib on the sum of every
  component's probe, which is a generic field invariant under H. On the
  I4/mmm child of the cubic perovskite, S4 (Fm-3m) now reads `False` and S6
  (I4/mmm) `True`, and the new test fails on the old code. `mode_amplitudes`
  copies the flag, so `ModeAmplitude.primary` changes the same way, and the
  1.10.0 release note says so. It costs one extra spglib call per
  `distortion_basis`. It does not tick a task here. What it does not do: it
  compares the number and the count, never the operations themselves, so a
  group of the child's type in another orientation would still read `True`
  (read off the code, not measured). Gated in a stack with #1072
  and #1030 on `main` `355a57dd` (tree `1f5d2647`, content-identical to `main`
  after the three merges). The fast suite gave 11042 passed, 120 skipped,
  3 xfailed; a five-PR superset of it gave 324 passed, 12 skipped, 1 xfailed
  on the whole `-m slow` suite (macOS arm64, `[dev,jax]`, Python 3.12.10).
- **2026-10-15** — PR #950 (outside contributor, chunk C1 of #286's proposal)
  merged as `e517bb64`. A child structure can now be read as a displaced parent.
  `crystallography.representation.distortion` builds the symmetry-adapted mode
  basis in Å in the reference metric, with the translations removed, and
  `mode_amplitudes` gives each irrep's amplitude, the unit decided on #286 on
  2026-10-11. The module is not exported from `rx` yet. It does not tick a task
  here: it is the engine `Phase.distortion_modes` (task 2) will stand on.
  Round 1 found five defects, all fixed with tests: a k whose 2k is not
  reciprocal crashed the count, two atoms on one site crashed it, an
  unidentified probe read as "secondary", D did not pair with H, and the module
  fixture was unpinned. Round 2 found the first fix halving a star's arms
  wherever an operation takes k to −k, which includes every centrosymmetric
  parent: `P -1` 3×1×1 gave 1 arm of 2, and `P 3` 3×3×1 split one star into
  two components. The mode count stayed right, so nothing raised. Round 3 made
  the skip per star, and every probe row now matches. When the module is
  exported, `tests/api_surface.PROVISIONAL_MODULES` needs its key. Gated on
  `main` `7650e3a4` with the PR merged (`1f40197b`). The fast suite gave 10672
  passed, 120 skipped, 2 xfailed, and the whole `-m slow` suite gave 317
  passed, 12 skipped (macOS arm64, `[dev,jax]`, Python 3.12.10). *Next:* task
  2, on this basis.
### 2026-10-13 — C0b landed from outside: PR #889

The move #418 decided is now whole. The kind-neutral half of the isotropy
machinery (the order-parameter space of one irrep and its isotropy directions)
lives in `crystallography/representation/order_parameter.py`, beside `irreps`
and `modes`. A displacive caller can reach it without importing anything
magnetic. What builds magnetic space groups stays in `magnetic/isotropy.py`.
The entry point (`Phase.distortion_modes`, `displacive_statement`) is still
open, and no Task is ticked: the move is a sequencing step, not one of them.

*Done.* PR #889 (@mustachefeeling, head `ac81cadf`) merged as `411040d8`,
right after #932 (`4b173550`). The moved code is byte-identical apart from docstring cross-references and one
renumbered convention, and `order_parameter.py` imports nothing from
`magnetic/`. The PR's one question was answered in its 2026-10-11 review:
`displacive_statement` may call `magnetic.isotropy.candidates` until a
displacive caller needs something the magnetic group cannot give.

*Checked here: the release note the 2026-10-11 Inherited entry asks for is not
owed.* That entry assumed the move breaks code importing the old path. It does
not: `magnetic/isotropy.py` imports all seven public names back because it uses
them (`order_parameter_space`, `isotropy_directions`, `OrderParameterSpace`,
`OrderParameterDirection`, `GreyElement`, `ORDER_PARAMETER_KINDS`,
`ISOTROPY_ATOL`). Only private helpers leave that namespace, and no manual
page, skill row or example imports through it. The old paths survive because
`candidates` uses those names, not because anything re-exports them. A later
change that stops using one there breaks its old path silently, and that change
owes the note. The 2026-10-11 and 2026-10-08 Inherited entries about C0b are
answered and can be pruned on arrival.

*Gate,* run in pieces because `main` moved four times under it (Linux x86_64,
Python 3.12, `[dev,jax]` venv, 4 cores):
- **With #932 and #911 on `main` `908c4814`.** Fast selection 9575 passed,
  125 skipped, 1 xfailed. The slow acceptance files, `test_sequential` and
  `test_cross_backend` gave 148 passed, 7 skipped and 1 failed:
  `test_acceptance_lab6_cbn.py::test_the_correlation_diagnostic_separates_the_two`,
  red on `main` alone and in its nightly.
- **The same stack on `2f536106`, every other test with the slow ones.** 9511
  passed, 68 skipped, 1 xfailed, and 5 failed. The five are `test_docs_consistency`
  rows from `main`'s duplicate WP-1957, which #957 fixed.
- **With #932 alone on `0679be45`, the targeted set.** Ruff and the `-W`
  Sphinx build are clean. The magnetic isotropy, irreps, modes, supercell,
  amplitude-count, solve and satellite files, plus everything #929 and #957
  touched, gave 1193 passed and 0 failed, slow included.
- **The final tree.** `main` after both merges equals that tree plus #958's
  one WP-file line, and `test_docs_consistency` passed there (25).

The maintainer ruled the merge for this run: WP-1419's 🔄 was not a live
session's claim, and only main's own known failures were allowed to fail.

*Next:* decision 2 (the amplitude unit), then `Phase.distortion_modes` and
`displacive_statement`, under `representation/`.

- **2026-10-08** — the first step of #418's decision landed from outside. PR #842
  (head `823f39d8`) merged as `5981c23b`.
  *Done.* `crystallography/magnetic/irreps.py` and `modes.py` moved to
  `crystallography/representation/` by `git mv`, byte-identical. There are no
  shims, as decided on 2026-09-23, so the old module paths raise
  `ModuleNotFoundError`. Every import and dotted reference in `src/`, `tests/`,
  the manual's `{source}` links, `ATTRIBUTION.md` and the `pyproject.toml`
  comment moved with them. The new package's `__init__.py` is a docstring only.
  The contributor asked whether `representation` is the right name, and the
  maintainer kept it. C0b and WP-1919's subgroup generator land beside these
  files under it.
  *Not done.* The kind-neutral half of `magnetic/isotropy.py` is C0b, a second
  PR held until #565's part 4 stops editing that file. Here `isotropy.py` changes
  only in its import block. No Task is ticked, because the move is a sequencing
  step and not one of them. WP-1452's spglib-to-moyo work rebases over it.
  *Checked here.* On the merged tree no `magnetic.irreps`, `magnetic.modes`,
  `magnetic/irreps` or `magnetic/modes` survives outside dated notes in this WP
  and in 1418. `tests/api_surface.py`'s `PROVISIONAL_MODULES` keys
  `rietx.strategy.magnetic`, so no name changed tier.
  *Gate:* merged onto `main` `3b9aad52` as `aa8687f1`, macOS arm64,
  `[dev,jax]`: fast 8944 passed, 109 skipped, 1 xfailed, 1 failed (the
  `test_indexing_reduce` reduction-map row, failing on `main` alone); `-m slow`
  290 passed, 14 skipped, two of them WP-1449's budget-stopped indexing rows.
  `main` after the merge equals that tree.

### 2026-10-06 — the maintainer reports an ISODISTORT equivalent in progress

The maintainer reports that a collaborator is building an ISODISTORT
equivalent, which is this WP's ground. Ask the maintainer before starting
here, so the work is not done twice. The WP-1418 decision on #724 points
here too. Its end state for a supercell child's cell refines the parent's
cell parameters and derives the child's, with strain modes freed only where
the data show one, and this WP's mode vectors are where it gets built.
*Recovered 2026-10-10: committed after PR #796 merged, so it reached main
only now.*

### 2026-09-18 — the four rulings, and the fence that was built through (reconstructed post hoc)

Reconstructed from `dd86b9d6` and `34776095`. The session that made them left
no entry, so what follows is what the two diffs show and nothing more.

The magnetic milestone opened over this WP and six others, and the four
decisions the contributor asked for before cutting per-WP pull requests were
taken. The one that reaches beyond the chain is about neutron time-of-flight.
The contributor's integration branch carries a working TOF implementation, and
this project fences TOF at v2+ behind issue #193. The fence held, so the TOF
half splits back out before any pull request is cut. Whether it should go on
holding is now a live question. It has been built through, and the ask returned
is that the TOF branch be pushed on its own so the decision can be taken on the
code.

**Done.** This WP and 1418 both moved from `unscheduled` to `Milestone: v1.6`,
and ROADMAP's v1.6 section carries their rows. The four rulings went into
§ Inherited here. 1418 got its own note under protocol step 5, carrying the
milestone's order and two housekeeping clauses: the `SCHEMA_VERSION` ladder is
read off `schemas/common.py` when the first PR is cut, and every magnetic skill
row goes in `references/magnetic.md`. ROADMAP's v2+ fence line was rewritten to
say TOF has been built through.

Nine minutes separate the two commits and they disagree. The first ruling as
first written read as a refusal, and `34776095` replaced it. The split stands
because two halves cannot ride into review in one chain and only the magnetic
half has a milestone. #193 then becomes the next fence decision to take. Read
the second version, and ROADMAP's § v2+ line with it.

**Measured**, on `main` at `84eddb17` against the fork's integration branch at
`b130bfd4`. The fork's own numbers were not reproduced here.

- `references/api.md` is 36 280 B, up 191 B since `b130bfd4`. The chain adds
  3 374 B, landing near 39 650 B against an `API_INDEX_MAX_BYTES` of 39 000.
  That is 654 B over. The cap sits under a 40 kB physical wall, because Bash
  truncates a larger file to a 2 kB preview, so raising it buys a few hundred
  bytes. § In is 8 840 B and § Out 2 379 B, together 31 % of the file. Moving
  both into `references/api-io.md` leaves `api.md` near 25 kB.
- `src/rietx/io/CLAUDE.md` is 484 lines against a 485 cap, so any io rule now
  needs a bump. 1328's magCIF reader is in this milestone and needs one.
- Skill headroom, recorded in 1418's note: `diagnostics.md` 29 942 B of 36 000,
  and `SKILL.md` 32 864 B of 33 000. The body has 136 B left. That is the
  arithmetic behind sending every magnetic row to a reference file.

**Gotchas.**

- `dd86b9d6`'s subject is `WP-1418, WP-1419:`, and `session_start.py` anchors
  on `^WP-(\d{4}):`. A comma after the first number matches nothing, so the
  scan attributes that commit to neither WP. This WP was flagged only by the
  later single-prefix commit, and 1418's half of the same work stayed invisible
  to the scan. Three commits in the whole history carry a dual prefix.
- Both commits are docs-only, so the scan's *order* rule could not fire on
  them. The *date* rule caught the miss. That is the case it exists for.

**Next.** Nothing here starts this WP, and it is third in the milestone's
order: 1418's M-6 and M-7 go first, then 1327's verb. The session that does
pick it up prunes § Inherited into Context and Tasks. That mailbox now holds
two rounds, the 2026-09-16 review's five findings and these rulings. The
`references/api.md` split is not this WP's to carry. It lands as a maintainer
commit that the contributor's pull requests rebase onto, and it touches the
generator's `SECTIONS` table and `test_skill.py`'s single-file assumption for
`API_INDEX`.

- **2026-09-16** — a `/pr-review` round answered #286's three
  decide-with-the-maintainer items and #293's three questions, and posted both
  to their threads. The decisions are in § Inherited above, along with five
  findings measured on `main` that change how this WP is built: the amplitude
  block's Jacobian is identically zero at A = 0, a single amplitude's sign is a
  domain label, an amplitude must be absolute rather than a coordinate-DOF
  offset, the reportable quantity is AMPLIMODES' per-irrep A_τ, and the 65 K
  table's S3(a,b) row is superseded by the reporter's own retraction. The
  re-basing defect underneath the third one is WP-1432. Next: the session that
  picks this WP up prunes § Inherited into Context and Tasks, which is where
  the seed rule and the A_τ gate become checklist items.
- **2026-09-15** — created, from the 2026-09-15 issue triage (issues #286,
  #293). Checked against the tree: none of the named symbols
  (`propagation_vector`, `magnetic_supercell`, `distortion_modes`,
  `MetricConstraints`) exist on `main`; `cell_constraints` is the one
  authority as stated. Grouped because #293 is #286's cell one object over,
  and both consume 1418's engine.
