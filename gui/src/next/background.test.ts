import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

import * as rxplot from "rxplot";
import { CLICK_PX, DEFAULT_TERMS, LAMBDA_STOPS, UNI_PX, addEcho, curveEcho, deleteEcho,
         deleteRefusal, dragSpan, heldWith, insertAt, kindEcho, knots, lambdaStop,
         manualBackground, moveEcho, movedHolds, pendingHolds, pixelRound,
         pointAt, switchKind, termsEcho, wheelZoom, withCurve, withOps, withPointAdded, withPointDeleted,
         withPointMoved, withTerms, within, zoomBox, type PointOp } from "./background";

/** `BackgroundPSpline.for_range`'s answers, written by `tests/test_gui_background.py`. */
const corpus: { cases: Array<{ lo: number; hi: number; breakpoints: number[]; n_coefficients: number;
                               lambda_smooth: number; lambda_units: string }> } = JSON.parse(
  readFileSync(fileURLToPath(new URL("../../../tests/data/gui/background_cases.json", import.meta.url)),
               "utf-8"));

const cheb = (n: number) => ({
  geometry: { kind: "bragg_brentano" },
  background: { kind: "chebyshev",
                coefficients: Array.from({ length: n }, (_, k) => ({ value: k + 1, vary: true })) },
});

describe("the rebuilt Background graph's controls (WP-2218)", () => {
  it("cuts or extends the Chebyshev, keeping the terms it has", () => {
    const ins = cheb(4);
    const more = withTerms(ins, 6);
    expect(more.background.coefficients.map((c: any) => c.value)).toEqual([1, 2, 3, 4, 0, 0]);
    expect(more.background.coefficients[5].vary).toBe(true);
    expect(withTerms(ins, 2).background.coefficients.map((c: any) => c.value)).toEqual([1, 2]);
    // a copy: the instrument handed in is not edited
    expect(ins.background.coefficients).toHaveLength(4);
  });

  it("places the P-spline's knots as for_range does", () => {
    // BackgroundPSpline.for_range(15, 130): round(115 / 5) + 1 = 24 knots
    const k = knots(15, 130);
    expect(k).toHaveLength(24);
    expect(k[0]).toBe(15);
    expect(k[23]).toBeCloseTo(130, 12);
    expect(knots(10, 11)).toEqual([10, 11]);
    // a half rounds to even, as Python's round does: round(2.5) = 2
    expect(knots(10, 22.5)).toHaveLength(3);
    expect(knots(10, 27.5)).toHaveLength(5);
  });

  it("switches type to a fresh background of the other kind", () => {
    const spline = switchKind(cheb(6), "pspline", 15, 130);
    expect(spline.background.kind).toBe("pspline");
    expect(spline.background.coefficients).toHaveLength(spline.background.breakpoints.length + 2);
    expect(spline.background.lambda_smooth).toBe(1);
    expect(spline.geometry.kind).toBe("bragg_brentano");
    const back = switchKind(spline, "chebyshev", 15, 130);
    expect(back.background).toEqual({
      kind: "chebyshev",
      coefficients: Array.from({ length: DEFAULT_TERMS }, () => ({ value: 0, vary: true })) });
  });

  it("puts any λ on the nearest stop", () => {
    expect(LAMBDA_STOPS[lambdaStop(1)]).toBe(1);
    expect(LAMBDA_STOPS[lambdaStop(30)]).toBe(1e2);
    expect(LAMBDA_STOPS[lambdaStop(5e6)]).toBe(1e6);
    expect(lambdaStop(0)).toBe(0);
  });

  it("fetches the band with every pending hold, globs and other parameters' too", () => {
    const holds = new Map([
      ["instrument.background.c3", true],
      ["instrument.background.c1", true],
      ["instrument.background.c2", false],
      ["phases.0.cell.a", true],
      ["phases.0.atoms.O1.dof.*", true],
    ]);
    expect(pendingHolds(holds)).toEqual(["instrument.background.c1", "instrument.background.c3",
                                         "phases.0.atoms.O1.dof.*", "phases.0.cell.a"]);
  });

  it("reads a chip held through a pending glob, its own entry first", () => {
    const holds = new Map([["instrument.background.*", true], ["instrument.background.c2", false]]);
    expect(heldWith("instrument.background.c4", false, holds)).toBe(true);
    expect(heldWith("instrument.background.c2", true, holds)).toBe(false);
    expect(heldWith("instrument.background.c4", true, new Map())).toBe(true);
  });

  it("builds the P-spline for_range builds, case for case", () => {
    expect(corpus.cases.length).toBeGreaterThan(5);
    for (const c of corpus.cases) {
      expect(knots(c.lo, c.hi)).toEqual(c.breakpoints);
      const bg = switchKind(cheb(6), "pspline", c.lo, c.hi).background;
      expect(bg.breakpoints).toEqual(c.breakpoints);
      expect(bg.coefficients).toHaveLength(c.n_coefficients);
      expect([bg.lambda_smooth, bg.lambda_units]).toEqual([c.lambda_smooth, c.lambda_units]);
    }
  });

  it("echoes the Python each edit runs, the kept values and the bounds sent", () => {
    expect(termsEcho(6, 4)).toBe("instrument.background.coefficients = instrument.background.coefficients[:4]");
    expect(termsEcho(6, 8)).toBe(
      "instrument.background.coefficients += [Parameter(value=0.0, vary=True) for _ in range(2)]");
    expect(kindEcho("pspline", 5.0012345678, 130)).toBe(
      "instrument.background = BackgroundPSpline.for_range(5.0012345678, 130.0, vary=True)");
    expect(kindEcho("chebyshev", 5, 130)).toBe(`instrument.background = BackgroundChebyshev.with_terms(${DEFAULT_TERMS}, vary=True)`);
  });
});

