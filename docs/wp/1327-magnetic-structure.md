# WP-1327 — a magnetic structure: state it, refine it, report what the powder cannot see

Milestone: magnetic · Status: 🔄 2026-12-23 — every task has landed; #1907's restore case merged as PR #2247 (2026-12-23), its second half open: PR #1731 (the exact angle columns in every solve, issue #1404's ruling) and PR #1908 (the flat-moment hold at a moved cell angle, #1907's first half) merged 2026-12-07; closing the WP is the maintainer's, and a close must place the open `### Inherited` items
Depends on: 1326 (the satellite reflection list)
Priority: P2 2026-09-23 — the open milestone's core; the moment and its hold start without 1326's list

## Goal

A moment can be stated on a site of a nuclear phase, under a magnetic
symmetry given as an explicit operator list, and refined against a
constant-wavelength neutron histogram with the nuclear model, sharing its
scale. The result reports moment magnitudes with esds, marks the direction
components a powder average cannot determine as unmeasured rather than
small, names the form-factor approximation in force, and holds a moment the
data does not support at zero instead of returning a confident number.

## Context

Second rung of the magnetic scattering track (ROADMAP § Unscheduled; the
un-fencing is recorded in DESIGN.md under *Scope discipline*). WP-1134
shipped the CW-neutron instrument this needs: `NeutronSource`
(`kind="neutron_cw"`), `crystallography/neutron.py`'s Sears table, and the
per-radiation species walk in `model/forward.py` (`compile_phase_sites`
resolves b on a neutron source and f₀ on an X-ray one). WP-1134 fenced
magnetic scattering as "a discussion to raise"; this WP is the discussion,
settled.

### The physics, restated because it decides the shape

- **The magnetic structure factor** for a reflection at Q (FullProf manual
  eqs 3.47–3.50, in the maintainer's corpus; Halpern & Johnson 1939 for the
  interaction vector):

  ```
  F_m(Q) = p · Σ_j occ_j · f_j(Q) · T_j · Σ_s ε_s·det(R_s)·R_s·m_j · exp(2πi Q·(R_s x_j + t_s))
  I_mag  ∝ |F_m|² − |Q̂·F_m|²          p = γ r₀ / 2 = 0.2695 × 10⁻¹² cm per μ_B
  ```

  where s runs over the magnetic operators, ε_s = ±1 is the operator's
  time-reversal sign, and det(R_s)·R_s is the action on an *axial* vector.
  Only the component of F_m perpendicular to Q scatters.

- **A moment is an axial vector, and the package's Rᵀ trap applies with a
  twist.** hkl transforms by Rᵀ, a tensor by R·U·Rᵀ, and a moment by
  det(R)·R with the time-reversal sign on top. The transposed set is a group
  too, so a dimension count passes in every crystal system with the wrong
  action; the guard is the one root CLAUDE.md gives for `adp_basis`: assert
  that a known allowed moment lies in the derived span, never how many
  directions the span has.

- **The powder cannot see every direction** (Shirane 1959). |F_⊥|² is not
  constant over the nuclear Laue orbit of Q, because the moment direction
  breaks the Laue symmetry, so "one representative times multiplicity" is
  wrong here and the structure factor returns the *orbit average*, the same
  shape `structure_factors_squared` already takes for the Friedel average
  under dispersion. After that average, a cubic collinear structure gives an
  intensity independent of the moment direction, and a uniaxial one measures
  only the angle to the unique axis. Those are flat directions of θ, and the
  package already has the rule for them: an equilibrated normal matrix, a
  gradient-free column named by `ParameterTable.unmeasured_rows`, an esd that
  is absent rather than zero. The design consequence is the parameterisation:
  refine a moment as modulus and angles in the allowed subspace
  (`atoms.j.moment.dof.k`, absolute like an ADP basis), so that an
  undeterminable direction is a *column* the rule can name; Cartesian
  components would put the flat direction along a rotation no column owns.

- **The form factor is the dipole approximation, and ⟨j₀⟩ alone is not it.**
  f(s) = ⟨j₀⟩(s) + (2/g − 1)·⟨j₂⟩(s), s = sinθ/λ, each ⟨jₙ⟩ an analytic
  three-Gaussian-plus-constant fit (Brown, ITC Vol. C § 4.4.5; ⟨j₂⟩ carries a
  factor s²). For a spin-only 3d ion g = 2 and the ⟨j₂⟩ term vanishes; for a
  rare earth it does not, which is why FullProf's table names Ho³⁺ twice
  (`MHO3` as ⟨j₀⟩, `JHO3` as ⟨j₀⟩ + c₂⟨j₂⟩; manual § form factors). The
  output names which form was used per species. A magnetic ion absent from
  the table is refused by name, never mapped to a neighbour (issue #202's
  rule on a new table). The coefficients are transcribed from ITC Vol. C with
  attribution, as the Rouse table was; not from GSAS-II (spec-only under its
  grant-back clause) and not from a file shipped inside a GPL distribution
  (McPhase's table travels with Dans_Diffraction; the numbers are Brown's,
  the file is not ours to copy).

- **One scale.** The nuclear and magnetic contributions of a phase share
  `Phase.scale`. A separate magnetic scale is the easiest way to a plausible
  fit and a wrong moment, and it is not offered.

- **The off state is zero, and it is flat.** |F_m|² ∝ m², so the moment's
  Jacobian column vanishes at m = 0: a moment seeded at zero cannot move, and
  a moment refined against a paramagnetic pattern collapses to its floor
  with the direction columns going flat as it does. That is WP-1301's shape
  (a phase the data cannot see is a flat direction, held for the stage,
  never bounded), applied to a moment block: hold every direction DOF while
  the modulus sits at its floor, release when it lifts, record the hold in
  `StageResult.held`, and report it. The null test below is the guard.

### The shape we chose, and what we rejected

**Chosen.** A moment is a site attribute (`Atom.moment`, opt-in like
`Atom.aniso`), stored as components along the crystal axes in μ_B (the
magCIF `_atom_site_moment.crystalaxis_*` convention) and refined through
derived DOFs. The phase's magnetic symmetry is an explicit operator list
(`Phase.magnetic_symmetry`: xyz strings with the time-reversal sign, plus
magnetic centrings), the magCIF `_space_group_symop_magn_operation.xyz` and
`_space_group_symop_magn_centering.xyz` form, with the BNS/OG symbol carried
as metadata and never resolved by rietx. A commensurate k ≠ 0 structure is
stated in its magnetic supercell with the parent's k recorded, which is what
the same file format does; the satellites of WP-1326 are then the
supercell's own reflections, so one reflection list serves the nuclear and
the magnetic contribution and one scale multiplies both. The cost is the
supercell's atom and reflection count (2× for a doubled axis), measured and
recorded at landing.

**Rejected.** (1) Resolving a Shubnikov symbol to operators inside rietx:
gemmi carries no magnetic groups (checked on 0.7.5), and every route a user
has to a magnetic structure (MAGNDATA, ISODISTORT, k-SUBGROUPSMAG, the
GSAS-II tutorials) already emits the operator list. (2) FullProf's separate
magnetic phase sharing the nuclear cell: it doubles the specimen's mass in
`phase_zmv` unless excluded by hand, needs two scale factors kept equal, and
PR #221 had to write a test around the consequence. A site attribute makes
the trap unreachable: `phase_zmv` reads species, occupancy and multiplicity
and never sees a moment. (3) A propagation vector plus basis vectors from
representation analysis: what an incommensurate structure needs and this
track fences; a user with basis vectors has an mcif from the same tool.

**Radiation.** The term enters a `neutron_cw` histogram only. On an X-ray
histogram of a joint fit it is identically zero, and a structure carrying a
moment refined against X-ray data alone gets a diagnostic saying the moment
was never observed (name fixed at landing, with its skill row).

**The derivative chain.** A moment DOF is a new derivative path. Under the
`_make_jacobian` gate it takes the whole-model FD column until a branch
claims it, which is correct and slow; the branch lands with the
`test_cross_backend.py` configs that cover it (root CLAUDE.md: the configs
grow whenever a derivative path does), and the traced twin in
`backend/traced.py` either carries the term or declines by name.

**Prior art, concepts only.** FullProf (Fourier components per k, a separate
magnetic phase), GSAS-II (magnetic space group in the BNS setting, moments
on the atoms of the same phase, the magnetic supercell for k ≠ 0), Jana2020
(magnetic superspace groups). `ATTRIBUTION.md`'s fences apply; the data-table
rule above applies to the form factors.

### Inherited

