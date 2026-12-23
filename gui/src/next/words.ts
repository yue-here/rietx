/**
 * The rebuild's words where today's page spells a thing otherwise (WP-2216).
 *
 * Today's page keeps its own until the swap, so these live beside the page
 * that uses them rather than in the shared `lib/`.
 */

/** The legend's words, one per curve. The status bar's hover readout labels
 *  its numbers with these same words, so the two never disagree. A phase's
 *  ticks are labelled with the phase's name, which is not in this table. */
export const CURVE_WORDS: Record<string, string> = {
  obs: "Observed", calc: "Last fit", preview: "Preview", bkg: "Background",
  diff: "Difference",
};

/** What the calculated curve is called where no fit gave it: the window is at a
 *  step whose values were edited, or at the start (WP-2391, WP-2406). */
export const UNFITTED = "Current values";

/** A curve's word inside a line, where it opens none. */
export const midline = (word: string) => word.charAt(0).toLowerCase() + word.slice(1);

/**
 * A unit as the prototype writes it: `° 2θ` and `°² 2θ`, never `deg 2θ`.
 *
 * The corpus's units are the schema's own (`rietx.help`, through
 * `UNIT_DISPLAY`), and the manual and today's page print them as they are.
 * The word `deg` becomes the sign wherever it stands as a word, so a cell
 * angle reads `°` and a peak area `counts·° 2θ`.
 */
export function unitText(unit: string): string {
  return unit.replace(/\bdeg\b/g, "°");
}

/**
 * A row's name as the prototype writes it: the broadening rows lose
 * "broadening", which the group's title ("Size and strain") already says, so
 * each fits on one line (`Lorentzian size`, `Gaussian strain`).
 */
export function shortTitle(title: string): string {
  return title.replace(/ broadening$/, "");
}

/** A plan's name as it stands inside `Staged (…)`: a title's own brackets
 *  become a comma, so the line closes one bracket and not two. */
export function bracketed(name: string): string {
  return name.replace(/ \(([^()]*)\)$/, ", $1");
}
