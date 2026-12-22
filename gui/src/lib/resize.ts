/**
 * Drag-to-resize arithmetic, as pure functions.
 *
 * `Console.svelte` (WP-1010) shipped the whole rule inline — a grip on one edge,
 * a floor the drag cannot cross, a neighbour that must survive it, and **one
 * write per drag rather than one per pixel**.  WP-1029 needs the same rule on
 * the plot/sidebar split and on the model pane's columns, so the numbers move
 * here and the grip moves to `panels/Splitter.svelte`.
 *
 * Splitting it this way is not tidiness: jsdom has no layout, so a splitter's
 * *effect* is a screenshot question and only its arithmetic can be asserted.
 * Everything a test can judge is in this file.
 */

/** Which way the pointer travels to make the pane on the grip's side *bigger*. */
export type Grow = "up" | "down" | "left" | "right";

const AXIS = { up: "y", down: "y", left: "x", right: "x" } as const;
const SIGN = { up: -1, down: 1, left: -1, right: 1 } as const;

/** The pointer coordinate a grip reads; the other one is noise during a drag. */
export function axisOf(grow: Grow): "x" | "y" {
  return AXIS[grow];
}

/** The size a pointer now at `at` asks for, having grabbed at `from` on a pane
 *  that was `start` px.  Sign only: the clamping is the next function's. */
export function dragged(start: number, from: number, at: number, grow: Grow): number {
  return start + SIGN[grow] * (at - from);
}

/**
 * Clamp to the floor, and to whatever must survive of the pane next door.
 *
 * `available` is the extent the two panes share.  Zero (or anything too small to
 * hold `min + keep`) means nothing is measurable — jsdom, or a drag before the
 * first layout — and then only the floor applies, which is the fallback
 * `Console.svelte` shipped with.
 */
export function clampSize(value: number, min: number, keep: number, available: number): number {
  const ceiling = available > keep + min ? available - keep : Number.POSITIVE_INFINITY;
  return Math.round(Math.min(Math.max(value, min), ceiling));
}

/**
 * Fit stored column widths into the space there actually is.
 *
 * A drag clamps against the extent it was performed in; **a stored width has to
 * be clamped against the extent it is being rendered in**, and no drag is
 * present to do it. Found in a browser: widths saved at 1500 px reopened at
 * 1000 px left the third column **24 px wide** — a 3D scene in a sliver. The
 * sidebar covers the same case with a CSS `max-width`, which a row of N sized
 * columns cannot express, so this is that guard as arithmetic.
 *
 * Shrinks proportionally rather than truncating the last column, because the
 * user's *relative* choice is the part worth keeping when their absolute one no
 * longer fits. `available <= 0` means nothing is measurable (jsdom, or before
 * layout) and the widths pass through, which is the same fallback `clampSize`
 * makes.
 */
/**
 * What each of the model pane's three columns needs, in px.
 *
 * `structure` is **measured**, not chosen (WP-1034 task 1, re-measured WP-1215
 * when the atom row went from seven columns to eleven): the atom table's
 * `min-content` is **642 px** on the fluorapatite example, and the column adds
 * 24 px of padding. Below 666 the table cannot show its eleven columns at all.
 *
 * Measured in the widest state the table reaches, which is not the state it
 * opens in: 610 px plain, 642 with one atom anisotropic — the disclosure button
 * appears (+10) and `biso` gives its checkbox up for the locked mark (+23).
 * Opening the disclosure costs nothing further, and that is a fix rather than a
 * fact: a `colspan` cell's grid **is** part of the table's min-content, so four
 * 210 px U^ij patterns made the whole table 840 px until the track floor became
 * `min(210px, 100%)` (`Model.svelte`).
 *
 * The example that sets the number moved too. WP-1034 measured NAC because NAC
 * was then the widest thing this table had to draw; FAP is wider now for a
 * reason the column count does not predict — three coordinate cells at 65 px
 * against 50, because a minus sign is width. So both are measured (NAC: 567 /
 * 599) rather than one being scaled from the other.
 *
 * `form` is **320** since WP-1216, and it is arithmetic too: the instrument form
 * is three columns wide at every width — that is what puts U V W over X Y — so
 * it needs 3 x 92 px of track, 2 x 10 px of gap and the column's own 24 px of
 * padding. It was 200 while the form was a wrapping row that could reflow to one
 * column; a declared column count is a declared minimum, and at 203 px the
 * profile's tracks came out at 53 px with `-0.0002` clipped inside one. The
 * three constants live in `Model.svelte` (`--w-num`, `--grid-gap`, the column's
 * padding) and `resize.test.ts` crosses this number against them, because a
 * width restated is a width that goes stale (WP-1215).
 *
 * `view` is `Model.svelte`'s own `VIEW_KEEP`; `form` is where its `COL_MIN` now
 * comes *from*, so the threshold below is arithmetic rather than a number
 * somebody liked, and the CSS basis reads it through `--col-min`.
 */
