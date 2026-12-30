# WP-1418 — the magnetic structure is determined, not only stated

Milestone: magnetic · Status: 🔄 2026-12-24 — M-6 and M-7 landed (PR #389), the #439 row (PR #449), M-7's frame fix (PR #536), #455's Gram path (PR #535) and basis fix (PR #532), #563's sign text (PR #564), M-9's verb `solve_magnetic` with its Part 1 section and skill rows (PR #592), #565's certificates part 1 (PR #582), #679's displacive group (PR #680), #607's operator-list check (PR #785), #608's domain count (PR #786), #565's certificates part 2 (PR #772), #724's `tie_to_parent` opt-in (PR #746), #565's certificates part 3 (PR #809), #820's first test made machine-independent (PR #829), #565's certificates part 4 (PR #853) and its follow-ups (PR #1228), #820's option (a) (PR #953), #565's certificates part 5 (PR #936), #458's recipe as a guide (PR #1074), the LaMnO₃ acceptance on real data (PR #1086), the `magnetic_structural` preset with `PLAN_FREES_NO_MOMENT` (PR #1204, `502316ac`, #1082), #1197's right-handed magnetic cell (PR #1296), M-8's K1a (PR #1549), its review follow-ups (PR #1703), its in-stratum budget cut (PR #1732), #835's analytic chance level `kgrid_bound` (PR #1734) with its in-stratum cut test (PR #1918) #1424's record of every distinct minimum (PR #1726), #2510 and #1851 (PR #2543), #724's hold on the fallback route (PR #2327), M-8's K1b `search_kvector` (PR #1912, merged through #2598), #1692's moment per position (PR #1725; #1692 stays open for the two follow-ups Mike ruled there on 2026-12-23), and #2485 and #2467 (every phase kept, another pattern refused); M-8's K2 and K3, M-9's `help.py` entries, Part 2 and the M-9 PNGs remain
Depends on: PR #290's `crystallography.magnetic` (landed 2026-09-10);
1326 (the k candidates) for the k-search rung; 1327 (the moment, the hold)
for the determination verb. The irrep and isotropy rungs depend on nothing
unlanded.
Priority: P2 2026-09-23 — the open milestone's; M-6 and M-7 first by the set order, no forward-model contact

## Goal

A user with a neutron pattern whose nuclear model leaves intensity
unexplained gets, in order: the candidate propagation vectors, the candidate
magnetic space groups compatible with each, a trial refinement per candidate
under 1327's hold rules, and a ranked list grouped into the classes a powder
average cannot separate, each written out as a magCIF. The stored form stays
1327's operator list. The group theory is computed inside the package from
published algorithms, with spglib's database and spgrep as the oracles.

## Context

Issue #256 (2026-09-03), a design proposal for the rungs after 1326–1329,
with a 60-line check script; issue #257's amendments are folded into the
WPs they touch (1326, 1327, 1328) and not here.

**Why this is a candidate and not a fenced item.** 1327 § Non-goals reads
*"Determining a magnetic structure: representation analysis, k-SUBGROUPSMAG,
ISODISTORT's job. This WP refines a structure the user states."* #256 asks
for that to read as sequencing: the operator list 1327 refines is what the
determination rungs produce. Two facts moved since the fence was written.
`pyproject.toml` pins `spglib>=2.4`, and spglib carries the 1651 magnetic
space groups (UNI/BNS/OG numbers, operations with time reversals, and the
identification of a moment configuration's group; Shinohara, Togo & Tanaka
2023). And the first rung has **landed**: PR #290 (2026-09-10, from the
issue's author) added `crystallography.magnetic.operators`, with
`MagneticOperator`/`MagneticGroup`, `magnetic_group(spec)` and
`database_settings` over spglib's database, `identify()` from a bare
operator list, `MagneticGroup.transformed` via magCIF's
`transform_BNS_Pp_abc`, and `allowed_moment_basis`/`in_span` for the
per-site moment subspace. Its tests build all 1651 groups, round-trip
38 307 operations, identify 1648 of 1651 (three are a spglib database
defect), and assert twenty published moments lie in the *span* of the
derived subspace, never its dimension, with the Rᵀ control on three
hexagonal cases. That is root CLAUDE.md's rule for a symmetry action, kept.

So the maintainer has already accepted the layer. **The decision this WP
carries is whether 1327's non-goal becomes a sequencing statement.** The
triage's recommendation (2026-09-15) is yes, as a candidate the way 1325 is:
the shape is written, no milestone owns it, and it sits behind 1327 for the
verb while the irrep and isotropy rungs could land on their own with no
forward-model contact.

**What was measured.** With spglib 2.7.0 and spgrep 0.7.0 (BSD-3, numpy
only), for Pnma with Mn on 4b (0, 0, ½) at k = 0 the magnetic representation
decomposes into the four inversion-even one-dimensional irreps at
multiplicity 3 each and the four odd ones at 0, Σ n·dim = 12: Bertaut's
LaMnO₃ result, because a moment is axial and the 4b site symmetry contains
−1. A 4c orbit as control gives (1, 2, 2, 1, 1, 2, 2, 1). At k = (0, 0, ½)
the little group is all eight operations and returns two two-dimensional
irreps, each ×3. The group theory needed is about 60 lines over what the
tree depends on, plus tests.

**The rungs**, in the issue's letters (numbers are the maintainer's):

- **M-6 — little group, star, irreps, decomposition, projection.** Rᵀ on k;
  small irreps by induction with the factor system (the projective case at a
  zone-boundary k of a non-symmorphic group is why Kovalev tabulated them);
  CDML labels where k has one; Γ_perm ⊗ Γ_axial (and ⊗ Γ_V for displacements,
  which 1419 consumes) decomposed; basis vectors projected with every row of
  a multi-dimensional irrep and the lattice return-vector phase
  e^{−2πi k·a_g}, Gram–Schmidt reduced, real combinations where an irrep
  pairs with its conjugate. Shows it works: the Pnma check above on real
  data (LaMnO₃, `Magnetic-I`); agreement with spgrep up to a unitary
  intertwiner for all 230 groups at every special k; a published SARAh or
  BasIreps table reproduced; Σ n·dim = 3N.
- **M-7 — isotropy subgroups and the candidate models for (G, k).** Kernel
  and stabilisers of each irrep's order-parameter directions become 1327
  operator lists with irrep label and parent-cell transform; systematic
  absences per candidate (MAGNEXT) as a symmetry-only discriminator;
  **powder-equivalence classes**, candidates whose orbit-averaged |M⊥|²
  agree on every reflection (Shirane 1959 made mechanical). Shows it works:
  the published group of ≥ 10 MAGNDATA parents is in the list with its
  label; Pnma at Γ gives four maximal candidates; Shirane's cubic collinear
  degeneracy comes out as one class.
