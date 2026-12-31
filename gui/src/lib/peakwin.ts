/**
 * The single-peak windows (WP-2128): which reflections they frame, how wide,
 * and the y range each is drawn on.
 *
 * The design is the maintainer's (ruled 2026-11-07, third review: the
 * single-peak comparison plots are liked): each window shows one reflection,
 * ‹ and › step to the next one, and the scale stays at the last fit, so a
 * preview that grows a peak runs off the top rather than rescaling the
 * comparison (fourth review). Which reflections open is a person's choice of
 * three, approved 2026-12-30 (WP-2436): `peakList` finds the peaks and
 * `choosePeaks` picks from them.
 *
 * Everything here reads the last fit's curves payload, never the preview's:
 * that is what keeps the comparison still while a slider moves.
 */

import type { Curves } from "rxplot";

import type { Pin } from "./peakpins";

/** How many equal 2θ bins the pattern is cut into, one window candidate each. */
export const BINS = 12;
/** How many windows open, one for each sixth of the pattern (WP-2436). */
export const SHOWN = 6;
/** `/next`'s grid of windows (WP-2218): a column is at least this wide, the
 *  prototype's 240 px, and a window, its caption included, at least this tall. */
export const COLUMN_MIN = 240;
export const FIGURE_MIN = 190;
/** The gap between windows, the grid's `gap`. */
export const GRID_GAP = 16;

/** How many columns and rows of windows fit a grid of this inner size. */
export function gridShape(width: number, height: number): { cols: number; rows: number } {
  return { cols: Math.max(1, Math.floor((width + GRID_GAP) / (COLUMN_MIN + GRID_GAP))),
           rows: Math.max(1, Math.floor((height + GRID_GAP) / (FIGURE_MIN + GRID_GAP))) };
}

/**
 * The columns and rows that hold `n` windows in a grid of this inner size
 * (WP-2436): what fits without scrolling first, then the fewest empty places,
 * then the windows nearest to 3 wide by 2 tall. Past what fits, the rows scroll.
 */
export function arrange(n: number, width: number, height: number): { cols: number; rows: number } {
  const fit = gridShape(width, height);
  let best = { cols: 1, rows: Math.max(1, n) }, cost = [Infinity];
  for (let cols = 1; cols <= Math.min(fit.cols, Math.max(1, n)); cols++) {
    const rows = Math.max(1, Math.ceil(n / cols));
    const next = [Math.max(0, rows - fit.rows), cols * rows - n,
                  Math.abs(Math.log((width / cols) / (height / rows) / 1.5))];
    const at = next.findIndex((v, i) => v !== cost[i]);
    if (at >= 0 && next[at] < (cost[at] ?? Infinity)) { best = { cols, rows }; cost = next; }
  }
  return best;
}

/** A window spans the peak's FWHM this many times on each side. */
export const HALF_WIDTHS = 5;

export interface PeakWindow {
  /** the reflection's 2θ, from the last fit's ticks */
  center: number;
  lo: number;
  hi: number;
  /** the peak's FWHM measured on the last fit's curve, in degrees */
  fwhm: number;
  phase: string;
  hkl: number[] | null;
  /** the last fit's height over its background at the centre: the ranking */
  height: number;
}

/** The nearest index of `xs` (ascending) to `x`, or −1 for an empty array. */
function nearest(xs: ArrayLike<number>, x: number): number {
  let lo = 0, hi = xs.length - 1;
  if (hi < 0) return -1;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (xs[mid] < x) lo = mid; else hi = mid;
  }
  return Math.abs(xs[lo] - x) <= Math.abs(xs[hi] - x) ? lo : hi;
}

/** The fitted channels' 2θ and the model over its background there. */
function netModel(c: Curves): { tt: Float64Array; net: Float64Array } | null {
  const { arrays, header } = c;
  if (!header.fit || !arrays.fitted || !arrays.y_calc) return null;
  const at = arrays.fitted, calc = arrays.y_calc, bkg = arrays.y_background;
  const tt = new Float64Array(at.length), net = new Float64Array(at.length);
  for (let q = 0; q < at.length; q++) {
    tt[q] = arrays.two_theta[at[q]];
    net[q] = calc[q] - (bkg ? bkg[q] : 0);
  }
  return { tt, net };
}