export const MODEL_MIN = { structure: 666, form: 320, view: 260 } as const;

/**
 * The width an inline splitter grip takes out of the row, in px.
 *
 * `Splitter.svelte`'s `flex: 0 0 5px`. It is here because the stacking threshold
 * is the *sum of what the row must hold*, and two grips sit inside that row
 * between the three columns — left out, the arithmetic said 1126 and the
 * structure column measured 636 of the 642 its table needs, side-scrolling by
 * six pixels at exactly the width the threshold exists to protect (WP-1215; the
 * gap was there at 932 too and no one had measured it).
 */
export const GRIP = 5;

/**
 * Does the model pane have to become one stacked column?
 *
 * Three columns side by side need the structure column's floor plus a form
 * column plus what the 3D view keeps **plus the two grips between them** — 1256
 * px since WP-1216 (1136 while `form` was 200, 932 before WP-1215 counted the
 * grips). Below that something is being squeezed under
 * its minimum, and the thing that loses is the atom table, which side-scrolls
 * *the whole column* and takes the cell row and the headings with it (measured
 * at 860 px: `10.25710.25790` where a, b, c should be).
 *
 * Zero means nothing is measurable (jsdom, or before the first layout), and
 * then the flex defaults hold — the same fallback `clampSize` and `fitColumns`
 * make.
 */
export function modelStacks(available: number): boolean {
  return available > 0 && available < modelThreshold();
}

/** The width three columns need, grips included — the sum, in one place. */
export function modelThreshold(): number {
  return MODEL_MIN.structure + MODEL_MIN.form + MODEL_MIN.view + 2 * GRIP;
}

/**
 * The window's two panels and the floor each keeps beside the other (WP-2123).
 *
 * `side` is the panel column's floor, the lower end of its CSS clamp
 * `clamp(340px, 38%, 560px)` and the floor its sash drags to. `graphs` is the
 * floor the design rounds settled for the graph column (2026-11-07): under it
 * the pattern's knob rows wrap twice and the plot is shorter than it is wide.
 * The side column's sash is an overlay on its edge, so no grip sits in the row
 * and the sum is the whole arithmetic.
 */
export const SHELL_MIN = { graphs: 420, side: 340 } as const;

/** The window width below which graphs and model cannot sit side by side. */
export function shellThreshold(): number {
  return SHELL_MIN.graphs + SHELL_MIN.side;
}

/**
 * Does the window drop to one column, graphs above the model?
 *
 * The maintainer's ruling of 2026-11-07: below a width the window becomes one
 * column, as the Claude app drops to one panel. The width is where side by side
 * stops being possible, computed from the floors above rather than chosen.
 * Zero means nothing is measurable (jsdom before layout), and then the window
 * stays side by side, the same fallback `modelStacks` makes.
 */
export function shellStacks(width: number): boolean {
  return width > 0 && width < shellThreshold();
}

/**
 * The rebuilt frame's two panels and the floor each keeps beside the other
 * (`/next`, WP-2231).
 *
 * `graphs` is **measured**: the graph strip's `min-content` in the Refinement
 * workflow, whose four tabs and `?` box make the widest strip any workflow
 * draws (381.4 px at 1440 x 900 on fluorapatite, 2026-12-02; Peaks and
 * indexing 186, Series 249, and the two workflows not built yet draw
 * Refinement's strip). The words are Instrument Sans, which the page serves
 * itself, so the width does not move with a platform's fonts. It is the floor
 * `.graphs { min-width: min-content }`
 * already holds in `next/Frame.svelte` (WP-2231 § Settled 23), stated as a
 * number so the grip and the threshold can count it; a browser test crosses
 * the two. `model` is the model panel's floor, its border included, also
 * **measured**: the widest of what the panel must keep whole, which is the
 * action bar's right-hand group (the pending count, Revert, Apply and the
 * Refine button, whose slot holds "Apply and refine"), 409.0 px plus the
 * bar's 24 px of padding (chromium, 1440 x 900, 2026-12-17). Its tab strip and
 * `?` box come next, at 354.9 px. The floor was 360, the grip's, until then;
 * at 360 the Refine button sat 62 px past the panel's edge.
 */
