// @vitest-environment jsdom
// The project bar's words, keys and rows (WP-2438). Where it docks, what a
// hover does and what stays still are a real browser's questions:
// `tests/test_gui_project_bar_browser.py`.
import { flushSync, mount, tick, unmount } from "svelte";
import { fromStore, writable } from "svelte/store";
import { afterEach, describe, expect, it, vi } from "vitest";

import { GRAPHS_MIN_BY_DENSITY, MODEL_DEFAULT } from "../lib/resize";
import ProjectBar from "./ProjectBar.svelte";
import { PROJECT_BAR_WIDTH, barDocks, filesAsked, filesKey, rowState, rowTip, treeKey, treeRows, underTip, type AgentCopy, type ProjectRow } from "./projectbar";

const row = (name: string, more: Partial<ProjectRow> = {}): ProjectRow => ({
  path: `/work/${name}.rex`, name, missing: false, in_use: false, run: null, read: true,
  rwp: null, edited: false, offers: 0, phases: [], opened_utc: null, copies: [], files: null, ...more });
const copy = (name: string, more: Partial<AgentCopy> = {}): AgentCopy =>
  ({ path: `/tmp/${name}/a.rex`, title: null, run: null, read: true, rwp: null, edited: false, ...more });

describe("a row's state", () => {
  it("is the first that holds, in the design's order", () => {
    const all: Partial<ProjectRow> = { missing: true, run: { what: "fitting", index: 2, of: 6 },
      in_use: true, offers: 1, rwp: 0.0895 };
    const said: string[] = [];
    for (const drop of ["missing", "run", "in_use", "offers", "rwp"] as const) {
      said.push(rowState(row("a", all)));
      all[drop] = ({ missing: false, run: null, in_use: false, offers: 0, rwp: null } as any)[drop];
    }
    said.push(rowState(row("a", all)));
    expect(said).toEqual(["Not found", "fitting 2/6", "In use", "1 offer waits", "8.95 %", "not fitted"]);
  });
  it("counts offers, says a run with no count, and claims nothing of a history it cannot read", () => {
    expect(rowState(row("a", { offers: 3 }))).toBe("3 offers wait");
    expect(rowState(row("a", { run: { what: "indexing", index: null, of: null } }))).toBe("indexing");
    expect(rowState(row("a", { read: false }))).toBe("");
  });
  it("says while folded that an agent fits a copy of it, and counts several", () => {
    const busy = (n: number) => copy(`c${n}`, { run: { what: "fitting", index: n, of: 5 } });
    const at = (more: Partial<ProjectRow>) => rowState(row("a", { offers: 1, copies: [busy(3), copy("c")], ...more }));
    expect([at({}), at({ in_use: true }), at({ run: { what: "fitting", index: 2, of: 6 } }), at({ copies: [copy("c")] }),
      at({ copies: [busy(2), busy(3)] })]).toEqual(["agent 3/5", "In use", "fitting 2/6", "1 offer waits", "agent 2 fits"]);
    expect(rowState(row("a", { copies: [busy(3)], rwp: 0.09 }), false)).toBe("9.00 %");
    const tree = (open: string[]) => treeRows([row("a", { copies: [busy(3)], rwp: 0.09 })], new Set(open)).map((r) => r.state);
    expect([tree([]), tree(["/work/a.rex"])]).toEqual([["agent 3/5"], ["9.00 %", "3/5", ""]]);
    const tip = rowTip(row("a", { offers: 1, rwp: 0.09, copies: [busy(2), busy(3)] }));
    expect(tip).toContain("An agent is fitting 2 copies of it\n1 offer waits");
  });
  it("has the rest in its tooltip", () => {
    const day = () => "18 Dec 2026";
    expect(rowTip(row("a", { rwp: 0.0895, edited: true, opened_utc: "x",
      phases: [["Fluorapatite", "P 63/m"], ["Lime", "F m -3 m"]] }), "", day).split("\n")).toEqual([
      "/work", "Fluorapatite (P 63/m), Lime (F m -3 m)", "Opened 18 Dec 2026",
      "Rwp 8.95 % at its last fit, and the model was changed after it"]);
    expect(rowTip(row("a"), "A run is in flight").split("\n")).toEqual(["A run is in flight", "/work"]);
    expect(rowTip(row("a", { read: false }))).toContain("cannot be read");
    // what a state of higher rank hides
    expect(rowTip(row("a", { in_use: true, offers: 2 }))).toContain("2 offers wait");
  });
});

