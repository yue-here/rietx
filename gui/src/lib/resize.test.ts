/**
 * The splitter's arithmetic (WP-1029).
 *
 * jsdom has no layout, so a splitter's *effect* is a screenshot question and
 * only this half can be asserted — which is exactly why it was pulled out of
 * `Console.svelte` into pure functions rather than generalised in place.
 */
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

import { FRAME_MIN, FRAME_MIN_HEIGHT, GRAPHS_MIN_BY_DENSITY, GRIP, MODEL_MIN, MODEL_MIN_BY_DENSITY,
         MODEL_MIN_HEIGHT_BY_DENSITY, SERIES_MIN, SHELL_MIN, axisOf, clampSize, dragged,
         fitColumns, frameShort, frameShortThreshold, frameStacks, frameThreshold, modelStacks, modelThreshold, seriesCompact,
         shellStacks, shellThreshold } from "./resize";

// --- ported cases: the table below is copied verbatim into
// tests/watch_core.test.mjs, because `rietx watch`'s page cannot import this
// module and a copy that is not pinned is a copy that drifts. The two blocks
// are compared character for character by
// tests/test_watch_app.py::test_the_ported_drag_arithmetic_keeps_the_guis_cases,
// so a case edited here fails the page's copy until it follows. Keep the block
// free of types: it has to parse as plain JavaScript too.
const PORTED = [
  // axisOf(grow) — the coordinate a grip reads is the one its pane grows along
  ["axisOf", ["up"], "y"],
  ["axisOf", ["down"], "y"],
  ["axisOf", ["left"], "x"],
  ["axisOf", ["right"], "x"],
  // dragged(start, from, at, grow) — sign only, and the sign is per-edge.
  // Console.svelte's case: the log is below the grip, so dragging *up* makes
  // it taller.
  ["dragged", [150, 400, 340, "up"], 210],
  ["dragged", [150, 400, 460, "up"], 90],
  // the sidebar: its grip is on its left edge and the pane is to the right
  ["dragged", [420, 900, 820, "left"], 500],
  ["dragged", [420, 900, 980, "left"], 340],
  // the model pane's columns: each grip is on the right edge of the column it
  // sizes, so the two directions are both in use in one app
  ["dragged", [300, 300, 380, "right"], 380],
  // clampSize(value, min, keep, available) — the floor
  ["clampSize", [10, 26, 120, 800], 26],
  // and whatever must survive of the pane next door
  ["clampSize", [999, 26, 120, 800], 680],
  // jsdom, or a drag before the first layout: `available` of 0 must not clamp
  // every pane to a negative ceiling, which is what a naive `available - keep`
  // would do — and the same when the container is too small to hold both
  ["clampSize", [400, 26, 120, 0], 400],
  ["clampSize", [400, 26, 120, 100], 400],
  // rounds, so a style attribute is a whole number of pixels
  ["clampSize", [210.6, 26, 120, 0], 211],
];
// --- end ported cases ---

const PORTED_FNS: Record<string, (...a: never[]) => unknown> =
  { axisOf, clampSize, dragged } as unknown as
  Record<string, (...a: never[]) => unknown>;

describe("the arithmetic the rietx watch page also runs", () => {
  it("answers every ported case", () => {
    for (const row of PORTED as unknown as [string, never[], unknown][]) {
      const [name, args, want] = row;
      expect(PORTED_FNS[name](...args), `${name}(${args.join(", ")})`)
        .toBe(want);
    }
  });
});

describe("fitting stored columns into the window they are reopened in", () => {
  it("passes them through when they fit", () => {
    expect(fitColumns([400, 380], 1400, 200, 260)).toEqual([400, 380]);
  });

  it("shrinks them proportionally when they do not", () => {
    // measured in a browser: widths chosen at 1500 px reopened at 1000 px left
    // the third column **24 px** wide.  A drag clamps against the extent it was
    // performed in; a stored width has to be clamped against the one it is
    // rendered in, and no drag is present to do it.
    const fitted = fitColumns([920, 393], 1000, 200, 260)!;
    expect(fitted[0] + fitted[1]).toBeLessThanOrEqual(1000 - 260);
    // the *relative* choice survives, which is the part still worth keeping
    expect(fitted[0] / fitted[1]).toBeCloseTo(920 / 393, 1);
  });

  it("stops at the floor rather than shrinking to nothing", () => {
    expect(fitColumns([900, 900], 500, 200, 260)).toEqual([200, 200]);
  });

  it("leaves them alone when nothing is measurable", () => {
    expect(fitColumns([920, 393], 0)).toEqual([920, 393]);
    expect(fitColumns(null, 1200)).toBeNull();
  });
});