/** The full width at half the net height around channel `k`, by walking out to half. */
function widthAt(tt: Float64Array, net: Float64Array, k: number): number {
  const half = net[k] / 2;
  let a = k, b = k;
  while (a > 0 && net[a] > half) a--;
  while (b < net.length - 1 && net[b] > half) b++;
  const w = tt[b] - tt[a];
  return w > 0 ? w : Math.max(tt[Math.min(k + 1, tt.length - 1)] - tt[Math.max(k - 1, 0)], 0.01);
}

/** A peak a window can frame, with what the choices rank by (WP-2436). */
export interface Peak extends PeakWindow {
  /** the window's share of the fit's χ², 0 to 1 */
  share: number;
}

type Line = { center: number; hkl: number[] | null; /** the primary line's 2θ */ primary: number };

/** A row's ticks by reflection: an emission line's images share an hkl. */
function byReflection(hkl: readonly number[][]): number[][] {
  const groups = new Map<string, number[]>();
  hkl.forEach((r, i) => {
    const key = r.join(" "), g = groups.get(key);
    if (g) g.push(i); else groups.set(key, [i]);
  });
  return [...groups.values()];
}

/** The primary line's place among a reflection's images, which ascend in
 *  wavelength: the place where the last fit is highest. The lines are the
 *  instrument's, so every phase's reflections decide it together, by the median
 *  of each image's share of its reflection's heights. A strong peak that falls
 *  on another reflection's Kα2 image then moves nothing, however tall it is. */
function primaryPlace(rows: readonly { row: readonly number[]; groups: number[][] | null }[],
                      at: (x: number) => number): number {
  const images = rows.reduce((m, { groups }) => (groups ?? []).reduce((k, g) => Math.max(k, g.length), m), 0);
  const shares: number[][] = Array.from({ length: images }, () => []);
  for (const { row, groups } of rows)
    for (const g of groups ?? []) {
      if (g.length !== images) continue;
      const heights = g.map((i) => at(row[i])), total = heights.reduce((a, b) => a + b, 0);
      if (total > 0) heights.forEach((h, r) => shares[r].push(h / total));
    }
  const middle = shares.map((s) => s.sort((p, q) => p - q)[s.length >> 1] ?? 0);
  return Math.max(0, middle.indexOf(Math.max(...middle)));
}

/** The share of the fit's χ² between two angles, off the sum the page holds. */
function shareOf(c: Curves, tt: Float64Array, lo: number, hi: number): number {
  const cum = c.arrays.cumulative_chi2;
  const total = cum?.[cum.length - 1];
  if (!cum || !(total > 0)) return 0;
  // the first channel at or past `lo`, and the first past `hi`
  const from = (past: (x: number) => boolean) => {
    let i = 0, j = tt.length;
    while (i < j) { const mid = (i + j) >> 1; if (past(tt[mid])) j = mid; else i = mid + 1; }
    return i;
  };
  const a = from((x) => x >= lo), b = from((x) => x > hi);
  return b > a ? (cum[b - 1] - (a ? cum[a - 1] : 0)) / total : 0;
}

/**
 * Every peak of the last fit, in 2θ order: each maximum of the model over its
 * background that has a reflection within its width, once. Reflections that
 * overlap in one maximum are one peak. It carries the name of the phase whose
 * own peaks are the tallest, since the page holds no curve for each phase, and
 * of that phase's reflection nearest to the top. A Kα2 line is never a peak of its own, where the ticks carry their
 * hkl, even under another phase's reflection. A phase with no maximum of its own is given one entry, at the
 * reflection that stands clearest of the others' peaks, so every phase with a
 * line in range can have a window. Empty before a fit.
 */
export function peakList(c: Curves): Peak[] {
  return findPeaks(c).peaks;
}

/** The last fit's peaks, and where in it a pinned one stands (WP-2436). */
export interface Found {
  /** `peakList` */
  peaks: Peak[];
  /** the phases with a tick row, in the result's order */
  phases: string[];
  /**
   * The window of a pinned reflection, at its primary line in this fit however
   * it overlaps, or null where this fit does not calculate it. One without an
   * hkl (a declared peak, or a result saved without them) is its phase's line
   * nearest to where it stood, within a width.
   */
  locate: (pin: Pin) => Peak | null;
  /** A window at an angle, as wide as the peak nearest to it. */
  place: (center: number) => Peak;
  /** What a click at `t` chooses: the tallest peak within `reach`, else the
   *  reflection drawn there, by its primary line. Null where nothing is
   *  calculated. */
  pick: (t: number, reach: number) => Peak | null;
}