it("docks where the bar, the graphs' floor and the model's opening width fit", () => {
  for (const graphs of Object.values(GRAPHS_MIN_BY_DENSITY)) {
    const least = PROJECT_BAR_WIDTH + graphs + MODEL_DEFAULT;
    expect([barDocks(least, graphs), barDocks(least - 1, graphs)]).toEqual([true, false]);
    // with nothing beside the graphs, less
    expect([barDocks(PROJECT_BAR_WIDTH + graphs, graphs, 0), barDocks(PROJECT_BAR_WIDTH + graphs - 1, graphs, 0)]).toEqual([true, false]);
  }
});

it("moves by WAI-ARIA's tree keys", () => {
  const names = ["fap", "lab6", "Lime", "nac"].map((name) => ({ name, level: 1, open: null }));
  expect(["ArrowDown", "ArrowUp", "Home", "End", "l", "z", "Enter", " "].map((k) => treeKey(k, 1, names)))
    .toEqual([2, 0, 0, 3, 2, null, null, null]);
  expect(treeKey("l", 2, names)).toBe(1); // round the end
  expect([treeKey("ArrowDown", 3, names), treeKey("ArrowUp", 0, names)]).toEqual([3, 0]);
  expect(treeKey("ArrowDown", 0, [])).toBeNull();
  // Right unfolds and then goes in, Left folds and then goes out
  const tree = treeRows([row("a", { copies: [copy("c")] }), row("b")], new Set(["/work/a.rex"]));
  expect(tree.map((r) => [r.name, r.level, r.open])).toEqual([
    ["a", 1, true], ["Working copy", 2, null], ["Files", 2, false], ["b", 1, false]]);
  expect([0, 1, 2, 3].map((at) => treeKey("ArrowRight", at, tree))).toEqual([1, 1, "unfold", "unfold"]);
  expect([0, 1, 2, 3].map((at) => treeKey("ArrowLeft", at, tree))).toEqual(["fold", 0, 0, 3]);
});

describe("what is under a project", () => {
  const file = (name: string, kind: "pattern" | "export") => ({ path: `/work/a.rex/${name}`, name, kind });
  const a = row("a", { copies: [copy("one", { title: "Free the strain", rwp: 0.0895 }),
    copy("two", { run: { what: "fitting", index: 3, of: 5 }, rwp: 0.09 })],
    files: [file("a.xye", "pattern"), file("fit.csv", "export")] });
  const files = filesKey("/work/a.rex");

  it("is the agent's copies, then the files, each unfolded by hand", () => {
    expect(treeRows([a], new Set([files]))).toHaveLength(1);
    const all = treeRows([a, row("gone", { missing: true })], new Set(["/work/a.rex", files, "/work/gone.rex"]));
    expect(all.map((r) => [r.kind, r.name, r.state, `${r.at}/${r.of}`])).toEqual([
      ["project", "a", "not fitted", "1/2"],
      ["copy", "Free the strain", "8.95 %", "1/3"], ["copy", "Working copy", "3/5", "2/3"],
      ["files", "Files", "", "3/3"], ["file", "a.xye", "pattern", "1/2"], ["file", "fit.csv", "export", "2/2"],
      ["project", "gone", "Not found", "2/2"]]);
    expect(all.at(-1)!.open).toBeNull(); // nothing is under a project that has moved
  });
  it("asks for the files that are on screen and no others", () => {
    expect(filesAsked(new Set([files]))).toEqual([]);
    expect(filesAsked(new Set(["/work/b.rex", files, "/work/a.rex"]))).toEqual(["/work/a.rex"]);
  });
  it("says on hover what a click does", () => {
    const [, first, second, , pattern] = treeRows([a], new Set(["/work/a.rex", files]));
    expect(underTip(first, "", "Show in Finder").split("\n")).toEqual([
      "Show the agent's work on a", "Free the strain", "Rwp 8.95 % at its last fit"]);
    expect(underTip(second, "", "").split("\n")).toEqual([
      "Show the agent's work on a", "Fitting, stage 3 of 5", "Rwp 9.00 % at its last fit"]);
    expect(underTip(first, "A run is in flight", "").split("\n")[0]).toBe("A run is in flight");
    expect(underTip(pattern, "", "Show in Finder")).toBe("Show in Finder\n/work/a.rex/a.xye");
  });
});

