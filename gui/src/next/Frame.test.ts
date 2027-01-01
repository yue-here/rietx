// @vitest-environment jsdom
// The rebuilt page's frame (WP-2215): the bars' order, the panel toggles and
// their keys, the workflow menu and Settings. Layout itself is a real browser's
// question (`tests/test_gui_layout_browser.py`); this pins the wiring.
import { flushSync, mount, tick, unmount } from "svelte";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const PROJECT = { path: "/tmp/fap.rex", name: "fap", doc: { mode: "rietveld", ui: {} },
                  data: { filename: "FAP.XRA", n_points: 10, has_sigma: true }, n_phases: 1 };
let project: any = PROJECT;
let run: any = { state: "idle", run: {} };
let fit: any = null;
/** the person's stored settings, `GET /api/settings`'s `ui` */
let settingsUi: any = {};
const patchSettings = vi.fn(async (_ui: unknown) => ({}));
const patchProject = vi.fn(async (patch: any) => ({
  ...project, doc: { ...project.doc, ui: { ...project.doc.ui, ...(patch.ui ?? {}) } } }));
const cancel = vi.fn(async () => ({ state: "cancelling", run: {} }));
const report = vi.fn(async (): Promise<any> => ({ report: {
  summary: "One region holds most of the misfit.", rwp: 0.1, gof: 1.5, attribution: [],
  suggested_actions: [], regions: [], residual_peaks: [] }, apply: [] }));
const applyAction = vi.fn(async (kind: string, _paths?: string[]) => ({
  applied: { kind, expected_delta_chi2: 16.19, stage: { name: "zero" } },
  api_call: 'ref.run_stage(Stage("zero"))', undo: "n0001", chi2_before: 90,
  state: "running", run: {}, head: "n0001" }));

vi.mock("../api", () => ({
  ApiError: class extends Error { code = ""; },
  api: {
    agentView: () => {},
    settings: async () => ({ ui: settingsUi }),
    patchSettings: (ui: any) => patchSettings(ui),
    patchProject: (patch: any) => patchProject(patch),
    version: async () => ({ package_version: "9.9.9" }),
    project: async () => {
      if (!project) throw Object.assign(new Error("none"), { code: "NO_PROJECT" });
      return project;
    },
    runState: async () => run,
    result: async () => {
      if (!fit) throw Object.assign(new Error("none"), { code: "NO_RESULT" });
      return { result: fit };
    },
    capabilities: async () => ({}),
    help: async () => ({ docs_url: "https://example.invalid/docs/" }),
    recent: async () => ({ recent: [] }),
    examples: async () => ({ examples: [{ name: "fap", title: "Fluorapatite", built: false }] }),
    cancel: () => cancel(),
    report: () => report(),
    applyAction: (kind: string, paths?: string[]) => applyAction(kind, paths),
    events: async () => ({ events: [] }),
    agent: async () => ({ mode: "approval", notice: null, waiting: [], held: {}, taken: null, attached: false,
                          agent: { state: "away", title: null }, notes: [], rows: [] }),
    history: async () => ({ head: "n0001", n_nodes: 2, turns: [], nodes: [
      { id: "n0000", parents: [], children: ["n0001"], label: "", created_utc: "2026-11-22T10:00:00+00:00",
        kind: "root", name: "", action: {}, api_call: "", status: null, n_iterations: null, rwp: null,
        gof: null, n_free: null, n_diagnostics: 0, diagnostics: [], tags: [], scores: {}, notes: {} },
      { id: "n0001", parents: ["n0000"], children: [], label: "", created_utc: "2026-11-22T10:01:00+00:00",
        kind: "stage", name: "scale_bkg", action: {}, api_call: "", status: "converged", n_iterations: 3,
        rwp: 0.2, gof: 2, n_free: 4, n_diagnostics: 0, diagnostics: [], tags: [], scores: {}, notes: {} },
    ] }),
  },
}));
vi.mock("../lib/stream", async (original) => ({
  ...(await original<typeof import("../lib/stream")>()),
  follow: () => () => {},
}));

