// @vitest-environment jsdom
// The value popover's boxes: the limits, a restraint's target and σ, and a
// user variable's limits. Enter and a click elsewhere keep what is typed in
// one, and Escape drops it. Enter used to close the popover before the box's
// `change`, so the typed text was lost and nothing said so. The same presses
// by hand are `tests/test_gui_typed_boxes_browser.py`.
import { flushSync, mount, tick, unmount } from "svelte";
import { afterEach, describe, expect, it, vi } from "vitest";

const row = (path: string, value: number, extra: Record<string, unknown> = {}) => ({
  path, value, esd: null, lo: -Infinity, hi: Infinity, vary: false, refinable: true, locked: false,
  tie: null, held: false, held_because: "", help_key: null, mode_fixed: false,
  needs_held_cell: false, ...extra,
});
const BISO = "phases.0.atoms.La.biso";
const ROWS = [row("phases.0.scale", 1.2), row(BISO, 0.31), row("vars.Bm", 0.4, { lo: 0, hi: 1 })];
const STRUCTURE = { phases: [{ name: "LaB6", space_group: "P m -3 m",
                               atoms: [{ label: "La", species: "La" }] }] };

vi.mock("../api", async (original) => ({
  ...await original<typeof import("../api")>(),
  api: {
    params: async () => ({ parameters: ROWS, n_free: 0, functions: [] }),
    structure: async () => ({ structure: STRUCTURE, sites: [], symmetry: [] }),
    symmetry: async () => ({ letters: [] }),
  },
}));

import Params from "./Params.svelte";

let app: any = null;

async function settle() {
  for (let i = 0; i < 24; i++) await tick();
  flushSync();
}

afterEach(() => {
  if (app) unmount(app);
  app = null;
  document.body.innerHTML = "";
});

async function open(path: string) {
  app = mount(Params, { target: document.body, props: { head: "n1", onmoved: () => {}, say: () => {} } });
  await settle();
  const ink = document.querySelector<HTMLElement>(`button.ink[data-path="${path}"]`)!;
  ink.dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
  ink.click();
  await settle();
}

const popover = () => document.getElementById("value-popover");
const box = (name: string) =>
  popover()!.querySelector<HTMLInputElement>(`input[aria-label="${name}"]`)!;

/** Type into a box, with no `change`: the browser fires that when the box is left. */
function type(name: string, text: string) {
  box(name).focus();
  box(name).value = text;
  box(name).dispatchEvent(new Event("input", { bubbles: true }));
}

async function key(name: string, press: string) {
  box(name).dispatchEvent(new KeyboardEvent("keydown", { key: press, bubbles: true, cancelable: true }));
  await settle();
}

async function restrain() {
  popover()!.querySelector<HTMLInputElement>("input[type=checkbox]")!.click();
  await settle();
}

describe("the value popover's boxes", () => {
  it("keeps a typed limit on Enter, and closes", async () => {
    await open(BISO);
    type("lower limit", "0.1");
    await key("lower limit", "Enter");
    expect(popover()).toBeNull();
    expect(app.draft().limits).toEqual({ [BISO]: [0.1, null] });
  });

  it("drops the limit being typed on Escape", async () => {
    await open(BISO);
    type("upper limit", "2");
    await key("upper limit", "Escape");
    expect(popover()).toBeNull();
    expect(app.draft()).toBeNull();
  });

  it("keeps a typed limit on a click elsewhere, and closes", async () => {
    await open(BISO);
    type("upper limit", "2");
    box("upper limit").blur();
    await settle();
    expect(popover()).toBeNull();
    expect(app.draft().limits).toEqual({ [BISO]: [null, 2] });
  });

  it("keeps a typed value on the way to a limit, whatever happens there", async () => {
    await open(BISO);
    const value = document.querySelector<HTMLInputElement>("input.editor")!;
    value.focus();
    value.value = "0.5";
    value.dispatchEvent(new Event("input", { bubbles: true }));
    type("lower limit", "0.1");
    await key("lower limit", "Escape");
    expect(app.draft().edits).toEqual({ [BISO]: "0.5" });
    expect(app.draft().limits).toEqual({});
  });

  it("keeps a typed target and σ on Enter", async () => {
    await open(BISO);
    await restrain();
    type("restraint target", "0.4");
    type("restraint sigma", "0.05");
    await key("restraint sigma", "Enter");
    expect(popover()).toBeNull();
    expect(app.draft().restraints).toEqual({ [BISO]: { target: 0.4, sigma: 0.05 } });
  });

  it("refuses an empty target, never a target of 0", async () => {
    await open(BISO);
    await restrain();
    type("restraint target", "");
    await key("restraint target", "Enter");
    expect(popover()!.textContent).toContain("A target is a number.");
    expect(app.draft().restraints).toEqual({ [BISO]: { target: 0.31, sigma: 0.015 } });
  });

  it("stays open on a limit that is no number", async () => {
    await open(BISO);
    type("lower limit", "0,1");
    await key("lower limit", "Enter");
    expect(popover()!.textContent).toContain("A limit is a number");
    expect(box("lower limit").value).toBe("0,1");
  });

  it("reads a variable's two limits together, and keeps them on Enter", async () => {
    await open("vars.Bm");
    // above the stored upper limit until the new one is typed
    type("lower limit", "2");
    box("lower limit").dispatchEvent(new Event("change", { bubbles: true }));
    await settle();
    expect(popover()!.textContent).toContain("The lower limit is above the upper one.");
    type("upper limit", "5");
    await key("upper limit", "Enter");
    expect(popover()).toBeNull();
    expect(app.draft().variables).toEqual({ Bm: { value: 0.4, min: 2, max: 5 } });
  });

  it("leaves Enter on a button to the button", async () => {
    await open(BISO);
    const formula = popover()!.querySelector<HTMLButtonElement>("button.fxb")!;
    const press = new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true });
    formula.dispatchEvent(press);
    await settle();
    expect(press.defaultPrevented).toBe(false);
    expect(popover()).not.toBeNull();
  });
});
