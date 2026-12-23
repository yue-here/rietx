// The Graph view of the History tab (WP-2417). The heavy history is the one
// `tests/gui_heavy_history.py` builds and a browser test drives: 60 steps with
// 12 tries off the line to the current fit, two of them nested.
import { describe, expect, it } from "vitest";
import heavy from "../../../tests/data/gui/heavy_history.json";
import { feed, turnTitle, type Turn } from "./agent";
import { foldsHolding, foldText, graph, isNoted, rails, type Graph, type GraphInput } from "./historyGraph";
import type { HistoryNode } from "./history";

const input = (over: Partial<GraphInput> = {}): GraphInput => ({
  nodes: heavy.nodes as any, turns: heavy.turns as any, notes: heavy.notes as any, rows: heavy.rows as any,
  head: heavy.head, waiting: new Set(heavy.waiting), opened: new Set(), ...over,
});
const byId = new Map(heavy.nodes.map((n) => [n.id, n as any as HistoryNode]));
const everyFold = (over: Partial<GraphInput> = {}) => new Set(graph(input(over)).folds.map((f) => f.at));
const turnsIn = (g: Graph): Turn[] => g.rows.flatMap((r) => ("turn" in r ? [r.turn] : []));

describe("a history with a lot of backtracking", () => {
  it("has 60 steps and 12 branches, two of them nested", () => {
    expect(heavy.nodes.length).toBe(60);
    const line = new Set<string>();
    for (let at: string | undefined = heavy.head; at; at = byId.get(at)!.parents[0]) line.add(at);
    const forks = heavy.nodes.filter((n) => n.parents.length && !line.has(n.id)
      && (line.has(n.parents[0]) || heavy.nodes.find((k) => k.parents[0] === n.parents[0]) !== n));
    expect(forks.length).toBe(12);
    expect(forks.filter((n) => !line.has(n.parents[0])).length).toBe(2);
  });

  it("is drawn in three lanes while folded, and fits a screen", () => {
    const g = graph(input());
    expect(g.lanes).toBe(3);
    // the Timeline's rows and the Table's for the same history. The notes and
    // the agent's own fits are rows of the Timeline, and sit under one here
    const sitting = heavy.notes.length + heavy.rows.length;
    expect([g.rows.length, sitting]).toEqual([21, 5]);
    expect(feed(heavy.turns as any, heavy.notes as any, heavy.rows as any).length).toBe(34);
    const open = graph(input({ opened: everyFold() }));
    expect(turnsIn(open).length).toBe(heavy.turns.length);
    expect(open.lanes).toBe(3);
  });

  it("draws the line to the current fit whole, in the first lane", () => {
    const g = graph(input());
    const first = g.rows.flatMap((r) => ("turn" in r && r.lane === 0 ? [r.turn.id] : []));
    expect(first).toEqual(heavy.turns.filter((t) => t.current).map((t) => t.id));
  });

  it("keeps a waiting offer and a note in sight, and the way to them", () => {
    const g = graph(input()), shown = turnsIn(g);
    for (const tip of heavy.waiting) expect(shown.map((t) => t.tip)).toContain(tip);
    const sits = g.rows.flatMap((r) => ("turn" in r ? r.sits.notes.map((n) => n.id) : []));
    expect(sits.sort()).toEqual(heavy.notes.map((n) => n.id));
    for (const t of shown) {
      const up = byId.get(t.nodes[0])!.parents[0];
      if (up) expect(shown.some((s) => s.nodes.includes(up)), t.id).toBe(true);
    }
  });

  it("folds the other tries of one row together, and says what they hold", () => {
    const folds = graph(input()).folds;
    expect(folds.map(foldText)).toEqual([
      "3 other tries from here, 10 steps, lowest Rwp 8.71 %",
      "3 other tries from here, 7 steps, lowest Rwp 8.49 %",
      "1 other try from here, 3 steps, lowest Rwp 8.47 %",
    ]);
    // what it says is what it opens to
    for (const f of folds) {
      const open = graph(input({ opened: new Set([f.at]) }));
      const added = open.rows.length - graph(input()).rows.length;
      expect(added).toBe(f.turns.length);
      const hidden = turnsIn(open).filter((t) => f.turns.includes(t.id));
      expect(hidden.reduce((n, t) => n + t.nodes.length, 0)).toBe(f.steps);
      expect(hidden.filter((t) => t.kind !== "edits").length).toBe(f.tries);
    }
  });

  it("shows a lone try as itself, since its fold would be as long", () => {
    const g = graph(input({ notes: [], waiting: new Set(["n0043"]) }));
    const titles = turnsIn(g).map((t) => turnTitle(t, byId));
    expect(titles).toContain("Free the axial divergence");
    for (const f of g.folds) expect(f.turns.length).toBeGreaterThan(1);
  });

  it("opens the fold that holds a row", () => {
    const g = graph(input());
    const [f] = g.folds;
    expect(foldsHolding(g.folds, [f.turns[1]])).toEqual([f.at]);
    expect(foldsHolding(g.folds, [g.rows.find((r) => "turn" in r)!.key])).toEqual([]);
  });

  it("starts every row's line at the row it came from, in a lane beside it", () => {
    const g = graph(input({ opened: everyFold() }));
    for (const l of g.links) {
      expect(l.to).toBeGreaterThan(l.from);
      expect(l.toLane - l.fromLane === 0 || l.toLane - l.fromLane === 1).toBe(true);
      const [up, row] = [g.rows[l.from], g.rows[l.to]];
      if ("turn" in up && "turn" in row)
        expect(up.turn.nodes).toContain(byId.get(row.turn.nodes[0])!.parents[0]);
      // nothing else stands in the lane it runs down
      for (let r = l.from + 1; r < l.to; r++) expect(g.rows[r].lane, `${l.from}→${l.to}`).toBeGreaterThan(l.fromLane);
    }
    const drawn = rails(g, (row) => 15 + 30 * row);
    expect(new Set(drawn.map((p) => p.key)).size).toBe(drawn.length);
  });
});