import Frame from "./Frame.svelte";
import { numberFormat } from "../lib/prefs.svelte";

let app: ReturnType<typeof mount> | null = null;

async function boot() {
  app = mount(Frame, { target: document.body });
  for (let i = 0; i < 16; i++) await tick();
  flushSync();
}

function key(k: string, more: KeyboardEventInit = {}) {
  window.dispatchEvent(new KeyboardEvent("keydown", { key: k, metaKey: true, bubbles: true, ...more }));
  flushSync();
}

const byLabel = (label: string) =>
  document.querySelector<HTMLButtonElement>(`button[aria-label="${label}"]`);

beforeEach(() => {
  project = PROJECT;
  settingsUi = {};
  run = { state: "idle", run: {} };
  fit = null;
  vi.stubGlobal("matchMedia", () => ({ matches: false, addEventListener() {}, removeEventListener() {} }));
});

afterEach(() => {
  if (app) unmount(app);
  app = null;
  document.body.innerHTML = "";
  vi.unstubAllGlobals();
});

describe("the top bar", () => {
  it("holds the project bar's button, the graphs toggle, the workflow menu, the project name, Settings and the model toggle, in order", async () => {
    await boot();
    const bar = document.querySelector("header.topbar")!;
    const names = [...bar.querySelectorAll("button")].map(
      (b) => b.getAttribute("aria-label") ?? b.textContent!.replace(/\s+/g, " ").trim());
    expect(names).toEqual(["Show the projects", "Hide the graphs", "Refinement", "fap", "Settings", "Hide the model"]);
    expect(bar.textContent).not.toContain("rietx");
  });

  it("is drawn without a project, its project controls disabled", async () => {
    project = null;
    await boot();
    expect(byLabel("Hide the graphs")!.disabled).toBe(true);
    expect(byLabel("Hide the model")!.disabled).toBe(true);
    expect(document.querySelector<HTMLButtonElement>("button.mbtn.wf")!.disabled).toBe(true);
    expect(byLabel("Show the console")!.disabled).toBe(true);
  });

  // Yue, 2026-12-17: "it's okay to have the lockup and the version number on
  // the start screen", amending the 2026-11-10 ruling as WP-2214 row 213 read it
  it("frames the start screen with no project, headed by the lockup and the version", async () => {
    project = null;
    await boot();
    const start = document.querySelector('section[aria-label="Start"]')!;
    expect(start).not.toBeNull();
    expect(document.querySelector('section[aria-label="Graphs"]')).toBeNull();
    expect(start.textContent).toContain("New project…");
    const brand = start.querySelector(".left .brand")!;
    expect(brand.querySelector('[role="img"][aria-label="rietx"] svg[viewBox="0 0 32 32"]')).not.toBeNull();
    expect(brand.textContent).toContain("Version 9.9.9");
    // above New project…, as the prototype draws it
    expect(brand.nextElementSibling!.textContent).toBe("New project…");
  });
});

