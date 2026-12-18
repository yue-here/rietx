// @vitest-environment jsdom
// The Plan tab at /next (WP-2231): the plan reads as a recipe, one block per
// stage with its Free and Fix rows of named chips, then the closing stage and
// what no stage frees. An edit is one pending edit in the bar, and Apply stores
// it. A real drag and the no-layout-shift rule are a real browser's question
// (`tests/test_gui_layout_browser.py`).
import { flushSync, mount, tick, unmount } from "svelte";
import { afterEach, describe, expect, it, vi } from "vitest";

const STAGES = [
  { name: "scale_bkg", turn_on: ["phases.*.scale", "instrument.background.*"], turn_off: [], max_iter: 100 },
  { name: "cell", turn_on: ["phases.*.cell.*"], turn_off: ["instrument.zero_shift"], max_iter: 100 },
];
const step = (frees: string[], n: number, rwp: number | null, fixes: string[] = []) =>
  ({ frees, fixes, already: [], held: [], n_matched: frees.length, n_free: n, rwp });
const RESOLVE = {
  stages: [step(["phases.0.scale", "instrument.background.c0"], 2, 0.2104),
           step(["phases.0.cell.a"], 3, 0.0928, [])],
  closing: { name: "closing", window_area_tol: 0.001, fixes: [], rwp: 0.0911 },
  set_aside: [], never_freed: ["instrument.profile.u", "instrument.profile.v", "instrument.zero_shift"],
};
/** what the resolve route answers; a case swaps it, and `afterEach` puts it back */
let resolveAnswer: any = RESOLVE;
const ROWS = [
  { path: "phases.0.scale", help_key: "phases.*.scale", refinable: true },
  { path: "phases.0.cell.a", help_key: "phases.*.cell.a", refinable: true },
  { path: "phases.0.cell.c", help_key: "phases.*.cell.c", refinable: true },
  { path: "instrument.profile.u", help_key: "instrument.profile.u", refinable: true },
  { path: "instrument.profile.v", help_key: "instrument.profile.v", refinable: true },
  { path: "instrument.zero_shift", help_key: "instrument.zero_shift", refinable: true },
];
const putPlan = vi.fn(async (body: any) => ({ plan: { ...body.plan }, preset: null }));
/** the plans saved in rietx's settings (WP-2378 row 104); a case sets them */
let savedAnswer: any = { plans: [], refused: null };
const savePlan = vi.fn(async (name: string, plan: any) => {
  if (name === "Taken") throw new Error("a plan named 'Taken' is saved already. Choose another name");
  return { plans: [{ name, saved_utc: "", plan }], refused: null };
});
/** the built-in plans the route lists; a case sets them */
const PRESETS = [{ name: "mccusker_default", title: "McCusker default", description: "", modes: ["rietveld"] }];
let presetsAnswer: any = { plans: PRESETS };
const deleteSavedPlan = vi.fn(async (_name: string) => ({ plans: [], refused: null }));

vi.mock("../api", () => ({
  ApiError: class extends Error { code = ""; empty = false; busy = false; },
  api: {
    plan: async () => ({ plan: { stages: STAGES, correlation_guard: 0.98 }, preset: "mccusker_default" }),
    plans: async () => presetsAnswer,
    planResolve: async () => resolveAnswer,
    params: async () => ({ parameters: ROWS, n_free: 0 }),
    putPlan: (body: any) => putPlan(body),
    savedPlans: async () => savedAnswer,
    savePlan: (name: string, plan: any) => savePlan(name, plan),
    deleteSavedPlan: (name: string) => deleteSavedPlan(name),
  },
}));

import Plan from "./Plan.svelte";

let app: any = null;

async function settle() {
  for (let i = 0; i < 24; i++) await tick();
  flushSync();
}

const text = (el: Element | null) => (el?.textContent ?? "").replace(/\s+/g, " ").trim();

afterEach(() => {
  if (app) unmount(app);
  app = null;
  document.body.innerHTML = "";
  putPlan.mockClear();
  savePlan.mockClear();
  deleteSavedPlan.mockClear();
  resolveAnswer = RESOLVE;
  savedAnswer = { plans: [], refused: null };
  presetsAnswer = { plans: PRESETS };
});

async function planMenu(): Promise<HTMLElement[]> {
  (document.querySelector(".mbtn.name") as HTMLButtonElement).click();
  await settle();
  return [...document.querySelectorAll<HTMLElement>('[role="menu"] button')];
}

const row = (rows: HTMLElement[], words: string) => rows.find((b) => text(b) === words)!;
const headings = () => [...document.querySelectorAll('[role="menu"] .heading')].map(text);

