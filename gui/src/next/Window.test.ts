// @vitest-environment jsdom
// The refinement window in the rebuilt page (WP-2216): the action bar's wiring,
// the status bar's findings count, Rwp and GoF on the bar while the graphs are
// hidden, and the recovery offer. Layout and the plot are a real browser's
// question (`tests/test_gui_layout_browser.py`); this pins the wiring.
import { flushSync, mount, tick, unmount } from "svelte";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const PROJECT = { path: "/tmp/fap.rex", name: "fap", head: "n1",
                  doc: { mode: "rietveld", ui: {}, excluded_regions: [] },
                  data: { filename: "FAP.XRA", n_points: 10, has_sigma: true }, n_phases: 1 };
const RESULT = {
  statistics: { rwp: 0.0928, gof: 1.66 },
  maturity: { immature: false },
  diagnostics: [{ level: "warning", code: "A" }, { level: "info", code: "B" },
                { level: "error", code: "C" }],
};
let result: any = RESULT;
let kept: any = { draft: null };
let recent: any[] = [];
/** The project the stub server has open. */
let served: any = PROJECT;
// an idle answer, so a second Refine is not refused as a run in flight
const runFit = vi.fn(async (_body: unknown) => ({ state: "idle", run: {} }));
const checkout = vi.fn(async (_node: string) => ({}));
let planned: any[] = [];
let plans: () => Promise<any> = async () => ({ plans: [] });
/** the page's reader of run frames, for a test that sends one */
let frame: (state: any) => void = () => {};
const patchProject = vi.fn(async (body: any): Promise<any> =>
  ({ ...served, doc: { ...served.doc, ui: body.ui ?? {} } }));
const putRecovery = vi.fn(async () => ({}));
const agentView = vi.fn(async (_path: string, _view: any, _withhold?: boolean): Promise<any> => null);
const patchSettings = vi.fn(async (_ui: any): Promise<any> => ({}));
let attached = false;
let ui: any = {};
const TEXT = 'rxt 2\nproject "fap"\n';
const putTextdoc = vi.fn(async (text: string, _rev: string, validateOnly: boolean) =>
  validateOnly ? { would_change: true } : { text, revision: "r2", applied: ["ref.set_values({...})"] });

vi.mock("../api", () => ({
  ApiError: class extends Error { code = ""; empty = false; },
  api: {
    settings: async () => ({ ui }),
    patchSettings: (patch: unknown) => patchSettings(patch),
    version: async () => ({ package_version: "9.9.9" }),
    project: async () => served,
    patchProject: (body: unknown) => patchProject(body),
    runState: async () => ({ state: "idle", run: {}, agent: { mode: "approval", n: 0, attached } }),
    capabilities: async () => ({}),
    help: async () => ({ docs_url: null }),
    recent: async () => ({ recent }),
    openProject: async (path: string) => (served = { ...PROJECT, path, name: "nac" }),
    examples: async () => ({ examples: [] }),
    events: async () => ({ events: [] }),
    result: async () => ({ result }),
    curves: async () => { throw Object.assign(new Error("none"), { empty: true }); },
    recovery: async () => kept,
    putRecovery: () => putRecovery(),
    params: async () => ({ head: "n1", rows: [] }),
    structure: async () => ({ phases: [] }),
    run: (body: unknown) => runFit(body),
    plan: async () => ({ plan: { stages: planned, correlation_guard: 0.98 }, preset: null }),
    plans: () => plans(),
    planResolve: async () => ({ stages: [], order_problem: null, set_aside: [] }),
    history: async () => ({ head: "n1", nodes: [{ id: "n0", kind: "root", parents: [] },
                                                { id: "n1", kind: "stage", parents: ["n0"] }] }),
    checkout: (node: string) => checkout(node),
    agentView: (path: string, view: unknown, withhold?: boolean) =>
      withhold ? agentView(path, view, true) : agentView(path, view),
    textdoc: async () => ({ text: TEXT, revision: "r1" }),
    putTextdoc: (t: string, r: string, v: boolean) => putTextdoc(t, r, v),
  },
}));
// CodeMirror lays out with ranges jsdom lacks; the Text tab's wiring is what is pinned here
vi.mock("../lib/editor", () => ({
  createEditor: () => ({ setDoc() {}, setProblems() {}, setTheme() {}, setEdited() {},
                         refresh() {}, destroy() {}, goToLine() {} }),
}));
vi.mock("../lib/stream", async (original) => ({
  ...(await original<typeof import("../lib/stream")>()),
  follow: (_event: unknown, state: (s: any) => void) => ((frame = state), () => {}),
}));

