// @vitest-environment jsdom
// A head's box acts on the rows that show a box, and a head whose rows all wear
// the padlock wears it too (WP-2341: a loaded calibration fixes the whole peak
// shape, and its group still drew a box that ticked and changed nothing).
import { flushSync, mount, tick, unmount } from "svelte";
import { afterEach, describe, expect, it, vi } from "vitest";

const STRUCTURE = { phases: [{ name: "zincite", space_group: "P 63 m c", atoms: [
  { label: "Zn1", species: "Zn", x: { value: 0.1 }, y: { value: 0 }, z: { value: 0 } },
  { label: "O1", species: "O", x: { value: 0.3 }, y: { value: 0 }, z: { value: 0.38 } }] }] };
/** `held` as the server sends a fixed row: refinable, since `set_vary` lifts it */
const row = (path: string, held = false, more: object = {}) => ({
  path, value: 1, esd: null, lo: -Infinity, hi: Infinity, vary: false, refinable: true, locked: false,
  tie: null, held, held_because: held ? "fixed by its refine setting" : "", help_key: null,
  mode_fixed: false, needs_held_cell: false, ...more,
});
let ROWS: any[] = [];
/** what the parameters' route waits on, for a page still loading */
let LATE: Promise<void> | null = null;

vi.mock("../api", () => ({
  ApiError: class extends Error { code = ""; empty = false; busy = false; },
  api: {
    spacegroups: async () => ({ space_groups: [] }),
    params: async () => (await LATE, { parameters: ROWS, n_free: 0, live: false }),
    structure: async () => ({ structure: STRUCTURE, symmetry: [], methods: [], placeholders: [], sites: ["Zn1", "O1"].map((j) => ({
      path: `phases.0.atoms.${j}`, aniso: false, dof_paths: [0, 1].map((k) => `phases.0.atoms.${j}.dof.${k}`),
      dof_directions: [[1, 0, 0], [0, 0, 1]] })) }),
    symmetry: async () => ({ letters: [] }),
  },
}));

import Params from "./Params.svelte";

let app: any = null;
afterEach(() => {
  if (app) unmount(app);
  app = null;
  document.body.innerHTML = "";
});

async function show(rows: any[]) {
  ROWS = rows;
  app = mount(Params, { target: document.body, props: {
    head: "h1", busy: false, projectPath: "/p.rex", spec: null, ontab: () => {}, onedit: () => {},
  } as any });
  for (let i = 0; i < 24; i++) await tick();
  await new Promise((r) => requestAnimationFrame(() => r(null)));
  flushSync();
}

const group = (key: string) => document.querySelector<HTMLElement>(`[data-group="${key}"]`)!;
const box = (at: ParentNode) => at.querySelector<HTMLInputElement>("input.vary");
const lock = (at: ParentNode) => at.querySelector<HTMLButtonElement>("button.lock");
const labelled = (name: string) => document.querySelector<HTMLInputElement>(`input[aria-label="${name}"]`);
function click(el: HTMLElement) {
  el.click();
  flushSync();
}
const PROFILE = ["u", "v", "w"].map((n) => `instrument.profile.${n}`);

describe("the box over a group with padlocked rows", () => {
  it("is the padlock where every row wears one, and pressing it releases them", async () => {
    await show(PROFILE.map((p) => row(p, true)));
    const head = group("instrument.profile");
    expect(box(head)).toBeNull();
    expect(lock(head)!.getAttribute("aria-pressed")).toBe("true");
    click(lock(head)!);
    expect(app.draft().hold).toEqual(Object.fromEntries(PROFILE.map((p) => [p, false])));
    expect(lock(head)!.getAttribute("aria-pressed")).toBe("false");
    click(lock(head)!);
    expect(app.draft()).toBeNull();
  });

  it("ticks only the rows that show a box, and reads ticked once they all are", async () => {
    await show([row(PROFILE[0], true), row(PROFILE[1]), row(PROFILE[2])]);
    const head = group("instrument.profile");
    expect(lock(head)).toBeNull();
    click(box(head)!);
    expect(app.draft().vary).toEqual({ [PROFILE[1]]: true, [PROFILE[2]]: true });
    expect([box(head)!.checked, box(head)!.indeterminate]).toEqual([true, false]);
  });

  it("draws neither where no row can be freed", async () => {
    await show(PROFILE.map((p) => row(p, false, { refinable: false, locked: true })));
    const head = group("instrument.profile");
    expect([box(head), lock(head)]).toEqual([null, null]);
  });
});

