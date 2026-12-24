// The History tab's pure half (WP-2211): the table's words, the Graph view's
// lanes with rounded turns, and what Restore loads. The panel's mount cases
// are `historyPanel.test.ts` (a separate name: macOS folds case, so
// `History.test.ts` and `history.test.ts` are one file there).
import { describe, expect, it } from "vitest";
import type { ParamRow } from "../lib/table";
import {
  answerText, DIFF_W, diffMetrics, edgePath, freeText, gofText, lanes, NARROW_W, nodeFacts, noteText, paneSpot, restoreCount,
  restorePlan, roundedPolyline, rwpText, stepName, utcText, whenText, type HistoryNode,
} from "./history";
import { layout } from "../lib/history";

function node(id: string, parents: string[]): HistoryNode {
  return {
    id, parents, children: [], label: "", created_utc: "2026-11-22T10:04:05+00:00",
    kind: parents.length ? "stage" : "root", name: parents.length ? `s_${id}` : "",
    action: {}, api_call: `ref.run_stage(${id})`, status: null, n_iterations: null,
    rwp: parents.length ? 0.1234 : null, gof: parents.length ? 1.5 : null,
    n_free: parents.length ? 7 : null, n_diagnostics: 0, diagnostics: [], tags: [],
    scores: {}, notes: {},
  };
}

/** The plan run, then run again from n0002: a fork. */
const BRANCHED: HistoryNode[] = [
  node("n0000", []), node("n0001", ["n0000"]), node("n0002", ["n0001"]),
  node("n0003", ["n0002"]), node("n0004", ["n0003"]), node("n0005", ["n0002"]),
  node("n0006", ["n0005"]),
];

describe("the table's words", () => {
  it("names the root Start and a stage by its name", () => {
    expect(stepName(BRANCHED[0])).toBe("Start");
    expect(stepName(BRANCHED[1])).toBe("s_n0001");
  });

  it("puts a dash where a node ran no fit", () => {
    expect(rwpText(null)).toBe("—");
    expect(gofText(undefined)).toBe("—");
    expect(freeText(null)).toBe("—");
    expect(rwpText(0.09293)).toBe("9.29 %");
    expect(gofText(1.456)).toBe("1.46");
    expect(freeText(0)).toBe("0");
  });

  it("gives the time of day in eight characters", () => {
    expect(whenText("2026-11-22T10:04:05+00:00")).toMatch(/^\d\d:\d\d:05$/);
    expect(whenText("not a time")).toBe("—");
  });
});

describe("the Graph view's lanes", () => {
  it("puts the fork in a second lane and the trunk in the first", () => {
    const drawn = lanes(BRANCHED);
    expect(drawn.dots.get("n0004")?.lane).toBe(0);
    expect(drawn.dots.get("n0005")?.lane).toBe(1);
    expect(drawn.dots.get("n0006")?.lane).toBe(1);
    expect(drawn.width).toBe(28);
    const ys = BRANCHED.map((n) => drawn.dots.get(n.id)!.y);
    expect(ys).toEqual([...ys].sort((a, b) => a - b));
  });

  it("turns into a new lane with a rounded corner, never a diagonal", () => {
    const { edges } = layout(BRANCHED);
    const fork = edges.find((e) => e.from === "n0002" && e.to === "n0005")!;
    const d = edgePath(fork);
    expect(d).toContain("Q");
    // every straight piece is horizontal or vertical: the only turns are the Qs
    let at = [NaN, NaN];
    for (const cmd of d.match(/[MLQ][^MLQ]*/g)!) {
      const n = cmd.slice(1).trim().split(/\s+/).map(Number);
      const end = n.slice(-2);
      if (cmd[0] === "L") expect(end[0] === at[0] || end[1] === at[1]).toBe(true);
      at = end;
    }
  });

  it("draws a straight edge as one straight line", () => {
    const { edges } = layout(BRANCHED);
    const trunk = edges.find((e) => e.from === "n0000" && e.to === "n0001")!;
    expect(edgePath(trunk)).not.toContain("Q");
  });

  it("rounds a corner no wider than half its shorter side", () => {
    expect(roundedPolyline([[0, 0], [4, 0], [4, 30]], 6)).toBe("M0 0 L2 0 Q4 0 4 2 L4 30");
  });
});

function row(path: string, extra: Partial<ParamRow> = {}): ParamRow {
  return {
    path, value: 0, vary: false, lo: -Infinity, hi: Infinity, tie: null, locked: false,
    held: false, esd: null, mode_fixed: false, needs_held_cell: false, refinable: true,
    held_because: "", help_key: null, ...extra,
  };
}