describe("when the model pane becomes one stacked column", () => {
  it("is decided by the three floors, not by a round number", () => {
    // WP-1034 task 1, re-measured WP-1215 when the atom row went from seven
    // columns to eleven: the table's min-content is 642 px on the fluorapatite
    // example, in the widest state it reaches (one atom anisotropic), and the
    // column adds 24 px of padding — so `structure` is a measurement and this
    // number moves when the row does.
    expect(modelThreshold()).toBe(1256);
    expect(modelStacks(modelThreshold() - 1)).toBe(true);
    expect(modelStacks(modelThreshold())).toBe(false);
  });

  it("counts the grips, because they are inside the row it is measuring", () => {
    // found in a browser (WP-1215): the three floors alone came to 1126 and the
    // structure column measured 636 of the 642 its table needs, side-scrolling
    // at exactly the width the threshold exists to protect. The gap was there
    // at 932 too; nobody had put a ruler on it.
    expect(modelThreshold() - 2 * GRIP)
      .toBe(MODEL_MIN.structure + MODEL_MIN.form + MODEL_MIN.view);
    expect(modelStacks(MODEL_MIN.structure + MODEL_MIN.form + MODEL_MIN.view))
      .toBe(true);
  });

  it("stacks at every sidebar width the shell can produce", () => {
    // the clamp floor, a 1000/1200 px window's 38 %, and the clamp ceiling —
    // measured 340 / 380 / 456 / 560, all narrower than three columns need
    for (const width of [340, 380, 456, 560, 720]) {
      expect(modelStacks(width)).toBe(true);
    }
    // …and does not, once the pane has the whole of a wide window
    expect(modelStacks(1500)).toBe(false);
  });

  it("leaves the flex defaults alone when nothing is measurable", () => {
    // jsdom, or the render before the first layout: the same fallback
    // `clampSize` and `fitColumns` make, rather than a stacked pane by accident
    expect(modelStacks(0)).toBe(false);
  });
});

describe("when the staged-series table drops its descriptive columns", () => {
  it("is decided by the measured halves, not by a round number", () => {
    // WP-1016's browser pass: the row is 539 px, of which the four load-bearing
    // columns (#, label, coordinate, the reorder/remove buttons) are 308 and the
    // four descriptive ones are 231.
    expect(SERIES_MIN.core + SERIES_MIN.detail).toBe(539);
    expect(seriesCompact(538)).toBe(true);
    expect(seriesCompact(539)).toBe(false);
  });

  it("reflows at every sidebar width narrower than the clamp ceiling", () => {
    // the panel is the sidebar minus its 20 px of padding, so 559 px of column
    // is where the full table fits exactly — which is the `clamp(340px, 38%,
    // 560px)` ceiling, i.e. the shipped default just holds it
    for (const width of [320, 340, 436, 460, 538]) {
      expect(seriesCompact(width)).toBe(true);
    }
    expect(seriesCompact(540)).toBe(false);
    expect(seriesCompact(1480)).toBe(false);   // the full-window hatch
  });

  it("keeps the full table when nothing is measurable", () => {
    // jsdom, or before the first layout: the same fallback every other
    // measurement here makes, rather than a reflowed table by accident
    expect(seriesCompact(0)).toBe(false);
  });
});

describe("the window's one-column threshold (WP-2123)", () => {
  it("is the sum of the two panels' floors", () => {
    expect(shellThreshold()).toBe(SHELL_MIN.graphs + SHELL_MIN.side);
    expect(shellThreshold()).toBe(760);
    expect(shellStacks(shellThreshold() - 1)).toBe(true);
    expect(shellStacks(shellThreshold())).toBe(false);
  });

  it("stays side by side while nothing is measurable", () => {
    expect(shellStacks(0)).toBe(false);
  });
});

