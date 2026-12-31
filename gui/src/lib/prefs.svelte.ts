/**
 * The person's display choices beside the theme: density and number format.
 *
 * The prototype's Settings offers both, and the maintainer ruled the dialog
 * holds theme, density and number format (2026-11-07; `gui/STYLE.md` § Spacing
 * and density). Each is a fact about the person, not the project, so each is
 * kept as the theme is: a `ui` key in `state_dir/settings.json`, through
 * `GET`/`POST /api/settings` (WP-1044's rule, `gui/CLAUDE.md` § Server and
 * wire). The defaults are today's look, so nothing changes for a person who
 * never opens Settings.
 *
 * - **Density** has three stops (`gui/STYLE.md`, Yue 2026-11-06). The page
 *   stamps it as `data-density` on the root, and `next/next.css` moves the
 *   type, the rows and the bars together, at the prototype's values.
 * - **Numbers**: scientific when small or large (below 0.01 and from 10 000
 *   up, Yue 2026-11-09), or always plain. The slot formatter
 *   (`lib/numslot.ts`) reads `numberFormat`, a rune, so a panel drawing
 *   through it redraws when the choice changes.
 */

export type Density = "reading" | "default" | "compact";
export type NumberFormat = "sci" | "plain";

/** The stops in the order Settings shows them, with their words (the
 *  prototype's). */
export const DENSITIES: ReadonlyArray<readonly [Density, string]> = [
  ["reading", "Reading"],
  ["default", "Default"],
  ["compact", "Compact"],
];

export const NUMBER_FORMATS: ReadonlyArray<readonly [NumberFormat, string]> = [
  ["sci", "Scientific when small or large"],
  ["plain", "Plain"],
];

/** A stored density, or the default for anything else. */
export function readDensity(value: unknown): Density {
  return DENSITIES.some(([d]) => d === value) ? (value as Density) : "default";
}

/** A stored number format, or the default for anything else. */
export function readNumberFormat(value: unknown): NumberFormat {
  return NUMBER_FORMATS.some(([f]) => f === value) ? (value as NumberFormat) : "sci";
}

/** Whether an attached agent may read what is on screen (WP-2401): yes until
 *  the person says no. Anything stored but `true` is no, as the server reads it. */
export function readAgentView(value: unknown): boolean {
  return value === undefined || value === true;
}

/** The History tab's view (WP-2417), kept with the person's settings. */
export type HistoryView = "timeline" | "graph" | "table";
export const HISTORY_VIEW_KEY = "history_view";

export function readHistoryView(value: unknown): HistoryView {
  return value === "graph" || value === "table" ? value : "timeline";
}

/** Whether the project bar was left open (WP-2438), closed at first launch. */
export const PROJECT_BAR_KEY = "project_bar";
export const readProjectBar = (value: unknown): boolean => value === true;

/** Stamp the density where `next.css` reads it. */
export function applyDensity(density: Density, root: HTMLElement): void {
  root.dataset.density = density;
}

/** The number format every slotted value is drawn in. */
export const numberFormat = $state<{ value: NumberFormat }>({ value: "sci" });