- **2026-12-26, from WP-1949: a live preview does not carry a moment's components (#1626).** `EventStream(callback,
  preview=True)` hands over every moving path's value. A moment's Cartesian components are locked rows that are
  refreshed only at commit, so a viewer drawing moments has only the moment's own directions. Not built: no user
  has asked.

- **2026-12-24, from WP-2354: three open points on a moment angle's profile interval, all Mike's.**
  WP-2354 made the interval of an angle at an even direction opt-in and left these as they were.
  (1) An angle under `MOMENT_ANGLE_FLAT_ROTATION` still gets its interval unasked, by his ruling on
  #1576 (2026-11-18). His split on #1075 (2026-12-10) was asked about a direction the symmetry
  fixes, so whether it covers this case too is unsaid. He was asked on PR #2604
  (2026-12-24). If it does, `report.magnetic.conditional_angles`
  goes, with its call in `attach_stationary_intervals`.
  (2) Where the round's only angle column is a named variable (`vars.phi`), `flagged_moduli` builds
  `vars.phi.dof0`, which is no row. The modulus then gets no interval, and the finding does not say
  its esd assumes the direction. Read from the code, not run. Older than WP-2354.
  (3) The finding points at `Refinement.profile_interval` for an angle with no half-width, which the
  call refuses, since it has no scale to step in. No fit is known to reach it. Older too.
- **2026-12-19, from the issue triage (#2340, a proposal on a stored format): the
  reflection table's `f_squared` on a magnetic phase, and a column for the magnetic term.**
  A follow-up to #613, which #633 closed by documenting that a `"total"` row's `f_squared`
  is the nuclear ⟨|F_N|²⟩ alone while its `intensity` is built from ⟨|F_N|²⟩ + p²⟨|F_⊥|²⟩.
  This WP owns the magnetic structure factor and the report, and no WP cites #613. Reproduced
  at `46aab583f` (Windows, `[dev]`) with the issue's MnF₂ script (136.499, 4.6 μ_B, CW
  neutron 2.4 Å, seed 1): the CSV row for (1 0 0) reads `f_squared` 0 beside `intensity`
  902.11639, the largest in the table, and nothing in the file says the column is nuclear.
  The refinement CIF writes `.` for every row of a phase carrying moments
  (`io/cif/powder.write_reflection_loop`), so two files carrying one quantity treat it
  differently. **Options in the issue:** (a) leave `f_squared` empty on such a row, as the
  CIF does; (b) add a column for p²⟨|F_⊥|²⟩ and name `f_squared` as the nuclear term in the
  header and docstring (the reporter's pick, (a) the minimum); (c) make `f_squared` the sum,
  rejected by the reporter since it changes a settled column's value under the same name
  and two tests pin today's value; (d) keep today's behaviour. If (b), the new column goes
  into #2135's `BANK_REFLECTION_COLUMNS` too (WP-2075). **Decision owed: Yue's**, since it
  changes a stored format (the CSV columns, and whether the CIF keeps `.`), which he keeps on
  the magnetic path (#1075 terms). Its sub-choices are the column's name and place, what a
  `"nuclear"` or `"magnetic"` component row holds in it, and the CIF item (no vendored
  dictionary defines a `_refln` item for a magnetic F², so it would be private).

- **2026-12-19, from the issue triage (#2280, #2282, and #2281's second part): three reports
  on `magnetic_supercell`'s child group.** This WP owns the k ≠ 0 supercell (handover
  2026-09-26), and the three share its seam: the group a built child states, and the
  `nuclear_group` build that makes it. Combined here because one session would do them
  together. #2281's first part, the verdict sentence, is WP-1418's entry of this date.
  - **#2280 (a bug): the stated symbol drops translations of the magnetic group's nuclear
    part, silently.** H is the set of nuclear operations of `st.group` (ε dropped,
    translations kept). Reproduced at `46aab583f` (Windows, `[dev]`) on NiO (F m -3 m, a =
    4.1771 Å, k = 0, `nuclear_group="magnetic"`): 166.101 states `R -3 m:R` with |H| = 48
    against 12 in the symbol; 12.62 states `A 1 1 2/m`, 16 against 8; 2.4 states `P -1`, 8
    against 2; none carries a diagnostic. A second 12.62 candidate already takes the
    unnamed form (`C2/m [unnamed in a,b,c]`, `CHILD_GROUP_UNNAMED`). The reporter shows
    `check_group_is_structure_symmetry` enforcing H, not the symbol: it refuses a 1e-3 move
    of `Ni_2` that breaks an operation of H the symbol lacks (not re-run here). The
    `"parent"` branch shows the same shape on a toy P4/mmm cell at k = (0, 0, ½) (not
    re-run). **Proposed:** state the child's group by symbol only when the symbol's
    operations carry all of H, and otherwise as the operator list with the label naming H's
    type, the extra translations and the transform (extending the unnamed form above). **The
    reporter's question:** on `"parent"`, is the stated symbol meant to be the parent's group
    carried into the child cell even when H carries more? If so, the proposal there is the
    label only. Mike's (magnetic path, #1075); WP-2221 (🔄) owns how an unnamed group reaches
    the report, so a change of label passes through its consumers.
  - **#2282 (a cost): the `"parent"` build of one NiO child takes about 43 s against 0.13 s
    for `"magnetic"`** (the reporter's Mac, at `ad636eb40`; candidate 15.90 at k = (½, ½,
    ½), child 2a, 2b, 2c stated through `group=` and `transform=`; both return 128
    operations). The profile puts the time in `operators._close`, which multiplies every
    pair of a growing list both ways in `Fraction` arithmetic (56 million
    `Fraction.__new__` calls). The timing was not re-run here; `_close` at `46aab583f` is
    the pairwise loop the issue describes, unchanged since. **Proposed:** a closure that
    uses the group's shape (a transformed list plus lattice translations) and returns the
    identical operation list, checked by equal lists before and after on this case. A speed
    change that leaves the model as it was (DESIGN-RULES Rule 5, *Arithmetic accuracy*), so
    it needs no ruling.
    **Fixed 2026-12-28**: `_close` multiplies by a few generators instead of by every pair. The issue's build
    went from 221 s to 4.4 s on the Windows 3900X with the same phase and operation lists, and from 105 s to
    1.8 s when both were run again on 2026-12-31. The parent's
    group there has 1536 operations. What is left is split between the
    closure and `_closure_gap`'s check of the full table. Two pairwise loops stay. `isotropy._close_operations`
    closes at most 32 operations and took at most 0.21 s of a `candidates` call on four parents.
    `superspace.operators._close` was not timed, and the order it returns picks representatives.
  - **#2281's second part (a question): can the `"parent"` build carry the Γ strains the
    candidate's group allows?** Reproduced at `46aab583f` on the toy P4/mmm cell (Mn at the
    origin, O at (0, 0, ½), O at (½, ½, 0.2)), k = (0, 0, ½), `parent_cell=True`: the
    strains in `st.phase.parent_cell.strain` for 124.360, 51.298, 63.466 and 11.56 are 0, 0,
    0, 0 under `"parent"` and 0, 1, 1, 2 under `"magnetic"`. So a solve on the default
    route has no strain to free. If the build cannot carry them, the reporter asks that the
    verdict say strain was not tested (WP-1418's entry). Mike's (magnetic path, #1075).

- **2026-12-17, from [2374](2374-the-agent-written-tests-measured.md) (the planted-error
  measurement of the agent-written tests): the stationary-angle finding's wording is
  asserted by no test (message text).** PR #2188 came from outside and names no work
  package. This is the open one that owns the magnetic report. WP-2374 planted small errors,
  one at a time, in the lines PR #2188 wrote and ran every fast test that executes each
  line. Each error below changes a result or a message, and no test fails. These are missing
  tests: no defect was found in the code. The judge's reading of each, and the test that
  would catch it, are in `2374-measure/rulings/rulings-*.json` under the fault id. Line
  numbers are those of `4e4e190eb`. Checked on main at `28b7054f2` (2026-12-17): every
  faulted line is still there and none is caught by a test changed since (how: WP-2374's
  handover entry of that date).
  - `moment_angle_stationary_diagnostics` (`report/magnetic.py`, 2188-01, -02). It writes
    "Moving it onto" for one zeroed angle and "Moving them" for several, and the tests
    assert neither. Missing: the pronoun for one angle and for two.

- **2026-12-08, from [2347](2347-a-cost-grows-no-faster-than-its-problem.md):
  `_partition_into_child_orbits` is O(N²) in Python.** WP-2347's scaling audit
  (inventory row B6) timed `crystallography/magnetic/supercell.py`'s partition
  at 0.57, 2.0 and 6.2 s for 240, 480 and 960 entries, with the same shape
  near lines 1038, 1069, 1133 and 1725. A dict keyed by the rounded wrapped
  position makes it linear. Nothing is filed for it: it is a cost on a large
  child cell, recorded here for whoever next works on the supercell.
- **2026-12-08, from [2308](2308-the-extinction-symbols-against-published-space-groups.md):
  the Moussa question is not settled by WP-2308's.** WP-2308 brought the maintainer whether a
  published space group from another specimen validates under Rule 2. A blind check found
  the Moussa case differs in two ways, so his answer there does not carry over unread. A
  moment depends on the specimen (oxygen content moves LaMnO₃'s magnetism), where a space
  group of a stable phase does not. And Moussa's value is a powder refinement under the same
  kind of magnetic model, so it can share the model's error (Rule 2's test for a reference
  that only verifies). Placing the LaMnO₃ row stays Mike's under the magnetic-path trigger.

- **2026-12-01, from the issue triage (#1907, a bug; its first half in PR #1908): a stage
  that frees a cell angle releases the flat-moment hold at the answer.** `moment_frame`
  (`crystallography/magnetic/moments.py`) orthonormalises the allowed basis in the metric of
  the cell the stage compiled at, while `magnetic_f2` reads the components through the live
  cell. Once α moves inside the stage, a turn on the frame's coefficient sphere is no longer
  a rigid rotation, so the answer-time probe (`refine._flat_moment_scan` →
  `_flat_rotation_axis`) sees the invariant rotation move the pattern by more than
  `MOMENT_DIRECTION_SUPPORT` (1e-6) and releases the hold. The reporter's synthetic NiO on
  R-3m:R (BNS 2.7) then reports |m| with no esd or an esd of 554-812 μB, and
  `MOMENT_UNSUPPORTED` for a modulus measured to 0.5 %. Two expectations: (1) the hold
  acts whatever cell parameter the stage frees; (2) a singular covariance along a flat
  rotation is reported beside `FLAT_DIRECTION`, never as `MOMENT_UNSUPPORTED`. PR #1908
  (mustachefeeling, merged 2026-12-07 as `08459ea8e`) does (1) by rebuilding the frame at the answer's cell
  (`ParameterTable.reframe_moments_at_values`) and leaves (2) open here; the #1576 guard
  shares the probe. Checked against the tree at `adc4fcd79`: the three functions and the
  1e-6 constant are as the issue names them; the NiO table was not re-run. Both
  expectations are magnetic-path calls, so Mike's under #1075. *Re-run
  2026-12-08 at `be05e4760`* (macOS arm64, `[dev]`, the issue's script): all
  four arms hold `dof2`, |m| 1.9434-1.9436 ± 0.0082 μB (1.9416 ± 0.0113 for the
  `a`-only arm at seed 60.002), and none fires `FLAT_DIRECTION` or
  `MOMENT_UNSUPPORTED`. So (1) holds on `main`, and no arm of the script reaches
  (2). The issue stays open for (2): closing it would decide a magnetic
  diagnostic, which is Mike's, and he left it open after #1908.

- **2026-11-28, from the issue triage (#1832, a bug): `magnetic_supercell` refuses
  a parent with a co-occupied site and blames the cell transform.** Mn₃ReO₆ in
  `P 1 21/n 1` (10 K deposit, doi:10.7488/ds/1359) has Re1 (Re, occ 0.817) and
  Reb (Mn, occ 0.183) at one position, (0, ½, 0). With MAGNDATA 0.551's own
  transform `2a,2b,c;0,0,0`, the call raises "one orbit … joins atoms from more
  than one parent site ([5, 6]) … which means the cell transform is wrong".
  Checked at `02341ffdb`: in `crystallography/magnetic/supercell.py`,
  `_partition_into_child_orbits` (`:902`) merges the child images of the two
  co-located atoms through `_same_site`, and the parent-index test (`:936-942`)
  then fires. The reporter says the same call passes with Reb removed; not
  re-run here. Co-sited magnetic atoms are already a ruled case elsewhere on
  this path (WP-1418's 2026-11-19 entry, #1692: the support test reads
  Σ occ·f·m). The reporter offers two fixes: carry the mixed site through, so
  each species keeps its own child atoms at the shared positions, or refuse
  with a message naming the co-occupied site. Which one is a magnetic-path
  design call, so it is Mike's under #1075. It goes to him on the issue and is
  not ruled here. Either way the message stops naming the transform for a
  case the transform did not cause.
- **From WP-2060 (2026-11-07, PR #1459): an angle's unasked interval can come from a fit that
  missed its minimum, and nothing says so.** Mike's ruling on #1075 withholds a flagged site's
  *modulus* profile when its refits find the data χ² a whole cut or more below the fit; the
  angle intervals beside it carry no such guard, since the ruling is about moduli. One probe
  shows the sibling: two-site set with Mn2 simulated at 0, seeds 0 and 2, macOS arm64, on
  the branch. On seed 2 both polar-angle profiles found χ² 5.10 and 5.31 below the fit against a cut
  of 4.89, and their intervals are still quoted. Whether an angle's interval takes the same
  withhold-and-refit rule is a magnetic-path decision, so it is Michael's. Also open from
  WP-2060's 2026-11-02 entry: a refit of a fit whose angles the test zeroed does not reproduce
  that fit's χ² (8 of 20 seeds there; 32 of 80 in Mike's runs), not diagnosed.

- **2026-11-05, from the issue triage (issue #1404): turning the analytic angle columns on in
  the solve path is Michael's ruling, and it waits there.** PR #1403 lands the branch as
  machinery and no solve asks for it. Issue #1404 holds what is left: the escape from a
  symmetry-fixed start (a seed like `SEED_TILT`, the curvature-sign step #1207 would allow, or
  the forward difference kept for such a start), the evidence that choice owes, and whether a
  solve reaches the branch unconditionally or through a visible option. These are magnetic-path
  decisions, Michael's since #1075 (Yue's offer 2026-11-03, accepted 2026-11-04, which names
  #1404 as the next ruling). The issue's comment of 2026-11-04 adds a condition: the escape must
  also reach the modulus profile's refits and a start exactly on the direction. The issue's own
  numbers run on the PR's head, so they were not re-run in this triage. On main at `541f0daf7`
  there is no `moment_angles` keyword yet. Nothing here waits on Yue, except a stored-format or
  release consequence if the ruling has one.
  *Answered 2026-12-07:* PR #1731 built the ruling and merged as `db71afc89` (its
  2026-11-24 entry in the log).

- **From WP-2068 (2026-11-02), for the PR that returns the angle seed with the analytic angle
  columns.** That PR owes "a comparison with the curvature-sign step #1207 would allow". WP-2068's
  task 1 measured what such a step would change, on macOS arm64 at `a8f679858`. With the
  analytic angle column let through `_moment_reach_ok`, the frame fixture's PLAN_3 stall at
  φ = −5e-17 passes `stationary_angle_test` at statistic 0.000. From the minimum at φ = 0.047 the
  same test reads 0.137, against a cut of 2.71. So a sign check would not change that verdict,
  and WP-2068 dropped the sign check. Six one-site starts placed exactly on a deeper maximum
  (`test_stationary_moment_angle`'s Pnma fixture, truth tilt or azimuth 0.05-0.8 rad) did not
  stall under either column. When this PR turns the angle columns on, re-run those six
  (WP-2068 § Non-goals, the condition). A stall on a maximum deeper than the cut would bring the
  sign check back, read at the stop and never at the stationary point.
  *Answered 2026-12-07:* PR #1731's row 6 runs these six starts with the angles on, and it
  merged as `db71afc89` (the 2026-11-24 entry, round 3). Its PR records no deeper stall.
- **From WP-1329 (closed 2026-11-01), three notes it could not finish, folded here
  because this WP owns the moment and its hold.** Each was read against main
  `4a93e8587` before the move (the code, not a run); none was run.
  (1) *The moment in a joint fit is never held as flat when its DOFs are per-histogram*
  (WP-1325's finding, 2026-10-14; found by reading, never run). Under
  `SharingMap(per_histogram=["phases.*"])` a moment DOF's scoped name is
  `hist.{h}.…`, and `multi._flat_moments_multi` compares scoped free paths against each
  table's bare entry names, so none matches and nothing is held;
  `_turn_flat_axes_multi` then writes one turn into every table. WP-1325 fixed the same
  class for a phase's cell (`multi._unseen` judges each entry in its own histogram). The
  task: run it on a two-histogram moment with a flat direction first, then fix by the
  same rule if it holds.
  (2) *A powder twin is read as path dependence* (WP-1938 D13, 2026-10-11). Reversing
  every moment gives the same powder pattern, and so does a mirror of the lattice that
  fixes the site. On `tests/test_moment_angle_chart.py`'s series (one Mn on **a** in
  P m m m) the backward chain, where the azimuth is unmeasured (esd 10²-10⁴), lands on a
  twin: φ = 0.077 under LM, −0.077 under TRF, against the forward chain's 3.065 at
  equal χ². `sequential._angle_difference` takes an angle modulo a whole turn only, so
  both fences (`_path_dependence_diagnostics`, `_discontinuity_steps`) report up to
  97σ. The task: compare a moment's direction modulo the twins the powder cannot
  separate. Time reversal is universal and a phase reverses all its moments together. A
  mirror depends on the crystal and the site. The GUI's disagreement column must measure
  what the fences do (`sequential._angle_paths`).
  (3) *`MagneticTrajectory` and `MagneticOnset` ship without a provisional declaration a
  test can see* (WP-1541, 2026-10-03). Both live in `rietx.schemas.sequential` beside 102
  stable names, so no `PROVISIONAL_MODULES` prefix covers them, and only the
  compatibility page's prose says they are provisional. The fix: move both to a module of
  their own (for example `rietx.schemas.magnetic_series`), re-export them from
  `rietx.schemas.sequential`, declare it in `tests/api_surface.py` with the reason that
  they were measured on one synthetic ramp, one two-pattern pair and one real k ≠ 0 ramp
  (PR #1073), and the bracket-folding rule changed after they landed (#589); then drop
  the prose sentence.
- **From WP-2010 (2026-10-27, revised 2026-11-01): the magnetic "not yet validated" state
  lives only in the validation record, and a published moment would verify, not
  validate.** The maintainer ruled that the validation record is for the developers
  (DESIGN.md § Rules, 2, narrowed that day): no help entry, `capabilities()` arm or fit
  report says a feature is unvalidated. The ruling of 2026-11-01 removed the report
  sentence this note once expected, on the ground that the report is read between
  stages and a sentence that depends only on which parameters are free can only prompt
  changing them. The moment's state is in `docs/VALIDATION.md` § Features, derived from
  the matrix. A published moment refined from the same pattern verifies the code; an
  independently measured moment (magnetometry, a single-crystal experiment) would
  validate it. The 2026-10-19 note below describes the label as first proposed.
- **From WP-2002 (2026-10-23, 8th session, PR #1113): a joint fit can hold a moment direction its record does not name.** In `MultiHistogramRefinement.fit`, a phase `_rehold_multi` releases is then scanned by `_rehold_flat_moments_multi` (`multi.py` ~852); a direction it finds flat is restored and held in the table, but `held` (~1496) subtracts `released`, so that path is missing from `held` and from `carried_hold`, the next stage does not lift it, and `StageResult.collapsed` is then not a subset of `held`. Found by the lane that added `collapsed`; predates it; a fix may move values.
- **2026-10-23, from [1326](1326-satellites-without-a-moment.md)'s close: a
  k ≠ 0 moment refined on real data, and the published structure each pattern
  answers to.** 1326 ranks k from a nuclear fit's residual and never refines a
  moment. Its last two handovers kept its tests task open for both of these,
  and the maintainer moved them here at its close. Two public k ≠ 0 patterns
  are vendored. `Magnetic-III` is `tests/data/gsas2_d1b_ba6co6.xye`
  (Ba₆Co₆ClO₁₆, ILL D1B, 1.4 K, k = (0, 0, ½)). Its nuclear fit and ranking
  are `test_ba6co6_d1b_returns_the_tutorials_k_first_with_every_other_candidate_behind`.
  The tutorial cites Mentré et al., *Solid State Sci.* **10**, 471 (2008),
  which is closed access and was never read, so k is the tutorial's label,
  unchecked. `Magnetic-IV` is `tests/data/gsas2_llb3t2_prsrmno_10K.gda`
  ((Pr,Sr)MnO₃, LLB 3T2, 10 K, k = (1, 0, 0) on the F cell). Its published
  structure is not yet named. `magnetic_supercell` refuses that X point,
  because |det P| = ½ needs #612's child-cell route, and a strict xfail pins
  the refusal. A third k ≠ 0 case waits on PR #1073: Ba₂FeSbSe₅, k = (½, 0, ½),
  a 12-temperature LLB G4.1 ramp released under CC BY 4.0 for WP-1329. This
  is the "real-data k ≠ 0 acceptance" the 2026-09-26 entry lists as not done.
- **From WP-2002 (2026-10-20, PR #1050): `strategy.magnetic.SOLVE_D_MIN` waits on the form factor.** WP-2002's batch (B12, revised pick) dropped setting it from the data's d range: the magnetic signal dies with the form factor (Mn³⁺ ⟨j₀⟩ 0.39 at d = 1.5 Å, 0.04 at 0.77 Å), so a limit from the data's range would split classes on reflections with no magnetic intensity. Set it where the form factor falls under the noise; its audit row stays `unaudited` until then.
- **2026-10-19, from [2001](2001-the-rule-the-table-and-the-guard.md): magnetic
  refinement has no validating reference, and
  [2010](2010-every-feature-names-what-verifies-and-validates-it.md) will say so where a
  caller reads it.** DESIGN.md § Rules, 2 now separates verification (the code computes
  its model correctly) from validation (the model matches the specimen: a certificate, a
  round-robin spread, a prediction written before the measurement). Both magnetic suites
  use GSAS-II tutorials that quote no moment (`cr2wo6_hb2a`, `lamno3_bt1` in
  `tests/validation_matrix.py`), so every magnetic claim is `characterisation`, and 2010
  will declare the feature *not yet validated* in its help entries and manual chapter.
  That word is separate from *provisional*, which `strategy.magnetic` already carries for
  API churn. A published moment for one of those compounds, made a reference in the
  matrix, lifts the label; nobody has searched for one yet.
- **2026-10-12, from [1929](1929-an-esd-follows-where-the-solver-stopped-beside-a-flat-column.md):
  the flat-direction hold reads moment angles by name.**
  `refine._flat_moment_scan` takes its candidates from `table.free_paths`
  through `MOMENT_DOF_PATH`. It probes each one by moving that entry alone in
  the decoded values. So a `vars.X` driving two sites' azimuths is never
  probed, and a flat direction it carries is never held. A tied angle is
  probed wrongly too: the source moves and its followers stay put, though the
  column moves both. 1929 fixed the same blindness in the stationary-angle
  test by reading C (`least_squares._moment_angle_columns`). Here the probe
  also has to move the column through `decode`. The #599 combination is per
  site, so a variable spanning two sites needs a rule of its own. Found by
  reading, not run.

- **2026-10-02, from the issue triage (issue #612): `magnetic_supercell` cannot
  state the textbook MnO case (F m −3 m, k = ½½½).** *Checked at `ca9bda29`*
  with the reporter's script, output identical to the issue. Under
  `nuclear_group="parent"` all four candidates are refused with a message
  naming the parent's own group as the problem. Under
  `nuclear_group="magnetic"`, 167.108, 12.63 and 15.90 are refused with text
  about "the parent's space group" on the branch asked to use the magnetic
  group's nuclear part, and 2.7 ends in a raw pydantic
  `ValidationError: phase … has no atoms`. Mechanism of the last:
  `child_basis` returns the fractional basis `b+c, a/2+b/2+c, a/2+b+c/2` for
  the F-centred parent, and `lattice_cosets` returns `()` for it, so
  `_child_positions` is empty. Positive arm: P 4/m m m, k = (0,0,½) builds 7
  of 8 (candidate × `nuclear_group`) with no invariance violation, and 63.466
  under `"magnetic"` gets the same misleading text. The fix: `lattice_cosets`
  handles or refuses a fractional child basis of a centred parent, each
  branch's refusal names what that branch cannot do, and "no child positions"
  is refused by name before the `Phase` is built.

- **2026-09-29, from [1321](1321-persisted-bounds-repair.md): the supercell
  builder copies values only, so a parent's own stated range does not
  cross.** `crystallography/magnetic/supercell.py` builds the child phase
  from `Parameter(value=...)` for `scale`, each site's `occ`/`biso` and the
  cell. Since 1321 a `Parameter` leaving its bounds unset inherits its
  field's declared range, so the child scale is softplus from zero where it
  was an unbounded identity, which is a fix. But a caller's *own* range on
  the parent, such as `biso` `max=60` for a hot specimen (WP-1311's escape)
  or a scale they bounded, is still replaced by the declared default, and
  `vary` is dropped too. Carry the parent `Parameter` whole
  (`model_copy()`), or say why not, when the verb work next touches the builder.

- **2026-09-21, from the issue triage: #361, a multi-irrep *moment*
  statement has no primitive, and the intersection-group route is the wrong
  shape for it.** Checked against the tree at `4ee4e7f5`: the fork's
  `displacive_statement(components=…)` and `_sign_consistent_operations` are
  not on `main`, so the numbers are the fork's (Ba₂FeSbSe₅, 1.5 K,
  k = (½,0,½), 2026-09-17). Two b-axis irreps S2 and S3 each allow a dim-1
  moment per Fe; their coloured groups' intersection allows dim 3, an
  accidental lower group rather than the sum, and `magnetic_supercell` on it
  refuses on orbit coverage (4 members, 1 in the child). The ask, on this
  WP's `Atom.moment`: a `magnetic_supercell(components=[…])` (or
  `moment_statement`) that builds the common child from whole orbits, gives
  each magnetic atom the **direct sum** of the components' own per-site bases
  (one amplitude per irrep direction, never the intersection group's span),
  exposes the anti-translation so the magnetic child's asymmetric unit
  matches the displacive builder's (28 against 56 atoms today, so a combined
  displacive + moment model reaches 4 of 8 Fe), reports each component's
  amplitude with its own esd and determinability, and refuses incommensurate
  k by name (#258). The comment adds the cheaper route (b): in the distorted
  child, the parent's k = (½,0,½) is k = 0 of the 2a, b, a+c cell and
  S2 ⊕ S3 is one child irrep with two moment magnitudes, so a k = 0 moment
  statement on 1419's child, distortion and moments refined together, needs
  only the shared asymmetric unit, an operator-list parent for
  `candidates(kind="magnetic")`, and per-site moments with their
  determinability. Route (a) is this WP's primitive; (b) is a rung of 1419
  (its § Inherited carries the pointer). The control that precedes either
  on that dataset is 1343's anisotropic magnetic width (refined widths ≈ 1°
  against a 0.5° cluster span).
- **2026-09-02, from [1330](1330-skill-references-by-shape.md): a magnetic
  phase is a task *shape*, and the skill takes one reference file per
  shape.** What an agent must know to refine a moment model — the turn-on
  order for the magnetic parameters, what the powder cannot see, which
  diagnostics decide the deliverable — goes in one
  `docs/skill/rietx/references/` file (say `magnetic.md`), numbered under
  the body section it specialises (`2b` if it is an ordering rule, `3b` if
  a degeneracy, `4c` if a deliverable), never into `SKILL.md`, which takes
  only what holds for every fit. The file opens with the pinned
  three-paragraph header every reference carries (H1 with the section
  number, "Load it when …", the provenance line — copy `series.md`'s), and
  if its rows are written from runs it declares "Every row carries its
  evidence" and tags each row `(Measured: …)` or `(Hypothesis: …)`;
  `tests/test_skill.py` refuses either omission by name. Its routing row in
  the body's table is keyed by the situation ("the phase carries a
  moment", "satellites at G ± k", 1326's case) and costs ~200 B in a body
  with 36 B of headroom, so it is paid for by a cut named in the commit
  (root CLAUDE.md § skill). The engine's new diagnostic codes still go in
  `references/diagnostics.md`'s tables, where `test_docs_consistency.py`
  looks for them. The same holds for 1326, 1328 and 1329, which share the
  file rather than opening one each.

- **2026-09-08, from [1343](1343-the-moment-pays-for-the-width.md): keep the
  magnetic contribution separable inside `phase_peaks`.** 1343 draws the
  magnetic component with its *own* profile width — a phase whose magnetic
  order is coherent over a shorter length than its crystallites has broader
  magnetic peaks, and with one profile the fit reduces the residual under
  them by shrinking the moment instead (issue #277). That WP is an extension
  of this one if the magnetic |F_⊥|² arrives as its own array beside `f2`
  and stays separable through to the per-line `base`, and a rewrite of this
  WP's structure-factor path if it is folded into `f2` irreversibly. Every
  factor after that point — March-Dollase, extinction, Lp, specimen
  absorption, roughness — multiplies both contributions alike, so nothing
  else in the chain has to know. No field, no schema bump and no cost here:
  the ask is only that the sum happens as late as it can.

- **2026-09-15, from the issue triage (issues #256, #257, #278, #287, and
  PR #290): the operator layer landed, and five things it changes here.**

  **M-5 is on `main`** (PR #290, 2026-09-10, from the contributor;
  `crystallography/magnetic/operators.py`, 140 tests). It gives
  `MagneticOperator` (integer rotation, exact-`Fraction` translation, ε),
  `MagneticGroup` (coset representatives plus (anti)centrings, the two
  magCIF loops as the stored form) with `from_xyz`/`xyz()` round trips,
  `magnetic_group(spec, hall_number=…)` and `database_settings` over
  spglib's 1651 groups, `MagneticGroup.transformed` via
  `transform_BNS_Pp_abc` (lattice completion when |det P| ≠ 1),
  `identify()` from a bare operator list (1648 of 1651; three are a spglib
  defect), and `allowed_moment_basis`/`in_span` with the
  `moment_to_cartesian`/`moment_from_cartesian`/`moment_magnitude`
  conversions in magCIF crystal-axis components. Twenty published moments
  assert span, never dimension. So task 1's stored form has its parser and
  printer, and task 2's subspace exists and is wired to nothing. § "The
  shape we chose" rejected alternative (1) on "gemmi carries no magnetic
  groups". Still true of gemmi, and it no longer decides anything: a
  UNI/BNS/OG **number** resolves through spglib and a symbol **string** is
  refused by name. Rewrite that paragraph from the code before quoting it.
  #257 A4 is thereby done. A6(i), the moment basis, has its conversions,
  and the MAGNDATA round trip is the test still to write.

  **#257's other amendments.** A5: the ⟨j₀⟩/⟨j₂⟩ table needs a cross-check
  source; the `periodictable` package carries Brown's coefficients under a
  public-domain notice (licence to verify before use) and can be the
  independent transcription check the Rouse table never had; a table with
  ⟨j₀⟩ for 4f ions and no ⟨j₂⟩ silently enforces g = 2 on a rare earth.
  A6(ii)/(iii): pin the e^{−2πi k·a_g} phase and p = 2.695 fm (with
  `b_Sears.dat` in fm) by round trip, one unit test each. A7: `Magnetic-III`
  (Ba₆Co₆-type cobaltite, D1B) and `Magnetic-IV` (Pr₀.₅Sr₀.₅MnO₃, 3T2) are
  the first public k ≠ 0 commensurate candidates, k to confirm from the
  tutorial pages first. A8: the first non-goal ("determining a magnetic
  structure … ISODISTORT's job") is asked to read as sequencing; the
  decision sits in [1418](1418-the-magnetic-structure-is-determined.md),
  which the triage opened as a candidate.

  **#278 — the magnetic reflections as their own tick row.** Every plot
  draws one tick row per phase, so a phase with a moment would draw
  satellites and parent-forbidden lines on the nuclear row.
  `HistogramResult.ticks` is `dict[str, list[float]]`
  (`schemas/results.py`), so the ask is a second key,
  `"<phase> (magnetic)"`, with its own palette slot, offset and legend
  entry, mixed reflections marked, and the same split in the plotly builder
  and the live view. Owned by this WP's report task. `MomentEvidence`,
  which the issue says knows which reflections are magnetic, does not exist
  on `main`.

  **#287's ruling (2026-09-09) supersedes the 2026-09-02 entry above on one
  point.** The engine's magnetic diagnostic codes do **not** go in
  `references/diagnostics.md`'s tables. That file is at 35 980 B of 36 000
  on this tree, and the ruling puts the whole family (1326–1329 and 1343)
  in one gated `references/magnetic.md`, numbered `2b` under the turn-on
  order, carrying the codes *and* the strategy and the traps, reachable
  from § 7 by a one-line pointer. Whatever in `tests/test_docs_consistency.py`
  or `tests/test_skill.py` looks for a code's row in `diagnostics.md` alone
  has to learn the second file (1338's gates). `DISTORTION_MODE_UNSUPPORTED`
  (1419) stays a § 7 row.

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
  carries the rule that keeps it free. The same note is in 1326, 1328, 1329 and 1418.

- **2026-10-26 issue triage: #1081, a supercell statement's child copies are tied
  only in their moments, so a fit freeing Biso leaves the declared group.**
  `anti_translation_ties` (`crystallography/magnetic/supercell.py:1007`) emits
  moment ties across pure (anti)translations only, and `ParameterTable` derives
  no Biso, occupancy or coordinate tie from `Phase.magnetic_symmetry`. The
  operation that relates the copies is inversion composed with the lost parent
  translation (−x,−y,−z+½ with time reversal), which the child's nuclear group
  does not contain, so the docstring's "already in one nuclear orbit" does not
  hold for a supercell statement. `nuclear_group="magnetic"` does not help: its
  nuclear part drops the primed operations. Checked against the tree at
  c0e32ab29: on the issue's synthetic P4/mmm k = (0,0,½) set (124.360 child,
  truth Biso Mn 0.4, O 0.6), one stage freeing scale, background, moments (with
  the anti-translation ties) and every Biso returns Mn1_1/Mn1_2 Biso 1.059 and
  −0.180 Å², O 0.680 and 0.551, Rwp 0.049992 against 0.050007 tied, from an
  exactly symmetric start; the next `Refinement` refuses it
  (`check_group_is_structure_symmetry`). `solve_magnetic` itself kept the copies
  equal on this data. The issue recommends deriving these ties in
  `ParameterTable` from the magnetic group read as nuclear operations (equal
  Biso and occupancy, affine-tied coordinates), the one authority for symmetry
  ties; GSAS-II gets the same effect by building the nuclear and magnetic sums
  from one `SGData['SGOps']` list, the magnetic group's
  (`GSASIIstrMath.py:1180`, `:1530`, 5.8.4, read 2026-10-26). **Sibling, same
  fold:** WP-2002's closing stage breaks an anti-translation tie on a moment
  azimuth. On the 11.56 child with the ties applied, the tied `dof1` reads
  2.45706 rad against its tie's 2.44240 (0.84°), and the next `Refinement`
  refuses the moment; with `closing_window_tol=None` the tie holds exactly, and
  `_auto_intervals = False` does not change it. Scripts:
  the triage lane's `repro_1081*.py`. The docstring of
  `check_group_is_structure_symmetry` ("a refined phase is not a statement and
  must still validate") and `Refinement.__init__` calling it on a refined phase
  disagree; whichever option lands decides which one is right.

- 2026-10-31, from the issue triage (issue #1260): the published LaMnO₃
  references this WP's 2026-10-19 Inherited note said nobody had searched for.
  Huang et al. (1997), *Phys. Rev. B* 55, 14987: magnetic group Pn′ma′ (p.
  14988), spin along a, μ(Mn) = 3.65(3) μ_B at 14 K and 2.09(3) μ_B at 121 K
  (Table IV, sample IIa, NIST BT-1). Moussa et al. (1996), *Phys. Rev. B* 54,
  15149: μ(Mn) = 3.87(3) μ_B at 1.4 K (Table I, Orphée G4.2, λ = 2.59 Å, Pbnm,
  moment along b, which is a in the Pnma setting). The proposed acceptance:
  `solve_magnetic` ranks Pn′ma′ (BNS 62.448) first; the 50 K |m| lies within
  the interval spanned by each paper's value scaled to 50 K by that paper's
  own temperature curve (Huang Fig. 2, Moussa Fig. 5; reading them is part of
  the work); the moment lies along a; the report says the c component has no
  published value (Moussa p. 15154 calls the G_x component too weak to
  measure). Tiering, under DESIGN.md § Rules 2: Huang verifies once the
  tutorial pattern is confirmed to be Huang's (the tutorial credits Q. Huang;
  whether it is sample IIa is not established). Moussa validates only if a
  powder neutron refinement of a different specimen, laboratory and instrument
  counts as an independent measurement. Rule 2's examples (a certified cell, a
  weighed composition, a composition from another probe) do not settle it, and
  WP-2010's wording for this WP names magnetometry or a single-crystal
  experiment. That ruling is the maintainer's. Checked against the tree at
  d87c8cc91: `tests/test_acceptance_magnetic_lamno3.py` pins `PN_MA =
  "62.448"`; `docs/VALIDATION.md` records `lamno3_bt1` as `characterisation`
  with |m| 3.560 ± 0.043 μ_B and m = (3.546, 0, 0.317) μ_B. The group-ranking
  test is WP-1418's (`test_lamno3_at_50k_ranks_a_type_first_of_four`); only
  its tier would change. Open PR #1266 (WP-2010) lists #1260 as a filed
  follow-up and tags the LaMnO₃ claims `features=("magnetic_structure",)` at
  `characterisation`, which agrees with the issue.

## Non-goals

- Determining a magnetic structure: representation analysis, k-SUBGROUPSMAG,
  ISODISTORT's job. This WP refines a structure the user states.
- Incommensurate and modulated structures (superspace; with 1314's fence).
- Time-of-flight (a bank spans a range of λ; 1134's fence stands), polarised
  neutrons, single-crystal data, and magnetic X-ray scattering.
- Terms beyond the dipole approximation (⟨j₄⟩, orbital contributions beyond
  the (2/g − 1) factor).
- Reading or writing magCIF and the foreign readers' refusals: WP-1328.
- The moment along a temperature series: WP-1329.

## Tasks

- [x] The schema: `Atom.moment` (crystal-axis components, μ_B) and
      `Phase.magnetic_symmetry` (operator strings with ε, centrings, the
      symbol as metadata); refused together with `propagation_vector`
      (1326); `SCHEMA_VERSION` bump with its one-sentence comment.
      **PR #433 (`14239188`), `SCHEMA_VERSION` 0.28. The refusal with
      `propagation_vector` is `refuse_moment_model_with_k`, written and
      tested, with no caller until 1326's field exists.**
- [x] Moment DOFs from the operators: the allowed subspace per site from the
      axial action with ε, in `crystallography/wyckoff.py`'s style, wired
      as `atoms.j.moment.dof.k` (modulus and angles in the subspace); the
      span test above, on a published structure's known moment. **Spelled
      `atoms.j.moment.dofK` (`dof0` the signed modulus); twenty published
      moments lie in the derived span.**
- [x] The form-factor table: ⟨j₀⟩ and ⟨j₂⟩ coefficients transcribed from
      ITC Vol. C with the `ATTRIBUTION.md` row, keyed by magnetic ion, refusal
      by name for an absent ion, the g-factor input, and the approximation
      named in the output. **From the public-domain `periodictable` table
      (Brown's coefficients), with `ATTRIBUTION.md` rows; the GPL
      transcriptions were deliberately not copied.**
- [x] The magnetic structure factor: the orbit average of |F_⊥|², p, the
      shared scale, the neutron-only dispatch, the per-stage freeze of
      operators and form factors beside `PhaseSites.f_anom`.
- [x] The flat-direction hold: `moving_paths` and `StageResult.held` for a
      moment block at its floor, re-measured at the answer as 1301 does.
- [x] The Jacobian: FD first, then the analytic branch with its
      `_column_extras` reach declared, cross-backend rows, the traced twin.
      **FD and the cross-backend `magnetic` row landed. A magnetic phase's
      structural columns take the peak-chain FD column by declared
      exclusion (`structural_grad_supported`), and the traced backends
      decline it by name. No analytic moment branch yet.** 2026-11-04 (PR
      #1403): the moduli are analytic (PR #1206), and so are the angles on
      request (`_make_jacobian(..., moment_angles=True)`), pinned to the exact
      oracle on synthetic states and LaMnO₃, with the cross-backend
      `magnetic_angles_analytic` row; the traced twin declines both by name.
      Open: no solve asks for the angle branch yet, which waits on the escape
      from a symmetry-fixed maximum (issue #1404, a design question).
      2026-11-24 (PR #1731): every solve builds the angle columns exactly,
      and a column at most `MOMENT_DIRECTION_SUPPORT` of its sites' modulus
      column takes the forward difference for that build
      (`least_squares._moment_angle_on_floor`, issue #1404's ruling); the
      `moment_angles` keyword is gone. The traced twins still decline a
      magnetic model by name, so no traced form is owed.
- [x] The report: moment magnitudes and esds in the parameter table, the
      unmeasured direction named, the approximation named, the hold named;
      QPA untouched, asserted.
- [x] Manual Part 2 (the structure factor, the perpendicular projection, the
      dipole form factor, each with its *Source* line), Part 1 chapter, skill
      rows, `help.py` entries, `capabilities()` feature flag.
- [x] Tests, including the acceptance below, with obs/calc/diff PNGs to
      `tests/output/`. **Cr₂WO₆ 4 K and the 150 K null ship
      (`test_acceptance_magnetic.py`). LaMnO₃ is not vendored (its licence
      is checked, 2026-10-03: `Magnetic-I/data/LaMnO3_50k.gsas` and
      `BT1_Cu311.inst` sit under the GSAS-II-tutorials `LICENSE`, the GSAS-II
      Open Source License the `gsas2_*.gpx` fixtures already ship under), and no
      magnetic refinement writes a PNG.** 2026-10-04: LaMnO₃ is vendored with
      its GSAS-II-written CIF (`test_acceptance_magnetic_lamno3.py`), and both
      magnetic suites draw their fits.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_magnetic.py tests/test_cross_backend.py -q
.venv/bin/python -m ruff check src tests examples
```