describe("the panels", () => {
  it("hide from their toggles and their keys, and never both sides at once", async () => {
    await boot();
    expect(document.querySelector('section[aria-label="Graphs"]')).not.toBeNull();
    key("b");
    expect(document.querySelector('section[aria-label="Graphs"]')).toBeNull();
    expect(byLabel("Hide the model")!.disabled).toBe(true);
    key("∫", { altKey: true, code: "KeyB" });
    expect(document.querySelector('section[aria-label="Model"]')).not.toBeNull();
    byLabel("Show the graphs")!.click();
    flushSync();
    key("∫", { altKey: true, code: "KeyB" });
    // hidden, never unmounted: the Parameters panel keeps its pending edits
    expect(document.querySelector('section[aria-label="Model"]')!.classList.contains("gone")).toBe(true);
  });

  // ⌃1 on a Mac and Alt+1 elsewhere, as VS Code's, and jsdom may be either
  const tab = (n: number, shiftKey = false) => {
    const mac = /Mac/.test(navigator.platform);
    key(String(n), { code: `Digit${n}`, metaKey: false, ctrlKey: mac, altKey: !mac, shiftKey });
  };
  const picked = (list: string) => document.querySelector(
    `[role=tablist][aria-label="${list}"] [role=tab][aria-selected=true]`)?.textContent?.trim();

  it("pick a tab by its place, the graphs then the model, and the bottom's with Shift", async () => {
    await boot();
    tab(3);
    expect(picked("Graphs")).toBe("Background");
    tab(7);
    expect(picked("Model")).toBe("Plan");
    tab(9);
    expect(picked("Model")).toBe("History");
    tab(2, true);
    expect(picked("Console and report")).toBe("Report");
    tab(2, true);
    expect(document.querySelector('section[aria-label="Console and report"]')).toBeNull();
    // a tab whose panel is hidden brings it back
    key("b");
    expect(byLabel("Show the graphs")).not.toBeNull();
    tab(1);
    expect(picked("Graphs")).toBe("Pattern");
    expect(byLabel("Hide the graphs")).not.toBeNull();
  });

  it("show the bottom panel from the status bar and ⌘J, hidden at first", async () => {
    await boot();
    const bottom = () => document.querySelector('section[aria-label="Console and report"]');
    expect(bottom()).toBeNull();
    byLabel("Show the console")!.click();
    flushSync();
    expect(bottom()).not.toBeNull();
    key("j");
    expect(bottom()).toBeNull();
  });

  it("open at the widths the project keeps, and keep a reset with it (row 251)", async () => {
    project = { ...PROJECT, doc: { ...PROJECT.doc, ui: { side_width: 640, console_height: 260 } } };
    await boot();
    const model = document.querySelector<HTMLElement>('section[aria-label="Model"]')!;
    expect(model.style.flex).toBe("0 1 640px");
    byLabel("Show the console")!.click();
    flushSync();
    const bottom = document.querySelector<HTMLElement>('section[aria-label="Console and report"]')!;
    expect(bottom.style.flex).toBe("0 0 260px");
    // a double-click on a grip resets the size, and the project forgets it
    patchProject.mockClear();
    bottom.querySelector<HTMLElement>(".grip")!.dispatchEvent(new MouseEvent("dblclick", { bubbles: true }));
    for (let i = 0; i < 4; i++) await tick();
    expect(patchProject).toHaveBeenCalledWith({ ui: { console_height: null } });
    model.querySelector<HTMLElement>(".grip")!.dispatchEvent(new MouseEvent("dblclick", { bubbles: true }));
    for (let i = 0; i < 4; i++) await tick();
    expect(patchProject).toHaveBeenCalledWith({ ui: { side_width: null } });
  });

  // the first GUI kept its shut Console as 26 px, which drew the tab row over
  // the status bar (Yue, 2026-12-19, WP-2387)
  it("open at the default height where the project keeps less than the floor", async () => {
    project = { ...PROJECT, doc: { ...PROJECT.doc, ui: { console_height: 26 } } };
    await boot();
    byLabel("Show the console")!.click();
    flushSync();
    expect(document.querySelector<HTMLElement>("section.bottom")!.style.flex).toBe("0 0 200px");
  });

  it("maximise the bottom panel, which keeps the choice while hidden and keeps the action bar", async () => {
    await boot();
    patchProject.mockClear();
    byLabel("Show the console")!.click();
    flushSync();
    const app = () => document.querySelector(".app")!;
    byLabel("Maximise the panel")!.click();
    flushSync();
    expect(app().classList.contains("filled")).toBe(true);
    expect(document.querySelector(".app .actions button.refine")).not.toBeNull();
    key("j");
    expect(app().classList.contains("filled")).toBe(false);
    key("j");
    expect(app().classList.contains("filled")).toBe(true);
    byLabel("Restore the panel")!.click();
    flushSync();
    expect(app().classList.contains("filled")).toBe(false);
    // a double click on the row's empty part, never on a tab
    const strip = document.querySelector<HTMLElement>("section.bottom .tabs")!;
    strip.querySelector(".tab")!.dispatchEvent(new MouseEvent("dblclick", { bubbles: true }));
    flushSync();
    expect(app().classList.contains("filled")).toBe(false);
    strip.dispatchEvent(new MouseEvent("dblclick", { bubbles: true }));
    flushSync();
    expect(app().classList.contains("filled")).toBe(true);
    // a size asked for in this window, never written to the project
    expect(patchProject).not.toHaveBeenCalled();
  });

  it("come back from under a maximised panel when one is asked for", async () => {
    await boot();
    const app = () => document.querySelector(".app")!;
    byLabel("Show the console")!.click();
    flushSync();
    for (const [letter, label] of [["b", "Show the graphs"], ["∫", "Show the model"]]) {
      byLabel("Maximise the panel")!.click();
      flushSync();
      expect(byLabel(label)!.disabled).toBe(false);
      key(letter, letter === "b" ? {} : { altKey: true, code: "KeyB" });
      expect(app().classList.contains("filled")).toBe(false);
      expect(byLabel("Hide the graphs")).not.toBeNull();
      expect(byLabel("Hide the model")).not.toBeNull();
    }
  });

  // the covered graph stays mounted, so its menus' rows must leave the palette
  // by themselves: saved from there, its picture had no width
  it("keep a covered graph's rows out of the palette", async () => {
    await boot();
    const graphRows = () => {
      key("k");
      const found = [...document.querySelectorAll(".panel li .label")]
        .filter((e) => e.textContent!.startsWith("Pattern graph: ")).length;
      key("k");
      return found;
    };
    expect(graphRows()).toBeGreaterThan(0);
    byLabel("Show the console")!.click();
    flushSync();
    byLabel("Maximise the panel")!.click();
    flushSync();
    expect(graphRows()).toBe(0);
    byLabel("Restore the panel")!.click();
    flushSync();
    expect(graphRows()).toBeGreaterThan(0);
  });

  it("keep a dragged width with the project once the drag ends, not per pixel (row 251)", async () => {
    await boot();
    patchProject.mockClear();
    const grip = document.querySelector<HTMLElement>('section[aria-label="Model"] .grip')!;
    grip.dispatchEvent(new MouseEvent("pointerdown", { bubbles: true, clientX: 500 }));
    window.dispatchEvent(new MouseEvent("pointermove", { clientX: 480 }));
    window.dispatchEvent(new MouseEvent("pointermove", { clientX: 460 }));
    expect(patchProject).not.toHaveBeenCalled();
    window.dispatchEvent(new MouseEvent("pointerup", {}));
    for (let i = 0; i < 4; i++) await tick();
    expect(patchProject).toHaveBeenCalledTimes(1);
    expect(Object.keys(patchProject.mock.calls[0][0].ui)).toEqual(["side_width"]);
  });

  it("show History in the right panel, in three views, and keep the choice (WP-2417)", async () => {
    await boot();
    const tab = [...document.querySelectorAll<HTMLButtonElement>('[role=tablist][aria-label="Model"] [role="tab"]')]
      .find((t) => t.textContent!.trim() === "History")!;
    tab.click();
    for (let i = 0; i < 16; i++) await tick();
    flushSync();
    const view = document.querySelector('[aria-label="History view"]')!;
    expect([...view.querySelectorAll("button")].map((b) => [b.textContent, b.getAttribute("aria-pressed")]))
      .toEqual([["Timeline", "true"], ["Graph", "false"], ["Table", "false"]]);
    (view.querySelectorAll("button")[2] as HTMLButtonElement).click();
    flushSync();
    expect(document.querySelectorAll("table.hist tbody tr").length).toBe(2);
    expect(patchSettings).toHaveBeenLastCalledWith({ history_view: "table" });
  });
});

