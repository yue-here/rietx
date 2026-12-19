# Rulings register

This file lists the maintainer's standing rulings. A standing ruling decides cases beyond the
one it was given on. Read it whole before you settle a call or bring one to the maintainer.

The decision funnel (WP-2238) works in three steps:

1. A design rule ([DESIGN-RULES.md](DESIGN-RULES.md)), a CLAUDE.md or a ruling here may already
   decide the call. Then settle it on that ground and name the ground.
2. A trigger may send the call to the maintainer. The general triggers are in his own
   instructions file. The triggers this project adds are in § Triggers below.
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
An area becomes a trigger after two of his reversals in it, or when he says so. Claude's
log of the reversals is kept outside the repo; the trigger each one makes is written here.

- **2026-11-16, Yue.** Thresholded verdicts over fit metrics or residuals. This covers an
  automatic action, warning, retry or summary line that fires on a tuned threshold. It
  became a trigger under the two-reversals rule after his third reversal in the area
  (WP-2003, WP-1944, WP-2080). On the third he asked "would it not be more in keeping to
  notify the caller?" Expect a field, and the caller decides. A tally that no single
  pattern shows, such as a bound hit in 42 of 68 patterns, keeps its summary line (his
  ruling of 2026-11-03). Demoting such a verdict to a field is not brought: Claude's plan,
  WP-2238 part 1. Source: [WP-2080](wp/2080-a-warm-fit-in-a-wrong-basin.md),
  [WP-2238](wp/2238-the-decision-funnel.md).
