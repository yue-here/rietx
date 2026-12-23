/**
 * Where another fit differs most from the last one (WP-2398).
 *
 * Both curves carry their own difference from the same data in esd, so the two
 * fits differ by the difference of those, in esd, at each channel. That is the
 * measure the fit itself minimises, so a small change under a strong peak and
 * a large one under a weak peak rank as the data rank them.
 */
import { HALF_WIDTHS, peakWindows, type PeakWindow } from "../lib/peakwin";
import type { Curves } from "./rxplot.mjs";

/** The 2θ window round the channel where the two differ most: as wide on each
 *  side as the Peaks graph's window on the peak nearest to it. Null before a fit, or where they agree
 *  at every channel they share. */
export function differsMost(curves: Curves | null,
                            other: { tt: ArrayLike<number>; delta: ArrayLike<number> } | null):
  [number, number] | null {
  const a = curves?.arrays as Record<string, ArrayLike<number>> | undefined;
  if (!curves || !other || !a?.fitted || !a.delta) return null;
  // the same channel: a live curve's 2θ is sent rounded to 5 decimals, and a
  // synchrotron pattern steps by 0.0005°
  const near = 1e-5;
  let best = 0, at = NaN, q = 0;
  for (let i = 0; i < other.tt.length; i++) {
    const x = other.tt[i];
    while (q < a.fitted.length - 1 && a.two_theta[a.fitted[q]] < x - near) q++;
    if (Math.abs(a.two_theta[a.fitted[q]] - x) > near) continue;
    const d = Math.abs(a.delta[q] - other.delta[i]);
    if (d > best) { best = d; at = x; }
  }
  if (!(best > 0)) return null;
  const nearest = peakWindows(curves).reduce<PeakWindow | null>((w, p) =>
    !w || Math.abs(p.center - at) < Math.abs(w.center - at) ? p : w, null);
  const half = HALF_WIDTHS * (nearest?.fwhm || 0.2);
  return [at - half, at + half];
}