describe("the rebuilt frame's one-column threshold (WP-2231)", () => {
  it("is the sum of the two panels' floors", () => {
    expect(frameThreshold()).toBe(FRAME_MIN.graphs + FRAME_MIN.model);
    expect(frameThreshold()).toBe(852);
    expect(frameStacks(frameThreshold() - 1)).toBe(true);
    expect(frameStacks(frameThreshold())).toBe(false);
  });

  it("takes the model's floor from the grip that holds it", () => {
    // the grip's `min` is the number, read off the frame: a floor restated in
    // two places goes stale in one of them (WP-1215)
    const svelte = readFileSync(
      fileURLToPath(new URL("../next/Frame.svelte", import.meta.url)), "utf-8");
    expect(svelte).toContain("min={stacked ? modelMinHeight : modelMin}");
    expect(svelte).toContain("const modelMin = $derived(MODEL_MIN_BY_DENSITY[density]);");
    // a width stored under an older or another stop's floor opens at this one
    expect(svelte).toContain("`0 1 ${Math.max(modelWidth, modelMin)}px`");
    expect(svelte).not.toMatch(/keep=\{360\}|min=\{360\}/);
  });

  it("hands the graphs' floor to the window as one custom property", () => {
    // `main.ts` writes it and `next.css` reads it; a rename on one side drops
    // the floor in silence, and no browser test runs in CI (WP-2231)
    const main = readFileSync(
      fileURLToPath(new URL("../next/main.ts", import.meta.url)), "utf-8");
    const css = readFileSync(
      fileURLToPath(new URL("../next/next.css", import.meta.url)), "utf-8");
    expect(main).toContain('setProperty("--frame-min-width", `${FRAME_MIN.graphs}px`)');
    expect(css).toMatch(/#app \{[^}]*min-width: var\(--frame-min-width\);/);
  });

  it("stays side by side while nothing is measurable", () => {
    expect(frameStacks(0)).toBe(false);
  });

  // Settings' Density (2026-12-17) widens the strip's words, so its floor
  // moves with the stop; the default stop is the floor above, unchanged
  it("takes the graphs' floor of the density in force", () => {
    expect(GRAPHS_MIN_BY_DENSITY.default).toBe(FRAME_MIN.graphs);
    expect(GRAPHS_MIN_BY_DENSITY.reading).toBeGreaterThan(FRAME_MIN.graphs);
    expect(GRAPHS_MIN_BY_DENSITY.compact).toBeLessThan(FRAME_MIN.graphs);
    expect(frameThreshold(GRAPHS_MIN_BY_DENSITY.reading)).toBe(868);
    expect(frameStacks(858, GRAPHS_MIN_BY_DENSITY.reading)).toBe(true);
    expect(frameStacks(858)).toBe(false);
    const svelte = readFileSync(
      fileURLToPath(new URL("../next/Frame.svelte", import.meta.url)), "utf-8");
    expect(svelte).toContain("frameStacks(windowWidth, graphsMin, modelMin)");
    expect(svelte).toContain("keep={stacked ? FRAME_MIN_HEIGHT : graphsMin}");
    // the window's own floor never passes the default stop's: a window that
    // narrow has its graph tabs in the rail, whatever the words' size
    expect(svelte).toContain("Math.min(graphsMin, GRAPHS_MIN_BY_DENSITY.default)");
  });

  // the model's floor is the action bar at its narrowest at the stop's
  // words (2026-12-17): at 360 px its Refine button left the panel
  it("takes the model's floor of the density in force", () => {
    expect(MODEL_MIN_BY_DENSITY.default).toBe(FRAME_MIN.model);
    expect(MODEL_MIN_BY_DENSITY.reading).toBeGreaterThan(FRAME_MIN.model);
    expect(MODEL_MIN_BY_DENSITY.compact).toBeLessThan(FRAME_MIN.model);
    expect(frameThreshold(GRAPHS_MIN_BY_DENSITY.reading, MODEL_MIN_BY_DENSITY.reading)).toBe(890);
    expect(frameStacks(882, GRAPHS_MIN_BY_DENSITY.reading, MODEL_MIN_BY_DENSITY.reading)).toBe(true);
    expect(frameStacks(820, GRAPHS_MIN_BY_DENSITY.compact, MODEL_MIN_BY_DENSITY.compact)).toBe(false);
  });
});

describe("the stacked frame's one-pane threshold (WP-2409)", () => {
  const svelte = () => readFileSync(
    fileURLToPath(new URL("../next/Frame.svelte", import.meta.url)), "utf-8");

  it("is the sum of the two panes' height floors", () => {
    expect(frameShortThreshold()).toBe(FRAME_MIN_HEIGHT + MODEL_MIN_HEIGHT_BY_DENSITY.default);
    expect(frameShortThreshold()).toBe(593);
    expect(frameShort(frameShortThreshold() - 1)).toBe(true);
    expect(frameShort(frameShortThreshold())).toBe(false);
  });

  // the measured case: 800 x 800 leaves 735 px of room, and the Console open
  // at its default 200 px leaves 535, where the agent's list was 47 px high
  it("holds one pane at 800 x 800 with the Console open, and both with it shut", () => {
    expect(frameShort(535)).toBe(true);
    expect(frameShort(735)).toBe(false);
  });

  it("shows both while nothing is measurable", () => {
    expect(frameShort(0)).toBe(false);
  });

  it("takes the model's floor of the density in force", () => {
    expect(MODEL_MIN_HEIGHT_BY_DENSITY.reading).toBeGreaterThan(MODEL_MIN_HEIGHT_BY_DENSITY.default);
    expect(MODEL_MIN_HEIGHT_BY_DENSITY.compact).toBeLessThan(MODEL_MIN_HEIGHT_BY_DENSITY.default);
    expect(frameShort(594, FRAME_MIN_HEIGHT, MODEL_MIN_HEIGHT_BY_DENSITY.reading)).toBe(true);
    expect(frameShort(592, FRAME_MIN_HEIGHT, MODEL_MIN_HEIGHT_BY_DENSITY.compact)).toBe(false);
    const text = svelte();
    expect(text).toContain("const modelMinHeight = $derived(MODEL_MIN_HEIGHT_BY_DENSITY[density]);");
    expect(text).toContain("frameShort(room, FRAME_MIN_HEIGHT, modelMinHeight)");
  });

  // a floor the stylesheet does not hold is not a floor: the model's stacked
  // minimum and its grip's are the one number above
  it("is the floor the model's stacked minimum holds", () => {
    const text = svelte();
    expect(text).toContain('style:--model-min-h="{modelMinHeight}px"');
    expect(text).toMatch(/\.app\.stacked > \.model \{[^}]*min-height: var\(--model-min-h\);/);
    expect(text).toContain("keep={stacked ? FRAME_MIN_HEIGHT : graphsMin}");
  });
});
