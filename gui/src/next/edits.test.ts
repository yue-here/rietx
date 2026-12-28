import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

import { EDITS, Edits, editsProject } from "./edits";

const later = <T>() => {
  let land!: (v: T) => void, refuse!: (e: Error) => void;
  const promise = new Promise<T>((ok, no) => { land = ok; refuse = no; });
  return { promise, land, refuse };
};
const ticks = async (n = 12) => { for (let i = 0; i < n; i++) await Promise.resolve(); };

describe("the window's queue of edits (WP-2431)", () => {
  it("runs an idle turn at once and the rest in the order asked", async () => {
    const q = new Edits(), said: string[] = [], a = later<boolean>(), b = later<boolean>();
    void q.turn(() => { said.push("a"); return a.promise; });
    void q.turn(() => { said.push("b"); return b.promise; });
    void q.turn(async () => { said.push("c"); });
    expect(said).toEqual(["a"]); // before any await, as a click expects
    await ticks();
    expect(said).toEqual(["a"]);
    a.land(true);
    await ticks();
    expect(said).toEqual(["a", "b"]);
    b.land(true);
    await ticks();
    expect(said).toEqual(["a", "b", "c"]);
    expect(q.idle).toBe(true);
  });

  it("makes a turn wait for a request a panel sent by itself", async () => {
    const q = new Edits(), sent = later<object>(), nodes: string[] = [], said: string[] = [];
    q.onnode = (n) => nodes.push(n);
    void q.sent(sent.promise);
    expect(q.idle).toBe(false);
    void q.turn(async () => { said.push("undo"); });
    await ticks();
    expect(said).toEqual([]);
    sent.land({ node_id: "n4", changed: true });
    await ticks();
    // the node is known before the step that takes it back
    expect([nodes, said]).toEqual([["n4"], ["undo"]]);
  });

  it("goes on after a refusal, and says the last edit changed nothing", async () => {
    const q = new Edits(), sent = later<object>();
    q.sent(sent.promise).catch(() => {});
    let landed: boolean | null = null;
    void q.turn(async () => { landed = q.landed; });
    sent.refuse(new Error("refused"));
    await ticks();
    expect(landed).toBe(false);
    void q.turn(async () => false);
    await ticks();
    expect(q.landed).toBe(false);
    void q.turn(async () => true);
    await ticks();
    expect(q.landed).toBe(true);
  });

  it("names no node for an edit that changed nothing", async () => {
    const q = new Edits(), nodes: string[] = [];
    q.onnode = (n) => nodes.push(n);
    await q.sent(Promise.resolve({ node_id: "n1", changed: false }));
    await ticks();
    expect(nodes).toEqual([]);
  });
});

/** Each route that writes and that ⌘Z need not wait for, with the reason. */
const NOT_EDITS: Record<string, string> = {
  "POST /api/params/formula": "checks a formula on a copy",
  "POST /api/params/atoms": "checks labels on a copy",
  "POST /api/structure/symmetry/preview": "previews on a copy",
  "POST /api/structure3d": "draws values nobody has applied",
  "POST /api/preview": "draws values nobody has applied",
  "PUT /api/plan": "the Plan tab keeps its own steps",
  "POST /api/plans/saved": "a saved plan is the person's, not the project's",
  "POST /api/plans/saved/delete": "a saved plan is the person's, not the project's",
  "PUT /api/series": "a series has its own document, which ⌘Z does not reach",
  "POST /api/series/run": "a run, which the busy state covers",
  "POST /api/run": "a run, which the busy state covers",
  "POST /api/report/apply": "a run, which the busy state covers",
  "POST /api/cancel": "stops a run",
  "POST /api/index": "a run, which the busy state covers",
  "POST /api/index/extinction": "a run, which the busy state covers",
  "POST /api/history/branch": "names a branch and moves no head",
  "POST /api/history/tag": "names a step",
  "POST /api/history/annotate": "names a step",
  "POST /api/agent/mode": "a choice about the agent",
  "POST /api/agent/answer": "answers a proposal, whose head move the stream reports",
  "POST /api/agent/note": "a note",
  "POST /api/agent/stop": "stops a run",
  "POST /api/watch/show": "a watching window edits nothing",
  "POST /api/watch/copy": "a watching window edits nothing",
  "POST /api/settings": "the person's settings",
  "PUT /api/recovery": "a draft of what is pending",
  "POST /api/recent/remove": "the recent list",
  "POST /api/recent/clear": "the recent list",
  "POST /api/examples/open": "opens a project",
  "POST /api/examples/reset": "opens a project",
  "POST /api/project/new": "opens a project",
  "POST /api/project/open": "opens a project",
  "POST /api/project/save": "writes a checkpoint, and changes nothing",
  "POST /api/project/copy": "the project's folder",
  "POST /api/project/rename": "the project's folder",
  "POST /api/project/move": "the project's folder",
  "POST /api/project/close": "closes the project",
  "POST /api/project/reveal": "opens a file manager",
  "POST /api/export/${kind}": "writes a file",
};

describe("which requests ⌘Z waits for", () => {
  it("decides every route api.ts writes through", () => {
    const text = readFileSync(fileURLToPath(new URL("../api.ts", import.meta.url)), "utf-8");
    const called = new Set([...text.matchAll(
      /call\(\s*"(POST|PUT|PATCH|DELETE)",\s*[`"]([^`"?]+)/g)].map((m) => `${m[1]} ${m[2]}`));
    expect(called.size).toBeGreaterThan(40);
    const decided = [...EDITS, ...Object.keys(NOT_EDITS)];
    expect([...called].filter((r) => !decided.includes(r))).toEqual([]);
    expect(decided.filter((r) => !called.has(r) && r !== "POST /api/preview")).toEqual([]);
    expect(EDITS.filter((r) => r in NOT_EDITS)).toEqual([]);
  });

  it("leaves out a view choice and a check that go by an editing route", () => {
    expect(editsProject("PATCH", "/api/instrument", {})).toBe(true);
    expect(editsProject("GET", "/api/instrument")).toBe(false);
    expect(editsProject("POST", "/api/project", { ui: { width: 3 } })).toBe(false);
    expect(editsProject("POST", "/api/project", { two_theta_limits: [10, 90] })).toBe(true);
    expect(editsProject("PUT", "/api/textdoc", { text: "", validate_only: true })).toBe(false);
  });
});
