# WP-2416 — An emission line with its own f′ and f″ has its own structure factor

Milestone: unscheduled · Status: ✅ 2026-12-23 — a line whose f′ or f″ differs has its own |F|² (PR #2535)
Track: What fires, and what stays silent
Depends on: 2006 soft (PR #2524 edits the refusal and the audit row this removes)

## Goal

A source with a declared Kβ line fits every element whose f′ and f″ are tabulated at its lines,
with the scattering each line has. A Cu Kα fit that ran before keeps its bits.

## Context

**Source.** A measurement by a ghostshift runner on WP-2006's audit (2026-12-22), handed to this
session by the shift lead. No open WP owns emission-line scattering: WP-2006 owned the number
only, and WP-0507 (closed) the doublets.

**The defect.** rietx shared one |F|² across a source's emission lines.
`crystallography/dispersion.resolve` refused the source when an element's f′ or f″ differed
between line 0 and another line by more than 1 % of Z. Declaring Cu Kβ tripped it for 67 of the
96 elements from Li to Cf, the transition metals among them. Le Bail and Pawley, which use no
|F|², were refused too.

**Measured before the build** (simulated Cu patterns with Kβ at 14 % of the doublet, fitted with
one shared |F|²). The scale is off by up to 3.5 % (CuO, 14 esd) and a metal Biso by up to
5.6 esd (NiO). Cells stay within 1 esd. A structure factor per line recovers the truth.

**Practice.** GSAS-II takes one f′, f″ pair per histogram, at one wavelength, and FullProf's `nam`
line states one pair per species (checked (source) and (manual), WP-2006 and
`io/projects/fullprof.py`). TOPAS takes one pair per atom at the pattern's wavelength (recall).
None refuses. BGMN reads one table per tube file. RIETAN-FP, MAUD and EasyDiffraction were not
checked.

### The calls

Each was put to a blind `decision-check` agent before the build. It sent none to the maintainer.

- **A line gets its own |F|² past 0.5 % of Z, and the refusal goes.** *Settled by Claude
  2026-12-23 under Rule 5, arithmetic accuracy, checked blind.* Below the cut-off the shared
  |F|² costs at most 0.4 % of a scale, so at most 0.1 wt % of a phase fraction, and 0.04 Å² of
  a Biso. Passed over: 1 %, which keeps every Kα fit's bits and doubles the bias; 0.25 %; share
  and warn. A structure factor on every line always is the exact answer. It adds 9 % to the
  Jacobian of an ordinary Cu doublet (48.1 to 52.5 ms on cpd-2, 34 columns).
- **Kα1 and Kα2 keep sharing below 0.5 % of Z.** *Settled by Claude 2026-12-23 under Rule 5,
  Intent and Arithmetic accuracy.* Sharing moves a simulated weight fraction by at most
  0.075 wt %, about 1/80 of the spread between laboratories. No measured pattern held moves by
  more than 0.026 esd in a quantity that has a reference. The alternative is an |F|² for every
  line, which moves the default fit of every Kα doublet. An independent checker leaned to that
  alternative before the weight-fraction shift was measured. The generality judge found that the
  cut-off costs more, in esd, than the 0.1 esd the closing stage is held to. At 10⁴ counts in
  the strongest peak the scale of Gd₂O₃ moves by 0.9 esd on Cu Kα, CoO and NiO by 0.6, CeO₂ by
  0.1, and ZrO₂ on Mo Kα by 1.4. The bias does not shrink as counts grow. Exact is one constant
  (`LINE_SHARE_TOL = 0`) and costs the 9 %. At 0.5 % no Cu fit that ran before moves.
  Measured (2026-12-23):
  - *Cu doublet mixtures*, simulated with exact lines and fitted both ways, 20–110° 2θ. Sharing
    moves a weight fraction by at most 0.06 wt % (NiO or Co₃O₄ beside corundum) and 0.075 wt %
    (Gd₂O₃ beside CeO₂). That is up to 0.31 esd at 10⁴ counts in the strongest
    peak and up to 0.80 esd at 10⁵. The control, fluorite beside corundum, moves by 0.0014 wt %. The largest Biso shift is
    0.023 Å², under 0.5 esd. The round robin's participants spread by about 6 wt % on a major phase.
  - *The acceptance fits* move by at most 0.026 esd, and their time by 1 to 7 %.
  - *Side effects of 0*: the FullProf writer would refuse every Cu doublet unless its own cut-off
    stays at 0.5 %, and the scale–Biso hold (next item) would stop firing for every Kα doublet.
- **No new hold for a Biso that only split lines separate from the scale.** *Settled by Claude
  2026-12-23, and a blind check agreed.* A release at 3 esd would be an automatic action on a tuned
  threshold, which the ruling of 2026-11-16 (`docs/rulings.md` § Triggers) turns down.
  `FLAT_DIRECTION` warned in 20 of 20 trials. rietx holds a phase's
  Biso where the range cannot tell it from the scale, by a rounding-level test (6.3e-8). Two sites
  on two reflections used to read 1e-12. With a split line they read 2e-4 to 5e-3, so Biso
  refines. That holds for Cu Kβ and for all eight Kα doublets of § What the brief had wrong. Every
  such fit tried returned the truth within 3 esd and fired `FLAT_DIRECTION`. On 24.5–33° a
  corundum, zincite and fluorite mixture reports fractions at ±60 to ±1100 wt %, where the scan with
  no Kβ declared reports ±0.2 to ±0.4 for a Biso held at the value handed in.
  A near-ridge above the cut is left free
  by design (WP-1534: "the honest esd elsewhere"), and fluorite on 25–50° reads worse with one
  line, its scale at 0.02 of its esd. Probing with line 0's factors on every line freezes a Biso the
  split lines do measure: NiO at 10⁶ counts gives its scale to 4 %. The repair passed over keeps
  both sides, by releasing Biso where the split lines put the scale past 3 of its esds. With exact lines on the Kα doublet it returns that mixture's ±0.2 to ±0.4 wt %, where
  the fit without it reports ±700 to ±16 500.
- **Le Bail, Pawley and *hkl* phases look up no f′ at all.** Their intensities are not computed
  from atoms.
- **An override stays one pair for every line.** A pair per line would change a stored format.
  Ni held at one pair across Cu Kα and Kβ is wrong in |f|² by 36 %, so the manual says it.
- **The pairs used are recorded** on `Radiation.dispersion`, per phase, line and species. No
  printed table or report shows them.
- **X-ray harmonics stay refused.** The reason given was the shared |F|², which is gone, so the
  message now names the plain `EmissionLine` that works. Lifting the refusal waits for a case.
- **The structure search still scores with line 0's f′** (`solve/moves.py`). It ranks candidates,
  and the Rietveld fit after it uses each line's own.

### What the brief had wrong

It said no Kα doublet splits at 0.5 %. That holds for the Cu doublet. Eight doublets of other
anodes that fitted before now split: V, Cs and La at Cr Kα; Pr and Pm at Fe Kα; Y and U at Mo Kα;
U at Ag Kα. Those fits move towards the exact answer, by at most 0.8 % of a scale and 0.03 Å² of
a Biso. Four doublets that were refused now fit: Eu at Co, Ho at Cu, and Rn and Np at Mo; Eu at
Cu, At at Mo, and Ru and Pu at Ag stay refused, because a line sits inside an edge step of the
table.

It also asked whether the near-edge warning covers a second line. No such warning exists on any
path: `dispersion.near_edge` has no caller, and PR #2524 removed its constant. Cu Kβ lies 74 eV
below the Cu K edge. The Theory page says so, and no warning was built.

## Non-goals

A pair per line in `Dispersion.overrides`; a near-edge warning; X-ray harmonic orders; a
per-line f′ in the structure search.

## Tasks

- [x] The rule: `resolve_lines`, and one |F|² per split line through the forward model, its
      derivatives, the solve cost and the reflection table
- [x] The record on `Radiation`, and a FullProf write that says what it cannot state
- [x] Tests: the cut-off's bound, the one-line oracle, central differences, jax and torch, a fit
      of a simulated truth, and Kα fits held to the bit
- [x] The audit row, the Theory equation, the manual, the schema and release notes

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_line_dispersion.py tests/test_dispersion.py
.venv/bin/python -m pytest tests/test_cross_backend.py -k line_dispersion   # with [jax,torch]
```

Residual and Jacobian bytes of every bundled standard on Cu Kα, and of the single-line ones, equal
`main`'s.

## References

Cromer & Liberman (1970, 1981); Kissel & Pratt (1990). Line wavelengths: NIST SRD 128.

## Handover log

- **2026-12-23, third session** — both open questions are settled, and the work is on current
  `main`. Kα1 and Kα2 keep sharing a structure factor where they scatter alike, since the shift is
  far below what a phase fraction is used for. A Biso that only a split line separates from the
  scale stays free, and the fit warns. A ghostshift runner.

  *Done.* The side branch `wp2416-split-line-guard` is in. `main` is merged at `95fc17323`.
  PR #2524's refusal text, its `LINE_DISPERSION_TOL` row and the two tests of that refusal are
  gone, because their subject is. `NEAR_EDGE_EV` went with PR #2524. The out-of-band message keeps
  PR #1596's wording in the `.pcr` writer. The settlements are in § The calls, and WP-2006's task
  on `LINE_DISPERSION_TOL` is closed.

  *Measured.* A local merge of this branch, PR #2553 and PR #2554 on `95fc17323` gave 20403 passed, 625 skipped and 31 xfailed on the fast suite (win32, Python 3.12, `[dev]`).
  The slow rows of the dispersion, round-robin, held-phase and tolerance files gave 50 passed. The
  line-dispersion rows of the backend matrix pass on jax and torch. `tests.reader_output` exits 0.

  *Generality*, the judge's reading of 2026-12-23, condensed. `StageResult.scale_b_held`
  **holds**: both gaps are closed. It notes that the row omits what a free Biso costs (fractions at
  ±60 to ±1100 wt %), which § The calls states. `LINE_SHARE_TOL` **holds**. No committed test
  reproduces the 0.075 wt %, and those mixtures are Cu Kα alone. It sends the row to the maintainer,
  since the constant also sets the `.pcr` refusal and a warning. The deleted
  `LINE_DISPERSION_TOL` **holds**, and so does `Source:harmonics`. Its three wording corrections are
  made: the 0.2 wt % case in the comment and on the Theory page, and the harmonics row's ground.

  Next: a measured Cu pattern with its Kβ line in, of a weighed mixture holding Ni, Co or Fe, would
  validate this. The slow suite has not been dispatched on this branch; the shift lead starts it.

- **2026-12-23, second session** — a Biso that a short range cannot measure is no longer held when
  the source has a split line, and the release note now says so. A ghostshift runner, on the side
  branch `wp2416-split-line-guard`.

  *Done.* Tests that pin what such a fit reports (five sources) and that a split line measures
  Biso at high counts. The `.pcr` refusal names `diagnostics=[]` beside `strict=False`, without
  which the advice raised a second error; both fixes are tested on the eight doublets. `main`
  wrote those eight with line 1's pair and no message. The two open calls and their numbers are in
  § The calls.

  *Siblings.* No other hold reads |F|² for an exact degeneracy. The moment holds are neutron-only.
  The width-twin, absent-line and extinction freezes are structural. Absorption is never refined.

  *Generality*: the judge read the `StageResult.scale_b_held` row, whose evidence now carries the
  split case, as `weak`: tier 1 and leaving Biso free hold, but no test asserted the separations
  and the row did not name `LINE_SHARE_TOL`. Both are added.

  Next: Yue rules on both open calls. The hold's repair is a patch outside the repo, named in the
  runner's report.

- **2026-12-23** — a source with a declared Kβ line can be fitted. rietx used to refuse it for
  two elements in three, because it drew every line of the source with one structure factor. The
  Kβ line now scatters with its own f′ and f″, as a real one does. Every Cu Kα fit that ran before
  gives the same bits. PR #2535 (a ghostshift runner).

  *Done.* `dispersion.resolve_lines` decides which lines share, `CompiledPhase.line_sites` holds
  the pairs, and `CompiledModel._line_f2` is what a reader of |F|² takes. The compiled kernels and
  the phase sum needed no change: they consume each line's intensities. The calls settled, the
  open one and the brief's two wrong premises are in § Context.

  *Measured*, Windows, Python 3.12, `[dev,jax,torch]`. The fast suite on
  `767469781` gave 20135 passed, 152 skipped, 31 xfailed and 4 failed in 18:03. The four were
  documentation checks (two on a bibliography entry, one on a hand-written source line, one on the
  index of an edit in progress). They are fixed, and the manual, help, matrix and docs files pass
  on the tree after (1577 passed, 1 skipped). Residual and
  Jacobian bytes are equal to `main`'s in 33 cases: eight bundled standards and seven round-robin
  patterns, dispersion on, Rietveld, and Le Bail and Pawley for nine of them. With a split line,
  every intensity column meets central differences to 2e-5, and jax and torch agree with it. A
  simulated NiO pattern with Kβ at 0.2 of Kα1 gives back its scale to 0.02 % and the nickel Biso
  as 0.351 against 0.350 Å². With one shared |F|² the nickel Biso reads 0.287. With counting noise
  the plot shows Kβ peaks left over by 6σ when shared, and nothing left over otherwise. The slow
  sweep `test_what_sharing_costs_over_every_anode_and_host` passes. The acceptance suites were not
  run, since the bits they rest on are equal. `tests.reader_output` exits 0. The 17 added fast tests cost 2.4 s in that run, the slowest 0.7 s
  a case.

  *Review* (`/code-review high`): five findings, four fixed. A CIF export after a Le Bail or
  Pawley fit of an element at an edge raised. The record lost a phase when two phases had one
  name. The solve's free-intensity nuisance phase had line ratios that moved with its first atom.
  The FullProf refusal advised a step the same writer refuses. Declined: a TOPAS export warning.
  That file has never stated any f′, and what TOPAS gives a Kβ line is not checked, so the manual
  says that.

  *Gotchas.* PR #2524 edits the refusal and the audit row this deletes, so whichever merges second
  resolves `dispersion.py` and `_audit.py` by hand. `NEAR_EDGE_EV` and the Theory page's false
  sentence on it are that PR's. The slow suite was not dispatched on this branch; the shift lead
  starts it.

  *Generality*, the judge's last reading, unedited. Its first two were `weak`, and the sweep over
  compounds and the outside source for the Biso bar came from them:

  > **holds**, with one sentence to correct. The case for sharing one |F|² (squared structure
  > factor) between near-identical lines is the stronger. I read the tests and did not run them.
  >
  > | Question | Author's answer | What I found | Verdict |
  > |---|---|---|---|
  > | 3. Case against | "at most 1.4 esd ... looser than the 0.1 esd ... and a bias" | Stated openly. The Biso bar rose from 0.012 to 0.015 to 0.04 Å² as worse cases appeared, but now has an outside source. The occupancy bar (0.003) has none. | acceptable |
  > | 4. Case for | 0.39 %, 0.029 Å² | Small beside what a user reads. Exact costs 9 % of a Jacobian. | strong |
  > | 5. Tier, test | "all 69 pairs ... in six host structures" | Meets my last condition: six anodes, compounds, occupancy free. Kβ is tested for single elements only. Kα2 and Kβ sharing together is named as not covered. | holds |
  > | 7. Record | `Radiation.dispersion` | Pairs used are recorded. | holds |
  >
  > **Correct before merge:** the row calls Hill's sigma_ext (0.081-0.132 Å²) the "spread between"
  > participants, and the Theory page says their Biso "scatter" by that. It is the esd of their
  > weighted mean. `tests/validation_matrix.py` gives the spread as sigma_ext·√n, about 0.32 Å² at
  > least. So 0.04 Å² is about an eighth of the spread, and the bar is stricter than claimed.
  >
  > **Who approves:** the maintainer. The constant also sets a write refusal and a warning, and
  > whether Kα1 and Kα2 should share at all is his open question.
  >
  > **What would change the verdict:** a compound past these bars, or his ruling that 0.1 esd
  > applies here.

  The sentence is corrected. It judged the deleted `LINE_DISPERSION_TOL` row `holds`.

  Next: (1) Yue rules whether Kα1 and Kα2 stop sharing (§ The calls). A yes is
  `LINE_SHARE_TOL = 0`, new pins for the Cu acceptance numbers, and a release note. (2) A measured
  Cu pattern with its Kβ line in, of a weighed mixture holding Ni, Co or Fe, would validate this.
