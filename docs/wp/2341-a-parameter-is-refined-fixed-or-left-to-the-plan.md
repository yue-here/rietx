# WP-2341 — A parameter is refined, fixed or left to the plan, and the model says which

Milestone: unscheduled · Status: ⬜
Depends on: —
Priority: P2 2026-12-08 — the scoping WP for a silent wrong number on a shipped path (NAC's cell moves 9 esd, `hold` is the workaround); D1, D2, D3, D4(a), D6 call 2 and D7 ruled 2026-12-07 (D6's other five settled by Claude), so parts A and B can start; D4(b) and D5 wait on Yue and gate part C only

## Goal

Every parameter carries one refine setting with three values: refine, fixed, or left to the
plan. The setting is stored on the model. A fit refines every row set to refine, never a row
set fixed, and gives the rest to its plan. `hold`, `unhold`, the holds register and the
calibration and series special cases are replaced by that one setting.

## Context

### How this came up

WP-2335 measured that `Refinement.set_vary(path, False)` followed by `fit()` refines the path
again with nothing said. PR #2041 fixed it by making that call a hold (a second register that a
plan's stages skip). Reviewing it on 2026-12-06 Yue wrote: "I don't like the direction this
whole thing is going in. It feels like we're adding a lot of nuance into this function which
will confuse agentic callers." A planning session on 2026-12-07 took the wider view. This file
is its plan. Nothing here is built.

### The cause

`Parameter.vary` has two values and four writers: the model and its readers, the caller's
verbs, the plan, and the package's own trial fits. It has no value for "nobody decided", and it
defaults to `False`. A plan cannot tell a caller's fix from a default, so `fit()` fixes every
row and frees stage by stage (`refine.py` `_prepare_table`, `table.set_vary(["*"], False)`).
Each feature since then patched that one gap in its own way:

| Feature | Its own answer | What a caller must know |
|---|---|---|
| `Refinement.set_vary` | writes the flag | `fit()` discards it; only `run_stage` reads it |
| `hold` / `unhold` (WP-1435) | a second register, `_user_holds`, that beats the plan | a different verb for "really fixed" |
| a model's own `vary`, file readers | the flag in the file | `fit()` ignores it; `run_stage` reads it only until some verb has declared a free set (`_working_table`, `_free_set_declared`) |
| `load_instrument_profile` | writes `vary=False` | the default plan refines the calibration again |
| `lab_sample_refine` preset | a plan that never names the instrument | the right plan must be picked to keep a calibration |
| `Declaration(held=)` (WP-2300) | calls `ref.hold` on each pattern (`sequential.py`, `declared`) | a third spelling, for series and joint fits only |
| GUI Plan tab (WP-1208) | lists ticked rows the plan drops as `set_aside` | a tick may do nothing |