describe("the Report tab (WP-2247)", () => {
  const FIT = { statistics: { rwp: 0.1, gof: 1.5, chi2: 90 }, diagnostics: [
    { level: "warning", code: "BOUND_HIT", message: "on its bound" },
    { level: "error", code: "DIVERGED", message: "diverged" },
    { level: "note", code: "SOMETHING", message: "a note" },
  ] };
  const panel = () => document.querySelector('section[aria-label="Console and report"]');
  const current = () => panel()?.querySelector('[role="tab"][aria-selected="true"]')?.textContent;

  it("opens from the status bar's count of findings, which closes it again", async () => {
    fit = FIT;
    report.mockClear();
    await boot();
    const count = document.querySelector<HTMLButtonElement>(".statusbar button.findings")!;
    expect(count.getAttribute("aria-label")).toBe("1 error, 1 warning");
    expect([...count.querySelectorAll("b")].map((b) => b.textContent)).toEqual(["1", "1"]);
    expect(panel()).toBeNull();
    count.click();
    for (let i = 0; i < 16; i++) await tick();
    flushSync();
    expect(current()).toBe("Report");
    expect(report).toHaveBeenCalledTimes(1);
    expect(panel()!.textContent).toContain("One region holds most of the misfit.");
    expect(count.getAttribute("aria-pressed")).toBe("true");
    count.click();
    flushSync();
    expect(panel()).toBeNull();
  });

  it("counts what reading the project repaired, before a fit and beside one (WP-1522)", async () => {
    project = { ...PROJECT,
      data_diagnostics: [{ level: "warning", code: "PATTERN_SCAN_REVERSED", message: "put in order", where: [] }],
      history_diagnostics: [{ level: "warning", code: "DECLARED_RANGE_RESTORED", message: "restored",
                              where: ["phases.0.scale"] },
                            { level: "info", code: "PATTERN_SIGMA_CONSTANT", message: "one esd", where: [] }] };
    try {
      await boot();
      const count = () => document.querySelector<HTMLButtonElement>(".statusbar button.findings");
      expect(count()!.getAttribute("aria-label")).toBe("2 warnings");
      count()!.click();
      for (let i = 0; i < 16; i++) await tick();
      flushSync();
      expect([...panel()!.querySelectorAll(".readdiag")].map((r) => r.textContent!.includes("PATTERN_SCAN_REVERSED")))
        .toEqual([true, false, false]);
      if (app) unmount(app);
      app = null;
      document.body.innerHTML = "";
      fit = FIT;
      await boot();
      expect(count()!.getAttribute("aria-label")).toBe("1 error, 3 warnings");
    } finally {
      project = PROJECT;
    }
  });

  it("leaves the status bar empty before a fit when the read repaired nothing", async () => {
    await boot();
    expect(document.querySelector(".statusbar button.findings")).toBeNull();
  });

  it("is read only while it shows, and the Console tab leaves it unread", async () => {
    fit = FIT;
    report.mockClear();
    await boot();
    byLabel("Show the console")!.click();
    for (let i = 0; i < 16; i++) await tick();
    expect(current()).toBe("Console");
    expect(report).not.toHaveBeenCalled();
  });

  it("keeps the applied toast and its Undo when the panel closes and opens again", async () => {
    fit = FIT;
    report.mockImplementationOnce(async () => ({ report: {
      summary: "The peaks lean one way.", rwp: 0.1, gof: 1.5, attribution: [], regions: [], residual_peaks: [],
      suggested_actions: [{ kind: "refine_zero_shift", rationale: "lean",
        parameter_paths: ["instrument.zero"], alternatives: [], expected_delta_chi2: 16.19,
        two_theta_range: null }] },
      apply: [{ can_apply: true, how: "stage", api_call: 'ref.run_stage(Stage("zero"))', refusal: null }] }));
    await boot();
    const count = () => document.querySelector<HTMLButtonElement>(".statusbar button.findings")!;
    count().click();
    for (let i = 0; i < 16; i++) await tick();
    flushSync();
    [...panel()!.querySelectorAll<HTMLButtonElement>(".action button")]
      .find((b) => b.textContent === "Apply")!.click();
    for (let i = 0; i < 16; i++) await tick();
    flushSync();
    expect(applyAction).toHaveBeenCalledWith("refine_zero_shift", ["instrument.zero"]);
    expect(panel()!.querySelector(".toast")).not.toBeNull();
    count().click();
    flushSync();
    expect(panel()).toBeNull();
    count().click();
    for (let i = 0; i < 16; i++) await tick();
    flushSync();
    expect(panel()!.querySelector(".toast")?.textContent).toContain("refine_zero_shift");
  });

  it("is a palette command", async () => {
    fit = FIT;
    await boot();
    key("k");
    const labels = [...document.querySelectorAll(".panel li .label")].map((e) => e.textContent);
    expect(labels).toContain("Show the report");
  });
});

