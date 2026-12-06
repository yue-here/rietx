# WP-2335 — A vary flag set before a fit says what the plan did with it

Milestone: unscheduled · Status: 🔄 2026-12-06 — held: the maintainer reopened the design; see 2335-design/
Depends on: —
Priority: P2 2026-12-05 — was P3: measured, the trap moves NAC's cell 9 esd with nothing fired

## Goal

Measure which calls still read a vary flag a caller set before a fit, then decide how the
single fit answers `Refinement.set_vary(path, False)` followed by `fit()`, which today
refines the path again without a word.

## Context

From the API review of 2026-11-23 (WP-2302's batch, `2302-batch/plans.md`), carried by
WP-2300 and moved here at its close. On the NAC example (`f9adf0e57`),
`Refinement.set_vary("instrument.zero_shift", False)` and then `fit()` refines zero shift
again, with no warning and no diagnostic, because a plan starts every fit from nothing free
(WP-1208). DESIGN Rule 4 says a literal the call cannot honour raises before any work, and
Rule 5 that a convention letting the likeliest mistake pass in silence is found wrong.

Three fixes were weighed in WP-2302 and none taken: a diagnostic when a plan re-frees a
path the caller fixed (withdrawn: it needs state outside the models, and no `set_vary` node
is recorded before the first fit); making `set_vary(..., False)` a hold (changes the verb
for every user, a trigger for the maintainer); splitting the verb into two named verbs
(renames the top-level surface, also his). WP-2300 built the series' and the joint fit's
answer, `declare=rx.Declaration(held=[...])`, which is a hold, so a fit over several
patterns no longer needs `vary=False` at all. The single fit's verb is still the trap.

## Tasks

- [x] Measure: list the calls that read a vary flag a caller set before a fit (a plan's
      `turn_on`, `refit`, `fit(plan=None)`, `run_stage`), and on which a flag survives.
      `2335-measure/measure.py`, output `measure.txt`; numbers in the 2026-12-05 entry.
- [x] Bring the decision to the maintainer with the measurement, under his trigger "changes
      what a default does for every user", unless the measurement shows a fix that changes
      no default. Brought 2026-12-05: no fix changes no default (entry below).
- [x] Build the fix the maintainer picks, with a test that makes the misuse call on NAC.
      Option D (§ Rulings); `tests/test_params_surface.py`'s WP-2335 block.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_params_surface.py
```

## Rulings

- **2026-12-05, Yue**, on the four options of the 2026-12-05 entry, verbatim: "2335: This
  is important. Consider also what agents would expect when running this. You're absolutely
  right that if something is fixed by a user, a human or a machine, they wouldn't expect it
  to be later freed." Read as D — settled by Claude on his words; alternative C (refuse
  before work). A parameter the caller fixes, a person through the GUI's untick or a script,
  or an agent, stays fixed through any plan, as a cleared refine flag does in GSAS-II, a
  codeword in FullProf and a `!` in TOPAS; a plan frees only what nobody fixed.
- **Q1, 2026-12-06.** Ruled 2026-12-06 by Yue: a hold is shown as a padlock, following the
  meaning the mark has in Figma, Photoshop and Excel (a lock the user sets and can release),
  since scientists may not know a rietx-specific mark. Settled by Claude under that ruling: a
  held value stays editable by hand (`set_values` accepts it), and the tooltip says so.
  Alternative not taken: refuse hand edits while held, as those programs do.
- **Q3, 2026-12-06, Yue**, verbatim: "Clearly, we should hold them on load. Otherwise, why
  would we even do a calibration? check how other codes do it as well." Loading an
  instrument calibration holds its terms. Not built: how the hold is carried waits on the
  design question below. The survey of other codes is in `2335-design/`.
- **Q2, 2026-12-06, Yue** (on whether `hold`/`unhold` should stay beside `set_vary`),
  verbatim: "I don't like the direction this whole thing is going in. It feels like we're
  adding a lot of nuance into this function which will confuse agentic callers. If we take a
  step back and look at the architecture, is there a way to make this more clear-cut?" Then:
  "I don't want to land it in this session. I think it'll require a bit more interactive
  planning." So this PR does not merge before that planning session. The map, the survey and
  the options are in `2335-design/refine-flag-design.md`.

## Handover log

- **2026-12-06 (design reopened)** — Yue reopened the design (§ Rulings, Q2). Two agents
  mapped every reason a parameter does not move and surveyed TOPAS, GSAS-II, FullProf, MAUD,
  HighScore Plus and BGMN. The write-up is `2335-design/refine-flag-design.md`: eleven
  states, the root cause (one two-valued flag with four writers), options (0) merge as is,
  (A) a three-valued user setting on the session, (D) a three-valued `Parameter.vary` on the
  model, and eight questions for the planning session. Claude leans D, not a clear call. A
  draft section for `docs/practice.md` is `2335-design/practice-draft.md`, not yet applied.
  Found, not fixed: on `main`, a model's `vary=True` counts in `run_stage` only if no verb
  declared a free set first (`refine.py:3648-3653`). This branch's GUI commits carry over to
  either design.

- **2026-12-06 (Q1 built)** — Yue's Q1 ruling (§ Rulings) built by a ghostshift runner on
  this branch, commit `2b25973f5` (GUI source, tests and rebuilt dist) and this entry's
  commit. Glyphs and inks are unchanged: the hold's padlock in accent ink, a lock's in
  muted ink.
  - **Tooltip.** `gui/src/lib/table.ts` gains `HOLD_TITLE`, `heldTitle` and
    `holdButtonTitle`, read by both Parameters pages (`panels/`, `next/`) and the model
    editor. The hold's button says "Held: no fit will change this value. You can still
    edit it. Click to release."; a pending release says "Release pending: after Apply, a fit
    may change this value. Click to keep it held."; the model editor's hold mark, which is
    no button, drops the last sentence. `held_because` follows the hold sentence only for a
    floating-origin hold, since the generic one names API verbs. A lock says "Locked:
    <held_because>. It cannot be released.", the model editor's symmetry cause included. A
    tie, mode or degeneracy mark shows `held_because` as it is. An atom's position padlock
    says the same with "<label>'s position" for "this value". The claim "you can still edit
    it" was checked: `Refinement._refuse_value_edits` refuses unknown, locked and tied paths
    and never a held one, the Parameters panel's `editable` leaves a held row typable, and
    the model editor fixes a field only when `held_because` says "structurally".
  - **Header.** A server-held row had `refinable` false, so `paramtree.ts`'s `group` left
    it out of `members` and the Cell header read `c` alone: a full tick over a held `a`.
    `isMember` now counts a user hold; `groupState`, moved from the two panels into
    `paramtree.ts`, is the one computation for every group header and the atom table's
    Position, Occ and Biso headers, and counts a held member as off. Siblings fixed in the
    same class: the three atom-column headers had the same exclusion. A header press
    frees every member the user can reach, or fixes them when each is already free, and
    draws the box from the state it produced (`pressHeader`).
  - **Settled by Claude** (Rule: tri-state checkbox convention, a parent shows whether its
    children are checked). (1) A held member counts as off, so a held `a` with `c` free
    draws the dash and with `c` fixed draws an empty box. Alternative: the dash whenever any
    member is held, which would claim some member refines when none does. (2) The header
    press: with a member held the native "mixed goes on" press could never untick the rest,
    and Svelte left the browser's own tick standing over a held row; the rule reduces to
    the native press when nothing is held. Alternative: keep the native press.
  - **Measured.** vitest 77 files, 1177 → 1181 passed (+4: two `App.test.ts`, one
    `table.test.ts`, one `paramtree.test.ts`); svelte-check 0 errors; macOS arm64, worktree
    venv. `tests/test_gui_dist.py`, `test_gui_server.py`, `test_gui_manual.py`: 234 passed;
    the two browser test files skip (no playwright in the venv).
  - **Screenshots** (real clicks in headless chromium on the `fap` example, `--scratch`,
    light and dark): `~/.cache/ghostshift/rietx/wp-2335/q1-shots-after/`. A `title`
    tooltip is drawn by the OS and never reaches a page screenshot, so the harness draws
    the element's own `title` text in a box beside it, labelled as such.
  - **Next.** Merge after CI; Q2-Q4 still wait on the maintainer.

- **2026-12-05 (built)** — option D built (a ghostshift runner, same branch, PR
  #2041). A parameter a caller fixes with `Refinement.set_vary(path, False)`, by script,
  agent or the GUI's untick, now stays fixed through every later plan, and the fit says
  which stage asked to free it. On the NAC example the zero shift stays at 0 and cell a
  lands at 10.251394(20) Å, the held value, where before it drifted 9 esd with nothing
  said. A model's own `vary=False` (defaults, file readers, instrument profiles) still
  holds nothing, so the next plan may free it. `fit(plan=None)` is refused at the call.
  Four questions wait on the maintainer (below); none blocks the merge.
  - **Done.** `set_vary(..., False)`, literal or pattern, records the hold `hold()`
    declares: one register (`_user_holds`), restored by a checkout through
    `RefinementState.holds`; the `set_vary` node carries `held`/`unheld`, no schema
    change. `set_vary(path, True)` on a literal lifts the caller's hold, whichever verb
    made it; a pattern skips held rows, as before and as a plan's glob does, and warns
    when that leaves it freeing nothing (interim, Q4). A tied or locked row keeps its
    hold; a floating-origin hold is still refused by name. `_set_vary(declare=False)` is
    the old flag-only call, for the package's own pins (`report/layer2.py` rivals,
    `strategy/fraction_profile.py`, `strategy/parameter_interval.py`) and the GUI's
    instrument-edit sync of *built* paths (`_register_arms`' `fix`; the measurement
    entry below calls that line "an untick", which it is not: the untick is
    `PATCH /api/params`' vary arm, through the public verb). Such a node writes its paths
    in `unheld`, so `api_call()` renders `set_vary(...); unhold(...)`, and the GUI's
    Console echo (`gui/src/lib/model.ts` `registerEcho`, dist rebuilt) adds the same
    `unhold`, so a replayed script holds nothing the call did not. The `.rxt` text
    document lets `@` free a caller-held row (`textdoc._freeable`); a glob line skips
    held rows. `strategy.staged.resolve_plan` raises `TypeError` for anything not a
    preset name, `RefinementPlan` or `PlanSpec`, so `fit`, `SequentialRefinement`,
    `JointRefinement`, the project and the GUI all refuse `plan=None` before any work.
    `topas_ties.apply_ties` still calls the public verb, so a TOPAS file's `!` names now
    hold. Text updated: `held_because`, `HOLD_BLOCKED_PLAN`'s suggestion and help entry,
    `StageResult.blocked_by_hold`'s help, three `_audit` rows' evidence, the hold guide,
    the fit concept page, the parameter-table, history and foreign-files reference pages,
    the skill (SKILL.md, api.md through `make_api_index.py`, surprises §8.25) and its two
    copies, `load_instrument_profile`'s docstring (it promised a "frozen" instrument the
    default plan unfreezes), CLAUDE.md § A hold, `docs/rulings.md`, a release note.
  - **What an agent sees.** `set_vary`'s first line: "Free, or fix, every parameter
    matching `path_globs`."; its first paragraph says a fix holds for every later fit and
    that the literal `set_vary(path, True)` frees and lifts. After the fit,
    `HOLD_BLOCKED_PLAN` (info) names the path and the stage; its suggestion: "A hold
    comes from set_vary(..., False), hold() or a declaration; call unhold() on them first
    if you meant the plan to refine them." `parameters()` reads `held=True`,
    `held_because` "held by this refinement: fixed with set_vary(..., False) or hold(),
    …". A pattern free that a hold blocks entirely warns "set_vary freed nothing: …".
    The skill's body line: "`ref.set_vary(path, False)` and `ref.hold(globs)` keep a
    parameter fixed through every later plan; a model's own `vary=False` does not
    (§8.25)."
  - **Tests.** `tests/test_params_surface.py`'s WP-2335 block makes the misuse call on
    NAC (11-BM, 2-24°, dispersion declared): `set_vary(zero, False)` + `fit()` keeps zero
    at 0, cell a within 5e-6 Å of 10.251394 with esd 1.5-2.5e-5, the warm re-fit keeps
    it, a checkout of the root restores it, and naming it frees it again; `run_stage`
    reports the hold; a model flag stays plan-freeable; `fit(plan=None)` raises. Plot
    `tests/output/wp2335_nac_zero_held.png` looked at: Rwp 0.1425, the difference flat
    but for the NAC example's known weak extra lines. Also new: a literal lifts and a
    pattern skips with its warning; clearing the free set with `unhold("*")`; a package
    pin's rendered script. Rewritten for the new rule: three GUI-server tests (an untick
    holds and a tick lifts; the two all-or-nothing tests now refuse on an unknown path,
    since the vary arm can no longer refuse on a caller hold), one text-document test,
    and `test_suggest.py`'s fixture, which now spells "clear the free set" as
    `set_vary("*", False)` then `unhold("*")`.
  - **Measured.** Fast selection, worktree venv, macOS arm64 (Darwin 25.6, CPython 3.12), on the final tree after the main merge: 16867 passed, 480 skipped, 31 xfailed, 2 failed (the skill copies had drifted after the merge; re-synced, `test_skill_cli.py` + `test_skill.py` then 200 passed); 9-10 min. Ten added tests, 14.8 s together, of which 11.7 s was one `run_stage` over `instrument.*`, narrowed to the zero and the scale (0.4 s). GUI: vitest 77 files, 1177 passed; svelte-check 0 errors. Ruff clean. No golden or acceptance number was measured to move (no golden or acceptance fit calls the public `set_vary(..., False)` before a plan); acceptance and the full suite were not run, the nightly runs them.
  - **Reader output.** `python -m tests.reader_output`: exit 0, unchanged against the
    merge-base (the standard fit holds nothing). The changed reader-facing strings are
    not on that fit's path: `held_because`'s hold sentence, `HOLD_BLOCKED_PLAN`'s
    suggestion and help, the new "set_vary freed nothing" warning, and the `TypeError`
    for a non-plan; each is quoted above or in the PR body.
  - **Review.** `/code-review high --fix` on the branch: six findings, all acted on. (1) a literal `set_vary(path, True)` the table declines (a wavelength beside a free cell) dropped the hold with nothing freed: the register now moves only after the table frees the row, and a refusal restores it (`test_a_literal_free_the_table_declines_keeps_the_hold`); (2) the GUI's bulk "Free N" counted held rows a glob free then skips: `table.ts` `selection` leaves them out (vitest added, dist rebuilt); (3) the text document's `@` now also checks `needs_held_cell`; (4) `ParameterRow.refinable`'s docstring says it is what a glob can free; (5) an old history replayed as a script now holds its fixes: said in the release note; (6) `NodeAction.unheld` on a package pin: the history reference row says so.
  - **Settled by Claude under the rules** (C1-C8 checked blind by a decision-check
    agent, which picked the same on each): (1) the ruling read as D, on his words,
    against C (refuse before work); (2) a pattern `set_vary(glob, False)` holds every
    claimable row it matches, as `hold(glob)` does, against "only a literal holds";
    (3) the package's own pins hold nothing (no caller made them), against the public
    verb; (4) `apply_ties` keeps the public verb, so a TOPAS `!` name holds, on TOPAS's
    own semantics (it refines no `!` parameter anywhere in its run), against leaving it
    unchanged and asking; (5) GSAS-II, GSAS and FullProf reader flags stay model flags,
    since there an unrefined flag is also every parameter's default, against converting
    them; (6) `plan=None` raises `TypeError` (a wrong type), against `ValueError` or
    reading None as the default plan; (7) the text document's `@` lifts a caller hold,
    as the literal verb does, against refusing; (8) a fix the package makes renders
    `unhold` beside it in the history script and the GUI echo, against a new node kind.
  - **For the maintainer** (Q1-Q4; briefs in the runner's report and the PR body).
    (Q1, visual) after an untick and Apply, the Parameters panel shows the hold's
    padlock where the unticked box was; pressing it releases to an unticked box. Keep,
    or draw a caller hold as an unticked box? (Q2, naming) `hold`/`unhold` now overlap
    `set_vary(..., False/True)`: they differ in what they return and record, in
    `unhold` leaving the path to the plan, and in no glob lifting a hold. Keep both, or
    retire one? (Q3, a default) a loaded instrument calibration
    (`load_instrument_profile`, the GSAS-II and GSAS instrument readers) arrives as
    model flags, which the default plan frees: measured on NAC, it refines the zero and
    U, V, W, X, Y again (`lab_sample_refine` frees none). Make loading a calibration
    hold them? (Q4, a convention) should a pattern `set_vary(glob, True)` lift the holds
    it matches? The blind checker leaned yes (the caller's later word wins, and the
    clear-then-free idiom then works); the generality judge found GSAS-II's Hold
    outlasts a refine flag set over it (`docs/practice.md` § A stage that fixes a
    parameter), and lifting one silently re-creates issue #211's wrong number for a
    certified cell. Shipped meanwhile: a pattern skips held rows and warns when it frees
    nothing. A third option, lifting only holds `set_vary` made, needs a second stored
    register.
  - **Generality** (the `generality-review` judge, pasted unedited below the author's
    answers). Author's answers: the suggestion's wording gap is closed ("A hold comes
    from set_vary(..., False), hold() or a declaration"); the "Weak" section's (c) is
    withdrawn to the interim rule and brought as Q4; its record defect is fixed (the
    package pin's `unheld` and `api_call`, and the GUI echo); the stale `topas_ties`
    comment is fixed and `foreign-files.md` now says a `!` name holds; `compare_rivals`
    refusing a pair member the caller fixed, naming `unhold`, is accepted as the ruling's
    meaning.

    #### `HOLD_BLOCKED_PLAN` (code, tier `caller`)

    **Holds.** The case for the change is the stronger side. A hold (a fix that no plan stage can undo) still arises only from a call the caller makes, and my search of the tree agrees with the author's. The code moves no value.

    `HOLD_BLOCKED_PLAN` is an `info` diagnostic. It fires when a plan stage's free-list (`turn_on`) names a parameter the caller has held. WP-2335 (the work package) makes `Refinement.set_vary(path, False)` declare such a hold, as `hold()` already did.

    | Question | Author's answer, and where | What I found | Verdict |
    |---|---|---|---|
    | 1. What it decides unasked | `responds="nothing: the held paths stayed where the caller held them"`; evidence ends "reports which turn_on glob met the caller's hold and moves no value" (`_audit.py:1687`) | Confirmed in `refine._hold_diagnostics` (`refine.py` ~9699). It reports the clash and moves nothing. The precedence it reports (the hold beats the stage) is the caller's declaration. | holds |
    | 2. Kind of ambiguity | `ambiguity=1` | Kind 1. The maintainer settled that a hold beats a plan on 2026-12-05: "if something is fixed by a user, a human or a machine, they wouldn't expect it to be later freed" (WP file § Rulings). | holds |
    | 3. Case against | the evidence says only package pins skip the hold: "its own pins go through Refinement._set_vary(declare=False), which holds nothing (searched 2026-12-05)" | I looked for any default path that now makes a hold unasked. In `src/`, public `set_vary(..., False)` is called from three places: `gui/session.py:4970` (a person's untick, through the `/api/params` vary arm); `gui/textdoc.py:1369` (a person's edit of the `.rxt` text, the GUI's editable text view of the model); and `io/projects/topas_ties.py:526` (`apply_ties`, a verb the caller calls by name, which no reader calls). The four package pins were moved to `declare=False`. Against the row's tier: none found. | holds |
    | 4. Case for | the 2026-12-05 handover entry: the NAC measurement table and "moves cell a from 10.251394(20) to 10.251212(57) Å, 9 esd of the held fit" | Measured in `docs/wp/2335-measure/measure.txt`, B1 against B6. On NAC, 6 of the 8 Rietveld presets free the zero shift. Before the change, `set_vary(False)` was undone by the default plan with no message. | holds |
    | 5. Tier and source | `caller`: "opt-in … nothing held by default", with a dated search | Condition 1 holds: a hold needs a named call. The dated search misses `sequential.py:2366`, where `ref.hold(held)` runs under `refine_sequential(declare=Declaration(held=…))`. That is also named by the caller, so the tier does not move. `invariant`: not applicable. | holds |
    | 6. Dataset families | none given (no threshold) | No threshold. The cost figure comes from one family (NAC, 11-BM), which is development data. Its reference is rietx's own held fit, so it measures the size of the change and validates nothing. | not applicable |
    | 7. Record that it fired | the code itself and `StageResult.blocked_by_hold` (the row) | Asserted in `tests/test_params_surface.py::test_set_vary_false_keeps_zero_fixed_through_the_default_plan`: one hit, `where == [ZERO]`, stage `zero`. `ParameterRow.held` and the `set_vary` history node's `held` list also record the hold. | holds |

    The verdict would change if a default path (`fit`, a reader, an automatic GUI action) were found calling public `set_vary(..., False)` or `hold()` without the caller asking.

    #### `HOLD_BLOCKED_PLAN.suggestion` (suggestion, tier `caller`)

    **Holds, with a wording gap.** The case for is stronger. The new text gives a correct remedy. Its claim about where the hold came from is too narrow.

    | Question | Author's answer, and where | What I found | Verdict |
    |---|---|---|---|
    | 1. What it decides unasked | "names the two verbs that declare the caller's hold and unhold(), the verb that returns it to the plan" (`_audit.py:8829`) | The text (`refine.py:9754`) reads: "They were fixed with set_vary(..., False) or hold(); call unhold() on them first if you meant the plan to refine them." `unhold` leaves the parameter fixed, and the next plan may free it. The remedy is correct. | holds |
    | 2. Kind of ambiguity | `ambiguity=1` | It agrees with its code. | holds |
    | 3. Case against | none given | A hold can also come from `apply_ties` (each name a TOPAS file marks `!`), from `Declaration(held=…)` in a series, or from `solve_magnetic(hold=…)`. In those cases the caller typed neither verb, so "They were fixed with set_vary(..., False) or hold()" names the wrong call. The row's "the two verbs" carries the same miss. | minor gap |
    | 4. Case for | the new test asserts `"set_vary" in hit[0].suggestion` | Without the new clause, a user who fixed a parameter with `set_vary` and never typed `hold` could not tell why the plan skipped it. | holds |
    | 5. Tier and source | `caller`, "opt-in, as its code" | It follows its code's tier. `value=1` (one site) is unchanged. | holds |
    | 6. Dataset families | none given | No threshold. | not applicable |
    | 7. Record that it fired | not applicable | It is printed with the code. | holds |

    The verdict would change if the text named a source the caller never used on a path the tests reach. A wording such as "fixed by a hold (set_vary(..., False), hold(), or a declaration)" would close the gap.

    #### `rietx.schemas.results.StageResult.blocked_by_hold` (action, tier `caller`)

    **Holds.** The case for is stronger. The field still lists exactly the paths a stage asked to free and could not, because the caller held them.

    | Question | Author's answer, and where | What I found | Verdict |
    |---|---|---|---|
    | 1. What it decides unasked | "the caller's hold outranks a plan glob (WP-1435)" (`_audit.py:3281`) | The action is to leave a held path unfreed. The caller asked for that by declaring the hold. | holds |
    | 2. Kind of ambiguity | `ambiguity=1` | Kind 1, settled by the 2026-12-05 ruling. | holds |
    | 3. Case against | none given | Against the tier: none found. One thing the field can no longer see: a hold that a later freeing pattern lifts (next section) never reaches a stage, so this field records nothing for it. | holds |
    | 4. Case for | the NAC measurement, as for the code | The field is what lets `test_a_stage_naming_a_fixed_path_reports_it` show that `run_stage` meets the hold too. | holds |
    | 5. Tier and source | `caller`, "opt-in: Refinement.hold() or Refinement.set_vary(..., False) (WP-2335), nothing held by default" | Same finding as the code row. | holds |
    | 6. Dataset families | none given | No threshold. | not applicable |
    | 7. Record that it fired | the field itself | Asserted by the two NAC tests above. | holds |

    The verdict would change on the same evidence as the code row.

    #### Not in the table: what `set_vary` now does

    **Weak.** The core change rests on the maintainer's ruling and the NAC measurement. Two parts the ruling does not cover have the stronger case against them, and one record now misreports.

    | Question | Author's answer, and where | What I found | Verdict |
    |---|---|---|---|
    | 1. What it decides unasked | `_set_vary` docstring and comments (`refine.py` ~3804-3910). A fix holds every row the pattern can claim, "whether or not its flag moved". A freeing pattern lifts every caller hold it matches: "the caller's later call wins over the earlier one … where a plan's glob never lifts a hold". | Three decisions. (a) `set_vary(..., False)` holds. (b) `set_vary("*", False)` holds every row, so the old "clear the free set" idiom now pins everything. The release note names this. (c) `set_vary(pattern, True)` lifts holds that `hold()` made, and gives no warning. | (a) ruled; (b) and (c) are Claude's choices |
    | 2. Kind of ambiguity | (a) the ruling | (a) is kind 1 by the ruling. (c) is an open choice: a caller's explicit `hold()` against the same caller's later broad free. The ruling's words speak only of "later freed" by a plan. The WP's § Rulings records no settlement for (c). | (c) unsettled |
    | 3. Case against | code comment: "as a refine flag does in every program that keeps one" | GSAS-II keeps two layers. Its Hold constraint "Will not be varied, even if vary flag is set", and it stays until deleted (`docs/practice.md` § A stage that fixes a parameter, checked against GSAS-II 5.8.4 source, `GSASIIconstrGUI.py:845-866`). Ticking a refine flag does not lift a GSAS-II Hold, but under (c) `set_vary(pattern, True)` lifts a `hold()`. The change also amends WP-1435's written rule: CLAUDE.md "a hold outranks a glob" becomes "a *plan's* glob". It deletes `test_set_vary_refuses_a_held_path_and_sweeps_past_it`, which pinned the old rule. The concrete risk: `hold("phases.0.cell.*")` on a certified standard, then `set_vary("phases.*", True)`. The certified cell is now refined, and no warning, diagnostic or `blocked_by_hold` entry says so. The only trace is `NodeAction.unheld` on the history node. That is issue #211's trap again, by another route. A second point: GSAS-II's scripting recipes re-set a flag a user cleared (same `practice.md` row), so the ruling's comparison to GSAS-II holds for its GUI and not its scripting. | case against (c) stronger |
    | 4. Case for | NAC: 9 esd on cell a; 6 of 8 presets free the zero shift; the ruling | (a) has a measured cost and a ruling. For (c), only the code comment's appeal to refine flags, which describes a flag and not GSAS-II's Hold. For (c): none found. | (a) holds |
    | 5. Tier and source | none (the table cannot see a verb's meaning) | No row. Whether (c) needs one, or a warning, is the maintainer's call. | cannot tell |
    | 6. Dataset families | NAC 11-BM, one family | Development data. The reference is rietx's own held fit. | as for the code |
    | 7. Record that it fired | the `set_vary` node writes `held` and `unheld`, and its `api_call` "renders the one set_vary call" (`schemas/history.py` docstring) | **Defect.** The package's own pins are recorded under the same node kind, `set_vary`. Its `api_call`, and the GUI Console line for an instrument edit (`gui/src/lib/model.ts:283`, `ref.set_vary(${fixed}, False)`), print `ref.set_vary(paths, False)`. Run, that call now holds those paths, but the GUI's own call (`gui/session.py:1943`, `declare=False`) held nothing. So the Console script, which repeats these lines, replays a hold the GUI never made. Smaller points: `topas_ties.py:512-517` still says "`set_vary` raises on a literal held path"; it no longer does, though the code still skips and reports such paths. `docs/docs/reference/foreign-files.md` § apply_ties does not say that a `!` name now holds through every plan. `compare_rivals` now refuses a pair member the caller fixed with `set_vary(False)`. It is opt-in, and its error names `unhold`. | record misreports |

    The verdict would change if the maintainer ruled that a caller's later broad free outranks an explicit `hold()`, or if `set_vary(..., True)` warned and named each hold it lifts. The record defect closes when a `declare=False` node's printed call (`api_call`) and the GUI Console line stop printing a call that holds.


  - **Next.** Merge after CI; then Q1-Q4. The other direction of the trap
    (`set_vary(path, True)` then a plan whose stages never name the path drops it,
    WP-1208's case, measured B7 below) is unchanged and outside this ruling.

- **2026-12-05** — measured (a ghostshift runner, branch `wp2335-set-vary-measure`, no PR:
  the fix waits on the maintainer). `docs/wp/2335-measure/measure.py` on NAC 11-BM
  (`tests/data/11BM_NAC.fxye`, 2-24°), arm64 macOS, worktree venv; output in `measure.txt`.
  - **What each call does with `set_vary(P, False)` set before it** (P =
    `instrument.zero_shift`):

    | Call | P stays fixed? | What the caller is told |
    |---|---|---|
    | `fit()`, default plan | no, its `zero` stage frees it: −0.000242(71)° | nothing: no warning, no diagnostic, `summary()` silent, `parameters()` reads `vary=True` |
    | `fit()` again on the converged model (WP-2224's one-stage re-fit) | no, `warm_refit` frees it | nothing |
    | `run_stage`, `turn_on` not matching P | yes | — |
    | `run_stage`, `turn_on=["instrument.*"]` | no | nothing |
    | `fit(plan=None)` | — | `AttributeError: 'NoneType' object has no attribute 'stages'` |
    | `hold(P)` then `fit()` | yes | `HOLD_BLOCKED_PLAN`, `StageResult.blocked_by_hold` |

  - **What it costs.** Holding P at 0 against letting the plan refine it moves cell a from
    10.251394(20) to 10.251212(57) Å, 9 esd of the held fit. That is the size of a silent
    change to a number a user quotes.
  - **How many presets undo it.** On NAC, 6 of the 8 rietveld presets free P, and
    `profile_only` and `pawley_default` free it under Le Bail and Pawley; only
    `lab_sample_refine` and `magnetic_width` do not. Each preset frees 7-30 of the 44
    refinable entries, so a `set_vary(path, True)` on any of the other 14-37 is dropped.
  - **The other direction is the same trap.** `set_vary("phases.*.atoms.*.biso", True)` then
    `fit(plan="profile_only")` refines no biso, with nothing said (WP-1208's own case). The
    GUI's plan panel lists such paths as `set_aside`; the python API says nothing.
  - **Flags on the models are dropped too.** `Instrument.zero_shift.vary=False` (as
    `load_instrument_profile` and the TOPAS, GSAS and GSAS-II project readers leave a fixed
    parameter, and as `topas_ties.apply_ties` declares a file's `!`) is refined by `fit()`.
    A file's refine flags therefore survive only `run_stage`.
  - **Who writes `set_vary(..., False)` on a `Refinement`.** In the shipped text: the GUI's
    model-apply arm (`gui/session.py:1939`, an untick), three internal trials
    (`report/layer2.py:1428`, `strategy/fraction_profile.py:218`,
    `strategy/parameter_interval.py:277`, each followed by `run_stage`), the skill's
    width-profile recipe (`references/judging.md:380`, also `run_stage`), one manual line
    (`reference/parameter-table.md:386`), and `topas_ties.apply_ties`. The other 34 lines
    the scan found call it on a `ParameterTable`, which no fit reads.
  - **`set_vary`'s docstring never says a fit replaces the flag.** Only `hold`'s does.
  - **The options, brought to the maintainer 2026-12-05** (brief in the runner's report of
    this date): (A) nothing but a docstring line; (B) `fit()` warns when its plan contradicts
    a `set_vary` made since the last fit; (C) `fit()` refuses before any work in that case,
    naming `hold`; (D) `set_vary(path, False)` becomes a hold. B changes only what a fit
    prints, which Claude may settle, but DESIGN Rule 4 asks a refusal, not a warning, for a
    literal the call cannot honour. C and D change what a verb does for every user, his
    trigger. B and C need a record of the `set_vary` requests since the last fit, since the
    flag itself cannot tell a request from a default. Claude's lean is C.
  - **Found, not fixed (outside this WP's scope):** `fit(plan=None)` raises an
    `AttributeError` rather than refusing at the call (DESIGN Rule 4; WP-2302's
    `_nearmiss.check_choice` class).
  - **Settled by Claude under the TEMPLATE's priority rubric:** P3 → P2. A silent wrong
    number on a shipped path is P1 only when every run pays it; this one is paid by every
    fit after the call, and `hold` is a workaround the caller has to know about.

- **2026-12-04** — filed at WP-2300's close (a ghostshift runner). No open WP owns the
  single fit's `set_vary` trap: WP-2302, which found it, is closed, and WP-2300 answered only
  the fits over several patterns.