The eleven separate reasons a row does not move, the practice survey of six programs and the
options weighed are in `2341-design/refine-flag-design.md` (written 2026-12-06, copied here
from PR #2041's branch so it reaches `main`). Its option D is what Yue ruled for. Two of its
claims are corrected below: "one field replaces the registers" (§ Rows that have no
`Parameter`) and its migration sentence (D3).

### The design, as what the code does

1. `Parameter.vary` is `True` (refine), `False` (fixed) or `None` (left to the plan). `None`
   is the default.
2. A plan's `turn_on` frees only rows whose setting is `None`. It skips a `False` row and
   records it, as a hold is recorded today (`StageResult.blocked_by_hold`).
3. A row set `True` is refined in every fit. A staged plan must free it at one of its own
   stages. A plan that frees it at none is refused before any work, and the message names
   the row and the fix: a plan that includes it, the caller's own plan, or
   `set_vary(..., None)` (D1, ruled). The package never chooses a stage for it.
4. A plan's `turn_off` does not fix a row set `True`. The stage records the row.
5. `Refinement.set_vary(globs, vary=True)` writes the setting, for `True`, `False` and
   `None`. The default stays `True`, so a bare `set_vary(globs)` means what it means today.
   A later call replaces an earlier one, for a pattern and a literal path alike. It returns
   every path it changed, as it does today.
6. A model file, a file reader and a calibration loader write the same field.
7. Symmetry locks, symmetry ties, user ties, the intensity mode's fixes, the floating-origin
   hold, the free-wavelength rule and the package's own holds all outrank the setting, as
   they outrank a flag today. `parameters()` names which rule decided each row.
8. `fit()` still starts each plan from nothing free among the `None` rows, and `run_stage`
   still continues from what the last stage left free. That state is the plan's. It is no
   longer the caller's.
9. A setting the fit cannot honour is never dropped in silence. Where the conflict is
   knowable before the first stage, the fit refuses before any work: a wavelength set `True`
   beside a cell that is set `True` or that the plan frees (today this raises at the solve,
   after earlier stages have run, `vector.py` `check_wavelength_against_cell`). Where a rule
   of clause 7 outranks a row set `True` during the fit, the result records the row and the
   rule: the intensity mode (Le Bail and Pawley fix every atom row, and the mode is `fit`'s
   argument, unknown when the setting was written) and each package hold. When a package hold
   is released, a row set `True` is freed again.

What goes: `_user_holds`, `_free_set_declared`, `RefinementState.free_declared`, the GUI's
`set_aside` list, and `hold`/`unhold` as separate concepts (D6). `RefinementState.holds` and
the `set_hold` history node stay readable and stop being written (D3).

### Rows that have no `Parameter`

Found while planning and sharpened by review. The 2026-12-06 write-up did not see it. Not
every table row has a `Parameter` field on the model:

- **Derived rows.** A site's coordinate DOFs (`phases.i.atoms.j.dof.k`), its ADP patterns
  (`…adp.k`) and the Stephens DOFs (`…microstrain.dof.k`) are built by `ParameterTable` from
  source parameters (x, y, z; U^ij; S_HKL). Today the table frees them when any source flag is
  set (`vector.py`, `want_vary = any(...)` at the coordinate, ADP and Stephens builds).
- **Plain booleans.** A rigid body's rotation (`schemas/structure.py`, `rotation_vary: bool`),
  a body torsion (`BodyTorsion.vary: bool`) and a moment (`Moment.vary`, a bool property over
  its components) are not `Parameter` objects. Each needs the third value.
- **Named variables.** `vars.<name>` rows are `Parameter` objects, but they live on the
  refinement (`Refinement._variables`, `RefinementState.variables`), because a variable is the
  refinement's object. Their setting lives there with them.

The rule for a derived row: it takes its setting from the source parameters it moves. It is
fixed when any of them is fixed, refined when any is set to refine and none is fixed, and left
to the plan otherwise. `set_vary` on a derived path writes through to the sources that DOF
moves, one DOF at a time, so fixing one DOF does not fix the site. Where two DOFs share a
source the return value names both.

This needs one exception to "a tie outranks the setting". x, y and z are tied rows today, and
`set_vary("phases.0.atoms.5.x", True)` returns `[]` (measured 2026-12-07). Under the rule a
setting written to a source of a derived row is accepted, because the tie is the package's
reparameterisation. A row tied by symmetry (a cubic b on a) or by the caller's `tie` still
takes no setting. Task A2 lists every row kind against these classes before any schema change.

### Measurements

All on development data: the package was developed on these files, so the numbers show the
size of an effect and validate nothing. macOS arm64, worktree venv, CPython 3.12, `main` at
`deeeaac4b`. Scripts and outputs are in `2341-measure/`.

**What the trap costs** (WP-2335, 2026-12-05, NAC 11-BM, 2-24°). Fixing the zero shift and
calling `fit()` refines it to −0.000242(71)° and moves cell a from 10.251394(20) to
10.251212(57) Å, 9 esd, with no message. WP-2335 records that six of the eight Rietveld
presets free the zero shift (not re-run here). `set_vary("phases.*.atoms.*.biso", True)` then
`fit(plan="profile_only")` refines no Biso, also with no message.

**Staging against everything at once** (`staged_vs_one.py`). The same final free set from the
same start, as the plan's stages or as one stage.

| Dataset, start | Staged | One stage |
|---|---|---|
| NAC 11-BM, CIF cell | Rwp 0.1398, a 10.251217(56) | Rwp 0.3020, a 10.253391(80), converged, no error |
| NAC, cell ×1.0002 | same answer | Rwp 0.81, `MODEL_FAR_FROM_DATA` |
| NAC, cell ×1.001 | same answer | Rwp 0.83, `MODEL_FAR_FROM_DATA` |
| SRM 660c LaB₆ lab, certified cell | Rwp 0.0869, a 4.156883(15) | Rwp 0.0981, a 4.156887(16) |
| LaB₆, cell ×1.001 | same answer | Rwp 0.1134, a 4.156582(16), converged, no error |
| LaB₆, cell ×1.003 | same answer | Rwp 0.4497 |

The staged fit reached one answer from all six starts. One stage reached it from none.

**Where a row set to refine joins** (`late_join.py`, output `late_join.txt`). Nine cases, three
starts each, 27 fits per rule. The switch does not exist yet, so each rule is emulated by
editing the stage list. In each case a base plan lacks some parameters and the caller wants
them refined.

- *stage one*: the extra parameters are freed with the plan's first stage.
- *last stage*: they are freed together in one stage after the plan's last.
- *own place*: each extra family gets a stage where `RefinementPlan.mccusker_structural`'s
  order puts it, as a hand-written staged plan does.

Cases 1-4 add coordinates and Biso to a profile plan (NAC, NAC + CaF₂, fluorapatite lab,
LaB₆ lab). Cases 5-6 add the profile to a plan that lacks it. Cases 7-9 add the cell, and
the zero shift, to a plan that lacks them, as `lab_calibrate` lacks the cell. The starts are
the shipped model and the cell scaled by 1.0005 and 1.001 (synchrotron) or 1.002 and 1.003
(lab).

From the shipped start the three rules agree in all nine cases: every refined parameter is
within 0.29 esd across the rules. That common answer is the reference. The test is what each
rule does from the 18 rough starts:

| Rule | Returns to the reference | Does not |
|---|---|---|
| own place | 18 of 18, within 0.01 esd | none |
| stage one | 15 of 18, within 0.09 esd | 3 wrong: case 1 (both rough starts) and case 2 (the rougher start), NAC with coordinates and Biso free from the first stage. Rwp 0.30-0.34 against 0.137 and 0.089, one Biso or coordinate 112-409 esd off, status converged, no error-level diagnostic |
| last stage | 14 of 18, within 0.27 esd | 2 wrong: case 9 (both rough starts), LaB₆ with the cell joining after the profile. Rwp 0.62 and 0.56 against 0.087, status converged, no error-level diagnostic. 2 loose: case 8, a background coefficient 0.67 and 1.11 esd off |

"Esd" is the reference run's, and the figure is the largest difference over every refined
parameter. Residual evaluations over the 27 runs: own place 5225, stage one 3327, last stage
5930, so cost does not separate the rules.

Limits, each a reason the result is evidence and not proof:

- Four pattern families, all development data. The starts perturb only the cell.
- The "own place" insertion points were picked by hand from the preset order. No registry
  exists yet, so registry-derived placement is untested (task A10).
- The extras were whole families. One extra occupancy or texture term was not tried.
- No magnetic case, and no custom plan whose stages are out of the standard order.

### The presets' order

Eight of the ten presets release their families in one order: scale and background, zero
shift and displacement, cell, peak width, peak shape, line weights and axial terms, sample
broadening, coordinates, displacement parameters, texture, extinction. They differ in which
families they include. The two magnetic presets do not follow it: `magnetic_structural`
refines the moments from its second stage, before the zero shift and the cell, and
`magnetic_width` mixes scale, background and moments. (The 2026-12-07 session told Yue "all
ten share one order" after reading eight stage lists. That was wrong for these two.)

Occupancy, a free wavelength, rigid-body rows, named variables are placed by no preset.

### Practice

`2341-design/practice-draft.md`, to be moved into `docs/practice.md` by task A1. In TOPAS,
GSAS-II and FullProf the user's mark lives in the model file and no step of the program frees
a parameter the user fixed. GSAS-II and FullProf deliver a loaded calibration fixed. MAUD's
wizard re-frees user fixes, as rietx does today, and records nothing. Apart from that wizard,
no surveyed program has a plan that rewrites user flags, so the third value is rietx's own
need. The stage order is McCusker et al. (1999).
RIETAN-FP's `NAUTO=2` and MAUD's wizard also order the stages for the user
(`docs/practice.md` § A stage that fixes a parameter).

### Tier of each rule

- The three-valued setting and "a plan acts only on rows left to it": kind 1 (Rule 1). Yue's
  ruling of 2026-12-05 says no competent refiner expects a fix to be freed later. Named
  practice: TOPAS, GSAS-II, FullProf.
- A row set to refine that the plan does not free (D1, ruled): a refusal before any work,
  Rule 4's form for a request the call cannot honour. No automatic action, so no `_audit`
  row for a placement. The family order is published as advice (task A6). It states the
  order McCusker (1999) and the presets place, with that source. A family no preset places
  is listed with no established place, and no rank is invented for it.
- A calibration arrives fixed: ruled (Q3 below). Named practice: GSAS-II, FullProf.

### Inherited

- **From WP-2348 (2026-12-08): the restore in `_prepare_table` costs one
  table rebuild per free path, and WP-2348 fixes it.** `parameters()` takes
  2.3 s at 714 free paths and 82 s with three rigid bodies, because
  `Refinement._prepare_table(restore=True)` calls `set_vary([p], True)` once
  per path (WP-2347's audit, site A3). Tasks A5, A7 and A8 here rewrite the
  same restore and the same verbs. Whichever lands second keeps the other's
  result: the restore is one `set_vary` call, and WP-2348's count row (calls
  to `ParameterTable._rebuild` per `parameters()`, with no term in the number
  of free paths) stays green.

## Rulings

- **2026-12-07, Yue**, on D1, D3 and D4, verbatim: "Confirm D1. Advice only. D3, stamp the
  model. D4, A free. B defer." What each confirms, from the brief it answered:
  - D1. Yue's view, verbatim: "if people want different parameters in a plan, they should
    make a new plan rather than us assuming for them where freeing that parameter goes.
    Separately, having a ranked list of parameter families by refinement order would be
    useful, if only as advice for people or agents writing their own plans." A row set
    `True` that the plan never frees is refused before any work, naming the row and the fix.
    No join rule is built. "Own place", "last stage" and "stage one" are all dropped.
  - "Advice only": the family order is published for people and agents writing plans. No
    helper builds a plan from it (one was offered and declined for now).
  - D3: `Structure` and `Instrument` gain a `schema_version`; a dump without one, or with an
    older one, has its flags read as `None`. The key stays `vary`.
  - D4(a): the `parameters()` row's field for "free in the working table now" is `free`.
    `vary` is the caller's setting everywhere. D4(b), the `.rxt` third mark, is deferred to
    part C's worked examples.
- **2026-12-07, Yue**, on D2, verbatim: "I'd expect the behavior to be faithful to the
  original file. If I were refining from another file, I'd likely not use a plan. If I did use
  a plan, I'd probably expect it to reset the refinement flags and refine based on its own
  sequence." An imported project's flags arrive faithful. Asked the same day whether "a plan
  resets the flags" covers only flags that arrived from a file or every fix, Yue chose
  "Imported only": a plan replaces flags that came from a file, and a fix set in rietx still
  holds through any plan (the 2026-12-05 ruling and clause 2 stand). So the model records
  where each setting came from. Task B2 builds it.
- **2026-12-07, Yue**, on D7 and D6 call 2, verbatim: "2041. Follow your clear Calls." Close
  PR #2041 without merging its backend; carry its GUI commits, NAC tests and the
  `fit(plan=None)` fix into this WP; close WP-2335 into this one. `hold` and `unhold` retire
  with a refusal naming `set_vary` (D6 call 2).
- **2026-12-07, Yue**, on where the setting lives, verbatim: "I think you're right. On the
  model is the way to go." The design above (the write-up's option D).
- **2026-12-05, Yue** (from WP-2335), verbatim: "2335: This is important. Consider also what
  agents would expect when running this. You're absolutely right that if something is fixed
  by a user, a human or a machine, they wouldn't expect it to be later freed."
- **Q3, 2026-12-06, Yue** (from WP-2335, on #2041), verbatim: "Clearly, we should hold them
  on load. Otherwise, why would we even do a calibration? check how other codes do it as
  well." Loading an instrument calibration fixes its terms. Built by task B1.
- **Q1, 2026-12-06, Yue** (from WP-2335): a fix the user sets is drawn as a padlock,
  following Figma, Photoshop and Excel. Settled by Claude under it: a fixed value stays
  editable by hand.
- **Q2, 2026-12-06, Yue** (from WP-2335), verbatim: "If we take a step back and look at the
  architecture, is there a way to make this more clear-cut?" This WP is the answer.

## For the maintainer

Seven items. D1, D3 and D4 gated part A and were ruled 2026-12-07 (§ Rulings), except
D4(b), deferred to part C. D2, D6 and D7 were ruled the same day. Two stay open, D4(b) and
D5, and each gates only part C. Each is briefed for a reader without this session.

### D1. Where a parameter set to refine joins a staged plan

*Ruled 2026-12-07: it joins nowhere. A plan that does not free it is refused (§ Rulings).
The brief is kept as it was put.*

*Trigger: a default for every user.* A staged plan releases parameters in order so that a
rough starting model reaches the right answer. When a caller sets a parameter to refine and
the plan does not name it, the fit must pick a stage for it. A bad pick gives a wrong answer
that reports "converged". Serious.

Options, with the measurement above:

- **Own place.** The package keeps the standard order as data. The parameter joins in a
  stage placed before the plan's first stage of a later family, or at the end. Returned to
  the reference from 18 of 18 rough starts. Cost: a registry of families with a rank (task
  A6), and three choices the test does not cover: the rank of a family no preset places
  (occupancy, a free wavelength, rigid bodies, variables), what happens under the two
  magnetic presets, and what happens under a custom plan that is out of order. The plan's
  answer to all three is "join in a final stage", recorded as unmeasured.
- **Last stage.** No registry. Fine when the extra is a late-order parameter such as Biso.
  Wrong from 2 of 18 rough starts, both where the cell joins after the profile.
- **Stage one**, as TOPAS and GSAS-II refine everything flagged at once. Wrong from 3 of 18
  rough starts, all with coordinates and Biso free from the start.

Recommendation: own place, a lean. The session of 2026-12-07 first proposed "the plan's own
stage, or else the last stage" and asked Yue "join late?". He had not answered when the test
ran. The test changed the pick: last stage fails when the extra is an early-order parameter.
The crux is whether the package should know the order of the parameter families. Own place
needs that, and it is what lets a person tick boxes by hand and still get staging (D7). What
would flip the pick: a case where registry-derived placement lands wrong and another rule
lands right, which task A10 is written to look for.

### D2. What an imported project's flags become

*Ruled 2026-12-07: faithful; a plan replaces imported flags only (§ Rulings).*

*Trigger: rests on an unobserved guess about how scientists use the software.* A GSAS-II,
GSAS, FullProf or TOPAS project states which parameters its author refined. Today rietx
copies those flags onto the model and `fit()` ignores them, so the plan decides. With the
setting on the model the reader must choose what to write. In GSAS-II and FullProf an
unflagged parameter is also every parameter's default, so the file cannot say whether its
author fixed a value or never touched it. Moderate.

- **Faithful.** Flagged becomes `True`, unflagged becomes `False`. `fit()` then refines what
  the other program refined, in rietx's stage order. This follows the project rule that
  comparing with another code means adopting its protocol. A user who wants rietx's plan
  must return rows to it. `ref.set_vary("*", None)` does that, but it also releases a loaded
  calibration (ruled fixed, Q3) and a TOPAS `!`, so the documented call has to be narrower,
  for example `"phases.*"`.
- **Plan decides.** Everything arrives `None`, and the file's flags stay readable on the
  imported model for the caller to apply. `fit()` behaves as it does today.
- **TOPAS only.** A `!` in TOPAS is an explicit mark, so it could arrive `False` under
  either option.

Recommendation: faithful, a lean. The crux is what a scientist expects from the first
`fit()` after importing: the other program's refinement reproduced, or rietx's own plan.
This is Yue's knowledge of users. The readers already carry a three-valued flag internally
(`gsas2.py` `vary: bool | None`, `fullprof.py` `Value.vary`). Part A makes every reader write
`None`, which is today's behaviour, so nothing changes until this is ruled.

### D3. How an old file's flags are told from a new file's

*Ruled 2026-12-07: stamp the model (§ Rulings). The brief is kept as it was put.*

*Trigger: a stored-format change.* Every model saved today writes `"vary": true` or `false`
on every parameter, and no fit ever read it. After the change those same words mean "refine
in every fit" and "fixed in every fit". An old file read naively would arrive with most rows
fixed, and `fit()` would refine almost nothing. The ruling of 2026-11-03 says old files must
always open. A project and a history are stamped with a schema version, so they can be
migrated on read. A model saved alone is not: `Structure.model_dump_json()` and
`Instrument.model_dump_json()` carry no version (measured 2026-12-07). Serious, since a
saved model is the package's integration surface.

- **Stamp the model.** `Structure` and `Instrument` gain a `schema_version` field. A dump
  without one, or with an older one, has its flags read as `None`. The key stays `vary`.
  A fragment saved alone, such as one `Phase`, stays ambiguous and is read as written.
- **A new key.** The setting is stored under a new key whose absence means `None`, and a
  legacy `vary` key is read and dropped. This works at every level. It needs a new name for
  the field, on the main user surface, and `vary` is the word lmfit and this package use.
- Either way an old file's flags are discarded, which loses nothing a fit used. Old hold
  records (`RefinementState.holds`, `set_hold` nodes) read as `False`. New files stop
  writing them, and the `set_vary` history node gains a way to record `None`.

Recommendation: stamp the model, a lean. The crux is whether a model fragment saved alone is
a case worth a rename. One consequence to state in the release note under either option: a
script that writes `rx.Parameter(value=…, vary=False)` and then calls `fit()` gets a fixed
parameter where it got a plan-decided one before (31 such lines in the docs and examples).

### D4. Two names

*Ruled 2026-12-07: (a) `free`; (b) deferred to part C (§ Rulings).*

*Trigger: names on the main user surface with no standard term.*

- **The row's two facts.** `parameters()` returns one row per parameter with a field `vary`
  that today means "free in the working table now". After the change a row has two facts:
  the caller's setting (refine, fixed, or left to the plan) and whether the row is free now.
  One keeps the name `vary` and the other needs a name. The plan's proposal: `vary` is the
  setting everywhere, matching the model, and the row gains a field for "free now". Its name
  is Yue's.
- **The text document's third mark.** In the GUI's `.rxt` text a `@` marks a refined value.
  The third state needs a mark, or the absence of one must mean "left to the plan" with a
  new mark for fixed. The file's format version is compared for equality on read
  (`gui/textdoc.py` `FORMAT_VERSION`), so a grammar change must not strand stored documents.
  Part C brings the options with examples.

### D5. How the GUI draws three states

*Visual, so Yue's.* Today a row has a tick box and, on #2041, a padlock. The natural mapping
is tick for refine, padlock for fixed, empty box for left to the plan. Whether an empty box
should also show that the plan will refine the row is open. Part C brings whole-window
screenshots of each option before building.

### D6. Six calls settled by Claude, for confirmation

Each follows from the 2026-12-07 ruling. A blind `decision-check` agent was given the
evidence and the options without the picks and chose the same option on all six
(§ Handover log). None is built.

1. A later `set_vary` call replaces an earlier one, pattern or literal alike, with no
   warning. Grounds: the 2026-12-06 ruling against splitting literals from patterns; the
   last edit wins in TOPAS, GSAS-II and FullProf. Alternatives: GSAS-II's separate Hold,
   which no pattern lifts; or "a pattern lifts a fix and warns", which the 2026-12-06
   write-up proposed to guard issue #211's certified cell. The warning would fire on the
   ordinary idiom `set_vary("*", False)` then `set_vary("phases.0.scale", True)`, so the
   return value carries the fact instead. This answers #2041's Q4.
2. *Ruled by Yue 2026-12-07 as written.* `hold` and `unhold` retire with a refusal that names `set_vary` (the 2026-11-23 ruling,
   "rename, with refusal"). They stay as thin callers through parts A and B. Two behaviours
   move with them: `unhold` is today how a phase's floating-origin hold is withdrawn, and
   `hold` refuses a row a rigid body owns. Alternative: keep both as aliases.
3. `None` spells "left to the plan", with no new verb. Alternative: a named value.
4. `Declaration(held=)` stays as the series and joint spelling and writes the same setting
   (series rule 1 declares four kinds). Its docstring, which says a model's `vary=False` is
   replaced by the plan, is rewritten.
5. A derived row takes its setting from its sources (§ Rows that have no `Parameter`).
   Alternatives: a path-keyed map on the model, which keys on DOF numbers that change when
   the space group is edited; a refusal naming the sources, which breaks the `dof.*` globs
   plans use.
6. A stage's `turn_off` does not fix a row set `True` (clause 4), as a hold already outranks
   `turn_on`. The checker called this a lean: it reads "refined in every fit" as "in every
   stage". Alternative: the plan's `turn_off` wins for that stage.

### D7. PR #2041, WP-2335, and the direction for plans

*Ruled 2026-12-07: close #2041 and carry its parts; the direction is answered by D1
(§ Rulings).*

- **#2041.** Recommendation: do not merge its backend, which adds interim rules this WP
  removes within weeks (a literal lifts a hold and a pattern skips it; `unhold("*")` after
  clearing the free set). Carry over its GUI commits (the padlock tooltip, the group header's
  dash and press rule), its NAC tests and the `fit(plan=None)` `TypeError`, which is an
  independent fix. Then close the PR and close WP-2335 into this one.
- **Direction.** Yue raised on 2026-12-07 that staged plans cause friction between ways of
  using the package. The session's view: staging earns its place (the table above), and the
  friction came from a plan also choosing the parameters and wiping the caller's choice. With
  this WP a plan decides only the rows nobody set, plus the order. (D1's ruling, 2026-12-07:
the package orders no set of parameters on its own; a caller who wants others writes a
plan, with the published order as advice. The rest of this item predates it.) If D1 is "own place", the
  package can order most sets of parameters, so a person who ticks boxes and an agent that
  sets switches both call `fit()`. Whether that sentence becomes the stated direction for
  plans, and whether presets such as `lab_sample_refine` then shrink, is Yue's. This WP
  builds neither.

## Non-goals

- Redesigning or removing plan presets. Task A6 only writes down the order eight of them
  share.
- The GUI's visual design beyond the three states (D5).
- Bounds, ties and constraints. They are separate fields and keep their rules.
- A second "lock" layer above the setting (D6, call 1).
- Changing what the package's own holds do, or the free-wavelength rule itself.

## Tasks

Three parts, each one PR that leaves the tree green. `hold` and `unhold` keep working until
part C. The size is not yet known: task A3 measures it, and part A may need two sessions.

### Part A: the setting, the table and the fit

- [ ] A1. Move `2341-design/practice-draft.md` into `docs/practice.md` as its own section.
- [ ] A2. Inventory, written into this file before any schema change.
      (a) Every row kind `ParameterTable` builds, classed as its own `Parameter`, derived
      from sources, a plain boolean (`rotation_vary`, `BodyTorsion.vary`, `Moment.vary`), a
      named variable, or a row tied by symmetry or by the caller.
      (b) Every `vary=` written in `src/` (29 `True`, 79 `False` on 2026-12-07), classed as a
      default, a fix the file or caller made, or structural (should be a lock).
      (c) Every read of `.vary` in `src/` (208 in 34 files). A truthiness read treats `None`
      as `False`, so each is classed as "is it free now" or "what did the caller set".
      (d) Every caller of `hold`, `unhold`, `_set_vary` and `_user_holds` in `src/`
      (21 files), classed as the caller's own or a package trial.
      (e) The joint fit: `params/multi.py` and `joint.py`. A joint variable's `vary=False` is
      already a fix and is the default, its docstring tells callers `vary=True`, and one
      shared column can meet different flags from different patterns. Write the joint rule
      here, including which setting wins on a shared column.
      (f) Every package hold: the absent-phase hold, the cell-runaway reset, the collapse
      hold and the flat-moment hold (`refine.py`, the block after a stage's solve).
- [ ] A3. Spike on a scratch branch: the three-valued field with `fit()` reading it, then the
      fast suite. Record how many tests move and why. This count sets the size of part A.
- [ ] A4. Schema and stored format, per D3 (ruled: stamp the model). The three-valued field;
      a `schema_version` on `Structure` and `Instrument`; the plain booleans of
      A2(a) made three-valued; the schema defaults to `None`; `SCHEMA_VERSION` bumped; old
      flags read as `None` and old hold records as `False`; the `set_vary` node records a
      `None`; `set_hold` stays readable and its docstring says nothing writes it. **In the
      same change every writer in `src/` that is not the caller writes `None`**: the project
      readers, the recipe reader and the calibration loaders. They write `False` for an
      unflagged value today (`gsas2.py`, `fullprof.py`, `topas.py`, `instrument_profile.py`),
      which would become a fix the moment `fit()` reads the field. Part B then decides each.
      Tests: a stored pre-change project, history and bare model dump each load and fit as
      before, pinned on fixtures.
- [ ] A5. Table: each entry carries its setting. Derived rows compute theirs by the
      three-valued rule and `set_vary` writes through per DOF. A `False` row is skipped by a
      stage's glob through the path `Entry.held` uses today.
- [ ] A6. The family order as advice (D1 ruling, "advice only"). One list in
      `strategy/staged.py` beside `PLAN_INFO`: family, its globs, its place in McCusker's
      order, and the source. A family no preset places (occupancy, a free wavelength, rigid
      bodies, named variables) is listed with no established place. A meta-test holds every
      family a preset frees in the list. It reaches readers through the help entries and the
      manual's plans page, and the refusal of clause 3 points to it. No code places a
      parameter from it.
- [ ] A7. Plans honour the setting in `fit`, `run_stage`, the one-stage re-fit and the
      closing stage: clauses 2, 3, 4 and 9 of § The design. The warm re-fit's release gate
      (`_plan_frees`) counts rows set `True`. The wavelength conflict is refused before the
      first stage. A release of a package hold frees rows set `True` again.
- [ ] A8. Verbs: `Refinement.set_vary(globs, vary=True)` per clause 5. `hold(p)` and
      `unhold(p)` call it and keep their two special behaviours (D6, call 2). The
      `_user_holds` and `_free_set_declared` registers go. `parameters()` rows carry the
      setting and say who decided, in a field named `free` (D4(a), ruled); `vary` is the setting.
- [ ] A9. Package trials. The trial fits (rivals, fraction profiles, parameter intervals,
      the magnetic screens) run on a copy of the models (`Refinement._trial`), so nothing on
      the caller needs restoring. The rule to build: a trial honours the settings it copied,
      and a trial asked to scan a row the caller fixed refuses, naming `set_vary`.
- [ ] A10. Tests. The misuse calls on NAC from #2041's block (zero fixed stays at 0, cell a
      10.251394(20)). A row set to refine that the plan lacks is refused before any work, and the message
      names the row and the fix (D1, ruled), under a Rietveld preset, a magnetic preset and a
      custom plan. No join rule exists, so none is tested. A model's `vary=True` counts in
      `run_stage` whether or not another verb ran first. Obs/calc/diff PNGs to
      `tests/output/`, looked at.
- [ ] A11. Help entries, `capabilities()`, the `_audit` table, the manual's parameter-table
      and fit pages and its API-coverage partition, the release note, `docs/rulings.md`, and
      root CLAUDE.md § A hold rewritten as the new rule.
- [ ] Skill: the body line and `surprises.md` §8.25 say a fix lasts and how to return a row
      to the plan; `api.md` regenerated.

### Part B: what arrives with a model

- [ ] B1. `load_instrument_profile`, the TOF instrument readers and the GSAS `.prm` and
      `.instprm` readers deliver calibration terms `False` (Q3). Sample displacement and
      transparency stay `None`: the loader's docstring says they refine per sample, and
      `lab_sample_refine` has a stage for displacement. Test on NAC with a loaded profile:
      the default plan leaves the zero shift and U, V, W, X, Y where they were, and
      `lab_sample_refine` still refines the displacement.
- [ ] B2. The project readers and the recipe reader write the setting per D2: faithful
      (ruled). Each setting records that it came from a file, and a plan treats those as
      left to it, while a setting the caller wrote in rietx holds (D2's second half, ruled).
      Write down in A2 where that record lives, so A4's schema change carries it.
- [ ] B3. `topas_ties.apply_ties`: a `!` name writes `False`.
- [ ] B4. Series: `Declaration(held=)` writes `False` on the series' models.
      `_keep_held_values` and `SeriesEntry.held_values` read the setting. A model's own
      `False` holds on every pattern and every rung. Checked 2026-12-07 by a reviewer: a
      series deep-copies the caller's models per pattern and `_carry_into` writes values only.
- [ ] B5. Joint fits: build the rule A2(e) wrote down.
- [ ] B6. Foreign-model writers: check which flags they write (issue #722) and say what a
      `None` row is written as.
- [ ] Skill: the series and calibration rows.

### Part C: the surfaces, and retiring the old verbs

- [ ] C1. GUI server: `PATCH /api/params` takes the three values and the Plan tab's
      `set_aside` goes. The `.rxt` text takes D4(b)'s mark, brought to Yue with worked examples first. Its `fix` clause is a stage's
      `turn_off` and is not a parameter setting, so it is untouched.
- [ ] C2. GUI page: the three states per D5, with #2041's padlock commits carried over.
      Real-click browser checks, whole-window screenshots, dist rebuilt.
- [ ] C3. `hold` and `unhold` retire per D6 call 2. The call sites in tests (92 in 23 files
      on 2026-12-07), 11 example scripts and the guides move to `set_vary`.
- [ ] C4. The hold guide, tutorials and skill copies; `rietx skill --install . --copy`.
- [ ] C5. Close WP-2335 and PR #2041 per D7.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_params_surface.py
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

Part A is done when the NAC misuse tests pass, a stored pre-change project, history and bare
model each load and fit as before, and the fast selection is green with its count change
explained. The full suite runs once on part A's final tree, since the change can move a
measured number.

## References

- McCusker, Von Dreele, Cox, Louër & Scardi (1999), J. Appl. Cryst. 32, 36-50: the stage order.
- `2341-design/refine-flag-design.md`: the map, the survey and the options, 2026-12-06.
- WP-2335 and PR #2041: the measurement of the trap and the hold-based fix this replaces.
- WP-1435 (hold), WP-1208 (a plan replaces the flags), WP-2300 (`Declaration`), WP-1301
  (the package's per-stage hold).

## Handover log

- **2026-12-08 (renumbered and handed over, ghostshift runner)** — This plan was filed as
  WP-2340 on a branch that never reached `main`, and `main` gave 2340 to the strain-surface
  WP first. It is now WP-2341, the next number free on `main` and on every remote branch, and
  it goes to `main` on its own PR so a session can find it. Nothing in the design changed. Two
  decisions still wait on Yue, and both gate only part C: D4(b), how the `.rxt` text document
  marks a row left to the plan, and D5, how the GUI draws the three states. Parts A and B can
  start.
  - **Done.** PR #2087, branch `wp2341-refine-flag-rulings`, cut from `refine-flag-rulings` (4 commits,
    242 behind) and merged with `origin/main`. The file and its `2341-design/` and
    `2341-measure/` directories renamed, and every `WP-2340` and directory path inside the
    file rewritten. The bare "2340" in the 12-07 entry below is history and stays, as do the
    `FilePar.java:2340` source-line citations in `2341-design/`. Priority line and § For the
    maintainer updated to the rulings. WP-2335's `### Inherited` now says it closes into this
    WP under D7, and its Priority falls to P4. `docs/rulings.md` § Defaults and bounds gains
    two standing rulings from § Rulings, since each decides cases beyond this WP: a fix is
    never freed later (12-05, scoped "Imported only" on 12-07), and the package does not
    guess where an extra parameter joins a plan (D1).
  - **Gotchas.** The four plan commits keep their `WP-2340:` subjects (left unrewritten on
    the lead's instruction). The session-start hook credits a `WP-NNNN:` commit to whichever
    file holds that number, so until those commits leave its window it flags the
    strain-surface WP-2340 for a repair it does not owe.
  - **For the shift lead.** Memory note `refine-flag-design-open.md` names the old number and
    branch: repoint it to WP-2341 and branch `wp2341-refine-flag-rulings`.
  - **Review** (`/code-review high`, 8 findings, 5 applied). Task A10 rewritten to D1's
    ruling: the refusal test under a Rietveld, a magnetic and a custom plan, and no join rule
    to test (the 12-07 entry's "still to rewrite" is now done). The Priority line says only
    D6 call 2 was ruled. § Practice no longer contradicts its MAUD sentence. `late_join.py`'s
    docstring now says what it compares and what it cannot see, and its stage copies use
    `dataclasses.replace` (checked to build the same stages, so `late_join.txt` still
    matches). Declined: changing what `worst()` compares (rows missing from one run, DOF
    rows), since the recorded output would no longer match the script; and the stale
    pointers in `2341-design/refine-flag-design.md`, a dated copy of the 12-06 write-up.
  - **Next.** Yue rules D4(b) and D5 (§ For the maintainer); neither blocks part A. Part A
    starts with task A1.
- **2026-12-08 (D2's second half, decisions session; reconstructed post hoc)** — Commit
  `7d91f6d02` recorded Yue's "Imported only" ruling on D2's second half: a plan replaces
  flags that arrived from a file, and a fix set in rietx holds through any plan. It rewrote
  the D2 entry in § Rulings, the D2 brief and task B2 to match, and extended the 12-07 entry
  below (11 lines added, 7 removed, this file only). Task B2 now records where each setting
  came from. This entry exists because the commit is dated 2026-12-08 UTC, a day after the
  entry that names it. Open after it: D4(b), D5.
- **2026-12-07 (rulings recorded, decisions session)** — Yue ruled D1, D3 and D4 (§ Rulings).
  Recorded: clause 3, the tier note, tasks A4, A6, A8, A10 and C1 rewritten to match; the D1,
  D3 and D4 briefs marked ruled and kept. Still to rewrite when part A starts: A10's sentence
  on the nine `late_join.py` cases and the magnetic and custom-plan checks, since no join rule
  exists to test (keep the refusal test and the NAC misuse tests). The number 2340 is taken on
  `main` by #2062's strain-surface WP, so this file needs a new number before it lands. Open:
  D2, D5, D6 (confirm), D7. No code. Later the same day: D2 ruled faithful with one half
  open (§ Rulings); D7 and D6 call 2 ruled; D6's other five stand as settled. Open: D2's
  second half, D4(b), D5. D2's second half then ruled "Imported only". #2041 closed with
  a comment (2026-12-07). Open: D4(b), D5.
- **2026-12-07 (filed, planning session)** — no open WP owns this: WP-2335 owns the single
  fit's `set_vary` trap and its ruled fix was a hold, which the 2026-12-07 ruling replaces
  with a setting on the model that spans readers, series, joint fits and the GUI and changes
  the stored format. WP-2335 closes into this WP under D7.
  - **Done.** The 2026-12-06 write-up checked against `main` at `deeeaac4b` and copied to
    `2341-design/`. Yue ruled for the setting on the model. Two measurements run
    (§ Measurements). The plan written, reviewed by two clean agents, and revised.
  - **Changed by the measurement.** The session's first pick for D1 was "the plan's own
    stage, or else the last stage". The nine-case test showed the last stage fails when the
    extra is the cell, so the pick is now "own place".
  - **Blind check** (a `decision-check` agent, given evidence and options without the
    picks). Same option as the author on all six calls of D6. It added: `set_vary` keeps
    returning every path it changed; `set_vary`'s default stays `True`; `unhold` is how a
    floating-origin hold is withdrawn and `hold` refuses rigid-body rows; write-through is
    per DOF. It routed the old hold records to Yue as a stored-format change, now in D3.
  - **Critical review** (a fresh Opus agent, read-only, 12 findings, each checked against
    the tree before it was accepted). Four blockers, all taken:
    (1) a model saved alone carries no schema version, so "old flags read as `None`" could
    not fire: now D3;
    (2) part A alone was not green, because readers and loaders write `False` for an
    unflagged value: task A4 now neutralises every such writer in the same change, and B1
    no longer fixes displacement and transparency;
    (3) the derived-row section was wrong in places (rigid-body and moment flags are plain
    booleans, variables live on the refinement, x, y, z are tied rows that take no
    `set_vary` today): § Rows that have no `Parameter` rewritten;
    (4) the late-join test used "own place" as its own reference, and the registry's
    meta-test would have failed on the two magnetic presets: the table now uses the
    shipped-start consensus as reference, its limits are listed, and A6 places only rows a
    plan does not name.
    Gaps taken: the joint fit's rule moved ahead of the schema change (A2(e)); clause 9 on
    what a caller hears when a setting is outranked; the inventory of reads; the `None` arm
    on the history node; the warm re-fit gate; the trial-fit premise (A9); D4's two names;
    D2's escape hatch releasing a calibration; the warning option under D6 call 1.
    Not verified by either agent: WP-2335's "six of eight presets", bit-identical replay of
    old histories, and whether any derived basis has two DOFs sharing one source.
  - **Not done.** No code. The Q1-Q3 rulings and handover entries on PR #2041's branch are
    not on `main`; this file restates the rulings. Nothing was posted publicly and no PR
    was opened for this branch.
  - **Next.** Yue answers D1-D7 in a new session. Then part A starts at A1.