/** `RefinementResult.ticks`' row of the declared peaks, which is no phase
 *  (`model/components.py`, `EXTRA_TICK_KEY`). */
export const EXTRA_ROW = "(extra)";
/** A magnetic phase's second tick row; a reflection moves between the two as
 *  its moment is refined. */
const twin = (phase: string) =>
  (phase.endsWith(" (magnetic)") ? phase.slice(0, -" (magnetic)".length) : `${phase} (magnetic)`);
const sameHkl = (a: readonly number[] | null, b: readonly number[] | null) =>
  !!a && !!b && a.length === b.length && a.every((v, i) => v === b[i]);

export function findPeaks(c: Curves): Found {
  const model = netModel(c);
  if (!model || model.tt.length < 3)
    return { peaks: [], phases: [], locate: () => null, pick: () => null,
             place: (center) => ({ center, lo: center - 0.5, hi: center + 0.5, fwhm: 0.1, phase: "", hkl: null,
                                   height: 0, share: 0 }) };
  const { tt, net } = model, n = tt.length;
  const height = (x: number) => (x >= tt[0] && x <= tt[n - 1] ? Math.max(0, net[nearest(tt, x)]) : 0);
  const step = (tt[n - 1] - tt[0]) / (n - 1);

  const tops: { k: number; a: number; b: number; fwhm: number }[] = [];
  for (let k = 1; k < n - 1; k++) {
    if (!(net[k] > 0 && net[k] > net[k - 1] && net[k] >= net[k + 1])) continue;
    let a = k, b = k;
    while (a > 0 && net[a] > net[k] / 2) a--;
    while (b < n - 1 && net[b] > net[k] / 2) b++;
    // where a neighbour holds one side above half height, the other side's
    // width stands for both
    const narrow = Math.max(2 * Math.min(tt[k] - tt[a], tt[b] - tt[k]), 3 * step);
    tops.push({ k, a, b, fwhm: Math.min(tt[b] - tt[a], 2.5 * narrow) });
  }
  // and where another peak stands inside that width, the widths of the peaks
  // around it. A peak alone keeps its own, so a broad phase among sharp ones does
  const widths = tops.map((t) => t.fwhm);
  tops.forEach((t, j) => {
    if (!(tops[j - 1]?.k > t.a || tops[j + 1]?.k < t.b)) return;
    const near = widths.slice(Math.max(0, j - 6), j + 7).sort((p, q) => p - q);
    const x = (near.length - 1) / 4, i = Math.floor(x);
    t.fwhm = Math.min(t.fwhm, 1.3 * (near[i] + (x - i) * ((near[i + 1] ?? near[i]) - near[i])));
  });

  const found = new Map<number, Peak>();
  const make = (center: number, fwhm: number, phase: string, hkl: number[] | null, h: number): Peak => {
    const lo = center - HALF_WIDTHS * fwhm, hi = center + HALF_WIDTHS * fwhm;
    return { center, lo, hi, fwhm, phase, hkl, height: h, share: shareOf(c, tt, lo, hi) };
  };
  const at = Float64Array.from(tops, (t) => tt[t.k]);
  const ticks: Record<string, number[]> = c.header.ticks ?? {};
  const hkls: Record<string, number[][]> = c.header.tick_hkl ?? {};
  const grouped = Object.entries(ticks).map(([phase, row]) =>
    ({ phase, row, groups: hkls[phase] ? byReflection(hkls[phase]) : null }));
  const place = primaryPlace(grouped, height);
  const rows = grouped.map(({ phase, row, groups }) => {
    // past the last angle the longest wavelengths have no image, so a short
    // group still counts from its first
    const lines: Line[] = groups
      ? groups.filter((g) => g.length > place)
        .flatMap((g) => g.map((i) => ({ center: row[i], hkl: hkls[phase][i], primary: row[g[place]] })))
      : row.map((center) => ({ center, hkl: null, primary: center }));
    return { phase, all: lines, lines: lines.filter((r) => height(r.center) > 0) };
  });
  const under: (Line & { phase: string; away: number })[][] = tops.map(() => []);
  for (const { phase, lines } of rows)
    for (const line of lines) {
      const j = nearest(at, line.center), away = Math.abs(at[j] - line.center);
      if (j >= 0 && away <= tops[j].fwhm) under[j].push({ ...line, phase, away });
    }
  // the tallest maximum that is one phase's alone
  const tallest = new Map<string, number>();
  under.forEach((of, j) => {
    if (of.length && of.every((r) => r.phase === of[0].phase))
      tallest.set(of[0].phase, Math.max(tallest.get(of[0].phase) ?? 0, net[tops[j].k]));
  });
  const owner: string[] = [];
  under.forEach((of, j) => {
    if (!of.length) return;
    const r = of.reduce((p, q) =>
      ((tallest.get(q.phase) ?? 0) - (tallest.get(p.phase) ?? 0) || p.away - q.away) > 0 ? q : p);
    owner[j] = r.phase;
    // a Kα2 image stands for its reflection only where both share this top, so
    // another reflection of the phase that does stand here is the peak
    const here = of.filter((o) => o.phase === r.phase && of.some((p) => p.phase === r.phase && p.center === o.primary));
    if (!here.length) return;
    const s = here.reduce((p, q) => (q.away < p.away ? q : p));
    found.set(j, make(s.primary, tops[j].fwhm, s.phase, s.hkl, net[tops[j].k]));
  });
  const out = [...found.values()];
  for (const { phase, lines } of rows) {
    const own = lines.filter((r) => r.center === r.primary);
    if (!own.length || out.some((p) => p.phase === phase)) continue;
    const clear = own.filter((r) => tops.every((t, j) => !owner[j] || Math.abs(at[j] - r.center) > t.fwhm));
    // a declared peak has no hkl to tell its Kα2 image by, and with no area yet
    // its height is a neighbour's tail, so it stands at its first line
    const r = (clear.length ? clear : own)
      .reduce((p, q) => (q.hkl && height(q.center) > height(p.center) ? q : p));
    const j = nearest(at, r.center);
    out.push(make(r.center, j < 0 ? widthAt(tt, net, nearest(tt, r.center)) : tops[j].fwhm, phase, r.hkl,
                  height(r.center)));
  }
  out.sort((p, q) => p.center - q.center);

  /** the width of the peak nearest to an angle */
  const widthNear = (x: number) => (tops.length ? tops[nearest(at, x)].fwhm : widthAt(tt, net, nearest(tt, x)));
  const locate = (pin: Pin): Peak | null => {
    if (!pin.phase) return null;
    for (const phase of [pin.phase, twin(pin.phase)]) {
      const own = (rows.find((r) => r.phase === phase)?.all ?? [])
        .filter((r) => r.center === r.primary && r.center >= tt[0] && r.center <= tt[n - 1]);
      const named = pin.hkl && own.some((r) => r.hkl);
      const near = own.filter((r) => (named ? sameHkl(r.hkl, pin.hkl)
        : Math.abs(r.center - pin.at) <= widthNear(r.center)));
      if (!near.length) continue;
      const { center, hkl } = near.reduce((p, q) => (Math.abs(q.center - pin.at) < Math.abs(p.center - pin.at) ? q : p));
      return make(center, widthNear(center), phase, hkl ?? pin.hkl, height(center));
    }
    return null;
  };
  const pick = (t: number, reach: number): Peak | null => {
    const close = out.filter((p) => Math.abs(p.center - t) <= Math.max(reach, p.fwhm));
    const inReach = close.filter((p) => Math.abs(p.center - t) <= reach);
    if (inReach.length) return inReach.reduce((p, q) => (q.height > p.height ? q : p));
    if (close.length) return close.reduce((p, q) => (Math.abs(q.center - t) < Math.abs(p.center - t) ? q : p));
    // a shoulder, or a Kα2 line, which stands for its reflection
    let found: (Line & { phase: string }) | null = null;
    for (const { phase, lines } of rows)
      for (const r of lines)
        if (Math.abs(r.center - t) <= widthNear(t) && Math.abs(r.center - t) < Math.abs((found?.center ?? Infinity) - t))
          found = { ...r, phase };
    return found && locate({ phase: found.phase, hkl: found.hkl, at: found.primary });
  };
  return { peaks: out, phases: Object.keys(ticks).filter((p) => p !== EXTRA_ROW), locate, pick,
           place: (center) => make(center, widthNear(center), "", null, height(center)) };
}