- Cr₂WO₆ at 4 K (HB-2A, λ = 2.4067 Å, vendored by 1326) under P4₂/mnm with
  k = 0: the Cr moment lands within the esd of the GSAS-II tutorial's
  2.35(2) μ_B, nuclear and magnetic sharing one scale.
- LaMnO₃ at 50 K (BT-1, NIST, GSAS-II `Magnetic-I`; licence checked per file
  before vendoring) under Pnma with k = 0, the second dataset.
- **The null test.** The same model refined against Cr₂WO₆ at 150 K, above
  its ordering temperature, reports the moment held at its floor and
  unsupported, not a small number with a small esd.
- A cubic collinear test structure: the orbit-averaged intensity is
  independent of the moment direction to fp64, and the direction DOFs come
  back in `unmeasured_rows` with no esd.
- `qpa.weight_fractions` on a two-phase fixture is bit-identical with and
  without a moment block on one phase.
- Every number a shipped fixture pins is bit-identical with no moment
  declared.

## References

- Halpern, O. & Johnson, M. H. (1939). *Phys. Rev.* **55**, 898 — the
  magnetic interaction vector.
- Shirane, G. (1959). *Acta Cryst.* **12**, 282 — what a powder average
  determines of a moment direction.
- Brown, P. J. *International Tables for Crystallography* Vol. C, § 4.4.5 —
  magnetic form factors, the ⟨jₙ⟩ coefficients. *In the maintainer's
  library since 2026-10-03* (Prince ed., 3rd ed., 2004): Tables
  4.4.5.1-4.4.5.14, ⟨j₀⟩ to ⟨j₆⟩, read by `pdftotext` cleanly enough to
  cross-check A5's table against.
