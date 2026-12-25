// @vitest-environment jsdom
// The History tab at /next (WP-2211): a branched tree's rows, oldest first, in
// the Graph view by default and the Table view on request; Compare hands the
// node's replayed curve up; Restore hands its values up as pending edits, and a
// node with another model is refused with Make current offered; the node's
// menu speaks the ruled words. That no click moves the layout is a real
// browser's question (`tests/test_gui_layout_browser.py`).
import { flushSync, mount, tick, unmount } from "svelte";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("./rxplot.mjs", () => ({
  unpack: () => ({ header: { node: "n0002" },
                   arrays: { two_theta: new Float64Array([10, 11]), y_calc: new Float64Array([5, 6]), delta: new Float64Array([0, 1]) } }),
}));

const NODES = [
  ["n0000", []], ["n0001", ["n0000"]], ["n0002", ["n0001"]], ["n0003", ["n0002"]],
  ["n0004", ["n0002"]],
].map(([id, parents]) => ({
  id, parents, children: [], label: "", created_utc: "2026-11-22T10:04:05+00:00",
  kind: parents.length ? "stage" : "root", name: parents.length ? `stage_${id}` : "", action: {},
  api_call: `ref.run_stage("${id}")`, status: null, n_iterations: null,
  rwp: parents.length ? 0.1 : null, gof: parents.length ? 1.25 : null, n_free: parents.length ? 4 : null,
  n_diagnostics: 0, diagnostics: [], tags: id === "n0003" ? ["first try"] : [], scores: {}, notes: {},
}));
const diff = vi.fn(async (a: string, _b: string) => (a === "n0001"
  ? { diff: { "phases.0.atoms.O3.biso": [0.5, null], "phases.0.scale": [2, 1] } }
  : { diff: { "phases.0.scale": [2, 1], "phases.0.cell.a": [9.37, 9.38] } }));
const checkout = vi.fn(async (_id: string) => ({}));
const annotate = vi.fn(async (_id: string, _body: unknown) => ({}));
/** the head the history route answers with, moved by a test that needs it */
const served = { head: "n0004" };

vi.mock("../api", () => ({
  ApiError: class extends Error {},
  api: {
    history: async () => ({ head: served.head, n_nodes: NODES.length, nodes: NODES }),
    historyDiff: (a: string, b: string) => diff(a, b),
    historyCurves: async () => new ArrayBuffer(0),
    params: async () => ({ parameters: [
      { path: "phases.0.scale", value: 1, vary: true, lo: 0, hi: "Infinity", tie: null, locked: false },
      { path: "phases.0.cell.a", value: 9.38, vary: true, lo: 0, hi: "Infinity", tie: null, locked: false },
    ], n_free: 2 }),
    checkout: (id: string) => checkout(id),
    annotate: (id: string, body: unknown) => annotate(id, body),
  },
}));

import History from "./History.svelte";

let app: any = null;

async function settle() {
  for (let i = 0; i < 24; i++) await tick();
  flushSync();
}

const text = (el: Element | null) => (el?.textContent ?? "").replace(/\s+/g, " ").trim();

function open(props: Record<string, unknown> = {}) {
  const calls = { count: 0, compared: undefined as any, restored: null as any, moved: 0, said: [] as string[],
                  movedArgs: [] as unknown[] };
  app = mount(History, { target: document.body, props: {
    head: "n0004", say: (_kind: string, l: string) => calls.said.push(l),
    oncount: (n: number) => (calls.count = n),
    oncompare: (c: any) => (calls.compared = c),
    onrestore: (p: any) => (calls.restored = p),
    onmoved: (...args: unknown[]) => { calls.moved += 1; calls.movedArgs = args; },
    ...props,
  } });
  return calls;
}

afterEach(() => {
  if (app) unmount(app);
  app = null;
  document.body.innerHTML = "";
  diff.mockClear();
  checkout.mockClear();
  annotate.mockClear();
  served.head = "n0004";
});