/** How the opening windows are chosen (WP-2436). */
export type Choosing = "across" | "worst" | "strongest";

/** The fitted channels' first and last 2θ, which the sixths divide. */
export function fittedRange(c: Curves): [number, number] | null {
  const { fitted, two_theta: tt } = c.arrays;
  return fitted?.length ? [tt[fitted[0]], tt[fitted[fitted.length - 1]]] : null;
}

/** The windows a person set, which a choice works round (WP-2436). */
export interface Kept {
  /** pinned, in the order they were pinned: each takes a window */
  pinned?: readonly Peak[];
  /** removed, with nothing in their place: each takes a window and is not drawn */
  emptied?: readonly Peak[];
  /** removed, their place taken since by a peak the person chose */
  gone?: readonly Peak[];
}

/** Whether two peaks would stand in one window. */
const together = (a: Peak, b: Peak) => Math.abs(a.center - b.center) <= 4 * Math.max(a.fwhm, b.fwhm);

/** The peaks a choice may pick: a declared one has no hkl. */
function pickable(peaks: readonly Peak[]): number[] {
  const labelled = peaks.some((p) => p.hkl);
  return peaks.map((_, i) => i).filter((i) => !labelled || peaks[i].hkl);
}

/** The tallest of the peaks `of`, the first of equals. */
const tallestOf = (peaks: readonly Peak[], of: readonly number[]) =>
  of.reduce((a, b) => (peaks[b].height > peaks[a].height ? b : a));