import { GUARD } from "../test-guard";
import Frame from "./Frame.svelte";

let app: ReturnType<typeof mount> | null = null;

async function boot() {
  app = mount(Frame, { target: document.body });
  for (let i = 0; i < 24; i++) await tick();
  flushSync();
}

const button = (name: string) => [...document.querySelectorAll<HTMLButtonElement>("button")]
  .find((b) => (b.getAttribute("aria-label") ?? b.textContent ?? "").trim() === name);

beforeEach(() => {
  result = RESULT;
  kept = { draft: null };
  planned = [];
  plans = async () => ({ plans: [] });
  recent = [];
  served = PROJECT;
  runFit.mockClear();
  checkout.mockClear();
  agentView.mockReset();
  patchSettings.mockReset();
  attached = false;
  ui = {};
  vi.stubGlobal("matchMedia", () => ({ matches: false, addEventListener() {}, removeEventListener() {} }));
});

afterEach(() => {
  if (app) unmount(app);
  app = null;
  document.body.innerHTML = "";
  vi.unstubAllGlobals();
});

describe("the status bar's right half", () => {
  it("counts the result's errors and warnings at rest", async () => {
    await boot();
    expect(document.querySelector("footer .right button")!.getAttribute("aria-label")).toBe("1 error, 1 warning");
  });

  it("is empty with no fit", async () => {
    result = null;
    await boot();
    expect(document.querySelector("footer .right")!.textContent!.trim()).toBe("");
  });
});

describe("the Parameters panel at /next", () => {
  it("is the rebuild's own, with the prototype's filter text", async () => {
    await boot();
    const filter = document.querySelector<HTMLInputElement>("#param-filter")!;
    expect(filter.placeholder).toBe("Filter, for example biso or Ca1");
    expect(filter.classList.contains("mono")).toBe(false);
  });
});

