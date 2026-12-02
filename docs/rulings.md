# Rulings register

This file lists the maintainer's standing rulings. A standing ruling decides cases beyond the
one it was given on. Read it whole before you settle a call or bring one to the maintainer.

The decision funnel (WP-2238) works in three steps:

1. A design rule ([DESIGN-RULES.md](DESIGN-RULES.md)), a CLAUDE.md or a ruling here may already
   decide the call. Then settle it on that ground and name the ground.
2. A trigger may send the call to the maintainer. The general triggers are in his own
   instructions file. The triggers this project adds are in § Triggers below.
3. Otherwise settle it. A fresh agent checks the batch blind, and he sees one checked call
   in ten. Each call a reviewer could have made the other way is listed under
   **Settled for you**.

A ruling about one WP's own options stays in that WP. When a ruling becomes a design rule or a
CLAUDE.md rule, its entry here moves to § Promoted as a one-line pointer.

Each entry gives the date, who ruled, his words, what the ruling covers and where it was
given. `tests/test_docs_consistency.py` checks that every quote appears in a file the entry
links. An entry given in a session and recorded nowhere else is marked (recorded here).

## Triggers

A call in one of these areas goes to the person named, even when the answer looks clear.
An area becomes a trigger after two of his reversals in it, or when he says so.

- **2026-11-16, Yue.** Thresholded verdicts over fit metrics or residuals. This covers an
  automatic action, warning, retry or summary line that fires on a tuned threshold. Three
  reversals made it a trigger (WP-2003, WP-1944, WP-2080). On the third he asked "would it
  not be more in keeping to notify the caller?" Expect a field, and the caller decides.
  Demoting such a verdict to a field does not go to him. A tally that no single pattern
  shows, such as a bound hit in 42 of 68 patterns, keeps its summary line. Source:
  [WP-2080](wp/2080-a-warm-fit-in-a-wrong-basin.md).
- **2026-11-06, Yue.** Visual design questions: colour, type, density, boxes, chips,
  affordances and layout, in the GUI, the manual and rietx.org. In the GUI rebuild he reviews
  whole screens beside the prototype at a review point. Small values are settled under
  `gui/STYLE.md` and the prototype and listed as settled, since he called single-value
  questions "litigating every small change to the old gui". Plot colours, mark styles and
  table layout in a GUI step were reversed twice each and are always brought, drawn in the
  step's real context. Source: [WP-2214](wp/2214-the-gui-rebuild-plan-and-inventory.md),
  [WP-2240](wp/2240-the-peaks-and-indexing-workflow.md).
- **2026-11-21, Yue.** Leaving out an affordance a sibling GUI panel has, such as a help box or
  a live preview, to keep a new panel simple. Two reversals on the Text tab (WP-2231). Bring
  the omission at the review point and name the sibling panel. (recorded here)