- Rodríguez-Carvajal, J. (1993). *Physica B* **192**, 55 — FullProf; the
  manual (in the corpus) has eqs 3.47–3.54 and the form-factor conventions.
- Perez-Mato, J. M. et al. (2015). *Annu. Rev. Mater. Res.* **45**, 217 —
  magnetic symmetry and the BNS/OG settings. Gallego, S. V. et al. (2016).
  *J. Appl. Cryst.* **49**, 1750 — MAGNDATA. *Both in the maintainer's
  library since 2026-10-03.*
- COMCIFS `magnetic_dic` (`cif_mag.dic`, tags checked 2026-09-02) — the
  operator, centring, moment and propagation-vector tags this WP's stored
  form mirrors.
- [1326](1326-satellites-without-a-moment.md), [1328](1328-magnetic-interchange.md),
  [1329](1329-moment-in-a-series.md); [1301](1301-hold-unsupported-phase.md)
  the hold rule; [1134](1134-constant-wavelength-neutron.md) the instrument;
  [1312](1312-neutron-followthrough.md) the joint-fit audit this term joins.

## Handover log

- **2026-12-23** — A moment that vanishes during a fit no longer turns its last undetermined
  angle into one with an esd. Where a stage's fit drives a moment to nothing, rietx puts the
  moment back and solves once more. A direction the powder average cannot see was held along the
  old crystal axes there. It is now carried across as a direction in the lattice, so the hold
  still lies along it when the cell angle has moved. PR #2247 (Michael Gaultois) merged on
  2026-12-23 through #2561. Entry from that merge round, docs only (PR #2567).
  - *Done.* `refine._axes_across_frames`, in the single-pattern runner. A fit that never meets
    that restore is unchanged to the bit.
  - *Measured, by the review on the merged tree* (Windows, Python 3.12): the magnetic moment files,
    134 passed and 8 skipped.
  - *Still open.* The second half of issue #1907, in `### Inherited` above: a singular covariance
    along an unseen rotation still reads as `MOMENT_UNSUPPORTED`. It is a magnetic diagnostic, so
    the choice is Mike's, and the issue stays open.
  - *Next:* #1907's second half. Then the close, which places the open `### Inherited` items.

