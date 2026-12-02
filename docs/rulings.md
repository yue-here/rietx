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

<!-- filled from the survey -->

## Promoted

Rulings that are now design rules or CLAUDE.md rules. The rule's text is the authority.

<!-- filled from the survey -->