const manual = (tt: number[], held = false) => ({
  geometry: { kind: "bragg_brentano" },
  background: { kind: "manual", curve: "cubic", two_theta: tt,
                heights: tt.map((t) => ({ value: t * 10, vary: !held })) },
});

describe("the manual background's points (WP-2382)", () => {
  it("switches type to a manual background through the seed, every height refined", () => {
    const seed = { two_theta: [10, 35, 60], heights: [5, 4, 3] };
    const next = switchKind(manual([1, 2]), "manual", 10, 60, seed);
    expect(next.background).toEqual({
      kind: "manual", curve: "cubic", two_theta: [10, 35, 60],
      heights: [{ value: 5, vary: true }, { value: 4, vary: true }, { value: 3, vary: true }] });
    expect(() => switchKind(manual([1, 2]), "manual", 10, 60)).toThrow();
    expect(kindEcho("manual", 10, 60, seed)).toBe(
      "instrument.background = BackgroundManual.from_points([10.0, 35.0, 60.0], [5.0, 4.0, 3.0], vary=True)");
    // from_points sorts, and so does this
    expect(manualBackground([3, 1], [30, 10], "linear").two_theta).toEqual([1, 3]);
  });

  it("rounds a value read off the pointer to what one pixel resolves", () => {
    expect(pixelRound(31.23456, 0.14)).toBe(31.2);
    expect(pixelRound(31.23456, 0.014)).toBe(31.23);
    expect(pixelRound(812.37, 3.2)).toBe(812);
    expect(pixelRound(812.37, 0)).toBe(812.37);
  });

  it("adds a point in 2θ order, refined, and refuses one where a point is", () => {
    const ins = manual([10, 20, 30]);
    const made = withPointAdded(ins, 15, 77)!;
    expect(made.index).toBe(1);
    expect(made.next.background.two_theta).toEqual([10, 15, 20, 30]);
    expect(made.next.background.heights[1]).toEqual({ value: 77, vary: true });
    expect(ins.background.two_theta).toHaveLength(3);
    expect(withPointAdded(ins, 20, 1)).toBeNull();
    expect(insertAt([{ two_theta: 10 }], 40)).toBe(1);
  });

  it("moves and deletes a point, keeping the others' flags", () => {
    const ins = manual([10, 20, 30], true);
    const moved = withPointMoved(ins, 1, 22, 5);
    expect(moved.background.two_theta).toEqual([10, 22, 30]);
    expect(moved.background.heights[1]).toEqual({ value: 5, vary: false });
    const cut = withPointDeleted(ins, 1);
    expect(cut.background.two_theta).toEqual([10, 30]);
    expect(cut.background.heights.map((h: any) => h.value)).toEqual([100, 300]);
    expect(withCurve(ins, "linear").background.curve).toBe("linear");
  });

  it("keeps an end point at its end and an inner one between its neighbours", () => {
    const pts = [10, 20, 30].map((two_theta) => ({ two_theta }));
    expect(dragSpan(pts, 0, 0.01)).toEqual([10, 10]);
    expect(dragSpan(pts, 2, 0.01)).toEqual([30, 30]);
    expect(dragSpan(pts, 1, 0.01)).toEqual([10.01, 29.99]);
  });

  it("refuses to delete an end point or the second-last point", () => {
    expect(deleteRefusal(5, 2)).toBeNull();
    expect(deleteRefusal(5, 0)).toMatch(/end point/);
    expect(deleteRefusal(5, 4)).toMatch(/end point/);
    expect(deleteRefusal(2, 1)).toBe("Two points are the minimum");
  });

  it("carries a pending hold to its point's new path", () => {
    const holds = new Map([["instrument.background.h2", true], ["instrument.background.h4", false],
                           ["phases.0.scale", true]]);
    const renamed = { "instrument.background.h2": "instrument.background.h3",
                      "instrument.background.h4": "instrument.background.h5" };
    const server = (p: string) => p === "instrument.background.h4";
    expect(movedHolds(holds, renamed, server)).toEqual([
      ["instrument.background.h3", true, false], ["instrument.background.h5", false, true]]);
    expect(movedHolds(holds, {}, server)).toEqual([]);
  });

  it("echoes the Python each point edit runs", () => {
    expect(addEcho(2, 31.25, 812)).toBe("instrument.background.two_theta.insert(2, 31.25); "
      + "instrument.background.heights.insert(2, Parameter(value=812.0, vary=True))");
    expect(moveEcho(1, 22, 5.5)).toBe(
      "instrument.background.two_theta[1] = 22.0; instrument.background.heights[1].value = 5.5");
    expect(deleteEcho(3)).toBe(
      "del instrument.background.two_theta[3], instrument.background.heights[3]");
    expect(curveEcho("linear")).toBe('instrument.background.curve = "linear"');
  });
});