/** The strongest peak in each `n`th of the range that holds one. */
function strongestInEach(peaks: readonly Peak[], [t0, t1]: readonly [number, number], n: number): number[] {
  const parts: number[][] = Array.from({ length: n }, () => []);
  for (const i of pickable(peaks))
    parts[Math.min(n - 1, Math.max(0, Math.floor(((peaks[i].center - t0) / (t1 - t0)) * n)))].push(i);
  return parts.filter((p) => p.length).map((p) => tallestOf(peaks, p));
}

/** The strongest peak in each `n`th of the range. A phase that leaves out then
 *  takes the window of the lowest peak of the phase that has the most, or a
 *  window more where each phase has one. So the tallest peak of the pattern
 *  keeps its window. */
function across(peaks: readonly Peak[], range: readonly [number, number], n: number): number[] {
  const ids = pickable(peaks), out = strongestInEach(peaks, range, n);
  for (const phase of new Set(ids.map((i) => peaks[i].phase))) {
    if (out.some((i) => peaks[i].phase === phase)) continue;
    const own = ids.filter((i) => peaks[i].phase === phase);
    const alone = own.filter((i) => ids.every((o) => peaks[o].phase === phase
      || Math.abs(peaks[o].center - peaks[i].center) > Math.max(peaks[o].fwhm, peaks[i].fwhm)));
    if (out.length >= n) {
      const count = new Map<string, number>();
      for (const i of out) count.set(peaks[i].phase, (count.get(peaks[i].phase) ?? 0) + 1);
      const most = Math.max(...count.values());
      // the last of equals gives way, since the first is the one called tallest
      if (most > 1) out.splice(out.indexOf(out.filter((i) => count.get(peaks[i].phase) === most)
        .reduce((a, b) => (peaks[b].height <= peaks[a].height ? b : a))), 1);
    }
    out.push(tallestOf(peaks, alone.length ? alone : own));
  }
  return out;
}