describe("the action bar", () => {
  it("ends the model panel with Revert, Apply and Refine ticked, the first two idle without edits", async () => {
    await boot();
    const bar = document.querySelector("section.model .actions")!;
    expect(bar).not.toBeNull();
    expect(button("Revert")!.disabled).toBe(true);
    expect(button("Apply")!.disabled).toBe(true);
    expect(button("Refine ticked")!.disabled).toBe(false);
    expect(button("Run plan:\u00a0this project's plan")!.disabled).toBe(false);
  });

  it("refines what is ticked on Refine ticked and on ⌘Enter", async () => {
    await boot();
    button("Refine ticked")!.click();
    for (let i = 0; i < 4; i++) await tick();
    expect(runFit).toHaveBeenLastCalledWith({ kind: "fit", ticked: true });
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", metaKey: true, bubbles: true }));
    for (let i = 0; i < 4; i++) await tick();
    expect(runFit).toHaveBeenCalledTimes(2);
  });

  it("keeps ⌘Z off the model while a run's request is on its way (WP-2378)", async () => {
    await boot();
    const undo = async () => {
      window.dispatchEvent(new KeyboardEvent("keydown", { key: "z", metaKey: true, bubbles: true }));
      for (let i = 0; i < 24; i++) await tick();
    };
    let answer!: (frame: any) => void;
    runFit.mockImplementationOnce(() => new Promise((resolve) => (answer = resolve)));
    button("Refine ticked")!.click();
    for (let i = 0; i < 4; i++) await tick();
    expect(runFit).toHaveBeenCalledTimes(1);
    await undo();
    expect(checkout).not.toHaveBeenCalled();
    // nor does any button that waits for a run: a click there is as early
    expect(document.querySelector<HTMLButtonElement>(".actions button.refine")!.disabled).toBe(true);
    answer({ state: "idle", run: {} });
    for (let i = 0; i < 24; i++) await tick();
    await undo();
    expect(checkout).toHaveBeenLastCalledWith("n0");
  });

  it("says from the press which run was asked for, however late the answer (WP-2389)", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    try {
      await boot();
      const slot = () => document.querySelector("footer .run")!.textContent!.trim();
      const says = () => [".plan", ".refine"].map((s) => document.querySelector(`.actions ${s}`)!.textContent!.trim());
      const before = { kind: "fit", name: null, status: "converged", rwp: 0.05, elapsed: 1, completed_stages: [] };
      frame({ state: "idle", project: PROJECT.path, run: before });
      flushSync();
      expect(slot()).toBe("Ran plan: Rwp 5.00 %, 1.00 s");
      const idle = says();
      let answer!: (frame: any) => void;
      runFit.mockImplementationOnce(() => new Promise((resolve) => (answer = resolve)));
      button("Refine ticked")!.click();
      flushSync();
      // the run before was the plan's, and `Run plan` was not pressed
      for (const ms of [0, 499, 2000]) {
        vi.advanceTimersByTime(ms);
        flushSync();
        expect(slot()).toBe("Refining the ticked parameters");
        expect(says()).toEqual([idle[0], "Refining…"]);
      }
      const ran = { ...before, name: "cycle", rwp: 0.04, elapsed: 0.1 };
      frame({ state: "idle", project: PROJECT.path, run: ran });
      answer({ state: "running", run: ran });
      for (let i = 0; i < 24; i++) await tick();
      flushSync();
      expect(slot()).toBe("Refined ticked: Rwp 4.00 %, 0.10 s");
      expect(says()).toEqual(idle);
    } finally {
      vi.useRealTimers();
    }
  });

  it("replaces a refusal with a run from elsewhere that ended between two frames (WP-2341)", async () => {
    await boot();
    const slot = () => document.querySelector("footer .run")!.textContent!.trim();
    frame({ state: "idle", project: PROJECT.path, run: { kind: null, status: null } });
    runFit.mockImplementationOnce(async () => { throw new Error("occ is ticked"); });
    button("Run plan:\u00a0this project's plan")!.click();
    for (let i = 0; i < 24; i++) await tick();
    flushSync();
    expect(slot()).toBe("Not refined. occ is ticked");
    frame({ state: "idle", project: PROJECT.path, run: {
      kind: "fit", name: "cycle", status: "converged", rwp: 0.04, elapsed: 0.1, completed_stages: [] } });
    flushSync();
    expect(slot()).toBe("Refined ticked: Rwp 4.00 %, 0.10 s");
  });

  it("puts the keyboard on the first plan once the plans arrive, until a key is pressed", async () => {
    const row = { name: "a", title: "First plan", description: "", modes: ["rietveld"], group: "general", unavailable: null };
    const on = () => (document.activeElement?.textContent ?? "").trim();
    for (const pressed of [false, true]) {
      let answer!: (a: any) => void;
      plans = () => new Promise((resolve) => (answer = resolve));
      await boot();
      button("Choose a plan")!.click();
      flushSync();
      expect(on()).toBe("Edit this plan…");
      if (pressed) window.dispatchEvent(new KeyboardEvent("keydown", { key: "Shift", bubbles: true }));
      answer({ plans: [row] });
      for (let i = 0; i < 24; i++) await tick();
      flushSync();
      expect(document.querySelector("[role=menu]")!.textContent).toContain("First plan");
      expect(on()).toBe(pressed ? "Edit this plan…" : "First plan");
      unmount(app!);
      app = null;
    }
  });

  it("takes each ⌘Z pressed during a step in turn, and none from a key held down (WP-2406)", async () => {
    await boot();
    const press = async (repeat = false) => {
      window.dispatchEvent(new KeyboardEvent("keydown", { key: "z", metaKey: true, bubbles: true, repeat }));
      for (let i = 0; i < 24; i++) await tick();
    };
    let land!: (answer: any) => void;
    checkout.mockImplementationOnce(() => new Promise((resolve) => (land = resolve)));
    await press();
    await press();
    await press(true);
    expect(checkout).toHaveBeenCalledTimes(1);
    land({});
    for (let i = 0; i < 48; i++) await tick();
    expect(checkout).toHaveBeenCalledTimes(2);
  });

  it("takes a ⇧⌘Z pressed during the ⌘Z it takes back (WP-2406)", async () => {
    await boot();
    const press = async (shiftKey: boolean) => {
      window.dispatchEvent(new KeyboardEvent("keydown", { key: "z", metaKey: true, shiftKey, bubbles: true }));
      for (let i = 0; i < 24; i++) await tick();
    };
    // the tree's head follows the checkouts, as the server's does
    let at = "n1";
    const { api } = await import("../api");
    const read = vi.spyOn(api, "history").mockImplementation(async () => ({ head: at, nodes: [
      { id: "n0", kind: "root", parents: [] }, { id: "n1", kind: "stage", parents: ["n0"] }] }) as any);
    let land!: (answer: any) => void;
    checkout.mockImplementationOnce(() => new Promise((resolve) => (land = resolve)));
    await press(false);
    await press(true);
    at = "n0";
    land({});
    for (let i = 0; i < 48; i++) await tick();
    expect(checkout.mock.calls.map(([node]) => node)).toEqual(["n0", "n1"]);
    read.mockRestore();
  });

  it("refines what is ticked on `r`, but never from a text field (WP-2214 row 231)", async () => {
    await boot();
    document.querySelector<HTMLInputElement>("#param-filter")!.dispatchEvent(
      new KeyboardEvent("keydown", { key: "r", bubbles: true }));
    for (let i = 0; i < 4; i++) await tick();
    expect(runFit).not.toHaveBeenCalled();
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "r", bubbles: true }));
    for (let i = 0; i < 4; i++) await tick();
    expect(runFit).toHaveBeenLastCalledWith({ kind: "fit", ticked: true });
  });

  it("brings the Parameters tab up on `/` (WP-2214 rows 83, 234)", async () => {
    // the focus itself needs rows, which this stub serves none of; the
    // inventory walk presses `/` in chromium (tests/test_gui_inventory_browser.py)
    await boot();
    const tab = (name: string) => [...document.querySelectorAll<HTMLButtonElement>(
      "section.model .tabs [role=tab]")].find((b) => b.textContent!.trim() === name)!;
    tab("Plan").click();
    flushSync();
    expect(tab("Plan").getAttribute("aria-selected")).toBe("true");
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "/", bubbles: true }));
    for (let i = 0; i < 4; i++) await tick();
    expect(tab("Parameters").getAttribute("aria-selected")).toBe("true");
  });

  it("runs the project's plan on Run plan, whatever is ticked", async () => {
    await boot();
    button("Run plan:\u00a0this project's plan")!.click();
    for (let i = 0; i < 4; i++) await tick();
    expect(runFit).toHaveBeenLastCalledWith({ kind: "fit" });
  });

  it("lists the plans on the arrow beside Run plan, and running is not one of them", async () => {
    await boot();
    runFit.mockClear();
    const arrow = button("Choose a plan")!;
    expect(arrow.getAttribute("aria-expanded")).toBe("false");
    arrow.click();
    flushSync();
    expect(arrow.getAttribute("aria-expanded")).toBe("true");
    const menu = document.querySelector('[role="menu"][aria-label="Plan"]')!;
    expect(menu.textContent).toContain("Built-in plans");
    const edit = [...menu.querySelectorAll<HTMLButtonElement>("button")].find((b) => b.textContent!.includes("Edit this plan…"))!;
    edit.click();
    for (let i = 0; i < 4; i++) await tick();
    flushSync();
    expect(document.querySelector('[role="menu"]')).toBeNull();
    const tab = [...document.querySelectorAll('section.model [role="tab"]')].find((t) => t.textContent!.trim() === "Plan")!;
    expect(tab.getAttribute("aria-selected")).toBe("true");
    expect(runFit).not.toHaveBeenCalled();
  });

  it("has one button for the edits where the row is narrow, idle without any", async () => {
    await boot();
    expect(button("No edits")!.disabled).toBe(true);
  });

  it("refines all at once with In stages cleared, and keeps that with the project", async () => {
    await boot();
    patchProject.mockClear();
    const box = document.querySelector<HTMLInputElement>(".actions .stages input")!;
    expect(box.checked).toBe(true);
    box.click();
    for (let i = 0; i < 24; i++) await tick();
    expect(patchProject.mock.calls.map(([body]) => body.ui)).toEqual([{ in_stages: false }]);
    button("Refine ticked")!.click();
    for (let i = 0; i < 4; i++) await tick();
    expect(runFit).toHaveBeenLastCalledWith({ kind: "fit", ticked: true, staged: false });
    // the plan has its own stages
    runFit.mockClear();
  });

  it("carries Rwp and GoF only while the graphs are hidden", async () => {
    await boot();
    const bar = () => document.querySelector("section.model .actions")!.textContent!;
    expect(bar()).not.toContain("Rwp");
    button("Hide the graphs")!.click();
    flushSync();
    expect(bar()).toContain("9.28 %");
    expect(bar()).toContain("1.66");
  });
});

