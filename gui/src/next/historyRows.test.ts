// The History tab's pure half (WP-2211): the table's words and a line's rounded
// turn. The panel's mount cases
// are `historyPanel.test.ts` (a separate name: macOS folds case, so
// `History.test.ts` and `history.test.ts` are one file there).
import { describe, expect, it } from "vitest";
import {
  answerText, DIFF_W, diffMetrics, freeText, gofText, NARROW_W, nodeFacts, noteText, paneSpot,
  roundedPolyline, rwpText, stepName, utcText, whenText, type HistoryNode,
} from "./history";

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

describe("the Graph view's lines", () => {
  it("rounds a corner no wider than half its shorter side", () => {
    expect(roundedPolyline([[0, 0], [4, 0], [4, 30]], 6)).toBe("M0 0 L2 0 Q4 0 4 2 L4 30");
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