/**
 * The peaks shown, as ascending indices into `peaks` (WP-2436).
 *
 * `across` is the strongest in each `n`th of the range, with every phase in
 * one. `worst` and `strongest` take the highest share of χ² and
 * the tallest, each clear of the ones before it, so a cluster of peaks takes
 * one window. A declared peak, which has no hkl, is reached by the arrows and
 * never chosen.
 *
 * `kept` holds what the person pinned and removed. None of those is chosen, and
 * each window they take is one fewer here: the peak nearest to a pin gives way
 * to it, as it does when the pin is made, and a pin on one of these peaks takes
 * that peak's window. So the next fit opens on the windows the person left. The indices are those of the windows left to choose.
 */
export function choosePeaks(peaks: readonly Peak[], how: Choosing, range: readonly [number, number] | null,
                            n = SHOWN, kept: Kept = {}): number[] {
  const held = [...kept.pinned ?? [], ...kept.emptied ?? []], away = [...held, ...kept.gone ?? []];
  const free = (i: number) => away.every((o) => !together(o, peaks[i]));
  const ids = pickable(peaks).filter(free);
  const inOrder = (of: number[]) => of.sort((a, b) => a - b);
  if (how !== "across") {
    const slots = Math.max(0, n - held.length);
    const by = how === "worst" ? "share" : "height";
    const out: number[] = [];
    for (const i of [...ids].sort((a, b) => peaks[b][by] - peaks[a][by])) {
      if (out.length === slots) break;
      if (out.every((o) => !together(peaks[o], peaks[i]))) out.push(i);
    }
    return inOrder(out);
  }
  if (!range || !ids.length) return [];
  const opening = across(peaks, range, n), out = opening.filter(free);
  const slots = Math.max(0, Math.max(n, opening.length) - held.length);
  const stands = (h: Peak) => opening.some((i) => together(h, peaks[i]));
  for (const h of [...held.filter((h) => !stands(h)), ...held.filter(stands)]) {
    if (out.length <= slots) break;
    const off = (i: number) => Math.abs(peaks[i].center - h.center);
    out.splice(out.indexOf(out.reduce((a, b) => (off(b) < off(a) ? b : a))), 1);
  }
  return inOrder(out);
}

/** How the windows `shown` were chosen by `choosePeaks`, in one line. */
export function howChosen(how: Choosing, peaks: readonly Peak[], shown: readonly number[],
                          range: readonly [number, number] | null, n = SHOWN, kept: Kept = {}): string {
  if (how === "worst") return "The peaks that add most to χ².";
  if (how === "strongest") return "The tallest peaks in the fit.";
  const lead = "The strongest peak in each sixth of the pattern";
  const best = range ? strongestInEach(peaks, range, n) : [], opening = range ? across(peaks, range, n) : [];
  const pins = kept.pinned ?? [], away = [...pins, ...kept.emptied ?? [], ...kept.gone ?? []];
  const gaveWay = (i: number) => !shown.includes(i) && away.every((o) => !together(o, peaks[i]));
  const left = best.filter(gaveWay).length;
  // a pin on a window of the opening set sent none away
  const phased = best.some((i) => !opening.includes(i)), pushed = opening.some(gaveWay);
  const why = pushed ? `to ${phased ? "pins and phases" : "pins"}` : phased ? "to show every phase" : "";
  if (left && why) return `${lead}. ${left} peak${left > 1 ? "s" : ""} gave way ${why}.`;
  const phases = [...new Set(peaks.filter((p) => p.hkl).map((p) => p.phase))];
  const all = phases.every((p) => [...shown.map((i) => peaks[i]), ...pins].some((o) => o.phase === p));
  return `${lead}${phases.length > 1 && all ? ", with at least one for each phase" : ""}.`;
}

/** The longest line `howChosen` gives with a window pinned, whose room is kept. */
export const LONGEST_HOW = `The strongest peak in each sixth of the pattern. ${SHOWN - 1} peaks gave way to pins and phases.`;

/**
 * The widths the Interactive tab's slider ranges are measured in, and no
 * longer the Peaks graph's windows: the strongest reflection in each of `BINS` equal bins
 * of the fitted range, ranked by the last fit's net height at its position.
 * Every emission line's ticks are read, so a window may centre on a Kα2 line
 * only where that line is the strongest thing in its bin. Empty before a fit.
 */
