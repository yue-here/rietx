# WP-1910 — the extinction screen at a small cell error, and the other centring

Milestone: unscheduled · Status: 🔄 2026-12-30 — a poor cell-free fit starts again from four more cells and the gate's bound is 0.55 (Mike, 2026-12-29); open: his date on two audit rows, a refutation limit that allows for the count of positions (his session builds it), and his answer on point 2
Track: What fires, and what stays silent
Depends on: —
Priority: P3 2026-12-30 — the default's wrong class is fixed, and what is left waits on Mike

## Goal

`determine_extinction_symbol` states what it requires of the cell it is
handed. A cell a few hundred ppm off then either gets the certified class or a
finding that names the cell as the cause. A P candidate whose R twin is in the
candidate list is told that the screen cannot reach the twin's groups.

## Context

**Source.** Issue #726 (2026-10-05), a design proposal on the IUCr CPD
round-robin SRM 676a corundum pattern (`tests/data/qarr/corundum.prn`;
Madsen et al. 2001). It asks which of two behaviours is intended and for the
documentation to say so.

**1. The screen holds the cell.** Its first step is one shared profile fit of
the absence-free lattice group under `workflow.validation_plan`
(`src/rietx/indexing/workflow.py:256`): background, one shift parameter, `w`,
then `u/v/x/y`. The cell is held on purpose. The docstring argues for
*validation*: "the candidate *is* the hypothesis under test … a candidate whose
metric is slightly wrong is supposed to validate badly". Every class is then
fitted with that cell and instrument frozen (`indexing/extinction.py:654`,
pipeline steps 1-3). A uniform cell error leaves a tan θ position error that
the one shift cannot take, and the absence test reads the misfit at forbidden
positions as intensity.

Measured on `32ef5a6` (`[dev]`, Linux) with the suite's own fixture from
`tests/test_extinction_symbol.py` (`corundum_inputs`: `qarr_instrument()` +
`seed_widths`, 20-90°, certified cell a = 4.759355, c = 12.99231 Å), every
axis multiplied by the factor:

| factor | best class | `R - c -` | shared-fit Rwp |
|---|---|---|---|
| 0.9992 | `R - c -` (ΔBIC −2925.9) | survives | 0.2618 |
| 1.0000 | `R - c -` (ΔBIC −3434.4) | survives, 0 of 6 testable occupied | 0.2587 |
| 1.0004 | `R - c -` (ΔBIC −1811.8) | survives | — |
| 1.0006 | `R - - -` | refuted at (2,0,−1) 44.406°, 1 of 7 | 0.3035 |
| 1.0008 | `R - - -` | refuted at (2,0,5) 56.904°, 1 of 8 | 0.3375 |
| 1.0012-1.0030 | `R - - -` | refuted, 2 of 8 | — |

`R - - -` lists `R 3`, `R -3`, `R 3 2`, `R 3 m`, `R -3 m`, and none is the
certified `R -3 c`. (2,0,5) is one of the two positions WP-1077 removed as
neighbour-tail evidence; here it comes back through the cell. The reporter
measured the flip at ×1.0008 on their own instrument and said ×1.0012 still
passed with `qarr_instrument()`. That second reading did not reproduce with
the seeded fixture. Their certified-cell ΔBIC (−1284) is from another
instrument.

**Where a caller meets it.** The skill's indexing recipe
(`docs/skill/rietx/references/diagnostics-indexing.md:193-197`) runs
`rietx.refine(..., mode="lebail", plan="profile_only")`, discards the result,
and screens `cell`, the unrefined index candidate. The manual
(`docs/manual/using/indexing.md` § The extinction symbol) says to give the
screen "a range and a width law its profile fit can actually match", and says
nothing about the cell. Under the acceptance protocol, `index_pattern`'s
corundum cell sits within 150 ppm of the certificate (asserted in
`tests/test_acceptance_indexing.py`, `test_a_certified_lab_pattern_…`), inside
the measured +0.04 %. The reporter's index cell (a ≈ 4.765, +0.12 %) came from
their own protocol and was not re-run here.

**2. The other centring.** `compatible_groups` (`extinction.py:206`) keeps
the groups whose centring is the candidate's, and its docstring excludes the
`:R` settings because an R lattice arrives in hexagonal axes. Measured: a
trigonal R candidate reaches 7 groups including `R -3 c`; a trigonal P or a
hexagonal P one reaches 45, with no R among them. So a caller who keeps the
hexagonal P twin, which a Le Bail Rwp ladder favours because it has three
times the reflections, can never reach `R -3 c`. The candidate carries no
signal for this. `bravais_ambiguous` means only "the lattice symmetry appears
only at a loose tolerance, or the two methods disagree"
(`schemas/indexing.py:439`, set at `consensus.py:631`). The supercell check
(`supercell_refuted`, WP-1449) relates a superlattice to its parent in the
ranking, never in the screen. Whether `index_pattern` lists the P twin for
corundum, and with which caveats, was not checked here.

**What the reporter proposes.** (1) Document the contract in `indexing.md`:
the cell must be certificate-quality, with the margin and the remedy (refine
the cell by Le Bail first). (2) Optionally a caution, `CELL_OFFSET_REFUTES_CLASS`
in their words, when the best class's verdict flips under ±0.1 % cell scale
(two more evaluations). On this fixture it would fire at the certified cell
itself, since +0.06 % already flips it. (3) When the list holds a centring
twin, say so and screen both, or refuse to name a centring. Explicitly not
proposed: loosening the absence test, whose null model is deliberately silent
where the profile is wrong (WP-1077).

**A fourth option, from this triage.** Refine the cell inside the screen's
shared absence-free fit, then freeze it for every class. Validation's reason
for holding the cell does not transfer: in the screen the *class* is the
hypothesis and the lattice is given. This needs measuring on the three
real-data rows (FAP, NAC, corundum) before it lands, since every class
inherits the shared fit.

**Seen in passing.** The manual's corundum numbers in that section (ΔBIC
−218, five testable positions, shared-fit Rwp 0.149) are not what the suite's
fixture gives on this tree (−3434.4, six, 0.2587). The manual may describe
another protocol. Re-measure before editing the section.

**Fences.** Markvardsen, David, Johnston & Shankland (2001) is the Bayesian
form of the screen. Its full posterior is a v2 fence (`extinction.py:100-104`)
and is not proposed here. No code is ported.

### Inherited