const turn = (id: string, nodes: string[], over: Partial<Turn> = {}): Turn => ({
  id, tip: nodes[nodes.length - 1], nodes, kind: "fit", who: "person", index: Number(id.slice(1)), n_stages: nodes.length,
  rwp_before: null, rwp_after: 0.1, freed: 0, held: 0, released: [], current: false, ...over });
const node = (id: string, parents: string[], over: Partial<HistoryNode> = {}): HistoryNode => ({
  id, parents, kind: parents.length ? "stage" : "root", name: id, label: "", tags: [], notes: {}, rwp: 0.1, ...over } as any);

describe("the lines", () => {
  const tree = (over: Partial<GraphInput> = {}): GraphInput => ({
    nodes: [node("n0", []), node("n1", ["n0"]), node("n2", ["n1"]), node("n3", ["n1"]), node("n4", ["n3"]), node("n5", ["n2"])],
    turns: [turn("n0", ["n0"], { kind: "start" }), turn("n1", ["n1", "n2"]), turn("n3", ["n3"], { kind: "edits" }),
            turn("n4", ["n4"]), turn("n5", ["n5"])],
    notes: [], rows: [], head: "n5", waiting: new Set(), opened: new Set(), ...over });

  it("name the step inside a row that a try went on from", () => {
    const g = graph(tree({ opened: new Set(["n1"]) }));
    expect(g.rows.flatMap((r) => ("turn" in r && r.from ? [[r.turn.id, r.from]] : []))).toEqual([["n3", "n1"]]);
  });

  it("fold what came after the current fit, once the person goes back", () => {
    const g = graph(tree({ head: "n0" }));
    expect(g.rows.length).toBe(2);
    expect(foldText(g.folds[0])).toBe("3 other tries from here, 5 steps, lowest Rwp 10.00 %");
  });

  it("keep a named or noted branch, and never an edit's own label", () => {
    const base = tree();
    const withNode = (at: string, over: Partial<HistoryNode>) =>
      graph({ ...base, nodes: base.nodes.map((n) => (n.id === at ? { ...n, ...over } : n)) }).folds.length;
    expect(withNode("n4", {})).toBe(1);
    expect(withNode("n4", { tags: ["best so far"] })).toBe(0);
    expect(withNode("n4", { label: "the one to publish" })).toBe(0);
    // the branch stays open to its end, past the noted row
    expect(withNode("n3", { tags: ["here"] })).toBe(0);
    expect(withNode("n3", { kind: "edit_model", label: "structure edited" })).toBe(1);
    expect(withNode("n3", { kind: "edit_model", label: "mine", notes: { noted_by: "person" } })).toBe(0);
    expect(isNoted(node("n9", ["n0"], { label: "the agent's reason" }), true)).toBe(false);
  });

  it("take one row's tries in the order they were made", () => {
    // the later of the two is kept by its name, and the earlier is a try too
    const nodes = [node("n0", []), node("n1", ["n0"]), node("n2", ["n0"], { tags: ["mine"] }), node("n3", ["n0"])];
    const g = graph({ nodes, turns: [turn("n0", ["n0"], { kind: "start" }), turn("n1", ["n1"]), turn("n2", ["n2"]), turn("n3", ["n3"])],
                      notes: [], rows: [], head: "n3", waiting: new Set(), opened: new Set() });
    expect(turnsIn(g).map((t) => t.id)).toEqual(["n0", "n1", "n2", "n3"]);
  });

  it("run a merge's other parent down a lane of its own, dashed", () => {
    const base = tree();
    const g = graph({ ...base, head: "n6", nodes: [...base.nodes, node("n6", ["n5", "n4"])],
                      turns: [...base.turns, turn("n6", ["n6"])] });
    expect(g.folds).toEqual([]);  // both parents are the way to the current fit
    expect(g.links.filter((l) => l.merge).length).toBe(1);
    expect(g.lanes).toBe(3);
    expect(rails(g, (r) => r * 30).filter((p) => p.merge).length).toBe(1);
  });

  it("draw a history of thousands of rows", () => {
    const n = 4000;
    const nodes = Array.from({ length: n }, (_, i) => node(`n${i}`, i ? [`n${i - 1}`] : []));
    const g = graph({ ...tree(), nodes, turns: nodes.map((x) => turn(x.id, [x.id])), head: `n${n - 1}` });
    expect([g.rows.length, g.lanes]).toEqual([n, 1]);
  });
});
