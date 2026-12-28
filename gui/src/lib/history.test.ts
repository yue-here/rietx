/** A step's labels, numbers and colours, asserted without a DOM. */
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

import {
  DIFF_CAP, LANE_HUES, PATH_CHARS, PERCENT_CHARS, PLACES, VALUE_CHARS, diffRows,
  formatDelta, isDiscarded, passChips, passVerdict, formatFor, formatPercent, formatSide, laneColor,
  nodeLabel, rwpDelta, type HistoryNode,
} from "./history";

function node(id: string, parents: string[], over: Partial<HistoryNode> = {}): HistoryNode {
  return {
    id, parents, children: [], label: "", created_utc: "2026-07-30T00:00:00Z",
    kind: "stage", name: id, action: { kind: "stage", turn_on: [], turn_off: [] },
    api_call: `ref.run_stage(data, rx.Stage('${id}', []))`,
    status: "converged", n_iterations: 4, rwp: null, gof: null, n_free: null,
    n_diagnostics: 0, diagnostics: [], tags: [], scores: {}, notes: {},
    ...over,
  };
}

describe("node labels and badges", () => {
  it("says what the action was, not what the node is called", () => {
    expect(nodeLabel(node("n0", [], { kind: "root" }))).toBe("root");
    expect(nodeLabel(node("n1", [], { kind: "stage", name: "cell" }))).toBe("cell");
    expect(nodeLabel(node("n2", [], {
      kind: "set_vary", action: { turn_on: ["a", "b", "c"], turn_off: [] },
    }))).toBe("free 3 paths");
    expect(nodeLabel(node("n3", [], {
      kind: "set_vary", action: { turn_on: [], turn_off: ["a"] },
    }))).toBe("fix 1 path");
    expect(nodeLabel(node("n4", [], {
      kind: "set_value", action: { values: { a: 1, b: 2 } },
    }))).toBe("set 2 values");
    expect(nodeLabel(node("n5", [], { kind: "edit_model", name: "zero guess" })))
      .toBe("zero guess");
  });

  it("compares Rwp against the first parent only", () => {
    const nodes = [
      node("n0", [], { kind: "root" }),
      node("n1", ["n0"], { rwp: 0.2 }),
      node("n2", ["n1"], { rwp: 0.12 }),
      node("n3", ["n2", "n1"], { kind: "merge", rwp: 0.11 }),
    ];
    const by = new Map(nodes.map((n) => [n.id, n]));
    expect(rwpDelta(nodes[1], by)).toBeNull();          // the root has no Rwp
    expect(rwpDelta(nodes[2], by)).toBeCloseTo(-0.08, 12);
    // the merge's second parent is a rival strategy, not a predecessor
    expect(rwpDelta(nodes[3], by)).toBeCloseTo(-0.01, 12);
  });
});

describe("the two-node diff", () => {
  it("ranks by relative move and puts an appearing parameter first", () => {
    const rows = diffRows({
      "phases.0.cell.a": [4.1566, 4.1568],
      "instrument.profile.w": [0.00025, 0.0005],
      "phases.1.scale": [null, 0.001],
    });
    expect(rows.map((r) => r.path)).toEqual([
      "phases.1.scale",          // absent on one side: Infinity, sorts first
      "instrument.profile.w",    // +100 %
      "phases.0.cell.a",         // +5e-5
    ]);
    expect(rows[0].delta).toBeNull();
    expect(rows[1].delta).toBeCloseTo(0.00025, 12);
  });

  it("reads a non-finite value that crossed the wire as a string", () => {
    const [row] = diffRows({ "instrument.profile.y": ["-Infinity", 0] });
    expect(row.a).toBe(-Infinity);
    expect(row.delta).toBe(Infinity);
  });

  it("filters by path substring", () => {
    const diff = { "phases.0.cell.a": [1, 2], "instrument.zero_shift": [0, 0.01] };
    expect(diffRows(diff, "cell").map((r) => r.path)).toEqual(["phases.0.cell.a"]);
    expect(diffRows(diff, "nothing")).toEqual([]);
  });
});

describe("lane colours", () => {
  it("rotates hue and repeats rather than crowding the wheel", () => {
    // five, 72° apart: at `--lane-c` a sixth would land inside the phase
    // palette's 0.13 floor (`tests/test_gui_palette.py` does that arithmetic)
    expect(LANE_HUES).toHaveLength(5);
    for (let i = 1; i < LANE_HUES.length; i += 1) {
      expect((LANE_HUES[i] - LANE_HUES[i - 1] + 360) % 360).toBe(72);
    }
    expect(laneColor(0)).toBe("oklch(var(--lane-l) var(--lane-c) 250)");
    expect(laneColor(5)).toBe(laneColor(0));
    expect(laneColor(-1)).toBe(laneColor(4));
  });
});

const CORPUS = JSON.parse(
  readFileSync(fileURLToPath(new URL("../../../tests/data/gui/help_keys.json",
                                    import.meta.url)), "utf-8"),
) as { keys: string[] };