- **2026-12-30, from the issue triage (#2717, a wrong answer with full confidence): a halo or a foreign line refutes the true class, and the
  screen then names the class with no absences. For Mike.** Reproduced at `4240f87aa2` (Windows, `[dev]`) with the issue's script and to
  its digits, on the repository's CuCr₂O₄ pattern at 289 K. A caller can avoid this case today by declaring the halo as a
  hump, and the true class then comes back. A class is refuted when a position it forbids holds intensity. An amorphous hump or an impurity line there refutes the true
  class. The class that forbids nothing cannot be refuted, so it is what remains and `best_or_none()` returns it.
  The issue addresses the maintainer. Indexing calls are Mike's since 2026-12-15, so it is his.
  *The decision, Mike's.*
  1. Name no class while a refuted class has the lower ΔBIC. This needs no new number. On the reporter's 60 patterns, wrong
     answers fall from 17 to 7. The rule was found on those same patterns, so it wants others before the count is quoted.
  2. Test each position against the local background and not zero (#726's direction). It acts on the cause for a hump, and does
     nothing for an impurity line.
  3. Leave it. The ranked list still shows the refuted class and the positions that refuted it.

  Two rulings bear on it. No print, exit status or badge picks a class (Yue, 2026-12-22), so only a caller who asks
  `best_or_none()` meets this. Mike's refutation level of 0.00135/n (ruling 5 of 2026-12-27) changes none of the 17
  (the reporter's count). Take it with the two other open decisions in § Tasks.
- **2026-12-10, from WP-1986: the Guides tab's indexing page no longer waits on this WP, and it
  pins the fluorapatite screen.** `docs/docs/guides/indexing.md` (guide 18) runs
  `determine_extinction_symbol(data, candidate, lab)` at the defaults (`refine_cell=True`,
  whole scan) on the indexer's first `FAP.XRA` candidate and quotes every class's ΔBIC and
  verdict: `P 63 - -` at −17.3 kept, `P - - -` kept, the other five refuted by forbidden
  intensity, `EXTINCTION_SYMBOL_AMBIGUOUS` at a decisive bar of 19.3 naming (0 0 5) at 68° and
  (0 0 7) at 103°, `best_or_none()` None (on `9b4230466`, arm64 `[dev]`). The 2026-10-18
  finding below, `P 63 - -` refuted on (0 0 7), no longer holds at these defaults. A second
  screen that adds a finding or changes a ranking makes `examples/guides/indexing.py` fail its
  asserts or `test_examples.py`'s quoted-output check, so re-pin the guide in the same PR.

- **2026-12-04, from the funnel pass (Claude): PR #1286's keep, wait or drop
  goes to the maintainer only with numbers from today's main.** Settled by
  Claude under "measure before you ask", checked blind (agreed, a lean). Every
  number in the 2026-11-24 entry predates two changes to the screen: #1738
  merged on 2026-11-29, and the cell-free prefit moved from Le Bail to Pawley
  in `ec39928cd` (2026-12-02). The second screen builds the maintainer's
  ruling (c) of 2026-10-26. The four confident misses it was given for now
  return the true class or abstain (`tests/test_extinction_margin.py`).
  *Next:* rerun the 492-row and 51-row sweeps on today's main through
  `serial.py`, and count where the two screens split. Then bring keep, wait or
  drop under the tier-3 trigger (`docs/rulings.md`, 2026-11-22), since
  dropping or demoting the screen undoes ruling (c). Expect the brief to
  recommend drop if nothing splits. Alternatives weighed: bring now with the
  November numbers; settle drop or keep.

- **2026-11-05, from WP-2076: the default screen's own wrong answers.** Its four strict xfails of the
  confident-miss rows pass under WP-2076's candidate, so they would need their marks lifted if it lands.
  The held screen reads the same Le Bail path, so its agreement with a wrong class carries the same
  break. WP-2076 § Findings has the mechanism. Its repair waits on the maintainer.

- **2026-11-02, from WP-2062: this screen's fits move to Pawley, and WP-2062
  moves them.** The maintainer decided on 2026-11-01 that Pawley replaces
  Le Bail wherever rietx picks a structure-free fit, this screen included.
  Claude settled the timing the same day: the move happens inside WP-2062,
  after the Hamilton count below takes the intensities once. The route through
  #1170 is gone, since it merged. A session here keeps `mode="lebail"` in
  `_fit_class`, the cell-free prefit and the reference fit, and leaves the
  switch and its re-measure to WP-2062. That answers the question the next
  entry closes on.

- **2026-10-27, from WP-2011: the indexer's validation fit is Pawley, and this
  screen's fits are not.** `validate_by_lebail` runs `mode="pawley"`
  (`workflow.VALIDATION_MODE`) and records `LeBailValidation.mode`. The screen's
  reference fit reuses `validation_plan` with its own `mode="lebail"`
  (`extinction.py:983`), as do `_fit_class` (`:773`) and the cell-free prefit
  (`:825`), so nothing here changed. Two facts bear on moving them. One Le Bail
  pass of that plan left `w` on its floor on true corundum and zircon (WP-2011
  § Re-measured 2026-10-27). And a Pawley fit's `n_free_parameters` includes
  its intensity block, so `hamilton_justified`'s `n_lines + n_free_parameters`
  (`:1137-1141`) would count the intensities twice (read, not run). Whether the
  screen moves is WP-2062's decision 2.

- **2026-10-18, from WP-1986 (writing the indexing guide): the shipped
  fluorapatite pattern is a public case of this WP's failure.** `FAP.XRA`,
  Cu Kα lab, true group P 6₃/m. `pick_peaks` over 15-60°, then
  `index_pattern` with `SearchSpec(systems=("hexagonal", "trigonal"),
  max_volume=800)` (11 s) puts the true cell first at a 9.3807, c 6.8936 Å,
  c 0.12 % above the refined 6.8852. `determine_extinction_symbol(data,
  candidate, lab)` on that cell: P - - - first, `P 63 - -` refuted at ΔBIC
  +37.6. With `refine_cell=True` at the default range the cell refines to
  a 9.3252, c 6.8599 (−0.5 %) and `P 63 - -` sits at +122.8, not refuted.
  With `refine_cell=True, two_theta_limits=(15, 130)` the cell lands at
  9.37024 / 6.88524 and `P 63 - -` is best by ΔBIC −37.4 yet refuted on
  (0 0 7) at 103.04°. With `two_theta_limits=(15, 60)` and no refinement,
  `P 63 - -` ranks first at −2.1. Not re-run on PR #939's branch. The
  Guides tab's indexing page (WP-1986 item 18) waits on this.

- **Decided 2026-10-16 (maintainer, from the issue triage, #726): the
  local-baseline refutation check is welcome as a PR after #939 merges.** Its
  fixture is public (PbSO4, `tests/data/gsas2_pbso4.gpx`), never the
  unpublished pattern; the 10-kit table travels with it; the PR states what
  the check still catches once the prefit has seeded the background.

- **2026-10-16, from the issue triage (#726): two comments of 2026-10-15 are
  in no WP, and one carries an unanswered PR offer.** The 2026-10-13 comment
  (gate + prefit) is the 2026-10-14 entry's PR #939. The two after it are not
  recorded; figures are the reporter's, not re-run. (1) **Ba2FeSbSe5** (Pnma
  read as Pmcn, true class `P - c n`; lab Cu Kα; unpublished, so not a
  fixture): the screen abstained after the cell-free `profile_only` Le Bail
  prefit with `auto_background(seed=True)` (prefit Rwp 0.046). Every class
  with a testable absence was refuted, `P - c n` at ΔBIC −13.9 (5 of 7
  positions), its sub-classes at −91.8 and −84.1. The flagged positions
  (0,1,0)/(1,0,0) at 9.63-9.68°, (0,0,3) at 21.07° are empty in the raw
  counts; the background there is steep and high (5 600 and 3 450 counts) and
  the 3σ test reads its misfit. So the prefit does not cure WP-1542's pedestal
  mechanism where the background is steep. (2) **Proposed check, in their
  harness:** a refutation stands only if a flagged position carries a line
  against a local quadratic baseline (±6 FWHM, ±1.5 FWHM and picked peaks left
  out, upward clipping; Z ≥ 3 or a picked peak within ½ FWHM), the residual
  test staying the trigger; among survivors prefer the most testable absences
  over lowest ΔBIC. Scored on 10 benchmark kits with the true cell
  (Ba2FeSbSe5, PbSO4, Si x2, Al2O3 x3, Fe2O3, ZnO, CeO2, NiO): false
  refutations 20 against 7, inconsistent classes refuted 127 of 131 against
  123, pick consistent with the true group 10 of 10 (the screen: 4
  abstentions). Its 7 remaining false refutations are weak real lines at
  forbidden positions (Ba2FeSbSe5 40.50° and 49.80°, ZnO 52.69°, one on Al2O3
  BT1), unexplained. They offered a PR against the screen; nobody has
  answered. Tree: PR #939 (the gate and the default flip) is in review round 2
  and edits `determine_extinction_symbol`, so a second PR on the same function
  conflicts. Decision for the maintainer: take the check as a PR (suggest
  after #939 merges, with the 10-kit table and a public-data-only fixture,
  PbSO4 `tests/data/gsas2_pbso4.gpx`), or keep it in their harness.

- **2026-10-11, from the issue triage (#726, the reporter's comment of
  2026-10-11 09:56Z): a second public case, PbSO₄, where both documented
  remedies together give a wrong class.** Both histograms of
  `tests/data/gsas2_pbso4.gpx` (Hill 1992). The screen gets the cell
  `index_pattern` returned for the neutron pattern, (6.9644, 5.4038, 8.4956) Å,
  0.1-0.2 % long, so the true class reads `P c - n`. The reproducer is in the
  comment and reads the histograms through the private
  `io.projects.gsas2._read_tree`. **Reproduced at d80ca5f4 on the X-ray
  histogram** (`[dev]`, macOS arm64):

  | arm | `best_or_none()` | `P c - n` |
  |---|---|---|
  | `refine_cell=True` | `P c - n` | ΔBIC −295.5, 5 testable |
  | + `auto_background(seed=True)` | **`P c - -`** | refuted at (2,3,0) 57.579° |
  | `profile_only` Le Bail first, then screen with its instrument and cell | `P c - n` | ΔBIC −559.6, 7 testable |

  `P c - -` excludes `P n m a`. The reporter's reading: rows 2 and 3 screen
  cells that agree to 75 ppm, and what separates them is the shared profile
  fit (Rwp 0.170 against 0.087), so refining the cell inside the shared fit
  (option 4) is not enough on this pattern. Only a full Le Bail before the
  screen got the X-ray class with either background. The neutron arms were
  not re-run here. In the reporter's numbers they abstain at every arm
  except Le Bail first on 10-100°, which gives `P c - n` at ΔBIC −88. Their
  closing note bears on the default this WP chooses: the skill's recipe
  already runs a `profile_only` Le Bail, then discards it and screens the
  unrefined cell with the declared instrument. The neutron half's mechanism
  is WP-1542's, and its Inherited has it.

- **2026-10-09, from WP-1930 (PR #849).** `validation_plan` called
  without `two_theta_max` takes the 6° cap of `VALIDATION_SLACK_BOUNDS_DEG`,
  and on FAP its `profile` stage then never converges (max_iter at 100, 400 and
  2000 alike). `determine_extinction_symbol` always passes it, so only tests
  call it bare: `test_extinction_symbol.py`'s FAP 003-window test did, and now
  passes it; the corundum call near its line 738 still does, and passes.
  Making the argument required, or deriving it in the fit, was not measured.

- **2026-10-08, from WP-1546 (the 1.7.0 cut).** The "seen in passing"
  mismatch above is re-measured and bisected. The manual's numbers were the
  shipped protocol's until the WP-1112 merge (`e794a9e4`, #80, 2026-08-21):
  every commit before it gives shared-fit Rwp 0.1491 and ΔBIC −218, and every
  commit from it gives 0.2586 and −3434 over six testable positions. So 1.6.0
  already shipped the move. Over 5-150° the shared fit now reads 0.262, so its
  Rwp no longer separates the 20-90° arm from the wide one, where it was 0.149
  against 0.270. Whether WP-1112 corrected the shared fit or broke it is
  unexamined. The cut made `using/indexing.md` (about lines 1256-1268) and the
  skill's `references/diagnostics-indexing.md` quote what the code does, and
  dropped "fitted peaks a third too wide", which it could not re-measure. The
  bisect script is `m_bisect.py` in WP-1546's session scratchpad, which is not
  kept. Its method was the suite's `corundum_inputs` and
  `determine_extinction_symbol` over `T.CORUNDUM_RANGE` on each commit's `src`.
- **2026-10-13, from the issue triage (#931, in PR #932, from outside): a
  declared container halo is held at the caller's pre-fit, and the true class
  is refuted under it.** Checked against the tree at c3d0367: `_screen_plan`
  (`indexing/extinction.py:625`) frees only `instrument.background.*`, and the
  shared fit's `validation_plan` frees no `extra_components`, so a declared
  `HumpComponent` is never refit. The reporter's synthetic pyrochlore
  reproduces on all 21 runs. With the halo declared on (200), the hump comes
  back at 51-53 counts and 1.33-1.35° against a true 90 counts and 1.0°, and
  `F d - -` is refuted at (2,0,0) on 3 of 3 seeds, with no screen-level
  caution beyond `EXTINCTION_GROUPS_NOT_SEPARABLE`. PR #932 frees each
  background-aggregate component per class, with its FWHM floored at
  `HUMP_MIN_WIDTH_MULT` × the instrument FWHM inside the screen only. Applied
  in-process on the same tree, it returns `F d - -` on 3 of 3 seeds, and both
  positive controls still refute. The width floor is load-bearing at lab
  resolution: without it the freed hump absorbs a real 0.1° line and accepts
  `F d - -`. The PR's claim and the issue agree. Its CI was green and it
  carried a merge conflict on 2026-10-13. The undeclared-halo half (a changed
  null model for the absence test) stays open under the PR and sits inside
  this WP's Non-goal on loosening the absence test (WP-1077).

- 2026-10-26 issue triage: #1172 (from @mustachefeeling, found while building PR #1170):
  with the default `refine_cell=True`, corundum started at ×0.995 returns `R - - -`
  confidently, the gate silent (`reference_rwp_net` 0.194). Checked against the tree at
  c0e32ab29 (`[dev]`, macOS arm64): reproduced to the issue's digits. ×0.994 and ×0.995
  return `R - - -`; ×0.99, ×0.993, ×0.996-×1.00 return `R - c -`, every refined cell within
  0.01 % of the certified one. The refuting position is (3,0,3) at 72.004°, 1 of 6
  testable. Σ(obs − calc) over its window against the propagated σ reads 2.79-3.06 at every
  start and 2.90 at the certified one, against `k_sigma` 3.0. So this is not a cell-margin
  failure: one forbidden position holds a real excess sitting on the threshold, and the
  third decimal of the refined c decides which side. The certified-cell pin
  (`test_corundum_returns_the_class_its_certificate_names`) is 0.10 σ from failing. What
  the excess at 72.0° is (impurity, a Kβ or tube line) was not checked. Any fix touches the
  absence test, which this WP's Non-goals fence (loosening it, WP-1077), so it needs the
  maintainer's call first: a refutation resting only on positions within a margin of the
  threshold could mark the class "marginal" and abstain between the two, or the per-class
  bar could account for the number of testable positions (six windows at 3 σ each). Task 1's
  scan should report the decisive position's ratio beside each class, never the class alone.
  Probe scripts: the 2026-10-26 triage scratchpad, not kept.

- 2026-10-31, from the issue triage (issue #726): point 2 measured (reporter,
  2026-10-30, main at e016f187d). The fixture is the corundum acceptance case
  (SRM 676a). By default `index_pattern` lists the hP description of R -3 c's
  metric at ranks 9-10 of 12, with `supercell_refuted` among its caveats.
  Under `shift_template="cos_theta"` it ranks 2-3 of 12, directly under the
  truth. Nothing says the screen on it cannot reach R -3 c. Its own caveats
  keep it `low`, so `best_or_none()` never returns it. A caller walking the
  list can still screen it and get a P class whose members exclude the
  specimen's group. The reporter offers option (a): a caveat on the P
  candidate when an R candidate with the same metric is listed
  (`centring_twin_listed`), which `extinction.compatible_groups` would honour.
  They would build it after PR #1170 merges. Checked against the tree at
  d87c8cc91: no `centring_twin` name exists under `src/`. This WP's Acceptance
  line already has (a)'s shape, while its point-2 task names the choice as the
  maintainer's. Also unanswered: the 2026-10-19 local-baseline check (branch
  `idx/726-local-baseline`, held). Its pre-registered cost rule failed on the
  prefit arm: false refutations fell from 17 to 8, while inconsistent classes
  refuted fell from 126 to 112. The reporter asked five questions, the first
  being whether to open it or drop it.

## Non-goals

- Loosening the absence test or `_model_is_quiet` (WP-1077).
- The Bayesian posterior (v2 fence).
- How `index_pattern` ranks centring twins (WP-1449's supercell ordering).

## Tasks

- [x] A failing row: the corundum fixture at ×1.0008 refutes `R - c -` today.
      Add the margin both ways at finer steps, and the same scan on FAP
      (`P 63 - -`) and the synthetic monoclinic, so the contract quotes a
      margin per pattern, not one number. *Rows pinned by PR #1178; margins
      re-measured and written 2026-12-28 (entry of that day).*
- [x] Maintainer decision on point 1, recorded here: document only; refine
      the cell in the shared fit; a caution (code name settled at review);
      or a combination. *Decided 2026-10-06 on PR #747: document the
      contract and add `refine_cell=True` as an option, default unchanged;
      the caution is not decided.*
- [x] Land it. If the shared fit changes, the FAP, NAC and corundum rows of
      `tests/test_extinction_symbol.py` must keep their classes.
- [x] High counts: the class fits end in a closing stage, so a neighbour's
      tail past the 2 % cut no longer refutes the true class.
- [x] The answers on that default at 1.4 to 4 times the time, on a strong line in
      a window a tail fills, and on 3σ over many positions. Answered by Mike's
      session on 2026-12-25; the handover log of 2026-12-26 has them.
- [ ] A refutation limit that allows for how many positions are asked. Mike's
      session builds it.
- [x] Mike's decision on the default's wrong class on corundum, found 2026-12-28.
      Handed the cell 0.675-0.725 % or 1.5 % too short, the default returned
      `R - - -` from `best_or_none()`. *Advised by the review made for Mike (PR #2674) and built, with
      Mike's own yes still owed:
      the cell-free fit starts again from four more cells when its reference fit
      reads past 0.55, and the screen names no class when the best still does.*
- [ ] Mike's date on two audit rows. `REFERENCE_NET_RWP_MAX` at 0.55 carries the
      old value's date until then, and CI's `tests/audit_delta.py` step fails.
      `PREFIT_RESTART_SCALES` is in `AWAITING_APPROVAL`.
- [ ] Mike's decision on point 2 (indexing calls are his since the
      2026-12-15 ruling in `docs/rulings.md`; re-routed by the 2026-12-20
      issue triage): a new caveat or screen diagnostic for a centring twin in
      the list (not a wider `bravais_ambiguous`), screening both, or refusing
      to name a centring. Then land it.
- [ ] Mike's decision on the class with no absences, named where a halo or a foreign line refuted the true
      one (#2717, § Inherited).
- [x] Manual Part 1, § The extinction symbol: the contract, and the corundum
      numbers re-measured.
- [x] Skill: `references/diagnostics-indexing.md`'s recipe screens the
      Le Bail-refined cell (or states the contract), inside
      `tests/skill_caps.py`'s budget; a diagnostic code adds its row. *It states
      the contract: the screen's default refines the cell first.*
- [x] Tests, with obs/calc/diff PNGs to `tests/output/`. *PR #1178.*
- [x] The default's confident misses (PR #1178's four strict xfails). *Out of date
      2026-12-25, not built: WP-2076 cured all four.* *Ruled
      2026-10-26: (c).* Screen again at the prefit's cell, held, from the
      declared instrument, and report a finding when the two return different
      decisive classes; a held screen with no decisive class is recorded, not
      flagged, or PbSO₄'s eleven rows raise false alarms. On a disagreement
      the answer carries both rankings and picks neither. Measure (b) (carry
      the cell and background, refit widths and zero) on the same scan, and
      build it too only if it fixes rows (c) can only flag. Corundum ×0.985
      and the monoclinic ×0.9975 stay strict xfails: the prefit's cell is off.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_extinction_symbol.py -n auto --dist loadgroup
.venv/bin/python -m pytest tests/test_manual_api.py tests/test_skill.py -n auto --dist loadgroup
.venv/bin/python -m pytest tests/test_acceptance_indexing.py -n auto --dist loadgroup
.venv/bin/python -m ruff check src tests examples
```

The corundum fixture at ×1.0008 either returns `R - c -` or reports a finding
that names the cell. The certified-cell, FAP and NAC rows keep their classes.
A hexagonal P candidate for corundum's metric says that the R twin's groups
are out of its reach.

## References

- Madsen, I. C. et al. (2001). *J. Appl. Cryst.* 34, 409 — the IUCr CPD QPA
  round robin, `tests/data/qarr/`.
- Markvardsen, A. J., David, W. I. F., Johnston, J. C. & Shankland, K. (2001).
  *Acta Cryst.* A57, 47-54 — cited in `extinction.py`. Not read in this
  triage.
- Issue #726; WP-1025 (the screen), WP-1077 (the neighbour-tail gate),
  WP-1449 (ranking on the screen).

## Handover log

- **2027-01-02** (ghostshift runner, branch `wp1910-screen-restarts`, PR #2730) — Mike's side corrected its counts on the 22
  held-out patterns, and the texts here follow. No code changed.
  - *The correction.* The review had also counted as another class the answers that name the right class from a kept cell 0.5 %
    or more off. By class alone, from 1.75 to 3 % off the restart gives 45/0/53 (right / wrong / none) against 22/2/74. From 0.3
    to 0.75 % off one fit gave 65/0/19. In 11 of the 270 right answers the kept cell is 1.3 to 4.8 % off, and only
    `relative_cell_change` shows it. The counts on the 38 patterns stand, and so do this branch's own.
  - *The window of 0.55* is in its audit row: 0.526 to 0.585, one pattern on each edge. Starts further off than ±1 % were not tried.
  - *Gates* (Windows, `[dev]`, main at `6bb2e6cab4` merged). Fast suite: 30 212 passed, 668 skipped, 31 xfailed. `lint` is red at the audit step until 0.55
    has a date.
  - *Next:* unchanged, Mike's two dates.

- **2026-12-30** (ghostshift runner, branch `wp1910-screen-restarts`) — The extinction screen no longer trusts one
  fit of the cell. When that fit is poor it tries four more start cells and keeps the best, and it names no
  class when the best is still poor. From cells 0.3 to 0.75 % off, eight of the repository's patterns now give the
  right class every time, where seven of 48 starts were lost and one gave a wrong class. A poor first fit costs four more.
  - *The rule* is Mike's review on PR #2674, built as written there.
  - *Kind of ambiguity* (DESIGN-RULES rules 1 and 4). Which start to keep is the first kind: each start fits the same
    model to the same data, so the lowest Rwp is the best minimum found, and no competent refiner would keep a worse one.
    Whether a poor reference can be read at all stays as ruled: past the bound the ranking is kept and no class is named.
  - *What an unattended caller sees change.* More classes from cells 0.3 to 2 % off. No class where the reference fit
    reads 0.55 to 0.7071 at its best start. A longer wait where the first fit is poor. Two new fields. Where the first
    fit reads 0.55 or less, nothing: 126 of 182 screens here started once, and each gave main's class, net Rwp, cell and Rwp exactly.
  - *Measured* (Windows, `[dev]`, main at `4240f87aa2` against this branch, 13 patterns × 14 factors, a, b and c scaled
    together). Right class / wrong class / none, on the 8 patterns that get a class at the exact cell:

    | | to 0.25 % off | 0.3 to 0.75 % | 1 to 1.5 % | 2 % |
    |---|---|---|---|---|
    | main | 16/0/0 | 40/1/7 | 16/3/13 | 4/0/12 |
    | this branch | 16/0/0 | 48/0/0 | 29/0/3 | 10/0/6 |

    Mike's counts, 65 of 84 before and 84 of 84 after on 22 held-out patterns, are the review's. That set is not named
    there, so it was not rerun. The other five patterns get no class at the exact cell; their exact-cell class leads
    30 of 30 times from 0.3 to 0.75 % off, against 28.
  - *One axis off alone*, by 0.5 or 0.75 % (corundum, xpert alumina, brucite and the synthetic): 32/2/2 on main,
    35/0/1 on this branch.
  - *A held cell* meets the lower bound too. Corundum held 0.5 % long or more now names no class, where main named the
    right one to 0.85 %. `test_extinction_margin`'s held row at ×1.008 moved to ×1.004, and a new row pins ×1.008.
  - *Time.* 56 of the 182 screens started again. Each took 15 s more at the median and 108 s at most, with six running at once.
    All 56 together took 3.1 times main's time.
  - *The range where the true class leads*, in steps of 0.25 %: the synthetic −1.25 to +1.25 %, FAP −1.5 to +1.5 %,
    corundum −1.5 to +2.25 %. Synthetic Si comes back from −2.5 to +2 %.
  - *Settled by Claude, checked blind* (`decision-check`, which agreed on all four; Mike may change any). Item 5 is two
    fields and a clause of `EXTINCTION_SCREEN_UNRELIABLE`, with no new code, under the ruling of 2026-10-23 that a number is
    a record field. `relative_cell_change` is given whenever the cell was refined, since a false minimum that fits well
    never starts again. A fit that raised counts as one that cannot be read. The names are `n_prefit_starts` and
    `relative_cell_change`.
  - *Not in the ruling:* a start whose own later fits raise gives way to the start with the next lowest Rwp.
  - *Conflicts with PR #2667*, which is open: it adds a line to `determine_extinction_symbol` right after the ones this
    branch moved into `_settle_cell`, and a field after `perfect_fit_rwp_net`.
  - *Review.* `/code-review high --fix` found that the skill's recipe fitted the named class from the indexed cell. From corundum
    at ×0.985 that ends at Rwp 0.75, against 0.14 from the screened cell. The recipe and the manual now start from
    `screen.cell`. Declined: the GUI's Adopt still takes the candidate's own cell. Those come from `index_pattern`, at most
    0.18 % off, and changing the button is a GUI call.
  - *Generality* (`generality-review`, in short; it read the rows as first written). Every row **weak**, with the case
    for the change the stronger side on each. On the starts: a restart can end in a wrong class, every case tested moved
    all axes together, the cost and the override were not stated, and whether a multi-start is a search heuristic is
    Mike's to settle. On the bound: the unmodelled phase's limit fell from a half to three tenths, and the 22 patterns
    helped to choose 0.55 over 0.6. On the warning: its patterns were not named. On its suggestion: "about 2 %" was
    synthetic Si's reach alone. *Answer:* each row now states these, one-axis cases were run, the suggestion says 1 to 2 % by the
    pattern, and the starts' row waits for Mike.
  - *Gates* (Windows, `[dev]`, before the fix below). Fast suite: 28 881 passed, 658 skipped, 30 xfailed, 1 failed. The failure was the
    two new fields without an entry in the class's Attributes section, now written. `test_acceptance_indexing.py`: 45 passed.
    The slow extinction rows: 7 passed. The fixed tree's fast suite runs on GitHub. The full suite was not run.
  - *What the added tests cost*, one run beside `-n auto`: the restart rows of `test_extinction_margin` 57 s for four cases, so the two
    monoclinic ones are now `slow`; the Si row of `test_extinction_gate` 8.6 s; the other six 1.8 s together.
  - *Next:* Mike's two dates, the first of which lets CI pass. Then his two older items above.

- **2026-12-28** (ghostshift runner, branch `wp1910-margin-per-pattern`, PR #2674) — The manual now says how wrong
  a cell may be before the extinction screen loses the true class. It gives the answer per pattern, in ppm and
  as the peak shift that means. The scan also found that the default can still name a wrong class with nothing to
  warn the user, on corundum at two cell errors near 1 %. That is Mike's to decide.
  - *Measured* (Windows x86-64, `[dev]`, compiled tier, steps of 50 to 250 ppm, a, b and c scaled together; 34 edge and
    centre points re-run after merging `25be9094e`, none moved). Range over which the true class ranks first, unrefuted, in ppm:

    | pattern | cell held | default | FWHM at the top of the range |
    |---|---|---|---|
    | synthetic P 2₁/c | −550 to +1700 | −2800 to +2600 | 0.065° at 70° |
    | FAP | −6250 to +3000 | −5750 to +7000 | 0.11° at 90° |
    | corundum | −5100 to +8500 | −5000 to +14250 | 0.22° at 90° |

    FAP's `best_or_none()` is `None` throughout, the right cell included, on its one testable line.
  - *Past the edges.* The synthetic held at −600 to −2800 and at +1750 to +2600 returns a wrong class. So do corundum
    held at −9750 to −10500 and FAP held at −10000.
  - *The finding on the default.* Corundum handed at −6750, −7000, −7250 and −15000 ppm returns `R - - -`, whose members
    exclude `R -3 c`. The status is `converged`, and the only codes are `EXTINCTION_GROUPS_NOT_SEPARABLE` and
    `LAUE_CLASS_NOT_SEPARABLE`, both `info`. What a reader could notice is `profile_rwp` 0.60-0.62, where a right cell reads
    0.134, and `screen.cell` 1.8 % or 5.7 % short in a. The neighbours at −6500, −7500 and −14750 abstain or are right.
    So WP-2076 cured the four misses that were pinned and not the class of them. Options, none tried: leave it
    documented; move the gate's bound; report how far the cell-free fit moved the cell; start that fit again
    from another cell when its fit is poor. PR #2667's `ExtinctionScreen.unmatched_observed` may show it, not measured.
  - *Every pinned row holds.* Four rows were added inside the new edges, none for the wrong class.
  - *Corrected.* The manual and the docstring said that corundum held at ×1.0012 returns `R - - -`. That stopped being
    true with WP-2076. The gate's text said that a cell out of reach lands on an abstention; it now says usually.
  - *The skill.* The recipe screens the indexed cell and says that the screen refines it first. Handing over the
    recipe's own refined cell was the alternative. It repeats what the default does.
  - *Review.* `/code-review high --fix` found the gate's sentence and that corundum's zero is the SRM 676a cell, which the
    specimen is not. Both are fixed.
  - *Not run:* the fast suite, the full suite and `test_acceptance_indexing.py`. The change is a docstring, prose and
    four test parameters.
  - *Next:* Mike's answer on the default, then his two older items above. The scan is `tests/test_extinction_margin._screen`
    over a list of factors.

- **2026-12-26** (ghostshift runner, branch `mike-repairs-1226`) — The two questions of the entry below were
  answered by Mike's session on 2026-12-25, on [PR #2649](https://github.com/yue-here/rietx/pull/2649).
  - *The closing stage stays the default.* The absence test reads the tails, so the 2 % cut is an error in the
    answer. On 35 measured patterns with a known space group, no answer changed at the default settings. With the
    cell held within 0.25 %, the true class was refuted in 64 of 107 runs, where it was 74. These are that session's runs.
  - *A line in a filled window becomes a number.* `ExtinctionCandidate.filled_residual_sigma` is the class's
    largest residual, in σ, over the windows its own fit fills. It is signed, enters no score and refutes nothing, and
    the screen does not abstain on it. On synthetic PbSO₄ at 10⁵ counts, the leading class `P c - a` reads 590 and the
    true class 3.0. A line over 3σ also stands against the true class in 9 of the 35 patterns.
  - *Not built here.* Mike's session builds the refutation limit that allows for how many positions are asked.
    It also names two ideas for an issue of their own, measured against each other: the residual over the
    reference fit's GoF, and #726's local baseline.
  - *Open:* the field's name, which is in Mike's area.

- **2026-12-25, second entry.** The class fits end in a closing stage, so high counts no longer refute the
  true class. The fix is Claude's proposal and is not merged. Mike decides it, since it changes a default.
  - *The defect.* On synthetic PbSO₄ at its true cell and instrument, 10⁵ counts at the strongest channel gave a
    wrong class in 5 of 15 runs. The class fits stopped each peak where 2 % of its area was left. A
    neighbour's tail past the cut was missing from the model, so `_model_is_quiet` passed the window and
    the tail refuted the true class.
  - *The change.* `_screen_plan` now has `closing_window_tol=CLOSING_WINDOW_TOL` (0.1 % of the area). It
    reverses a WP-2002 choice of Claude's, which left the stage out because a screen returns no refined
    value.
  - *The map.* Ten structures, two wavelengths, 10⁴ to 10⁶ counts, data drawn with uncut tails. Over the
    207 rows run both ways, right / None / wrong went from 79 / 103 / 25 to 86 / 116 / 5, and the true class was
    refuted in 65 rows before and 5 after. No right answer was lost. What stays wrong is a chance 3σ
    hit at 10⁴ counts, or an axial tail the declared instrument lacks.
  - *Built and taken out.* A window a neighbour's tail fills is never read, so a class forbidding a line seen
    at 598σ is not refuted. Reading it against twice the tail gave 2 more right answers. It also refuted the true class of
    corundum at ×0.995 and ×0.9975 and of the synthetic P 2₁/c at ×1.0004 to ×1.0012 with the cell held,
    where the screen had been right. This WP's non-goal on the absence test stands.
  - *The cost.* A screen takes 1.4 to 4 times as long. The lab PbSO₄ pattern went from 119 s to 470 s on a busy
    Windows desktop.
  - *Re-pinned.* The lab PbSO₄ rows, the guide's ΔBIC column and the manual's corundum numbers. The corundum
    class keeps its place at ΔBIC −30.7 on four testable lines, where it had −45.8 on six.
  - *Checked.* The `decision-check` agent first picked both changes, then the closing stage alone once it had the
    held-cell rows. The `generality-review` agent kept `CLOSING_WINDOW_TOL` at tier 1.
  - *Next:* Mike's answer on the default and its cost, then on the two gaps above: a filled window, and 3σ asked
    of up to 60 positions at once.

- **2026-12-25** — The last code task here is out of date, and nothing was built for it. It asked for a
  second screen at a held cell, because the default screen named a wrong class with confidence on
  four rows of the margin scan. WP-2076 (closed 2026-11-29) cured the cause. Its compared fits are
  Pawley, and a class is scored on its testable forbidden lines only. All four rows now return the
  true class or abstain, and they run as plain rows
  (`tests/test_extinction_margin.py::test_the_default_never_returns_a_wrong_class_confidently`). No
  `xfail` is left in that file. This entry read the tests and did not re-run the scan.
  - *Next:* point 2, the centring twin, waits on Mike. The task was ruled for on 2026-10-26, so he may
    also reopen it. The contract's margin per pattern and the skill recipe are prose. The skill's
    `EXTINCTION_FORBIDDEN_INTENSITY` row already says that a held cell can refute the true class and that the
    default refines it first.
- **2026-10-05** — created, from the 2026-10-05 issue triage (issue #726).
  Checked against the tree at 32ef5a6: on the suite's corundum fixture the
  certified class survives to ×1.0004 and is refuted from ×1.0006, and a P
  candidate reaches 45 groups with no R among them. No open WP owns it:
  WP-1510 (🔄, merged, every task landed) is the chemist's priors, WP-1511
  compares supplied cells by Le Bail and never screens a class, and WP-1447
  and WP-1542 are a ghost threshold and a Le Bail background. WP-1025, 1077,
  1449 and 1451, which built, gated and ranked the screen or share its word,
  are ✅. *Next:* task 1.
- **2026-10-07** — PR #747 (#726, point 1) merged from the reporter's fork
  as `2a1cb5a`. It was gated on `main` at `57aa2c1` plus #811, #788, #755
  and #770, the stack merging ahead of it, plus #747 (`3afc93e`; Linux,
  4 cores, `[dev,jax]`):
  - ruff is clean;
  - the fast suite gave 8796 passed, 118 skipped and 1 xfailed;
  - the slow tier, run in two halves, gave 287 passed, 9 skipped and
    1 failed. `test_pair_diagnostic_class.py::test_every_pair_on_a_solution_names_a_class_whose_rows_carry_it`
    fails identically on bare `57aa2c1`.

  After the merge, `main` is content-identical to `main` + #747 as tested.
  That tree differs from the gated one only by #814's WP-1911 entry, and
  `test_docs_consistency` and `test_skill` pass on it.
  - **What landed.**
    - `determine_extinction_symbol(..., refine_cell=True)` inserts a `cell`
      stage after the shift and before the widths of the shared absence-free
      fit. It then screens every class, the reference included, at that
      refined cell, so the classes still differ only in their reflection
      sets. `ExtinctionScreen.cell` is the refined cell.
    - The default `False` screens exactly as before.
    - `docs/manual/using/indexing.md` states the contract: the screen holds
      the candidate's cell.
    - The skill's `EXTINCTION_FORBIDDEN_INTENSITY` row says a held cell off
      by about 10⁻³ refutes the true class, and names the remedy.
    - `tests/test_extinction_refine_cell.py` pins both arms on the corundum
      fixture at ×1.0012:
      - held: the class is refuted;
      - refined: `R - c -` with `R 3 c:H` and `R -3 c:H`, at a cell nearer
        the certificate.
  - **What it deliberately does not do.**
    - The default is unchanged, so this WP's acceptance (×1.0008 returns
      `R - c -` or names the cell) still fails unless the caller opts in.
      "Land it" stays open on that decision.
    - The `CELL_OFFSET_REFUTES_CLASS` caution and point 2 (the centring
      twin) are not in it.
    - Task 1's per-pattern margins (FAP, the synthetic monoclinic) were not
      measured.
    - The manual's corundum numbers in that section were not re-measured.
  - **Gotchas, from review.**
    - The docstring first said ×1.0008, the reporter's figure from another
      instrument. It now says ×1.0012, the factor the test measures. This
      WP's table has the flip from ×1.0006 on the suite's fixture.
    - `api.md` sat 21 bytes under its cap, so the function's summary line
      was shortened to fit the new keyword.
    - The new test builds the corundum inputs outside
      `test_extinction_symbol.py`'s `extinction-symbol` xdist group, about
      5 s. Give it the group if a second test joins.
  - *Next:* the maintainer decision on the default (opting in moves the
    FAP, NAC and corundum rows only for callers who opt in), then task 1's
    margins and point 2.
- **2026-10-14** — from the PR review (PR #939): the default is decided.
  @yue-here takes the flip: the screen refines the cell by default, through
  #939's cell-free `profile_only` Le Bail prefit, with a gate on the reference
  fit (Toby 2006's background-subtracted R_wp, the net taken against the
  picker's envelope). The condition is this WP's acceptance case pinned before
  merge, corundum at ×1.0008 returning `R - c -`, with the margin either side.
  The PR tests ×1.0012, and `profile_only`'s cell stage has no window slack
  where the in-plan stage it removes had `validation_plan`'s. Round 1 at
  `38ca3b8c` also asks for four fixes: a late cancel erases the gate's
  `"unreliable"`, the prefit takes no cancel token, `auto_background` is
  called without the caller's kind, and an empty screen drops
  `EXTINCTION_SCREEN_UNRELIABLE`. Point 2 and the caution stay undecided.
  *Next:* #939's round 2.
- **2026-10-25** — PR #939 (by @mustachefeeling) merged at round 5 as
  `fe4cbcc3`, carrying #941's and #993's synced heads. `determine_extinction_symbol`
  refines the cell by default, in a cell-free `profile_only` Le Bail that runs
  without the closing stage, as the screen's other fits do. It abstains with
  `EXTINCTION_SCREEN_UNRELIABLE` when the reference fit's background-subtracted
  Rwp passes `REFERENCE_NET_RWP_MAX` (1/√2, tier 3, ruled 2026-10-21). The
  pinned classes held (synthetic P 2₁/c, FAP, NAC, certified corundum), with
  their ΔBIC moved. The PbSO₄ X-ray histogram at a 0.1-0.2 % cell went from
  an abstention to `P c - n`. The manual's `reference/extinction.md` states the
  contract with the corundum numbers. The review's sync commit `9f8e8f21`
  moved the notes to `docs/releases/1.11.0.md`, put the thresholds note under
  C3's 1.12, and added schema 0.60's history line for `ExtinctionScreen.prefit_rwp`
  and `.reference_rwp_net`. Gate: as WP-1956's 2026-10-25 entry. Open: the
  margin scan (task 1), point 2, the skill recipe, and the PNGs. Round 4's
  follow-ups stand: print √(N/(N+S)) beside `reference_rwp_net`, and show the
  gate firing on a real family. *Next:* task 1's margin scan, then point 2.
- **2026-10-26** — PR #1178 (task 1's scan and the PNGs, by @mustachefeeling)
  merged as `7b5181bb`. `tests/test_extinction_margin.py` pins the margin per
  pattern at both edges, held and default: corundum ×0.998-1.0004 held,
  ×0.9975-1.015 default; FAP ×0.9996-1.001 held, ×1.000-1.005 default;
  synthetic P 2₁/c ×0.9998-1.0002 held, ×0.9995-1.001 default. The scans
  were identical on macOS arm64 and Linux x86_64. Four **strict xfails** pin
  the default returning a wrong class confidently: corundum ×0.995
  (`R - - -`), FAP ×1.0075 (`P - - -`), and the monoclinic ×0.999 and
  ×1.002 (`P 1 - 1`). A control row holds the prefit's own cell, screens again
  from the declared instrument, and gets the true class at each. So what
  refutes the class is what the prefit carries besides the cell (its widths,
  zero and seeded background). Carrying the cell alone costs PbSO₄'s X-ray
  `P c - n`. Each row draws the true class's own screen fit, through a spy
  on `_fit_class`, whole and zoomed on the first refuting position. The
  corundum ×0.995 zoom shows the prefit's profile overshooting the 70.4° line.
  The contract's prose waits for #1170 and #1140, which edit the same two
  files. The PR asks which way the default goes: (a) accept the misses,
  (b) carry the cell and background but refit widths and zero, or (c) report
  a finding when the default and the held-at-the-prefit's-cell answers
  disagree. That question went to the maintainer the same day. Gated in a
  stack with #1179 (counts in WP-1968's entry of today). *Next:* the
  maintainer's answer on the default, then the contract's prose after #1170
  and #1140, point 2, and the skill recipe.
- **2026-10-26 (later)** — The maintainer answered #1178's question: (c),
  with (b) measured beside it. The indexing rulebook's governing rule is
  never one confident answer, with confidence from methods that fail
  differently agreeing, so (a) would leave a standing breach and (c) is the
  rulebook's own device. (b) changes a default and stays one screen. Posted
  on #1178; the task above carries the detail. *Next:* that task, then the
  contract's prose after #1170 and #1140, point 2, and the skill recipe.

- **2026-11-01** (`/pr-review`) — #939's follow-ups merged from outside as PR #1170 (`3defa3b6`). The extinction gate's texts now give both causes of a failed gate, weak data or misfit, and say that the pair cannot tell them apart. The gate is asserted firing on real families: SRM 676a at ×1.02 and FAP at ×0.99. A PbSO4 silent miss at ×0.99 is pinned as a strict xfail. The tier-3 approval of `REFERENCE_NET_RWP_MAX` (2026-10-21) was kept standing, since the value is unchanged and the PR adds evidence. The first task's note "the contract's prose waits for #1170 and #1140" is now unblocked on both: #1140 merged as WP-2033's PR on 2026-10-31. No task is ticked by this PR. Follow-up, not blocking: the 1.11.0 release note's headline still reads "whether weak data or misfit failed the gate", which the new texts no longer say. What ran: the PR was replayed in a stack of nine with the other round's merges onto `main` `276fe91d` and run at `635d25e3` (Mac arm64, Python 3.12, `[dev,jax]`). Full suite 14 161 passed, 235 skipped, 50 xfailed, 0 failed. The manual `-W` build was green.
