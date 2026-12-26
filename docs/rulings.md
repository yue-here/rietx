# Rulings register

This file lists the maintainer's standing rulings. A standing ruling decides cases beyond the
one it was given on. Read it whole before you settle a call or bring one to the maintainer.

The decision funnel (WP-2238):

1. A design rule ([DESIGN-RULES.md](DESIGN-RULES.md)), a CLAUDE.md or a ruling here may already
   decide the call. Then settle it on that ground and name the ground.
2. A trigger may send the call to the maintainer. The general triggers are in his own
   instructions file, this project's in § Triggers below.
3. Otherwise settle it. The `decision-check` agent checks the batch blind: give it each
   call's evidence and options, never your pick. Where that type is not registered, a
   general-purpose Opus agent follows `.claude/agents/decision-check.md`. Where the two picks
   differ, the checker's reason decides. A fact the author missed, such as a stale premise,
   a ruling or a trigger, makes the author adopt the checker's pick and record both. Picks
   that differ only in judgement go to him. He sees one checked call in ten. Each call a reviewer could have made the other way is listed under
   **Settled for you**, with the options the check weighed.

A ruling about one WP's own options stays in that WP. When a ruling becomes a design rule or a
CLAUDE.md rule, its entry here moves to § Promoted as a one-line pointer.

Each entry gives the date, who ruled, his words, what the ruling covers and where it was
given. `tests/test_docs_consistency.py` checks that every quote appears in a file the entry
links. An entry given in a session and recorded nowhere else is marked (recorded here).

## Triggers

A call in one of these areas goes to the person named, even when the answer looks clear.
An area becomes a trigger after two of his reversals in it, or when he says so.

- **2026-11-16, Yue.** Thresholded verdicts over fit metrics or residuals. This covers an
  automatic action, warning, retry or summary line that fires on a tuned threshold. On his
  third reversal in the area (WP-2003, WP-1944, WP-2080) he asked "would it not be more in
  keeping to notify the caller?" Expect a field, and the caller decides. A tally that no
  single pattern shows, such as a bound hit in 42 of 68 patterns, keeps its summary line (his
  ruling of 2026-11-03). Demoting such a verdict to a field is not brought. Source: [WP-2080](wp/2080-a-warm-fit-in-a-wrong-basin.md),
  [WP-2238](wp/2238-the-decision-funnel.md).
- **2026-11-06, Yue.** Visual design questions: colour, type, density, boxes, chips,
  affordances and layout, in the GUI, the manual and rietx.org. In the GUI rebuild he reviews
  whole screens beside the prototype at a review point. Small values are settled under
  `gui/STYLE.md` and the prototype and listed as settled, since he called single-value
  questions "litigating every small change to the old gui". Plot colours, mark styles
  and GUI table layout are always brought, drawn in the step's real context. Source:
  [WP-2214](wp/2214-the-gui-rebuild-plan-and-inventory.md),
  [WP-2218](wp/2218-hand-fitting-and-the-other-graphs.md),
  [WP-2240](wp/2240-the-peaks-and-indexing-workflow.md).
- **2026-11-21, Yue.** Leaving out an affordance a sibling GUI panel has, such as a help box or
  a live preview, to keep a new panel simple. Two reversals on the Text tab. Bring the
  omission at the review point and name the sibling panel. Source:
  [WP-2231](wp/2231-the-plan-and-text-tabs.md).
