// @vitest-environment jsdom
// The rest of the formula editor (WP-2378 row 94; the prototype's round 10
// and 10b): the name list while typing, a click on a value inserting its
// name, the outlines on the values a formula names, the two offers a refusal
// makes, Make equal, "Followed by", "used by N" and a user variable's
// limits. What a person sees after a real click is a real browser's
// question (`tests/test_gui_inventory_browser.py`, row 94).
import { flushSync, mount, tick, unmount } from "svelte";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../api";

const row = (path: string, value: number, extra: Record<string, unknown> = {}) => ({
  path, value, esd: null, lo: -Infinity, hi: Infinity, vary: false, refinable: true, locked: false,
  tie: null, held: false, held_because: "", help_key: null, mode_fixed: false,
  needs_held_cell: false, ...extra,
});
const ROWS = [
  row("phases.0.scale", 1.2),
  row("phases.0.atoms.La.biso", 0.31),
  row("phases.0.atoms.B.biso", 0.4, {
    tie: { terms: [["vars.Bm", 1]], const: 0, user: true, expression: null },
    refinable: false, held_because: "tied" }),
  row("phases.0.atoms.B.occ", 1.0),
  row("vars.Bm", 0.4, { lo: 0, hi: 5 }),
];
const STRUCTURE = { phases: [{ name: "LaB6", space_group: "P m -3 m",
                               atoms: [{ label: "La", species: "La" }, { label: "B", species: "B" }] }] };

const patchParams = vi.fn(async (_delta: unknown): Promise<any> => ({ parameters: ROWS, n_free: 0 }));
const checkFormula = vi.fn(async (_path: string, _text: string, _vars: unknown): Promise<any> =>
  ({ kind: "linear", value: 0.4, call: "" }));

vi.mock("../api", async (original) => {
  const real = await original<typeof import("../api")>();
  return {
    ...real,
    api: {
      params: async () => ({ parameters: ROWS, n_free: 0, functions: ["exp", "sqrt"] }),
      structure: async () => ({ structure: STRUCTURE, sites: [], symmetry: [] }),
      symmetry: async () => ({ letters: [] }),
      patchParams: (delta: unknown) => patchParams(delta),
      checkFormula: (path: string, text: string, vars: unknown) => checkFormula(path, text, vars),
    },
  };
});

import Params from "./Params.svelte";

let app: ReturnType<typeof mount> | null = null;

async function settle() {
  for (let i = 0; i < 24; i++) await tick();
  await new Promise((r) => requestAnimationFrame(() => r(null)));
  for (let i = 0; i < 4; i++) await tick();
  flushSync();
}

afterEach(() => {
  if (app) unmount(app);
  app = null;
  document.body.innerHTML = "";
  patchParams.mockClear();
  checkFormula.mockClear();
});

async function panel(lines: string[] = []) {
  app = mount(Params, { target: document.body, props: {
    head: "n1", onmoved: () => {}, say: (_kind: string, line: string) => lines.push(line) } });
  await settle();
  return app as any;
}

const ink = (path: string) => document.querySelector<HTMLElement>(`button.ink[data-path="${path}"]`)!;
const editor = () => document.querySelector<HTMLInputElement>("input.editor")!;
const popover = () => document.getElementById("value-popover")!;
const names = () => [...document.querySelectorAll("#formula-names .name .nm")].map((n) => n.textContent);
const button = (scope: Element, text: string) =>
  [...scope.querySelectorAll("button")].find((b) => b.textContent!.trim() === text)!;

async function open(path: string) {
  ink(path).dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
  ink(path).click();
  await settle();
}

async function type(text: string) {
  const input = editor();
  input.value = text;
  input.setSelectionRange(text.length, text.length);
  input.dispatchEvent(new Event("input", { bubbles: true }));
  await settle();
}

async function key(name: string) {
  editor().dispatchEvent(new KeyboardEvent("keydown", { key: name, bubbles: true, cancelable: true }));
  await settle();
}

