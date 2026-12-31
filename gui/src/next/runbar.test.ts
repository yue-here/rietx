// @vitest-environment jsdom
// The runs a folder's window lists (WP-2438, part C). What a real batch does to
// them is `tests/test_gui_run_bar_browser.py`'s.
import { flushSync, mount, unmount } from "svelte";
import { fromStore, writable } from "svelte/store";
import { afterEach, describe, expect, it, vi } from "vitest";

import { GUARD } from "../test-guard";
import ProjectBar from "./ProjectBar.svelte";
import { heldStill, namesOf, runName, runRows, runState, runTip, type RunListing, type RunRow } from "./runbar";

const run = (id: string, more: Partial<RunRow> = {}): RunRow => ({ id, name: `candidate ${id}`, created: 0,
  state: "done", stopping: false, run: null, patterns: null, rwp: 0.0895, project: null, ...more });
const going = { state: "running", run: { what: "fitting", index: 2, of: 6 } };
const list = (...runs: RunRow[]): RunListing => ({ folder: "/work/tray", runs, older: 0 });

describe("a run's row", () => {
  it("says how far it is, else how it ended", () => {
    expect([run("a", going), run("a", { ...going, stopping: true }), run("a"), run("a", { rwp: null }),
      run("a", { patterns: 8 }), run("a", { state: "failed" }), run("a", { state: "cancelled", patterns: 8 }),
      run("a", { state: "abandoned" }), run("a", { state: "unknown" })].map(runState))
      .toEqual(["fitting 2/6", "stopping", "8.95 %", "finished", "8 patterns", "failed", "stopped", "unfinished", ""]);
  });
  it("has the rest in its tooltip", () => {
    const when = () => "31 Dec, 14:02:10";
    expect(runTip(run("a", { project: "FAp" }), when).split("\n")).toEqual(
      ["Show this run", "candidate a", "Started 31 Dec, 14:02:10", "In the project FAp", "Rwp 8.95 %"]);
    expect(runTip(run("a", { ...going, patterns: 6 }), when)).toContain("Pattern 2 of 6");
    expect(runTip(run("a", { state: "abandoned" }), when)).toContain("It ended without finishing");
    expect(runTip(run("a", { state: "unknown" }), when)).toContain("How it ended was not recorded");
    // a series' recorded Rwp is one pattern's
    expect(runTip(run("a", { patterns: 6 }), when)).not.toContain("Rwp");
  });
  it("is named by its start where nobody named it, the day left out today", () => {
    const at = new Date(2026, 11, 31, 14, 2, 10).getTime();
    const unnamed = (more = {}) => run("a", { name: null, created: at / 1000, ...more });
    const today = runName(unnamed(), at + 3.6e6), later = runName(unnamed(), at + 864e5);
    expect(later).toContain(today);
    expect(later.length).toBeGreaterThan(today.length);
    expect(today).toMatch(/02.10/); // to the second
    expect(runName(unnamed({ created: at / 1000 + 5 }), at)).not.toBe(today);
    // the folder's name is over the whole list, and a project's is not
    expect(runName(unnamed({ project: "FAp" }), at)).toBe(`FAp, ${today}`);
    expect(runTip(unnamed()).split("\n")[1]).toMatch(/^Started /);
    // a pool starts several in one second, and the time outlasts a long name's cut
    const runs = [unnamed(), unnamed({ id: "a2", created: at / 1000 + 0.25 }), unnamed({ id: "p", project: "FAp" }),
      run("b", { created: at / 1000 })];
    const rows = runRows(runs, at);
    expect([...namesOf(runs, at).values()]).toEqual(rows.map((r) => r.name + (r.tail ?? "")));
    expect(new Set(rows.map((r) => r.name)).size).toBe(4);
    expect(rows[1].name).toMatch(/02.10.250/);
    // whole in the tooltip, where a row has no room for it
    expect(rows[1].started).toMatch(/02.10.250/);
    expect(rows[2].started).not.toMatch(/02.10.000/);
    expect([rows[2].name, rows[2].tail, rows[3].tail]).toEqual(["FAp", `, ${today}`, undefined]);
  });
  it("keeps its place while the pointer is on the list, and says what it says now", () => {
    const now = list(run("c", going), run("b"), run("a"));
    const still = heldStill(list(run("b", going), run("a"), run("gone")), now);
    expect(runRows(still.runs).map((r) => [r.key, r.state])).toEqual([["b", "8.95 %"], ["a", "8.95 %"]]);
  });
});

describe("the bar of a folder's runs", () => {
  let bar: ReturnType<typeof mount> | undefined;
  afterEach(() => { if (bar) void unmount(bar); document.body.innerHTML = ""; });
  const names = () => [...document.querySelectorAll("[role=treeitem] .name")].map((n) => n.textContent);

  function draw(onrun = vi.fn(async (_: string) => ""), onclose = vi.fn()) {
    const runs = writable<RunListing | null>(null);
    const at = fromStore(runs);
    bar = mount(ProjectBar, { target: document.body, props: {
      get runs() { return at.current; }, current: "b", docked: false, following: true, onrun, onclose } });
    return { runs, onrun, onclose };
  }

  it("lists runs and nothing that edits, and a click shows one", async () => {
    const { runs, onrun, onclose } = draw();
    flushSync();
    expect(document.body.textContent).toContain("Reading the folder…");
    runs.set({ ...list(run("b", going), run("a")), older: 1 });
    flushSync();
    expect(names()).toEqual(["candidate b", "candidate a"]);
    expect(document.querySelector("h2")!.textContent).toBe("tray");
    expect(document.querySelector("[aria-selected=true] .name")!.textContent).toBe("candidate b");
    expect(document.body.textContent).toContain("1 older run is not listed");
    // the rows are the only buttons: no New project, no arrow, no ⋯
    expect(document.querySelectorAll("button")).toHaveLength(2);
    (document.querySelectorAll("[role=treeitem]")[1] as HTMLElement).click();
    expect(onrun).toHaveBeenCalledWith("a");
    await vi.waitFor(() => expect(onclose).toHaveBeenCalled(), GUARD);
  });

  it("stays open with the reason where a run cannot be shown", async () => {
    const { runs, onclose } = draw(vi.fn(async () => "this folder has no run"));
    runs.set(list(run("b")));
    flushSync();
    (document.querySelector("[role=treeitem]") as HTMLElement).click();
    await vi.waitFor(() => expect(document.querySelector("[role=alert]")?.textContent).toBe("this folder has no run"), GUARD);
    expect(onclose).not.toHaveBeenCalled();
  });
});
