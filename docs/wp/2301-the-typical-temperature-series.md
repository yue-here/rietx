# WP-2301 — The typical temperature series: one route, a preset, and a Switching page

Milestone: series · Status: ✅ 2026-12-05 — preset, route, Switching page and tests landed (PR #2036); the held-value statistic moved to WP-2336 (the maintainer, 2026-12-05)
Depends on: 2300 (the declaration a preset bundles)

## Goal

The skill, the guide and the manual give one route for the typical temperature series: an
instrument calibrated once and held, with each phase's widths left free. A named preset
bundles that route's declarations, and a page in the manual's Switching tab takes a user
from another program's sequential mode to a first series.

## Context

**The rulings.** [`../milestones/series.md`](../milestones/series.md) is the authority.

- § Ruled after the open (2026-11-16, "keep today's default"): a series call with no plan
  keeps refining the zero shift, five profile terms, the background, the scale and the cell
  on every pattern. "The typical temperature series, with a calibrated instrument held, is a
  named preset and a skill recipe that a caller opts into."
- Rule 4 (accepted 2026-11-16): rietx makes no series strategy choices. "A named preset may
  bundle rule 1's declarations for a common experiment, and it does nothing else."
- § The order: "The default is ruled, so a preset for the typical temperature series can be
  written. The documentation for a user arriving from another program's sequential mode is
  written with rule 1."
- § Acceptance, "The documentation agrees with itself": the skill, the guide and the manual
  give one route for the typical temperature series; each skill trap names a source outside
  rietx's own runs; a page in the manual's Switching tab takes a user from another program's
  sequential mode to a first series.
- § Scope: the maintainer's typical experiment is a specimen in a fixed position under fixed
  instrument conditions, with changes from the environment or the sample. The most common
  case is a temperature series on a laboratory or synchrotron instrument.

**Where the documentation disagrees** (read 2026-11-22 on `f590981ab`). The skill's
`references/series.md` opens with `plan="lab_sample_refine"` and says to hold the instrument
after calibrating it once. The guide `examples/guides/series.py` runs
`plan="mccusker_default"`, and the manual's `guides/series.md` includes it. No Switching page
is about series. `switching/gsas2.md` § A sequential refinement is a chain maps GSAS-II's
sequential controls to `refine_sequential`, and `switching/topas.md` mentions a series of
files sharing a `prm`.

**What the route must keep free** (WP-2081 § Context, the real ramp). On the CuCr₂O₄ ramp of
17 APS 11-BM patterns, routes that held every width put the b/c transition near 60 K, near
230 K or nowhere, against about 130 K in the paper. Holding the instrument and freeing the
sample widths (`lab_sample_refine`) closed between 111 and 123 K, as the default did. The
ramp is development data, so it can fail a route and cannot prove one. The milestone record
settled that no skill line states the width trap, since no outside source tests it
(2026-11-21). So the preset frees the sample widths, and the evidence for that stays in
WP-2081.

**Ruled: the preset is named `series_sample_refine`** (the maintainer, 2026-12-05, item 2 of
the shift brief of that day, answered verbatim "1. c 2. go 3. go 4. no. 5. go."; item 2,
"go", accepted the name `series_sample_refine`). The name was his to give because it is on
the main user surface and the field has no standard term for it. What it bundles depends on WP-2300's
declaration (rule 4), and where it lives (a `PLAN_PRESETS` entry beside the nine, or a
series-level bundle of declarations) follows from WP-2300's vocabulary ruling. Today's
`lab_sample_refine` is the nearest preset. Its `PLAN_INFO` title says lab, and on a capillary
it frees no setup path because displacement is locked there (WP-2081 § The crux).

**Settled by Claude under DESIGN Rule 5 (convention) and the series call as built: the preset
is a `PLAN_PRESETS` entry** (2026-12-05). `plan="series_sample_refine"`, with its `PLAN_INFO`
row, beside `lab_sample_refine`. Three grounds. (1) Every named preset a user picks by name in
rietx is a `plan=` string resolved by `PLAN_PRESETS`. The nine reach `capabilities()`, the
`plans:` help arm, the manual's generated plan page and the GUI's plan picker from that one
registry, and no named bundle of declarations exists to copy. (2) In the series call
`Declaration.per_pattern` changes nothing (`declaration.py`): what each pattern refines is the
plan's. A declaration bundle alone could not free the specimen widths, so the route would need
a second name for its plan. (3) A path no stage frees keeps the caller's value on every pattern
and rung: the warm rung collapses the plan's own globs, the cold rung starts from the caller's
models, and series rule 6 lets no retry change what is free. The preset therefore holds the
instrument as rule 4 asks without a hold. The name the maintainer gave follows
`lab_sample_refine`'s pattern. *Alternative:* a bundle of declarations
(`Declaration(held=[instrument setup paths])`) passed beside `plan="lab_sample_refine"`. It
needs a new public name for the bundle. `lab_sample_refine` also frees Biso and the surface
roughness, and a hold over the setup paths would block its displacement stage with
`HOLD_BLOCKED_PLAN` on every flat-plate pattern.

**Practice** (`docs/practice.md` § Sequential refinement, "Parameters the setup fixes" and
"How a person works a series"). Every program surveyed keeps a fixed parameter fixed across a
series, and "refine on the first pattern, then freeze" is a manual step in each (inferred).
No program ships a named preset for a temperature series (not checked beyond the survey).

**Tier.** A preset is a caller's opt-in that bundles declarations, so it adds no default.
Its row is `caller` while no default path selects it.

**Related.** WP-2300 (the declaration, hard dependency); WP-2081 (the measurements);
WP-2015 (the declared geometry picks the single-fit plan); WP-1317 (the series view, in
gui-overhaul).

## Non-goals

- Changing the series default (ruled to stay, 2026-11-16).
- Choosing which patterns calibrate: rule 4 leaves it to the caller, and the skill says how.
- A width-trap skill line (settled 2026-11-21, milestone record).

## Tasks

- [x] The maintainer's name for the preset, recorded here with his words.
- [x] The preset, bundling WP-2300's declarations: the instrument's setup paths fixed, the
      scale, cell, background and sample widths per pattern. Its `help.py` entry and audit row.
- [x] One route: the guide `examples/guides/series.py` and the manual's `guides/series.md`
      move to it, and the skill's `references/series.md` names the preset.
- [x] The Switching page: from GSAS-II's, TOPAS's and FullProf's sequential modes to a first
      series, written with WP-2300's vocabulary; `switching/index.md` links it; the gsas2
      page's sequential section points to it rather than repeating it.
- [x] Tests (the preset's route on the synthetic LaB₆ ramp; the CuCr₂O₄ ramp's closure
      between 111 and 135 K, the milestone's real-ramp row) + obs/calc/diff PNGs to
      `tests/output/`.
- [x] Skill: the routing row for the typical temperature series names the preset. *Settled
      (2026-12-05) under the placement rule (`CONTRIBUTING.md` § The agent skill, WP-1338):
      the §9b row already routes the shape to `references/series.md`, whose opening call
      names the preset. The body had 3 B of its budget left (`tests/skill_caps.py`), so no
      body line names it.*

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_sequential.py tests/test_examples.py tests/test_manual_api.py
.venv/bin/python -m sphinx -W -q -b html docs/docs docs/docs/_build/html
```

## References

- [`../milestones/series.md`](../milestones/series.md) § Scope, § The rules (4), § Ruled after
  the open, § Acceptance.
- `docs/wp/2081-batch/measure_real_ramp.py` (`--report` reprints the saved numbers).
- Suchomel, M. R. et al. (2012), the CuCr₂O₄ ramp's reference (`tests/data/README.md`).

## Handover log

### 2026-12-05 (2nd session) — closed: the held-value statistic has its own WP

The last open call is placed, so the WP closes on PR #2036. The maintainer answered the
question of a per-pattern score statistic for each held parameter (issue #1556 § 5) on
2026-12-05 with "own WP on held parameter". WP-2336 now carries it: how many esds each
pattern's data would push a held value if it were freed, from one extra Jacobian column, with
no threshold. It is a new result field, and its name is the maintainer's to give when it is
built. Until then the guide's sentence on conditional esds is what a user reads.

*Done.* The ruling recorded here with his words. WP-2336 filed with the brief from the entry
below in its Context, citing #1556. The `### Inherited` entry from WP-2300's close (#1556 § 5)
is consumed: its facts moved to WP-2336's Context, so the section is deleted. `Priority:`
deleted. The series record's WP table gains WP-2336's row. The narrative moved to the
v1.14 record (§ How v1.14 is getting here), and the preset's release note is staged as
`docs/releases/unreleased/2036.new.md`, which the first session had not written.

*Settled by Claude* (fold-first rule, `docs/wp/TEMPLATE.md`). A new WP, not a fold: no open WP
owns the statistic (WP-2300, WP-1050 and WP-1325, which hold the declaration and the score
machinery, are closed), and the ruling says "own WP". WP-2336 is rated P3: a report beside an
esd the docs already call conditional, with refining the parameter as the workaround.
Alternative: P2, as a feature the series milestone was opened for.

*Next:* none here. WP-2336 is the successor.

- **2026-12-05** — the preset, the route, the Switching page and the tests landed (a
  ghostshift runner, PR #2036). A user with a calibrated instrument now runs a temperature
  series with `plan="series_sample_refine"`. Every pattern keeps the calibration's zero
  shift and profile, and refines its own scale, background, cell, specimen widths and (on a
  flat plate) specimen displacement. On the real CuCr₂O₄ ramp this route closes the b/c split
  between 111.4 and 122.7 K, where the paper puts the transition near 130 K and where the
  default route closes it too. The guide, the manual, the skill and a new Switching page all
  give this one route. One call stays open for the maintainer: whether a held parameter gets a
  per-pattern score statistic (below), so the WP stays 🔄.

  *Done.* `RefinementPlan.series_sample_refine` in `PLAN_PRESETS` and `PLAN_INFO` (modes
  rietveld, lebail, pawley; all three converge on the synthetic ramp). Its `help.py` entry is
  the `plans:` arm's projection of `PLAN_INFO` (`tests/data/gui/help_keys.json` regenerated);
  `capabilities()` and the generated plan page read the registry. `declare=` given a plan
  preset's name raises in both calls, naming `plan=` (`schemas/declaration.py`
  `_not_a_declaration`, the likeliest misuse under Rule 4). Guide `examples/guides/series.py`
  calibrates on a synthetic LaB₆ standard (`_lab6_ramp.standard`) with `lab_calibrate`, then
  runs the preset; `guides/series.md` re-quoted, with sections on the conditional esds and on
  leaving `plan=` out when the setup moved. `switching/series.md` new; the GSAS-II control table
  moved there from `gsas2.md`. `concepts/plans.md` row. Skill `references/series.md` opens
  with the preset. `_audit.py`: the `SequentialRefinement.fit:plan` row's evidence names the
  opt-in preset (no row of its own: a preset is an ordering the table cannot see).

  *Measured* (macOS arm64, worktree `.venv`, `[dev]`). CuCr₂O₄ ramp,
  `docs/wp/2301-batch/measure_preset_ramp.py` → `preset_ramp.json`: closes between 111.4 and
  122.7 K, 44 s for 17 frames; at 6.8 K the split is 0.00559 Å against the paper's 0.00746 Å
  (the default read 0.00554). A four-frame chain from 98.9 K agrees with the 17-frame chain
  within 6e-7 Å (series rule 3), so `tests/test_series_preset_ramp.py` (slow, 31 s) runs
  those four. Synthetic LaB₆ guide: esds 1.6-1.7e-6 Å against 4.1-4.4e-6 Å under the
  default; every lattice parameter within 2 esd of its truth. Fast selection on this tree: 16852 passed, 480 skipped, 31 xfailed in 11 min 9 s, no failure; this branch adds three fast cases (1.5 s together) and one slow test, and no main baseline was run beside it to difference against.

  *Settled by Claude* (most important first). (1) The home is a `PLAN_PRESETS` entry, not a
  bundle of declarations (§ Context, under DESIGN Rule 5 convention and the series call as
  built). (2) The preset frees the specimen displacement, after the generality judge found a
  flat-plate series would otherwise hold the standard's mount (grounds: `lab_sample_refine`'s
  "a property of the mount, not the instrument", and a heating stage moves the specimen's
  height). Alternative: hold it, as the WP's first wording ("the instrument's setup paths
  fixed") read. On a capillary the glob matches nothing, so the ramp's numbers did not move.
  (3) No Biso and no roughness stage (grounds: the series default frees no structural
  parameter, so the preset differs from it only in which widths are the instrument's).
  Alternative: `lab_sample_refine`'s Biso stage. (4) The routing row of the skill body is
  unchanged (task note above). (5) No closing stage (WP-2222's convention).

  *Generality* (the `generality-review` judge; verdicts and "what would change" lines
  unedited, its tables left out for length). `SequentialRefinement.fit:plan` row: **holds**.
  "Evidence that would change the verdict: a second family on which the preset and the default
  close the transition at different frames, or a default path (a GUI route, or the
  declared-geometry plan pick from WP-2015) that resolves to `series_sample_refine`." The
  preset: **weak**. "Evidence that would change the verdict: a flat-plate laboratory series run
  through the documented route against a certified or independently measured cell, showing the
  standard's displacement does no harm. Failing that, `PLAN_INFO` and the guide could restrict
  the preset to geometries with no specimen displacement. Either would need a stated reason
  for leaving Biso out. One reason is available: the series default also omits Biso."
  *Author:* answered in the code: the displacement is now freed per pattern, and the
  docstring states the Biso reason the judge names. The single family (capillary, synchrotron)
  stands; a flat-plate ramp with an independent measurement is the evidence still missing.
  The judge also corrected the alternative's description (an instrument hold would not block
  Biso); fixed above. `declare=` refusal: **holds**.

  *Review* (`/code-review high --fix`): four nits, all fixed. `PLAN_INFO` named one axial
  ratio and no line weights; the guide called the background held; the batch script pointed
  at a test file that does not exist; the joint misuse test passed one instrument where the
  call takes a list. Not reported by it: `JointRefinement(...)` refuses in its constructor
  while `plan=` belongs to `.fit()`.

  *Open for the maintainer: a per-pattern score statistic for each held parameter (issue
  #1556 § 5).* Under this preset each pattern's esds are conditional on the held calibration.
  The reporter's synthetic ramp put cell esds about 2.4× too small with zero and profile held.
  A score statistic is how many esds the pattern's data would push a held parameter if it
  were freed, computed at the answer from one extra Jacobian column, with no refit and no
  threshold (series rule 5). It is a new result field, so its name is the maintainer's. Lean:
  build it in its own WP and name it then. A field nobody computes stays `None`.

  *Next:* the maintainer's answer on the score statistic. Built → close this WP and file the
  field's WP; declined → close this WP with the docs' conditional-esd sentence as the record.
- **2026-11-22** — created (a ghostshift runner, in WP-2081's session). The maintainer ruled
  on 2026-11-16 that the typical temperature series is a named preset and a skill recipe, and
  the milestone's acceptance asks one documented route and a Switching page. No open WP owned
  them: WP-2081 was the discussion and WP-2300 owns the declaration a preset bundles. The
  preset, the route and the page share one dependency (WP-2300's vocabulary) and one reader,
  so they are one WP. Facts above checked on `f590981ab`.

  *Next:* the preset's name, put to the maintainer with WP-2300's vocabulary question.