- **2026-11-22, Yue.** A tier-3 row or a tier-2 action in the audit table: which ones keep his
  dated approval, and which the generality judge approves, is
  [generality.md § The rule](milestones/generality.md#the-rule) and CONTRIBUTING.md § A
  heuristic needs its tier. Source: [WP-2238](wp/2238-the-decision-funnel.md).
- **2026-11-04, Mike.** The magnetic path is Mike's: physics, defaults, diagnostics, names,
  reader output and magCIF reading. Since 2026-11-21 he holds the distortion-mode work too
  ("let mike own the distortion modes work"). On both paths a `rietx._audit` row's dated
  `approved` and tier are his, even a row his own PR adds: distortion modes since 2026-12-03
  ("B: Mike decides", #1916), magnetic since 2026-12-20 ("mike signs off magnetic", #2335).
  Since 2026-11-28 (#1836) a new ambiguous-input case on a magnetic reader is his (Rule 1).
  Ask before counting distortion-mode readers as magnetic. Yue keeps anything that reaches a non-magnetic fit, releases, stored
  formats and deletions. Questions go to Mike on #1075. Source:
  [magnetic.md § Who decides](milestones/magnetic.md#who-decides).
- **2026-12-22, Yue.** A new ambiguous-input case on a non-magnetic reader, his since
  2026-11-28, is narrowed: "settle the ones you can and narrow the ruling". A PR settles a
  refusal itself, with a blind check, when main could not read that file before and the
  error names the fix. Still his: a reader that picks a reading, one that sets a
  default, and a refusal of a file main reads today. Source:
  [WP-2006](wp/2006-readers-crystallography-gui-and-the-dead-surface.md).
- **2026-12-09, Yue.** Time-of-flight calls go to Mike: "Send future time of flight calls to
  Mike." A question goes on its issue, or on #1075 where it has none. Since 2026-12-11 the
  dated `approved` on a time-of-flight `rietx._audit` row is his too ("mike approves", PR
  #2018). Source: [WP-2328](wp/2328-the-tof-bank-fit-t2-t3-follow-ups.md).
- **2026-12-15, Yue.** Indexing calls go to Mike: "give Mike his indexing calls". That covers
  `src/rietx/indexing/`, `index_pattern`'s defaults and validation fit (PR #1472).
  On 2026-12-16, asked what he keeps on Mike's areas, he set no terms: "decisions on
  distortion modes, time of flight, and indexing can go to him". His general triggers still
  apply: Claude's reading. (recorded here)
- **2026-11-22, Yue.** He withdrew a rule a session had made of his wording note: "program
  names isn't really a rule, it just felt weird there." A ruling of his applies to the case it
  was given for, and widening one goes to him. On 2026-12-02 he reversed a second one: sessions
  had widened his API-naming delegation (§ Delegations) to every name. A reported defect is
  different: its siblings are found and fixed. Source: [WP-2227](wp/2227-the-gui-shows-how-a-refine-ran.md),
  [WP-2238](wp/2238-the-decision-funnel.md).

## Delegations

Calls the maintainer has left to Claude. Each is settled, recorded in its WP as settled by
Claude, and listed under **Settled for you**.

- **2026-11-23, Yue.** The names of the series declarations and the rest of the joint call,
  judged by Rules 4 and 5, with no weight on how many names a rename touches ("you make the
  calls"). On 2026-12-02 he confirmed it covers only these names. Any other public API name
  with no standard term goes to him. Source: [WP-2300](wp/2300-a-series-declares-each-parameter.md),
  [WP-2305](wp/2305-the-joint-call-speaks-of-patterns.md).
- **2026-12-12, Yue.** Calls that concern Le Bail alone: "Your call on all le bail stuff". It is
  deprioritised and stays supported. Removing it is his. (recorded here)
- **2026-11-22, Yue.** Changes to what a reader receives (printed results, reports,
  diagnostic text, result and report fields) are settled in their PR with a blind check. He
  reads the whole diff once per release. Source: [RELEASING.md](RELEASING.md) step 2.
- **2026-11-22, Yue.** A row settled by Claude under an explicit delegation of his counts as
  his approval: `approved_by` stays `"maintainer"` and its date is the settlement's.
  [WP-2238](wp/2238-the-decision-funnel.md).
- **2026-12-26, Yue.** Which values a TOPAS `.inp` states that rietx refuses when it cannot
  read them: "Use your best judgment based on anticipating what callers would need." Settled by
  Claude under it: a stated value the model uses is refused in any form, and one error lists
  all of a file's. A value no model uses warns. Source:
  [WP-1455](wp/1455-a-topas-tchz-profile-reads-in.md).
- **2026-10-31, Yue.** Clear-cut pull requests may always be merged. Releases and tags stay
  his. (recorded here)

## Standing rulings

### Attention and what a reader receives

- **2026-10-23, Yue.** Attention is a cost. A number is a record field, and a diagnostic
  fires only where it tells one fit from another. Its level is the response the reader owes,
  and the default view prints by level. The caller may set a code's level. Source: [WP-2037 § Decisions](wp/2037-attention-is-a-cost.md).
- **2026-11-21, Yue.** "human attention is the most expensive resource in our workflow". A
  call that more thinking resolves cleanly is settled and not brought. "too much information
  is as bad as not enough. if everything is highlighted, nothing is." A removed verdict
  leaves its number in a field and prints nowhere new. "consider when your suggestions
  include adding more lines to any of our prose, and if that's the best way to achieve that
  aim." Try a check, a cap or a replacement first. Text a step needs lives where only that
  step reads it. Source: [WP-2238](wp/2238-the-decision-funnel.md).
- **2026-11-04, Yue.** A warning read off the residual that suggests an opt-in correction is
  removed. Findability means documentation, with the skill row "as concise as possible".
  12-23: "Drop both" (two suggestions). Sources:
  [WP-1944](wp/1944-the-structural-plan-frees-extinction-only-where-declared.md),
  [WP-2004](wp/2004-the-fitreport-reasons-for-the-caller.md).
- **2026-12-22, Yue.** "A believable value is more important than a better fit. If we're not
  clear about whether or not we should free other things, then I think we just drop that
  information." `Refinement.summary()` no longer counts parameters worth freeing
  (replaces WP-2350's ruling of 2026-12-09). Source: [WP-2350](wp/2350-the-audit-rows-2002-handed-to-nobody.md).
- **2026-12-22, Yue.** No print, exit status or GUI badge picks one cell or extinction
  class: "remove it". A caller may still ask with `best_or_none()`. Source:
  [WP-2007](wp/2007-indexing-codes-constants-and-gates.md).
- **2026-12-10, Yue.** The agent skill states directions without the evidence behind them:
  "Can't we just put the directions in the skill without loads of unused supporting
  evidence" (11-30). It gives a few strong general guidelines, and removing beats adding: "as
  agentic reasoning becomes stronger, we won't have to hold its hand as much" (12-09). The first
  is that an agent asks whether a parameter is physically meaningful. An agent stops "once
  the fit is good enough to answer the question the experiment was designed to ask". Neutron
  and series rows have their own files: "the core refinement concepts are in
  the main skill". Source: [WP-2008](wp/2008-the-skill-read-against-the-table.md).

### Defaults and bounds

- **2026-10-21, Yue.** A default bound that only backstops a degeneracy is removed, and the
  fit reports the degeneracy: "Shouldn't we not limit, but loudly report degeneracies?"
  (10-20). "No need to bound these values. I would like callers to set the bounds
  themselves." A default tested on one family belongs in an opt-in set, which waits until a
  demotion needs it (parked 2026-11-22). Source:
  [the 2002 batch rulings](wp/2002-batch/rulings.md),
  [WP-2020](wp/2020-opt-in-sets-of-bounds-and-defaults-per-scenario.md).
- **2026-11-19, Yue.** A newly freed parameter is a cold start and runs the staged plan: "yes,
  default to staged if a new parameter is released, it is a cold start". A re-fit of a model
  already converged runs one stage. The user can see which ran. Source:
  [WP-2224](wp/2224-a-refit-of-a-converged-model-runs-one-stage.md).
- **2026-10-23, Yue.** Accuracy comes first: "physics and best practice take precedence over
  our existing workflows". A shipped test or workflow is no reason to keep a choice; a proof
  from physics is. Source: [WP-2002](wp/2002-the-single-fit-actions.md).
- **2026-12-07, Yue.** A Rietveld plan that refines the profile refines each phase's scale
  with it: "By intent, it's not really possible to refine the profile in rietveld properly
  without including the scale." Source: [WP-2320](wp/2320-broadened-peaks-standing-in-for-a-flat-background-read-as-seen.md).
- **2026-12-05, Yue.** A parameter a person or an agent fixed is never freed later by the
  package: "if something is fixed by a user, a human or a machine, they wouldn't expect it to
  be later freed". On 2026-12-07 he scoped it for files: a plan replaces flags that came from
  a file ("Imported only"), and a fix set in rietx holds through any plan. On 2026-12-06 he
  had applied it to a loaded calibration: "Clearly, we should hold them on load. Otherwise,
  why would we even do a calibration?" Source:
  [WP-2341](wp/2341-a-parameter-is-refined-fixed-or-left-to-the-plan.md).

### Names and stored files

- **2026-11-09, Yue.** Atoms are named by label: "labels for everything, and make sure
  they're unique". Restraints and series trajectories key on the label, and duplicate labels
  are refused. Parameter dot-paths key on it too (ruled 2026-12-02, WP-2140 § Findings). Source:
  [WP-2121](wp/2121-a-restraint-follows-its-atoms-through-an-edit.md),
  [WP-2140](wp/2140-every-atom-is-named-by-its-unique-label.md).
- **2026-11-23, Yue.** A break is a rename whose old name raises naming the new one: "Rename,
  with refusal", given on the joint fit's `hist.` prefix. Since 2026-10-28 a rename lands
  once, in one release. Source:
  [WP-2300](wp/2300-a-series-declares-each-parameter.md),
  [WP-2062](wp/2062-pawley-is-the-structure-free-default.md).
- **2026-11-03, Yue.** "old files must always open". A document an older release wrote
  loads, with a diagnostic naming what was skipped. Only a new write is refused. One
  exception was approved on 2026-11-19: a phase saved under schema 0.61 whose distortion
  modes contradict its parent cell fails to open. Whether that is a precedent was not said.
  Source: [WP-2031](wp/2031-a-history-log-holds-one-tree.md),
  [WP-1419](wp/1419-a-child-structure-refined-on-its-mode-amplitudes.md).
- **2026-12-08, Yue.** A project, its history file and an `.rxt` document may store `"auto"`
  for the closing stage's window (PR #1854): "Accept both". A project 1.13 wrote keeps the
  `null` it stored, and opening it rewrites nothing. Source:
  [WP-1343](wp/1343-the-moment-pays-for-the-width.md).
- **2026-12-22, Yue.** A CIF without a cell value its symmetry fixes is read with that value,
  and the reader says so: "Fill it in". A value written `?` or `.` too: "Yes, same way". That
  narrows the morning's refusal of a null cell length (PR #2240) to one symmetry leaves free.
  A bare R symbol without its angles does not settle it, so that file stays refused.
  Source: [WP-1933](wp/1933-the-cif-module-beyond-the-structure-block.md).

- **2026-12-24, Yue.** Going back in the history is "fully restoring the previous state", as in
  general software. "I'm not 100% though, since this is new territory for xrd". So a step stores
  its excluded regions, and going back restores its settings. Source: [WP-1990](wp/1990-the-correlation-matrix-reaches-the-result.md).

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

- **2026-12-26, Yue.** The refusal of a tilted linear body, accepted on 2026-11-17 (#1386), goes:
  "remove it". PR #2627 for [WP-1816](wp/1816-a-body-keeps-its-declared-bonds.md) removes it.
  (recorded here)
- **2026-12-26, Yue.** The look of the phase header in PR #2625 is approved: "Sounds good". It
  is for [WP-2221](wp/2221-a-group-with-no-tabulated-type-reaches-the-report.md).
  (recorded here)
- **2026-12-22, Yue.** "the agent should use its judgement, including reading/searching when
  needed, to resolve questions like this", thinking through the experiment. Source:
  [WP-2003](wp/2003-the-chain-actions.md).
- **2026-12-22, Yue.** Blind checks and code reviews stay as they are: "I lean to a".
  Recount their yield at a model update ([WP-2413](wp/2413-the-merge-path-at-agent-volume.md)).
- **2026-12-16, Yue.** The root `CLAUDE.md` keeps its rules, and none moves to a core or
  folder rulebook: "Leave it". The question re-opens only on new evidence about how a moved
  rule reaches a subagent. Source:
  [practice.md](practice.md#an-instruction-file-every-agent-session-loads).
- **2026-12-08, Yue.** A call whose brief rates it minor never amends
  [DESIGN-RULES.md](DESIGN-RULES.md): "things of minor importance should definitely not change
  our core design rules". Where only an amendment admits an option, the option that leaves
  the rules alone is taken, and funnel step 1 settles the call on this ruling. Source:
  [WP-2308](wp/2308-the-extinction-symbols-against-published-space-groups.md).
- **2026-11-27, Yue.** Every change to [DESIGN-RULES.md](DESIGN-RULES.md) is reviewed by a
  fresh agent before push. It gets the diff and his words, never the drafter's reasoning.
  (recorded here)
- **2026-11-22, Yue.** An audit row's `approved` date is the approval of that row's own choice.
  A ruling on a neighbouring thing does not date it. Where Claude settled part of a choice,
  the date waits for his approval of the PR. (recorded here)
- **2026-11-03, Yue.** Symmetry moves from spglib to moyopy "for everything at some point". Source: [WP-1452](wp/1452-spglib-to-moyo.md).

### Rulebooks that hold their own rulings

These files carry his rulings and are the authority.

- The audit's tiers and evidence: [generality.md § The rule](milestones/generality.md#the-rule)
  (numerical settings, rare features, the seven programs, the indexing programs, the `caller` class, solver
  constants, family relatedness).
- The GUI: `gui/STYLE.md`, each rule tagged with his ruling and date, and
  [gui-overhaul.md § The rebuild](milestones/gui-overhaul.md#the-rebuild) (autosave, caveats
  shown beside Adopt and never gating it, the prototype as the ruling for every visible
  difference). What reading a file changed shows where it is chosen and in Report
  (2026-12-23, [WP-1933](wp/1933-the-cif-module-beyond-the-structure-block.md)).
- Series: [series.md § The rules](milestones/series.md#the-rules) and § Ruled after the open.
- Parametric refinement: [parametric.md § Scope](milestones/parametric.md#scope) (machinery
  for expert users on rietx's own terms, never TOPAS parity).
- Agent access: [agent-access.md](milestones/agent-access.md#the-rules).
- Outside PRs: [/pr-review](../.claude/skills/pr-review/SKILL.md) (a contributor's WP
  bookkeeping, unbatched reviews, titles the reviewer fixes, triage
  order, the slow suite after merging).
- The magnetic and distortion-mode paths: Mike's rulings, marked "Ruled by Mike" on issue
  #1075 and in each WP.

## Promoted

Rulings that are now design rules or CLAUDE.md rules. The rule's text is the authority.

- 2026-10-18 and 2026-10-19: the package computes and the caller decides; the unanimity gate;
  when a ranking may be picked from. Rule 1.
- 2026-10-27 and 2026-11-01: the validation record is for developers; unused, sealed and
  development data. Rule 2.
- 2026-10-31: "reference value" and "independent measurement". Rule 2.
- 2026-11-04: one program's keyword is not the field's term. Rule 5, *Conflicts*.
- 2026-11-05 and 2026-11-27: Pawley leads structure-free fitting; Le Bail follows the
  established programs. Rule 5, *Structure-free fitting*.
- 2026-11-19 to 2026-11-27: arithmetic accuracy sufficient for users. Rule 5, *Arithmetic accuracy*.
- 2026-11-21 and 2026-12-20 for a CIF (WP-1452): an input that leaves a choice open is
  surfaced. Rule 1.
- 2026-11-27: a wrong convention is changed everywhere at once. Rule 5, *Convention*.
- 2026-10-18: every heuristic has a row in `rietx._audit`. Root CLAUDE.md § Invariants.
- 2026-12-07: a refine request the plan cannot honour is refused (WP-2341). Root CLAUDE.md, *The refine setting*.
- 2026-11-01: a value that is not a measurement is the caller's. Root CLAUDE.md § Invariants.
- 2026-11-03: neither an Rwp fence nor a first-rung budget acts by default in a series. Root
  CLAUDE.md § Data flow.
- 2026-11-13: a σ ≤ 0 is no weight and leaves the fit. Root CLAUDE.md § Invariants.
