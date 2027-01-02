/** Where a tooltip sits and when it shows (WP-2410), as pure functions.
 * `next/Tooltip.svelte` draws it.
 */

/** How long the pointer rests before a tooltip shows, in ms.
 *  *(Chosen: WP-2410, 2026-12-21 — VS Code's `workbench.hover.delay` on
 *  Windows and Linux. Its 1500 on a Mac matches the native tooltip, which is
 *  the wait the maintainer's "a short hover" is not.)* */
export const TIP_DELAY_MS = 500;

/** How long after one tooltip leaves the next shows without the wait, so a
 *  sweep along a row of icons reads them all.
 *  *(Chosen: WP-2410, 2026-12-21 — long enough to cross the gap between two
 *  buttons, short enough that a new hover waits.)* */
export const TIP_WARM_MS = 300;

/** The gap between the control and its tooltip, and the window's edge, in px. */
export const TIP_GAP = 6;
const EDGE = 4;

/** Over this a control is a region, a plot or a row, and its tooltip goes by
 *  the pointer, or it would sit far from what the person is looking at. */
const REGION = { width: 240, height: 60 } as const;

export interface Box { left: number; top: number; width: number; height: number }
export interface Point { x: number; y: number }

const clamp = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(v, hi));

/** The control's box, narrowed to the pointer on each side it is a region on. */
export function anchor(box: Box, pointer: Point | null): Box {
  if (!pointer) return box;
  const wide = box.width > REGION.width;
  const tall = box.height > REGION.height;
  return {
    left: wide ? pointer.x : box.left, width: wide ? 0 : box.width,
    // clear of the arrow's own height
    top: tall ? pointer.y : box.top, height: tall ? 14 : box.height,
  };
}

/** The width a tooltip has right of a column, so it wraps there and never lies
 *  over the column's other rows. */
export const roomBeside = (column: Box, view: { width: number }): number =>
  Math.max(0, view.width - EDGE - (column.left + column.width + TIP_GAP));

/** The tooltip's corner: under the control and centred on it, above it where
 *  the window has no room below, or to its right in a column of icons or rows. It
 *  never leaves the window. */
export function place(on: Box, size: { width: number; height: number },
                      view: { width: number; height: number },
                      side: "below" | "right" = "below"): { left: number; top: number } {
  if (side === "right") {
    return { left: clamp(on.left + on.width + TIP_GAP, EDGE, view.width - size.width - EDGE),
      top: clamp(on.top + (on.height - size.height) / 2, EDGE, view.height - size.height - EDGE) };
  }
  const below = on.top + on.height + TIP_GAP;
  const above = on.top - TIP_GAP - size.height;
  const top = below + size.height <= view.height - EDGE || above < EDGE ? below : above;
  return { left: clamp(on.left + (on.width - size.width) / 2, EDGE, Math.max(EDGE, view.width - size.width - EDGE)),
    top };
}