describe("the History tab", () => {
  it("draws the graph by default, oldest first, the fork in a second lane", async () => {
    const calls = open();
    await settle();
    expect(calls.count).toBe(5);
    const rows = [...document.querySelectorAll(".grow")];
    expect(rows.map((r) => r.getAttribute("data-node"))).toEqual(
      ["n0000", "n0001", "n0002", "n0003", "n0004"]);
    expect(text(rows[0])).toContain("Start");
    expect(text(rows[3])).toContain("first try");
    expect(rows[4].classList.contains("cur")).toBe(true);
    expect(text(rows[4])).toContain("current");
    // the root offers neither verb; the head cannot be restored onto itself
    expect(rows[0].querySelectorAll("button").length).toBe(0);
    const restoreHead = [...rows[4].querySelectorAll("button")].find((b) => b.textContent === "Restore")!;
    expect(restoreHead.disabled).toBe(true);
    // a fork: two edges leave n0002, one of them with a rounded turn
    expect([...document.querySelectorAll(".rails path")].some((p) => p.getAttribute("d")!.includes("Q"))).toBe(true);
  });

  it("lists the numbers in the table view, the api call as each row's tooltip", async () => {
    open({ view: "table" });
    await settle();
    const head = [...document.querySelectorAll("th")].map((th) => text(th));
    expect(head.slice(0, 6)).toEqual(["Node", "Step", "Rwp", "GoF", "Free", "When"]);
    const rows = [...document.querySelectorAll("tbody tr")];
    expect(rows.length).toBe(5);
    expect(text(rows[0].querySelectorAll("td")[2])).toBe("—");
    expect(text(rows[1].querySelectorAll("td")[2])).toBe("10.00 %");
    expect(text(rows[1].querySelectorAll("td")[3])).toBe("1.25");
    expect(text(rows[1].querySelectorAll("td")[4])).toBe("4");
    expect(rows[1].getAttribute("title")).toBe('ref.run_stage("n0001")');
  });

  it("hands a node's curve up on Compare, drawn by the page", async () => {
    const calls = open();
    await settle();
    const row = document.querySelector('[data-node="n0002"]')!;
    const compare = [...row.querySelectorAll("button")].find((b) => b.textContent === "Compare")!;
    compare.click();
    await settle();
    expect(calls.compared.id).toBe("n0002");
    // the number the rows show, first, so a cut legend label keeps it
    expect(calls.compared.label).toBe("n0002 stage_n0002");
    expect([...calls.compared.y]).toEqual([5, 6]);
    expect(calls.said).toEqual([]);
  });

  it("clears the compared node on a second press", async () => {
    const calls = open({ compared: "n0002" });
    await settle();
    const row = document.querySelector('[data-node="n0002"]')!;
    const compare = [...row.querySelectorAll("button")].find((b) => b.textContent === "Compare")!;
    expect(compare.getAttribute("aria-pressed")).toBe("true");
    expect(row.classList.contains("cmp")).toBe(true);
    compare.click();
    await settle();
    expect(calls.compared).toBeNull();
  });

  it("loads a node's values as pending edits on Restore", async () => {
    const calls = open();
    await settle();
    const row = document.querySelector('[data-node="n0002"]')!;
    [...row.querySelectorAll("button")].find((b) => b.textContent === "Restore")!.click();
    await settle();
    expect(diff).toHaveBeenCalledWith("n0002", "n0004");
    expect(calls.restored.values).toEqual({ "phases.0.scale": "2", "phases.0.cell.a": "9.37" });
    expect(calls.said[0]).toMatch(/^# n0002's values loaded as 2 pending edits/);
  });

  it("refuses a node with another model and offers Make current", async () => {
    const calls = open();
    await settle();
    const row = document.querySelector('[data-node="n0001"]')!;
    [...row.querySelectorAll("button")].find((b) => b.textContent === "Restore")!.click();
    await settle();
    expect(calls.restored).toBeNull();
    const note = document.querySelector(".hnote")!;
    expect(text(note)).toContain("phases.0.atoms.O3.biso");
    [...note.querySelectorAll("button")].find((b) => b.textContent === "Make current")!.click();
    await settle();
    expect(checkout).toHaveBeenCalledWith("n0001");
    expect(calls.said).toContain('ref.checkout("n0001")');
    expect(calls.moved).toBe(1);
    // the window's ⌘Z needs both ends, to mark the move a jump (`undo.ts`)
    expect(calls.movedArgs).toEqual(["n0001", "n0004", ""]);
  });

  it("opens the node's menu on right-click, in plain words", async () => {
    open();
    await settle();
    const row = document.querySelector('[data-node="n0002"]')!;
    row.dispatchEvent(new MouseEvent("contextmenu", { bubbles: true, cancelable: true, clientX: 40, clientY: 40 }));
    await settle();
    const items = [...document.querySelectorAll('[role="menu"] [role^="menuitem"]')].map((el) => text(el));
    expect(items).toEqual(["Compare values…", "Make current", "Branch from here…", "Name…", "Note…"]);
    const current = [...document.querySelectorAll('[role="menu"] [role^="menuitem"]')][1];
    expect(current.getAttribute("title")).toContain('ref.checkout("n0002")');
  });

  it("shows the current node's details at the right until a row is clicked", async () => {
    open();
    await settle();
    const pane = () => document.querySelector('aside[aria-label="Node details"]')!;
    expect(text(pane().querySelector(".dth"))).toBe("stage_n0004current");
    expect(text(pane().querySelector(".facts"))).toMatch(/^Node\s*n0004/);
    expect(text(pane())).toContain('ref.run_stage("n0004")');
    expect(text(pane())).toContain("KindstageFree4Rwp10.00 %GoF1.25Made2026-11-22 10:04:05 UTC");
    expect(text(pane())).toContain("No diagnostics");
    expect(document.querySelector('[data-node="n0004"]')!.classList.contains("sel")).toBe(true);
    // a click on the row picks it; a click on one of its buttons does not
    const row = document.querySelector('[data-node="n0003"]') as HTMLElement;
    row.click();
    await settle();
    expect(text(pane().querySelector(".dth"))).toBe("stage_n0003");
    expect(text(pane().querySelector(".facts"))).toMatch(/^Node\s*n0003\s*Kind\s*stage/);
    expect(row.classList.contains("sel")).toBe(true);
    expect(document.querySelector('[data-node="n0004"]')!.classList.contains("sel")).toBe(false);
    const other = document.querySelector('[data-node="n0002"]')!;
    [...other.querySelectorAll("button")].find((b) => b.textContent === "Compare")!.click();
    await settle();
    expect(text(pane().querySelector(".dth"))).toBe("stage_n0003");
    expect(text(pane().querySelector(".facts"))).toMatch(/^Node\s*n0003\s*Kind\s*stage/);
  });

  it("names a node's diagnostics and its note in the details", async () => {
    const saved = NODES[2];
    NODES[2] = { ...saved, label: "size and strain freed", n_diagnostics: 1,
                 diagnostics: [{ level: "warning", code: "FLOOR_HIT", message: "biso rests on its floor",
                                 where: ["phases.0.atoms.O1.biso"] }] } as any;
    try {
      open({ view: "table" });
      await settle();
      (document.querySelector('[data-node="n0002"]') as HTMLElement).click();
      await settle();
      const pane = document.querySelector('aside[aria-label="Node details"]')!;
      expect(text(pane)).toContain("Note: size and strain freed");
      expect(text(pane.querySelector(".dg"))).toBe("FLOOR_HIT biso rests on its floor phases.0.atoms.O1.biso");
      expect(pane.querySelector(".code")!.getAttribute("data-level")).toBe("warning");
    } finally {
      NODES[2] = saved;
    }
  });

  it("opens the value diff from the menu, against the current node or another", async () => {
    const calls = open();
    await settle();
    const row = document.querySelector('[data-node="n0002"]')!;
    row.dispatchEvent(new MouseEvent("contextmenu", { bubbles: true, cancelable: true, clientX: 40, clientY: 40 }));
    await settle();
    (document.querySelector('[role="menu"] [role^="menuitem"]') as HTMLElement).click();
    await settle();
    expect(diff).toHaveBeenCalledWith("n0002", "n0004");
    expect(document.querySelector('aside[aria-label="Node details"]')).toBeNull();
    const pane = document.querySelector('aside[aria-label="Compare values"]')!;
    expect(text(pane.querySelector(".dvm"))).toBe("Rwp10.00 % → 10.00 %Free4 → 4Values that differ2");
    const heads = [...pane.querySelectorAll("th")].map((th) => text(th));
    expect(heads).toEqual(["Parameter", "n0002", "n0004", "Δ", "Δ %"]);
    // ranked by the change against the larger value: the scale halved first
    const cells = [...pane.querySelectorAll("tbody tr")].map((tr) => [...tr.querySelectorAll("td")].map((td) => text(td)));
    expect(cells.map((c) => c[0])).toEqual(["phases.0.scale", "phases.0.cell.a"]);
    expect(cells[0].slice(3)).toEqual(["-1.0000e+0", "-50%"]);
    // the filter narrows the rows
    const filter = pane.querySelector("input")!;
    filter.value = "cell";
    filter.dispatchEvent(new Event("input"));
    await settle();
    expect(pane.querySelectorAll("tbody tr").length).toBe(1);
    // the picker sets the other side; the node itself is not offered
    const pickr = pane.querySelector("select")!;
    expect([...pickr.options].map((o) => o.value)).toEqual(["n0000", "n0001", "n0003", "n0004"]);
    expect(pickr.value).toBe("n0004");
    pickr.value = "n0003";
    pickr.dispatchEvent(new Event("change", { bubbles: true }));
    await settle();
    expect(diff).toHaveBeenLastCalledWith("n0002", "n0003");
    expect(text(pane.querySelector("thead"))).toContain("n0003");
    // × goes back to the details; the diff wrote nothing, so nothing was echoed
    (pane.querySelector('button[aria-label="Close"]') as HTMLElement).click();
    await settle();
    expect(document.querySelector('aside[aria-label="Compare values"]')).toBeNull();
    expect(text(document.querySelector('aside[aria-label="Node details"]')!.querySelector(".dth"))).toBe("stage_n0002");
    expect(text(document.querySelector('aside[aria-label="Node details"]')!.querySelector(".facts"))).toMatch(/^Node\s*n0002\s*Kind\s*stage/);
    expect(calls.said).toEqual([]);
  });

  it("reads the diff again when Compare values… is chosen twice on one node", async () => {
    open();
    await settle();
    const choose = async () => {
      const row = document.querySelector('[data-node="n0002"]')!;
      row.dispatchEvent(new MouseEvent("contextmenu", { bubbles: true, cancelable: true, clientX: 40, clientY: 40 }));
      await settle();
      (document.querySelector('[role="menu"] [role^="menuitem"]') as HTMLElement).click();
      await settle();
    };
    await choose();
    await choose();
    expect(diff).toHaveBeenCalledTimes(2);
    const pane = document.querySelector('aside[aria-label="Compare values"]')!;
    expect(pane.querySelectorAll("tbody tr").length).toBe(2);
  });

  it("closes the diff when its node becomes current, rather than diff it with itself", async () => {
    open();
    await settle();
    const menuOn = async (id: string) => {
      const row = document.querySelector(`[data-node="${id}"]`)!;
      row.dispatchEvent(new MouseEvent("contextmenu", { bubbles: true, cancelable: true, clientX: 40, clientY: 40 }));
      await settle();
    };
    await menuOn("n0002");
    (document.querySelector('[role="menu"] [role^="menuitem"]') as HTMLElement).click();
    await settle();
    expect(document.querySelector('aside[aria-label="Compare values"]')).not.toBeNull();
    // the head moves onto the diffed node; a note's reload reads it
    served.head = "n0002";
    await menuOn("n0001");
    ([...document.querySelectorAll('[role="menu"] [role^="menuitem"]')]
      .find((el) => text(el) === "Note…") as HTMLElement).click();
    await settle();
    document.querySelector("form.ask")!.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    await settle();
    expect(annotate).toHaveBeenCalled();
    expect(document.querySelector('aside[aria-label="Compare values"]')).toBeNull();
    expect(text(document.querySelector('aside[aria-label="Node details"]')!.querySelector(".dth"))).toBe("stage_n0002current");
    expect(text(document.querySelector('aside[aria-label="Node details"]')!.querySelector(".facts"))).toMatch(/^Node\s*n0002/);
    expect(diff).not.toHaveBeenCalledWith("n0002", "n0002");
  });

  it("offers no value diff on the current node, which would be empty", async () => {
    open();
    await settle();
    const row = document.querySelector('[data-node="n0004"]')!;
    row.dispatchEvent(new MouseEvent("contextmenu", { bubbles: true, cancelable: true, clientX: 40, clientY: 40 }));
    await settle();
    const first = document.querySelector('[role="menu"] [role^="menuitem"]') as HTMLButtonElement;
    expect(text(first)).toBe("Compare values…");
    expect(first.disabled || first.getAttribute("aria-disabled") === "true").toBe(true);
  });
});
