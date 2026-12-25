// @vitest-environment jsdom
// The links row under the filter (round 3, item 50, 2026-12-18): the
// maintainer asked whether a User variables heading should have a link at
// the top too. It does, as every band's heading has, before any variable
// exists as well as after, and a filter that hides the band hides its link.
import { flushSync, mount, tick, unmount } from "svelte";
import { afterEach, describe, expect, it, vi } from "vitest";

const row = (path: string, value: number, extra: Record<string, unknown> = {}) => ({
  path, value, esd: null, lo: -Infinity, hi: Infinity, vary: false, refinable: true, locked: false,
  tie: null, held: false, held_because: "", help_key: null, mode_fixed: false,
  needs_held_cell: false, ...extra,
});
let ROWS: any[] = [];
const STRUCTURE = { phases: [{ name: "LaB6", space_group: "P m -3 m",
                               atoms: [{ label: "La", species: "La" }, { label: "B", species: "B" }] }] };

vi.mock("../api", async (original) => {
  const real = await original<typeof import("../api")>();
  return {
    ...real,
    api: {
      params: async () => ({ parameters: ROWS, n_free: 0, functions: [] }),
      structure: async () => ({ structure: STRUCTURE, sites: [], symmetry: [] }),
      symmetry: async () => ({ letters: [] }),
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
});

async function panel() {
  app = mount(Params, { target: document.body, props: { head: "n1", onmoved: () => {}, say: () => {} } });
  await settle();
}

const links = () => [...document.querySelectorAll("nav.jump button.link")].map((b) => b.textContent!.trim());
const bands = () => [...document.querySelectorAll(".scroller .band .title")].map((b) => b.textContent!.trim());

describe("the links row names every band (round 3, item 50)", () => {
  it("links the User variables band before any variable exists", async () => {
    ROWS = [row("phases.0.scale", 1.2), row("phases.0.atoms.Ca1.biso", 0.31), row("instrument.zero", 0)];
    await panel();
    expect(bands()).toContain("User variables");
    expect(links()).toEqual([...bands()]);
    expect(links().at(-1)).toBe("User variables");
    // the link has an anchor to jump to, as each band's has
    expect(document.querySelector('.scroller [data-anchor="vars"]')).not.toBeNull();
  });

  it("links it once when a variable exists", async () => {
    ROWS = [row("phases.0.scale", 1.2), row("vars.Bm", 0.4)];
    await panel();
    expect(links().filter((l) => l === "User variables")).toHaveLength(1);
    expect(links()).toEqual([...bands()]);
  });

  it("drops the link with the band while a filter is typed", async () => {
    ROWS = [row("phases.0.scale", 1.2), row("phases.0.atoms.Ca1.biso", 0.31)];
    await panel();
    const filter = document.getElementById("param-filter") as HTMLInputElement;
    filter.value = "biso";
    filter.dispatchEvent(new Event("input", { bubbles: true }));
    await settle();
    expect(bands()).not.toContain("User variables");
    expect(links()).not.toContain("User variables");
  });
});