describe("plans saved under a name (WP-2378 row 104)", () => {
  it("lists a saved plan above the presets and loads it as a preset pick does", async () => {
    const other = { stages: [STAGES[1]], correlation_guard: 0.9 };
    savedAnswer = { plans: [{ name: "Cell only", saved_utc: "", plan: other }], refused: null };
    putPlan.mockImplementationOnce(async () => ({ plan: other, preset: null }));
    const edit = vi.fn();
    app = mount(Plan, { target: document.body, props: { onedit: edit } });
    await settle();
    const rows = await planMenu();
    const labels = rows.map(text);
    expect(labels.indexOf("Cell only")).toBeLessThan(labels.indexOf("McCusker default"));
    // the prototype's two groups, each under its heading
    expect(headings()).toEqual(["Saved plans", "Built-in plans"]);
    expect(row(rows, "Cell only").getAttribute("aria-checked")).toBe("false");
    row(rows, "Cell only").click();
    await settle();
    expect(putPlan).toHaveBeenCalledWith({ saved: "Cell only" });
    // the project now holds a copy of it, so the plan's name is the saved one's
    expect(text(document.querySelector(".mbtn.name"))).toBe("Cell only");
    expect(edit).toHaveBeenCalledTimes(1);
    expect(app.canUndo()).toBe(true);
    const again = await planMenu();
    expect(row(again, "Cell only").getAttribute("aria-checked")).toBe("true");
    expect((row(again, "Delete this plan") as HTMLButtonElement).disabled).toBe(false);
    row(again, "Delete this plan").click();
    await settle();
    expect(deleteSavedPlan).toHaveBeenCalledWith("Cell only");
    // the project keeps its copy, under no saved name now
    expect(text(document.querySelector(".mbtn.name"))).toBe("This project's plan");
  });

  it("saves the plan on screen under a typed name, and a taken name stays in the form", async () => {
    app = mount(Plan, { target: document.body, props: {} });
    await settle();
    const rows = await planMenu();
    // no plan is saved, so no "Saved plans" heading
    expect(headings()).toEqual(["Built-in plans"]);
    // a preset is not a saved plan, so there is nothing to delete
    expect((row(rows, "Delete this plan") as HTMLButtonElement).disabled).toBe(true);
    row(rows, "Save as new plan…").click();
    await settle();
    const box = document.querySelector<HTMLInputElement>('form[aria-label="Save as new plan"] input')!;
    box.value = "Taken";
    box.dispatchEvent(new Event("input", { bubbles: true }));
    (box.form as HTMLFormElement).requestSubmit();
    await settle();
    expect(text(box.form)).toContain("saved already");
    box.value = "Mine";
    box.dispatchEvent(new Event("input", { bubbles: true }));
    (box.form as HTMLFormElement).requestSubmit();
    await settle();
    expect(document.querySelector('form[aria-label="Save as new plan"]')).toBeNull();
    expect(savePlan.mock.calls[1][0]).toBe("Mine");
    expect(savePlan.mock.calls[1][1].stages.map((st: any) => st.name)).toEqual(["scale_bkg", "cell"]);
    // saving writes nothing into the project
    expect(putPlan).not.toHaveBeenCalled();
    expect(row(await planMenu(), "Mine")).toBeTruthy();
  });

  it("offers no save while the saved plans cannot be read", async () => {
    savedAnswer = { plans: [], refused: "the saved plans are in format 2" };
    app = mount(Plan, { target: document.body, props: {} });
    await settle();
    const save = row(await planMenu(), "Save as new plan…") as HTMLButtonElement;
    expect(save.disabled).toBe(true);
    expect(save.title).toContain("format 2");
  });
});