- **2026-11-06, Yue.** Visual design questions: colour, type, density, boxes, chips,
  affordances and layout, in the GUI, the manual and rietx.org. In the GUI rebuild he reviews
  whole screens beside the prototype at a review point. Small values are settled under
  `gui/STYLE.md` and the prototype and listed as settled, since he called single-value
  questions "litigating every small change to the old gui". Plot colours and mark styles in
  a GUI step were reversed twice (WP-2218, WP-2240) and GUI table layout once (WP-2240).
  Those are always brought, drawn in the step's real context. The 2026-11-06 instruction
  itself was given in a session. Source:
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
  ("let mike own the distortion modes work"), and since 2026-12-03 (PR
  #1916) the dated `approved` and the tier on its `rietx._audit` rows, even on a row his own
  PR adds ("B: Mike decides"). On 2026-11-28 (#1836) Yue added each new ambiguous-input case on a magnetic reader, refused or kept with a warning
  (Rule 1). A non-magnetic reader's case still goes to Yue. Ask before counting
  distortion-mode readers as magnetic. Yue keeps anything that reaches a non-magnetic fit,
  releases, stored formats and deletions. A question on either path goes to Mike on issue
  #1075. Source: [magnetic.md § Who decides](milestones/magnetic.md#who-decides).
- **2026-12-09, Yue.** Time-of-flight calls go to Mike: "Send future time of flight calls to
  Mike." A question goes on its issue, or on #1075 where it has none. Since 2026-12-11 the
  dated `approved` on a time-of-flight `rietx._audit` row is his too ("mike approves", PR
  #2018). Source: [WP-2328](wp/2328-the-tof-bank-fit-t2-t3-follow-ups.md).
- **2026-12-15, Yue.** Indexing calls go to Mike: "give Mike his indexing calls". That covers
  `src/rietx/indexing/`, `index_pattern`'s defaults and validation fit (PR #1472).
  (recorded here)
- **2026-12-16, Yue.** Asked what he keeps on those three areas, he set no terms: "decisions on
  distortion modes, time of flight, and indexing can go to him". His general triggers, such
  as a release or a stored format, still apply: Claude's reading. (recorded here)
- **2026-11-22, Yue.** He withdrew a rule a session had made of his wording note: "program
  names isn't really a rule, it just felt weird there." A wording note applies where it was
  given. Widening one is reading into his words a meaning they do not state, which his own
  instructions already send to him. A reported defect is different: its siblings are found
  and fixed. A second reversal in the same area came on 2026-12-02: sessions had widened
  his API-naming delegation (§ Delegations) to every name, and he kept it to the names it
  was given for. So a ruling of his applies to the case it was given for, and widening one
  goes to him. Source: [WP-2227](wp/2227-the-gui-shows-how-a-refine-ran.md),
  [WP-2238](wp/2238-the-decision-funnel.md).

## Delegations

Calls the maintainer has left to Claude. Each is settled, recorded in its WP as settled by
Claude, and listed under **Settled for you**.

- **2026-11-23, Yue.** The names of the series declarations and the rest of the joint call,
  judged by Rules 4 and 5, with no weight on how many names a rename touches ("you make the
  calls"). On 2026-12-02 he confirmed it covers only these names. Any other public API name
  with no standard term goes to him, under his own trigger for names on the main user
  surface. Source: [WP-2300](wp/2300-a-series-declares-each-parameter.md),
  [WP-2305](wp/2305-the-joint-call-speaks-of-patterns.md).
- **2026-12-12, Yue.** Calls that concern Le Bail alone: "Your call on all le bail stuff". It is
  deprioritised and stays supported. Removing it is his. (recorded here)
- **2026-11-22, Yue.** Changes to what a reader receives (printed results, reports,
  diagnostic text, result and report fields) are settled in their PR with a blind check. He
  reads the whole diff once per release. Source: [RELEASING.md](RELEASING.md) step 2.
- **2026-11-22, Yue.** A row settled by Claude under an explicit delegation of his counts as
  his approval: `approved_by` stays `"maintainer"` and its date is the settlement's. Source:
  [WP-2238](wp/2238-the-decision-funnel.md).
- **2026-10-31, Yue.** Clear-cut pull requests may always be merged. Releases and tags stay
  his. (recorded here)
- Speed-accuracy trades (2026-11-27) and the audit's approvals by the generality judge
  (2026-11-22, 2026-11-29) are written as rules: Rule 5, *Arithmetic accuracy*, and
  [generality.md § The rule](milestones/generality.md#the-rule).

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
  Source:
  [WP-1944](wp/1944-the-structural-plan-frees-extinction-only-where-declared.md).
- **2026-11-30, Yue.** The agent skill states directions without the evidence behind them:
  "Can't we just put the directions in the skill without loads of unused supporting
  evidence". Source: [WP-2008](wp/2008-the-skill-read-against-the-table.md).
- **2026-12-09, Yue.** The skill gives a few strong general guidelines, and removing beats
  adding: "as agentic reasoning becomes stronger, we won't have to hold its hand as much". The
  first guideline is that an agent asks whether a parameter is physically meaningful. Source:
  [WP-2008](wp/2008-the-skill-read-against-the-table.md).
- **2026-12-10, Yue.** An agent stops "once the fit is good enough to answer the question the
  experiment was designed to ask". Neutron guidance goes to its own skill file, because many
  people never use neutron data. So does series work: "the core refinement concepts are in the
  main skill", and an agent opens the other files for advanced work. Source: [WP-2008](wp/2008-the-skill-read-against-the-table.md).

### Defaults and bounds

- **2026-10-20, Yue.** A default bound that only backstops a degeneracy is removed, and the
  fit reports the degeneracy instead: "Shouldn't we not limit, but loudly report
  degeneracies?" Source: [the 2002 batch rulings](wp/2002-batch/rulings.md).
- **2026-10-21, Yue.** "No need to bound these values. I would like callers to set the bounds
  themselves." A default tested on one family belongs in an opt-in set, which waits until a
  demotion needs it (parked 2026-11-22). Source:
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
  without including the scale." Given on `profile_only`, which froze the scale in Rietveld
  mode. Source: [WP-2320](wp/2320-broadened-peaks-standing-in-for-a-flat-background-read-as-seen.md).

- **2026-12-05, Yue.** A parameter a person or an agent fixed is never freed later by the
  package: "if something is fixed by a user, a human or a machine, they wouldn't expect it to
  be later freed". On 2026-12-07 he scoped it for files: a plan replaces flags that came from
  a file ("Imported only"), and a fix set in rietx holds through any plan. Source:
  [WP-2341](wp/2341-a-parameter-is-refined-fixed-or-left-to-the-plan.md).
- **2026-12-07, Yue.** The package does not guess where an extra parameter joins a plan: "if
  people want different parameters in a plan, they should make a new plan rather than us
  assuming for them where freeing that parameter goes". A request the plan cannot honour is
  refused, naming the fix. Source:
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
  `null` it stored, and opening it rewrites nothing. No archive of `.rex` projects exists, so
  the [compatibility chapter](docs/reference/compatibility.md) has not tightened. Source:
  [WP-1343](wp/1343-the-moment-pays-for-the-width.md).
- **2026-12-08, Yue.** Three malformed shapes of a PSI HRPT file stay refused, as no real
  file of any shape is known: "Go with your lean". The GSAS `ESD` reader's silent read of a
  value out of its columns becomes a refusal in the same shape (Rule 5, *Convention*).
  Source: [WP-2353](wp/2353-a-gsas-esd-value-out-of-its-columns-is-refused.md).

### Data and privacy

- **2026-11-30, Yue.** Nothing that identifies an unpublished experiment goes public, nor a
  result from it. Names, file names and refined values at their reported precision stay
  out. Times, ratios and counts may go. Public means commits, files, PR and issue text, the
  wheel and notifications. History is not rewritten for it. The data's owner may waive it.
  `.claude/hooks/private_terms.py` refuses a push carrying a listed term. (recorded here)
- **2026-11-09, Yue.** "many users fit humps". Work that speeds or hardens a hump fit stays on
  the roadmap. Source:
  [WP-2116](wp/2116-an-extra-components-columns-cost-no-bragg-evaluation.md).

### Agents

- **2026-12-19, Yue.** The Claude Desktop extension is allowed: "this mcp is allowed". He was
  answering a description of it as "a small add-on for people who don't use Python, and it lets
  Claude press a few buttons in the rietx window they have open". It is the one exception to
  having no MCP server (2026-10-18, [DESIGN.md](DESIGN.md)), and coding agents keep the Python
  API. His condition of 2026-11-06 still holds: an agent running the Python API must not be
  drawn into using the extension. The desktop app's Code tab is untested for that.
  Source: [WP-2390](wp/2390-an-agent-offers-its-work-to-an-open-window.md).

### Process

- **2026-12-16, Yue.** The root `CLAUDE.md` keeps its rules, and none moves to a core or
  folder rulebook: "Leave it". The question re-opens only on new evidence about how a moved
  rule reaches a subagent. Source:
  [practice.md](practice.md#an-instruction-file-every-agent-session-loads).
- **2026-12-08, Yue.** A call whose brief rates it minor never amends
  [DESIGN-RULES.md](DESIGN-RULES.md): "things of minor importance should definitely not change
  our core design rules". Where only an amendment admits an option, the option that leaves
  the rules alone is taken, and funnel step 1 settles the call on this ruling. Given on
  WP-2308's tier question. Source:
  [WP-2308](wp/2308-the-extinction-symbols-against-published-space-groups.md).
- **2026-12-04, Yue.** When the blind checker's pick differs from the author's, the call is
  settled "by reason" (funnel step 3). Source: [WP-2238](wp/2238-the-decision-funnel.md).
- **2026-11-27, Yue.** Every change to [DESIGN-RULES.md](DESIGN-RULES.md) is reviewed by a
  fresh agent before push. It gets the diff and his words, never the drafter's reasoning.
  (recorded here)
- **2026-11-22, Yue.** An audit row's `approved` date is the approval of that row's own choice.
  A ruling on a neighbouring thing does not date it. Where Claude settled part of a choice,
  the date waits for his approval of the PR. (recorded here)
- **2026-10-29, Yue.** A contributor's PR may claim a WP, add a handover entry, tick tasks,
  move `Status:` and record its decisions. Closing the WP stays the maintainer's. Source:
  [/pr-review](../.claude/skills/pr-review/SKILL.md).
- **2026-11-03, Yue.** Symmetry moves from spglib to moyopy "for everything at some point". Source: [WP-1452](wp/1452-spglib-to-moyo.md).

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
