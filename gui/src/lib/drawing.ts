/** PROTOTYPE, never merged: which working drawing the page shows.
 *
 * `localStorage.drawing` holds a letter per question, as "tube:c states:b".
 * Unset, each question shows its option (b).
 */
function choice(name: string): string {
  try {
    return new RegExp(`${name}:(\\w+)`).exec(localStorage.getItem("drawing") ?? "")?.[1] ?? "b";
  } catch {
    return "b";
  }
}
export const tubeDrawing = choice("tube");
export const statesDrawing = choice("states");