describe("the Plan tab", () => {
  it("reads top to bottom: each stage's frees and fixes, the closing stage, then what no stage frees", async () => {
    const pending = vi.fn();
    app = mount(Plan, { target: document.body, props: { onpending: pending } });
    await settle();
    const blocks = [...document.querySelectorAll(".stg")];
    expect(blocks).toHaveLength(4);
    expect(text(document.querySelector(".mbtn.name"))).toBe("McCusker default");
    // stage 1: its number, its name, its Rwp, and a chip per glob
    expect(blocks[0].querySelector(".badge")!.textContent).toBe("1");
    expect((blocks[0].querySelector("input.sn") as HTMLInputElement).value).toBe("scale_bkg");
    expect(text(blocks[0].querySelector(".facts"))).toBe("2 free Rwp 21.04 %");
    expect([...blocks[0].querySelectorAll(".pt")].map((c) => c.getAttribute("title")))
      .toEqual(["phases.*.scale", "instrument.background.*"]);
    expect(text(blocks[0].querySelectorAll(".pt")[1])).toBe("Background");
    // stage 2 fixes the zero shift, after it frees the cell; the fix reaches
    // nothing free there, so the chip says so
    const fixRow = blocks[1].querySelectorAll(".stg2")[1];
    expect(text(fixRow.querySelector(".verb"))).toBe("Fix");
    expect(fixRow.querySelector(".pt")!.classList.contains("idle")).toBe(true);
    expect(text(blocks[2])).toContain("Everything above");
    expect(text(blocks[3])).toContain("Never freed");
    expect(text(blocks[3])).toContain("instrument.zero_shift");
    // read-only chips in the stage rows' style, one per family, each listing
    // its paths in the tooltip (the maintainer's look, 2026-11-21)
    const never = [...blocks[3].querySelectorAll(".pt.still")];
    expect(never.length).toBeGreaterThan(0);
    expect(blocks[3].querySelector("button")).toBeNull();
    expect(never.flatMap((c) => c.getAttribute("title")!.split("\n")).sort())
      .toEqual(["instrument.profile.u", "instrument.profile.v", "instrument.zero_shift"]);
    expect(pending).toHaveBeenLastCalledWith(false);
  });

  it("makes an edit one pending edit, which the bar's Apply stores", async () => {
    const pending = vi.fn();
    app = mount(Plan, { target: document.body, props: { onpending: pending } });
    await settle();
    (document.querySelectorAll(".pt .x")[0] as HTMLButtonElement).click();
    await settle();
    expect(pending).toHaveBeenLastCalledWith(true);
    // an edited stage, and every stage below it, has no facts
    const blocks = [...document.querySelectorAll(".stg")];
    expect(text(blocks[0].querySelector(".facts"))).toBe("not applied");
    expect(text(blocks[3])).toContain("not applied");
    expect(await app.save()).toBe(true);
    expect(putPlan).toHaveBeenCalledTimes(1);
    expect(putPlan.mock.calls[0][0].plan.stages[0].turn_on).toEqual(["instrument.background.*"]);
  });

  it("adds from the grouped picker and undoes it", async () => {
    app = mount(Plan, { target: document.body, props: {} });
    await settle();
    (document.querySelector('[data-add="1"]') as HTMLButtonElement).click();
    await settle();
    const dialog = document.querySelector('[role="dialog"]')!;
    expect(text(dialog)).toContain("Groups");
    const cell = [...dialog.querySelectorAll("button.op")].find((b) => text(b).startsWith("Cell"))!;
    expect((cell as HTMLButtonElement).disabled).toBe(true);
    expect(text(cell)).toContain("in this stage");
    const shift = [...dialog.querySelectorAll("button.op")].find((b) => b.getAttribute("title") === "instrument.zero_shift")!;
    (shift as HTMLButtonElement).click();
    await settle();
    const chips = [...document.querySelectorAll('.stg[data-stage="1"] .stg2')[0].querySelectorAll(".pt")];
    expect(chips.map((c) => c.getAttribute("title"))).toEqual(["phases.*.cell.*", "instrument.zero_shift"]);
    app.undo();
    await settle();
    expect(document.querySelectorAll('.stg[data-stage="1"] .stg2')[0].querySelectorAll(".pt")).toHaveLength(1);
  });

  it("gives the Fix row its own + Add, which opens the picker on Fix (row 110)", async () => {
    app = mount(Plan, { target: document.body, props: {} });
    await settle();
    // stage 2 fixes the zero shift, so it has a Fix row; stage 1 has none
    const rows = (i: number) => [...document.querySelectorAll(`.stg[data-stage="${i}"] .stg2`)];
    expect(rows(0).map((r) => text(r.querySelector(".verb")))).toEqual(["Free"]);
    const fix = rows(1).find((r) => text(r.querySelector(".verb")) === "Fix")!;
    const add = fix.querySelector("button[data-add-fix]") as HTMLButtonElement;
    expect(text(add)).toBe("+ Add");
    add.click();
    await settle();
    const dialog = document.querySelector('[role="dialog"]')!;
    expect(dialog.getAttribute("aria-label")).toBe("Add to stage 2");
    expect(dialog.querySelector('[role="radio"][aria-checked="true"]')!.textContent).toBe("Fix");
    expect(add.getAttribute("aria-expanded")).toBe("true");
    // the Free row's + Add opens the same stage's picker on Free instead
    (document.querySelector('[data-add="1"]') as HTMLButtonElement).click();
    await settle();
    expect(document.querySelector('[role="dialog"] [role="radio"][aria-checked="true"]')!.textContent).toBe("Free");
    // and pressing it again shuts it
    (document.querySelector('[data-add="1"]') as HTMLButtonElement).click();
    await settle();
    expect(document.querySelector('[role="dialog"]')).toBeNull();
  });

  it("takes a typed stage setting, which a number box holds as a number", async () => {
    app = mount(Plan, { target: document.body, props: {} });
    await settle();
    document.querySelector('.stg[data-stage="1"]')!
      .dispatchEvent(new MouseEvent("contextmenu", { bubbles: true, clientX: 10, clientY: 10 }));
    await settle();
    const item = [...document.querySelectorAll('[role="menuitem"]')]
      .find((b) => text(b) === "Stage settings…") as HTMLButtonElement;
    item.click();
    await settle();
    // the fixture's stages carry max_iter alone; the server's carry every field
    const boxes = [...document.querySelectorAll<HTMLInputElement>("form.settings input")];
    for (const box of boxes) {
      const typed = box.id === "stage-max_iter" ? "7" : !box.value && !box.placeholder ? "1" : null;
      if (typed === null) continue;
      box.value = typed;
      box.dispatchEvent(new Event("input", { bubbles: true }));
    }
    await settle();
    (document.querySelector("form.settings") as HTMLFormElement).requestSubmit();
    await settle();
    expect(document.querySelector("form.settings")).toBeNull();
    expect(await app.save()).toBe(true);
    expect(putPlan.mock.calls[0][0].plan.stages[1].max_iter).toBe(7);
  });

  it("after a one-stage re-fit, one row stands in for the stages (WP-2227)", async () => {
    // the maintainer's ruling 2 of 2026-11-22: drawn like the closing stage,
    // after the stages, which keep their counts and leave Rwp blank
    resolveAnswer = { ...RESOLVE, stages: [step(["phases.0.scale"], 2, null), step(["phases.0.cell.a"], 3, null)],
                      closing: null, one_stage: { n_free: 3, rwp: 0.0925 } };
    app = mount(Plan, { target: document.body, props: {} });
    await settle();
    const blocks = [...document.querySelectorAll(".stg")];
    expect(blocks).toHaveLength(4);                    // two stages, one stage, never freed
    expect(text(blocks[0].querySelector(".facts"))).toBe("2 free");
    expect(text(blocks[1].querySelector(".facts"))).toBe("3 free");
    const one = document.querySelector("[data-one-stage]")!;
    expect(one).toBe(blocks[2]);
    expect(one.classList.contains("out")).toBe(true);  // drawn as the closing stage is
    expect(text(one.querySelector(".stg1"))).toBe("1 One stage 3 free Rwp 9.25 %");
    expect(text(one.querySelector(".stg2 .verb"))).toBe("Free");
    expect(text(one.querySelector(".stg2 .muted"))).toBe("Everything above, at once");
    // a run in stages draws no such row
    unmount(app);
    resolveAnswer = RESOLVE;
    app = mount(Plan, { target: document.body, props: {} });
    await settle();
    expect(document.querySelector("[data-one-stage]")).toBeNull();
  });

  it("keeps the selected stage when a stage above it is deleted", async () => {
    const run = vi.fn();
    app = mount(Plan, { target: document.body, props: { onrun: run } });
    await settle();
    (document.querySelector('.stg[data-stage="1"] input.sn') as HTMLInputElement)
      .dispatchEvent(new FocusEvent("focus"));
    await settle();
    (document.querySelector('[aria-label="Delete stage 1"]') as HTMLButtonElement).click();
    await settle();
    expect(app.selectedName()).toBe("cell");
  });

  it("forgets the undo stack when another project opens", async () => {
    app = mount(Plan, { target: document.body, props: {} });
    await settle();
    (document.querySelectorAll(".pt .x")[0] as HTMLButtonElement).click();
    await settle();
    expect(app.canUndo()).toBe(true);
    app.leave();
    await settle();
    expect(app.canUndo()).toBe(false);
    expect(app.draft()).toBeNull();
  });
});

describe("a built-in plan the project cannot use (WP-2378, plan menu)", () => {
  const WHY = "For a magnetic structure. No atom in this project carries a moment.";

  it("is greyed and reachable, and a click refuses it with the reason", async () => {
    app = mount(Plan, { target: document.body, props: {} });
    await settle();
    // staged since the tab loaded: the menu asks the route again as it opens
    presetsAnswer = { plans: [...PRESETS, { name: "magnetic_width", title: "Magnetic broadening",
                                            description: "", modes: ["rietveld"], unavailable: WHY }] };
    const rows = await planMenu();
    const grey = row(rows, "Magnetic broadening") as HTMLButtonElement;
    expect(grey.getAttribute("aria-disabled")).toBe("true");
    expect(grey.disabled).toBe(false);
    expect(grey.title).toBe(WHY);
    grey.click();
    await settle();
    expect(putPlan).not.toHaveBeenCalled();
    expect(text(document.querySelector(".plan .bad"))).toBe(WHY);
  });
});