describe("the workflow menu", () => {
  it("lists the five, checks the current, and shows an unbuilt one's steps across the model panel", async () => {
    await boot();
    document.querySelector<HTMLButtonElement>("button.mbtn.wf")!.click();
    flushSync();
    const items = [...document.querySelectorAll<HTMLButtonElement>('[role="menuitemradio"]')];
    expect(items.map((b) => b.textContent!.trim())).toEqual([
      "Refinement", "Peaks and indexing", "Series",
      "Structure solution (not built yet)", "Rigid bodies (not built yet)"]);
    expect(items[0].getAttribute("aria-checked")).toBe("true");
    items[3].click();
    flushSync();
    expect(document.querySelector('[role="menu"]')).toBeNull();
    expect(document.querySelector("button.mbtn.wf")!.textContent).toContain("Structure solution");
    // the prototype's strip: each step's number in a ring, then its name
    const steps = [...document.querySelectorAll<HTMLButtonElement>("nav.steps button.step")];
    expect(steps.map((b) => b.querySelector("b")!.textContent)).toEqual(["1", "2", "3", "4"]);
    expect(steps.map((b) => b.querySelector(".sname")!.textContent)).toEqual(
      ["Cell and space group", "Composition", "Solve", "Complete"]);
    expect(document.querySelectorAll("nav.steps .ar").length).toBe(3);
    steps[2].click();
    flushSync();
    expect(document.querySelector(".box")!.textContent).toContain("charge flipping");
  });
});