export const FRAME_MIN = { graphs: 382, model: 435 } as const;

/**
 * The graph strip's floor at each Settings density (`lib/prefs.svelte.ts`),
 * **measured** as `FRAME_MIN.graphs` is: Refinement's tabs and `?` box at the
 * stop's word size, plus the strip's 32 px of padding, which does not move
 * (chromium, 1440 x 900, 2026-12-17: the tabs and box sum to 365.5 px at
 * Reading's 15 px and 333.3 px at Compact's 13 px). The default stop is
 * `FRAME_MIN.graphs` itself, so the page is as it was until a person picks
 * another stop.
 */
export const GRAPHS_MIN_BY_DENSITY = {
  reading: 398, default: FRAME_MIN.graphs, compact: 366,
} as const;

/**
 * The model panel's floor at each Settings density, **measured** as
 * `FRAME_MIN.model` is: the action bar's right-hand group and its padding at the
 * stop's word size, plus the panel's border (chromium, 1440 x 900,
 * 2026-12-17: the group is 432.8 px at Reading and 385.2 px at Compact, the tab
 * strip 369.0 and 340.7). At Reading the old 360 px floor cut the tab strip's
 * `?` box by 2 px and the Refine button by 86 px. Buttons keep their height
 * and width at every stop, so the group's width moves with its words alone.
 */
export const MODEL_MIN_BY_DENSITY = {
  reading: 458, default: FRAME_MIN.model, compact: 411,
} as const;

/**
 * The height the graphs keep in the stacked frame, the prototype's `MIN_H`
 * (round 11). It was the model's floor too until WP-2409, when the Agent tab's
 * list showed no whole row at it; the model's is the table below.
 */
export const FRAME_MIN_HEIGHT = 200;

/**
 * The model panel's height floor in the stacked frame at each Settings
 * density, **measured** as `MODEL_MIN_BY_DENSITY` is (WP-2409; chromium,
 * 2026-12-21, fluorapatite with one waiting proposal titled in one line). The
 * Agent tab needs the most of the model's tabs, so the floor is what it must
 * keep whole: the panel's 1 px top rule, the tab strip (`--tab-h`), the tab's
 * head line (37), the list's 8 px of padding and one waiting row with its
 * Compare, Accept and Decline buttons, the note box, and the action bar
 * (`--actions-h` a row). It is measured at the narrowest width the stacked
 * frame takes, the graphs' width floor, since a floor holds at every width:
 * there the row's buttons wrap to a second line and the action bar to three
 * rows. At the default stop that is 1 + 36 + 37 + 8 + 102.9 + 102.8 + 117 =
 * 404.7 px; at Reading 414.8 and at Compact 396.6, each rounded up. The tab
 * strip has since left the panel for the rail (WP-2410), so each is less by
 * its height, 36, 42 and 32. At 800 px
 * wide the same parts sum to 295.7, which is room a wider window does not
 * use. Before WP-2409 the floor was the tab strip, the action bar on two rows
 * and a parameter row (`next/Frame.svelte`'s stylesheet), and the model took
 * half the frame, so at 800 x 800 with the Console open the Agent list was
 * 47 px high and the waiting row was scrolled out of sight.
 */
export const MODEL_MIN_HEIGHT_BY_DENSITY = {
  reading: 373, default: 369, compact: 365,
} as const;

/** The rail's width (`next/Rail.svelte`): VS Code's activity bar is 48 px
 *  round a 24 px icon, and these are 16 px. The window's floor stays
 *  `FRAME_MIN.graphs`, though the rail now has the strip that set it: every
 *  tab, step and bar was measured whole beside the rail at that width, and the
 *  History strip is the first to run out, at 360 px (chromium, 2026-12-21).
 *  *(Chosen: WP-2410, 2026-12-21 — room for the icon and its count.)* */