- **2026-11-22, Yue.** A tier-3 diagnostic code, automatic action or default row, and a
  tier-2 action, keep his dated approval. A tier-3 constant or suggestion row is approved by
  the generality judge's `holds`; any other verdict goes to him. A constant that sets a
  warning's or an action's threshold goes to him whatever the verdict. Source:
  [generality.md § The rule](milestones/generality.md#the-rule).
- **2026-11-04, Mike.** The magnetic path is Mike's: physics, defaults, diagnostics, names,
  reader output and magCIF reading. Since 2026-11-21 the distortion-mode work is his too
  ("let mike own the distortion modes work"). Yue keeps anything that reaches a
  non-magnetic fit, releases, stored formats and deletions. A question on either path goes
  to Mike on issue #1075. Source: [magnetic.md § Who decides](milestones/magnetic.md#who-decides).
- **2026-11-28, Yue.** Each new ambiguous-input case on a magnetic reader is Mike's to place,
  as a refusal or as one reading kept with a warning (Rule 1). On a non-magnetic reader each
  new case still goes to Yue. Whether distortion-mode readers count as magnetic was not said,
  so ask before applying it there. Given on issue #1836. (recorded here)
- **2026-11-21, Yue.** Turning a local wording note into a rule or a check. He withdrew one
  such rule: "program names isn't really a rule, it just felt weird there." A wording note
  applies where it was given; ask before widening it. A reported defect is different: its
  siblings are found and fixed. Source: [WP-2227](wp/2227-the-gui-shows-how-a-refine-ran.md).

## Delegations

Calls the maintainer has left to Claude. Each is settled, recorded in its WP as settled by
Claude, and listed under **Settled for you**.

- **2026-11-23, Yue.** API names, judged by Rules 4 and 5, with no weight on how many names a
  rename touches ("you make the calls"). It does not cover visual design or a preset named
  for an experiment. Source: [WP-2300](wp/2300-a-series-declares-each-parameter.md).
- **2026-11-27, Yue.** Speed-accuracy trades. The level is what the other programs deliver to
  their users; the esd is the unit an error is read in. Never invent a tighter bar and treat
  it as his. "rietx should strive for a level of accuracy sufficient for users rather than
  wasting compute." Now Rule 5, *Arithmetic accuracy*. Source:
  [WP-2317](wp/2317-a-large-cell-fits-as-fast-as-its-reflections-allow.md).
- **2026-11-22, Yue.** Changes to what a reader receives (printed results, reports,
  diagnostic text, result and report fields) are settled in their PR with a blind check. He
  reads the whole diff once per release. Source: [RELEASING.md](RELEASING.md) step 2.
- **2026-11-22, Yue.** A row settled by Claude under an explicit delegation of his counts as
  his approval: `approved_by` stays `"maintainer"` and its date is the settlement's. Source:
  [WP-2238](wp/2238-the-decision-funnel.md).
- **2026-11-29, Yue.** A search heuristic in indexing or structure solution closes on a
  benchmark of known answers, approved by the generality judge. Source:
  [generality.md § The rule](milestones/generality.md#the-rule).
- **2026-10-31, Yue.** Clear-cut pull requests may always be merged, in any of his
  repositories. Releases and tags stay his. (recorded here)

## Standing rulings

### Attention and what a reader receives

- **2026-10-23, Yue.** Attention is a cost. A number is a record field, and a diagnostic
  fires only where it tells one fit from another. Its level is the response the reader owes,
  and the default view prints by level. The caller may set a code's level, but never below an
  error. Source: [WP-2037 § Decisions](wp/2037-attention-is-a-cost.md).
- **2026-11-21, Yue.** "human attention is the most expensive resource in our workflow". A
  call that more thinking resolves cleanly is settled and not brought. Source:
  [WP-2238](wp/2238-the-decision-funnel.md).
- **2026-11-21, Yue.** "too much information is as bad as not enough. if everything is
  highlighted, nothing is." A removed verdict leaves its number in a field and prints nowhere
  new. Source: [WP-2238](wp/2238-the-decision-funnel.md).
- **2026-11-21, Yue.** "consider when your suggestions include adding more lines to any of
  our prose, and if that's the best way to achieve that aim." Try a check, a cap or a
  replacement first. Text a step needs lives where only that step reads it. Source:
  [WP-2238](wp/2238-the-decision-funnel.md).
- **2026-11-04, Yue.** A warning read off the residual that suggests an opt-in correction is
  removed. Findability means documentation, with the skill row "as concise as possible". On
  2026-11-22 `AIR_SCATTER_UNDECLARED` and its siblings went the same way. Source:
  [WP-1944](wp/1944-the-structural-plan-frees-extinction-only-where-declared.md).
- **2026-11-17, Yue.** A statistic that is never quiet on real patterns runs on demand. It is
  not an always-printed row and carries no verdict band. Source:
  [WP-2053](wp/2053-a-split-site-the-data-cannot-tell-says-so.md).
- **2026-11-30, Yue.** The agent skill states directions without the evidence behind them:
  "Can't we just put the directions in the skill without loads of unused supporting
  evidence". Source: [WP-2008](wp/2008-the-skill-read-against-the-table.md).

### Defaults and bounds

- **2026-10-20, Yue.** A default bound that only backstops a degeneracy is removed, and the
  fit reports the degeneracy instead: "Shouldn't we not limit, but loudly report
  degeneracies?" Source: [the 2002 batch rulings](wp/2002-batch/rulings.md).
- **2026-10-21, Yue.** "No need to bound these values. I would like callers to set the bounds
  themselves." A default tested on one family belongs in an opt-in set, which waits until a
  demotion needs it (parked 2026-11-22). Source:
  [WP-2020](wp/2020-opt-in-sets-of-bounds-and-defaults-per-scenario.md).
- **2026-11-03, Yue.** Where the package must choose a default, it keeps one and leaves the
  alternatives to the caller: "carry by default, but let people set options". The row names
  the programs that dissent. Source: [the 2003 batch](wp/2003-batch/batch.md).
- **2026-11-19, Yue.** A newly freed parameter is a cold start and runs the staged plan: "yes,
  default to staged if a new parameter is released, it is a cold start". A re-fit of a model
  already converged runs one stage. The user can see which ran. Source:
  [WP-2224](wp/2224-a-refit-of-a-converged-model-runs-one-stage.md).
- **2026-10-23, Yue.** Accuracy comes first: "physics and best practice take precedence over
  our existing workflows". A shipped test or workflow is no reason to keep a choice; a proof
  from physics is. Where practice differs, report its number beside the accurate one.
  Source: [WP-2002](wp/2002-the-single-fit-actions.md).

### Names and stored files

- **2026-11-09, Yue.** Atoms are named by label: "labels for everything, and make sure
  they're unique". Paths, restraints and trajectories key on the label. Duplicate labels are
  refused. Source: [WP-2121](wp/2121-a-restraint-follows-its-atoms-through-an-edit.md).
- **2026-11-23, Yue.** A break is a rename whose old name raises naming the new one: "Rename,
  with refusal". Since 2026-10-28 a rename lands once, in one release. Source:
  [WP-2300](wp/2300-a-series-declares-each-parameter.md),
  [WP-2062](wp/2062-pawley-is-the-structure-free-default.md).
- **2026-11-03, Yue.** "old files must always open". A document an older release wrote
  loads, with a diagnostic naming what was skipped. Only a new write is refused. One
  exception was approved on 2026-11-19: a phase saved under schema 0.61 whose distortion
  modes contradict its parent cell fails to open. Whether that is a precedent was not said.
  Source: [WP-2031](wp/2031-a-history-log-holds-one-tree.md),
  [WP-1419](wp/1419-a-child-structure-refined-on-its-mode-amplitudes.md).

### Data and privacy

- **2026-11-30, Yue.** Nothing that identifies an unpublished experiment goes public, nor a
  result from it. Names, file names and refined values at their reported precision stay
  out. Times, ratios and counts may go. Public means commits, files, PR and issue text, the
  wheel and notifications. History is not rewritten for it. The data's owner may waive it.
  `.claude/hooks/private_terms.py` refuses a push carrying a listed term. (recorded here)
- **2026-11-09, Yue.** "many users fit humps". Work that speeds or hardens a hump fit stays on
  the roadmap. Source:
  [WP-2116](wp/2116-an-extra-components-columns-cost-no-bragg-evaluation.md).

### Process

- **2026-11-27, Yue.** Every change to [DESIGN-RULES.md](DESIGN-RULES.md) is reviewed by a
  fresh agent before push. It gets the diff and his words, never the drafter's reasoning.
  (recorded here)
- **2026-11-22, Yue.** An audit row's `approved` date is the approval of that row's own choice.
  A ruling on a neighbouring thing does not date it. Where Claude settled part of a choice,
  the date waits for his approval of the PR. (recorded here)
- **2026-10-29, Yue.** A contributor's PR may claim a WP, add a handover entry, tick tasks,
  move `Status:` and record its decisions. Closing the WP stays the maintainer's. Source:
  [/pr-review](../.claude/skills/pr-review/SKILL.md).
- **2026-10-12, Yue.** A release cut waits for its remaining work and for nothing else.
  Source: [WP-1954](wp/1954-cut-1-8-0.md).
- **2026-11-03, Yue.** Symmetry moves from spglib to moyopy "for everything at some point". New
  symmetry code reads moyopy. Source: [WP-1452](wp/1452-spglib-to-moyo.md).

### Rulebooks that hold their own rulings

These files carry his rulings in their own text, and they are the authority there.

- The audit's tiers and evidence: [generality.md § The rule](milestones/generality.md#the-rule)
  (numerical settings, rare features, the seven programs, the `caller` class, solver
  constants, family relatedness).
- The GUI: `gui/STYLE.md`, each rule tagged with his ruling and date, and
  [gui-overhaul.md § The rebuild](milestones/gui-overhaul.md#the-rebuild) (autosave, caveats
  shown beside Adopt and never gating it, the prototype as the ruling for every visible
  difference).
- Series: [series.md § The rules](milestones/series.md#the-rules) and § Ruled after the open.
- Parametric refinement: [parametric.md § Scope](milestones/parametric.md#scope) (machinery
  for expert users on rietx's own terms, never TOPAS parity).
- The magnetic and distortion-mode paths: Mike's rulings, marked "Ruled by Mike" on issue
  #1075 and in each WP.

## Promoted

Rulings that are now design rules or CLAUDE.md rules. The rule's text is the authority.

- 2026-10-18 and 2026-10-19: the package computes and the caller decides; the unanimity gate;
  a pick on a ranking only through a pick verb or a unanimous margin. Rule 1.
- 2026-10-27 and 2026-11-01: the validation record is for developers, and no surface an agent
  reads while choosing carries a verdict; unused, sealed and development data. Rule 2.
- 2026-10-31: "independent measurement" and "reference value" replace "referent". Rule 2.
- 2026-11-04: one program's keyword is not the field's term, and rietx takes no alias for
  one. Rule 5, *Conflicts*.
- 2026-11-05 and 2026-11-27: Pawley leads structure-free fitting; Le Bail follows the
  established programs. Rule 5, *Structure-free fitting*.
- 2026-11-19 to 2026-11-27: arithmetic accuracy sufficient for users, judged by the other
  programs, read in esd. Rule 5, *Arithmetic accuracy*.
- 2026-11-21: an input that leaves a choice open is surfaced, never settled by which reading
  most files mean. Rule 1.
- 2026-11-27: a convention found wrong is changed everywhere in one change. Rule 5,
  *Convention*.
- 2026-10-18: every heuristic has a row in `rietx._audit`. Root CLAUDE.md § Invariants.
- 2026-11-01: a value that is not a measurement is the caller's. Root CLAUDE.md § Invariants.
- 2026-11-03: neither an Rwp fence nor a first-rung budget acts by default in a series. Root
  CLAUDE.md § Data flow.
- 2026-11-13: a σ ≤ 0 is no weight and leaves the fit, because practitioners rarely check
  weights and the package must not invent a σ. Root CLAUDE.md § Invariants.