describe("the status bar", () => {
  it("says the run's state and offers Stop only while a run is in flight; ⌘. stops it", async () => {
    await boot();
    const stop = () => [...document.querySelectorAll<HTMLButtonElement>("footer button")]
      .find((b) => b.textContent === "Stop")!;
    expect(stop().disabled).toBe(true);
    expect(document.querySelector('footer [role="status"]')!.textContent).toBe("");
    unmount(app!);
    run = { state: "running", run: { stage: "cell", stage_index: 2, n_stages: 5 } };
    await boot();
    expect(document.querySelector('footer [role="status"]')!.textContent).toBe("cell (2/5)");
    expect(stop().disabled).toBe(false);
    key(".");
    await tick();
    expect(cancel).toHaveBeenCalledTimes(1);
  });
});

describe("the palette and the keys", () => {
  it("gives the palette the keyboard from whatever had it, and gives it back", async () => {
    await boot();
    const button = document.querySelector<HTMLElement>("header.topbar button:not([disabled])")!;
    button.focus();
    key("k");
    await tick();
    const box = document.querySelector<HTMLElement>(".panel input")!;
    expect(document.activeElement).toBe(box);
    box.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await tick();
    expect(document.querySelector(".panel input")).toBeNull();
    expect(document.activeElement).toBe(button);
  });

  it("opens the palette on ⌘K, every frame command in it with its key", async () => {
    await boot();
    key("k");
    const labels = [...document.querySelectorAll(".panel li .label")].map((e) => e.textContent);
    expect(labels).toEqual(expect.arrayContaining([
      "Hide the graphs", "Hide the model", "Show the console", "Stop the run",
      "New project…", "Settings…", "Theme: Match system", "Keyboard shortcuts",
      "Workflow: Series",
      // every command (WP-2214 row 242): the first GUI's that had no home yet,
      // each tab, the File menu's rows and the shown graph's menus
      "Refine ticked", "Run plan: this project's plan", "Run indexing", "Show the History tab", "Show the Text tab",
      "Show the Parameters tab", "Show the Pattern graph", "Edit the instrument…",
      "File: Open…", "File: Save a copy…", "File: Close project",
      "Pattern graph: Show only the data", "Pattern graph: Copy image"]));
    // New project… is the frame's own, so the File menu's copy is not listed twice
    expect(labels.filter((l) => l === "New project…" || l === "File: New project…")).toEqual(["New project…"]);
    const console_ = [...document.querySelectorAll(".panel li")]
      .find((li) => li.querySelector(".label")!.textContent === "Show the console")!;
    expect(console_.querySelector("kbd")!.textContent).toMatch(/J$/);
    console_.querySelector("button")!.click();
    flushSync();
    expect(document.querySelector('section[aria-label="Console and report"]')).not.toBeNull();
  });

  it("lists the keys on ?, and not while typing", async () => {
    await boot();
    const input = document.createElement("input");
    document.body.appendChild(input);
    input.dispatchEvent(new KeyboardEvent("keydown", { key: "?", bubbles: true }));
    flushSync();
    expect(document.querySelector('[aria-labelledby="keys-title"]')).toBeNull();
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "?", bubbles: true }));
    flushSync();
    const rows = [...document.querySelectorAll('[aria-labelledby="keys-title"] tr')];
    expect(rows.length).toBeGreaterThanOrEqual(7);
    expect(rows.map((r) => r.textContent)).toContain("Keyboard shortcuts?");
  });

  it("opens no second layer over one already up, so one Esc backs out of one", async () => {
    await boot();
    key(",");
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "?", bubbles: true }));
    key("k");
    flushSync();
    expect(document.querySelectorAll('[role="dialog"]').length).toBe(1);
    expect(document.querySelector('[aria-labelledby="keys-title"]')).toBeNull();
    expect(document.querySelector(".panel li")).toBeNull();
    key(",");
    expect(document.querySelector('[role="dialog"]')).toBeNull();
  });
});

