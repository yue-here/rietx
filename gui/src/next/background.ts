import { fnmatch } from "../lib/fnmatch";

/** The rebuilt Background graph's controls (WP-2218), as pure functions.
 *
 * `lib/background.ts` holds the drawing and the band's words, which today's
 * tab shares. What is here is what only the rebuilt graph offers: the Type
 * choice, the Terms and Stiffness sliders, and the pending holds the band is
 * fetched with. Each is restated from the prototype in WP-2218 § Context.
 *
 * A manual background (WP-2382) is a curve through points placed on the
 * graph. Its edits are below the Type switch: a point added, moved or
 * deleted, and the curve chosen, each a copy of the instrument the graph
 * sends whole, and the Python each runs for the console.
 */

/** The background kinds the Type choice offers, in its order. */
export type Kind = "chebyshev" | "pspline" | "manual";

/** The manual background's two curves (`BackgroundManual.curve`). */
export type Curve = "cubic" | "linear";

/** One point of a manual background, as `GET /api/background` serves it. */
export interface ManualPoint {
  path: string;
  two_theta: number;
  height: number;
  /** the hold register holds it (`Refinement.hold`) */
  held: boolean;
}

/** The fewest points a manual background takes (`BackgroundManual`'s
 *  validator): two draw a straight line. */
export const MIN_POINTS = 2;

/** The Terms slider's span, the prototype's (2 to 16). */
export const TERMS_MIN = 2;
export const TERMS_MAX = 16;

/** A Chebyshev a type switch starts from: the comparison standards' count. */
export const DEFAULT_TERMS = 6;

/** The Stiffness slider's stops, the prototype's: λ in the P-spline's
 *  dimensionless units, 1 the package's default (`PSPLINE_LAMBDA_SMOOTH`). */
export const LAMBDA_STOPS = [1e-2, 1, 1e2, 1e4, 1e6] as const;

/** The knot spacing `BackgroundPSpline.for_range` uses, in degrees 2θ.
 *  `tests/data/gui/background_cases.json` holds it, the stiffness and the
 *  knots equal to Python's (`tests/test_gui_background.py` writes it). */
export const KNOT_STEP_DEG = 5;

/** `PSPLINE_LAMBDA_SMOOTH`, the stiffness a fresh P-spline starts at. */
export const DEFAULT_LAMBDA = 1;

/** The stop nearest λ on a log scale, so a value typed elsewhere still sits
 *  somewhere on the track. */
export function lambdaStop(lambda: number): number {
  if (!(lambda > 0)) return 0;
  let best = 0;
  for (let k = 1; k < LAMBDA_STOPS.length; k++) {
    if (Math.abs(Math.log10(LAMBDA_STOPS[k]) - Math.log10(lambda))
        < Math.abs(Math.log10(LAMBDA_STOPS[best]) - Math.log10(lambda))) best = k;
  }
  return best;
}

/** Every path or glob held and not yet applied, sorted: what the band is
 *  fetched with (`GET /api/background?hold=`). Not only the background's: a
 *  held scale moves the band through the covariance too, and a glob is
 *  resolved by the server as the hold verb resolves it. A pending release is
 *  left out, since a released term comes back fixed and its band is the held
 *  one. */
export function pendingHolds(holds: ReadonlyMap<string, boolean>): string[] {
  return [...holds].filter(([, held]) => held).map(([path]) => path).sort();
}

/** Is `path` held, counting a pending hold or release on it or on a glob
 *  matching it? The path's own entry wins, then the last glob set. */
export function heldWith(path: string, serverHeld: boolean,
                         holds: ReadonlyMap<string, boolean>): boolean {
  const own = holds.get(path);
  if (own !== undefined) return own;
  let held = serverHeld;
  for (const [glob, want] of holds) if (fnmatch(path, glob)) held = want;
  return held;
}

/** A copy of `instrument` with its Chebyshev cut or extended to `n` terms,
 *  keeping the fitted values and flags of the terms it keeps. An added term
 *  is built at zero and free, as `BackgroundChebyshev.with_terms` builds one,
 *  and the server frees it in the table too (`GuiSession.instrument_patch`). */
export function withTerms(instrument: any, n: number): any {
  const next = JSON.parse(JSON.stringify(instrument));
  const current = next.background.coefficients as any[];
  next.background.coefficients = n <= current.length
    ? current.slice(0, n)
    : [...current, ...Array.from({ length: n - current.length }, () => ({ value: 0, vary: true }))];
  return next;
}

