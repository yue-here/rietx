/** The workflow menu's entries, as data (WP-2204, carried into the rebuild by WP-2215).
 *
 * The maintainer ruled on 2026-11-07 that peak picking and indexing, series,
 * structure solution and rigid bodies are alternative workflows, chosen from a
 * menu in the top bar, never tabs. A workflow keeps the window and shows its
 * steps across the model panel (`gui/STYLE.md` § Layout and panels).
 *
 * In the rebuilt page Refinement, Peaks and indexing, and Series are built
 * (R6, WP-2240, and R7, WP-2243, build theirs a step at a time, and a step
 * not built yet shows its sentence). Structure solution and rigid bodies are
 * not built yet and say so, so a workflow that is not built never reads as
 * one that is. Series shows the Pattern, Trends and Map graphs. The mark is "not
 * built yet", never "placeholder" (the maintainer's ruling, 2026-11-10).
 * The steps and their words are the design round's (round 4, 2026-11-07),
 * restated in WP-2204.
 */
import type { Density } from "./prefs.svelte";

export type WorkflowId = "refine" | "index" | "series" | "solve" | "rigid";

export interface Step {
  /** the word in the step strip */
  name: string;
  /** what the step will hold */
  body: string;
  /** the step is built: its own panel shows, not `body` */
  built?: boolean;
}

export interface Workflow {
  id: WorkflowId;
  name: string;
  /** the workflow's steps, across the model panel; absent for Refinement,
   *  which shows the model's tabs instead */
  steps?: readonly Step[];
  /** the workflow is built; a workflow with steps and no `built` is not */
  built?: boolean;
  /** where the last step leads back to, said on the strip's "iterate" mark */
  loop?: string;
  /** the graph tabs the workflow shows, when not all of them (the
   *  prototype's: peaks and indexing draws the pattern and the peak fits) */
  graphs?: readonly ("pattern" | "peaks" | "background" | "structure" | "trends" | "map")[];
  /** the model panel's opening width in px, where a step's widest table
   *  needs more than the frame's default; measured, never chosen */
  panel?: number;
  /** the workflow opens graphs first (WP-2411): the graphs get `graphs` px and
   *  the panel the rest, from `least` to `whole`; at each density, measured */
  split?: Record<Density, { graphs: number; least: number; whole: number }>;
}

export const WORKFLOWS: readonly Workflow[] = [
  { id: "refine", name: "Refinement" },
  {
    id: "index",
    name: "Peaks and indexing",
    built: true,
    loop: "Back to Pick peaks",
    graphs: ["pattern", "peaks"],
    // the candidate table, wide enough not to scroll (Yue, 2026-11-23): 915 px
    // measured on fap's twelve cells at 1440 x 900, 12 px more for a "medium"
    // grade than a "low" one, the step body's 24 px of padding and the
    // panel's 1 px rule (WP-2240 § Handover log, fifth session)
    panel: 952,
    steps: [
      { name: "Pick peaks", body: "Click the pattern to add a line; drag to move it.", built: true },
      { name: "Fit peaks", body: "Each line fitted in its window, with its own esd.", built: true },
      { name: "Index", body: "Engines, crystal systems, centrings, cell bounds, formula.", built: true },
      { name: "Judge",
        body: "Screen extinctions, check each candidate by a whole-pattern Pawley fit, then adopt one as a Pawley start.",
        built: true },
    ],
  },
  {
    id: "series",
    name: "Series",
    built: true,
    graphs: ["pattern", "trends", "map"],
    // `graphs` cuts nothing on the Map, the widest of the three; `least` is the
    // run table up to Started from, the columns a run fills, and `whole` its
    // every column (chromium, 2026-12-23, WP-2411 § What was measured)
    split: {
      reading: { graphs: 696, least: 546, whole: 790 },
      default: { graphs: 668, least: 516, whole: 745 },
      compact: { graphs: 640, least: 487, whole: 701 },
    },
    steps: [
      { name: "Patterns", body: "The files in series order, and what each pattern after the first refines.", built: true },
      { name: "First fit", body: "Refine the walk's first pattern alone; the series starts from that result.", built: true },
      { name: "Run", body: "Each fit as it lands.", built: true },
      { name: "Results", body: "One row per pattern, with trends and a map.", built: true },
    ],
  },
  {
    id: "solve",
    name: "Structure solution",
    steps: [
      { name: "Cell and space group", body: "From indexing, or typed in." },
      { name: "Composition", body: "Formula and Z." },
      { name: "Solve", body: "Route: direct space or charge flipping. Ranked candidates with their evidence." },
      { name: "Complete", body: "Difference Fourier: find the missing atoms, then refine." },
    ],
  },
  {
    id: "rigid",
    name: "Rigid bodies",
    steps: [
      { name: "Define", body: "A fragment from a CIF, a SMILES string or picked atoms." },
      { name: "Place", body: "Origin and orientation in the cell." },
      { name: "Refine", body: "Origin, rotation and torsions free; the atoms come back with esds." },
    ],
  },
];

/** The words an unbuilt workflow carries after its name, in the menu. */
export const NOT_BUILT_MARK = "not built yet";

export function workflow(id: WorkflowId): Workflow {
  return WORKFLOWS.find((w) => w.id === id)!;
}

/** How many times their floor the graphs need for their title lines to show
 *  every control: the widest, Structure's, needs 532 px against a floor of 382
 *  (chromium, WP-2388). */
export const GRAPHS_WHOLE = 1.4;

/** The model panel's opening width for a workflow: its own where it
 *  declares one (`Workflow.panel`), or wider where the project's atom table
 *  `need`s it (WP-2378), never below the frame's `fallback`, and never
 *  leaving the graphs less than the splitter's `keep` of a `frame` that wide
 *  (WP-2240). `fitted` is the width the table needs once its coordinates are
 *  refined, and only graphs with `GRAPHS_WHOLE` × `keep` to spare give it.
 *  A workflow with a `split` shows no atom table and opens by it alone. */
export function panelWidth(id: WorkflowId, frame: number, fallback: number, keep: number,
  need = 0, fitted = 0, density: Density = "default"): number {
  const split = workflow(id).split?.[density];
  if (split) return Math.min(Math.max(split.least, Math.min(split.whole, frame - split.graphs)), frame - keep);
  const want = Math.max(workflow(id).panel ?? fallback, need,
    Math.min(fitted, Math.floor(frame - GRAPHS_WHOLE * keep)));
  return Math.max(fallback, Math.min(want, frame - keep));
}

export function isNotBuilt(id: WorkflowId): boolean {
  const w = workflow(id);
  return !!w.steps && !w.built;
}

/** The graph tab a step opens on: the peak fits for Fit peaks, the pattern
 *  for every other step (the prototype's, round 11). */
export function stepGraph(id: WorkflowId, step: number): "pattern" | "peaks" | null {
  if (id !== "index") return null;
  return step === 1 ? "peaks" : "pattern";
}

/** The menu's label for an entry: its name, and the mark when it is not built. */
export function menuLabel(w: Workflow): string {
  return isNotBuilt(w.id) ? `${w.name} (${NOT_BUILT_MARK})` : w.name;
}