describe("Settings", () => {
  it("opens on ⌘, with the theme as three choices and the version as its About line", async () => {
    await boot();
    key(",");
    const dlg = document.querySelector('[role="dialog"]')!;
    const theme = dlg.querySelector('[role="radiogroup"][aria-label="Theme"]')!;
    expect([...theme.querySelectorAll('[role="radio"]')].map((b) => b.textContent))
      .toEqual(["Match system", "Light", "Dark"]);
    expect(dlg.textContent).toContain("rietx 9.9.9");
    theme.querySelectorAll<HTMLButtonElement>('[role="radio"]')[2].click();
    flushSync();
    expect(patchSettings).toHaveBeenCalledWith({ theme: "dark" });
    expect(document.documentElement.dataset.theme).toBe("dark");
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    flushSync();
    expect(document.querySelector('[role="dialog"]')).toBeNull();
  });
});

// Built on Yue's note of 2026-12-17 ("look into the density and the number
// format"): the dialog the maintainer ruled on 2026-11-07, as the prototype
// draws it, each choice the person's and defaulting to today's look
describe("Settings' Density and Numbers", () => {
  function group(label: string) {
    return document.querySelector(`[role="dialog"] [role="radiogroup"][aria-label="${label}"]`)!;
  }
  function pressed(label: string) {
    return group(label).querySelector('[aria-checked="true"]')!.textContent;
  }

  afterEach(() => {
    numberFormat.value = "sci";
    delete document.documentElement.dataset.density;
  });

  it("offer the prototype's stops, today's look checked when nothing is stored", async () => {
    await boot();
    key(",");
    expect([...group("Density").querySelectorAll('[role="radio"]')].map((b) => b.textContent))
      .toEqual(["Reading", "Default", "Compact"]);
    expect([...group("Numbers").querySelectorAll('[role="radio"]')].map((b) => b.textContent))
      .toEqual(["Scientific when small or large", "Plain"]);
    expect(pressed("Density")).toBe("Default");
    expect(pressed("Numbers")).toBe("Scientific when small or large");
    expect(document.documentElement.dataset.density).toBe("default");
    expect(numberFormat.value).toBe("sci");
  });

  it("apply a choice at once and keep it with the person's settings, as the theme is", async () => {
    await boot();
    key(",");
    group("Density").querySelectorAll<HTMLButtonElement>('[role="radio"]')[2].click();
    flushSync();
    expect(document.documentElement.dataset.density).toBe("compact");
    expect(patchSettings).toHaveBeenCalledWith({ density: "compact" });
    group("Numbers").querySelectorAll<HTMLButtonElement>('[role="radio"]')[1].click();
    flushSync();
    expect(numberFormat.value).toBe("plain");
    expect(patchSettings).toHaveBeenCalledWith({ numbers: "plain" });
    expect(pressed("Numbers")).toBe("Plain");
  });

  it("start from what the person chose last time", async () => {
    settingsUi = { density: "reading", numbers: "plain" };
    await boot();
    expect(document.documentElement.dataset.density).toBe("reading");
    expect(numberFormat.value).toBe("plain");
    settingsUi = { density: "huge", numbers: 3 };
    unmount(app!);
    await boot();
    expect(document.documentElement.dataset.density).toBe("default");
    expect(numberFormat.value).toBe("sci");
  });
});