describe("the atom table's column boxes", () => {
  const atom = (j: number, field: string) => `phases.0.atoms.${["Zn1", "O1"][j]}.${field}`;
  const atoms = (held: string[]) => [0, 1].flatMap((j) => ["x", "y", "z", "occ", "biso", "dof.0", "dof.1"]
    .map((f) => row(atom(j, f), held.includes(atom(j, f)),
      /^[xyz]$/.test(f) ? { refinable: false, tie: {} } : {})));

  it("leave a padlocked Biso alone, and still read ticked", async () => {
    await show(atoms([atom(0, "biso")]));
    const all = labelled("refine every Biso")!;
    click(all);
    expect(app.draft().vary).toEqual({ [atom(1, "biso")]: true });
    expect([all.checked, all.indeterminate]).toEqual([true, false]);
  });

  it("are the padlock where every row wears one", async () => {
    await show(atoms([atom(0, "occ"), atom(1, "occ")]));
    expect(labelled("refine every occupancy")).toBeNull();
    const head = [...document.querySelectorAll("th")].find((th) => /Occ/.test(th.textContent!))!;
    click(lock(head)!);
    expect(app.draft().hold).toEqual({ [atom(0, "occ")]: false, [atom(1, "occ")]: false });
    expect(app.draft().vary).toEqual({});
  });

  it("leave a coordinate held on its own alone, which wears the padlock", async () => {
    // the floating-origin fix holds one direction of one atom, and no tick frees it
    const rows = atoms([atom(0, "dof.1")]);
    rows.find((r) => r.path === atom(0, "dof.1"))!.refinable = false;
    await show(rows);
    const cells = [...document.querySelectorAll(`[data-atom="phases.0.atoms.Zn1"] td.pos`)];
    expect(cells.map((c) => [!!box(c), !!lock(c)])).toEqual([[true, false], [false, false], [false, true]]);
    const all = labelled("refine every position")!;
    click(all);
    expect(app.draft().vary).toEqual(
      { [atom(0, "dof.0")]: true, [atom(1, "dof.0")]: true, [atom(1, "dof.1")]: true });
    expect([all.checked, all.indeterminate]).toEqual([true, false]);
  });

  it("take an atom's positions back once its padlock is released", async () => {
    await show(atoms([atom(0, "dof.0"), atom(0, "dof.1")]));
    const line = document.querySelector(`[data-atom="phases.0.atoms.Zn1"]`)!;
    expect(line.querySelectorAll("td.pos input.vary").length).toBe(0);
    click(line.querySelector<HTMLButtonElement>("td.lk button.lock")!);
    expect(line.querySelectorAll("td.pos input.vary").length).toBe(2);
    click(labelled("refine every position")!);
    expect(Object.keys(app.draft().vary).length).toBe(4);
  });
});

describe("the filter box", () => {
  it("takes the keyboard while the rows are on their way, and is greyed where none came", async () => {
    let arrive = () => {};
    LATE = new Promise((r) => (arrive = r));
    try {
      await show([]);
      const input = document.querySelector<HTMLInputElement>("#param-filter")!;
      app.focusFilter();
      expect([document.activeElement === input, input.disabled]).toEqual([true, false]);
      arrive();
      await vi.waitFor(() => { flushSync(); expect(input.disabled).toBe(true); });
    } finally {
      LATE = null;
    }
  });
});

describe("the count beside the filter", () => {
  it("counts the rows shown, the free ones as the server counts them", async () => {
    await show([row(PROFILE[0], false, { vary: true }), row(PROFILE[1]),
                row("phases.0.scale", false, { vary: true }),
                row("phases.0.atoms.Zn1.biso", false, { vary: true, mode_fixed: true }),
                row("phases.0.atoms.O1.biso", false, { vary: true })]);
    const said = () => document.querySelector(".params .count")!.textContent;
    const filter = async (text: string) => {
      const input = document.querySelector<HTMLInputElement>("#param-filter")!;
      input.value = text;
      input.dispatchEvent(new Event("input", { bubbles: true }));
      await tick();
      flushSync();
    };
    // the fixture's route says none is free, which is what no filter shows
    expect(said()).toBe("0 free of 5");
    await filter("profile");
    expect(said()).toBe("1 free of 2");
    await filter("biso");
    expect(said()).toBe("1 free of 2");
    await filter("zzz");
    expect(said()).toBe("0 free of 0");
    await filter("");
    expect(said()).toBe("0 free of 5");
  });
});