- **M-8 — the k-search beyond {0, ½}³.** 1326's arm takes a pluggable
  candidate generator (`generator=`, issue #257 A1, landed with 1326's close).
  M-8 adds a generator with every special point and line of the zone,
  labelled, then a general-k grid, with an incommensurate k admitted as a
  *position* hypothesis and reported as such.
- **M-9 — the determination verb.** k candidates → M-7 candidates → one
  trial refinement per class under 1327's hold → ranking by ΔBIC at equal
  parameter count (with 1417's caveat on N) and a magnetic-only R over the
  magnetic intensities, plus the null test → a report listing the class, the
  members a powder cannot separate, the irrep, direction and symbol, and a
  magCIF per candidate (1328). Abstains with the reason when classes tie
  (1043's rule; never a confident singleton). Shows it works: LaMnO₃ 50 K
  ranks A-type first of four; Cr₂WO₆ prints the k = 0 sentence and holds at
  150 K.

M-10, mode amplitudes as degrees of freedom, is
[1419](1419-a-child-structure-refined-on-its-mode-amplitudes.md).

**Questions the issue leaves, with the triage's answers.** Irreps from
scratch with spgrep as a dev-only oracle (recommended by the issue and here:
a published algorithm, no runtime dependency, and the strongest test
available; BSD-3 makes either admissible). A UNI/BNS/OG number as an
alternative input: M-5 already does this, and a symbol *string* is refused
by name because spglib exposes numbers only. The internal moment basis: M-5
ships the conversions (`moment_to_cartesian` and back), with a MAGNDATA
round trip as the test (#257 A6). The non-goal reading: this WP.

**What it touches.** New `crystallography/magnetic/{irreps,isotropy}.py` and
tests; manual Part 2 sections with `*Source:*` lines; `ATTRIBUTION.md` rows
for spgrep if it becomes more than a test oracle (PR #290 already added
spglib's). M-8 and M-9 reach `refine.py`'s report arm and `strategy/`, and
the skill's `references/magnetic.md` (the file #287's ruling assigns to the
whole track).

**Datasets.** `Magnetic-I` (LaMnO₃, BT-1, 50 K) and `Magnetic-II` (Cr₂WO₆,
HB-2A, 4 K/150 K) as 1326/1327 name them; `Magnetic-III` (Ba₆Co₆-type
cobaltite, D1B) and `Magnetic-IV` (Pr₀.₅Sr₀.₅MnO₃, 3T2) are the first public
k ≠ 0 commensurate candidates, k to confirm from the tutorial pages before
either is named; `Magnetic-V` (Mn₃O₄, POWGEN) is TOF and stays fenced.
MAGNDATA magCIF entries serve the round-trip and span tests with no pattern.

### Inherited

- **2026-12-30, from the issue triage (#2712, a wrong verdict): `solve_magnetic` can say "solved" when the
  best-ranked propagation vector was never fitted. For Mike.** Reproduced at `4240f87aa2` (Windows, `[dev]`) with the issue's script, on a
  simulated `I 4/m m m` cell with one Mn at 4 μ_B. The vectors are ranked by the leftover peaks each one matches.
  Where no magnetic class of the first can be stated as a model, the solve moves to the next and gives its verdict as
  if the first had lost. With (0 0 1) planted, one cell reads "solved" at (½ ½ 0) with a GoF of 8.12, and the other
  reads "nothing to solve". The (0 0 1) model reaches 0.99 on both. Only a sentence in `caveats` and an `n_refined` of 0
  in `k_trials` say so.
  *The decision, Mike's.* What does the verdict say when a better-ranked vector was passed over?
  1. Abstain, and name the vector that was not fitted. In his simulations one right answer of eleven becomes an
     abstention. None of the 117 verdicts in the repository's tests changes. (His counts, not re-run.)
  2. Keep the verdict and the caveat. A user who reads only the verdict takes the wrong vector.
  3. Wait for the route of #1690, which would state these classes. It removes these cases and leaves the rule for
     any other class that cannot be stated.
- **2026-12-24, from PR #2638's tests: on a joint fit, a mixed position's stationary-angle finding
  contradicts its own report row. For Mike.** `MOMENT_ANGLE_STATIONARY` can say "The data do not
  support the moment of phases.0.atoms.0.moment.dof0 (MOMENT_UNSUPPORTED), so its angles give no
  direction" where no `MOMENT_UNSUPPORTED` fired and the row says the position's support was not
  tested. `joint.py`'s call of `moment_angle_stationary_diagnostics` passes no `positions=`, so each
  atom's modulus is judged alone on its own esd. Measured on `main` at `ed1a60830` (win32, `[dev]`):
  the NiO `R -3 m:R` child with Ni and Co half and half, 1.0 and 2.0 μ_B along [1 1 1], two
  simulated neutron patterns (1.886 and 1.6 Å), Ni's angles free and Co's fixed. Ni's modulus reads
  0.56 ± 0.82 μ_B, and the position reads 1.505 μ_B against a truth of 1.5. The first form
  `refine._build_result` writes has the same gap. A single fit then replaces it with one that knows
  the positions, unless its interval refits are off or were cancelled (the cancelled case is read,
  not run). No number moves. Not fixed here.

- **2026-12-24, from the issue triage in PR #2595 (#2585, a bug): at k ≠ 0 `solve_magnetic` refines the cell
  and Biso the caller fixed.** Checked at `0b6208092` (Windows, `[dev]`) with the issue's script: after
  `set_vary(..., False)` on a = 3.901 Å, c = 10.2 Å and Biso 0.4 and 0.6, the solve at (½, ½, 0) returns
  3.89999, 10.19998, 0.376 and 0.596 with no diagnostic. At k = 0 all four stay. `carrier._restated`
  drops the setting when the child is built. *Yue's ruling of 2026-12-05 settles the direction*: a
  parameter a person fixed is never freed by the package. So the trials and the nuclear reference hold
  it, or the solve refuses. Which one, and what a child atom with several parent settings takes, is
  Mike's. PR #2327 ties and holds children the parent's group cannot state, whatever the caller
  set, so it does not close this. WP-2341 § Inherited has the same defect in the other rebuilding
  functions, and the combining rule.

- **2026-12-23, from the issue triage: #2542 (a proposal) is in PR #2546 (Mike's, open).** Each
  rival class would carry two numbers against the leading one: how far the calculated patterns
  differ in the channels left out of the fit, and in the channels fitted. No threshold and no
  change of rank. It is the magnetic half of #2488, whose general half is WP-2075's.

- **2026-12-22, from the issue triage (#2457, a wording defect and a design question): one stray
  peak sends the k step to the satellite ranking, and nothing says k = 0 went untested.**
  `_k_from_the_report` (`strategy/magnetic.py`) weighs `excess_on_nuclear_lines` only where
  `n_unexplained` is 0. *Checked at cd0d18090* by calling it with the reporter's counts, 5 residual
  peaks on nuclear lines and 1 unexplained. With one candidate matching, the reason is "1 unexplained
  peak(s); the top candidate (1/2 1/2 1/2) accounts for 1 of them". A sibling the issue does not
  name: with no candidate matching, the route is "no candidate k", and that reason is silent on the
  five as well. The reporter's pattern is held, so the abstention that followed was not re-run.
  There, k = (0, 0, 0) passed by hand solved.
  **Proposed, text only:** whenever `excess_on_nuclear_lines` > 0, both reasons add that so many
  residual peaks sit on nuclear lines, that this is a nuclear misfit or a k = 0 structure, and that
  k = 0 was not tested, with `k=(0, 0, 0)` as the call that tests it.
  **The question, Mike's** (magnetic path, #1075; the issue calls it "a design call for you", so it
  goes back to him on the issue): whether k = 0 also joins the tested k's in that case. WP-1326's
  reason against it stands, that such an excess alone cannot tell a nuclear misfit from a k = 0
  structure.
  *Text done 2026-12-25*, as Mike agreed on the issue (2026-12-22). He ruled that k = 0 does not
  join the tested k's yet: he is measuring how often a k = 0 solve offers a moment on a
  paramagnetic pattern, and brings the numbers to #2457.

- **2026-12-20, from the issue triage (#724): the default question has a
  ruling from Mike, and the 2026-10-08 entry's "Open" line is stale.** On #724
  (2026-11-23) Mike ruled, as his position with `main` left to the maintainer:
  tie child Biso per parent site by default for k ≠ 0 magnetic children, in
  four ordered steps. (1) #1081's group-required ties go into `ParameterTable`
  first, always on. (2) Check whether `magnetic_supercell(parent_cell=True)`
  makes the 2026-10-13 route gate moot. (3) A planted control (arms S, P, N;
  arm N amended the same evening to add 8×, 16× and 32× rungs and one failure
  definition) passes before the flip merges. (4) Then `tie_to_parent=True`
  becomes the default in the trial and the reference. Distortion-mode
  children get no automatic tie. The flip PR carries the skip of
  already-symmetry-tied targets, `where` and counts on
  `SOLVE_B_TIED_PER_PARENT_SITE`, an info row for the opt-out, the audit
  re-tier and every moved pin. Landed: the opt-in (`a82b16acb`, PR #746)
  and the fallback route's hold on cell and Biso (PR #2327). Remains: steps
  1-4. Mike asked for the atoms of the three-site Pnma fixture (k = (½, 0, ½),
  BNS 11.55) behind the 2026-10-05 comment; they are recorded nowhere in the
  tree. Checked at `286820c77`.

- **2026-12-19, from the issue triage (#2331, a proposal): isotropy candidates at a
  commensurate k whose 2k is outside the reciprocal lattice, one arm.** M-7's candidates.
  Reproduced at `46aab583f` (Windows, `[dev]`): `candidates("P -6 2 m", (0, 0, 0), (⅓, ⅓,
  0))` raises `ValueError` ("has 2k outside the reciprocal lattice, so a parent lattice
  translation enters the order parameter with a phase that is not ±1 …"), as it does for
  every denominator of 3 or more. The module docstring says the star, the small irreps and
  the k/−k basis vectors exist, and only the candidate's translation subgroup and what
  follows from it are missing. **Proposed:** add that subgroup (lattice translations with
  their phase e^{−2πik·t}), the child cell and the magnetic group, plus two pieces the
  reporter found building it: the operations sending k to −k act antilinearly on the complex
  order parameter (Perez-Mato et al. 2012, *J. Phys.: Condens. Matter* 24, 163201, eqs 16 and
  19), and those operations can force two small irreps to couple. One arm only (the k/−k
  pair); the printed table gives the star's arm count and says the full star is not covered,
  which WP-2069's enumeration in a stated cell (#1962) would cross-check. Not superspace, so
  this WP's non-goal does not fence it, and `magnetic_supercell`'s explicit route already
  takes a group and transform at any commensurate k. Acceptance: every candidate at k = 0 or
  2k in the lattice bit-identical; Tb₁₄Ag₅₁'s published P-6′ (BNS 174.135; Pomjakushin et al.
  2022, *Acta Cryst.* B78, 172) among the candidates at (⅓, ⅓, 0); a float k still refused by
  name; an approximant named as one, with its distance from a refined k in esds once K3a
  gives one. Whether and when to build it is Mike's (magnetic path, #1075).

- **2026-12-19, from the issue triage (#2341, a proposal): an irrep label is positional, so
  say so, and identify an irrep by its kernel at the stated arm.** M-6's labels and M-7's
  candidates. The labels `S1`, `S2`, … follow the package's own order
  (`representation/irreps.py`, `label=f"S{idx + 1}"`), which the module docstring says are
  not the standard labels; the label itself does not say so, and on *Pbam* at X the
  package's `S2` carries the subgroups Perez-Mato et al. (2015, *Annu. Rev. Mater. Res.*
  **45**, 217, Table 4) list under mX1. `satellites.cdml_label` returns `None` (#257's
  deferred hook). Reproduced at `46aab583f` (Windows, `[dev]`): `candidates("P m m m", (0, 0,
  0), (0, 0, 0))` gives `S2(a)`, `S4(a)` and `S6(a)`, all BNS 47.252 with `cell.transform`
  `a,b,c;0,0,0`, so neither the number nor that transform tells the three irreps apart. The
  reporter's kernel and character tables (*P*4/*mmm*, *P*6/*mmm*, *Pbam*, *Pnma*,
  *P*4₁22, *P*6₁22) were not re-run. **Proposed:** (1) keep the label strings and say on
  every surface that prints them that the order is the package's own; (2) identify an irrep
  by its single-arm kernel, given as a BNS number with the transform to that group's
  reference setting, equality decided on the operator set; (3) where two irreps share a
  kernel (*P*4₁22 and *P*6₁22 at k = (0, 0, ½)), name the sharers and separate them by
  their characters on the little group; (4) standard labels only once a label table is
  held. The reference setting in (2) waits on #2316 and #2322 (WP-1452's entry of this
  date) for 227 groups; equality does not. The field's name and place on
  `MagneticCandidate` are Mike's (magnetic names, #1075), as the issue says.

- **2026-12-19, from the issue triage (#2281's first part, a wording defect): the "nothing
  to solve" verdict states a fact about the specimen that the solve did not test.** M-9's
  verdict. At `46aab583f`, when no refined candidate has a supported moment,
  `strategy/magnetic.py` (near line 2224) ends the verdict "which is what an unmagnetised
  pattern looks like under a magnetic model". What was tested is that every candidate's
  moduli sit at their floor or within `MOMENT_SUPPORT_SIGMA` of their esd, on the cell and
  strain the build allowed. The reporter's pointer, labelled simulated and measured on #1983's
  head before it merged (not re-run on `main`): a BaFe₂As₂-type stripe order with a planted
  ±0.40 % orthorhombic strain, solved from a parent-cell build, returned this sentence on 3
  of 3 seeds while the true class had the lowest χ² by 2.7e4 to 5.0e4. **Proposed:** drop
  the clause and say that no moment was supported on the model as built, and, where the
  candidates carried no strain, that strain was not tested. Whether the default `"parent"`
  build can carry Γ strains at all is the issue's second part, in WP-1327's entry of this
  date (reproduced: none carried on `"parent"` for four candidates where `"magnetic"`
  carries 0, 1, 1 and 2). The wording is Mike's call (magnetic diagnostics, #1075), and it
  follows his answer there.

- **2026-12-19, from the issue triage (#2326, a design question): a co-sited position whose
  group the zero-moment refit cannot pin gets no interval over its undetermined angles.** A
  follow-up to #1692 and PR #1725 (open; `cosited_esd_excludes` is not on `main` at
  `46aab583f`, so this waits on that merge). On #1725's head the position's |Σ occ·m| esd
  leaves out every angle the stationary-angle test (`MOMENT_ANGLE_STATIONARY`) put at a
  symmetry-fixed direction, and names them. The reporter's numbers on #1725's mixed-site
  fixture (synthetic, Fe³⁺ 1.2 and Cr³⁺ 0.8 μ_B at half occupancy, CW neutron 2.4 Å; not
  re-run here): the position reads 0.9931 ± 0.0050 μ_B against a truth of 1.0; each angle's
  95 % profile is open over most of a turn; refitted, |M| stays within 0.9908-1.0039 μ_B;
  folding the four angle columns back into the covariance raises its equilibrated condition
  number from 32 to 2 049 and gives a 2.1 μ_B esd on the position, so that route gives no
  usable number. Where the zero-moment refit runs, the position's own 95 % profile interval
  (0.9819-1.007 μ_B, `RefinedParameter.interval`) covers it. **What is missing:** a position
  with three or more atoms, a refined or tied occupancy, or a tied modulus, a fit with the
  refits off, and a result read back without its fit get no interval, and still quote the
  esd that leaves the angles out. **Three open questions, all Mike's** (magnetic report,
  #1075): another route to an interval for such a group, or a statement that none was
  computed; the stationary angles jointly or each singly; one interval, or the interval with
  the share of its width the angles cause.

- **2026-12-19, from the issue triage (#2279, a bug): `group_absences` tests M(h) = 0, while
  MAGNEXT also calls h absent where the allowed M(h) lies along h.** M-7's absences. Gallego
  et al. (2012, *J. Appl. Cryst.* **45**, 1236, § 3.1-3.2) call a reflection absent when the
  symmetry forces F(H) to zero *or parallel to H*, and their LaMnO₃ example (Pn′ma′, 62.448)
  lists (0k0) absent for k even. `group_absences` (`crystallography/magnetic/isotropy.py`)
  delegates to `operators.magnetically_allowed`, which tests only that M(h) vanishes, while
  its docstring opens "The MAGNEXT computation". The `perpendicular=False` paragraph of
  `systematic_absences` says the same, and adds that the reflections M⊥ removes are "a
  property of the candidate rather than of its group", which this group contradicts.
  Reproduced at `46aab583f` (Windows, `[dev]`): on the `P n m a` candidate 62.448 at k = 0,
  `magnetically_allowed` forbids (1 0 0) and (0 0 1) and allows (0 2 0) and (0 4 0), which
  Table 1 lists absent. No fit number moves: nothing in a fit reads `group_absences` as
  MAGNEXT's list. **Proposed, either part or both:** (1) correct the two docstrings (no
  behaviour change); (2) add the parallel-to-h test for a one-dimensional allowed space,
  which needs the lattice and so changes the signature, or rename the function to say it
  tests M. The containment of `group_absences` in `systematic_absences` holds under either.
  Part 2's choice is Mike's (magnetic path, #1075).

- **2026-12-13, from WP-2006 (§ Rulings 18, PR #2205): `isotropy._silent` is not invariant
  to an overall moment scale, for Mike.** Ruling 18 (widening `symmetry.SITE_TOL` to 2e-4)
  was reversed by Yue the same day, so `SITE_TOL` stays 1e-4. The note's first part, on the
  magnetic defaults following the wider tolerance, is moot. This part predates the widening
  and stands. `test_the_certificate_labels_do_not_move_with_an_overall_moment_scale` asserts
  that the silent set does not move when every moment is scaled. For a site 1.05e-4 to 4e-4
  off the `P m -3 m` origin, one family's |F|max lies within two decades of
  `INTENSITY_RTOL` (1e-11 to 8e-8). Scaling every moment by 10⁻² or 10² then moves it across
  the absolute floor, and the silent set changes. The fixture sits at 1e-4, where that
  family stays under the floor at every scale. Sites at those offsets are general sites
  under 1e-4, so the same families are built there (reasoned, not run). Measured by a scan
  of 14 offsets from 5e-5 to 5e-4 on the 2e-4 branch (darwin/arm64).

- **2026-12-11, from the issue triage: #2171, a single site's moment support read on a
  zero-moment refit, as PR #1725 reads a co-sited position's.** A follow-up to #1692's
  ruling (the 2026-11-19 entry below) and its PR #1725, open and not merged. On #1725's head
  (`6f070ed81`) a co-sited position is supported when holding its moment at zero and
  refitting the rest raises χ² by more than `COSITED_SUPPORT_DELTA_CHI2` (=
  `MOMENT_SUPPORT_SIGMA`², 9). A single site keeps the esd ratio, `moment_supported(|m|,
  esd)` at 3σ (`report/magnetic.py` on `main`). The reporter measured the single-site verdict
  on the two-site Pnma fixture of `tests/test_stationary_moment_angle.py` with Mn2's true
  moment at 0: 21 of 2 000 fits (1.05 %, Wilson 95 % 0.7-1.6 %) called it supported, against
  a ≤ 1 % bar set before the run, at |m|/esd 3.0-5.6 and 0.026-0.10 μ_B. Not re-run here
  (2 000 fits); the fixture and both constants exist as the issue says. **The proposal:** read
  a single site's `supported` on the same zero-moment refit (Δχ²(0) > 9 in the fit's own
  χ²_red·f²), keep the esd and ratio on the row, withhold (`None`) where the refit lands
  below the fit. Cost: one refit per magnetic site per fit (median 1.06 s against a 0.76 s
  fit on the co-sited cells, 7.5-11 s on the slowest). It moves the verdict on every
  magnetic fit, so `MagneticTrial` eligibility, the series hold and the trajectories read
  the new number. Owed before the change, by the issue: false support at single-site truth
  0 on the materials, power at the true moment, and the wall time on a multi-site solve.
  **Its two questions are Mike's** (magnetic path, #1075): refit verdict or esd ratio, and
  everywhere or only inside `solve_magnetic`. They reach no non-magnetic fit. Placed here
  because this WP owns #1692's support test and PR #1725; it waits on #1725's merge.
- **2026-11-19, from the issue triage (PR #1697; issue #1692): on co-sited magnetic atoms the support
  test reads Σ occ·f·m, not each modulus. Ruled by Mike on #1692 (2026-11-18), a magnetic-path
  call under #1075.** Decided 2026-11-18 (Mike): at a position shared by co-sited magnetic
  atoms, the support test reads the combination the powder measures there, Σ occ·f·m, with its
  esd from the fit's covariance, against the same floor and the same `MOMENT_SUPPORT_SIGMA`
  (3.0). A class whose combination passes is eligible, as a D8 pair is today through
  `MomentRow.pair_supported`. Each atom's own modulus is still reported, marked as not
  separately determined. The bar does not change. The ruling reads the degeneracy the way #1576
  (Q14 (b), exclusion 4) reads it for the ΔBIC charge. Not ruled, proposed for the implementing
  PR: f taken at Q → 0, so the tested number is Σ occ·m; the pin is the issue's six MAGNDATA
  labels (0.206, 0.272, 0.673, 0.679, 0.882, 0.885), published class ineligible → eligible.
  The measurement (published class best by ΔBIC and still ineligible on all six, best per-site
  m/σ 0.07-2.57) is the reporter's on 90643335c and was not re-run (MAGNDATA files are not in
  the tree). Checked against the tree at 7a4a6cd20: `moment_supported`
  (`report/magnetic.py:460`), `MOMENT_SUPPORT_SIGMA` and `MomentRow.pair_supported`
  (`strategy/magnetic.py:327`) stand as the issue describes. `moment_supported` is WP-1327's D4
  null test; the change reaches it too.

- **2026-11-19, from the issue triage (PR #1697; issue #1690): `solve_magnetic` abstains on most k ≠ 0
  candidates from a centred parent, because #614's guard refuses every class.**
  `isotropy.magnetic_cell` reduces the primitive basis, and in the reduced cell an operation
  can mix two axes of unequal length, so `MagneticGroup.allowed_moment_basis` raises
  (`crystallography/magnetic/operators.py:644`, `_refuse_crystal_axis_action`) and
  `magnetic_supercell` and `_tilted_seed` never state the class. The guard is right (#614's
  MnF₂ case). The reporter measured 18 of 31 k ≠ 0 labels of a 122-label MAGNDATA sample
  abstaining this way on 545b79adb; with the guard disabled as a diagnostic, 13 of the 18 solve
  to the published group. Proposed: state the child in a cell whose axes the group leaves
  unmixed (the child-cell route, WP-1918 I-c on the read side), or use the fractional moment
  action `isotropy` already uses. Pin: the 18 labels, refusal → solved. Checked against the
  tree at 7a4a6cd20 on synthetic parents (no MAGNDATA): at k = (1, 1, 1), `I 4/m m m` gives 4
  candidates and `magnetic_supercell` refuses all 4 by this guard; `I m -3 m` gives 6 and it
  refuses 5. The same guard blocks NiO and MnO on `R -3 m:R` at k = (½ ½ ½) (#757); that
  route's report-side raise is WP-2221 (#1688). Which route is a magnetic-path design call, so
  Mike's (#1075). **Update 2026-11-21, from WP-2221:** the raise is fixed (PR #1721, merged
  2026-11-20), so the NiO child reports and writes its CIF. Mike's ruling on #1688 states such
  a child's magnetic group and directions in the parent's frame; WP-2221 carries that work.

- **2026-11-05, from the issue triage (issue #1424, its two-site row): `solve_magnetic`
  chooses between two site assignments by a χ² gap smaller than its own stop scatter, and
  says nothing.** This is M-9's ranking and abstention, so it sits here. Decisions on it
  are Michael's under the magnetic-path split (#1075, 2026-11-03 and 11-04).

  *The symptom.* `tests/test_pair_diagnostic_class.py::test_the_two_site_winner_finds_each_site_its_own_moment`
  fails on arm64 Mac at `541f0daf7`, `[dev]` venv: m1 reads 0.6995 against 3.5 ± 0.01. It
  passed the Linux `full` job of 2026-11-05 at `d4839e02e`. The nightly's macOS job runs the
  fast selection, so no CI covers the row there.

  *The area.* `strategy/magnetic.py`: `_starts` runs three starts for this class (flat, Mn1
  only, Mn2 only), and `_best_start` takes the lowest absolute χ². Mn1 and Mn2 are related by
  c/2, so the pattern measures m₁ + m₂ and m₁ − m₂. Swapping the moduli leaves both sizes
  unchanged, and the swap is a second minimum. The test's docstring has said so since
  WP-1930. It is a powder degeneracy, not a platform defect.

  *Measured at `541f0daf7`* (arm64 Mac, `[dev]`, compiled tier on and off give the same
  digits). The test's own draw:

  | start | χ² (absolute) | Rwp | m(Mn1), m(Mn2) |
  |---|---|---|---|
  | flat | 3708.764 | 0.0137416 | 0.702, 3.499 (the swap) |
  | Mn1 only, released | 3708.835 | 0.0137417 | 3.498, 0.700 (the truth) |
  | Mn2 only, released | 3708.941 | 0.0137419 | 0.700, 3.498 (the swap) |

  The swap wins by 0.071. Two starts on the same swapped minimum differ by 0.177, so the
  gap is smaller than the stop scatter. Over eight noise draws (the test's seed plus 1-7),
  the truth won six and the swap two, each of the two by under 0.15. The three starts ended
  in two moduli pairs on all eight. `n_minima` read 1 on three draws, 2 on four and 3 on one,
  because `SOLVE_MINIMUM_RTOL` compares Rwp at 1e-4 relative and these differ by about 1e-5.
  So `_best_start` reports one minimum on the test's draw, no caveat is written, and the moduli
  come back with esds of 0.002 μ_B. `MOMENT_PAIR_DEGENERATE` does not fire on the winner.

  *What flipped it.* Bisected over main's merges: passes at `d2b48dd49`, fails from
  `99fe3f149`, which merged #1366 (WP-1334, the stop rule). That PR moved a stop. It did not
  cause the tie. Issue #820 and #865 are earlier readings of this set moving with the
  platform.

  *To decide.* Whether the sweep reports two assignments when two starts end on different
  moduli at a χ² gap it cannot resolve, for example by comparing the moduli and not Rwp. Then
  what the test may assert, since one noise draw on one platform cannot pin the site
  assignment. `SOLVE_MINIMUM_RTOL` is an `_audit` tier-3 row with "no stated source, never
  measured", so that row may move with it.

  *2026-11-12, the Linux nightly went red on the same row* (run 43026125239, `4c48b890d`,
  `full` job: 1 failed, 15 683 passed, 269 skipped, 51 xfailed). It found m1 = 0.69950, the
  swap, where the 2026-11-10 run at `5e90f9b41` passed. Two PRs merged in between touch the
  fit path: #1520 (WP-2208, `Stage.turn_off`) and #1528 (WP-1419 C2, `Phase.parent_cell`).
  Neither caused it. On an arm64 Mac, `[dev]`, the three class-0 starts give the same χ² to
  every digit at `5e90f9b41` and at `e0c969887`: 3708.764158295866 (flat),
  3708.835382150959 (Mn1 only) and 3708.941370498575 (Mn2 only). No numerical package
  moved between the two nightly environments either: numpy 2.5.4, scipy 1.18.1 and
  rietx-kernels 1.4.0 both nights, and only five documentation packages changed. The
  runner image was the same build. So the Linux result moved with something the log does
  not record. The runner's CPU is the likeliest, as #865 measured for class 2 of this set.
  A rounding-level nudge reproduces both answers on one Mac. Multiplying the instrument's
  W by 1 + k·10⁻¹⁴ before the nuclear fit, for k = 0, ±1, ±3, ±7 and 20, the truth won at
  k = −1 and −7 and the swap at the other six. Across the eight runs the starts stopped
  between χ² 3708.10 and 3708.99. The lowest stop on each assignment was 3708.101 for the
  truth and 3708.185 for the swap, so the truth's minimum is deeper by about 0.08. Most
  starts stop 0.5-0.9 above their own assignment's lowest stop. So the sweep ranks where
  each start stopped, and the stop scatter is about ten times the gap between the two
  minima. Probe and log: `~/.cache/ghostshift/rietx/main-nightly-full/perturb.py` and
  `perturb.log` (maintainer-local).
  This widens *To decide* by one option. The starts could be made to reach their minima
  before they are compared, since a converged truth start would win by 0.08 here. Whether
  that gap is wide enough to pin a site assignment is still the open question. The nightly
  stays red on this row until the decision is made. Until then a green `full` job on this
  row is a coin toss, so it says nothing about a PR merged before it.

  *2026-12-02, from the issue triage: ruled, part (b) landed, part (a) in PR #1726.* Ruled
  by Mike on #1424 (2026-11-12): two starts of one class that end on different moduli within
  `SOLVE_TIE_DELTA_BIC` of each other are a tie, reported as a set with |m₁ ± m₂| and no
  site's modulus alone; converging each start first is optional. Part (b), the test asserting
  |m₁ + m₂| and |m₁ − m₂|, landed as PR #1559 (`3e3af2024`, 2026-11-19), so the row is
  `test_the_two_site_winner_measures_the_sum_and_difference` now. Part (a)'s first PR, the
  record of every distinct minimum counted by moduli, is Mike's open PR #1726; the tie row
  follows it as its own PR. The issue's other row (the neutron widths) was #1429's re-pin,
  merged 2026-11-05. Checked at `e63ea4931`: the 2026-12-02 nightly `full` job (run
  46780437168, `44603119a`) passed with no failure, 17 686 passed. The issue stays open for
  part (a).

- **2026-11-01, from [WP-1919](1919-maximal-subgroups-generated-from-the-operators.md)'s close: the maximal-subgroup list this WP wanted now exists.** `rietx.crystallography.representation.subgroups.maximal(group, kind, max_index)` returns every maximal t- and k-subgroup of a space group, each with its conjugacy class and its (P, p) checked exactly (PR #1189). `strategy/magnetic.py` `_maximal_subgroups` is still maximal only among the classes enumerated at the winner's k, so the descent audit can take its nuclear part from the new list. Wyckoff splittings come from `wyckoff_splitting(group, sub)` (PR #1239).

- **2026-10-23, from [1326](1326-satellites-without-a-moment.md)'s close
  (originally WP-1541, 2026-10-03): the satellite types have no provisional
  declaration a test can see.** `SatelliteEvidence` and `SatelliteCandidate`
  are still defined in `rietx.report.schemas` (`:610`, `:649` at `12f459e`).
  That module defines stable names too, so no `PROVISIONAL_MODULES` prefix can
  cover them, and only prose in the compatibility page and the 1.6.0 notes
  calls them provisional. The proposed fix is to move both into
  `rietx.report.satellites`, re-export them from `rietx.report.schemas`, and
  declare that prefix with a reason. M-8's decision 3 (new fields on
  `SatelliteCandidate`, or a `KSearchResult` beside `SatelliteEvidence`) is
  where they change, so it moves here.
- **2026-10-22, from WP-2002 (PR #1085): `solve_magnetic`'s winner ends in a closing stage.**
  When the package chose the plan, the trials and the nuclear reference still
  run no closing stage and are ranked there, and the winner then runs one from
  its own refinement (`strategy.magnetic._close`). Its Rwp, GoF, R_mag, moments
  and held list come from that stage; its ΔBIC stays the ranking's, and a caveat
  says so. A caller's plan is untouched. Numbers quoted from an earlier solve
  move: on the two-site Pnma set the moduli esds fall 1.61× (0.00242 → 0.00151
  μ_B), and on Cr₂WO₆ at 4 K the blind moment reads 2.0383 ± 0.0467 μ_B (was
  2.0353 ± 0.0459). The losing trials' rows stay at the declared windows.
- **2026-10-15, from WP-1325: the moment-angle test divides by χ²_red·f².**
  `least_squares.stationary_angle_test` scales its Δχ² by χ²_red·f², the
  Bérar-Lelann factor squared. WP-1325's parametric form test dropped the f²
  for χ²_red alone, the score test's textbook denominator (Rao 1948). On
  three real ramps, readings that must hold any smooth truth rejected 0 of
  261 times with f² and 12 of 242 (5.0 %) without it, so f² made a 95 % test
  far stricter than its level. The angle test is unmeasured on this
  question. With f², fewer angles reject the stationary point, so more
  angle columns leave the covariance and lose their esd.
- **2026-10-13, from WP-1953: whether `solve_magnetic` still needs its
  `moduli` stage.** `SOLVE_STAGE_NAMES` frees the moduli before the angles
  because LM crawled when both were freed together (WP-1938 D12: χ² 454 660
  against TRF's 2555.8 on the two-site Pnma set). WP-1953 (#923) ended that
  crawl: LM holds each column's largest scale, and measures the curvature of
  a column Gauss-Newton cannot see. With the `moduli` stage dropped, the
  released start now reaches the truth, 3.4981 and 0.6996 μ_B at χ²_red
  1.057446 (macOS arm64). With the stage kept, the class-0 winner is the
  truth on `ubuntu-24.04-arm`, `ubuntu-latest` and `macos-latest` alike
  (throwaway run 38323275436). Dropping the stage moves every solve, so decide
  it over the magnetic suite, not this one set.
- **2026-10-12, from WP-1929: a moment angle at a stationary direction
  leaves the covariance.** After each solve, a joint Newton step finds where
  the free angles' columns vanish, and the columns are zeroed for the
  covariance alone when Δχ² to there, the other columns refitted linearly, is
  within the χ̄² mixture's 95 % point (`least_squares.stationary_angle_test`,
  `StageResult.moment_angle_tests`, `MOMENT_ANGLE_STATIONARY`). The angle
  keeps its value and has no esd. On the two-site Pnma set the class-0 moduli
  esds are 0.00150 / 0.00111 μ_B, ρ −0.24, and no pair is named, so the
  2026-10-08 #831 entry below is answered for macOS arm64. Its last clause is
  answered too: `MOMENT_DIRECTION_SUPPORT`'s hold keeps its scope and now
  probes both signs (a one-sided turn landed on a start's mirror image and
  held a determined angle). Measured on the magnetic acceptance fits (macOS
  arm64, `[dev]`): no value moved; modulus esds fell 10-12 % (LaMnO₃,
  Cr₂WO₆ 4 K), 15.5 % and 31.8 % (two `solve_magnetic` candidates) and 60 %
  on the 150 K null. So a `MOMENT_PAIR_DEGENERATE` count or a test pinning a
  modulus esd may move, and `MAGNETIC_WIDTH_MOVED_MOMENT`, whose unit is the
  moduli esds, may fire more.
- **2026-10-09, from WP-1547.** The 230-group sweeps in
  `test_magnetic_isotropy.py` (the Γ sweep, the real-amplitude count) and
  `test_magnetic_irreps.py` (Burnside, Frobenius-Schur, the spgrep tables)
  take a `SWEEPS` parameter. The fast tier runs a trap-chosen sample of 23
  groups (`tests/space_group_sample.py`), and the `all-230` cases are `slow`.
  A new sweep over the groups takes the same parameter. A timing of
  `isotropy.analyse` read from the fast tier's junit now measures the sample;
  read the nightly's `[all-230]` rows for the whole sweep.
- **2026-10-09, from WP-1930 (PR #849).** `SOLVE_STAGE_PATHS`'
  "all" stage (`strategy/magnetic.py:213`) frees `phases.*.gauss_strain` beside
  `instrument.profile.u` and `phases.*.lor_size` beside `instrument.profile.x`,
  which are exactly degenerate on one histogram. The floor seed now starts the
  two phase widths off their floor, and on the two-site Pnma set they come back
  at ρ = ±1.000 with `x` and `u`, a degeneracy the floor had hidden. Their
  correlation with the moments is ≤ 0.007, so no moment moved. The same seed
  let class 0's moment stage converge where it hit `max_iter`, so its pair
  report vanished (#820): `test_pair_diagnostic_class`'s naming check moved to
  the 150 K Cr₂WO₆ solution.

- **2026-10-08, from the second issue triage (issue #835): an analytic
  threshold for M-8's chance score, in place of the per-pattern shuffles.**
  The #795 entry below sets M-8's reporting threshold as the 99th percentile
  of 100 shuffled searches (4.77 decades at N = 6, 5.26 at N = 10, on a
  132 650-point grid). #835 proposes the Poisson-binomial tail at α / N_eff,
  N_eff being the stratum's grid points over the points per resolution
  element, after the periodogram literature: Baluev (2008, *MNRAS* 385,
  1279-1285) for the extreme-value bound and VanderPlas (2018, *ApJS* 236,
  16, § 7) for oversampling about 5× per element. One 20-shuffle arm stays as
  the calibration control. Acceptance as proposed: the analytic 99 %
  threshold within 0.3 decade of 4.77 and 5.26, else the oversampling factor
  is tuned once. Cost: one search instead of 100. Nothing to check against
  the tree, since M-8 is unbuilt (Tasks, unchecked). The peak floor and the
  two diagnostics #795 proposes are unchanged. A session building M-8
  measures both nulls on the same grid before choosing.

- **2026-10-08, from the second issue triage (issue #831): why #820's pair
  count is machine-dependent.** Class 0 reaches one minimum on both
  machines; its moduli esds and ρ follow where the solver stopped beside
  the azimuth φ = π, a stationary direction both moments sit on. That
  near-dead column, Jacobi-equilibrated to full weight, gives ρ −0.96 on
  macOS and −0.50 on Linux, which is why macOS pairs class 0 and Linux does
  not. With the azimuth columns left out of JᵀJ, both machines give ρ −0.20,
  so class 0 has no degenerate pair. PR #829 (count ≥ 1 rather than ≥ 2) is
  consistent with this. The general fix is WP-1929's; this WP's part is
  that `MOMENT_DIRECTION_SUPPORT`'s hold does not catch a second-order-only
  direction (the 0.1 rad probe correctly sees it as determined), and 1929's
  decision may move what that hold covers.

- **2026-10-08, from the issue triage (issue #820): two slow `solve_magnetic`
  tests fail on main, and the first has a regression window.**
  `tests/test_pair_diagnostic_class.py::test_every_pair_on_a_solution_names_a_class_whose_rows_carry_it`
  expects two `MOMENT_PAIR_DEGENERATE` diagnostics on the two-site Pnma
  solution and gets one. `tests/test_magnetic_solve_acceptance.py::test_the_150k_pattern_has_nothing_to_solve`
  fails `assert not any(t.supported for t in refined)`.
  Window for the first: the nightly's Linux full job was green at `7e9489ad`
  (2026-10-06, run 37462593887) and red at `565e8f1d` (2026-10-07, run
  37619420371), with the one failure being this test. Between them landed
  #763 (`magnetic_reflections` keeps an orbit some member of which the
  magnetic lattice lets scatter, so the reflection set `solve_magnetic` fits
  changes), #743 (the message names its class), #772 (isotropy certificates)
  and twenty-odd docs and skill merges. Nobody has bisected. A probe of the
  test's own setup on this tree shows the classes: 0 and 3 refine
  `converged`, `supported`, ΔBIC +18460 and +2832, with no pair folded; class 1
  stops on `max_iter` at ΔBIC +504, supported; class 2 converges at ΔBIC
  -31, unsupported, and is the one pair (sum 0.141 ± 5.402). The test's
  docstring says two classes pair their moduli. So either #763 made two
  classes' moduli separable (the test's expectation is stale) or the fit now
  reaches a different minimum in them. That is the question a session on this
  WP answers first, by running the probe at `7e9489ad` and at `87ca4934`
  (#743's merge) before touching the assertion. Class 1 ending on `max_iter`
  is worth a look in either case: a stage that ran out of budget is a
  `fit_status` the test does not check.
  The second test has no window: only its macOS arm64 failure is recorded
  (the issue; the nightly Linux job passes it). It failed here too (pair value
  and `supported` per the issue's 0.606; not re-read), so it is platform
  dependent on a 2.3σ-against-3σ pair test (the docstring's 0.59 ± 0.26),
  which any change to the fit's last digits can cross.
  Checked against the tree at 5d1f5f67 (this worktree's `.venv`, macOS
  arm64, `-n 0`): both fail as the issue says. First test 311 s, second 404 s.
  No open PR or issue cites #820.

- **2026-10-08, from the issue triage (issue #795): M-8 proposed as a
  scored search.** The reporter proposes one search for a magnetic k and a
  nuclear modulation vector, both the position hypothesis Q = H + m·k on a
  known parent. On synthetic position lists (Pnma, CW neutrons, 0.12° match
  radius) a bare count saturates: under a null of ten random peaks the best
  k on a 0.02 grid matches 10 of 10. A local chance rate (Poisson-binomial
  over the share of a ±5° band each candidate's windows cover) ranks a
  planted line k first in 40 of 40, with the threshold taken from a
  per-pattern shuffle null. A 0.02 grid lost every general k; a 0.01 grid
  found them. The floor is about 2 + 2 per free component, plus 2 with
  contaminating peaks. A pseudo-tetragonal metric yields an x ↔ z partner the
  positions cannot separate. Proposed rules: the result carries no `.k`;
  equivalents include the metric's pseudo-symmetric images; residue
  iteration reports several transitions as several rows; `K_SEARCH_AT_CHANCE`
  and `K_SEARCH_FEW_PEAKS` warn. Chunks K0 (peak picking on a residual), K1
  (the search), K2 (1326's arm reads it), K3 (real k, LS refinement, rational
  partners), K4 (powder class over Fourier components), K5 (refinable k as
  `Modulation.q`), K6 (unknown parent), K7 (a second k). The reporter is
  holding it until more of their open PRs land.
  Checked against the tree at `5d1f5f67`: `as_propagation_vector`
  (`crystallography/satellites.py:135`) refuses a component past
  `K_MAX_DENOMINATOR`; `SatelliteCandidate` (`report/schemas.py:591`) carries
  `matched_fraction` and no chance baseline; `_k_from_the_report`
  (`strategy/magnetic.py:939`) and `indexing.ambiguity.lattice_point_group`
  (`:474`) exist as named; `ModulationVector` and `SuperspaceGroup` exist
  (`crystallography/superspace/`, PR #682) and no `Modulation.q` does. Two
  things the issue does not say: `indexing/pick.py:49` already defines
  `pick_peaks(data, instrument)`, so K0 extends it or takes another name; and
  `minus_k_is_k`'s docstring (`satellites.py:185`) does cite "Physica B 192,
  55, § Propagation vectors", while this WP's References and 1326's put that
  section in the FullProf manual. The paper was not re-read here. No count
  was re-measured.
  Fences: K5 is a refinable incommensurate vector, and modulated structures
  are v2+ (this WP's non-goals, ROADMAP § v2+). K6 indexes the strongest
  lines and searches the residue, which sits beside the fenced "multi-phase
  indexing of the residual" (ROADMAP § v2+, Indexing). An incommensurate k
  reported as a *position* hypothesis is in M-8's text and outside the fence.
  Decisions the session needs, the maintainer's:
  1. Placement: `indexing/kvector.py` under `src/rietx/indexing/CLAUDE.md`
     (no singleton, budgets, chance-normalised), with `report/satellites.py`
     as its consumer, or a second generator inside the report arm.
  2. First form: the rational grid (denominator ≤ 64) as K1 now, or K1 with K3
     after N-W3's real-k positions. The issue offers to split N-W3's
     position half out of #678 for this.
  3. Schema: new fields on `SatelliteCandidate` with a schema and
     `REPORT_THRESHOLDS` bump, or a `KSearchResult` beside
     `SatelliteEvidence`. WP-1541's proposal to move both satellite types
     into `rietx.report.satellites` as provisional is in this WP's Inherited
     (2026-10-23, from 1326's close).
  4. Which of K3, K4, K6 and K7 this WP takes, and which wait behind the
     fence or another WP. K4's complex S_k is M-11a's object.

- **2026-10-05, from the issue triage (issue #724): `solve_magnetic`'s ranked
  stage frees more nuclear parameters on a supercell child than the parent
  has.** `SOLVE_STAGE_PATHS[1]` frees `phases.*.cell.*` and every
  `.atoms.*.biso` on every candidate, and `reference_for` fits the nuclear
  reference under the same stages minus the moments. The constant's comment
  keeps coordinates out because a larger child asymmetric unit lets the
  nuclear model absorb magnetic intensity; the issue says the same of cell and
  Biso (1419's Context: 28 free child Biso alone took Ba₂FeSbSe₅'s Rwp
  0.118 → 0.076, fork figures). *Checked at `32ef5a6`*: a three-site Pnma
  parent at k = (½, 0, ½) (BNS 11.55) falls back to `nuclear_group="magnetic"`
  (P 1 21/m 1, β 35.93°, 12 child atoms), where stage 2 frees 4 cell
  parameters and 12 Biso against the parent's 3 and 3. A P4₂/mnm parent at
  k = (0, 0, ½) stays on the `"parent"` route and frees 2 + 2, its parent's
  count. `SupercellStatement.site_map` gives (parent atom, coset) per child.
  Proposed: hold the child cell for a supercell statement, tie child Biso per
  parent site (`tie_equal`, a `SOLVE_B_TIED_PER_PARENT_SITE` info row), and a
  synthetic Pnma test. Open, the maintainer's: hold the cell or use 1419's
  metric subspace, and whether the reference fit takes the same ties (ΔBIC
  needs equal free sets). *Decided 2026-10-06, through draft PR #746:*
  `solve_magnetic(..., tie_to_parent=True)` is wanted as an option, default
  off. It holds the child cell, ties child Biso per parent atom, and gives
  the nuclear reference the same ties. That is the screening form. The end
  state follows mode-amplitude practice (ISODISTORT with TOPAS; Campbell,
  Evans, Perselli and Stokes 2007): the parent's own cell parameters refine,
  the child cell is derived from them, and a strain mode is freed only where
  the data show one. It is built once, in WP-1419, never here.
  *Recovered 2026-10-10: committed after PR #796 merged, so it reached main
  only now.* The 2026-10-08 entry's open question on the default was written
  without this decision.

- **2026-10-05, from the issue triage (issue #679): a displacive
  candidate's group is a parent-lattice group at every k ≠ 0.** The rule is
  the magnetic one with 1' switched off: `order_parameter_space`
  (`isotropy.py:596`) stacks +D(g), so directions needing an element acting
  as −D are never enumerated, and `_candidate_group` (`:1132`) emits
  {R | v + Δ} on every coset, so the ε = −1 anti-translation appears as a
  pure translation. The reporter's rule: {R_i | v_i + Δ} fixes a
  displacement when ε(Δ)·D(g_i) does, a grey group on the ε(Δ) = +1
  sublattice. *Checked at `32ef5a6`* with the reporter's script (3d of
  `P m -3 m`, R point, against a random field's stabiliser under
  `grey_little_group`): 11 of 11 candidates wrong; the S10 tilt irrep gives 4
  directions where Howard & Stokes (1998, *Acta Cryst.* B54, 782) list six.
  `verified` cannot see it (#607, below). **PR #680, from a fork, open**
  (base `50777a95`): ε·D for both kinds, displacive elements only where
  ε(Δ) = η with both 1' signs, a field-stabiliser oracle, the six subgroups
  as BNS 140.542, 167.104, 74.555, 12.59, 15.86, 2.5. Unlike the issue, it
  shows `magnetic_supercell` affected: the slow Ba₂FeSbSe₅ S3(a,b) test goes
  from an order-2 group and 24 atoms to order 4 and 12, which moves 1419's
  bullet "The declared operator list and the group are two different objects".

- **2026-10-02, from the issue triage (issue #607): `MagneticCandidate.verified`
  never reads the operator list its docstring says it certifies.**
  `in_allowed_span` (`isotropy.py:956`) says the allowed-span helper "derives
  the allowed subspace back from that operator list" and that "a missing
  anti-translation" breaks it. The code reads `self.direction.stabilizer` and
  the permutation phases, never `self.group`, which is the object labelled and
  handed to the supercell builder and `solve_magnetic`. *Checked at
  `ca9bda29`* with the reporter's script: dropping only the anti-translation
  sign in `_candidate_group` changes all four MnO labels (167.108 → 166.101,
  12.63 → 12.58, 15.90 → 12.62, 2.7 → 2.4), spglib on the generated
  structure disagrees with each, and `verified=True` on all four. The
  unplanted tree agrees with spglib 4 of 4. Two fixes are offered: fold the
  op-by-op invariance of `configurations` under `self.group` (the loop
  `test_every_configuration_is_invariant_under_its_own_group` already runs)
  into the check, or reword the docstring and the failure text to say what is
  checked. The first makes the flag mean what its name says.
- **2026-10-02, from the issue triage (issue #608): the `CandidateSet` column
  "domains" prints `direction.conjugates`, about half the domain count.**
  *Checked at `ca9bda29`*: MnF₂ 136.499, LaMnO₃ 62.448 and Cr₂O₃ 167.106
  print 1 where [G_k1′ : H] is 2, and MnO 15.90 prints 3 where it is 6 (24
  over the four star arms). `_domain_operations`, which the powder sums use,
  gives the hand count on all four, so no intensity is wrong. The fix is a
  relabel of the column (`isotropy.py:1501`), the sentence about "the same
  structure in a different domain", and the test docstring that pins the
  conjugate count under the word "domains"; or print [G_k1′ : H] and say
  whether star arms are included.
- **2026-10-02, from the issue triage (issues #384, #390, #458): what PR #592
  took from each, read off its body.** #390: `MagneticSolution.margin`, the
  seed tilt, the `MAGNETIC_SUBGROUP_PREFERRED` audit and the tie lattice rode
  with M-9, "taken as the WP recorded it". #458: the null-test gate fix is
  commit `9113559c`; the recipe (the `nuclear_reference=` seam, (iv) with its
  stopping rule, the (v) plan, the scale diagnostic) and four residuals are
  reported and left for the recipe PR, as decided on #458. #384: part 1, a
  `magnetic_candidates` section on the winner's `FitReport`, was never built
  and is "left for a follow-up in the series". The handover entry of
  2026-10-02 below records the verb and does not map it to these three
  issues, so this entry does.

- **2026-09-30, from the issue triage (issue #563): the moment recipe printed
  beside `IrrepBasis` has the exponent's sign backwards for 2k ∉ L\*.**
  `modes.py:1078` and `:1083` (`pairing`) and `:132`, `:181-182` (the module
  docstring) still print `exp(-2πi k·R)`, which is FullProf's S_kj, while the
  vectors the module builds are the coefficients of `exp(+2πi k·R)` (S\*_kj).
  *Checked at `e3e6486a`*: the lines are unchanged. The reporter's kagome-K
  case (spglib, no rietx code) gives 36 operations for the `+` field and 12
  for the printed recipe, a mixture of S1 and S6. Nothing shipped consumes a
  complex-k ψ, so this is text and a field-side test, no number moves. Fix PR
  #564 is open. The reporter also asks whether a `moment_field(basis,
  amplitudes, translations)` builder is wanted; that is new public API and
  **Decided 2026-09-30:** the sign text is fixed by PR #564 and the `moment_field` builder waits until a k ≠ 0 consumer exists.
- **2026-09-30, from the issue triage (issue #565): M-7 as a certificate, a
  proposal, not code.** The reporter's scoping (Farkas dual, minimum-norm
  d = 1/‖y‖, isometry, transfers, a consistency rule) gives
  `equivalence_classes` a *proved* or *sampled* label per directed pair.
  Six cubic cases ran on two machines with identical verdicts; the positive
  arm (600 certified draws re-fitted) reproduced none. It touches only
  `isotropy.py` and lands as five PRs after #532. Four questions are open and
  are the maintainer's: what `classes` means (split partition, the
  reporter's suggestion, against union-find), the accept floor (1e-12 with an
  exact LDLᵀ check), the default draw count (12 per direction on unsettled
  cross-irrep pairs), and the metric for d (unweighted L2 with a printed
  bracket). *Checked at `e3e6486a`*: #535 and #536 are merged and #532 is
  open, so the premise holds; the `isotropy.py` line numbers it quotes are on
  `44eaa091` and were not re-measured. **Decided 2026-09-30:** all four suggestions taken (the split partition in `classes` with `merged_classes` beside it; the 1e-12 floor with the exact check as arbiter; 12 draws per direction on unsettled cross-irrep pairs with n printed; unweighted L2 with a printed bracket). Chunked as five PRs after #532, per the issue.
- **2026-09-30, from the issue triage (issue #258, two comments of that
  day): the reporter proposes splitting M-11.** (1) A Fourier-form S_k model
  needs its sign and phase reference (cell origin R_l against full position
  R_l + r_j; FullProf's S against T, Perez-Mato 2012 eq. 1) as a required
  named field, since the two differ by exp(2πi k·r_j) per atom. This is the
  same sign question as #563 above. (2) "Needs none of N-1's machinery"
  does not hold: a Fourier model from G_k basis vectors alone leaves the
  relative phases between orbits that k → −k splits free (CaFe₄As₃: 7
  parameters where the superspace group allows 4; Perez-Mato 2012, Table 4).
  The fix is the extended little group G_{k,−k} and the invariance equation
  (eqs. 16-19). Proposed: **M-11a** the forward model, S_k schema and
  `IrrepBasis` bridge; **M-11b** the k/−k coset and invariance equation,
  shared with N-1, whose acceptance is that it does not reproduce the
  over-parameterisation. **Decided 2026-09-30: split it** into M-11a and M-11b as proposed. The paper's table and equation numbers were not re-read here.
- **From [1506](1506-a-planning-doc-pr-runs-what-reads-it.md), 2026-09-27:
  `isotropy.analyse` on F m -3 m takes 26 s, and the fast suite pays it
  twice.** `isotropy.analyse(isotropy.candidates("F m -3 m", (0, 0, 0),
  GAMMA), d_min=2.0)` measured 26.4 s alone for 6 candidates, about 4.4 s
  each. `candidates` took 0.7 s, and P 4/m m m took 0.5 s for 4. Under a
  loaded fast run the call took about 70 s.
  `test_a_cubic_collinear_site_gives_one_powder_equivalence_class` and
  `test_the_cubic_and_tetragonal_arms_differ_for_the_reason_claimed` each
  compute it, the two slowest tests in the fast selection (68.8 and 71.3 s,
  10% of its 1 372 worker-seconds). A module fixture halves the suite's cost.
  A faster `analyse` would fix the tests and every caller, since the function
  is public. Which one is this WP's call.

- **From WP-1417, 2026-09-27: M-9's "1417's caveat on N" is settled.**
  ΔBIC is charged at N/f², `optimize.statistics.effective_sample_size`
  of the restricted fit's `esd_inflation`, and both statistics want the
  unreduced Σw·Δ². `Statistics.chi2` is reduced, over N − P. At equal
  parameter count that cancels in the ratio, so M-9's ranking is safe
  as long as every trial frees the same count; a trial that frees more
  takes each χ² back to the sum first. `report.compare_freed` covers a
  nested pair only, with each freed parameter's t beside the ΔBIC.

- **2026-09-27, from the issue triage (issue #458): the zero-moment arm is in,
  and the gate fix cannot be a PR off `main`.** Two reporter comments after
  the 2026-09-25 decision below. *Checked at `ebc45b9`*: `solve_magnetic`,
  `strategy/magnetic.py`, `_rank` and `MomentRow` are still not on `main`.
  So decision (1)'s "its own PR" has no base. The reporter proposes the gate
  fix (`pair_supported`, the Q5 fold reading the stored findings) as its own
  first commit in the M-9 PR, and the recipe ((2)-(5)) as a separate PR
  after M-9. A standalone PR right after M-9 is offered as the alternative.
  **The arm asked for**, simulated on the fork's `magnetic-v16` with the gate
  fix, on the same 20 MAGNDATA entries × 3 seeds. A second pattern at the
  same scale with every moment zero was fitted blind (Le Bail
  `profile_only`, then `mccusker_structural`). Its models were the parent
  for `solve_magnetic`, whose ranked stage was restricted through `plan=`.
  Median recovered/published moment, first-site / site-averaged:
  blind 0.943 / 0.943 (58/60 exact group); **R**, reference held with the
  scale held, 0.997 / 0.997 (59/60) at 0.46× the blind arm's wall clock;
  **R′**, scale free, 0.998 / 1.001 (59/60) at 0.43×; the 2-round
  alternation (iv) 0.995 / 0.998 at 3.0×. R − (iv) per entry is
  +0.001 ± 0.022. The gain is carried by holding Biso, extinction, profile,
  cell and coordinates; a freed scale stays at 1.000 of truth once Biso is
  held. R′ lands one three-site entry 6-7 % low on two seeds (its reference
  fit carries `BACKGROUND_ABSORPTION` on the scale, untraced), so R is the
  steadier. The reference fit stopped at `max_iter` on 5 of 60 cells, and R
  and R′ ran on macOS against the earlier arms' Linux (the blind re-run
  matches 47 of 60 cells to four decimals). This measures decision (2) as
  the default, with (iv) the fallback. Four residuals survive an unbiased
  reference (the 1.370 control, one entry ~6 % low, one ~2.5 % low, one
  site swap with the right sum), so they sit in the magnetic step.
  **Decided 2026-09-27** (issue triage, on #458): the gate fix is its own
  first commit in the M-9 PR, and the recipe ((2)-(5)) follows as a separate
  PR once M-9 is in. The held reference, **with its scale held** (R), is the
  default when a reference exists, and (iv) is the fallback. The four
  residuals are M-9's to report, not the recipe PR's to fix.
- **2026-09-25, from the issue triage (issue #455): M-7's class count is a
  random variable of the platform and the seed.** `isotropy.equivalence_classes`
  calls a pair *distinguishable* when any one of its draws has every restart
  of `_fit_residual` above `rtol`, and *equivalent* when all `draws` (3)
  reproduce. The reporter swept 2422 cases on a Mac and a Linux machine:
  candidate counts and MSG-type censuses agree on all of them, and 103 class
  counts differ from this cause alone. Two mechanisms. **A, local minima**
  (five of six cases studied): at `restarts=4`, 21 of 40 pair-runs that are
  equivalent came out distinguishable, so the count is too high. **B,
  partial reachability** (`P a -3`, k = (½,½,½)): one family reproduces
  about three quarters of the other's draws and converges to a real non-zero
  minimum on the rest, so 3 draws pass it about 42 % of the time and the
  count is too low. More restarts do not fix B. The platform enters through
  `MagneticCandidate.configurations`: a multi-copy or multi-dimensional
  family's basis is fixed only up to a rotation within its span (Accelerate
  and OpenBLAS pick different ones), so one seeded `rng.normal` stream draws
  different moments. *Reproduced at `07952d4e`* (macOS arm64, numpy 2.5.3,
  scipy 1.18.1, one thread): the issue's script prints the reporter's macOS
  column residual for residual, `((0, 1), (2,))` for `P 1 21/c 1`
  k = (0,0,½), and basis rotation 3 flips it to `((0,), (1,), (2,))` on one
  machine. That flip is the machine-independent proof. **The asks, the
  reporter's:** (1) stop at the first restart that reaches `rtol` and raise
  the cap (at 32, both machines agree on the five A cases, members included;
  cost ×0.97 to ×5.2; one equivalent draw still needed its 32nd restart, so
  32 is not a margin); (2) make the amplitude basis canonical, the RREF-and-QR
  that `_projector_rows` already applies, extended to the copy basis, so a
  count at least means the same thing everywhere; (3) the docstring says both
  verdicts are statistical. B needs more draws, and how small an unreachable
  fraction still counts as "distinguishable" is a definitional choice the
  reporter leaves to this WP, unmeasured in cost. A deterministic
  alternative (seed the B-fit from A's amplitudes through the span
  intersection) is named and unmeasured. M-7 is ticked, so this reopens it
  as a defect in a landed rung. The MAGNDATA recovery acceptance should say
  which platform and seed its counts were taken on.
- **2026-09-25, from the issue triage (issue #458): a blind nuclear pre-fit
  biases every moment low, measured on the fork against M-9.**
  `solve_magnetic` is not on `main` yet (checked at `07952d4e`), so this is
  read as a claim about the fork's `magnetic-v16`, taken on at M-9's PR.
  The nuclear model is pre-fitted to the whole pattern, so scale, Biso and
  extinction absorb the magnetic intensity and the profile and coordinates
  co-adapt. The final "all" stage of `SOLVE_STAGE_PATHS` frees scale and
  Biso again but does not undo it. On simulated neutron patterns of 20
  MAGNDATA structures × 3 noise seeds, solved blind: median recovered /
  published first-site moment 0.943, 10 of 20 entries at 0.43-0.93, and the
  bias tracks the pre-fit scale's overshoot (Spearman ρ −0.62). Two blind
  recipes close it: **(iv)** hold the ranked winner's moments, re-fit the
  whole nuclear model with the moment present from a generic prior (Biso
  1.0 Å², extinction 0), carry it back and solve again (0.995 at round 2);
  **(v)** one solve whose last stage also frees extinction, the coordinate
  DOFs and the profile (0.998). Both hold the exact published group on
  58 of 60 and leave a k ≠ 0 negative control unchanged. (v) frees
  coordinates in the *ranked* stage, the confound M-9 removed, and timed out
  once at 1500 s; (iv) keeps the ranked stage and needs a stopping rule and
  an API that hands `solve_magnetic` a nuclear state from a refined trial.
  **A gate defect found on the way, independent of the recipe:** `_rank`'s
  3σ null test reads each modulus of a powder-degenerate pair alone (each
  esd about 2.4× its value, the quadrature sum 63σ clear), so a correct
  class is ineligible; and the Q5 fold reads only the five-slot
  `top_correlations`, which free coordinates can fill. Fork branch
  `fix/w14-rank-key` adds `MomentRow.pair_supported` and reads the stored
  `HIGH_CORRELATION`/`FLAT_DIRECTION` findings. **The asks:** the gate fix
  first; a default recipe (the reporter reads (iv) as default and (v) as an
  opt-in plan); a diagnostic when the nuclear scale moves by more than its
  esd between the pre-fit and the final stage. WP-1343 is the same symptom
  (a moment reading low) from a different cause, the width. All numbers
  are on simulated data; none on incommensurate k or a joint fit.
  **Decided 2026-09-25**, after the maintainer asked for established
  practice. Neither recipe is it: Rodríguez-Carvajal's FullProf tutorial
  refines the nuclear model on a pattern above T_N, fixes the structural
  parameters below it, and keeps "the scale factor … constant and equal to
  the scale factor obtained for the nuclear structure; otherwise the
  magnetic moment amplitudes cannot be properly determined" (checked
  verbatim). So: (1) the gate fix first, its own PR; (2) `solve_magnetic`
  takes a nuclear reference when there is one (a paramagnetic pattern, or a
  refined nuclear model with its scale), held in the ranked stage; (3) with
  none, (iv) is the default, with the stopping rule and a round cap, through
  the same seam as (2); (4) (v) is an opt-in plan; (5) the nuclear-scale
  diagnostic. The reporter was asked for a zero-moment arm standing in for
  the paramagnetic reference.
- **2026-09-24, from the issue triage (issue #439): the spgrep oracle's
  refusal count depends on the machine.**
  `tests/test_magnetic_irreps.py::test_physically_irreducible_dimensions_agree_with_the_spgrep_oracle`
  (M-6, PR #389) pins `(checked, agreed, declined) == (1363, 1363, 114)`
  under spgrep 0.7.0. The reporter found one case, `P n -3 m:1` at
  k = (½, ½, ½), where spgrep's own `real=True` construction raises
  `AssertionError: T is not square root of intertwiner.` on their macOS
  arm64 machine but returns on their WSL2 x86_64 one, which reads
  `(1364, 1364, 113)` and fails the pin. *Checked at `8fbafe5`*: **the split
  is not macOS against Linux.** On this triage's Linux x86_64 container
  (numpy 2.5.3 on scipy-openblas 0.3.34, `DYNAMIC_ARCH`, Haswell kernel;
  spgrep 0.7.0) that case declines too, and the test passes at the pinned
  counts in 42 s. The likeliest variable is the BLAS kernel OpenBLAS picks
  for the CPU, which is unmeasured. Either way the pinned `declined` count
  measures spgrep's floating point on one machine, not this package. **The
  ask, the reporter's:** keep the two platform-independent assertions
  (`agreed == checked`, `checked + declined == 1477`). Replace the exact
  pin with the invariant that matters, that the declined set is a subset of
  a recorded list of spgrep's refusals (114 entries, this case included), so
  a machine that declines fewer still passes and one that declines a new
  case fails by name. Keep the mutation-probe property the test's docstring
  records (a construction that raises everywhere must still go red). A
  test-only change; the reporter offered the PR. Whether to report the
  assertion upstream to spgrep is separate.
- **2026-09-21, from the issue triage: #384 and #390, both measured on the
  fork against this WP's solver.** Checked against the tree at `4ee4e7f5`:
  `solve_magnetic` is not on `main` yet, so neither can be reproduced here;
  both are read as claims about the fork's `magnetic-v16` (aa665eaf) and
  taken on at the PR. **#390** ran the determination verb blind over every
  commensurate MAGNDATA entry with the published k: 70 % recover the
  published group exactly, 88 % it or a supergroup. The supergroup cases
  were *not* a missing kernel-subgroup candidate (checked: the published
  class is enumerated, refined and loses); the real fault was a moment with
  two or more free components seeded along its first basis row, a stationary
  point of χ² where the residual point-group action fixes that row, fixed by
  a deterministic 0.02 tilt (0.15 regressed two of twenty controls). After
  it, six of nine supergroup winners remain across noise draws: the
  secondary order parameter is unsupported at those statistics, a power
  finding and not a ranking defect. Three pieces of machinery ride in the
  series: `MagneticSolution.margin` (ΔBIC over the best *other eligible*
  class, `None` on abstention, one eligibility helper), a **descent audit
  after selection** (the winner's maximal same-k operator-list subgroups
  refitted from its own solution, `MAGNETIC_SUBGROUP_PREFERRED` if one beats
  it beyond the tie width; k ≠ 0 descents changing the atom count not yet
  matched), and the group–subgroup lattice among tied classes in the
  summary. Proposed acceptance wording, to take or leave: *a supergroup
  winner is accompanied by the descent audit's statement of what ΔBIC its
  maximal subgroups reached, and the report says the secondary order
  parameter is unsupported rather than absent.* **#384** asks that the
  candidate comparison reach where a person reads a fit afterwards: (1) a
  structured `magnetic_candidates` section on the winner's `FitReport` (the
  rows `str(solution)` prints, plus verdict, reason and tie diagnostics;
  smallest, offered for this WP's PR series); (2) the tree records the
  fan-out, one `stage` subtree per candidate class with the chosen class the
  continuing branch, under a `select` kind carrying criterion and margin,
  with `cherry_pick` able to replay a loser as the completeness check;
  (3) the GUI tree greys rejected branches and shows the margin on hover.
  (2) is a `NodeKind` addition and so a vocabulary member that needs its
  writer named (root CLAUDE.md, WP-1076); (3) is `gui/`'s. **Decided
  2026-09-21** (posted on both threads): #384 part 1, the `FitReport`
  section, lands in this WP's PR series; parts 2 and 3 are a follow-up WP
  after this one ships, since a `select` kind is a vocabulary member with a
  writer to name and the GUI reads what the tree records. #390's acceptance
  wording is taken as offered and is this WP's; the seed tilt's docstring
  carries the two numbers that chose it (0.15 regressed two of twenty
  controls, 0.02 none) and the control set.
- **2026-09-18 — this WP is v1.6's first, and M-6 and M-7 are its first PRs.**
  The milestone opened today ([record](../milestones/v1.6.md)) over the seven
  magnetic WPs. The order was set on #286: M-6 (irreps, spgrep as a test oracle
  only) and M-7 (isotropy subgroups → operator lists, powder-equivalence
  classes) go first, on the reading that neither touches the forward model and
  both exist on the `mustachefeeling` fork with green suites; M-9 lands with
  this WP rather than with 1327; 1419 is a PR of its own. Two housekeeping
  clauses came with it. **The `SCHEMA_VERSION` ladder starts above `main`'s
  own** — check what `schemas/common.py` holds when the first PR is cut, rather
  than reusing a number reserved weeks earlier. And **every magnetic row in the
  agent skill goes in `references/magnetic.md`, diagnostic codes included**;
  the caps are checked on the merge result, so the whole set is measured once
  before the first PR rather than discovered at the sixth merge. `main`'s
  headroom today, after the `diagnostics-gsas.md` split landed:
  `diagnostics.md` 29 942 B of 36 000, `SKILL.md` 32 864 B of 33 000 — 136 B,
  so the body takes nothing, which is what the routing row rule already says.
  **Added 2026-09-18: the same holds for the entry points.** A magnetic verb
  renders to a generated `references/api-magnetic.md` and never into `api.md`,
  which every session about to call rietx loads whole, so a name only a
  magnetic refinement reaches costs every other session nothing. That file is
  the *generated* index and is distinct from the authored
  `references/magnetic.md` above; only the generated one is pinned byte for
  byte against `make_api_index.py`. `tests/test_skill.py`'s coverage gate
  reads the union of `api*.md`, so M-9's verb is documented by appearing in
  the magnetic index and nothing has to be added to a list. Root CLAUDE.md
  § skill carries the rule.
- **2026-09-17, from [1436](1436-k-is-the-wavevector-everywhere-else.md):
  `k` is free for the propagation vector.** The earlier note here warned that
  `scattering.py`, `structure_factor.py` and `dispersion.py` all spent `k` on
  sinθ/λ, in the same subpackage `crystallography/magnetic/` lives in, and
  asked this WP to spell the propagation vector out rather than add a second
  bare `k`. 1436 has landed: that quantity is `stol` in python and `s` in
  equations throughout, following Waasmaier & Kirfel and the IUCr core
  dictionary, and a tree-wide sweep found no line left pairing a bare `k` with
  sinθ/λ in `src/`, `tests/`, `examples/` or the manual. **So name the
  propagation vector `k` and add no qualifier.** Root CLAUDE.md § Conventions
  carries the rule that keeps it free. The same note is in 1326, 1327, 1328 and 1329.

- **2026-10-11, from the issue triage (#565, in PR #853): part 4 of 5 is
  open.** PR #853 (the reporter's, created 2026-10-09) carries the
  span-containment certificate, containment transfers (item 5) and the
  sign-free fit transfer (item 6): `Containment` and `Transfer` records,
  `Witness.interior` and `margin`, and `span`, `containment` and `transfer` in
  `RELATION_CERTIFICATES`. Part 5 (the consistency rule, `merged_classes`) has
  not started. Checked against the tree at 7d9be3cb: `RELATION_CERTIFICATES`
  (`isotropy.py:1442`) has five members and `merged_classes` is absent. Parts
  1-3 merged as #582, #772 and #809. #455's cubic residue rides parts 4-5, so
  #455 can close with #565.

- **2026-10-11, from the issue triage (#390): half of the accepted acceptance
  wording is not on the tree.** The descent audit's ΔBIC note meets the first
  half. The second half, "the report says the secondary order parameter is
  unsupported rather than absent", appears nowhere. Checked against the tree at
  7d9be3cb: `margin` (`strategy/magnetic.py:556`), `_descend` (`:1131`),
  `_tie_lattice_lines` (`:1225`) and `SEED_TILT` (`moments.py:186`) are on
  `main`; "secondary order" and "unsupported rather" match nothing in
  `strategy/magnetic.py` or `docs/manual/using`, and the audit is in neither
  the skill nor the manual. `_maximal_subgroups` is maximal only among the
  classes enumerated at the winner's k; WP-1919 generates the full set. Two
  more gaps in § Tasks: no box for #384 part 1 (`magnetic_candidates` on the
  FitReport) or for #458's recipe (the `nuclear_reference=` seam, alternation
  with a stopping rule, the plan, the scale diagnostic), though Inherited
  entries decide both.

- **2026-10-11, from the issue triage (#820): the reporter's comment of
  2026-10-08 08:09 asks a gate question.** (1) The pair-class test failed on
  Linux from the day #743 added it, with no regression window over 13 runs:
  class 0's ρ(Mn1, Mn2) is −0.498 on Linux and −0.962 on macOS, either side of
  `MOMENT_PAIR_RHO_MIN` = 0.95. #829 dropped the count and #849 moved the
  naming check onto the 150 K solution. (2) In the 150 K test the lead pair's
  sum/esd is 2.9994σ on Linux and 2.9917σ on macOS against a 3σ gate, and the
  docstring's 0.59 ± 0.26 (2.3σ) and ΔBIC −37.3 are stale. The verdict does
  not depend on the gate (both eligible classes at ΔBIC −42 and −45). Only
  the two asserts on `supported` and `pair_supported` sit on the edge. The
  reporter's option (a): keep the gate, assert the verdict, ΔBIC ≤ 0,
  convergence and bands on the pair (sum 0.5-0.7, esd 0.2-0.35 μ_B), and drop
  or soften those two lines. Open for the maintainer: does a pair at 3.0σ
  count as support? Checked against the tree at 7d9be3cb: the docstring
  numbers are still at `tests/test_magnetic_solve_acceptance.py:73-77` and the
  asserts at `:96` and `:99`. Not re-run (about 400 s). The 2026-10-10 Linux
  nightly (`32a2b473`) passed it; its one failure was #865.

- **Decided 2026-10-11 (#820): option (a) for the 150 K acceptance test.** The
  package keeps its 3σ support rule. The test asserts the verdict, ΔBIC ≤ 0,
  convergence, and bands on the lead pair (sum 0.5-0.7 μ_B, esd
  0.2-0.35 μ_B). It drops the two asserts on `supported` and
  `pair_supported` (`tests/test_magnetic_solve_acceptance.py:96`, `:99`),
  which sit within 0.3 % of the gate on both platforms. The stale docstring
  numbers at `:73-77` are corrected in the same change. The gate's own
  logic is tested separately, on constructed pairs well clear of 3σ either
  side. This follows `tests/CLAUDE.md` § Budgets in tests: an assertion
  within its measured cross-platform spread of a threshold senses where the
  solver stopped.
- **2026-10-13, from the issue triage (#724): the reporter's answers match
  the 2026-10-06 decision except where the cell is held.** Posted 2026-10-12:
  refine the child cell on 1419's metric subspace once it exists, and until
  then hold it only on the fallback route (`nuclear_group="magnetic"`), never
  on `"parent"`; tie Biso per parent site on both routes, and give the
  reference the same treatment. Checked against the tree at c3d0367:
  `solve_magnetic(tie_to_parent=True)` holds the cell whenever
  `_parent_site_ties` is non-empty (`strategy/magnetic.py:1483`, `:2290`,
  `:2343`), whatever the route. On `test_solve_tie_to_parent.py`'s fixture
  (P 4/m m m, k = (0, 0, ½)) with `nuclear_group="parent"` the child carries
  3 atoms against the parent's 2 and one tie, so the cell is held on the
  parent route too. Gating the hold on the route is the maintainer's call,
  beside the open question of the default. *Decided 2026-10-13 (the
  maintainer, through the issue triage):* gate it on the route. Under
  `tie_to_parent=True` the child cell is held only on the fallback route
  (`nuclear_group="magnetic"`) and refines on `"parent"`, until WP-1419's
  metric subspace replaces the hold; Biso stays tied per parent site on both
  routes, and the reference fit takes the same treatment. The default is not
  decided by this.
- **2026-10-13, from the issue triage (#820): option (a) is ready on the
  reporter's fork, and main moved under it again.** Posted 2026-10-12 17:11Z:
  on `edad5b5a` there was no pair left to put the bands on (class 1 converged
  to zero moduli with esds ~10⁵, class 3 stopped at `max_iter`), so they
  asked before opening the PR (fork commit `4505703f`). Checked at c3d0367
  (Linux x86-64): `test_the_150k_pattern_has_nothing_to_solve` passes (59 s).
  After the LM merges since `edad5b5a` (#918, #923, WP-1953) class 3
  converges (ΔBIC −40.8) and folds a pair, `MOMENT_PAIR_DEGENERATE` at
  0.518 ± 0.250 μ_B (2.1σ), while class 1 converges at zero moduli (esds 873
  and 2.5e4) with no pair, which the test's docstring has expected since
  WP-1938; a modulus at zero has no gradient, intensity going as m². The
  docstring's "class 3 stops short" is stale on Linux. The bands for option
  (a) should be re-derived from the class-3 pair, whose sum sits 0.018 inside
  the 0.5 edge, before the PR is taken.
- **2026-10-21, from [2019](2019-each-fast-leg-runs-what-only-it-can-see.md)
  (PR #1095): `test_magnetic_isotropy.py` is now the fast tier's largest
  file.** 968 of 5 487 worker-seconds over its 199 cases (`[dev]`, Linux
  x86-64, Python 3.12, `-n 4`, the whole tier at 39de013), its top cases
  77-98 s each. A CI shard takes a file whole (`tests/shards.py`), so this one
  file is a floor under whichever shard holds it, and 2019's per-push target
  (the slowest fast job at 15 min or less) depends on it. The
  fixture-or-faster-`analyse` choice this section already holds is the lever;
  2019 left the file alone as this WP's.

- **2026-10-26 issue triage: #1083, the winner's structure is reachable only
  privately or through a lossy magCIF round trip.** `MagneticTrial._structure`
  (`strategy/magnetic.py:426`) is the only carrier; the guide's route 2 reads
  the winner back. Checked against the tree at c0e32ab29 on the issue's
  synthetic k = (0,0,½) set (124.360 winner, `tie_to_parent=True`): the
  read-back has every moment `vary=False`, no modulus esd
  (`CIF_MAGNETIC_MAGNITUDE_ESD_NOT_STORED`), scale 1.0 against the trial's
  0.2507, and no anti-translation tie, so a next fit freeing `moment.dof*`
  gives each modulus 3.0022 ± 14 930 μ_B (the forbidden ferromagnetic
  combination is free and flat). The `vary=False` alone costs nothing to a plan
  that names `moment.dof*` (a plan replaces vary flags, WP-1208). Proposed by
  the reporter: a read-only `MagneticTrial.structure` returning a deep copy of
  the fitted structure, moments' `vary` as fitted, with
  `MagneticSolution.best.structure` the usual call; a `MagneticSolution.refinement(data)`
  carrying the solve's ties is the alternative, and it is the one that would
  also carry the ties (a `Structure` cannot; #1081's option 1 would make that
  moot by deriving them in the table). This is the access half of the
  § Tasks box the 2026-10-21 entry asks for (#458 in the package).

- **2026-10-26 issue triage: #1082, no preset refines the moment with the
  structure, and a fit under one never says the moment was held.** Checked
  against the tree at c0e32ab29: of the eight `PLAN_PRESETS`, only
  `magnetic_width` frees `moment.dof*`, and it frees no coordinate, Biso or
  cell. On #1081's synthetic k = (0,0,½) child with the moment started 20 %
  high (3.6 against 3.0 μ_B), `mccusker_default` and `mccusker_structural` both
  return it at 3.6 with no esd, no row in `result.parameters`, and no
  diagnostic about the moment; `mccusker_structural` fires `BISO_NEGATIVE`
  instead. Under `refine_sequential`, `SEQUENTIAL_MOMENT_HOLD` says "no verdict
  … because the modulus has no esd there", never that the plan freed none.
  Proposed by the reporter: (1) a `magnetic_structural` preset,
  `mccusker_structural`'s order with the moment staged as the solve stages it
  (moduli, then all moment DOFs, then cell, zero and profile, coordinates,
  Biso, the moments free throughout once released), with its `PLAN_INFO` row;
  (2) one plan-level sentence, in a single fit and in a series, where a plan
  frees no moment DOF on a structure that has one. The reporter recommends
  both, (2) as wording in `SEQUENTIAL_MOMENT_HOLD`'s explanation. This is the
  plan half of the #458 box above; a new preset is a new `_audit` default
  seat for the generality judge.

- **2026-10-26 issue triage: #1075 § 4, which site carries a cant is a χ² tie
  the esds call decided.** Not re-run; the reporter's measurement on
  `afce00a4`, on `test_stationary_moment_angle`'s two-site set: with Mn1 canted
  δ toward c, a start exactly on a puts the cant on Mn2 in 225 of 225 fits with
  δ ≥ 0.01, within Δχ² 0.07 of the tilted start's Mn1 answer, and in 206 of
  them each fit's esds exclude the other assignment at 2σ. A determination
  that reports one assignment with tight esds where the other fits as well is
  the confident wrong singleton the package's report rule forbids; the
  reporter reads it as an `exchanges` case for the identifiability report.

- 2026-10-26 issue triage: #455 closed. The reporter's re-run of the cubic `P n -3 m:1` case on main at 7472e200 gave one partition in 9 of 9 seed × basis runs, the condition this WP's 2026-10-15 note set. Checked against the tree at c0e32ab29.

- 2026-10-31, from the issue triage (issue #795): the reporter splits K1 under
  #1224's machinery-before-heuristics rule (2026-10-29). K1a is the machinery,
  and nothing in it ranks or chooses. It gives the candidate k's by stratum,
  with denominator, radius, strata and exclusion windows as required
  arguments. It scores any named k. It reports the shuffle null's full sample,
  with its threshold as a number. It adds the equivalents and
  `K_SEARCH_PARTNER`. K1b is the heuristic: `search_kvector` and its ranked
  result, the default radius, `K_SEARCH_AT_CHANCE` and the few-peaks floor,
  both nulls measured on one grid, and the validation arm. Decisions 1
  (placement) and 2 (rational grid now, or real k after N-W3) of the
  2026-10-08 entry gate K1a. Decision 3 (schema) concerns only K1b, and
  decision 4 changes neither. All four are still the maintainer's and
  unanswered. Checked against the tree at d87c8cc91: no `search_kvector`
  exists, and M-8 is unticked.

- 2026-10-31, from the issue triage (issue #1197): the BNS label of an
  enantiomorphic candidate named the mirror type. Fixed 2026-11-01 (PR #1296);
  the handover entry of that date holds the record.

## Non-goals

- Modulated and incommensurate structures (superspace): issue #258 holds the
  shared design and the v2+ fence holds the item.
- Time-of-flight, polarised neutrons, magnetic X-rays (1327's fences).
- Mode amplitudes as refinable DOFs (1419).
- A magnetic phase as a second phase; 1327's site-attribute shape stands.

## Tasks

- [x] M-6: irreps and decomposition, spgrep as oracle in the test suite
      only; the Pnma 4b/4c checks and the 230-group intertwiner test.
- [x] M-7: isotropy subgroups → operator lists, absences, powder-equivalence
      classes; ≥ 10 MAGNDATA parents recover their published group.
- [ ] M-8: the zone's special points and lines as a generator for 1326's
      arm (`generator=`, already pluggable), labelled.
      Scope (decision 4 of #795, ruled by the maintainer 2026-12-10): this WP
      takes K3 (real k, least-squares refinement, rational partners); K4
      (powder class over Fourier components), K6 (unknown parent) and K7 (a
      second k) are out of it.
- [ ] M-9: the verb, the ranking, the abstention, the magCIF per candidate;
      `capabilities()` feature flag; `help.py` entries.
- [ ] #458's recipe in the package, as the 2026-09-27 decisions and the
      2026-10-21 entry left it: the nuclear-reference seam, the alternation
      verb with its stopping rule, the opt-in plan and the scale-shift
      diagnostic. Names, defaults and diagnostics are Mike's (magnetic path).
      Added 2026-12-20 by the issue triage, which found the box the
      2026-10-21 entry asked for missing.
- [x] #2467: `solve_magnetic` refuses a `data` that is not the pattern the nuclear fit
      saw, and #2485: it keeps every phase of that fit in every trial and reference
      (2026-12-24 entry).
- [x] #2457, the words: both of the k step's reasons name an untested k = 0. Whether k = 0
      joins the tested k's stays open on the issue, on Mike's measurement.
- [ ] What the verdict says when a better-ranked propagation vector was passed over (#2712, § Inherited). Mike's.
- [ ] Manual Part 2: the projection operator, the return-vector phase, the
      powder-equivalence criterion, each with a *Source* line; Part 1 chapter
      under the magnetic one.
- [ ] Skill: the rows in `references/magnetic.md` (never the body); the
      1043-style abstention row.
- [ ] Tests, with obs/calc/diff PNGs to `tests/output/` for the M-9 fixtures.

## Acceptance

LaMnO₃ 50 K ranks A-type first of four with the class listed; Cr₂WO₆ 150 K
abstains with the k = 0 sentence; every shipped fixture is bit-identical with
no magnetic model declared.

```sh
.venv/bin/python -m pytest tests/test_magnetic_operators.py tests/test_magnetic_irreps.py tests/test_magnetic_isotropy.py -q
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
```

## References

- Issues #256, #257 (2026-09-03); PR #290 (M-5, landed 2026-09-10).
- Bertaut, E. F. (1968), *Acta Cryst.* A**24**, 217.
- Izyumov, Yu. A., Naish, V. E. & Ozerov, R. P. (1991), *Neutron Diffraction
  of Magnetic Materials*, Kluwer.
- Wills, A. S. (2000), *Physica B* **276–278**, 680 (SARAh).
- Bradley, C. J. & Cracknell, A. P. (1972), *The Mathematical Theory of
  Symmetry in Solids*, Oxford; Neto, N. (1973), *Acta Cryst.* A**29**, 464;
  Stokes, H. T., Campbell, B. J. & Cordes, R. (2013), *Acta Cryst.* A**69**,
  388 (ISO-IR).
- Stokes, H. T. & Hatch, D. M. (1988), *Isotropy Subgroups of the 230
  Crystallographic Space Groups*, World Scientific; Campbell, B. J., Stokes,
  H. T., Tanner, D. E. & Hatch, D. M. (2006), *J. Appl. Cryst.* **39**, 607
  (ISODISPLACE); Perez-Mato, J. M., Gallego, S. V., Tasci, E. S., Elcoro, L.,
  de la Flor, G. & Aroyo, M. I. (2015), *Annu. Rev. Mater. Res.* **45**, 217.
- Gallego, S. V. et al. (2012), *J. Appl. Cryst.* **45**, 1236 (MAGNEXT);
  Gallego, S. V. et al. (2016), *J. Appl. Cryst.* **49**, 1750 and 1941
  (MAGNDATA).
- Shirane, G. (1959), *Acta Cryst.* **12**, 282.
- Shinohara, K., Togo, A. & Tanaka, I. (2023), *Acta Cryst.* A**79**, 390;
  Shinohara, K. (2023), *JOSS* **8**, 5269 (spgrep, BSD-3).
- Hinuma, Y. et al. (2017), *Comput. Mater. Sci.* **128**, 140; Aroyo, M. I.
  et al. (2014), *Acta Cryst.* A**70**, 126 (k-point labels).
- The full register with DOIs is issue #256's comment of 2026-09-06.

## Handover log

### 2026-12-26 — PR #2646 merged, and joined to the label paths (docs, and one merge)

PR #2646 (a solve keeps every phase and every tie of the nuclear fit, #2485 and #2467) merged on 2026-12-26 as
`c2bc84f16d`. Its two entries are below. A ghostshift runner joined it to the change that names an atom by its label
(WP-2140), on branch `closing-1226`.

*Round 1* (2026-12-25, `f2e3b4a4d`) found the fix right and asked for three things. The printed left-out line named the
solved phase as another one at k ≠ 0. The four choices were Mike's and the entry left them to Yue. The entry misquoted
the ruling of 2026-12-05. Two points could follow: a `vary=True` variable that no stage frees refused every class in
turn, and a tied cell kept the lattice strain at zero in silence. All five are done.
*Round 2* (`c93e3ccaea`) asked for nothing before the merge. One point can follow: no test pins the index a second phase
takes when it shares the solved phase's name, because the test asks for a subset. `==` there would pin it.

*The join.* Three files conflicted as text: this one, `io/exporters.py` and `strategy/magnetic.py`. `strategy/tie_carry.py`
merged without a conflict and was wrong: it read an atom by its number, and it matched patterns with
`fnmatch.filter`, which folds case on Windows. It now goes through `rietx._atom_paths` and `fnmatchcase`.
*Gate* (Windows, Python 3.12, `[dev]`, another session on the machine): the magnetic solve, tie and atom-path files with
their slow rows, 20 files, 771 passed, 2 skipped, 2 xfailed. The merge that holds the join is `66a82ac72d`.

*Next.* #2585, a row the caller fixed with `set_vary`, which a k ≠ 0 trial still refines. #2457 stays open for Mike's
measurement. Whether a single-pattern fit should free a variable as a joint one does is asked of Yue.

### 2026-12-25 (2nd session) — a declared hump or extra peak bears on a moment (#1075)

On branch `magnetic-notes-1225`, with no PR yet. Agreed by Mike's session on #1075 (2026-12-25). Mike has not ruled
on it. The magnetic row of `rietx.purposes.PURPOSES` now lists `instrument.extra_components.*`, as the rows for phase
fractions and structures do.

*Measured* on Cr₂WO₆ at 4 K and 150 K and LaMnO₃ at 50 K (development data), Windows 11, each refitted with a hump, an
extra peak or both added by hand:

- Two codes change from a note to a warning under `deliverable="magnetic"`: `BOUND_HIT` and `FLOOR_HIT`, on the
  component's own height, area, width or shape.
- The same fits with no component read as before.
- An extra peak started at 11.5° on LaMnO₃'s magnetic (010) line takes the moment from 3.560(43) to 3.355(58) μ_B.
  `EXTRA_PEAK_ON_REFLECTION` stays a note, since its own level is `info`.

*Left out:* whether a distortion's `parent_cell.strain` belongs in the row. The reply on #1075 did not answer it. The
two findings a history step now keeps are in [WP-1990](1990-the-correlation-matrix-reaches-the-result.md).

### 2026-12-25 — the k step says when k = 0 went untested (#2457, words only)

Where residual peaks sit on nuclear lines and a stray peak sends the k step to the satellite
ranking, or to no candidate at all, the reason now ends: "A further 5 residual peak(s) sit on
nuclear lines: that is a nuclear misfit or a k = 0 structure, and k = 0 was not tested.
k=(0, 0, 0) tests it".

- *Done.* `_untested_k0` in `strategy/magnetic.py` writes it for both reasons. It is empty where no
  peak sits on a nuclear line, or where a caller's `generator=` put k = 0 among the k's handed on.
  The routes and the k's do not change. The test in `test_magnetic_k_trials.py` failed on both
  routes before the change.
- *Left alone.* The "nothing to solve" reason already names both readings. It does not name the call.
  Mike agreed the text for the other two only.
- *Next.* #2457 stays open for Mike's measurement.

### 2026-12-25 — a solve keeps every tie of the nuclear fit (issue #2623)

A tie declared on the nuclear fit now holds in every trial and in the nuclear reference. It was
dropped, so two ions sharing one position and one B each refined their own.

*Done.* `strategy/tie_carry.py` restates each tie on the child's rows. At k = 0 the rows are the
parent's. At k ≠ 0 a tie binds every child atom its parent atom becomes, a displacement goes
through P⁻¹·R into the child's own directions, the scale takes 1/|det P|², and a tied cell is
stated through the parent's (`parent_cell`). The child cannot state a tie on a microstrain or
displacement-tensor coefficient, on a displacement that becomes a mixture of its own directions, or
on the cell of a parent whose group has no name, nor a formula on a cell length. Such a tie is
refused by name before any fit (`TieNotCarried`, a `ValueError`) where one of its rows can move. `why_it_moves` answers that for
the check and for the message: a stage that names the row, or a variable or row it follows, or a
`vary=True`. Where nothing moves them the rows keep the nuclear fit's values, so the tie holds; the
solve goes on and a caveat names the tie. A `JointRefinement` is refused by name.

Without a caller's plan, a stage also frees the named variables that drive the rows it names: held,
a tied scale kept the nuclear fit's value and 3.0 μ_B read 2.942(7). The left-out comparison names
the phase of each line (`ReflectionDifference.phase`), now that an impurity can be in the models.
A released start takes the variables of the one-site fit it starts from, with its structure: from
the nuclear fit's values, a coordinate tied to a variable moved off it, by 0.003 at most seen. The
descent audit's refit takes the winner's variables and coordinates the same way. A plan that names
the magnetic phase's cell by its index reaches the parent's cell of a tied child. A trial continued
after a budget stop keeps fixed what the plan's `turn_off` fixed by its end; it freed that again.

*Four choices, settled by Claude on Mike's behalf, 2026-12-25: yes to all four.* They are on the
magnetic path (#1075). The 2026-12-05 ruling (`docs/rulings.md`) is that a parameter a person or an
agent fixed is never freed later by the package. It says nothing about ties. That a solve keeps the
ties a caller declared is our extension of it, and these four go with it:

1. A tie that could break refuses the whole solve, where one could drop it with a caveat.
2. A tie the magnetic cell cannot state is kept, with a caveat, where nothing moves its rows. The
   numbers are then those of the solve told of no tie, and the tie holds in them.
3. A tie on an atom that splits binds every atom it becomes, as a bound on the parent does.
4. The built-in plan frees a named variable that drives a row it refines, as a joint fit does
   (`joint.py`, `docs/docs/guides/formula.md`). A single-pattern fit does not: there no preset plan
   frees a variable and `VARIABLE_NOT_FREED` warns (2026-11-19, WP-2101). Followed here, that gives
   a wrong number: a scale tied to a variable keeps the nuclear fit's value, which took up magnetic
   intensity, and a planted 3.0 μ_B read 2.942(7) with "solved" beside it. Whether the single fit
   should follow the joint one is Yue's, and nothing here waits for it. *Measured,* 480 synthetic
   solves in which the variable also drives a coordinate, an occupancy or a width no stage names,
   with 3, 0.5 and no μ_B planted (medians of five noise draws). Freed, 3 μ_B reads 3.000 to 3.001
   (esd 0.001) from any start. Fixed, it reads the same from the right start, 2.889 to 2.965 from
   the value the nuclear fit refined, 2.963 to 2.977 from one 2 % off and 2.879 to 2.905 from one 10
   % off, all "solved"; 0.5 μ_B is not found in two of the four cases at 10 %. Neither finds a
   moment where there is none. In 120 more the pattern broke the tie (a coordinate off by 0.002):
   freed read 2.989(2), seven esds low, fixed at the right value 3.009(6) and at the nuclear fit's
   2.940(18).
   Two refiners might want otherwise. One left a variable fixed on purpose, such as one of the two
   in a product: `set_vary("vars.X", False)` says so, and the solve keeps it. The other has a
   variable that also drives a row no built-in stage names, a coordinate for example, and that row
   moves too. A caveat names each variable the plan freed and what moved with it.

*Checked.* The carried rows against the builder: a parent whose tied rows are moved together, then
restated, equals the child moved through its own ties, to 1e-9, on both nuclear routes. A tie left
unstated gives the numbers of the same solve told of no tie, and its rows equal the nuclear fit's in
every trial and reference, to 1e-12. 2000 random sets of ties, plans and settings on three parents,
their free rows moved at random: no tie broke in the 1037 let through. 252 were refused, and
letting them through broke a tie in 240; 6 had a class that cannot be stated, and 6 would have held.
The draws include a wavelength freed after the cell is fixed again. A rule that asked for all freed
rows together missed that, since a free cell keeps λ from being a column: 29 ties broke.

*Open.* Two atoms on one position cannot be stated at k ≠ 0 at all (#1832), so a tie between them
is reached at k = 0 only. A plain row set `vary=True` that no stage names still refuses every class
in turn, as on `main` before.

*After Yue's review of PR #2646, same day.* At k ≠ 0 the printed left-out line named the solved
phase as if it were another one, since a supercell has a name of its own; `ReflectionDifference.phase`
now gives the nuclear fit's name. A variable set `vary=True` that no stage frees is one error before
any class is built, where every class refused it in turn. Under `nuclear_group="magnetic"` a tie on
the cell leaves the lattice strain a class's own symmetry allows at zero; the docstring and a caveat
say so, and a plan that names `phases.N.parent_cell.strain.*` refines it. A fit's result in place of
the `Refinement` is a `TypeError`.

*Audit.* One row added, `strategy.tie_carry._ROUNDING`, tier 1. The approved row
`SOLVE_B_TIED_PER_PARENT_SITE` said the child's cell is always held. Its evidence now says that a
cell length the nuclear fit ties to a row that refines follows that tie, with any length the
parent's symmetry sets equal to it, and that the rest of the cell stays held. The test covers the
doubled cell on both routes. The row's value and tier are as they were. Its date is 2026-12-25, the
day the text was settled with the four choices.

*Next.* #2585, a row the caller fixed with `set_vary`, which a k ≠ 0 trial still refines.

### 2026-12-24 — a solve keeps every phase of the nuclear fit, and refuses another pattern (issues #2485 and #2467)

A nuclear fit with a sample can or an impurity in it can now be solved. The other phases stay in
every trial and in the nuclear reference, so their peaks no longer read as misfit that hides a
small moment. A pattern that is not the one the nuclear fit used is refused before any fit runs.

*Done, #2485.* `_with_phase` builds every trial and reference structure: the magnetic phase
restated in its group, every other phase kept at its own index and refined as the plan says.
ΔBIC charges, and the solution reports, the solved phase's moments only. `tie_to_parent` holds
that phase's cell and no other's. Ties: the 2026-12-25 entry. A phase that declares its own `intensities` is carried so. A Le Bail or Pawley fit of several phases, and
a magnetic phase that declares free intensities, are refused by name. Each class's magCIF holds
the magnetic phase alone, since a magCIF states one structure.

*Done, #2467.* One `ValueError` compares the fitted channels and their counts, exactly. It names
the 2θ ranges that differ and `data.excluded_regions` where only those left out do, and says to
refit the nuclear model over the pattern and solve. σ is not compared.

*Measured,* on synthetic patterns only. #2485's own script: solved at ΔBIC 361, 0.304(3) μ_B for
a true 0.3, the reference's GoF 3.00 against the nuclear fit's 3.00 (10.49 before). The reporter's
240 two-phase patterns (eight impurities at 10 and 30 % of the strongest peak, five moments from 0
to 1 μ_B, three seeds): all 192 with a moment solve on the true class, and none of the 48 without
one has a supported class. With one phase, seven solves (k = 0, k = (0, 0, ½), two sites, no
moment, tied cells, a caller's plan) are identical to the last digit, printed table included.

*Decided,* both left to Mike by the two issues. (1) The other phases refine in each trial, under
the stages the reference runs. Held at the nuclear fit's values instead, the same 240 patterns
and 40 more with the magnetic phase second give the same verdict every time. For the true class,
ΔBIC moves by at most 20 (of 726) and the moment by at most 0.84 esd. Refined is kept because the
trial then differs from its reference by the moment alone, whatever stages the plan names. (2)
Another pattern is refused, not refitted, since the nuclear model is the caller's to accept
before a moment is read against it. Both are Rule 1's first kind.

*Limits.* A k ≠ 0 trial still refuses an anisotropic displacement block on the solved phase
(`magnetic_supercell`). A fit holds a phase it finds no support for, so a trace phase can be held
in a trial and refined in the reference, or the reverse; a caveat names the rows. No pattern
where a carried phase's peaks all lie under the magnetic phase's was tried.

*Next:* the three-word support row, a separate change on the same verb.

### 2026-12-24 (3rd session) — a mixed position's direction lines are tested, and the Status names #1692 again (PR #2638)

Two small things left by PR #1725's merge (a ghostshift runner). Where two magnetic atoms share a
position, a test now checks that the report names the direction of the atom it tested. Nothing was
wrong there on a single fit. A joint fit has a wrong sentence, filed under `### Inherited`.

- *Done.* The Status line lists #1692's moment per position again. The branch of #1725 lost it when it
  merged `main` on 2026-12-23 (`77bd307b7`). #1692 is open and is Mike's to close.
- *Done.* Two tests in `tests/test_unnamed_group_report.py`, each run with either atom as the tested
  one. The first gives the atoms different directions, lets one atom's angles leave the covariance,
  and reads that atom's own direction in the parent's frame. The second reads the flat-rotation sentence
  of a mixed position's row, the combination #1725's last merge settled by hand with no test. Three
  planted errors each fail them: the direction read from atom 0, the axis in crystal axes, and the
  sentence on every row.
- *Checked by whole fits, not kept as tests* (30 to 61 s each). Ni/Co on the NiO child, one atom fixed on
  [1 1 1] and the other free, both ways round: the finding names the free atom and [1, 1, 1] of the
  parent. With one atom's polar angle free and no azimuth, the flat-rotation sentence is on that atom's
  row alone.
- *Next.* Mike's two follow-ups on #1692, and the joint fit's sentence.

### 2026-12-24 (2nd session) — the k-search states its chance level in the manual, and its records say what was measured (PR #2605)

A reader can now see how the search for a propagation vector turns a match into a chance level,
with the equations and their sources. Two records were wrong or silent. One said that a default
search is never cut short, and in some unusual space-group settings it is. The other did not say
that no smaller match radius had been tried. No ranking and no default changed. These are the
follow-ups the entry below lists (a ghostshift runner).

- *Done.* The Theory page `propagation-vector-search.md` holds the score, Boole's bound, the
  adjusted p and the one-sided Kolmogorov-Smirnov crowding test. It covers K1a's score as well,
  as round 1 of the review asked. `kgrid_bound` and `ksearch.py` cite Boole (1854).
- *Done, in the records.* The `K_SEARCH_BUDGET_K` comment and row, and the `budget` default's row,
  name the settings a default search cuts and `budget="full"` as the way out. The radius row says
  that no factor below 0.25 was measured, and that the P2₁/c cell decides the choice. Two
  docstrings named one measured cell where three were measured.
- *Done, in the validation record.* The search is now a feature of its own in `rietx.features`,
  `propagation_vector_search`, since the new page's headings need an owner. Four of its unit
  tests verify it. Its state is *not yet validated*: every measured cell is synthetic.
- *Done, in the refusals.* `kgrid_bound` refuses a `weighting` through `check_choice`, as round 1
  asked of `search_kvector`. `search_kvector` names `exclude` when its shape is wrong. It raised
  numpy's reshape error.
- *Measured* (Windows 11, Python 3.12, `[dev]`): the 1/64 grid holds 262 147 k in `C -1` and in
  `I -1`, 266 305 in `F 1 2/m 1` and 524 291 in `F -1`, as the review counted. A default search
  of four made-up peaks in `C -1` was cut at 139 271 k, said so, and took 363 s beside two test
  runs. The gates are the WP-1993 entry's of the same day. The audit, help, skill, manual,
  silence and API-choice files gave 777 passed, 1 skipped and 2 failed. The 2 are the manual tests below, and the manual
  and audit files then gave 107 passed.
- *Not done.* Round 4 suggested that the help texts of `K_SEARCH_UNCONFIRMED` and
  `K_SEARCH_AT_CHANCE` name the three synthetic cells. Design rule 2 keeps a validation verdict
  out of help entries (ruled 2026-10-27), so they stay as they are.
- *Reviewed.* `/code-review high` found two failing manual tests, both fixed. The citation check
  refused any year before 1900. The References page went 237 characters over its 50 000 cap with
  four new entries, so the 1933 and 1948 papers stay in the `ksearch.py` docstring alone. That
  page has little room for the next citation and will need a split.
- *Generality* (the judge, on the three changed rows). `K_SEARCH_BUDGET_K` **holds**: the counts
  are right and a default search there is cut; it asked that the row not lose the caveat that no
  search was run in such a setting, and one has now been run. `K_SEARCH_RADIUS_FWHM` **holds**:
  the sentence claims less than before; "decides the choice" is the review's reading and not
  Mike's, so the row now says the cell carries most of the evidence. `search_kvector:budget` was
  **weak** on one clause: the four settings read as the whole list, and `C 1` and `F 1` are as
  large (counted here). The rows now give them as examples. Mike's dated approvals stand, since
  no tier or value moved.
- *Mike's, still open.* Whether the default grid holds the thirds, and whether the nuclear windows
  get a width constant of their own.
- *Next.* K2, which passes the search the residue of a fit, then K3. M-8 stays unticked until both
  are in.

### 2026-12-24 — a search ranks propagation vectors against the peaks a nuclear model leaves (K1b, PR #1912)

Someone with a neutron pattern whose nuclear model leaves peaks unexplained can now ask which
magnetic propagation vectors would explain them. The answer is a ranked list. Each row says how
likely a match that good would be by accident. The search never picks one, because peak positions
alone cannot confirm a propagation vector: a refinement does that. Michael Gaultois's PR #1912
merged on 2026-12-24 through #2598. Entry from that merge round, docs only (PR #2600).

- *Done.* `rietx.indexing.ksearch.search_kvector` scores the 1/64 grid and returns a
  `KSearchResult` ranked by adjusted p under Boole's bound. `best_or_none()` is `None` on every
  call and `withheld` says why. The design and the simulated arms are in the 2026-11-25 entry, and
  the chosen values in the 2026-12-09 entry.
- *Changed since those entries.* The budget is a count of k (`K_SEARCH_BUDGET_K`, 137 312), so one
  input gives one answer on a loaded machine. A search whose windows leave no peak returns at once
  with `K_SEARCH_NO_PEAKS_KEPT`. A cleared row comes with `K_SEARCH_UNCONFIRMED`.
- *What a reader can trip on.* The default grid holds no k with a third in it, and (⅓ ⅓ 0) is one.
  The warnings name the search that holds them, `strata=kgrid_strata(group, denominator=48)`.
- *Measured, by the last review* (Windows 11, Python 3.12, `[dev,jax]`, at `c9056683c`): the
  k-search and k-vector files, slow rows included, with the audit, help, skill, manual and schema
  files, 1119 passed, 1 skipped.
- *Mike's to decide, neither blocking.* Whether the default grid should hold the thirds. Whether
  the nuclear windows get a width constant of their own or go on reading `RESOLUTION_FWHM`.
- *Follow-ups from the review, not done.* The `K_SEARCH_BUDGET_K` audit row says that non-standard
  settings' grids were not counted, and the constant's comment says that a default search is never
  cut. The docstring gives those grids: `C -1` has 262 147 k and `F -1` 524 291, so a default
  search there is cut. The radius row should say that no factor below 0.25 was measured. Boole's
  inequality needs its citation, and the adjusted p and the crowding statistic need a Theory
  equation.
- *Next.* Those follow-ups, in one PR. Then K2, which passes the search the residue of a fit, and
  K3, real k, which Mike proposed on 2026-12-17 (#795) to split into its machinery and its ranking.
  M-8 stays unticked until both are in.

### 2026-12-23 — a solve says how far its rival models differ in the channels a fit left out (PR #2546, issue #2542)

A cut can hold the line that decides between two magnetic models. After a solve on a cut
pattern, a user now reads for each rival how far its calculated pattern is from the leading
one's, in the channels left out and in those fitted, with the lines that differ most
(`MagneticTrial.from_leader`). No rank, ΔBIC or verdict moves.

*Measured.* LaMnO₃ at 50 K (BT-1, public), Pnma against Pn′ma′: with the tutorial's deciding
pair also cut, 32.8–35.0°, the sum is 3427 left out and 723 fitted; with the same width cut
beside it, 77 and 3898. σ in a cut comes from the fitted channels. With 4° windows hidden on
five public patterns (two BT-1, two HB-2A, one 11-BM), the median of the file's σ² over that
rule's was 0.98–1.01.

*Ruled by Mike,* 2026-12-23: the names `RivalDifference` and `ReflectionDifference` stay.

*Left.* No number where no class is eligible to lead, and runner-up propagation vectors are not
compared. A declared hump, a measured blank's line or a background of only a few counts makes
the sum too large.

### 2026-12-23 — round 7 on #1725: an untested position is not called unmagnetised, and the position interval's refit moves (PR #1725)

`solve_magnetic` no longer says a result looks like an unmagnetised pattern when a mixed position
was not tested. Merging main brought in #2511's Jacobian column for a moment variable set by a
formula. The position interval is refitted through such formulas, so until then its refits barely
moved. On the on-axis Fe/Cr test fixture the interval's upper end goes from 1.005 to 1.012 μ_B, and
its "fit is at its minimum" flag now reads false: the profile finds χ² 0.29 below the fit, on
Linux. No support verdict moved, because the zero-moment refit uses plain ties.

### 2026-12-23 — the solve says how far apart its starts stopped (PR #2231, issue #1424)

A user of `solve_magnetic` whose starts stopped at different moment sizes that fit equally well
now gets a warning, `MOMENT_MINIMA_TIED`, with every such place, its esds and the range each
modulus spans. Before, the printed solution said 3.501 ± 0.002 for a site that could equally be 0.70.

*Measured* on synthetic two-site P n m a sets. Without added misfit the warning fires on 203 of 204
unequal pairs and on none of 36 equal ones. Over ten misfit levels (1520 solves, median f² per level
2.2 to 25.9) it fires on 99 of 240 pairs 0.05 μ_B apart, 199 of 240 pairs 0.10 apart and 234 of 240
pairs 0.20 apart. It fires on 6 of 800 equal pairs, all from one of 40 background shapes.

*Tried and dropped:* counting two places as one assignment where a refit with the moduli halfway
between them is accepted. At N/f² it is accepted on 127 of the 298 exchanges 0.05 or 0.10 μ_B wide, so it would have
hidden them. Read at N it keeps 294 of the 298, but the rise then understates the scatter of (m_a − m_b)² two- to
threefold under a strong background or intensity misfit.

*Ruled by Mike,* 2026-12-23, on PR #2231: parent sites are counted, every pair of places is tested, the gap is
read at the class's own N/f², and only classes in play are judged. The range replaces a count of assignments.

*Left:* an exchange between two atoms the magnetic cell splits from one parent site is not reported.
The rates are untested beyond the synthetic sets.

### 2026-12-23 — a class the parent's group cannot state is ranked on the parent's nuclear model (PR #2327, part of #724)

At a k where the parent's group cannot state a class, for example one that lowers the crystal
class, `solve_magnetic` now ranks that class on the parent's nuclear model without being asked:
the child's cell stays where the parent's cell puts it, and the copies of one parent atom share
one Biso, in the trial and in its nuclear reference. Two moments whose sizes the pattern cannot
separate are reported as one measured quadrature sum, also when neither size has an esd. The
solve abstains more often in return: where a class and a P-1 class nested in it fit equally well,
it names neither.

*Done.* The hold covers every row that moves the child's cell, the lattice strains included, so a
caller's plan cannot free it; the caveat names such an entry as held, tied or fixed.
`SOLVE_B_TIED_PER_PARENT_SITE` records the hold and says how to rank the child untied
(`nuclear_group="magnetic"`). `_pair_degenerate_moments` pairs two moduli without esds when their
sum is estimable, whatever their ρ, and the message gives the value each would have if the two
were equal, as a condition. Report thresholds 1.33.

*Measured,* on development data, CW neutron only. Ba₂FeSbSe₅ at 1.5 K (LLB G4.1): 11.55 is solved
with and without the hold. The two Fe orbits read 5.65 and 0.01 μ_B before, with child Biso from
−14 to +20 Å². Held, they fold into one pair with a quadrature sum of 5.44(18) μ_B, and Biso runs
from 0.02 to 2.0 Å². On synthetic trirutile at k = (0, ½, ½) no planted truth is solved wrong: a
P-1 truth of 3.2 and 3.6 μ_B is solved, with equal and with unequal Biso. One of 1.1 and 1.2 μ_B,
and one with a P-1 strain of the cell, abstain. Three planted 12.64 truths that were solved
without the hold now abstain.

*Ruled by Mike:* the hold is a provisional heuristic at tier 3 (2026-12-17), re-validated when
children of several irreps (WP-2069) and multi-k children land and when `tie_to_parent`'s default
is settled. The per-site number is stated only as a condition (2026-12-23).

*Open.* At a k where some classes take the parent route and some do not, the first keep a free
cell and free Biso unless `tie_to_parent=True`; that goes with the default's four steps (#724,
2026-12-20 above). The 2026-10-13 decision on a parent-route child's cell under
`tie_to_parent=True` is not built.

*Next:* unchanged from 2026-12-20.

### 2026-12-23 — a plan that frees a moment's variable is not told its moment is held, and a decimal k has one reading (PR #2543, issues #2510 and #1851)

A user who ties a moment to a named variable and refines the variable is no longer warned that
the moment is held. A propagation vector typed as 0.3354 gets the same answer as a number and as
a string: a refusal that says to write 1677/5000. The rest of this pull request is in
[1343](1343-the-moment-pays-for-the-width.md)'s entry of the same date.

*Done, #2510.* `_held_moment_diagnostics` asks which rows the freed columns move
(`ParameterTable.entry_reach`), and a formula-set moment is one of the rows it asks about. Where
the plan leaves the variable out, the suggestion names it, since the moment glob frees nothing
there. A moment whose variable the caller holds is the caller's, and says nothing.

*Done, #1851,* option (b2) of Mike's ruling of 2026-12-15. A ratio is exact at any denominator. A
decimal is read as a rational of denominator ≤ 64 within `K_FLOAT_TOL`, whether a float or a
string, and is refused otherwise. `Fraction(0.3354)` is refused by name in
`satellite_reflections` and `satellite_d_spacings`, through `_check_code_width`.
`check_candidate_denominators` no longer refuses a generator's 1/97, because the ruling says the
bound "is not a commensurate fence on a ratio". `kgrid_strata` still takes no step finer than 1/64;
that is a limit on the search, and only its message changed.

*Ruled by Mike,* 2026-12-23, on [#1075](https://github.com/yue-here/rietx/issues/1075#issuecomment-7984006339):
a generator's 1/97 is accepted, because the bound says how a decimal is read and does not limit a
ratio. The k-grid step stays capped at 1/64. The `K_MAX_DENOMINATOR` audit row carries that date.

*For Mike, not blocking.* The sentence added to the `PLAN_FREES_NO_MOMENT` suggestion is new
wording on the magnetic path.

*Checks:* in 1343's entry of the same date.

*Next:* unchanged from 2026-12-20.

### 2026-12-22 — #1725's position verdict is a zero-moment refit, not `moment_supported` (PR #1725)

The entry of 2026-11-20 below says a co-sited position "is tested by the unchanged
`moment_supported` with no new constant". The refit replaced that, and no later entry said so.
A position's verdict is now `report.magnetic.position_supported`: whether the data χ² rises by more
than `COSITED_SUPPORT_DELTA_CHI2` (9, `MOMENT_SUPPORT_SIGMA` squared, in units of χ²_red·f²) when
the position's |Σ occ·m| is held at zero and everything else is refitted. The constant has its own
audit row, and Mike ruled the cut on #1725 on 2026-12-10. `moment_supported` and the esd ratio still
judge a single site. The rest of the 2026-11-20 entry stands: the position's |Σ occ·m| and its esd
from the covariance, the row notes, and the skipped quadrature fold. Found in Yue's round 6 of #1725.

### 2026-12-20 — a Farkas dual ascent that overflows no longer stops `analyse` (PR #2259, issue #2256)

`isotropy.analyse` raised a `ValueError` from inside #565's powder-equivalence certificates
on one input: `P n m a` 4c a hair off its special position, (1e-6, ¼, ½ − 2e-6), at k = 0
and d_min 1.5 Å. `_farkas_dual`'s BFGS ascent overflowed to a NaN optimum and maximiser.
The floor test `dual < FARKAS_FLOOR` is false for NaN, so the NaN maximiser reached the
minimum-norm solve. That solve then passed `None` to `np.einsum`. Mike's PR #2259 adds two
guards. A non-finite optimum or maximiser now gives no certificate from that draw, as a
kernel residual above `INTENSITY_RTOL` already did, and the draw goes on to its other
restarts. A minimum-norm step that starts where M(y) has no Cholesky factor ends the solve,
and the caller's checks refuse the point. Both fire only where the old code raised, so no
certificate issued before the fix changes.

*Done.* PR #2259 (head `2f5765511`) merged on 2026-12-19 as `b3117c53d` and closed
issue #2256. It adds three tests to `tests/test_magnetic_isotropy.py`, each failing on main before
the fix, and the release note `docs/releases/unreleased/issue2256.magnetic-structures.md`.
No task box moves, so the WP stays 🔄 and its Status line is unchanged. A ghostshift runner
wrote this entry in the close-only PR #2427, from the PR and its merge review. Nothing was
re-run for it.

*Checked in the merge review* (a ghostshift runner, 2026-12-19; Windows 11, Python 3.12
`[dev]` without jax, merged onto main `7bc07e112`). With main's `isotropy.py`, all three new
tests fail with #2256's `ValueError`. From `_farkas_certificate` the second guard cannot
fire: the dual has cleared `FARKAS_FLOOR`, so the start is strictly feasible. It fires on a
direct call from an infeasible start, as the third test makes. Fast: 18 857 passed, 607
skipped, 31 xfailed. Slow: 1027 passed, 1 failed, 32 skipped, 18 xfailed, 1 xpassed. The
failure is `test_distortion_block_machinery.py::…covariance[16]`, which is Windows-only and
fails with the same number on main. `tests.audit_delta` changed no row, and
`tests.reader_output` exited 0. The review text is not posted on the PR.

*Open, for Mike to take or leave.* (1) #2256 left one question out of scope. When a
certificate exists the dual is unbounded, so the ascent can diverge on a pair that has one.
Rescaling the ascent would change when a proof is printed. (2) On #2256's input `analyse`
still emits 34 scipy `RuntimeWarning`s of four kinds from inside BFGS. The merge review
noted that an `np.errstate` around the ascent would silence them, and that a rescale might
remove the overflow itself.

*Next:* unchanged. K1b is Mike's open PR #1912; M-9's `help.py` entries, Part 2 and the
M-9 PNGs remain.

### 2026-12-11 — #1725's stored-field call given to Mike (a ruling recorded, docs only)

PR #1725 now reads a co-sited position's moment support on a zero-moment refit. On that
position's modulus row it puts the profile interval on |M| into the existing
`RefinedParameter.interval` field rather than a new one, noted in `docs/contracts/schema.md`.
A stored field's meaning is Yue's under the 2026-11-04 split. Asked, **Yue gave the call to
Mike, 2026-12-11: "give call to mike"**. It covers this field on this PR. It does not move
stored formats in general to Mike. Mike's four rulings asked on #1725 on 2026-12-10 (reach,
pointer, this field, single sites) are his.

### 2026-12-09 — K1b's tier-3 rows dated, and five chosen values tagged (PR #1912)

Mike approved nine of the eleven tier-3 rows of Yue's review item 3 on 2026-12-09:
`K_SEARCH_AT_CHANCE`, `K_SEARCH_CROWDED`, `K_SEARCH_UNCONFIRMED`, `K_SEARCH_PARTNER_TOL`,
`K_SEARCH_PARTNER_STEPS` and the `exclude`, `band_deg`, `alpha` and `weighting` defaults of
`search_kvector`. The `radius` and `budget` rows were Mike's to decide (Yue's round 2): on
2026-12-15 he gave the radius a constant of its own, `K_SEARCH_RADIUS_FWHM` = 0.25 (dated), and
made the budget a count of k scored, whose value, `K_SEARCH_BUDGET_K` = 137 312, he dated on
2026-12-17 (provisional). The evidence of the four measured rows now quotes a pre-registered
re-measure on synthetic lists of three cells (Pnma, R-3c and P2₁/c, 20 seeds per planted arm,
60 per random arm, at `b6026907f`).

The chosen values, each tagged in `ksearch.py`, and what each was chosen over:

- `band_deg` 5 over 1 and 20. Band 1 failed to clear a clean planted list on each cell and band
  20 on P2₁/c. Band 5 is the only one of the three that cleared all six planted arms.
- `alpha` 0.01 over any other level. It is a stated convention, not a measurement, and every
  row carries its adjusted p, so another level is a re-reading.
- `K_SEARCH_PARTNER_TOL` 0.08 over 0.04 and 0.16. The ties were identical at all three. No
  confusable partner appeared above a deviation of 0.01 on any cell family, so 0.08 is not
  tested from above.
- `K_SEARCH_PARTNER_STEPS` 4 over 6 and 8. Neither added a tie absent at 4 on any of the 11
  variants, and no row beyond 4 steps of a partner image cleared.
- `K_SEARCH_NEAR_FWHM` 2 over 1. Under the default windows every kept peak lies at least one
  FWHM from its line, so at 1 it would count none. It stays tier 1 and was not part of the
  ruling.

### 2026-12-07 — `kgrid_bound` is pinned on a search cut inside a stratum (PR #1918)

The k-search's chance level now has a test for a search that stops partway through a
stratum. It checks that the bound counts only the points the cut stratum scored, not its
whole grid. This closes the "Follow-up, not blocking" of the 2026-11-29 entry. No source
line changed.

*Done.* PR #1918 (Michael's, head `443c7da0a`) merged on 2026-12-06 as `97613fd71`. It adds one test to
`tests/test_indexing_kvector.py`. The review's positive control counted the cut stratum at
its whole `n_points`, and the new test failed while the existing one passed. The merge gate
ran the whole suite on a stack of four PRs (#1918, #1925, #1992, #1262) on `main`
`c928ade71`: 18 060 passed, 509 skipped, 0 failed (bench venv `[dev]` without jax, macOS
arm64). It closes no issue. M-8 stays unticked, so the WP stays 🔄. This entry was written
by a ghostshift runner in the close-only PR #2061.

*Next.* K1b, the ranking that reads the bound, is open as Michael's PR #1912. It edits the
same test file, so it may need a textual rebase over this merge.

### 2026-11-20 — #1692's moment per position (PR #1725)

Mike's ruling on #1692 (`### Inherited`, 2026-11-19) is implemented as written. Where magnetic
atoms share one position, the support test now judges the moment per position, |Σ occ·m| (f at
Q → 0). Its esd comes from the answer's covariance over every modulus, angle and occupancy at
the position, and it is tested by the unchanged `moment_supported` with no new constant. A
co-sited row's `supported` is the position's verdict, so `MagneticTrial.supported`, the series
hold and the trajectories read it unchanged. Each atom's modulus stays in its row, with a note
naming the atom it shares the position with. The quadrature fold skips co-sited rows.

*Done.* `MagneticSites.cosited` (`cosited_groups`, at compile: coordinates mod 1 to `SITE_TOL`,
with ops, axial matrices and frames checked equal). `report.magnetic.cosited_moments` and
`_fold_cosited`. `MomentEvidence.cosited_*` and `MomentRow.cosited_*`. `covariance=` on
`analyse_moments`/`build_report`. `MOMENT_UNSUPPORTED`'s position sentence. Also the
`MOMENT_UNSUPPORTED` audit row's evidence, the manual's reference rows, the skill row and the
release fragments. New `tests/test_magnetic_cosited_support.py` (20 tests): restoring the
per-site test turns 3 of them red, and a quadrature sum turns 9 red.

*Measured.* The issue's harness (simulate at the published moments, blind nuclear fit,
`solve_magnetic` at the published k) ran on main `20255ddfa` and on this branch:

- Published class ineligible on main, eligible here, and now the winner: 0.206, 0.679, 0.882,
  0.885. Positions 2.95 ± 0.08, 0.79 ± 0.17, 2.32 ± 0.08 and 1.88 ± 0.32 / 2.36 ± 0.12 μ_B.
- 0.272: eligible, and an abstention between 14.75 and 14.79 (ΔBIC 117.2 against 113.4, tie
  width 6.0), where main declared 14.79 solved.
- 0.673: still ineligible as run. Its Mn2/Fe2 site is (x, 0, ¼), and the nuclear fit refines each
  species' x separately, 0.014 apart at the solve, so it is not one position. With the two
  coordinates tied, it is eligible and the winner, with the position at 1.324 ± 0.032 μ_B
  (published 1.4).
- 0.500 and 0.84 (correlated, not co-sited): unchanged.

Synthetic: at zero moment with equal form factors, main passed each modulus (0.59 ± 0.13 and
0.41 ± 0.13) and read the quadrature sum as 0.72 ± 0.03. The position here reads 0.09 ± 0.13,
unsupported. Full suite on `d1b81cfd7`: in the PR.

*Next.* 0.673's residual is open on #1692: whether `solve_magnetic` should tie, or warn about, a
mixed site whose species' coordinates are refined apart. Neither a symmetry-equivalent
representative nor a position that is also pair-correlated is combined.
`MOMENT_ANGLE_STATIONARY` still reads per site.

### 2026-11-25 — #1725's collinear negative arm (PR #1725)

The co-sited fit test in `test_moment_pair_degenerate.py` has orthogonal moments, so its valley is
a circle and the quadrature fold is right from any start: it could not fail on the fold. New
`test_a_collinear_cosited_pair_from_equal_starts_is_never_quadrature_paired` puts both Mn³⁺
moments along x (truth 2.5 and 1.0 μ_B) and fits from `SOLVE_SEED_MU_B` on both and from 2.6/1.0.
On main `68dae52c2` the equal start pairs the two at 2.479 ± 0.006, which is (m₁ + m₂)/√2, and the
test fails there. Here both starts give |Σ occ·m| = 3.505 ± 0.009 and no pair. Fast, 0.3 s a fit.
`_estimable_pair_esd` and `statistics.estimable` now say the estimable test is first-order at the
answer, a linearisation (Prince 2004, p. 120); that it is also exact for a function of the determined
combinations is our own extension. After this PR no fit test reaches `_estimable_pair_esd`, since its
one fit test is co-sited: a follow-up for WP-2230 (#1736).

### 2026-12-02 — the solve records every distinct minimum, counted by moduli (PR #1726)

The magnetic solve's multi-start sweep now records each distinct minimum it reached, as `MagneticTrial.minima`. Two starts count as one minimum when every site's |m| agrees within `SOLVE_MINIMUM_MODULUS_SIGMA` (3) combined esds. This replaces `SOLVE_MINIMUM_RTOL`'s test on Rwp at 1e-4 relative, which two swapped site assignments pass alike. The pick does not change. The start with the lowest χ² still wins.

*Done.* PR #1726 (Mike's, head `bc5b8733e`) merged as `b06cac273` on 2026-12-02. It is the first of the two PRs that #1424's ruling asks for, and it closes no issue. Issue #1424 stays open for the tie row, which follows as its own PR. M-9 stays unticked, so the WP stays 🔄. This entry was written by a ghostshift runner in a docs-only PR that changes WP files and the index.

*Checked in review.* The review found the PR clear-cut at `539db4fe0`, the head where the new audit row carries Mike's ruling of 2026-11-25. The full suite on `1de819f09` gave 17 497 passed. The targeted files on the merge with `5e8e6a558` gave 686 passed. `tests.reader_output` reported no change.

*Overlap.* WP-2017's row L still names `SOLVE_MINIMUM_RTOL`, which this PR deleted. The row moves onto the moduli constant in Mike's own PR #1577, which also patches the deleted constant in a test and so needs a rebase over this merge. WP-2017 is left unedited here.

*Next.* The tie row: a warning when two assignments lie within `SOLVE_TIE_DELTA_BIC`, naming both and picking neither. Otherwise unchanged from the 2026-11-29 entry: K1b waits on #795's decisions 3 and 4.

### 2026-11-25 — M-8's heuristic half, K1b, ranked under Boole's bound (`indexing/ksearch.py`, #795)

K1b composes K1a's public calls and #1734's `kgrid_bound` into a ranking, and adds no
machinery. `search_kvector(peaks, parent, radius=None, harmonics=(1,), budget=None, *,
nuclear_fwhm=None, strata=None, exclude=None, band_deg=5.0, alpha=0.01, weighting="flat")`
scores every k of the 1/64 grid and returns a `KSearchResult`, which has no `.k` and no
`.best`. The magnetic calls in its shape are Michael's under the magnetic-path split
(#1075): an agent session drafted them on 2026-11-24, and he ruled them as built on
2026-11-25 (*Ruled by Mike*, below).

- **Chance level**: Boole's bound at `alpha` = 0.01 (a stated
  convention, recorded on the result), `flat` weighting. Every row carries its adjusted p
  and the rows rank by it. The shuffle null, its percentile and the one-decade margin are
  off the default path.
- **Windows**: every nuclear line at ± one local nuclear FWHM
  (`RESOLUTION_FWHM`), from `nuclear_fwhm`, else the peaks' census width, else ± the
  radius (`exclude_source` says which). Peaks inside a window are sorted out before
  scoring (`kept`, `sorted_out`), the same windows are the bound's exclusions, each kept
  peak's distance in local FWHM is on the result, and `coverage` names the blind zone.
- **Crowding row**: `KCrowding`, the exact one-sided
  Kolmogorov–Smirnov p of each kept peak's distance to its nearest nuclear line against
  uniform placement outside the windows, with N and the count within 2 FWHM.
  `K_SEARCH_CROWDED` warns when p < `alpha` and names the dissenter (a real long-period k
  near Γ crowds the lines too). It withholds nothing.
- **No pick**: `best_or_none()` is `None` on every call. The reason is
  on the field `withheld` (`position_only`, plus `search_cut` when the budget cut the
  search), not a diagnostic, since it holds on every call (WP-2037 clause 1).
- **Warnings, none of which refuses:** `K_SEARCH_AT_CHANCE` (no row clears),
  `K_SEARCH_FEW_PEAKS` (no row clears although the top matches every kept peak),
  `K_SEARCH_CUT` (the budget, read inside a stratum since #1732, cut the search) and
  `K_SEARCH_CROWDED`. The few-peaks floor, its table, `k_search_floor` and
  `K_SEARCH_MARGIN_DECADES` are retired; the floor's power table is in
  the manual (synthetic CW Pnma; "line ≥ 7" inferred, not measured).

The branch was composed on #1734 merged locally onto main, and was rebased onto main
once #1734 merged (2026-11-28). M-8 stays unticked: K2 passes the residue from a fit, and K3 replaces the
grid with the measured real-k step.

*Measured* (2026-11-24/25, synthetic Pnma 5.74 × 7.70 × 5.54 Å, CW neutrons λ 2.41 Å,
10–140°, 1/64 grid; `radius=0.12`, `nuclear_fwhm=0.30`, so ±0.30° windows, other
arguments at their defaults; Linux workstation, `rietx-py312` venv, one core a search;
pre-registered in the session report before the arms ran). "Clears" means
`p_adjusted[0]` ≤ 0.01.

- Fast suite at `74c7e67ff` (Linux x86_64, Python 3.12.14, `rietx-py312` venv,
  `-m "not slow" -n 8 --dist loadgroup`): 15 940 passed, 291 skipped, 30 xfailed and
  1 failed, `test_an_audited_row_carries_its_evidence` (the tier-3 rows await the
  maintainer's `approved`).
- H1: planted (0, 18/64, 0), ten peaks (nine kept): first and clears 40/40, adjusted p
  8e-5, 2.08–2.10 decades under α. Off-grid (0, 0.28, 0): the top within one grid step and
  clears 40/40. No warning on any list.
- H2: planted (11/64, 0, 20/64), a plane k: first and clears 40/40, 0.51–1.74 decades
  under α.
- H3, width-misfit residue (138–282 peaks before the windows, 21–73 after):
  `K_SEARCH_CROWDED` fired on 80 of 80 lists (crowding p 1e-53 to 6e-12). The top row
  cleared α on 33 of 40 lists at 5 000 counts and 5 of 40 at 20 000; every one of those
  carried the crowding warning. The windows alone do not stop a misfit's shoulders (as
  the 11-23 gate runs found); the crowding row is what names them. Four random peaks
  (200 lists): no row cleared, `K_SEARCH_AT_CHANCE` 200/200, crowding fired on 3 of 200.
- H4: the planted line k restricted to its own stratum, and on the whole grid: first and
  clears 20/20, silent. Four plane-k peaks plus two spurious (3–5 kept), and three line
  peaks: no row cleared on any list, `K_SEARCH_AT_CHANCE` 20/20 each,
  `K_SEARCH_FEW_PEAKS` 19/20 and 20/20.
- H5: broad satellites (FWHM 0.48° on `KPeaks.fwhm`, `radius=None`): census radius
  0.192°. At position scatter 0.15 FWHM the planted k ranked first 20/20 with the census
  radius and 19/20 with 0.12°, and cleared on 12 and 13 of 20; the census radius matched
  a median 9 planted peaks against 8, and 7 against 6 at 0.25 FWHM. No difference at
  1/15 FWHM.
- H6: on K1a's cell the planted row is first and clears 20/20, no partner tie. On a near
  cell (c = 5.73 Å) the partner image ranks first (0.04 decades above the planted row,
  which ranks second) and `partner_tie` is set on 20/20.
- H7: simulated k = 0 entries of MAGNDATA (the 11-20 seeded subset of 400, its
  simulation and its sort, which drops every peak within 0.4 FWHM of a lattice line;
  then the search at its defaults, windows from the census width). 304 entries ran to a
  result and 113 left an empty residue. Of the 191 non-empty residues, the ±1 FWHM
  windows sorted out every peak on 188 (`K_SEARCH_AT_CHANCE` and `K_SEARCH_FEW_PEAKS` on
  each). On the other 3 the top row cleared α, and all three are anti-centred magnetic
  structures (BNS type IV) on I-centred parents, whose k on the parent is the
  anti-centring point, not 0: no false k cleared. On 2026-11-20 the search was silent on
  183 of 185, the 2 others being two of these three (the third had timed out then).
- `quick`'s budget cut no H1–H6 search (24–31 s each on one core, under the 120 s
  ceiling). In H7 it cut 6 of 191 searches, at 128–171 s; on 2026-11-20, 49 overran
  120 s, the longest by 150 s.

*Compared with the 2026-11-20 build* (shuffle null, ±radius windows, a live pick): H1,
H2 and H6 rank as before; the margin is now read against the bound, about 2 decades
where it read 4.5 against the 100-shuffle level. On H3 the old build returned a k from
`best_or_none()` on 40 and 32 of 40 misfit lists and now picks none; every list whose
top row clears α carries `K_SEARCH_CROWDED`. H4's two negatives fired the floor's code
20/20 each then, and fire `K_SEARCH_FEW_PEAKS` 19/20 and 20/20 now with no floor; both
positives stay silent.

*Found.* A search whose windows sorted out every peak still scores the whole grid: in
H7 those 188 searches took 6–171 s and up to 7.8 GB, all 6 cuts were among them, and
`K_SEARCH_FEW_PEAKS` fires on a list of zero peaks ("matches all 0"). An early answer
when nothing is kept would save that time. Ruled by Mike 2026-11-25 and built (below).

*Fixed after the pre-PR review* (2026-11-25): the manual's power table is row by row as
measured ((0, ½, 0) needs six peaks); `K_SEARCH_FEW_PEAKS` no longer says no k could
clear, since a k with fewer satellite lines can with the same peaks; `best_or_none()`
returns `None` with no pick rule behind it, even with `withheld` emptied;
`K_SEARCH_PARTNER` rides a search only when its top row clears; `K_SEARCH_CUT` and
`strata=` say that the bound counts only the k scored, so a stratum chosen from a
ranking makes every adjusted p too small; with census windows the distances are labelled
in the census FWHM. Three questions were open for Michael: a code when a row clears, the
state with no peak kept, and the ± radius window.

*Ruled by Mike* (2026-11-25) *and built.* The session's calls stand as
built (the bound with `flat` weighting and α = 0.01, the windows, the crowding row, no
pick, the floor and the margin retired, the misuse test, no per-row flag on `KBound`).
A search whose top row clears fires
`K_SEARCH_UNCONFIRMED` (warning): the leading k, its adjusted p, that positions do not
confirm a k, and the refinement that tests it. A search whose windows leave no peak returns
before scoring any k, with `rows` empty, `withheld == ("no_peaks_kept",)`, `coverage`
saying nothing was scored, and `K_SEARCH_NO_PEAKS_KEPT` (warning) naming k = 0, a long
period near Γ and a profile misfit as the readings positions cannot separate. So exactly
one of `K_SEARCH_UNCONFIRMED`, `K_SEARCH_AT_CHANCE` and `K_SEARCH_NO_PEAKS_KEPT` names every
`None`. The ± radius rung stays as built (recorded in `exclude_source` and `coverage`, no
diagnostic).

*Measured on real data* (2026-11-25, the one run with its grades fixed before it): Ca₂CoN₂ at 5 K (ILL D20;
Werhahn et al. 2026, *Nat. Commun.* **17**, 11331), whose published k is (0.5665(1) 0 0). Main's
`residual_peak_indices(min_peak_sigma=5)` on a nuclear-only residual gave 75 peaks, of which the windows kept 41. No row
cleared α: the top row, a general k, had adjusted p 0.30, and the search returned `None` with `K_SEARCH_AT_CHANCE` alone
(crowding p 0.56). The grid row nearest the published k, (0, 9/16, 0), ranked 744 of 35 408. The picker splits each
broad satellite into several local maxima, so no one k matches more than part of the list; a width-aware sort is K2's.
The pattern is now development data for the k-search.

*Rebased* (2026-11-30) onto main once #1734 merged; the one conflict was this log's head, where both entries are kept.
Fast suite at `c8a95e631` (Linux x86_64, Python 3.12.14, `[dev]` venv, `-m "not slow" -n 8 --dist loadgroup`):
16 091 passed, 495 skipped, 30 xfailed and 1 failed, `test_an_audited_row_carries_its_evidence` (the tier-3 rows await
the maintainer's `approved`).

*Next.* K2 passes the fitted residue, sorted three ways, from the satellite arm, and is
where a pick can open (a k is confirmed by refinement). K3 replaces the 1/64 grid. The
maintainer's questions were the schema's home, decision 4, the radius default's home, the
tier-3 approvals and the window's constant. Ruled on 2026-12-10 (Yue's round 2 on #1912, from the
maintainer's answers to his two questions): decision 3, `KSearchResult` and `KCrowding` become
pydantic schemas, with an "Also in 0.63" note in `docs/contracts/schema.md`; decision 4, K3 is
in this WP and K4, K6 and K7 are out. The nine dated tier-3 rows name the ruling on #1912. The
`radius` and `budget` rows were ruled by Mike on 2026-12-15 (above); the window's row keeps its
2026-12-09 date, and whether the window takes a constant of its own was not ruled.

### 2026-11-29 — the k-search gets an analytic chance level, `kgrid_bound` (PR #1734)

A k-grid search can now be given a chance level by arithmetic instead of 100 shuffled re-searches.
`kgrid_bound` holds each stratum to a threshold such that the chance of any scored k reaching it is
at most α, whatever the correlation between k (Boole's inequality). The bound itself takes 1-2 ms.
Search plus bound runs 16-84× faster per pattern than search plus the 100-shuffle null, on 10-245
peaks. The bound is conservative: under the shuffle's own null it sits 0.4-2.8 decades above the
measured 99th percentile, furthest above with few peaks. Nothing compares a row with the threshold
yet. That comparison is K1b's ranking.

*Done.* PR #1734 (outside contributor, reviewed head `211dc063a`, merged head `d9e83aa69`) merged
as `f8ebb95b0` on 2026-11-28 (23:51 UTC). It refers to #835 and #795 and closes no issue. It adds
`kgrid_bound(scores, *, alpha, weighting)`, which returns a `KBound` record with no defaults on
`alpha` or `weighting`. It adds `exclude=` to `score_kvector` and `score_kgrid`, which takes each
peak's match probability over the allowed part of its band. The default `()` is main's statistic,
bit for bit. It adds `kgrid_null(..., exclude_in_score=)`. `tests.audit_delta` showed three tier
`caller` rows and the `kgrid_bound` seat, and nothing at `unaudited`. M-8 stays unticked, so the WP
stays 🔄. This entry was written by a ghostshift runner in PR #1894, which changes only WP files,
the index and the v1.13 record.

*Checked in review.* Round 2 compared the merged trees. They differed only in the conflict
resolution with #1732: `exclude=pairs` beside `_grid_step(...)`, and both PRs' audit rows kept.
The previous entry asked whether the bound counts a stratum cut part-way. On the merged tree a
search on `P n m a` at denominator 8, with `_CHUNK` = 7, stopped the general stratum after 14 of
its 27 points. `kgrid_bound` counted 14 for that stratum and N = 111, the rows scored. Σ nₛ·10^(−tₛ)
came to 0.05 at α = 0.05 under both weightings. So the bound holds over a partial stratum.

*Measured* (the PR's arms, CW-neutron synthetic `P n m a`, α = 0.01, 2 000 lists a cell). Under
the local null the bound guarantees, at most 11 of 2 000 lists crossed (0.55 %, nominal 1 %).
That count was on main's statistic, and with `exclude` the most was 7. Under the shuffle's global
null, the 99th percentile of the grid maximum was 3.78, 4.52, 5.14 and 6.12 at 4, 6, 10 and 25
peaks, against the flat bound's 6.56. Every planted-k arm was returned on 40 of 40 or 20 of 20
lists under both weightings, matching the shuffle level. #835's own form (a Poisson-binomial tail
at α / N_eff) was crossed by 5.0 % of shuffled 10-peak lists on the 1/64 grid against a nominal
1 %.

*Measured* (the review's gates). On the merged tree over main `917b74174`,
`test_indexing_kvector`, `test_satellites`, `test_audit_table`, `test_audit_delta`,
`test_docs_consistency`, `test_manual_api` and `test_help` gave 290 passed in 48 s. PR #1734 was
then stacked with #1587, #1706, #1738, #1700 and #1401 onto main `d240a039e` (stack
`c76533908`). The fast suite gave 16 066 passed, 467 skipped, 30 xfailed and 0 failed, in about
9 min. The slow tier gave 967 passed, 25 skipped, 19 xfailed, 1 xpassed and 0 failed, in about
27 min. All runs were on macOS arm64, Python 3.12, `[dev]` without jax, under the suite lock.
PR #1401 was in that stack and is not merged. It touches docs and tests only.

*Open, Michael's under #1075.*
1. Whether #1734 settles #835. Its bound departs from the form #835 proposed, and #835 stays open.
2. The PR's placement question: should `KBound` also carry a per-row "crosses" flag? The PR asked
   it of Yue, and the review read it as a magnetic-path call. Nobody ruled it. The PR merged
   without the flag, as drafted. The review's reading of the conventions agreed: `KNull` already
   leaves its percentile to the caller.
3. The weighting (`flat` or `stratum`) and the α a verdict reads. Both belong to K1b's ranking,
   with their own audit rows.

*Follow-up, not blocking.* A test of `kgrid_bound` on a search cut inside a stratum, in the shape
of the review's probe above.

*Next.* K1b: the ranking reads the bound, with α and the weighting as its rows. It still waits
on #795's decisions 3 and 4. The 2026-11-24 entry's follow-up stands: `denominators` lacks a cut
stratum's denominator.

### 2026-11-24 — K1a's budget now stops a search inside a stratum (PR #1732)

A time budget on the k-grid search now holds to within one block of work. Before, the search read its budget only between strata, so a stratum that had started ran to its end. The general stratum of the 1/64 `P n m a` grid holds 29 791 k. On a 245-peak list the 100-shuffle null then ran past nine minutes under a 120 s budget. Now the search stops at the first expired read, and the result names the stratum it cut and how many of its points were scored. Nothing reads a cut search yet. Whether anything may be read off one is K1b's question.

*Done.* PR #1732 (outside contributor, head `5cd80a535`) merged as `3f29cebad` on 2026-11-24. It refers to #795 and closes no issue. M-8 stays unticked, so the WP stays 🔄. This entry was written by a ghostshift runner in PR #1819, which changes only this file and the index.

*Checked in review.* The budget is read before each block of `_CHUNK` k (2048), the block that already bounds working memory. A block that has started is scored to its end. A cut is recorded in the new `strata_cut` field as (name, points scored, points in the stratum). `strata_searched`, `strata_cut` and `strata_left` partition the strata given, and at most one stratum is cut. The null scores each block under every shuffle before the next read, so every sample member is a maximum over the same k. `test_the_uncut_path_is_mains_bit_for_bit` reproduces main's between-strata loop and matches it exactly when the budget does not cut. `tests.audit_delta`: two rows changed, evidence only, both still tier `caller`. `tests.reader_output`: no change against `be6fad142`.

*Measured.* Full suite, slow tier included, on the stack `59c31293f` (main `be6fad142` plus this PR plus #1372; arm64 Mac, `[dev]` without jax, Python 3.12, alone under the suite lock): 16 679 passed, 463 skipped, 49 xfailed, 1 xpassed and 0 failed, in about 33 min. The touched test files plus `test_audit_table.py`, `test_docs_consistency.py` and `test_manual_api.py`: 154 passed.

*Follow-up, Michael's to take or leave.* `denominators` lists only the strata scored whole, while `grid_step` now includes a cut stratum. So a cut search returns rows whose denominator appears in neither `denominators` nor `strata_searched`. If K1b labels rows from `denominators`, it needs the cut stratum's denominator too.

*#1734 (`kgrid_bound`, an analytic chance level for the k-search).* Reviewed clear-cut at head `37a061b80` the same day and not merged. It conflicts with #1732 on one line of `kvector.py`, the `KGridScores(...)` call, where #1732 writes `grid_step=_grid_step(...)` and #1734 adds `exclude=pairs`. It also conflicts on adjacent rows in `_audit.py`. GitHub will refuse it until it is rebased onto main. The bound counts `n_scored` from the rows of each stratum, so it already counts a cut stratum's partial points correctly. After the rebase the review asks for a test of `kgrid_bound` on a search cut inside a stratum. #1734 refers to #835 without closing it. Its bound departs from the form #835 proposed, so whether it settles #835 is Michael's call.

*Next.* Michael rebases #1734 onto main. Its review gate ran on a main without #1732, so the rebased head needs a fresh merged-tree run before it merges. Michael decides whether #1734 settles #835. K1b still waits on #795's decisions 3 and 4.

### 2026-11-20 — K1a's review follow-ups merged from outside (PR #1703)

`kvector_equivalents` now reads a parent on rhombohedral axes (`:R`) as the primitive lattice it is. Before, it took the centring from the symbol's first letter. A `:R` cell was then read as R-centred, a lattice of a third its volume, and partners were listed that its hexagonal twin (`:H`) does not list. On a pseudo-cubic R -3 m cell at α = 89°, 453 of 511 k on the 1/8 grid gave different partners or deviations. With the fix, the two settings agree on all 511.

*Done.* PR #1703 (outside contributor, head `f7d2f7c60`) merged as `20255ddfa` on 2026-11-20. It closes three of the #1549 review's open points. Follow-up 3 of the 2026-11-19 entry (the {0, ½, 1} comment) is now a corrected comment. The `metric_deviation` question became a test that pins the number to the map stored in `operation`, and the code was already right. The `:R` centring fix is the one code change. Follow-ups 1 and 2 of that entry (the repeated shuffle null, the 100-shuffle percentile) are not in this PR. Follow-up 2 stays K1b's. No issue closed. M-8 stays unticked, so the WP stays 🔄.

*Checked in review.* Both of the PR's revert checks reproduced. Only gemmi's 7 `:R` settings disagree between `xhm()[0]` and `centring_type()`. The three other places that read a centring from the symbol's letter are safe: `irreps.primitive_basis` falls back to the Hermite normal form, `superspace.generation._holohedry` sees only standard settings, and `superspace.symbols._positions` refuses `:R`. Full suite on the merged tree `5ee5012bd` (main `6c3a2db5e` plus head `f7d2f7c60`; arm64 Mac, `[dev]`, Python 3.12): 15 898 passed, 444 skipped, 52 xfailed and 1 failed, in 2654 s, slow tier included, with nothing else holding the suite lock. The failure is `test_suite_alarms.py::test_the_standards_fire_what_the_pin_says`: the acceptance standards' diagnostics no longer match `tests/data/suite_alarms.json`. It fails identically on bare main `6c3a2db5e` on this Mac, and `kvector_equivalents` has no caller on the fit path, so I count it against main, not this PR. The venv has no jax, which accounts for the extra skips. `tests.audit_delta`: no change. `tests.reader_output`: no change.

*Next.* Follow-ups 1 and 2 of the 2026-11-19 entry stay Michael's to take or leave, follow-up 2 inside K1b. K1b itself waits on #795's decisions 3 and 4. The alarm-pin failure on this Mac is main's, and the Linux nightly of 2026-11-19 passed it.

This entry was written by a ghostshift runner in PR #1729, which changes only the WP files and the index.

### 2026-11-19 — M-8's K1a merged from outside (PR #1549)

Michael's K1a is on main. An agent can now score a rational k-grid against a pattern's
unexplained peaks and compare each score with a shuffle null, passing every setting by hand.
Nothing yet ranks the grid or picks a k. That is K1b. The review left three follow-ups for
Michael, none blocking, and one bears on K1b's defaults.

*Done.* PR #1549 (outside contributor, head `ac10ceb5c`) merged as `1ea22b302` on
2026-11-19. Its round-2 push answered all three asks of the round-1 review (posted
2026-11-17). The PR closes no issue, since K1a is one part of #795 and of this WP. M-8 stays
unticked: the ranking, `best_or_none()`, the default radius and the two warnings are K1b's.
This entry was written by a ghostshift runner in PR #1701, which changes only this file.

*Measured.* Full suite on the merged tree `e13d968a9` (main `efb3cd005` plus head
`ac10ceb5c`; arm64 Mac, `[dev,jax]`, Python 3.12, run alone): 16 002 passed, 262 skipped,
50 xfailed and 1 failed, in 2445 s. The failure is #1424's two-site row. It fails the same
way on bare main `efb3cd005` and on the Linux nightly. `tests/test_indexing_kvector.py`
alone: 50 passed. Ruff was clean. `tests.audit_delta` listed 11 added rows, none of them
unaudited. `tests.reader_output` showed no change against `efb3cd005`.

*Follow-ups, Michael's to take or leave.*

1. The negative-arm test builds the same shuffle null 21 times. The null depends only on
   the peak count. Built once, the test would drop from 7.4 s on the CI Python 3.11 leg to
   about 1 s.
2. A 99th percentile taken from 100 shuffles is a noisy threshold. Against a 2000-shuffle
   null its true exceedance rate was 0.9-7.5 % over five seeds, where 1 % was meant. This
   bears on K1b's default shuffle count and percentile, and those are Michael's call.
3. A test comment says a fixed k component takes the values {0, ½, 1}. That holds for the
   groups the test uses. P6/mmm gives 1/3 (its K point) and R-3m gives 3/2.

*Next.* K1b (`search_kvector`, the ranking, `K_SEARCH_AT_CHANCE`, the few-peaks floor) is
Michael's, once #795's decisions 3 and 4 are ruled. The #1424 two-site row stays red on main
until its own decision is made on that issue.

### 2026-11-12 (2nd session) — M-8's machinery half, K1a (`indexing/kvector.py`, #795)

Under the maintainer's 2026-11-11 rulings on #795 (decision 1: `indexing/kvector.py` under
the indexing rulebook; decision 2: the rational grid now, through the existing generator),
K1a lands the calls an agent composes by hand and nothing that ranks or chooses:
`kgrid_strata` (rational k of step 1/n, n ≤ `K_MAX_DENOMINATOR`, one representative per
class modulo the centred L*, strata from the little co-group), `kgrid_positions`,
`score_kvector` and `score_kgrid` (the local Poisson-binomial score), `kgrid_null` (the
per-pattern shuffle null, whole sample reported) and `kvector_equivalents` (star, −k,
G − k, and the metric's near-symmetric partners, with `K_SEARCH_PARTNER`). The radius,
denominator, strata, band, exclusion windows, shuffle count, percentile, seed and partner
tolerance are required arguments. Per the maintainer's condition, every grid record carries
its grid step, the strata searched and left, and a `coverage` sentence claiming nothing
about k off the grid. M-8 stays unticked: the ranking, `best_or_none()`, the default
radius and the two warnings are K1b's.

*Measured.* arm64 Mac, `.venv-test` `[dev]`: `tests/test_indexing_kvector.py` and the
audit, help and docs-consistency files green (counts in the PR). On the 1/64 Pnma grid
(35 936 k = 33³ − 1, Γ excluded) a planted (0, 18/64, 0) with ten clean satellites scores
9.61 against a 100-shuffle 99th percentile of 5.09 (+4.52 decades); positions build in
14 s and the null costs 7 s more per pattern. Without satellites, a 10 % profile misfit put
0 of 200 grid maxima above their thresholds at about four unexplained peaks each, and 2 of
40 at about 26 (binomial expectation 0.4): shoulders just outside the exclusion windows
are not uniform, which the exclusion half-width the caller passes decides.

*Next.* K1b (`search_kvector`, the ranking, `K_SEARCH_AT_CHANCE`, the few-peaks floor)
once this merges and #795's decisions 3 and 4 are ruled.

### 2026-11-12 — the two-site row on the Linux nightly (PR #1542)

The Linux nightly went red on 2026-11-11 on the two-site row of issue #1424. Two PRs merged
the day before were suspected, and neither caused it: the arithmetic of this solve did not
move on a Mac, and no numerical package moved on the runner. The row is decided by
rounding, because the sweep compares where its starts stopped and the stops scatter about
ten times wider than the gap between the two site assignments. Nothing was fixed, because
the fix is a design call on the magnetic path. The nightly stays red on this row until it
is made.

*Done.* The evidence is under `### Inherited`, in the #1424 entry's 2026-11-12 paragraph.
No checklist item is ticked, and no code changed. A ghostshift runner wrote this entry.

*Measured.* arm64 Mac, `[dev]` venv: `tests/test_pair_diagnostic_class.py` on `e0c969887`,
1 failed (the row) and 2 passed. `tests/test_docs_consistency.py`, 26 passed.
`python -m tests.reader_output`, exit 0.

*Next.* The decision goes to Michael on issue #1424, drafted for the maintainer to post:
"The two-site Pnma row now fails on the Linux nightly too (2026-11-11). Under a 1e-14 nudge
the truth won 2 of 8 runs. The truth's deepest stop is 0.08 below the swap's, and the starts
stop up to 0.9 above their own minimum. Should `solve_magnetic` converge each start before
comparing, report both assignments when it cannot separate them, or both? And what may the
test assert once it does?" Once ruled, the fix lands in `strategy/magnetic.py`'s `_starts`
and `_best_start`, with the test rewritten to what the ruling allows.

### 2026-11-01 (2nd session) — #1197, a candidate names its own handedness

A magnetic candidate at k ≠ 0 now carries the BNS number of its own
operators. Before, every k = (0, 0, ½) child cell the package built was
left-handed, and spglib read the operators as if the axes were right-handed.
So a group whose type has a mirror twin (a 4₁ against a 4₃, a 3₁ against a
3₂) was printed with the twin's number. The cell is now right-handed by
construction, and that also fixed a displacive child that had been stated as
the mirror crystal. No checklist item is ticked: #1197 was an inherited bug.

*Done.* Three commits on PR #1296. `_reduce_basis` returns a right-handed
basis through a new `_right_handed`, which swaps the two shortest vectors
when their determinant is negative. Both readers of the reduction inherit it,
`magnetic_cell` and the reduced-cell identification retry. P 4₂ c m S5(rank
1)#1 at k = (0, 0, ½) now prints 76.10 (was 78.22), and P 3₁ S1(a) and P 6₁
S3(a,b) print 145.9 (was 144.6). Each of these was checked by hand: the
unprimed 90° operator of the 4₂ parent carries c′/4 in 2c, a 4₁, and the
unprimed threefold of the 3₁ parent carries 2c′/3, a 3₂. The third reader,
the displacive child of `_standard_child`, gave P 3₁'s S1(a) child as
"P 31" with det P = −2 (the mirror crystal) and now gives P 3₂ with
det P = +2. Tests added: the cell is right-handed over 16 cases, every
candidate's label equals spglib's on the unreduced child cell of
`supercell.child_basis` (6 parents), the three swaps pinned at their numbers,
the retry agrees with spglib in three right-handed settings, and the chiral
child. Each was made to fail on purpose with the swap disabled (15 of the
isotropy rows and the chiral row failed, and the retry's doubled-c row names
the mirror). The review pass (`/code-review high --fix`) fixed two stale
"left-handed" sentences (the module docstring and the Theory chapter
`representation-analysis.md`), a site chosen by a branch on the group name,
and a lattice named `metric`. It found one behaviour change and it was kept:
a retry on a lattice already primitive in (b, a, c) order used to run in that
left-handed setting and now raises "already primitive", which the caller
catches as unnamed. The retry is unreached on spglib 2.8.0.

*Moved, and why.* Nine tests moved. One asserted the old handedness. The
other eight draw random models in the candidate's cell, so their draws
changed with it. The five isotropy ones passed on a `main` snapshot and were
re-read off the new tree. The physical claims hold. The #565 known
answer (P n -3 m:1, general site, k = (0, 0, ½)) keeps four classes, and all
54 cross-irrep pairs stay proved. One of them, S3(a,b) → S4(a,b), is now
proved by containment, because its own draws certify nothing. Re-pinned:
the G-type cell's handedness assertion flips to det > 0 (a left-handed frame
stays under test through `RIGID_MAPS`' rotoreflection); the P m -3 m X
kernel draw's d_lo 0.0055 → 0.0238; S1(a,b) → S2(rank 1)#1 certifies at
draw 2, not 4; the exact-check pair at draw 3, not 2; the carried-proof case
moves to S4(rank 1)#2 → S3(a,b), since S1(rank 1)#2 → S2(a,b) now certifies
on its own draws; the known answer's d_lo band runs 0.0036-0.057 (was
0.0013-0.032), so its bar rose from 0.05 to 0.1. The distortion probe's
unlucky seeds were scanned again: 55, 83, 111, 167 and 198 of 0-199 refuse
S6(a,b) at R (was 142 and 194 among four), and 291 is the one seed of 0-379
refusing S10(a,b) at M (was 41 of 0-79).

*Measured* (macOS arm64, Python 3.12, `[dev]`, other suites running beside
it, so no wall clock is quotable). The fast selection on the branch before
the main merge: 4 failed, 13 187 passed, 310 skipped, 32 xfailed. Three
failures were the unlucky seeds, fixed in the second commit; the fourth is
`test_display`'s kernel test, which needs `JUPYTER_PREFER_ENV_PATH=1` on this
machine. On the final tree, merged with `main` `0c39ed98c`, with `JUPYTER_PREFER_ENV_PATH=1`: 1 failed, 13 205 passed, 310 skipped, 32 xfailed. The failure is `test_site_classes.py::test_an_unplaceable_species_does_not_enumerate_the_others`, a 15 s wall-clock guard that took 18.3 s under the shared load; it is in a file this branch does not touch. The branch adds 29 fast cases in five tests, 3.9 s in all on that run (`tests.added_test_times`), none near the slow tail. The full selection did not run: other suites were running, and the lead stopped the session at its context limit. The magnetic symmetry files, slow rows included, before
the re-pins: 6 failed (the six above), 763 passed, 1 xfailed.
`tests.reader_output` exits 0: the LaB6 standard fit prints the same text.
What this does change for a reader is magnetic: a candidate table's BNS
number and its "magnetic cell" transform at k ≠ 0 (b,a,2c becomes a,b,2c;
b,a+b,2c becomes a+b,b,2c).

*Settled by Claude.* The root fix (a right-handed cell) over the narrower
one (identify a left-handed cell's group after a swap, keep the cell): the
displacive child was a third reader of the same cell and gave the mirror
crystal, so a label-only fix would have left it. The cost is the eight
re-pinned seeded tests. Which two vectors to swap: the two shortest, which
keeps every length and turns the reporter's (b, a, 2c) into (a, b, 2c).

*Gotchas.* The isotropy file's slow rows took 32 min under load here, the
known answer alone 90-240 s. A seeded test in `test_magnetic_isotropy.py` or
`test_distortion_candidates.py` pins draws made in the candidate's cell, so
any change to that cell moves them; re-read the values on `main` first.

*Not done.* #1081 is WP-1327's (its 2026-10-26 entry), and its choice of
option is the maintainer's. #795's K1 (M-8) is the contributor's, waiting on
the maintainer's decisions 1 and 2 of the 2026-10-08 entry. Forward note to
WP-1419: PR #1108's 48 refusals should be re-run on this tree.

*Next:* M-8 once #795's decisions are ruled; M-9's `help.py` entries,
Part 2 and the M-9 PNGs.

- **2026-11-01** (`/pr-review`) — #1082 merged from outside as PR #1204 (`502316ac`). It adds the `magnetic_structural` plan preset. It also adds `PLAN_FREES_NO_MOMENT` (warning, tier 1), which fires when no stage frees a moment degree of freedom that the caller did not hold. Its `where` holds each held site's modulus path, then the phase's `scale`. No task is ticked by it. What ran: the PR was replayed in a stack of nine with the other round's merges onto `main` `276fe91d` and run at `635d25e3` (Mac arm64, Python 3.12, `[dev,jax]`). Full suite 14 161 passed, 235 skipped, 50 xfailed, 0 failed. The manual `-W` build was green.

- **2026-10-30** (`/pr-review`) — #853's follow-ups merged from outside as PR #1228 (`fbc618e3`), four `WP-1418:` commits in `isotropy.py` and its tests. `powder_equivalent` now hands the caller's little group to the span certificate, and `_classify` shares one pattern cache with it. A spy test shows the caller's group arrives and none is rebuilt. `_verify_witness` recomputes `Witness.margin` and refuses a stored margin that differs by more than 4(n + S)ε (n amplitudes, S live shells). That is a rounding allowance with no module constant, so no audit row is owed. Six wrong margins (doubled, halved, zero, negated, NaN, ten allowances off) re-verified on main and are refused now. Two hand-written witnesses in the tests carried rounded margins and now carry the full value. `ISOMETRY_RESIDUAL`'s docstring covers both its uses, and both LAPACK citations give edition, publisher and DOI. The fit-cache item was already #936's. This closes the 2026-10-11 entry's "left open" list. One observation stays open: `_verify_transfer` compares μ to an absolute 1e-9 while transfer margins go down to 1.7e-9, so a transfer record with μ wrong by up to 1e-9 re-verifies. The review asked the contributor to file it as an issue. No checklist item is ticked. Gate (a stack of eleven PRs on main `b40bc994`, tree `307eff83`; macOS arm64, `[dev,jax]`, Python 3.12): 13 217 passed, 216 skipped, 48 xfailed, 0 failed, with ruff, the `-W` manual build and the GUI ladder green.

- **2026-10-22** — PR #1086 (outside contributor, head `643430a0`), merged as
  `6a135459` by `/pr-review`, puts the first clause of § Acceptance under a
  real-data test, the magnetic milestone's row J. The slow
  `test_lamno3_at_50k_ranks_a_type_first_of_four` runs `solve_magnetic` on the
  `Magnetic-I` BT-1 pattern. It finds k = 0 by the forbidden-lattice-point
  route and ranks 62.448 (Pn′ma′, A-type) first of four classes, each listing
  only itself. Its lead is more than ten tie widths
  (`SOLVE_TIE_DELTA_BIC`), and its moment lies between 3.3 μ_B and three esds
  below spin-only 4 μ_B. The same call carries the negative control: 62.446
  comes back unsupported, with Rwp within 1e-3 of the nuclear one. The
  nuclear fit moved into a session fixture, `conftest.lamno3_nuclear`, which
  WP-1327's LaMnO₃ acceptance now shares. Each test in the file carries its
  own `xdist_group`, because xdist joins every group mark an item carries into
  one name. The test draws the winner's obs/calc/diff PNG, so the 4 K and
  LaMnO₃ winners both draw now. The PNG task stays open for the 150 K
  abstention. It ticks no task: M-9's `help.py` entries, M-8 and Part 2
  remain. Gate: stacked with #1071 on `main` `1661895e`, macOS arm64,
  `[dev,jax]`: `-m slow` 326 passed, 12 skipped, 1 xfailed; `main` after both
  merges is content-identical to that tree. The record of #1071 is in
  WP-1326's log.
- **2026-10-21** — #458's recipe landed from outside as a guide, with no
  package code: PR #1074 (head `60a1822e`) merged as `1e876eaf` by
  `/pr-review` after three rounds. `docs/docs/guides/moment.md` ("How to
  refit the nuclear model with the moment present") runs
  `examples/guides/moment.py`, with `examples/guides/_cr2wo6_pair.py` as its
  data helper. One line was added to the guides index and one to the
  `solve_magnetic` section of `reference/magnetic.md`.
  *Done.* Two routes, both built from what is on `main`. **Route 1**, when a
  pattern above T_N exists, is the 2026-09-27 decision (R, scale held). It
  fits the paramagnetic pattern and hands its model to `solve_magnetic` with
  a `plan=` that frees only the moment, background, zero and cell. **Route 2**
  is (iv), the fallback. It solves blind, reads the winner back through
  `write_magcifs` and `Structure.from_cif`, refits every nuclear term with
  the moment free, and stops when the moment moves by less than its esd,
  with a cap of five rounds. On the vendored Cr₂WO₆ HB-2A pair (4 K and
  150 K, k = 0) the three answers are 2.03 ± 0.05 μ_B blind, 2.11 ± 0.03
  with the reference, and about 2.11 ± 0.04 with the moment present. Cr1's
  Biso goes from −1.4 Å² to about zero, and the nuclear scale moves 0.5 esd,
  so on this specimen the displacement parameters carried the exchange,
  not the scale. Holding the cell and zero at 150 K as well costs
  Rwp 0.23 against 0.11, which is why route 1 frees them.
  *What the review established.* **Route 2's answer is not
  platform-stable at the second decimal**: py3.14 on CI gave |m| 2.10 and
  Cr1 Biso −0.0 where py3.11 and the author's Mac gave 2.12 and 0.4, and
  3.12 on Linux reproduced neither failure on either path. The guide now
  prints |m| to one decimal and asserts ±0.03. That is half an esd on the
  moment, and the Biso is one the data barely constrain, so the recipe
  converges to a platform-dependent point inside its own error bars. A
  stopping rule written into the package will need to say so.
  *Not done.* No task box moves: § Tasks still has no box for #458's
  recipe (the 2026-10-02 entry says so). The guide works around the API in
  five places, all recorded as the author's notes on the PR: (1) there is
  no `nuclear_reference=` seam, so route 1 reaches it by a `plan=` that
  frees no nuclear term; (2) `MagneticTrial._structure` is private, and a
  magCIF does not carry the scale, so route 2 copies it from the blind fit;
  (3) the package has no alternation verb or stopping rule; (4) there is no
  scale diagnostic (the script prints the shift in esds); (5) the (v)
  opt-in plan is unmeasured on a real pattern and is not in the guide.
  *Gate:* on `main` `f0c7285b` + this PR, Linux x86_64, `[dev,jax]`,
  Python 3.12: the docs tests, the manual tests, the audit table and `tests/test_examples.py`
  gave 199 passed, and the moment guide's script also passes under `RIETX_COMPILED=0`. Vale 3.24.0 at `--minAlertLevel=warning` reports
  0 errors on the three touched pages; its three warnings are on lines that
  predate the PR. `ruff check src tests examples` is clean. CI was green on
  every leg at `60a1822e`.
  *Next:* a § Tasks box for #458's recipe in the package: the seam, the
  verb with its stopping rule, and the scale diagnostic.
- **2026-10-21** — PR #1062 (outside contributor, `0669ea6e`), merged as
  `e1cab2ee` by `/pr-review`, carries this WP's number beside 1329's. It moves
  WP-1329's two series codes into `references/magnetic.md`, applying this WP's
  rule that every magnetic row in the agent skill goes in that file (one of
  the two housekeeping clauses in § Inherited). It ticks no task here: the open skill task is
  M-9's rows and the abstention row, which it does not touch. The record is in
  WP-1329's log.
- **2026-10-15** — PR #936 (outside contributor) merged as `50b21045`, and
  with it #565's certificates are complete (part 5 of 5), so #565 is closed. A
  class of magnetic candidates that union-find joined is now split where a proof
  says two of its irreps are distinguishable: `CandidateSet.classes` is the split
  partition, and `merged_classes` the old one. On the `F m -3 m` Γ general-site
  set, four classes became six. Round 1's five defects were all fixed with
  tests: the consistency cap was below its own supply, stale `refuted_by` marks
  outlived a split, the transfer-fit cache was keyed on a freeable `id`, a
  pair's other direction stayed `joined`, and the table header was wrong.
  Round 2 moved the release notes from the shipped 1.9.0 file to 1.10.0. The
  redraw now seeds per direction, which moves redrawn amplitudes, and no pinned
  class count moved. #455 stays open: its cubic residue measured 3 partitions in
  9 runs, and that protocol has not been repeated on this code. Left for the
  maintainer: the third union-find copy in `_rejoin`, and `analyse` recomputing
  `_partitions`. Gated in a stack with the other on `main` `e517bb64` (tree `a66be65c`). The fast suite gave 10688 passed, 120 skipped, 2 xfailed, and the whole `-m slow` suite gave 319 passed, 12 skipped (macOS arm64, `[dev,jax]`, Python 3.12.10). *Next:* M-8, M-9's `help.py` entries, Part 2 and the
  M-9 PNGs.
- **2026-09-15** — created, from the 2026-09-15 issue triage (issue #256).
  Checked against the tree: M-5 is on `main` as PR #290 and nothing in
  `docs/` recorded it until this round; spglib 2.7.0 in the venv carries the
  magnetic database. The decision it carries, the non-goal as sequencing, is
  the maintainer's; the triage recommends yes as a candidate.

- **2026-09-23** — M-6 and M-7 landed from outside: PR #389
  (`mustachefeeling`), merged as `ff5e5244` after four review rounds.
  - **What it adds.** `crystallography/magnetic/irreps.py` (small irreps of
    the little group by the ω-twisted regular representation, projective at a
    non-symmorphic zone boundary), `modes.py` (Γ_perm ⊗ Γ_axial decomposed,
    basis vectors projected per irrep row, real gauges where FS = +1) and
    `isotropy.py` (isotropy subgroups as operator lists, MAGNEXT absences,
    powder-equivalence classes). `symmetry.OperatorGroup`/`resolve_group`/
    `as_group`/`group_key` let a symbol-less group reach `site_orbit` and
    `wyckoff.site_constraints`. Manual Part 2 gains
    `representation-analysis.md`, eight equations with Source lines. spgrep
    joins `[dev]` as a test oracle only.
  - **What it makes possible.** M-8 and M-9 can call `isotropy.candidates` and
    `equivalence_classes` directly. Nothing is re-exported at `rx.` and no
    verb exists, so the api index and the skill owe nothing yet.
  - **What it does not do.** The Part 1 chapter, the skill rows and the M-9
    acceptance (LaMnO₃, Cr₂WO₆) are all still open, so the manual task stays
    unticked. Irrep labels are positional, and the CDML mapping is deferred
    in `irreps.py`. Direction labels are the package's own, and a comparison
    with a published table must go through the subgroup (BNS number).
  - **Gotchas the review found.** (1) Importing spgrep sets
    `spglib.error.OLD_ERROR_HANDLING = False` process-wide, which turns every
    `None` test on a spglib call into a raise. All ten call sites were swept.
    The reachable ones in `operators.py`, `wyckoff.py` and `indexing/reduce.py`
    now catch `SpglibError` as well. `tests/conftest.py` sets the flag back to
    spglib's default per test, so the suite cannot see the flip. (2) A rank-2
    order-parameter family's basis is gauge-dependent across platforms: a
    component pin failed on Linux and passed on darwin. Select candidates by
    BNS number and assert spans. (3) `powder_equivalent` under `lm` refused
    fewer shells than amplitudes and read the refusal as "different". It now
    switches to `trf` and skips a family with no pattern at that d limit.
  - **Left for the maintainer.** Three modules declare the same refusal tuple
    (`wyckoff.SPGLIB_REFUSALS`, `indexing.reduce.SPGLIB_REFUSALS`,
    `isotropy.IDENTIFY_REFUSALS`); one authority would need an import across
    two subtrees. The suite pins spglib's deprecated error mode and emits
    about 1530 `DeprecationWarning`s from `test_magnetic_operators.py` alone.
    Moving the package to the new mode is its own WP. The new ATTRIBUTION row
    for closed tools sits under the open-source heading, beside `xylib`.
  - **Measured on the merged tree** (darwin/arm64, py3.12, `[dev,jax]`,
    spglib 2.7.0, spgrep 0.7.0): fast 5889 passed, 84 skipped; `-m slow`
    191 passed, 7 skipped, 1 xfailed; docs ladder 63 passed, `-W` build clean.
- **2026-09-25** — the #439 row landed from outside: PR #449
  (`mustachefeeling`), merged as `2a308ec1`, closing #439 by hand (the PR
  named it without a closing keyword). Test-only, one file.
  - **What it changes.** The spgrep oracle test no longer pins
    `(checked, agreed, declined) == (1363, 1363, 114)`. It still asserts
    `agreed == checked` and that checked plus declined covers all 1477 pairs.
    On the measured spgrep, every declined `(setting, k)` must be in
    `ORACLE_REAL_MAY_DECLINE`, the 114 pairs over 58 settings recorded on
    macOS arm64. A machine declining fewer passes, and one declining a pair
    off the list fails, naming it.
  - **What it does not do.** Which BLAS kernel decides `P n -3 m:1` at
    (½, ½, ½) is still unmeasured. The list is one machine's, so a machine
    that declines a pair this Mac returns on would fail until the pair is
    recorded.
  - **Measured on the merged tree** (darwin/arm64, py3.12, `[dev,jax]`,
    spgrep 0.7.0), run twice because main moved by one WP file during the
    first: fast 6094 passed, 89 skipped; `test_magnetic_irreps.py` 46 passed;
    `-m slow` 197 passed, 7 skipped, 1 xfailed. This Mac still declines
    `P n -3 m:1` at (½, ½, ½), checked directly.
- **2026-09-29** — M-7's frame fix landed from outside: PR #536
  (`mustachefeeling`), merged as `291dee9e` in a `/pr-review` run, closing
  #534. It was gated in one stack with #530, which shares no file with it.
  - **What it fixes.** `isotropy.moment_cartesian` rebuilt the magnetic cell
    from its six parameters through `operators.moment_to_cartesian`, which
    puts the cell in the Cholesky frame. `reflections()` puts ĥ in the
    lattice's own frame, q = A⁻¹h. The two frames agree only for an
    axis-aligned cell, so on a rotated or left-handed k ≠ 0 child cell
    M⊥ = M − (M·ĥ)ĥ was taken against the wrong ĥ. It now returns
    `moments @ lattice`, Σ mᵢ**a**ᵢ in A's frame. That fixes every M-7
    output on such a cell: intensities, M⊥ absences, `determinable_amplitudes`
    and the classes. MnO type (`F m -3 m` 4a, k = (½,½,½), a cell rotated
    140°) now gives two classes, {∥ [111]} and {in the (111) plane}, with the
    [111] candidate absent at (½½½), as Shirane (1959) and Roth (1958) have
    it. Before the fix it gave one class. The refinement path
    (`scattering.magnetic_f2`) builds Q and the moment from the same cell
    parameters and was never affected. A new test holds the two paths equal
    reflection by reflection, on a rotated cell and on a left-handed one.
  - **What it makes possible.** Class counts on rotated cells mean something
    now. **Every count measured on one before `291dee9e` is unreliable**,
    and that includes the cubic k-sweep counts and three of the six cases in
    the #455 note under Inherited (`P m m a` (½,0,½), `P 4/n:1` (½,½,0) and
    `P a -3` (½,½,½)). #534 reports that `P n -3 m:1` at (0,0,½) goes from 4
    classes to 3 with the frame fixed. That number is not re-measured here.
  - **What it does not do.** It leaves #455's seed and basis dependence
    alone. That is #532, and #535 changes how the fit's residual is
    evaluated. Both were measured before this fix and are still open. On
    their PRs the author said they would re-measure on top of it.
    `P b c m` (0.308, 0.114, 0.07) at (½,0,0) has a magnetic cell (b, c, 2a),
    a proper rotation of the parent axes, and its per-shell intensities move
    by up to 1.3× their maximum under this fix. It is one of #535's pinned
    partitions, so that pin has to be re-checked on the new frame.
  - **Gotchas the review found.** (1) A frame test on a standard-orientation
    cell cannot see this class of defect. The old `moment_cartesian` pin
    passed with the bug in place, and the new one rotates and rotoreflects
    the lattice first. (2) `INTENSITY_RTOL` is declared as a tolerance on
    |M⊥|², but `systematic_absences` applies it to |M⊥|. That predates this
    PR and was not changed by it.
  - **Measured on the merged tree** (Linux x86_64, 4 cores, py3.12.3,
    `[dev,jax]`, run as root, `origin/main` `5ac3fc0` + #536 + #530): fast
    6842 passed, 111 skipped. The fast run was on `a332029b`. #542 then
    moved main by four markdown files, and the docs, skill and hook tests
    were re-run on the rebuilt tree: 275 passed. `-m slow`: 229 passed, 14
    skipped, and 1 failed, `test_held_phase`'s ramp runaway guard (137.9 s
    against 60 s under load; it passes alone in 18.6 s; WP-1420's). The
    eight isotropy-importing files, `-m slow`, gave 35 passed. The positive
    arm reproduces the PR's table: with `main`'s `isotropy.py`, 6 of the 8
    new cases fail and the two controls pass. `-W` build clean.
- **2026-09-30** — #455's Gram path landed from outside: PR #535
  (`mustachefeeling`), merged as `44eaa091` in a `/pr-review` run. It
  addresses #455 and does not close it. `powder_equivalent` answers the same
  question as before, much faster: one evaluation is ×110-×180 cheaper and a
  cubic `P n -3 m:1` `equivalence_classes` run takes 53 s where it took
  920-2708 s. It changes no definition. #532, the seed and basis half of
  #455, is still open and now has to rebase onto this.
  - **What it does.** M⊥ is linear in a family's real amplitudes b, so a
    shell's powder intensity is bᵀG_s b, with one real PSD matrix per shell
    (`isotropy.gram`). `_fit_residual`, `powder_intensities(factors=…)` and
    `determinable_amplitudes` evaluate through the stack, and the exact
    Jacobian is 2G_s b. It agrees with the tensor path to 3e-15. That check
    cannot see a frame error, since both contract the same structure
    factors. #536's frame tests run through the Gram path and pass.
  - **Dark shells.** A shell with G_s under `INTENSITY_RTOL` of the stack's
    largest can never be lit by the fitted family. If the target is dark
    there too, the row is dropped. If the target is lit there by more than
    `rtol`, the fit returns that floor without drawing a start. This is
    exact for G_s ≡ 0 only, and the docstring now says so: a shell counted
    dark at the tolerance can still reach the target for a large enough ‖b‖.
    The dark-shell rule settles 36 of 132 cubic ordered pairs, and 12 of 16
    on each `P n m a` case.
  - **The solver.** `lm` when the live shells are at least the amplitudes,
    `trf` otherwise, since `lm` refuses fewer residuals than variables. On
    the fixed frame, `trf` on the live rows hits as often as `lm` on all
    rows, or more, on every pair measured (18→18 cubic: 11-16 of 16 against
    2-11). That is #389's rule.
  - **What it does not do.** The cubic partition is still statistical. On
    the fixed frame, 3 seeds × 3 bases give 3 distinct partitions of 2-4
    classes. S3 and S4 merge in all nine, and S1 against S2 moves. That
    rotation dependence is #532's. The 11-against-5 comparison in the PR's
    first description was measured in the wrong frame on both sides. At the
    default seed, `main` and the branch now give the same 2 classes. The
    test file does not get faster: 94.1 s of 94.3 s on an `F m -3 m`
    `analyse` is `_domain_operations` closing the grey little group in exact
    `Fraction` arithmetic once per `structure_factors` call. The PR names
    that as a separate small fix.
  - **Next, for whoever lands #532.** Its three `isotropy.py` hunks conflict
    with this one. The resolution both PRs agreed: keep #532's canonical
    basis, early stop and cap, and this PR's `grams` argument, so
    `_fit_residual(target, grams, rng, *, restarts, rtol)`, where `rtol`
    serves as both the dark-shell floor and the early stop. #532's
    `test_the_fit_stops_at_the_first_restart_that_reproduces` moves from
    `factors, shells` to `grams`. Hoist `gram(...)` beside #532's
    once-per-case `structure_factors` in `equivalence_classes`. Here it is
    built per draw, about 2.6 ms. Measure `test_magnetic_isotropy.py` once
    on the combined tree: #532's raised cap cost that file ×12-17 on `main`,
    and this path paid for most of it in round 1 (cubic tests 73-75 s
    against 207-215 s).
  - **Gotchas the review found.** `INTENSITY_RTOL` is declared on |M⊥|².
    This PR applies it to G, which is |M⊥|²-scale, so it matches the
    declaration. `systematic_absences` still applies it to |M⊥|. That
    predates both PRs and is recorded in the 2026-09-29 entry above.
  - **Measured on the merged tree** (Linux x86_64, 4 cores, py3.12.3,
    `[dev,jax]`, run as root, nothing else running, on `origin/main`
    `4de2528` with #535). Full suite with slow tests included: 7092 passed, 120 skipped,
    1 failed in 1:09:14. The failure is `test_held_phase`'s ramp runaway
    guard (81.7 s against 60 s; 18.8 s alone, WP-1420's load sensor). The
    7092 is the previous gate's 7084 plus this PR's 8 tests. `main` then
    moved by #560 (two WP files), and `test_docs_consistency` re-ran on the
    rebuilt tree: 25 passed.

- **2026-09-30** — #455's basis fix landed from outside: PR #532
  (`mustachefeeling`), merged as `3fb48679` after three review rounds, on a
  stacked gate with #541, #546 and #522 (fast 7156 passed / 101 skipped, slow
  234 passed / 12 skipped; macOS arm64, `[dev,jax]`). The PR edited no file in
  `docs/wp/`.
  - **What it adds.** `equivalence_classes` no longer depends on the amplitude
    basis (`_canonical_basis`: SVD row space, RREF, QR with positive diagonal),
    stops at the first restart that reproduces (`rtol`), and builds each
    candidate's structure factors and Gram stack once. `_fit_residual` is
    `(target, grams, rng, *, restarts=32, rtol=None)`, where `rtol` is both
    #535's dark-shell floor and the early stop.
  - **What it does not settle.** The cubic case (`P n -3 m:1` (0,0,½)) still
    gives a partition that moves with the rotation although the canonical
    bases agree to 9.2e-16, so the PR says "Addresses #455", not "Closes".
    The docstring numbers (48 % of single restarts, 21 of 32 pair-runs
    distinguishable at 4 restarts, 2 of 192 draws unreproduced in 32) were
    re-measured on #534's fixed frame. Mechanism A at 32 restarts is "usually
    enough", not a margin.
  - **Gotcha.** The fast tier stayed small by passing `restarts=4` in the tests
    whose claim is that two frames agree. A new test of that kind should do
    the same, or it pays the full 32 on every distinguishable pair.

- **2026-10-01** — #563's sign text landed from outside: PR #564. The moment
  recipe printed beside `IrrepBasis` now has the right exponent. The vectors
  are the coefficients of exp(+2πi k·R), and the FullProf mapping is stated:
  S₋ₖ = Σ C·ψ, and Sₖ its conjugate. *Done:* PR #564 (`b6dc8e3c`), merged as
  `beb48147` by `/pr-review`, closing #563 as the `### Inherited` entry of
  2026-09-30 decided. No number moved: only docstrings and the `pairing`
  string changed. The new `test_magnetic_field_convention.py` measures the
  field's active action on a supercell, over three complex-k cases, two
  zone-boundary controls and a conjugated-vector negative arm, with spglib's
  magnetic-space-group identification as a second oracle. *Gotcha:* the
  docstring cites Wills (2000) *Physica B* eq. (3) for SARAh's side, and that
  paper is not in the library. Wills (2025), *Acta Cryst.* B, "SARAh – web
  representational analysis", eq. (3) states the same D({E|t}) =
  exp(−2πi k·t), and the review asked for that citation beside the 2000 one.
  *Next:* #582 (part 1 of 5 of #565), which the maintainer freed for review on
  2026-10-01.

- **2026-10-02** — M-9's verb landed from outside: PR #592 (`66d03eaa`),
  merged as `ac91b5f0` by `/pr-review` after two rounds. `rx.solve_magnetic`
  takes a converged neutron fit with unexplained intensity and returns a
  `MagneticSolution`. It proposes k, refines one trial per powder-equivalence
  class, and ranks them by ΔBIC against a nuclear reference, then the
  magnetic-only R, then parsimony, never Rwp. It writes one magCIF per class
  on request and sets `capabilities().features["magnetic_determination"]`.
  Part 1 is `using/refining.md` § Determining a magnetic structure. The skill
  carries `references/api-magnetic.md` and the §7j routing row. *What the
  review established (round 2):*
  - **A tie inside `SOLVE_TIE_DELTA_BIC` (6.0) is not always an abstention.**
    The magnetic-only R decides when it separates the tied classes by more than
    `SOLVE_TIE_R_MAGNETIC`, then parsimony. The verdict is then `"solved"`, and
    `margin` can be negative by at most the tie width. Only when neither key
    separates them does the verdict abstain. The docs were changed to match
    the code. The 2 % in `SOLVE_TIE_R_MAGNETIC` is **chosen, not measured**:
    no run establishes where two fits of the same data stop agreeing in R.
  - **A fit stopped on its budget is listed, not ranked**, and so is every
    trial measured against a nuclear reference still short after its
    continuations (`MagneticTrial.reference_status`, `stopped_short`). A short
    reference inflates every ΔBIC against it, in the direction that turns
    "nothing to solve" into "solved".
  - Every internal fit passes `telemetry=False`. A refused trial carries
    `None` for what no fit computed.
  - **Acceptance.** Cr₂WO₆ at 4 K solves, and at 150 K the verdict is
    "nothing to solve", with no supported moment after every fit converged.
    The WP's acceptance wording put the k = 0 sentence at 150 K; measured, it
    belongs to the 4 K arm. LaMnO₃'s A-type ranks first of four.
  *Not done, and so M-9 stays open:* no `help.py` entries; the M-9 fixtures
  write no obs/calc/diff PNG beyond the 4 K winner. *Follow-ups filed in the
  review:* `MagneticSolution` has no `model_dump`, which it needs before it
  leaves provisional. `MAGNETIC_SUBGROUP_PREFERRED` carries no `where`. A
  refused row prints `None` in the table's `det` column. *Next:* #582 (part 1
  of 5 of #565), held on one `xdist_group` mark at its round 2.

### 2026-10-02 (2nd session) — #565's isotropy certificates, part 1 of 5

Two candidate models a powder cannot tell apart can now be *proved* apart
where the data allow it, instead of only failing to be joined by random draws.
Part 1 of issue #565 landed from outside: PR #582 (`b34d125e`), merged as
`9ca91dc3` by `/pr-review` after three rounds. `isotropy.powder_relations`
returns a `PairVerdict` per ordered pair, carrying the certificate that
decided it. The certificates run on every ordered pair, and the draws are
skipped on a pair union-find has already joined. Two certificates prove a pair
apart: *absence* (a shell one model lights that the other leaves dark) and
*subspace* (the intensity span leaks). A Gram stack with no gap at the rank
cut gives no subspace certificate, since its span would be a choice of
tolerance. *Measured (the PR's, quoted in the docstrings):* the default draws
give the four classes of the known answer on `P n -3 m:1` at (0, 0, ½) in 78.3
and 78.4 s, against 134.9 and 135.6 s at three draws everywhere (one Linux
x86-64 core). Over every proved-apart pair of five candidate sets, the
smallest margin between a certificate's cut and the draws' `rtol` is 4.1e-2.
*Gotchas:* a certificate does not read `rtol`, so a caller passing `rtol`
above about 4e-2 gets certificates that split pairs the draws would join. That
is stated in `PairVerdict`, not gated, and gating it is left to part 2's
Farkas dual. `test_every_sampled_edge_prints_the_draws_it_actually_made` pins
fit outcomes at one seed and `restarts=4`, and the nightly's Windows leg has
not run it yet. *Next:* #565 part 2.

- **2026-10-06** — #679's displacive isotropy group landed from outside: PR
  #680 (`8c9bbc1a`). A displacive candidate's group now takes the coset
  character ε(Δ), so an element acting as −D is enumerated and the
  anti-translation is no longer emitted as a pure translation. The S10 tilt
  irrep of `P m -3 m` at R now gives Howard & Stokes's (1998) six subgroups,
  and the manual cites that paper beside them. The slow Ba₂FeSbSe₅ S3(a,b)
  pin moves from an order-2 group with 24 atoms to order 4 with 12, and its
  comment now gives the child's 40 atoms. The review took three rounds: the
  re-pin, then the atom arithmetic and the citation. The last round was gated
  on a six-PR stack replayed onto `65a78ab7` (macOS arm64, `[dev,jax]`, full
  suite 8724 passed, 110 skipped, 1 failed on a golden that fails on bare
  `main` on that machine too). *Gotcha:* the merged child is smaller, so
  anything 1419 built on the 24-atom S3(a,b) child should be re-checked.
  *Next:* unchanged, #565 part 2.

### 2026-10-06 (2nd session) — #607 and #608 landed from outside

Two issue-triage items from this WP's Inherited list are now on `main`. A
candidate's `verified` flag now checks the operator list it is labelled
with, so a wrong anti-translation or time-reversal sign shows as a failure
instead of a relabelled group. And the candidate table's domain column now
counts domains: [G_k1′ : H] within one arm and [G1′ : H] over the star,
where it used to print the conjugate-direction count, about half that.

*Done:* PR #785 (`977371f5`, issue #607) adds
`MagneticCandidate.verification_failure`. It runs two checks. First, every
operation of `self.group` must leave each configuration unchanged under
`_apply_domain`. Second, the existing per-atom stabiliser check runs.
`in_allowed_span` is now `verification_failure() is None`, and each
`verification_reason` says which check failed. PR #786 (`2fecaa4b`,
issue #608) adds `CandidateSet.domain_counts()` (Izyumov, Naish & Ozerov 1991) and
prints both counts as `domains/arm` and `domains`. The docstrings of
`OrderParameterDirection.conjugates` and `isotropy_directions` now say what
`conjugates` counts. Both were reviewed by `/pr-review` and gated in a
four-PR stack (#778, #786, #785, #769) on `4b120b8a`. On macOS arm64,
`[dev,jax]`, the fast suite gave 8469 passed, 103 skipped, 1 failed. The
failure is the `toy_anomalous` golden, which also fails on bare `main` on
macOS 26 (#760). The full `-m slow` suite gave 290 passed, 12 skipped,
0 failed. `main` after the merges is content-identical to the gated tree.

*Gotchas:* check 1 tests that the group fixes the family (H ⊆ the family's
stabiliser), not that H is the whole stabiliser. The field-stabiliser
oracle in `tests/test_magnetic_isotropy.py` remains the equality test.
`domain_counts` raises if a candidate's order does not divide the grey
little group's. Every candidate group is built from little-group elements,
so the raise is unreachable, and `__str__` calls it unconditionally. #772
(#565 part 2, also this WP's) edits the same `isotropy.py` and was not
reviewed in this round.

*Next:* unchanged, #565 part 2.

### 2026-10-07 — #565's isotropy certificates, part 2 of 5

A pair of candidate families can now be proved apart one draw at a time. A
draw of family `a` that `b`'s first fit misses goes to a Farkas dual on `b`'s
live shells. A certificate y with M(y) ⪰ 0 and y·t < 0 proves that no
amplitude vector of `b` gives that draw. Part 2 of issue #565 landed from
outside: PR #772 (`ade590d5`), merged as `9481a4a0` by `/pr-review` after two
rounds. Each `PairVerdict` now carries `d`, `witness` and `dual`. `d` brackets
the relative L2 distance from the draw to `b`'s image, and the frozen
`Witness` lets `_verify_witness` re-check a certificate without the
generator. `weights=` is a new keyword on the four entry points.

*Done:* round 1 found two items. The exact LDLᵀ certifies the projected stack
PᵀG_sP, while its docstring read as a proof about the full stack. Round 2
states the claim as it stands: the kernel is taken as structural, and
`kernel_residual` records what the exact check does not cover. The quote
target is now floored at `FARKAS_FLOOR`, pinned by
`test_the_quote_target_is_never_below_the_accept_floor`. Round 2 was gated on
`2651649a` merged with the PR (macOS arm64, `[dev,jax]`, nothing else
running). The fast suite gave 8640 passed, 106 skipped, 2 failed. Both
failures also fail on bare `main` on that machine: the `toy_anomalous`
golden (#760) and
`test_indexing_reduce.py::test_the_reduction_map_takes_a_to_f_where_the_reduction_does`,
which is green on Linux CI. The full `-m slow` suite gave 292 passed,
12 skipped, 0 failed. `main` after the merge is content-identical to the gated
tree.

*Gotchas:* the contributor plans to restate the claim on the full stack in
part 3 by tightening the kernel guard. A guard on r_K alone cannot make M(y)
PSD on the full stack, because the kernel block is not sign-definite. It can
bound the kernel's share of Σ y_s I_s only given a bound on the moment's
amplitude along K, and the round-2 review asks part 3 to say which it proves.
`test_the_s1_s2_pairs_of_the_known_answer_are_proved_by_stored_witnesses`
took 56.7 s in round 1, the slowest fast test. The review lists four cost
cuts the contributor deferred to later parts. `Witness.exact` can only be
True and nothing reads it yet.

*Next:* #565 part 3 (isometry, span, propagation).

### 2026-10-08 — #724's `tie_to_parent` opt-in

A k ≠ 0 trial can now take its nuclear freedom from the parent. The Inherited
entry for issue #724 landed from outside as an opt-in: PR #746 (head
`190f9f7e`), merged as `05a4fbe2` by `/pr-review` after four rounds.
`solve_magnetic(tie_to_parent=True)` holds the child cell at the parent-derived
cell through `Refinement.hold("phases.*.cell.*")`, on every fit of a tied trial.
It also ties the child Biso of each parent site to one another, and the nuclear
reference takes the same holds and ties, so ΔBIC compares equal free sets.
`SOLVE_B_TIED_PER_PARENT_SITE` (info) says it was applied. The default is
`False`, and the result is then what it was before.

*Done:* round 2 found a plan spelling the cell another way (`phases.0.cell.*`)
could free the child cell. The hold fixes that, pinned by
`test_a_plan_spelling_the_cell_another_way_cannot_free_it`. `_without_cell` is
`dataclasses.replace`, so the plan keeps its own fields. The trial fits pass
`telemetry=False`. *Gate:* stacked with #744, #776 and #801 on `5d1f5f67`; the
results are in WP-1805's 2026-10-08 entry. The two slow failures are #820's,
and both are in this WP's area: `test_pair_diagnostic_class.py` (red on the
Linux nightly since #743) and the Cr₂WO₆ 150 K "nothing to solve" test (red on
macOS arm64 only). Both also fail on `main` without this PR.

*Open, the maintainer's:* whether `tie_to_parent` becomes the default, which the
issue proposes. The ΔBIC comparison of free against tied child B on planted
values is the test that would show the option earns that. The contributor was
told that mode amplitudes are WP-1419's, and to check with the maintainer
before opening its first PR.

*Next:* #820, then #565 part 3 (PR #809, waiting on a rebase).

### 2026-10-08 (2nd session) — #565's certificates part 3, and #820's first test

Two more of this WP's PRs merged from outside. Two candidate models whose
shell-intensity matrices differ by one orthogonal change of amplitude basis are
now proved powder-equivalent without a draw, and every verdict proved for one is
carried to the other. Separately, the slow pair-diagnostic test no longer fails on
Linux.

*Done.* PR #809 (#565 part 3 of 5, head `af235c21`) merged as `209f0a8f` after two
rounds. Round 1 found two defects, each fixed with a test that fails on the old
source: the `(j, i)` isometry verdict carried Q where it needs Qᵀ, and a carried
proof replaced a drawn direction and reset its `draws` to 0. PR #829 (head
`f87d46f6`) merged as `119c0b19`. It answers the first half of the #820 item under
`### Inherited`: the test never passed on Linux, from the commit that added it, so
the stale part was the expectation. Class 0's ρ(Mn1, Mn2) is −0.498 on Linux and
−0.962 on one Mac venv, either side of `MOMENT_PAIR_RHO_MIN` = 0.95, so the test
now asserts at least one pair.

*Gate:* stacked with the run's other merges (#829, #825, #809, #754, #749, #815)
on `main` `a3f9140a` as `166d362e`, macOS 26.6.2 arm64, `[dev,jax]`. The full
suite, fast and slow together, gave 9231 passed, 116 skipped, 1 xfailed and 2
failed. Both failures also fail on `main` alone on that machine: `toy_anomalous`
(#760, which open PR #828 fixes) and a hypothesis counterexample in
`test_indexing_reduce.py`. `main` after the merges is content-identical to that
tree.

*Gotchas.* The Mac's class 0 covariance is 3-10× wider at the same χ², and one of
its class 0 stages ends on `STAGE_MAX_ITER`. That is still open on #820, with the
150 K test. Round 1's non-blocking list for #809 (Part 2 equations for the
congruence and the guard, a Weyl citation, `_svd_rows` returning `None`, the
repeated `_certify`, chain-only isometries) was left by agreement.

*Next:* #820's second half, then #565 parts 4 and 5.

### 2026-10-11 — #565's certificates part 4

One more of this WP's PRs merged from outside. A candidate family whose
shell-intensity matrices are another's pulled back through a fixed amplitude map,
up to one scale, is now proved contained in it without a draw. A proved
separation then travels along every proved containment, and by a sign-free bound
to a third family that reproduces its witness draw.

*Done.* PR #853 (#565 part 4 of 5, head `83715775`) merged as `8c5c6879` after two
rounds. Round 1 found two defects, each fixed with a test that fails on the old
source. The transfer's cone bound covered only b's projected stack, so a
near-kernel with r_K up to `INTENSITY_RTOL` could leak past margins as small as
1.7e-9; `_transfer_margin` now subtracts r_K·Y·(2ρ + ρ²) and widens Γ by
1 + ρ². And `_propagate` dropped the `Transfer` record, so the fit-transfer loop
read a copied verdict's witness as its own draw. Three statements were brought
into line with the code, among them the factor n_a on the `Containment` and
`Isometry` residual bounds.

*Gate:* Stacked with #870, #823 and #822 on `main` `b7df6a10` as `a3495a34`,
macOS arm64, `[dev,jax]`, nothing else running: fast 9173 passed, 115 skipped, 1
xfailed and 1 failed (#843's Hypothesis case); slow 305 passed, 12 skipped.
`main` after the last merge (`8c5c6879`) differs from it only by three
docs-and-CI merges (#879, #881, #874) that landed between #823 and #822. The
fast suite on `f7ab7096` with #853 gave the same counts, and nothing the slow
suite runs changed.

*Left open, by agreement:* `_powder_equivalent` recomputes the little group;
`Witness.margin` is never re-checked; the fit cache is keyed on
`id(v.witness)`; `ISOMETRY_RESIDUAL`'s docstring; the LAPACK citation lacks its
authors and year.

*Next:* #565 part 5, then M-8, M-9's `help.py` entries, Part 2 and the M-9 PNGs.

### 2026-10-14 — #820's option (a), and #795's citation fix

Two outside PRs merged in the PR review. The 150 K acceptance test no longer
asserts which side of the 3σ gate its pair lands. It holds the class-3 pair to
bands, and the gate's own logic has tests of its own.

*Done.* PR #953 (head `0dc2c20e`) merged as `cfcc44d5` and closed #820. It is
option (a) as decided on 2026-10-11, with the bands re-derived from the class-3
pair after #918 and #923: sum 0.3-0.8 μ_B and esd 0.1-0.5 μ_B, against
0.5183 ± 0.2501 μ_B on macOS arm64 and 0.518 ± 0.250 on Linux. Each edge sits at
least 0.1 μ_B from every value measured, the pre-WP-1938 0.606 ± 0.202 included.
The test keeps the verdict, ΔBIC ≤ 0 and the trial caveats, and adds the nuclear
reference's convergence. Two new tests in `test_magnetic_solve.py` hold the gate
on constructed pairs at twice and half `MOMENT_SUPPORT_SIGMA`, and at
`MOMENT_FLOOR_MU_B`. PR #945 (head `c71e6ed4`) merged as `2e8d4a8d`:
`minus_k_is_k`'s docstring now cites the FullProf manual § Propagation vectors,
eqs 3.47-3.54, as the module docstring does. That settles the mismatch the
2026-10-08 #795 entry recorded.

*Gate:* the two stacked on `main` `2cbd7363` as `b1c43d37`, macOS arm64,
`[dev,jax]`, nothing else running: the full suite gave 10062 passed, 144 skipped,
1 xfailed in 28 min. `main` after the second merge equals that tree.

*Reviewed, not merged:* PR #936 (#565 part 5), round 1 at `efa7bc83` with five
items. The consistency loop's round cap is below the supply it claims. A
`refuted_by` mark outlives a class split. The fit cache keyed on `id(v.witness)`
now lives across rounds, which part 4's agreed leave-open did not cover. A pair
keeps reason "joined" after a proof. And a table header names the wrong
certificate.

*Next:* #936's round 2; then M-8, M-9's `help.py` entries, Part 2 and the M-9
PNGs.