describe("the formula editor (WP-2378 row 94)", () => {
  it("lists every name right after the =, filters as a name is typed, and Tab inserts", async () => {
    await panel();
    await open("phases.0.scale");
    button(popover(), "=").click();
    await settle();
    expect(editor().value).toBe("= ");
    // the variables, the values a tie may follow, the functions; never the
    // edited value itself, nor a value that already follows a tie
    expect(names()).toEqual(["Bm", "La.biso", "B.occ", "exp( )", "sqrt( )"]);
    // the sizer rows hold every name whatever is typed, so the list's width
    // is the whole list's (round 3, 2026-12-18), and no one reads them
    const sized = () => [...document.querySelectorAll("#formula-names .sizer")]
      .map((s) => s.firstElementChild!.textContent);
    expect(sized()).toEqual(["Bm", "La.biso", "B.occ", "exp( )", "sqrt( )"]);
    await type("= b");
    expect(names()).toEqual(["Bm", "B.occ", "La.biso"]);
    expect(sized()).toEqual(["Bm", "La.biso", "B.occ", "exp( )", "sqrt( )"]);
    expect([...document.querySelectorAll("#formula-names .sizer")]
      .every((s) => s.getAttribute("aria-hidden") === "true" && !s.hasAttribute("role"))).toBe(true);
    await key("ArrowDown");
    expect(document.querySelector("#formula-names .name.on .nm")!.textContent).toBe("B.occ");
    await key("Tab");
    expect(editor().value).toBe("= B.occ");
    // a list holding only what is typed is no list; Escape puts one away
    expect(names()).toEqual([]);
    await type("= B.occ + ");
    expect(names()).toEqual([]);
    await type("= B.occ + e");
    expect(names()).toContain("exp( )");
    await key("Escape");
    expect(names()).toEqual([]);
    expect(editor()).not.toBeNull();   // the first Escape closed the list alone
  });

  it("inserts a clicked value's name and outlines the values the formula names", async () => {
    await panel();
    await open("phases.0.scale");
    await type("= 2*");
    ink("phases.0.atoms.La.biso").dispatchEvent(new MouseEvent("mousedown", { bubbles: true, cancelable: true }));
    ink("phases.0.atoms.La.biso").click();
    await settle();
    expect(editor().value).toBe("= 2*La.biso");
    expect(ink("phases.0.atoms.La.biso").classList.contains("ref")).toBe(true);
    expect(ink("phases.0.atoms.B.occ").classList.contains("ref")).toBe(false);
    expect(document.querySelector("section.params")!.classList.contains("fxmode")).toBe(true);
  });

  it("offers Create on a name nothing defines and declares it before checking again", async () => {
    await panel();
    await open("phases.0.scale");
    checkFormula.mockRejectedValueOnce(new ApiError(400, { error: {
      code: "UNKNOWN_VARIABLE", message: "There is no user variable called Bnew.",
      where: ["phases.0.scale", "vars.Bnew"] } }));
    await type("= Bnew");
    await key("Enter");
    expect(popover().textContent).toContain("There is no user variable called Bnew.");
    button(popover(), "Create Bnew").click();
    await settle();
    // a formula that is the name alone starts the variable at the value
    expect(checkFormula).toHaveBeenLastCalledWith("phases.0.scale", "= Bnew", { Bnew: { value: 1.2 } });
    expect((app as any).draft().variables).toEqual({ Bnew: { value: 1.2 } });
  });

  it("takes a formula by a name waiting for Apply, and sends the name the server has", async () => {
    await panel();
    await open("phases.0.atoms.La.label");
    await type("La9");
    await key("Enter");
    await open("phases.0.scale");
    await type("= 2*La9.biso");
    expect(ink("phases.0.atoms.La.biso").classList.contains("ref")).toBe(true);
    await key("Enter");
    expect(checkFormula).toHaveBeenLastCalledWith("phases.0.scale", "= 2*La.biso", {});
    expect(editor()).toBeNull();
    // a click elsewhere commits without the check, by the same names
    await open("phases.0.atoms.B.occ");
    await type("= La9.biso");
    editor().blur();
    await settle();
    expect((app as any).draft()).toMatchObject({
      atoms: { "phases.0.atoms.La": { label: "La9" } },
      ties: { "phases.0.scale": "= 2*La.biso", "phases.0.atoms.B.occ": "= La.biso" } });
  });

  it("offers to make a refused parameter a user variable, tied, and the formula reading it", async () => {
    const lines: string[] = [];
    await panel(lines);
    await open("phases.0.scale");
    checkFormula.mockRejectedValueOnce(new ApiError(400, { error: {
      code: "PARAMETER_IN_FORMULA",
      message: "La.biso is a parameter. A formula that is not linear may name user variables only.",
      where: ["phases.0.scale", "phases.0.atoms.La.biso"] } }));
    await type("= La.biso * La.biso");
    await key("Enter");
    button(popover(), "Make La.biso a user variable").click();
    await settle();
    expect(checkFormula).toHaveBeenLastCalledWith("phases.0.scale", "= La_biso * La_biso",
                                                  { La_biso: { value: 0.31 } });
    expect((app as any).draft()).toMatchObject({
      variables: { La_biso: { value: 0.31 } },
      ties: { "phases.0.atoms.La.biso": "= La_biso", "phases.0.scale": "= La_biso * La_biso" } });
  });

  it("makes several picked values equal, the first in table order the source", async () => {
    const lines: string[] = [];
    const p = await panel(lines);
    // a ⌘-click (Ctrl here, where the platform is not a Mac): its mouse-down
    // picks and its click opens nothing
    const pick = (path: string) => {
      ink(path).dispatchEvent(new MouseEvent("mousedown", { bubbles: true, cancelable: true, ctrlKey: true }));
      ink(path).dispatchEvent(new MouseEvent("click", { bubbles: true, ctrlKey: true }));
    };
    pick("phases.0.atoms.B.occ");
    pick("phases.0.atoms.La.biso");
    await settle();
    await open("phases.0.atoms.La.biso");
    expect(popover().textContent).toContain("2 values");
    button(popover(), "Make equal").click();
    await settle();
    expect(p.draft().equal).toEqual({ "phases.0.atoms.B.occ": "phases.0.atoms.La.biso" });
    // the follower shows its source's value until Apply
    expect(ink("phases.0.atoms.B.occ").textContent!.replace(/\s/g, "")).toBe("0.31");
    patchParams.mockResolvedValueOnce({ parameters: ROWS, n_free: 0, changed: { equal: [
      { source: "phases.0.atoms.La.biso", followers: ["phases.0.atoms.B.occ"], untied: [] }] } });
    expect(await p.apply()).toBe(true);
    expect(patchParams.mock.calls[0][0]).toMatchObject({
      equal: [["phases.0.atoms.La.biso", "phases.0.atoms.B.occ"]] });
    expect(lines).toContain('ref.tie_equal(["phases.0.atoms.B.occ"], source="phases.0.atoms.La.biso")');
  });

  it("says who follows a value, and how many values use a variable", async () => {
    await panel();
    const used = document.querySelector('.row[data-row="vars.Bm"] .why');
    expect(used?.textContent).toBe("used by 1");
    await open("vars.Bm");
    expect(popover().textContent).toContain("Followed by B Biso");
  });

  it("sends a variable's new limits as its declaration, at the value Apply leaves it", async () => {
    const p = await panel();
    await open("vars.Bm");
    const lower = popover().querySelector<HTMLInputElement>('input[aria-label="lower limit"]')!;
    expect(lower.value).toBe("0");
    lower.value = "0.1";
    lower.dispatchEvent(new Event("change", { bubbles: true }));
    await settle();
    expect(p.draft().variables).toEqual({ Bm: { value: 0.4, min: 0.1, max: 5 } });
    // set back to what is stored, there is nothing to send
    lower.value = "0";
    lower.dispatchEvent(new Event("change", { bubbles: true }));
    await settle();
    expect(p.draft()).toBeNull();
  });
});
