/** The rebuilt page's tab strips (WP-2215), from the prototype and `gui/STYLE.md`
 * § Layout and panels: graphs on the left, the model's modes on the right with
 * History last (WP-2417), Console and Report along the foot.
 *
 * `lib/tabs.test.ts` writes these strips, with the built workflows, into
 * `tests/data/gui/panels.json`, which holds the manual's GUI chapters to them
 * (WP-2378: the manual describes this page from the swap on).
 */
export const GRAPH_TABS = [
  { id: "pattern", label: "Pattern" },
  { id: "peaks", label: "Peaks" },
  { id: "background", label: "Background" },
  { id: "structure", label: "Structure" },
  // shown only by a workflow that lists it (`Workflow.graphs`): the series'
  // Trends and Map (WP-2243), never in Refinement
  { id: "trends", label: "Trends", workflowOnly: true },
  { id: "map", label: "Map", workflowOnly: true },
] as const;

export const MODEL_TABS = [
  { id: "params", label: "Parameters" },
  { id: "interactive", label: "Interactive" },
  { id: "plan", label: "Plan" },
  { id: "text", label: "Text" },
  { id: "history", label: "History" },
  // last, so the count a waiting proposal adds moves no other tab
  { id: "agent", label: "Agent" },
] as const;

export const BOTTOM_TABS = [
  { id: "console", label: "Console" },
  // the fit report, opened from the status bar's count of findings
  // (WP-2214 question 2, ruled 2026-11-11; WP-2247)
  { id: "report", label: "Report" },
] as const;

export type GraphTab = (typeof GRAPH_TABS)[number]["id"];
export type ModelTab = (typeof MODEL_TABS)[number]["id"];
export type BottomTab = (typeof BOTTOM_TABS)[number]["id"];