describe("the point edits on their way (WP-2431)", () => {
  const point = (tt: number, height = 5) =>
    ({ path: `h${tt}`, two_theta: tt, height, held: false });
  const at = (ops: PointOp[]) =>
    withOps([point(10), point(20), point(30)], ops).map((p) => [p.two_theta, p.height]);

  it("draws each at once, in the order made", () => {
    expect(at([{ kind: "add", tt: 15, h: 7 }, { kind: "move", from: 15, tt: 16, h: 8 },
               { kind: "delete", from: 20 }])).toEqual([[10, 5], [16, 8], [30, 5]]);
    // one on its way has no path to hold yet
    expect(withOps([point(10)], [{ kind: "add", tt: 15, h: 7 }])[1].path).toBeNull();
  });

  it("changes nothing where the answer has the edit already", () => {
    expect(at([{ kind: "add", tt: 20, h: 5 }])).toEqual([[10, 5], [20, 5], [30, 5]]);
    expect(at([{ kind: "delete", from: 25 }])).toEqual([[10, 5], [20, 5], [30, 5]]);
    expect(at([{ kind: "move", from: 25, tt: 26, h: 1 }])).toEqual([[10, 5], [20, 5], [30, 5]]);
  });

  it("finds a point by its 2θ, whatever was added before it", () => {
    expect(pointAt({ background: { two_theta: [10, 15, 20] } }, 20)).toBe(2);
    expect(pointAt({ background: { two_theta: [10, 20] } }, 15)).toBe(-1);
    expect(pointAt({ background: { kind: "chebyshev" } }, 15)).toBe(-1);
  });
});

describe("the Background graph's zoom (WP-2431)", () => {
  const g = { L: 50, T: 10, pw: 500, ph: 300, x0: 10, x1: 110, lo: 0, hi: 300 };

  it("uses the chart module's two distances", () => {
    expect([CLICK_PX, UNI_PX]).toEqual([rxplot.CLICK, rxplot.UNI]);
  });

  it("zooms both axes for a box and one for a flat or a narrow drag", () => {
    expect(zoomBox(g, 100, 100, 200, 160)).toEqual({ x: [100, 200], y: [100, 160] });
    expect(zoomBox(g, 200, 100, 100, 110)).toEqual({ x: [100, 200], y: null });
    expect(zoomBox(g, 100, 160, 110, 100)).toEqual({ x: null, y: [100, 160] });
    expect(zoomBox(g, 100, 100, 112, 105)).toEqual({ x: [100, 112], y: null });
    // a drag off the plot stops at its edge
    expect(zoomBox(g, 100, 100, 900, 900)).toEqual({ x: [100, 550], y: [100, 310] });
    // one that came back to its start, or left by the edge it began at, is no zoom
    expect(zoomBox(g, 100, 100, 100, 100)).toEqual({ x: null, y: null });
    expect(zoomBox(g, 52, 100, 10, 103)).toEqual({ x: null, y: null });
  });

  it("keeps the view inside the pattern, and the whole of it is no zoom", () => {
    expect(within([20, 40], [10, 110])).toEqual([20, 40]);
    expect(within([0, 40], [10, 110])).toEqual([10, 50]);
    expect(within([100, 140], [10, 110])).toEqual([70, 110]);
    expect(within([5, 200], [10, 110])).toBeNull();
  });

  it("turns the wheel about the pointer", () => {
    const [a, b] = wheelZoom([10, 110], 35, -400);
    expect((35 - a) / (b - a)).toBeCloseTo(0.25, 12);
    expect(b - a).toBeCloseTo(100 * Math.exp(-0.8), 10);
  });
});
