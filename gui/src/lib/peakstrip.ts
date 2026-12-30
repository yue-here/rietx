/**
 * The Peaks graph's overview strip (WP-2436, the maintainer's design of
 * 2026-12-30): where its numbers stand, how red its lower band is, and what a
 * typed 2θ range means. Its zoom and pan are the chart module's steps
 * (`next/background.ts`: `wheelZoom`, `within`).
 */

import { readNumber } from "./interactive";

export type Span = [number, number];

/**
 * Where numbers stand that belong at the pixels `at`, `gap` apart or more and
 * whole inside `width`: each as near its place as the others let it, so a close
 * group fans out about its own middle. In the order given. Closer than `gap`
 * only where `width` cannot hold them.
 */
export function fanOut(at: readonly number[], gap: number, width: number): number[] {
  const order = at.map((_, i) => i).sort((a, b) => at[a] - at[b]);
  const step = Math.min(gap, width / Math.max(1, at.length));
  // less its place in the row, no number may stand left of the one before it.
  // Neighbours that would are drawn together, at their mean
  const groups: { sum: number; n: number }[] = [];
  order.forEach((i, k) => {
    groups.push({ sum: at[i] - k * step, n: 1 });
    for (let j = groups.length - 1; j > 0 && groups[j - 1].sum / groups[j - 1].n > groups[j].sum / groups[j].n; j--) {
      const { sum, n } = groups.pop()!;
      groups[j - 1] = { sum: groups[j - 1].sum + sum, n: groups[j - 1].n + n };
    }
  });
  const lo = step / 2, hi = width - step / 2 - (at.length - 1) * step;
  const out: number[] = new Array(at.length);
  let k = 0;
  for (const { sum, n } of groups)
    for (let q = 0; q < n; q++, k++) out[order[k]] = Math.min(hi, Math.max(lo, sum / n)) + k * step;
  return out;
}

/** A misfit under this many squared esd a channel is not marked, and one of
 *  `RED_FULL` is the full red: the approved drawing's scale. */
export const RED_FROM = 2.5;
export const RED_FULL = 14.5;

/**
 * How red each of `n` equal parts of `span` is, 0 to 1, by the root mean square
 * of its channels' difference in esd. Where a part is worse than `RED_FULL` the
 * worst one takes the full red, so a poor fit still shows where it is worst.
 */
export function misfit(tt: ArrayLike<number>, delta: ArrayLike<number>, [lo, hi]: Span, n: number): Float64Array {
  const sum = new Float64Array(n), count = new Int32Array(n);
  for (let q = 0; q < tt.length; q++) {
    const b = tt[q] === hi ? n - 1 : Math.floor(((tt[q] - lo) / (hi - lo)) * n);
    if (b < 0 || b >= n || !Number.isFinite(delta[q])) continue;
    sum[b] += delta[q] * delta[q];
    count[b]++;
  }
  const rms = sum.map((s, b) => (count[b] ? Math.sqrt(s / count[b]) : 0));
  const from = Math.sqrt(RED_FROM), full = rms.reduce((a, b) => Math.max(a, b), Math.sqrt(RED_FULL));
  return rms.map((r) => Math.max(0, (r - from) / (full - from)));
}

/** A peak's share of χ², 0 to 1, as the page says it: two figures. */
export function shareText(share: number): string {
  const pct = share * 100;
  return pct < 0.01 ? "under 0.01 %" : `${pct < 9.95 ? pct.toPrecision(2) : pct.toFixed(0)} %`;
}

/** A typed 2θ, with or without its ° sign. NaN where it is no number. */
export const readAngle = (text: string): number => readNumber(text.trim().replace(/°$/, ""));

/** Why a typed 2θ is not one the pattern has, or "". */
export function offPattern(v: number, [t0, t1]: Span): string {
  if (!Number.isFinite(v)) return "Type a number of degrees.";
  // the ends as the page writes them, which may round past the last channel
  return v < t0 - 0.005 || v > t1 + 0.005 ? `The pattern runs from ${t0.toFixed(2)}° to ${t1.toFixed(2)}°.` : "";
}

/** The range with one end typed anew, or why it is refused. Null is the whole
 *  pattern. */
export function typedEnd(side: "lo" | "hi", v: number, view: Span, extent: Span): { view: Span | null } | { why: string } {
  const why = offPattern(v, extent);
  if (why) return { why };
  const at = Math.min(extent[1], Math.max(extent[0], v));
  if (side === "lo" ? !(at < view[1]) : !(at > view[0]))
    return { why: side === "lo" ? `The start must be below ${view[1].toFixed(2)}°.`
      : `The end must be above ${view[0].toFixed(2)}°.` };
  const next: Span = side === "lo" ? [at, view[1]] : [view[0], at];
  // an end typed as the page writes the pattern's own is that end
  const near = (a: number, b: number) => Math.abs(a - b) < 0.005;
  return { view: near(next[0], extent[0]) && near(next[1], extent[1]) ? null : next };
}