export function peakWindows(c: Curves, bins = BINS): PeakWindow[] {
  const model = netModel(c);
  if (!model || model.tt.length < 3) return [];
  const { tt, net } = model, t0 = tt[0], t1 = tt[tt.length - 1];
  const best: (PeakWindow | null)[] = new Array(bins).fill(null);
  const ticks: Record<string, number[]> = c.header.ticks ?? {};
  const hkls: Record<string, number[][]> = c.header.tick_hkl ?? {};
  for (const [phase, row] of Object.entries(ticks)) {
    row.forEach((center, i) => {
      if (!(center >= t0 && center <= t1)) return;
      const b = Math.min(bins - 1, Math.floor(((center - t0) / (t1 - t0)) * bins));
      const k = nearest(tt, center), height = net[k];
      if (!(height > 0) || (best[b] && best[b]!.height >= height)) return;
      const fwhm = widthAt(tt, net, k);
      best[b] = { center, fwhm, phase, height, hkl: hkls[phase]?.[i] ?? null,
                  lo: center - HALF_WIDTHS * fwhm, hi: center + HALF_WIDTHS * fwhm };
    });
  }
  return best.filter((w): w is PeakWindow => !!w);
}

/** The widest window peak, which the sliders' default ranges are measured in. */
export function widestFwhm(windows: readonly PeakWindow[]): number {
  return Math.max(0, ...windows.map((w) => w.fwhm));
}

/**
 * `min` and `max` widened to hold a curve between `lo` and `hi` in 2θ, for a
 * fit drawn over the last one on channels of its own (WP-2434). Null is
 * uPlot's "nothing drawn yet". `positive` leaves out what a log scale cannot
 * place.
 */
export function holding(min: number | null, max: number | null, xs: ArrayLike<number>, ys: ArrayLike<number>,
                        lo: number, hi: number, positive = false): [number | null, number | null] {
  for (let i = 0; i < xs.length; i++) {
    const y = ys[i];
    if (xs[i] < lo || xs[i] > hi || !Number.isFinite(y) || (positive && !(y > 0))) continue;
    if (min == null || y < min) min = y;
    if (max == null || y > max) max = y;
  }
  return [min, max];
}

/**
 * The y range a window is drawn on: the data, the last fit and the fits drawn
 * over it (`others`: a compared step, a running fit) inside it, with a tenth
 * of headroom, and never the preview (ruled 2026-11-07).
 */
export function windowRange(xs: ArrayLike<number>, obs: ArrayLike<number>,
                            fit: ArrayLike<number | null>, lo: number, hi: number,
                            others: readonly { tt: ArrayLike<number>; y: ArrayLike<number> }[] = []): [number, number] {
  let top = 0, bottom = Infinity;
  for (let i = 0; i < xs.length; i++) {
    if (xs[i] < lo || xs[i] > hi) continue;
    top = Math.max(top, obs[i], fit[i] ?? -Infinity);
    bottom = Math.min(bottom, obs[i], fit[i] ?? Infinity);
  }
  for (const o of others) [bottom, top] = holding(bottom, top, o.tt, o.y, lo, hi) as [number, number];
  if (!Number.isFinite(bottom)) return [0, 1];
  const base = Math.min(0, bottom);
  return [base, top + (top - base) * 0.1 || 1];
}

/**
 * The peaks alone: the model over its background, channel by channel, for the
 * Peaks graph's "Peak shape alone" (WP-2218). The prototype drew one
 * reflection's profile; no route sends one, so this is every reflection in
 * the window, which is the same curve wherever the window's peak stands alone.
 */
export function netCurve(calc: ArrayLike<number>, bkg: ArrayLike<number> | undefined): Float64Array {
  const out = new Float64Array(calc.length);
  for (let i = 0; i < calc.length; i++) out[i] = calc[i] - (bkg ? bkg[i] : 0);
  return out;
}

/** The y range of a window drawn as peak shape alone: from zero to the last
 *  fit's highest net point inside it, with a tenth of headroom. The preview is
 *  never read, so the comparison keeps the last fit's scale (ruled 2026-11-07). */
export function shapeRange(xs: ArrayLike<number>, net: ArrayLike<number>,
                           lo: number, hi: number): [number, number] {
  let top = 0;
  for (let i = 0; i < xs.length; i++) if (xs[i] >= lo && xs[i] <= hi && net[i] > top) top = net[i];
  return [0, top > 0 ? top * 1.1 : 1];
}