- **2026-12-20** (ghostshift close-batch, PR #2427) — contributor PR #2158 (Mike) merged on
  2026-12-12 as `491531f5e`; no work on the moment this session. It adds tests only. #1983
  made two new kinds of child cell buildable from a fractional `P`: a `C 1` and an `I 1`.
  A test now checks every parent block that `magnetic_supercell` carries over on those
  cells: size, strain, extinction, preferred orientation and Stephens microstrain. On each,
  the child's pattern equals the parent's within 1e-9. The existing fractional case could
  not show this, because its cell built before #1983 too. No source line changed, nothing a
  reader receives moved and no task box moves.
  *Checked in review* (the maintainer's, at `fb66bc94e`, merged with main `03305bdb5`):
  `tests/test_magnetic_supercell_carrier.py` gave 98 passed against main's 82, so the 16
  new rows (2 cells × 8 blocks). With #1983's change to `supercell.py` reverted, all 16 fail
  on the orbit-partition refusal. The fast suite on a five-PR stack (`971c0c28a`, macOS
  arm64, Python 3.12 `[dev]`) gave 17 894 passed, 548 skipped, 31 xfailed, 0 failed; the
  slow suite did not run on it. The review named no follow-ups, and the PR closes no issue.
  Nothing was re-run for this entry.
  *Next:* unchanged from the 2026-12-07 entry. Closing the WP is the maintainer's, once its
  open `### Inherited` items have owners.

- **2026-12-09** — contributor PR #1983 (Mike) merged; no work on the moment this session.
  `lattice_cosets` now lists every class of a fractional `P`, and
  `magnetic_supercell(nuclear_group="magnetic")` refuses a child axis that is off the parent
  lattice by name. Two notes stay with Mike: the ruling comment for this on #1826, and #612.

- **2026-12-07** — PRs #1908 and #1731 merged (a ghostshift runner, close-only PR
  #2065). Two magnetic fixes are now on `main`. A fit that lets a stage move a cell angle
  now keeps the flat-moment hold, so the reporter's synthetic NiO reports its modulus with
  an esd instead of none or one of hundreds of μB. And every solve now builds a moment's
  angle columns exactly, taking the forward difference only where symmetry zeroes the
  exact column. Every task box was already ticked, so nothing in the list moved.
  *Done.* #1908 merged as `08459ea8e` and #1731 as `db71afc89`, both on 2026-12-07.
  #1908 is the first half of #1907; its second expectation (a singular covariance along a
  flat rotation read as `MOMENT_UNSUPPORTED`) stays in `### Inherited`, where the #1907 note
  now names the merge. The #1404 note and the WP-2068 note there are marked answered by
  #1731. Status line rewritten. Not run here.
  *Next.* The 2026-11-24 entry leaves closing this WP to the maintainer once #1731 merged,
  which it now has. A close has to place the `### Inherited` items that are still open
  first (#1907's second half, #1832, WP-2060's angle intervals, among others): each moves to
  an open owner or a new WP. `MOMENT_DIRECTION_SUPPORT`'s third reader still waits for its
  audit row with #1636's tiering.

- **2026-11-24** (Mike, PR #1731, issue #1404) — the exact moment-angle columns are on in every solve. An angle whose exact column is at most `MOMENT_DIRECTION_SUPPORT` (1e-6) of its sites' largest modulus column takes the forward difference for that build, so a start on a direction the symmetry fixes still moves off it. That is the ruling on #1404 (2026-11-06, posted 2026-11-20), and this entry ticks the Jacobian task.
  *Done.* `least_squares._moment_angle_on_floor` holds the test, `_make_jacobian` asks it per angle column per build, and the `moment_angles` keyword is gone from `_make_jacobian` and `_jacobian_for`, and `_moment_reach_ok` loses its `angles` keyword. The evidence is the ruling's thirteen rows, in `tests/test_moment_angle_floor.py`, `test_moment_jacobian.py` and `test_magnetic_moment_frame.py`, with the numbers in the PR description.
  *Measured* (darwin/arm64, `[dev]`, Python 3.12; and linux/x86-64 for rows 4-7). Two rows failed CI on 2026-11-20 because their bars sat under the spread between two independently converged fits (tests/CLAUDE.md § Budgets). Row 3, a minimum on the symmetric direction, now bars χ² at 5e-8 relative above the forward difference, one-sided, and |m| at 1.5e-3 esd: ten times the largest spread measured on CI (4.4e-9 on py3.11, 1.4e-4 esd on py3.14). With the azimuth held at 1.1e-2 rad in the rule arm, both bars fail on it (χ² 3.9e-7 above, |m| 4.9e-3 esd). Row 6, the six deep starts, keeps 1e-6 and stops before the solve plan's last stage, which frees the cell, zero, Biso and profile, its moment stage at the solver default tolerance: the six agree to 8.1e-11, and exact columns alone at the 0.2 rad tilt miss by 1.8e-5. The bars are a provisional overnight choice (2026-11-24), made on Mike's behalf after an internal review while his answer was pending; PR #1731 follows his ruling.
  *Round 2 (2026-11-29, Yue's review of #1731).* On main `67c4c2668` (which holds #1881 and #1890) row 3's 103.0° start failed the 5e-8 / 1.5e-3 bars (rule arm χ² 9.2e-7 above, |m| 5.6e-3 esd off; both arms `converged` and zeroed, the rule arm's azimuth at −1.5e-2 rad = −0.27σ_φ, the forward difference's at −5e-7). #1890 changed when a fit stops, so the spread the bars were measured on is gone. Re-measured (darwin/arm64; Linux not measured): 103.0° 9.2e-7 and 5.6e-3 esd, 101.5° and 101.1° 1e-13 and 6e-8 esd. Bars reset to ten times that spread, rounded up: χ² 1e-5 relative one-sided, |m| 6e-2 esd (Michael's rule of 2026-11-25 applied to the new spread; settled by Claude under it, not a fresh ruling). The reading is both arms stopping at different points along a flat azimuth, not a push: at the solver's 1e-9 stop (`shift_over_esd_tol=None`) the rule arm sits 1e-4 rad from φ = 0 at 103.0° (χ² 2e-11 relative from the forward difference) and at φ = 0 at 101.5°, where the forward-difference arm is the one 2.4e-2 rad off. The cost: a forward-difference push of 1.1e-2 rad (χ² 3.5e-7 above, |m| 4.5e-3 esd off) or 2.0e-2 rad (2.1e-6, 1.5e-2) now passes the bars, as the stop's own wander is larger; a held azimuth still fails the zeroed assert. The acceptance row `test_the_4k_moment_does_not_depend_on_its_in_plane_seed` passes on this branch merged onto current main (main's own stop-precision bar from WP-2317, 2026-11-29).
  *Round 3 (the 2026-12-03 replacements, recorded 2026-12-06).* Round 2's bars are withdrawn: the χ² 1e-5 relative and |m| 6e-2 esd of row 3, which that paragraph calls settled under Michael's 2026-11-25 rule, were not his call, and a planted 1.1e-2 rad push passed them, so the row could no longer fail. Both rows were replaced, tests only. Row 3 (`a37d66139`, Michael's ruling of 2026-12-03): at the solver's 1e-9 stop the rule arm's own azimuth must stay within 0.1 σ_φ of φ = 0 (σ_φ = 0.055 rad, from the row's profile interval). The bar is the stop's own 0.1-esd promise, so the row compares no second fit, and the forward-difference arm is printed, not asserted. Measured |φ_rule| ≤ 9.9e-5 rad from all three starts on darwin/arm64 (Python 3.12 and 3.14) and Linux x86-64 (Python 3.11 and 3.14); a 1.1e-2 rad push, held or through the profile, fails it from every start. Row 6 (`33bd6f073`, the fallback Michael's ruling of 2026-11-25 pre-authorised for a second miss with the rule arm at its usual value): CI failed the independent forward-difference arm's stop at 3.5e-6 against 1e-6 on Python 3.11, so the row now refits once from the rule arm's stop with every moment column by forward difference and fails only if that refit reaches a χ² more than 1e-6 lower (one-sided). All six starts: the refit goes lower by at most 4.5e-11; with exact columns alone the 0.2 rad tilt goes 2.59e-3 lower. The 5e-8 / 1.5e-3 bars of the first entry and the 1e-5 / 6e-2 bars of round 2 are no longer asserted anywhere. Open, read as the flat azimuth: at the default stop the rule arm from 103.0° ends 1.47e-2 rad (0.27 σ_φ) from φ = 0 at a χ² 3.3e-3 higher, seen in this one case on one platform.
  *Gotchas.* χ² along the azimuth on the frame fixture is flat near φ = 0 (near quadratic below about 1e-2 rad, quartic from about 0.07 rad), so a fit's stop wanders along it, and either arm can be the one that wanders: on CI py3.11 it was the forward-difference arm, 1.5e-3 rad off. A bar between two such fits carries the measured spread, never a tighter one.
  Next: the maintainer reviews #1731 and closes the WP after it merges. `MOMENT_DIRECTION_SUPPORT` gains a third reader, whose audit row belongs with #1636's tiering. #1730 (a cell + moment stage that stops "converged" without the closing stage) stays open. #1611 also names this WP; whichever merges second re-reads this log.

- **2026-11-05** (post-merge record) — PR #1403 merged at `2adc98c70`. Its own entry is below and lacked the sha. Status stays 🔄, and the Jacobian task stays unticked until a solve uses the branch.

- **2026-12-02** (ghostshift close-batch, PR #1957) — no work on the moment this session. Contributor PR #1937 (Mike) merged at `f10d930ef` and closed issue #1826. `magnetic_supercell` now builds a child cell of any length on one axis, such as `23a,b,c`. `lattice_cosets` (`crystallography/magnetic/supercell.py`) tests coset membership exactly and has no size limit. It keeps every coset list it returned before identical, element for element and in order, so no child atom's coordinates or labels moved. The #1826 entry left `### Inherited`, because the PR delivered it. Nothing else in the WP moved, and this entry was written from the PR, not re-run.
  This entry sits below the 2026-11-05 one on purpose. Open PR #1731 prepends its own entry at the top, and two entries there would conflict.
  Next: unchanged.

- **2026-11-04** (ghostshift runner, PR #1403) — the analytic Jacobian for a moment's *angles* now exists and is proved exact, but no fit uses it yet. A caller who builds the Jacobian can ask for exact angle columns, and on the vendored LaMnO₃ pattern they meet the exact oracle where the forward difference every fit still uses is off by 7e-8 to 1e-6. Switching it on for every fit still breaks one test the way #1206 found: a fit that starts exactly on a direction the symmetry fixes stays on a maximum. Fixing that needs an escape mechanism (a seeded tilt, a curvature step or something else), and that is a design choice the maintainer asked Michael to own (#1075, 3 Nov). So the switch is off, nothing any fit returns has moved, and the choice is filed as open questions in issue #1404.
  *Done.* `least_squares._moment_reach_ok(..., angles=False)` and `_make_jacobian(..., moment_angles=False)`: with the flag on, `_moment_column` claims any column whose reach is moment DOFs of one phase, angles and mixed modulus/angle reach included. The reach is still read off `_column_extras`. No caller passes the flag (grep), so the default dispatch is byte-for-byte the old one. `backend/traced.py`'s decline comment now covers both arms, and the twin still declines every magnetic model by name. Tests: `test_moment_jacobian` gains the LaMnO₃ BT-1 states (`REAL_STATES`, 62.448 and 62.441, Mn2 free in all three DOFs at a seed off every fixed direction, unfitted, real counts and σ). It also gains `test_a_dispatched_angle_column_meets_the_exact_oracle` (three synthetic states and the two real ones, each asserting the default dispatch fails the same bar), `test_a_dispatched_angle_column_meets_central_differences`, an `angles` arm of the dispatch-claim test, and the dispatched zero column at the symmetric seed. `test_cross_backend` gains the `magnetic_angles_analytic` config, whose numpy reference is the angle branch (`MOMENT_ANGLE_CONFIGS`, through `_jacobian_for(..., moment_angles=True)`, so the precision-policy exit is the shipped one), with a spy test asserting that the matrix's own reference claims all three moment columns and with the traced decline row.
  *Measured* (macOS arm64, `[dev,jax]`, Python 3.12, base `dd55ec4f5`). Dispatched angle column against the exact oracle: 8.7e-15 to 2.6e-14 on synthetic, 2.8e-14 to 1.1e-13 on LaMnO₃ (bar `REAL_ORACLE_BAR` 1e-12), against 7.4e-8 to 1.8e-6 for the default forward difference. Against central differences: 1.4e-9 (`extinction_live`) and 1.1e-9 to 4.6e-9 (LaMnO₃), bar 2e-8. Positive arm: with the dispatch patched to `angles=False` and then restored, all 9 new pinning rows failed, synthetic and real. Probe with angles forced on for every solve: the 7 failures in the magnetic fast files are the 4 dispatch-claim rows that assert the decline, the symmetric-seed row, and `test_magnetic_moment_frame`'s `[101.1]`/`[103.0]` at |m| 3.1804 and 3.1766 against 3.1772(5), #1206's stall to the digit. Cr₂WO₆ 4 K/150 K and LaMnO₃ acceptance (5 rows) still passed. Reader output (`tests.reader_output`): exit 0, unchanged. `tests.audit_delta`: no row or declaration changed, so the generality judge was not dispatched. No `_audit` change, and the new defaulted flag reproduces the existing dispatch, so it adds no heuristic. Fast suite on the final tree (`-m "not slow"`, `-n auto --dist loadgroup`): 13 877 passed, 235 skipped, 34 xfailed. The branch adds 29 fast items, 24 passing and 5 skipping by declaration: the new config's jax and torch rows (no traced twin) and its axial row. `tests.added_test_times` on this run's junit gives 0.33 s over the three new test functions (0.25 s for the exact-oracle rows), so nothing joins the slow tail. The full suite did not run: no default changed, so no measured number can move. Every solve dispatches exactly as before, and the converged magnetic fits are unchanged by construction. WP acceptance (`test_magnetic.py`, `test_cross_backend.py`) and ruff: green.
  *Review* (`/code-review high --fix`, 8 findings, 4 fixed in `899c7a7f9`). Fixed: the spy test watched a Jacobian it built itself, so emptying `MOMENT_ANGLE_CONFIGS` left it green (it now spies `_analytic_jacobian` and fails under that sabotage); `_for_backend` re-implemented `_jacobian_for`'s exit (now a `moment_angles` keyword there); `_moment_column`'s docstring said moduli only; `CENTRAL_FD_BAR`'s comment claimed ~10× margin where LaMnO₃ gives ~4×. Declined: `REAL_ORACLE_BAR`'s margin is measured on darwin/arm64 only (CI's Linux legs settle it; widening without a number would be a guess); no solve reaches the flag (the design question of issue #1404, recorded rather than decided); the FD-oracle tests read the default Jacobian on the new config (a coverage note, now said in the `MOMENT_ANGLE_CONFIGS` comment); the new bit-identity asserts compare two arms in one process, so the compiled-kernel path cannot differ between them.
  *Gotchas.* The exact oracle's two-step sinc solve is exact only where y is linear in |F_⊥|² (no extinction). The real states run with extinction at its CIF value of 0. An angle column at a symmetry-fixed start is an exact zero under the branch, which is the stall's mechanism, not a defect in the column.
  Next: Michael answers issue #1404 (which escape, if any, and whether a solve reaches the branch through a visible option). The PR that turns the branch on then re-runs WP-2068's six deep-maximum starts with the angles on and adds the whole-fit either-way comparison. The task stays unticked until a solve uses the branch.

- **2026-11-01** (ghostshift close-batch, PR #1287) — no work on the moment this session. WP-1329 closed and its three unfinished notes were folded into this WP's `### Inherited`: the joint-fit hold of a per-histogram moment, the powder-twin reading of path dependence in the series fences, and the provisional declaration for `MagneticTrajectory` and `MagneticOnset`. The maintainer ruled the fold on 2026-11-01. This WP was chosen because it owns the moment and its hold, and no session or open pull request holds it. Nothing else in the WP moved, and the code of the three notes was read, not run.
  Next: unchanged (the analytic moment branch); the three notes wait in `### Inherited`, and note (1) should be run on a two-histogram moment before it is fixed.

### 2026-10-31 — the moment moduli's analytic Jacobian landed from outside

PR #1206 merged (`ce2e03d7`) after two `/pr-review` rounds. This is the handover entry the review promised the contributor, and it holds what the PR's code comments point at. A moment modulus's Jacobian column is now analytic. An angle column keeps the peak chain's forward difference. `scattering.d_magnetic_f2_d_dofs` gives ∂(p²⟨|F_⊥|²⟩)/∂(every moment DOF of a phase) in one pass. F is linear in each moment and P = I − Q̂Q̂ᵀ is real, symmetric and idempotent, so ∂|F_⊥|²/∂d = 2·Re[(P·F)ᴴ·∂F/∂d] with no ∂P term. `least_squares._moment_column` takes the moduli of one phase at any atom, with an affine tie between two sites or a named variable summed through C. `_moment_reach_ok` declines everything else by name. The exact oracle holds the built columns to 2.6e-14 (bar 3e-13), where the replaced peak-chain column sits at 5.0e-7. A modulus driven by a variable meets it at 2.7e-14. Angles stay declined because an exact angle column is 2.3e-16 of the modulus column at a start the symmetry fixes. On `test_magnetic_moment_frame`'s P 1 2/m 1 fixture the fits from β₀ = 101.1° and 103.0° then stopped at φ = 0, with χ² 10.9 and 3.7 above the minima at φ = ±0.047, and the pinned |m| = 3.1772(5) failed (3.1804, 3.1766). That stall was measured on darwin/arm64. On linux/x86-64 the round-off column walked off unaided, so leaving depends on round-off, and the decline stands on both. Measured on the pre-split head with the angles analytic too: Cr₂WO₆ 4 K shows no measurable change in time; eight collinear sites fit in 0.22-0.32 s against 0.39-0.52 s; a near-flat case (Pmmm with b → a, the azimuth about c flat) agrees in the modulus esd to ≤ 6e-6 and has no angle esd in either arm; a 24-DOF fit with a near-singular normal matrix moved every esd by 1.65 %. The 8-site n = 3 fit takes about 52 s either way, 96 % of it in `stationary_angle_test` → `_joint_newton` (its finite-difference second derivatives), which #1207 proposes to make analytic. After the split, with the moduli alone, Cr₂WO₆ 4 K against the same fit with the modulus columns forced to the forward difference: χ² 4.4e-11 relative, values 5.5e-6 esd, esds 7.2e-7 relative, Rwp 0.10475 in both. The either-way test's bars carry both platforms: values 1.0e-9 esd (darwin/arm64) and 4.1e-9 (linux/x86-64), esds 5.9e-7 and 6.0e-7 relative, against bars of 1e-4 and 6e-6. No `_audit` row changed (`tests.audit_delta`: no row or declaration changed). The angle seed and the angles' dispatch left the PR under #1224's ruling that a machinery PR adds no tier-3 row, and they return together in their own PR. That PR owes the tilt varied over at least three unrelated families (the frame fixture, Cr₂WO₆ 4 K, LaMnO₃ BT-1, and the 20 simulated structures `SEED_TILT` was first measured on), a comparison with the curvature-sign step #1207 would allow, and a positive arm that asserts the seed's record and the seeded minimum, since the unseeded stall depends on the platform. Still declined: a split magnetic draw (WP-1343) with extinction evaluated, whose cross-component term E(|F|²_tot) is not written, and every traced backend, by name. CI at the head had `fast py3.11 2/2` hang after 99 % with no failing test. The Jacobian task stays unticked, and its note "No analytic moment branch yet" now holds for angles only. Gate (the six PRs of this round merged together onto main `766c3505d`; macOS arm64, `[dev,jax]`, Python 3.12): fast 12 884 passed, 223 skipped, 32 xfailed; slow 435 passed, 18 skipped, 16 xfailed, with one GUI-boot socket timeout under load that passed alone in 5 s; ruff and the `-W` manual build clean.

### 2026-10-07 — #612's refusals landed from outside

PR #787 merged as `d8765afa` and closed #612, the inherited item above. Gated
together on a nine-PR stack replayed onto `main` at `f99fab05` (stack
`16a95cef`, macOS arm64, `[dev,jax]`). The whole suite gave 8912 passed, 113
skipped and 2 failed. Both failures fail identically on bare `main`: the
`toy_anomalous` golden (#760) and
`test_the_reduction_map_takes_a_to_f_where_the_reduction_does`. After the last
merge, `main` at `a65dca1a` is content-identical to the gated tree.

Rock salt at k = ½½½ is now refused by name on both `nuclear_group` branches,
before any `Phase` is built. `lattice_cosets` takes an exact `|det P|` and
refuses a fractional one. The parent branch tells its two refusals apart:
`MagneticGroup.transformed` raises `LatticeNotPreserved` for a non-integral
conjugated rotation (a k that lowers the class). The operation-count refusal
names the transform, since a user `transform=` with no k reaches it. Both
texts keep what `strategy.magnetic._supercell` matches on.

MnO and NiO at the L point still get no supercell, only a named refusal, and
`solve_magnetic` records it in its trials. A skill row in `magnetic.md` waits
until agents meet the refusal. The analytic moment branch is untouched.

### 2026-10-04 — LaMnO₃, the second dataset, and fit plots

The moment is now checked on a second real pattern, and the package picks the
right magnetic structure where a published tutorial says the choice is made.
On LaMnO₃ at 50 K, rietx puts 3.56 μ_B on Mn along a under Pn′ma′, and fits
markedly worse under the rival group Pnma, at the pair of lines the tutorial
names. Every magnetic refinement in the suite now draws its fit for a person
to look at. One thing found on the way is not this WP's: GSAS's Gaussian
widths may be read 2.35× too narrow by two of rietx's instrument readers,
filed as WP-1543.

*Done* (a lane, checked and re-run here): `gsas2_bt1_lamno3_50K.gsas`,
`gsas2_bt1_cu311.inst` and `gsas2_bt1_lamno3.cif` vendored byte-identical
from the GSAS-II tutorials repo at `ddc0dc3c` (`Magnetic-I/data/`), with
`tests/data/README.md` rows. The CIF is GSAS-II's own export, with no ICSD or
FIZ notice, read whole before vendoring. `test_acceptance_magnetic_lamno3.py`
(slow, `xdist_group("magnetic-lamno3")`): a nuclear fit over the tutorial's
6-156° with the 15.69° contaminant line excluded, then Mn³⁺ under BNS 62.448
(Pn′ma′) and 62.441 (Pnma), seeded (1, 0, 1) μ_B with the azimuth DOF held,
which is the tutorial's My = 0 hold. `read_gsas_prm` refuses the `.inst`
(its bank's first profile is GSAS type 1), so λ = 1.5403 Å and the type-3
`GU GV GW` are taken by hand, converted with `io.recipe.GAUSS_CENTIDEG2_TO_DEG2`.
`test_acceptance_magnetic.py` gains a `draw()` helper; the Cr₂WO₆ 4 K
nuclear, 4 K moment and 150 K null fits now write full-range and 8-50° plots.
Two `validation_matrix` rows (characterisation), `docs/VALIDATION.md`
regenerated.

*Measured* (`[dev]`, macOS arm64): Pn′ma′ |m| = 3.558 ± 0.049 μ_B (73σ),
m = (3.543, 0, 0.325), the c component 1.5 esd from zero; Rwp 13.81 %
nuclear-only, 6.31 % Pn′ma′, 8.44 % Pnma (Pnma's moment 3.335 ± 0.079 μ_B
along c). χ² over 32.8-35.0°: 67 against 2711. The bands are sized from these
and stated beside each assertion: 3.3 μ_B ≤ |m| < 4 μ_B − 3 esd (Mn³⁺'s
spin-only ceiling, gS for S = 2), and no literature magnitude, since the
tutorial quotes none, the corpus holds no LaMnO₃ paper and GSAS-II is not
installed. The 2026-09-24 entry below compares a read-and-test run against
"about 3.7 published" and names no source, so that number is not used here.
Both magnetic acceptance files: 5 passed, in 3-4 s. `test_magnetic`,
`test_docs_consistency`, `test_portability`, `test_validation_matrix`: 776
passed. Final tree, current with `origin/main`, nothing else running: fast
selection 8175 passed, 159 skipped, in 2:31, **+11** against main by junit
id: the two rows through `test_validation_matrix`'s five parametrised checks,
and `test_structure3d`'s colour check, which runs over every CIF in
`tests/data`. The full suite was not run: the change is test-only and moves
no measured number.

*Review* (`/code-review high --fix`, eight findings, no correctness bug).
Fixed: the suite reads λ, the Gaussian terms and S/L, H/L from the vendored
`.inst` instead of typing them; this entry's time, count and literature
sentences; WP-1543's pointer by name; a long docstring line. To WP-1543: the
`.prm` reader refuses a bank whose first profile is type 1 even when a type-3
one follows. Declined: moving `draw()` into a shared plotting helper, since
about ten suites repeat those lines and that is a change of its own.

*Seen in the plots*: Pn′ma′ fits well; its largest residual is the magnetic
(010) line at 11.5°, calculated about 15 % low and slightly broad. Pnma misses
the 33.3°/34.4° pair visibly. The Cr₂WO₆ 4 K magnetic line at 16° carries a
derivative-shaped residual; the 150 K null is clean.

*Gotchas*: freeing the axial S/L and H/L terms (the tutorial's SH/L step) ran
the final stage into its 200-iteration cap, so they are held at the file's
0.04/0.03. The (010) shortfall is unexplained: the Mn³⁺ ⟨j₀⟩ form factor at
s ≈ 0.07 Å⁻¹ and the low-angle asymmetry are the two candidates, and the ITC
§ 4.4.5 cross-check of A5's table (References) would settle the first.

*Next*: the Jacobian item, the WP's last open task. Before it, if the (010)
line matters to anyone, check Mn³⁺'s ⟨j₀⟩ against ITC Table 4.4.5.

### 2026-10-03 — three references found and LaMnO₃'s licence checked, by a cleanup session

Nothing this WP needs is still with the maintainer. The three references it
marked "ask" are in the maintainer's library, and the second dataset's
licence allows vendoring it.

*Done* (WP-file edits only): *International Tables* Vol. C § 4.4.5 (Tables
4.4.5.1-14, the ⟨jₙ⟩ coefficients A5's cross-check needs), Perez-Mato et al.
(2015) and Gallego et al. (2016) recorded as held. `Magnetic-I/data/
LaMnO3_50k.gsas` and `BT1_Cu311.inst` sit under the GSAS-II-tutorials
`LICENSE`, the one the `gsas2_*.gpx` fixtures ship under. *Next:* vendor
LaMnO₃ and add it to the acceptance, then the analytic moment branch.

### 2026-09-26 — k ≠ 0's magnetic supercell landed from outside

A commensurate k ≠ 0 magnetic structure can now be stated. As magCIF does, it
is stated in its magnetic supercell, with the parent's k recorded beside it.
The satellites are then the child cell's own reflections, and one scale covers
the nuclear and magnetic parts, as § "The shape we chose" asks. It arrived as
the contributor's PR #477, split out of #433 at the first review, parked
until #433 and #448 landed, and reviewed over two rounds. No task line ticks: the
tasks track the k = 0 moment, and this is the k ≠ 0 route the design section
describes.

- *Done*: PR #477, merged as `63e2a8c4`.
  `crystallography.magnetic.supercell.magnetic_supercell` returns a
  `SupercellStatement`: the child `Phase`, the transform,
  `child_group_named` and the statement's own diagnostics. There are two ways
  in.
  - A candidate from `isotropy.candidates`, which inherits that function's
    2k ∈ L* fence.
  - An explicit group with its `transform_BNS_Pp_abc` transform, which works
    for any commensurate k. The docstring's case is Mn₃O₄: I4₁/amd at
    k = (0, ½, 0), which `candidates` refuses.

  `nuclear_group` chooses what the child's `space_group` states: `"parent"`
  (the parent's group carried through the transform) or `"magnetic"` (the
  magnetic group with ε dropped).
  - **An unnamed child is an operation list.** Where no Hermann-Mauguin symbol
    generates the child's nuclear group in the child cell, the child is #448's
    operation-list phase under a bracketed label, with an info
    `CHILD_GROUP_UNNAMED`. The usual cause is a parent half translation along
    the doubled axis, which becomes a quarter in the child. The diagnostic's
    `where` is `space_group`, relative to the returned phase, because the
    statement cannot know its phase's index.
  - **The anti-centring ties are part of the statement.**
    `anti_translation_ties` gives the affine ties for `Refinement.tie`, and
    `anti_translation_residual` measures how far a refinement has left the
    declared group. Without the ties, the two cosets of a parent site are
    independent columns, and their ferromagnetic combination is free. Both
    cite Gallego et al. (2012) eq. (3).
  - **The parent's k is provenance.** `MagneticSymmetry.propagation_vector_parent`
    records it. Only `magnetic_supercell` writes it, and it never generates
    a reflection: a k beside a moment model is still refused by
    `refuse_moment_model_with_k`. `SCHEMA_VERSION` is 0.31.
- *Not done*:
  - A MAGNDATA k ≠ 0 round trip and real-data k ≠ 0 acceptance. `Magnetic-III`
    and `Magnetic-IV` (#257 A7) are the public candidates, with k unconfirmed.
    Every fixture in the PR is synthetic.
  - `magnetic_supercell(components=[…])` for a multi-irrep moment.
  - The GUI's `symmetryLine` closest-type wording, carried from #448.
  - The task list's own open lines: the analytic moment branch, LaMnO₃ and
    the PNGs.
- *Gotchas found in review*: round one found two bugs, and both are fixed with
  tests. I mutation-checked both: restoring the old line fails its tests.
  - **The origin shift was applied in the wrong frame.** With an origin shift
    on the explicit route, the child's group sat at a different origin from
    its atoms. `MagneticGroup.transformed((Q, q))` realises x′ = Q·x + q,
    and the atoms sit at P⁻¹·(x − p), so q is −P⁻¹·p, not p. The error is
    (I − W′)·(p + P⁻¹·p), which is a lattice vector for some shifts and
    not for others. So `1/2,0,0` on P4/mmm built, while `0,0,1/4` was
    refused as "not a whole orbit". A shift that puts translations off gemmi's
    1/24 grid is now refused by name.
  - **The seed was normalised in the wrong metric.** `tilted_seed` received a
    unit cubic cell, so an oblique child's seed had the wrong modulus: 2.324
    μ_B for `magnitude=3` on a hexagonal child. The child's own cell now goes
    through.
  - **Docstrings cited code that exists only on the contributor's fork.**
    They named fork-only functions, files and tracking labels, and all of them
    are restated in terms of `main`. `child_basis`'s alternate-basis chooser
    went with them, because its oracle was fork-only.
    - Against `main`'s `cell_constraints` it never switched a basis: 639
      (group, k) pairs in the contributor's sweep.
    - Where it would have switched, the child is now refused by
      `_unnamed_child` rather than restated in another primitive cell of the
      same lattice.
- *Measured on the merged tree* (`main` `b16772f0` + #477, a fast-forward;
  Linux x86_64, python 3.12.3, `[dev,jax]`, 4 cores, run as root, nothing
  else running):
  - ruff clean.
  - Fast suite: 6235 passed, 106 skipped, 1 failed, 21:00. The failure is
    `test_telemetry`'s unwritable-directory case, which cannot hold as root.
    passed + skipped + failed matches the contributor's 6342.
  - Full `-m slow`: 226 passed, 14 skipped, 2 failed, 1:27:20. Neither
    failure is the PR's.
    - The ramp runaway guard in `test_held_phase` (154 s against 60 s under
      `-n auto`) passes when run alone.
    - Brucite's strict xfail passed. It is red on `main`'s nightly of
      2026-09-25 too, and xfails when run alone.
  - CI's fast jobs and lint were green.
- *Next*: #468 (WP-1326's satellites) conflicts with this merge in six files
  and renumbers to `SCHEMA_VERSION` 0.32. After it come the analytic moment
  branch, LaMnO₃ once its licence is checked, and the acceptance PNGs.

### 2026-09-25 — the operation-list phase landed from outside

A phase can now carry its own list of symmetry operations. It is for a group
that no Hermann-Mauguin symbol names in its cell, as when a doubled cell turns
a glide's half translation into a quarter. A k ≠ 0 magnetic supercell needs
it. It arrived as the contributor's PR #448, which the first review round
of PR #433 split out, and was reviewed over two rounds. No task line ticks,
because the tasks track the k = 0 moment and this is k ≠ 0's prerequisite.

- *Done*: PR #448, merged as `48118bb6`. `Phase.symmetry_operations` holds
  the list, and `SCHEMA_VERSION` is 0.30. With a list present, `space_group`
  is a label. A bracketed label (`"Pm [unnamed in 2a,b,a+c]"`) requires the
  list, and a plain symbol must generate it exactly. Every symmetry consumer
  reads `resolve_group(phase.space_group, phase.symmetry_operations)`. A phase
  with no list takes the old path bit for bit, on the numpy and compiled paths
  both. Three facts change how anyone builds on it. A structure CIF writes the
  list as a symop loop, and `structure_from_cif` reads it back only beside a
  bracketed label. The GSAS, GSAS-II, TOPAS and FullProf writers refuse such a
  phase by name (`symmetry.refuse_operation_list`), because each format states
  a group only as a symbol. And the GUI's facts for such a phase quote the
  closest type's `number`. They give `None` for `hall`, `symmorphic`,
  `enantiomorphic` and `reference_setting`, which depend on translations the
  closest type does not have.
- *Not done*: `magnetic_supercell` builds this kind of phase for a k ≠ 0
  structure. It is on the contributor's `pr/wp1327c-magnetic-supercell`
  branch, with `MagneticSymmetry.propagation_vector_parent`, the supercell
  tick-row case and the `CHILD_GROUP_UNNAMED` row. That PR opens next, rebased
  onto `main`.
- *Gotchas found in review*: round one found three readers that still
  resolved the label instead of the list. `merge_magnetic` dropped the list,
  so `report()` raised on any moment on such a phase. The GUI's facts showed
  an error row beside working sites, and its preview compared against no
  orbits, so an orbit collision went uncaught. A structure CIF wrote the label
  with no operations, and no reader could expand it. Fixing the GUI exposed a
  fourth: `with_symbol` kept the list, so the validator refused every typed
  symbol but the list's own. All four are fixed in the PR with tests. The
  `Phase` closure check is now cached per list, because `validate_assignment`
  reran it on every field write. The contributor measured 35-37 ms a write on
  `F d -3 m:2`'s 192 operations before and 2-3 µs after.
- *Measured on the merged tree* (`main` `bbc2ef9d` + #448; darwin/arm64,
  python 3.12, `[dev,jax]`, nothing else running): ruff clean, and the fast
  suite 6196 passed, 91 skipped. The Sphinx `-W` build was clean. Full
  `-m slow`: 226 passed, 9 skipped, 1 xfailed. On the tree before #467 and
  #469 merged, the fast count was `main`'s plus 58, which is this PR's fast
  ids. CI's py3.11 job was first cancelled by the old 20-minute guard, and it
  passed on a rerun in 16 minutes.
- *Next*: the supercell PR. It also makes `symmetry.OperatorGroup`'s
  docstring true, since that names `magnetic.supercell.resolve_child_group`.
  The GUI panel's `symmetryLine` still prints `No. 123` for an operation-list
  phase, where the `.rxt` line says "closest type No. 123". That fix is a
  client change and a dist rebuild. After those come the analytic moment
  branch, LaMnO₃ once its licence is checked, and the acceptance PNGs.

### 2026-09-24 — the k = 0 moment landed from outside

rietx can now refine a magnetic structure. A moment is stated on a site of
a nuclear phase, under a magnetic space group given as its operator list,
and refined against a constant-wavelength neutron pattern with the phase's
one scale. The report says what the powder cannot see: a direction it is
blind to comes back held and unmeasured, and a moment within three of its
own esds comes back unsupported rather than small. It arrived as the
contributor's PR #433, reviewed over two rounds. The first round split the
k ≠ 0 supercell and the operation-list phase out to their own PRs, and asked
for the real-data acceptance to ship. Seven of nine tasks are ticked.

- *Done*: PR #433, merged as `14239188`. The Tasks above say which landed
  and how. Three facts change how anyone builds on it. `SCHEMA_VERSION` is
  0.28 on `main`, and the maintainer's open #446 also claims 0.28, so it
  renumbers. `RadiationCapability.magnetic_scattering` is derived from
  `scattering.MAGNETIC_SOURCE_KINDS`, the table `magnetic_wanted` dispatches
  on. `MomentEvidence.supported` is `bool | None`, with `None` where the
  modulus has no esd.
- *Acceptance, against this file's text*: the Cr₂WO₆ pair ships verbatim
  from GSAS-II-tutorials `924e9eb8`, SHA-256 checked against upstream. The
  suite starts from ideal trirutile positions, because the tutorial's CIF is
  an ICSD entry. **The 2.35(2) μ_B bar is not met by either code**: current
  GSAS-II on the tutorial's own steps gives 2.121 ± 0.019, and the shipped
  protocol gives 2.12 ± 0.06. So `test_acceptance_magnetic.py` asserts a
  1.9-2.3 envelope, a ratio above 10 and alignment along a. **The null is
  met by the ratio rule, not by the floor**: 0.067 ± 1.02 μ_B, `supported`
  False, Rwp unmoved to 1e-3. The WP text says "held at its floor". The
  shipped value stays off the floor, and the `MomentEvidence` docstring
  explains why the ratio is the honest test. LaMnO₃ (3.54 ± 0.33 μ_B
  against about 3.7 published) was run read-and-test and is not vendored.
  The cubic-collinear, QPA and no-moment bit-identity items ship as tests.
- *Gotchas found in review*: `magnetic_reflections` had skipped the
  parent's centring along with the glides. It now applies each centring
  unless the magnetic group carries it as an anti-centring (BNS type IV). A
  moment DOF the phase hold took was released by the direction probe, which
  skips `dof0`, so a still-invisible phase's modulus walked (2.12 → −1.73 μ_B
  on the fixture). The paired esd was built from |dof0| and flipped its
  cross term for antiparallel sites.
- *Measured on the merged tree* (`main` + #425 + #438 + #433, the tree this
  merge produced; Linux x86_64, `[dev,jax]`, 4 cores): fast suite 1 failed,
  6067 passed, 101 skipped, which is +117 passed and +5 skipped from this PR.
  The failure is `test_telemetry`'s root-only case. GUI vitest gave 594
  passed, svelte-check was clean, and the dist was byte-identical. Full
  `-m slow`: 2 failed, 193 passed, 9 skipped, with every magnetic slow file
  passing. Both failures were load (WP-1415's entry of this date).
- *Next*: the contributor's two follow-on branches, the operation-list phase
  with the CIF exporter's `resolve_group` fix, then `magnetic_supercell` on
  top of both. Either can make `symmetry.OperatorGroup`'s docstring true
  again, since it names two functions `main` does not have (already so
  before this PR). After those: the analytic moment branch, LaMnO₃ once its
  licence is checked, and the acceptance PNGs. WP-1458 (a null group's
  zero-intensity ticks quieting `LOW_ANGLE_UNMODELLED`) was filed in review.

- **2026-09-02** — created, from the assessment of PR #221. That proposal
  left two decisions open, the stated form and the QPA exclusion; both are
  taken here with the rejected alternatives recorded, and the dataset the
  proposal did not name is the GSAS-II tutorial data whose provenance the
  package already vendors. No code touched. First task is the schema.