/** Python's `round`: a half goes to the even neighbour, where `Math.round`
 *  takes it up, so a span of 12.5° would get one knot more than Python's. */
function roundHalfEven(x: number): number {
  const r = Math.round(x);
  return r - x === 0.5 && r % 2 !== 0 ? r - 1 : r;
}

/** Uniform knots over [lo, hi], as `BackgroundPSpline.for_range` places them. */
export function knots(lo: number, hi: number, step = KNOT_STEP_DEG): number[] {
  const n = Math.max(roundHalfEven((hi - lo) / step) + 1, 2);
  return Array.from({ length: n }, (_, i) => lo + ((hi - lo) * i) / (n - 1));
}

/** A copy of `instrument` with a background of the other type: a P-spline
 *  as `BackgroundPSpline.for_range` builds one over the fitted channels' ends,
 *  or a Chebyshev of `DEFAULT_TERMS`. Its coefficients start at zero and
 *  free, and the server frees them in the table (`GuiSession.instrument_patch`),
 *  so the next refine fits them. */
export function switchKind(instrument: any, kind: Kind, lo: number, hi: number,
                           seed?: Seed): any {
  const next = JSON.parse(JSON.stringify(instrument));
  if (kind === "manual") {
    if (!seed) throw new Error("a manual background is seeded from the current curve");
    next.background = manualBackground(seed.two_theta, seed.heights);
  } else if (kind === "pspline") {
    const breakpoints = knots(lo, hi);
    next.background = {
      kind: "pspline", breakpoints, lambda_smooth: DEFAULT_LAMBDA, lambda_units: "dimensionless",
      coefficients: Array.from({ length: breakpoints.length + 2 }, () => ({ value: 0, vary: true })),
    };
  } else {
    next.background = {
      kind: "chebyshev",
      coefficients: Array.from({ length: DEFAULT_TERMS }, () => ({ value: 0, vary: true })),
    };
  }
  return next;
}

/** The Python a Terms change runs, for the console: the coefficients kept
 *  with their values, or extended by zero terms. */
export function termsEcho(from: number, n: number): string {
  return n < from
    ? `instrument.background.coefficients = instrument.background.coefficients[:${n}]`
    : `instrument.background.coefficients += [Parameter(value=0.0, vary=True) for _ in range(${n - from})]`;
}

/** The Python a Type switch runs, for the console, at the bounds sent.
 *  `vary=True` because the window ticks every background term it builds. */
export function kindEcho(kind: Kind, lo: number, hi: number, seed?: Seed): string {
  if (kind === "manual") {
    const at = (seed?.two_theta ?? []).map(pyFloat).join(", ");
    const h = (seed?.heights ?? []).map(pyFloat).join(", ");
    return `instrument.background = BackgroundManual.from_points([${at}], [${h}], vary=True)`;
  }
  return kind === "pspline"
    ? `instrument.background = BackgroundPSpline.for_range(${pyFloat(lo)}, ${pyFloat(hi)}, vary=True)`
    : `instrument.background = BackgroundChebyshev.with_terms(${DEFAULT_TERMS}, vary=True)`;
}

/** The points a manual background starts from, and their heights: the
 *  server's `manual_seed` (`gui/background.py:manual_seed`), which keeps the
 *  curve within its counting noise, so Python owns the construction. */
export interface Seed {
  two_theta: number[];
  heights: number[];
}

/** A manual background through these points, each height refined, as
 *  `BackgroundManual.from_points(…, vary=True)` builds one: a placed point is
 *  an estimate, and Refine ticked says nothing of one left out (WP-2341 D8). */
export function manualBackground(twoTheta: readonly number[], heights: readonly number[],
                                 curve: Curve = "cubic"): any {
  const order = twoTheta.map((_, k) => k).sort((a, b) => twoTheta[a] - twoTheta[b]);
  return { kind: "manual", two_theta: order.map((k) => twoTheta[k]),
           heights: order.map((k) => ({ value: heights[k], vary: true })), curve };
}

/** A value read off the pointer, at the precision one pixel resolves: the
 *  fewest decimals whose last place is no coarser than `perPixel`. A point
 *  placed by hand is known to a pixel, and fifteen digits would claim more.
 *  `perPixel` 0 or less keeps the value. */