export const RAIL_WIDTH = 44;

/** The height of the stacked frame's room under which the graphs and the
 *  model cannot both keep their floors: the sum of the two. The room is what
 *  the window leaves between the top bar, the status bar and an open bottom
 *  panel, so at the default stop a window shorter than 36 + 28 + 1 + 569 =
 *  634 px holds one pane, and with the Console open at its default 200 px
 *  one shorter than 834 px does. */
export function frameShortThreshold(graphs: number = FRAME_MIN_HEIGHT,
                                    model: number = MODEL_MIN_HEIGHT_BY_DENSITY.default): number {
  return graphs + model;
}

/**
 * Does the stacked frame show one pane at a time?
 *
 * The maintainer's ruling of 2026-12-21 (WP-2409): a stacked window too short
 * for both panes shows one, and the top bar's graphs and model toggles switch
 * between them, as a side panel in Claude Desktop takes the window when the
 * window is too small for both. `room` is the frame's height between the bars
 * and the bottom panel. The threshold is the floors' sum, as `frameStacks`'s
 * is for the width. Zero means nothing is measurable, and both panes show.
 */
export function frameShort(room: number, graphs: number = FRAME_MIN_HEIGHT,
                           model: number = MODEL_MIN_HEIGHT_BY_DENSITY.default): boolean {
  return room > 0 && room < frameShortThreshold(graphs, model);
}

/** The window width below which the rebuilt frame's panels cannot sit side by
 *  side, for a graph strip of floor `graphs` and a model panel of floor
 *  `model` (the density's, above). */
export function frameThreshold(graphs: number = FRAME_MIN.graphs,
                               model: number = FRAME_MIN.model): number {
  return graphs + model;
}

/**
 * Does the rebuilt frame drop to one column, graphs above the model?
 *
 * `shellStacks`'s rule for `/next`, with `/next`'s floors (the maintainer,
 * 2026-11-07 and 2026-12-02). Zero means nothing is measurable, and the frame
 * stays side by side.
 */
export function frameStacks(width: number, graphs: number = FRAME_MIN.graphs,
                            model: number = FRAME_MIN.model): boolean {
  return width > 0 && width < frameThreshold(graphs, model);
}

/**
 * The staged-series table's two halves, in px — **measured**, not chosen.
 *
 * On the browser pass (WP-1016, three ramp patterns, 1500 px window): the row is
 * 539 px wide, of which `#` (22) + label (117) + the coordinate (83) + the
 * reorder/remove buttons (86) are **308**, and file (73) + points (47) + 2θ range
 * (78) + σ (33) are **231**. The split is not cosmetic — the buttons are the
 * panel's main verb and they are the *last* column, so below the floor they go off
 * the right edge of a box that scrolls horizontally, and a user has to scroll a
 * table sideways to reorder a series.
 */
export const SERIES_MIN = { core: 308, detail: 231 } as const;

/**
 * Does the staged-series table have to drop its descriptive columns?
 *
 * `available` is the panel's own width. The sum plus the section's 20 px of
 * padding is 559, which is what a `clamp(340px, 38%, 560px)` sidebar measures at
 * the ceiling — so the full table fits exactly at the shipped default and
 * anything narrower reflows. Nothing is lost when it does: the reader, the point
 * count, the range and the σ source move into the label cell's tooltip.
 *
 * Zero means nothing is measurable (jsdom, or before the first layout) and the
 * full table stands — the same fallback `clampSize`, `fitColumns` and
 * `modelStacks` make.
 */
export function seriesCompact(available: number): boolean {
  return available > 0 && available < SERIES_MIN.core + SERIES_MIN.detail;
}

export function fitColumns(widths: number[] | null | undefined, available: number,
                           min = 200, keep = 260): number[] | null {
  if (!widths || !widths.length || available <= 0) return widths ?? null;
  const room = available - keep;
  const total = widths.reduce((a, b) => a + b, 0);
  if (total <= room) return widths;
  const floor = min * widths.length;
  if (room <= floor) return widths.map(() => min);
  const factor = room / total;
  return widths.map((w) => Math.max(min, Math.round(w * factor)));
}