describe("what an agent is told of the screen (WP-2401)", () => {
  const whole = { graph: "pattern", two_theta: null, selected: [], selected_peak: null, pattern_label: null };

  it("is the graph that is up, said once as it settles, and none while the graphs are hidden", async () => {
    await boot();
    expect(agentView).not.toHaveBeenCalled();
    await vi.waitFor(() => expect(agentView).toHaveBeenCalledTimes(1), GUARD);
    expect(agentView).toHaveBeenLastCalledWith("/tmp/fap.rex", whole);
    button("Hide the graphs")!.click();
    flushSync();
    await vi.waitFor(() => expect(agentView).toHaveBeenLastCalledWith(
      "/tmp/fap.rex", { ...whole, graph: null }), GUARD);
    expect(agentView).toHaveBeenCalledTimes(2);
  });

  it("is said again on the return to this window, and withdrawn as the page closes", async () => {
    await boot();
    await vi.waitFor(() => expect(agentView).toHaveBeenCalledTimes(1), GUARD);
    window.dispatchEvent(new Event("focus"));
    await vi.waitFor(() => expect(agentView).toHaveBeenCalledTimes(2), GUARD);
    expect(agentView).toHaveBeenLastCalledWith("/tmp/fap.rex", whole);
    window.dispatchEvent(new Event("pagehide"));
    expect(agentView).toHaveBeenLastCalledWith("/tmp/fap.rex", null);
  });

  it("is not said by a tab behind another, until the person turns to it", async () => {
    const hidden = vi.spyOn(document, "hidden", "get").mockReturnValue(true);
    try {
      await boot();
      button("Hide the graphs")!.click();
      flushSync();
      await new Promise((resolve) => setTimeout(resolve, 400)); // past the page's own wait
      expect(agentView).not.toHaveBeenCalled();
      hidden.mockReturnValue(false);
      document.dispatchEvent(new Event("visibilitychange"));
      await vi.waitFor(() => expect(agentView).toHaveBeenCalledTimes(1), GUARD);
      expect(agentView).toHaveBeenLastCalledWith("/tmp/fap.rex", { ...whole, graph: null });
    } finally {
      hidden.mockRestore();
    }
  });

  const seen = { ...whole, two_theta: [24, 31], withheld: [], turned_off: false };
  const line = () => document.querySelector("footer .sees .words")?.textContent?.trim() ?? "";
  const box = () => document.querySelector<HTMLInputElement>(".dlg input[type=checkbox]")!;

  it("is said on the status bar as the server answers it, while an agent is attached", async () => {
    agentView.mockResolvedValue(seen);
    await boot();
    await vi.waitFor(() => expect(agentView).toHaveBeenCalled(), GUARD);
    await tick();
    expect(line()).toBe("");
    unmount(app!);
    attached = true;
    await boot();
    await vi.waitFor(() => expect(line()).toBe("Agent sees: 24.0–31.0° 2θ"), GUARD);
    // the page sends the view with the ×, and says what the server then hands out
    agentView.mockResolvedValue({ ...seen, two_theta: null, withheld: ["two_theta"] });
    button("Withhold from the agent")!.click();
    expect(agentView).toHaveBeenLastCalledWith("/tmp/fap.rex", whole, true);
    await vi.waitFor(() => expect(line()).toBe("Agent sees: Pattern graph, range withheld"), GUARD);
    expect(button("Withhold from the agent")).toBeUndefined();
  });

  it("is not sent once Settings turns it off, and is sent again when it is on", async () => {
    attached = true;
    agentView.mockResolvedValue(seen);
    await boot();
    await vi.waitFor(() => expect(line()).not.toBe(""), GUARD);
    document.querySelector<HTMLButtonElement>("footer .sees .words")!.click();
    flushSync();
    expect(box().checked).toBe(true);
    box().click();
    flushSync();
    expect(patchSettings).toHaveBeenLastCalledWith({ agent_view: false });
    expect(line()).toBe("");
    const sent = agentView.mock.calls.length;
    window.dispatchEvent(new Event("focus"));
    await new Promise((resolve) => setTimeout(resolve, 400));
    expect(agentView).toHaveBeenCalledTimes(sent);
    box().click();
    flushSync();
    await vi.waitFor(() => expect(line()).toBe("Agent sees: 24.0–31.0° 2θ"), GUARD);
  });

  it("stays on where the server did not take the choice", async () => {
    await boot();
    patchSettings.mockRejectedValue(new Error("refused"));
    button("Settings")!.click();
    flushSync();
    box().click();
    await vi.waitFor(() => expect(box().checked).toBe(true), GUARD);
  });

  it("is never sent by a window opened with it off", async () => {
    ui = { agent_view: false };
    await boot();
    await new Promise((resolve) => setTimeout(resolve, 400));
    expect(agentView).not.toHaveBeenCalled();
  });
});