export function pixelRound(value: number, perPixel: number): number {
  if (!(perPixel > 0) || !Number.isFinite(value)) return value;
  const scale = 10 ** Math.min(Math.max(0, Math.ceil(-Math.log10(perPixel))), 12);
  return Math.round(value * scale) / scale;
}

/** Where a point being dragged may go in 2θ. An end point stays at its end,
 *  since the points must cover the fitted range. An inner point stays
 *  between its neighbours, `gap` clear of each, so no drag renumbers a
 *  point and its hold stays on it. */
export function dragSpan(points: readonly { two_theta: number }[], k: number,
                         gap: number): [number, number] {
  const last = points.length - 1;
  if (k <= 0 || k >= last) return [points[k].two_theta, points[k].two_theta];
  return [points[k - 1].two_theta + gap, points[k + 1].two_theta - gap];
}

/** Can point `k` be deleted? Not an end point, which covers the fitted
 *  range, and not below `MIN_POINTS`. The answer is the refusal's words,
 *  or `null` where it can. */
export function deleteRefusal(n: number, k: number): string | null {
  if (n <= MIN_POINTS) return "Two points are the minimum";
  if (k === 0 || k === n - 1) return "An end point keeps the curve over the fitted range";
  return null;
}

/** Where a point added at `tt` goes in 2θ order, or `null` where a point is
 *  already there: the positions must increase strictly. */
export function insertAt(points: readonly { two_theta: number }[], tt: number): number | null {
  if (points.some((p) => p.two_theta === tt)) return null;
  const k = points.findIndex((p) => p.two_theta > tt);
  return k < 0 ? points.length : k;
}

/** A copy of `instrument` with a refined point added at (tt, h), and its
 *  index. `null` where `insertAt` refuses the place. */
export function withPointAdded(instrument: any, tt: number, h: number
                               ): { next: any; index: number } | null {
  const next = JSON.parse(JSON.stringify(instrument));
  const bg = next.background;
  const index = insertAt(bg.two_theta.map((t: number) => ({ two_theta: t })), tt);
  if (index === null) return null;
  bg.two_theta.splice(index, 0, tt);
  bg.heights.splice(index, 0, { value: h, vary: true });
  return { next, index };
}

/** A copy of `instrument` with point `k` moved to (tt, h), its flags kept. */
export function withPointMoved(instrument: any, k: number, tt: number, h: number): any {
  const next = JSON.parse(JSON.stringify(instrument));
  next.background.two_theta[k] = tt;
  next.background.heights[k].value = h;
  return next;
}

/** A copy of `instrument` with point `k` deleted. */
export function withPointDeleted(instrument: any, k: number): any {
  const next = JSON.parse(JSON.stringify(instrument));
  next.background.two_theta.splice(k, 1);
  next.background.heights.splice(k, 1);
  return next;
}

/** A copy of `instrument` with the manual background's curve chosen. */
export function withCurve(instrument: any, curve: Curve): any {
  const next = JSON.parse(JSON.stringify(instrument));
  next.background.curve = curve;
  return next;
}

/** The Python each point edit runs, for the console. */
export function addEcho(k: number, tt: number, h: number): string {
  return `instrument.background.two_theta.insert(${k}, ${pyFloat(tt)}); `
    + `instrument.background.heights.insert(${k}, Parameter(value=${pyFloat(h)}, vary=True))`;
}

export function moveEcho(k: number, tt: number, h: number): string {
  return `instrument.background.two_theta[${k}] = ${pyFloat(tt)}; `
    + `instrument.background.heights[${k}].value = ${pyFloat(h)}`;
}

export function deleteEcho(k: number): string {
  return `del instrument.background.two_theta[${k}], instrument.background.heights[${k}]`;
}

export function curveEcho(curve: Curve): string {
  return `instrument.background.curve = ${JSON.stringify(curve)}`;
}

/** The pending holds an edit's renumbering carries to the points' new paths
 *  (`InstrumentEdit.renamed`): each entry `[new path, held, server held]`,
 *  for the shell to set again once the edit's ended paths are dropped. A
 *  pending hold on a deleted point has no new path and goes with it. */
export function movedHolds(holds: ReadonlyMap<string, boolean>,
                           renamed: Readonly<Record<string, string>>,
                           serverHeld: (path: string) => boolean
                           ): [string, boolean, boolean][] {
  const out: [string, boolean, boolean][] = [];
  for (const [path, held] of holds) {
    const to = renamed[path];
    if (to !== undefined) out.push([to, held, serverHeld(path)]);
  }
  return out;
}