describe("Restore", () => {
  const rows = [
    row("phases.0.cell.a"),
    row("phases.0.cell.b", { tie: { terms: [["phases.0.cell.a", 1]], const: 0 } as any }),
    row("phases.0.scale"), row("phases.0.atoms.1.x"), row("phases.0.atoms.1.y"),
    row("phases.0.atoms.1.dof.0"), row("phases.0.cell.alpha", { locked: true }),
  ];

  it("loads values, positions by atom, and leaves out what follows", () => {
    const plan = restorePlan({
      "phases.0.cell.a": [9.37, 9.38], "phases.0.cell.b": [9.37, 9.38],
      "phases.0.scale": [1.5, 1.4], "phases.0.atoms.1.x": [0.25, 0.26],
      "phases.0.cell.alpha": [90, 90.1],
    }, rows);
    expect(plan.values).toEqual({ "phases.0.cell.a": "9.37", "phases.0.scale": "1.5" });
    expect(plan.positions).toEqual({ "phases.0.atoms.1": { x: "0.25" } });
    expect(plan.missing).toEqual([]);
    expect(restoreCount(plan)).toBe(3);
  });

  it("restores an absolute DOF and leaves out a site's relative one", () => {
    const plan = restorePlan({
      "phases.0.microstrain.dof.0": [12, 10], "phases.0.atoms.1.dof.0": [0.01, 0],
    }, [...rows, row("phases.0.microstrain.dof.0")]);
    expect(plan.values).toEqual({ "phases.0.microstrain.dof.0": "12" });
  });

  it("names the paths either side lacks: the model itself differs", () => {
    const plan = restorePlan({
      "phases.0.atoms.4.biso": [0.5, null], "phases.0.scale": [1.5, 1.4],
      "instrument.background.c9": [null, 2],
    }, rows);
    expect(plan.missing).toEqual(["instrument.background.c9", "phases.0.atoms.4.biso"]);
  });
});

describe("the pane's words (rows 155 and 158)", () => {
  it("dates a node in UTC, whatever the computer's zone", () => {
    expect(utcText("2026-11-23T11:04:06.123456+00:00")).toBe("2026-11-23 11:04:06 UTC");
    expect(utcText("2026-11-23T12:04:06+01:00")).toBe("2026-11-23 11:04:06 UTC");
    expect(utcText("not a date")).toBe("—");
  });

  it("lists only the facts a node has", () => {
    const root = node("n0000", []);
    expect(nodeFacts(root)).toEqual([["Node", root.id], ["Kind", "root"], ["Made", "2026-11-22 10:04:05 UTC"]]);
    const stage = { ...node("n0001", ["n0000"]), status: "converged", n_iterations: 7 };
    expect(nodeFacts(stage)).toEqual([["Node", stage.id], ["Kind", "stage"], ["Status", "converged"], ["Iterations", "7"],
      ["Free", "7"], ["Rwp", "12.34 %"], ["GoF", "1.50"], ["Made", "2026-11-22 10:04:05 UTC"]]);
  });

  it("counts the differing values, and says where the list is cut", () => {
    const a = node("n0001", ["n0000"]), b = { ...node("n0002", ["n0001"]), rwp: 0.1, n_free: 9 };
    expect(diffMetrics(a, b, 20, 200)).toEqual([["Rwp", "12.34 % → 10.00 %"], ["Free", "7 → 9"], ["Values that differ", "20"]]);
    expect(diffMetrics(a, null, 250, 200)).toEqual([["Rwp", "12.34 % → —"], ["Free", "7 → —"],
      ["Values that differ", "250, the first 200 shown"]]);
  });
});

describe("the diff beside the list", () => {
  it("takes the list's place where the two do not fit", () => {
    expect(paneSpot(NARROW_W + DIFF_W)).toBe("beside");
    expect(paneSpot(NARROW_W + DIFF_W - 1)).toBe("over");
    // a tab not yet measured is wide, so nothing folds before the first layout
    expect(paneSpot(0)).toBe("beside");
  });
});

describe("rows as tall as their words", () => {
  const nodes = [node("n0", []), node("n1", ["n0"]), node("n2", ["n1"]), node("n3", ["n1"])];

  it("draws each dot and turn at its row's measured middle", () => {
    const at = [15, 45, 130, 160];
    const drawn = lanes(nodes, at);
    expect(nodes.map((n) => drawn.dots.get(n.id)!.y)).toEqual(at);
    expect(drawn.height).toBe(175);
    // the fork leaves n1 sideways at 45 and comes down to n3 at 160
    expect(drawn.paths.find((p) => p.key === "n1-n3")!.d).toMatch(/^M7 45 .* L21 160$/);
  });

  it("falls back to even rows while a measurement is of another list", () => {
    expect(lanes(nodes, [15, 45])).toEqual(lanes(nodes));
  });
});

describe("what became of an agent's offer", () => {
  const nodes = [node("n0", []), node("n1", ["n0"]), node("n2", ["n1"]), node("n3", ["n1"])];
  const byId = new Map(nodes.map((n) => [n.id, n]));
  const said = (answer: string | null, head: string) => {
    const n = { ...byId.get("n2")!, notes: answer ? { proposal_answer: answer } : {} } as HistoryNode;
    return answerText(n, new Map(byId).set("n2", n), head);
  };

  it("never calls one that was accepted declined", () => {
    expect(said("accepted", "n1")).toBe("you left it");
    expect(said("accepted", "n3")).toBe("you left it");
    expect(said("accepted", "n2")).toBe("");
    expect(said("declined", "n1")).toBe("declined");
    expect(said(null, "n1")).toBe("");
  });

  it("puts the agent's title under the row, and the person's own note over it", () => {
    const offered = { ...nodes[2], label: "why", notes: { proposed: "why", proposed_title: "A zero shift" } } as HistoryNode;
    expect(noteText(offered)).toBe("A zero shift");
    expect(noteText({ ...offered, label: "keep this one" })).toBe("keep this one");
    expect(noteText(nodes[1])).toBe("");
  });
});