describe("the File menu's exports", () => {
  async function exportItem(label: string) {
    await boot();
    document.querySelector<HTMLButtonElement>(".fm-name")!.click();
    flushSync();
    const exp = [...document.querySelectorAll<HTMLButtonElement>('[role="menuitem"]')]
      .find((b) => b.textContent?.trim().startsWith("Export"))!;
    exp.click();
    flushSync();
    return [...document.querySelectorAll<HTMLButtonElement>('.fm-sub [role="menuitem"]')]
      .find((b) => b.textContent?.trim() === label)!;
  }

  it("offers a fit's exports once the frame holds a fit (WP-2243)", async () => {
    fit = { statistics: { rwp: 0.1 } };
    const cif = await exportItem("Refined structure (CIF)…");
    expect(cif.disabled).toBe(false);
  });

  it("says a fit is needed at a step no fit gave (WP-2406)", async () => {
    fit = { statistics: { rwp: 0.1 }, fitted: false, unwritable: { cif: "Step n0002 was never fitted" } };
    const cif = await exportItem("Refined structure (CIF)…");
    expect(cif.title).toBe("Run a fit first");
  });

  it("gives the server's reason where a step cannot vouch for the file (WP-1990)", async () => {
    fit = { statistics: { rwp: 0.1 }, fitted: true, unwritable: { cif: "Step n0005 was fitted over other points" } };
    const cif = await exportItem("Refined structure (CIF)…");
    expect(cif.title).toBe("Step n0005 was fitted over other points");
  });

  it("offers the HTML report of a fit drawn again from its step (WP-1990)", async () => {
    fit = { statistics: { rwp: 0.1 }, fitted: true, unwritable: {} };
    expect((await exportItem("Fit report (HTML)…")).disabled).toBe(false);
  });

  it("says a fit is needed when there is none", async () => {
    const cif = await exportItem("Refined structure (CIF)…");
    expect(cif.disabled).toBe(true);
    expect(cif.title).toBe("Run a fit first");
  });
});