/** A float as Python's `repr` spells it: the shortest round-trip digits,
 *  which `String` gives too, with ".0" on an integer value. */
function pyFloat(x: number): string {
  const t = String(x);
  return /[.eE]/.test(t) ? t : `${t}.0`;
}

/** A point as the graph shows it: the server's, or one an edit still on its
 *  way will make, which has no `path` yet. */
export interface ShownPoint {
  path: string | null;
  two_theta: number;
  height: number;
  held: boolean;
}

/** A point edit on its way. Each names its point by its 2θ, which no two
 *  points share, so an edit queued behind another, or behind ⌘Z, still
 *  reaches the point it was aimed at. */
export type PointOp =
  | { kind: "add"; tt: number; h: number; landed?: boolean; refused?: boolean }
  | { kind: "move"; from: number; tt: number; h: number; landed?: boolean }
  | { kind: "delete"; from: number; landed?: boolean };

/** The points with the edits on their way made (WP-2431): what a person has
 *  done shows at once. An edit the points already have changes nothing, so an
 *  answer that arrives with one early draws no point twice. */
export function withOps(points: readonly ShownPoint[], ops: readonly PointOp[]): ShownPoint[] {
  let out = [...points];
  for (const op of ops) {
    if (op.kind === "add") {
      const k = insertAt(out, op.tt);
      if (k !== null) out.splice(k, 0, { path: null, two_theta: op.tt, height: op.h, held: false });
    } else if (op.kind === "move") {
      out = out.map((p) => (p.two_theta === op.from ? { ...p, two_theta: op.tt, height: op.h } : p));
    } else {
      out = out.filter((p) => p.two_theta !== op.from);
    }
  }
  return out;
}

/** Where the point at `tt` is in `instrument`, or -1: gone, or the background
 *  is of another kind now. */
export function pointAt(instrument: any, tt: number): number {
  return instrument.background.two_theta?.indexOf(tt) ?? -1;
}

/** The plot area in pixels, and the ranges drawn over it. */
export interface PlotFrame {
  L: number; T: number; pw: number; ph: number;
  x0: number; x1: number; lo: number; hi: number;
}

export type Span = [number, number];

/** The chart module's two drag distances in pixels, `CLICK` and `UNI`: a press
 *  that travels less than the first is a click, and a box thinner than the
 *  second zooms one axis (`rxplot.mjs`; `background.test.ts` holds them equal). */
export const CLICK_PX = 8;
export const UNI_PX = 20;

/** The part of a drag that zooms, in pixels inside the plot: both axes for a
 *  box, one for a flat or a narrow drag, as on the Pattern graph. None for a
 *  drag that came back to its start, or that lies off the plot but for an edge:
 *  it would zoom to a range with no width. */
export function zoomBox(g: PlotFrame, ax: number, ay: number, bx: number, by: number
                        ): { x: Span | null; y: Span | null } {
  const inX = (x: number) => Math.min(g.L + g.pw, Math.max(g.L, x));
  const inY = (y: number) => Math.min(g.T + g.ph, Math.max(g.T, y));
  const x: Span = [inX(Math.min(ax, bx)), inX(Math.max(ax, bx))];
  const y: Span = [inY(Math.min(ay, by)), inY(Math.max(ay, by))];
  const dx = x[1] - x[0], dy = y[1] - y[0];
  if (Math.max(dx, dy) < CLICK_PX) return { x: null, y: null };
  const wide = dx >= UNI_PX || (dy < UNI_PX && dx >= dy);
  return { x: wide ? x : null, y: dy >= UNI_PX || !wide ? y : null };
}

/** `span` kept inside `full`, or null where it covers all of it. */
export function within(span: Span, full: Span): Span | null {
  const width = span[1] - span[0];
  if (!(width < full[1] - full[0])) return null;
  const lo = Math.min(Math.max(span[0], full[0]), full[1] - width);
  return [lo, lo + width];
}

/** The 2θ range after a wheel turn about `at`: the chart module's step. */
export function wheelZoom(span: Span, at: number, deltaY: number): Span {
  const f = Math.exp(deltaY * 0.002);
  return [at - (at - span[0]) * f, at + (span[1] - at) * f];
}