describe("the bar", () => {
  let app: ReturnType<typeof mount> | null = null;
  afterEach(() => {
    if (app) unmount(app);
    app = null;
    document.body.innerHTML = "";
  });

  const listing = { folder: "/work", projects: [row("a"), row("b", { rwp: 0.1 }), row("gone", { missing: true })],
    elsewhere: [{ ...row("far"), path: "/other/far.rex" }] };
  function show(more: Record<string, unknown> = {}) {
    const props = { listing, current: "/work/b.rex", docked: true, onopen: vi.fn(async () => ""), onnew: vi.fn(),
      onremove: vi.fn(async () => {}), onclose: vi.fn(), ...more };
    app = mount(ProjectBar as any, { target: document.body, props });
    flushSync();
    return props;
  }
  const items = () => [...document.querySelectorAll<HTMLElement>("[role=treeitem]")];
  const settle = async () => { for (let i = 0; i < 4; i++) await tick(); flushSync(); };

  it("lists the folder, then Elsewhere, and marks the open project", () => {
    show();
    expect(document.querySelector("h2")!.textContent).toBe("work");
    expect([...document.querySelectorAll("[role=group]")].map((g) => g.getAttribute("aria-label")))
      .toEqual(["work", "Elsewhere"]);
    expect(items().map((b) => b.getAttribute("aria-selected"))).toEqual(["false", "true", "false", "false"]);
    // one Tab stop, on the open project
    expect(items().map((b) => b.tabIndex)).toEqual([-1, 0, -1, -1]);
    // an arrow for each row that has something under it: not the moved one
    expect(items().map((b) => b.getAttribute("aria-expanded"))).toEqual(["false", "false", null, "false"]);
    expect(document.querySelectorAll(".twist")).toHaveLength(3);
  });

  it("opens a row on a click, and a docked bar stays", async () => {
    const props = show();
    items()[3].click();
    await settle();
    expect(props.onopen).toHaveBeenCalledWith("/other/far.rex");
    expect(props.onclose).not.toHaveBeenCalled();
  });

  it("goes from a copy to its project and the agent's work, opening it first", async () => {
    const calls: string[] = [];
    show({ listing: { ...listing, projects: [row("a", { copies: [copy("c")] }), row("b", { copies: [copy("d")] })] },
      unfolded: new Set(["/work/a.rex", "/work/b.rex"]),
      onopen: vi.fn(async (path: string) => { calls.push(path); return ""; }), onwork: () => calls.push("work") });
    items().find((b) => b.dataset.key === "/tmp/d/a.rex")!.click(); // b is open already
    await settle();
    items().find((b) => b.dataset.key === "/tmp/c/a.rex")!.click();
    await settle();
    expect(calls).toEqual(["work", "/work/a.rex", "work"]);
  });

  it("puts a floating bar away on a pick, the open project's own row among them", async () => {
    const props = show({ docked: false });
    items()[1].click();
    await settle();
    expect(props.onopen).not.toHaveBeenCalled();
    items()[0].click();
    await settle();
    expect(props.onclose).toHaveBeenCalledTimes(2);
  });

  it("keeps a refused open in view, with its words", async () => {
    const props = show({ docked: false, onopen: vi.fn(async () => "its pattern has changed") });
    items()[0].click();
    await settle();
    expect(document.querySelector("[role=alert]")!.textContent).toBe("its pattern has changed");
    expect(props.onclose).not.toHaveBeenCalled();
  });

  it("opens a row picked while another was still opening, the newest pick alone", async () => {
    let done: (said: string) => void = () => {};
    const props = show({ onopen: vi.fn(() => new Promise<string>((r) => (done = r))) });
    items()[0].click();
    await settle();
    items()[3].click();
    items()[1].click();
    items()[3].click();
    expect(props.onopen).toHaveBeenCalledTimes(1);
    done("");
    await settle();
    expect((props.onopen as any).mock.calls).toEqual([["/work/a.rex"], ["/other/far.rex"]]);
  });

  it("greys the other rows during a run, and leaves them to the keyboard", async () => {
    const props = show({ busy: true });
    expect(items().map((b) => b.getAttribute("aria-disabled"))).toEqual(["true", null, "true", "true"]);
    expect(items()[0].title.split("\n")[0]).toBe("A run is in flight");
    expect(items().some((b) => (b as HTMLButtonElement).disabled)).toBe(false);
    items()[0].click();
    await settle();
    expect(props.onopen).not.toHaveBeenCalled();
    items()[1].focus();
    items()[1].dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowUp", bubbles: true }));
    flushSync();
    expect(document.activeElement).toBe(items()[0]);
  });

  it("keeps every letter from the window's shortcuts, one no row begins with too", () => {
    show();
    const heard: string[] = [];
    const listen = (e: KeyboardEvent) => heard.push(e.key);
    window.addEventListener("keydown", listen);
    for (const key of ["f", "r", "x", "?"]) items()[1].dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true }));
    window.removeEventListener("keydown", listen);
    expect(heard).toEqual(["?"]);
  });

  it("leaves Esc to a field being typed in", () => {
    const props = show({ docked: false });
    const field = document.body.appendChild(document.createElement("input"));
    const heard = vi.fn();
    field.addEventListener("keydown", heard);
    field.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    expect(heard).toHaveBeenCalledTimes(1);
    expect(props.onclose).not.toHaveBeenCalled();
    document.body.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    expect(props.onclose).toHaveBeenCalledTimes(1);
  });

  it("drops a refusal once a project has opened from outside the bar", async () => {
    const current = writable("/work/b.rex");
    const held = fromStore(current);
    app = mount(ProjectBar as any, { target: document.body, props: { listing, docked: true, onnew: vi.fn(),
      onremove: vi.fn(), onclose: vi.fn(), onopen: async () => "a is in use", get current() { return held.current; } } });
    flushSync();
    items()[0].click();
    await settle();
    expect(document.querySelector("[role=alert]")).not.toBeNull();
    current.set("/tmp/a.rex");
    await settle();
    expect(document.querySelector("[role=alert]")).toBeNull();
  });

  it("offers a moved project its two ways on, and a listed one no removal", async () => {
    show();
    items()[2].click();
    flushSync();
    const said = () => [...document.querySelectorAll("[role=menuitem]")].map((b) => b.textContent!.trim());
    expect(said()).toEqual(["Locate…", "Remove from list"]);
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));
    flushSync();
    items()[0].dispatchEvent(new MouseEvent("contextmenu", { bubbles: true, clientX: 5, clientY: 5 }));
    flushSync();
    expect(said()).toEqual(["Open", "Open containing folder"]);
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));
    flushSync();
    items()[3].dispatchEvent(new MouseEvent("contextmenu", { bubbles: true, clientX: 5, clientY: 5 }));
    flushSync();
    expect(said()).toEqual(["Open", "Remove from list", "Open containing folder"]);
  });
});