describe("the recovery offer", () => {
  it("offers kept Parameters edits when the project opens", async () => {
    kept = { draft: { count: 1, params: { values: { "phases.0.scale": "2" } } }, saved_utc: null };
    await boot();
    expect(document.body.textContent).toMatch(/Unapplied edits/);
  });

  it("names the Text part beside the Parameters edits, so Discard is understood", async () => {
    // WP-2213 (ruled 2026-11-17): the dialog says what Discard would drop.
    // A Model arm kept by the page before the swap has no panel to go back
    // to, so it is not offered (WP-2378)
    kept = { draft: { count: 1, params: { values: { "phases.0.scale": "2" } },
                      text: { buffer: "rxt 2\n# note\n", revision: "r1" },
                      model: { count: 1, edits: { "phases.0.name": "x" }, params: {},
                               positions: {}, vary: {}, atom: null } },
             saved_utc: null, head: "n1", head_now: "n2" };
    await boot();
    const lines = [...document.querySelectorAll(".rc-dialog p")].map((p) => p.textContent);
    expect(lines).toEqual([
      "Not applied when the project closed: 1 edit waiting at Apply and the Text document.",
      "The project has been refined or edited since. Restored values will replace the current ones. "
      + "The Text document comes back marked out of date. Copy what you need from it, then re-read.",
    ]);
  });

  it("offers nothing when no edits were kept", async () => {
    await boot();
    expect(document.body.textContent).not.toMatch(/Unapplied edits/);
  });

  it("restores a kept Text buffer into the Text tab as one pending edit (WP-2231)", async () => {
    kept = { draft: { count: 0, text: { buffer: TEXT + "limits none\n", revision: "r1" } },
             saved_utc: null, head: "n1", head_now: "n1" };
    await boot();
    expect(document.querySelector(".rc-dialog p")!.textContent)
      .toBe("Not applied when the project closed: the Text document.");
    button("Restore")!.click();
    for (let i = 0; i < 24; i++) await tick();
    flushSync();
    const tab = [...document.querySelectorAll<HTMLButtonElement>("section.model .tabs button")]
      .find((b) => b.textContent!.trim() === "Text")!;
    expect(tab.getAttribute("aria-selected")).toBe("true");
    expect(document.querySelector("section[aria-label=text] .file")!.textContent).toBe("fap.rxt");
    expect(document.querySelector("section[aria-label=text] .sync")!.textContent).toBe("edited");
    expect(document.querySelector(".actions .pending")!.textContent!.trim()).toBe("1 pending");
  });

  it("applies the Text buffer from the bar's Apply, before anything else", async () => {
    kept = { draft: { count: 0, text: { buffer: TEXT + "limits none\n", revision: "r1" } },
             saved_utc: null, head: "n1", head_now: "n1" };
    putTextdoc.mockClear();
    await boot();
    button("Restore")!.click();
    for (let i = 0; i < 24; i++) await tick();
    flushSync();
    button("Apply")!.click();
    for (let i = 0; i < 24; i++) await tick();
    flushSync();
    expect(putTextdoc.mock.calls.filter((c) => c[2] === false))
      .toEqual([[TEXT + "limits none\n", "r1", false]]);
    expect(document.querySelector(".actions .pending")!.textContent!.trim()).toBe("");
    // the applied buffer clears the copy, after the writer's delay
    putRecovery.mockClear();
    await new Promise((resolve) => setTimeout(resolve, 700));
    expect(putRecovery).toHaveBeenCalledTimes(1);
  });

  it("runs a Refine pressed while an Apply is on its way (WP-2378)", async () => {
    // the press was dropped, and nothing said so
    kept = { draft: { count: 0, text: { buffer: TEXT + "limits none\n", revision: "r1" } },
             saved_utc: null, head: "n1", head_now: "n1" };
    await boot();
    button("Restore")!.click();
    for (let i = 0; i < 24; i++) await tick();
    flushSync();
    putTextdoc.mockClear();
    let answer: (a: any) => void = () => {};
    putTextdoc.mockImplementationOnce(() => new Promise((resolve) => { answer = resolve; }));
    button("Apply")!.click();
    await tick();
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", metaKey: true, bubbles: true }));
    for (let i = 0; i < 24; i++) await tick();
    expect(runFit).not.toHaveBeenCalled();
    answer({ text: TEXT + "limits none\n", revision: "r2", applied: ["ref.set_values({...})"] });
    for (let i = 0; i < 48; i++) await tick();
    expect(putTextdoc).toHaveBeenCalledTimes(1);
    expect(runFit).toHaveBeenCalledTimes(1);
    // the writer's delay, so its clear lands in no later test
    await new Promise((resolve) => setTimeout(resolve, 700));
  });

  it("runs no Refine on a project opened while it waits for an Apply (WP-2378)", async () => {
    kept = { draft: { count: 0, text: { buffer: TEXT + "limits none\n", revision: "r1" } },
             saved_utc: null, head: "n1", head_now: "n1" };
    recent = [{ path: PROJECT.path, name: "fap.rex", missing: false },
              { path: "/tmp/nac.rex", name: "nac.rex", missing: false }];
    const settle = async () => { for (let i = 0; i < 48; i++) await tick(); flushSync(); };
    const item = (name: string) => [...document.querySelectorAll<HTMLButtonElement>("[role=menuitem]")]
      .find((b) => b.textContent!.trim().startsWith(name))!;
    await boot();
    button("Restore")!.click();
    await settle();
    kept = { draft: null };
    let answer: (a: any) => void = () => {};
    putTextdoc.mockImplementationOnce(() => new Promise((resolve) => { answer = resolve; }));
    button("Apply")!.click();
    await tick();
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", metaKey: true, bubbles: true }));
    document.querySelector<HTMLButtonElement>("header .proj button")!.click();
    await settle();
    item("Open recent").click();
    await settle();
    item("nac").click();
    await settle();
    expect(document.querySelector("header .proj")!.textContent).toContain("nac");
    answer({ text: TEXT + "limits none\n", revision: "r2", applied: ["ref.set_values({...})"] });
    await settle();
    expect(runFit).not.toHaveBeenCalled();
    await new Promise((resolve) => setTimeout(resolve, 700));
  });

  it("runs a stage asked for while an Apply is on its way, once it has landed (WP-2378)", async () => {
    // it met the Text tab mid-apply, took that for a refusal and ran nothing
    planned = [{ name: "cell", turn_on: ["phases.*.cell.*"] }];
    kept = { draft: { count: 0, text: { buffer: TEXT + "limits none\n", revision: "r1" } },
             saved_utc: null, head: "n1", head_now: "n1" };
    await boot();
    button("Restore")!.click();
    for (let i = 0; i < 24; i++) await tick();
    flushSync();
    let answer: (a: any) => void = () => {};
    putTextdoc.mockImplementationOnce(() => new Promise((resolve) => { answer = resolve; }));
    button("Apply")!.click();
    await tick();
    document.body.dispatchEvent(new KeyboardEvent("keydown", { key: ".", bubbles: true }));
    for (let i = 0; i < 24; i++) await tick();
    expect(runFit).not.toHaveBeenCalled();
    answer({ text: TEXT + "limits none\n", revision: "r2", applied: ["ref.set_values({...})"] });
    for (let i = 0; i < 48; i++) await tick();
    expect(runFit).toHaveBeenCalledTimes(1);
    expect(runFit.mock.calls[0][0]).toMatchObject({ kind: "stage", stage: { name: "cell" } });
    await new Promise((resolve) => setTimeout(resolve, 700));
  });

  it("offers nothing for kept Model forms, and leaves that copy alone", async () => {
    // WP-2213: this page has no panel for the arm; the copy is shared with today's page
    kept = { draft: { count: 0,
                      model: { count: 1, edits: { "phases.0.name": "x" }, params: {},
                               positions: {}, vary: {}, atom: null } },
             saved_utc: null, head: "n1", head_now: "n1" };
    putRecovery.mockClear();
    await boot();
    expect(document.body.textContent).not.toMatch(/Unapplied edits/);
    await new Promise((resolve) => setTimeout(resolve, 700));
    expect(putRecovery).not.toHaveBeenCalled();
  });
});