/** A concrete path of the family `glob` names — every `*` filled in. */
function sample(glob: string): string {
  return glob.replace(/\.\*\./g, ".0.").replace(/\*$/, "0");
}

describe("the compare table's numbers", () => {
  it("declares a format for every parameter family and no others", () => {
    // the fnmatch/help mechanism: python owns the vocabulary, TypeScript proves
    // it can state it.  A new family fails here until it is given a format, and
    // a renamed one cannot leave an entry behind describing a name that is gone.
    const families = CORPUS.keys
      .filter((key) => key.startsWith("parameters:"))
      .map((key) => key.slice("parameters:".length));
    expect(Object.keys(PLACES).sort()).toEqual([...families].sort());
  });

  it("lands a real path on its own family", () => {
    for (const glob of Object.keys(PLACES)) {
      expect(formatFor(sample(glob)), glob).toBe(PLACES[glob]);
    }
    expect(formatFor("pawley.0.intensity")).toBe("exp");   // outside the vocabulary
  });

  it("keeps the column's width whatever the magnitude", () => {
    // the width is the promise `--w-val` hands to the CSS, so the formatter has
    // to keep it: a background term of 1e5 at three places is thirteen
    // characters, and the answer is exponential rather than a pushed column
    const spread = [0, 1e-9, 1.5e-4, 0.5, 4.15678, 999.999, 1.2345e5, 6.7e12];
    for (const glob of Object.keys(PLACES)) {
      const path = sample(glob);
      for (const magnitude of spread) {
        for (const value of [magnitude, -magnitude]) {
          expect(formatSide(path, value).length, `${path} ${value}`)
            .toBeLessThanOrEqual(VALUE_CHARS);
          expect(formatDelta(path, value).length, `${path} Δ${value}`)
            .toBeLessThanOrEqual(VALUE_CHARS);
          expect(formatPercent(4.1566, value).length, `${path} %${value}`)
            .toBeLessThanOrEqual(PERCENT_CHARS);
        }
      }
    }
  });

  it("writes a family at one width, so its decimal points line up", () => {
    expect(formatSide("phases.0.cell.a", 4.1566)).toBe("4.15660");
    expect(formatSide("phases.0.cell.a", 4.1568)).toBe("4.15680");
    expect(formatSide("phases.0.atoms.Ca1.biso", 0.5)).toBe("0.500");
    expect(formatSide("phases.0.scale", 0.000123456)).toBe("1.2346e-4");
    expect(formatSide("phases.0.cell.a", null)).toBe("—");
    expect(formatSide("instrument.profile.w", -Infinity)).toBe("-Infinity");
  });

  it("signs the difference and says nothing where there is none to say", () => {
    expect(formatDelta("phases.0.cell.a", 0.0002)).toBe("+0.00020");
    expect(formatDelta("phases.0.cell.a", -0.0002)).toBe("-0.00020");
    expect(formatDelta("phases.0.cell.a", null)).toBe("new");
  });

  it("gives the percentage enough figures to show a refinement", () => {
    // 12 ppm on a cell length is a real result and `0.00%` is not a way to
    // say it — three significant figures, exponential outside [1e-3, 1e3)
    expect(formatPercent(4.1566, 0.0002)).toBe("+0.00481%");
    expect(formatPercent(0.00025, 0.00025)).toBe("+100%");
    expect(formatPercent(4.1566, -0.0002)).toBe("-0.00481%");
    expect(formatPercent(1, 1e-9)).toBe("+1.00e-7%");
    // of |a|, so the two marks cannot disagree about which way it went
    expect(formatPercent(-0.0002, 0.0026)).toBe("+1.30e+3%");
    expect(formatPercent(0, 0.5)).toBe("—");        // every move is infinite
    expect(formatPercent(4.1566, null)).toBe("—");  // a parameter that appeared
    expect(formatPercent(null, 0.5)).toBe("—");
  });
});

describe("the Le Bail alternation's marks", () => {
  it("chips the pass on every node, its tone saying whether it was kept", () => {
    const kept = node("n2", ["n1"], { notes: { lebail_pass: "1", lebail_kept: "1 of 2" } });
    const lost = node("n5", ["n4"], { notes: { lebail_pass: "2", lebail_discarded: "true" } });
    const live = node("n6", ["n5"], { notes: { lebail_pass: "3" } });
    expect(passChips(kept).map((c) => [c.text, c.tone])).toEqual([["pass 1", "ok"]]);
    expect(passChips(lost).map((c) => [c.text, c.tone])).toEqual([["pass 2", "warn"]]);
    expect(passChips(live).map((c) => [c.text, c.tone])).toEqual([["pass 3", "note"]]);
    expect(passVerdict(kept)).toContain("kept (1 of 2)");
    expect(passVerdict(lost)).toContain("not kept");
    expect(isDiscarded(lost)).toBe(true);
    expect(isDiscarded(kept)).toBe(false);
  });

  it("says nothing about a node no alternation made", () => {
    expect(passChips(node("n1", []))).toEqual([]);
    expect(passVerdict(node("n1", []))).toBe("");
    expect(isDiscarded(node("n1", []))).toBe(false);
  });
});
