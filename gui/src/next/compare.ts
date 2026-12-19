/**
 * MVP (agent panel rework): a compared curve's residual and where it differs
 * most from the last fit, both read off the last fit's own payload.
 *
 * The last fit carries Δ and Δ/σ on its fitted channels, so σ = Δ / (Δ/σ)
 * there, and the compared curve's residual is Δ/σ + (calc − compared)/σ. No
 * route sends a second σ. A channel whose Δ/σ is exactly zero has no σ to read
 * and is left out.
 */
import type { Curves } from "rxplot";

export interface Compared {
  tt: ArrayLike<number>;
  y: ArrayLike<number>;
}

/** Linear interpolation of (xs, ys), ascending xs, at x; NaN outside. */
function at(xs: ArrayLike<number>, ys: ArrayLike<number>, x: number): number {
  const n = xs.length;
  if (!n || x < xs[0] || x > xs[n - 1]) return NaN;
  let lo = 0, hi = n - 1;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (xs[mid] <= x) lo = mid; else hi = mid;
  }
  if (xs[hi] === xs[lo]) return ys[lo];
  const f = (x - xs[lo]) / (xs[hi] - xs[lo]);
  return ys[lo] + f * (ys[hi] - ys[lo]);
}

/** On the last fit's channels: their 2θ, the compared curve's Δ/σ, and
 *  (calc − compared)/σ. Null when the payload has no fit. */
export function comparedResidual(curves: Curves | null, cmp: Compared | null):
  { tt: Float64Array; d: Float64Array; diff: Float64Array } | null {
  const a = curves?.arrays as Record<string, ArrayLike<number> | undefined> | undefined;
  if (!a || !cmp || !a.fitted || !a.y_calc || !a.delta || !a.delta_raw) return null;
  const { fitted, y_calc: calc, delta, delta_raw: raw, two_theta: grid } = a as Record<string, ArrayLike<number>>;
  const n = fitted.length;
  const tt = new Float64Array(n), d = new Float64Array(n), diff = new Float64Array(n);
  for (let q = 0; q < n; q++) {
    tt[q] = grid[fitted[q]];
    const sigma = delta[q] !== 0 ? raw[q] / delta[q] : NaN;
    const y = at(cmp.tt, cmp.y, tt[q]);
    diff[q] = (calc[q] - y) / sigma;
    d[q] = delta[q] + diff[q];
  }
  return { tt, d, diff };
}

/** The 2θ where |calc − compared|/σ is largest, or null. */
export function largestDifference(curves: Curves | null, cmp: Compared | null): number | null {
  const r = comparedResidual(curves, cmp);
  if (!r) return null;
  let best = -1, where: number | null = null;
  for (let q = 0; q < r.tt.length; q++) {
    const v = Math.abs(r.diff[q]);
    if (Number.isFinite(v) && v > best) { best = v; where = r.tt[q]; }
  }
  return where;
}
