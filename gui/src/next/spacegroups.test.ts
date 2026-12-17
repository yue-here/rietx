// @vitest-environment jsdom
// The Change space group dialog's search (the maintainer's ruling of
// 2026-12-17): a number or a symbol fragment narrows gemmi's table, each row
// naming its crystal system and any setting, and a click previews the row.
import { flushSync, mount, tick, unmount } from "svelte";
import { afterEach, describe, expect, it, vi } from "vitest";

import { matchGroups, type SpaceGroupRow } from "./spacegroups";

/** a slice of `GET /api/spacegroups`, in the table's order */
const ROWS: SpaceGroupRow[] = [
  { number: 14, xhm: "P 1 21/c 1", short: "P21/c", system: "monoclinic", setting: "" },
  { number: 14, xhm: "P 1 21/n 1", short: "P21/n", system: "monoclinic", setting: "" },
  { number: 17, xhm: "P 2 2 21", short: "P2221", system: "orthorhombic", setting: "" },
  { number: 166, xhm: "R -3 m:H", short: "H-3m", system: "trigonal", setting: "hexagonal axes" },
  { number: 166, xhm: "R -3 m:R", short: "R-3m", system: "trigonal", setting: "rhombohedral axes" },
  { number: 173, xhm: "P 63", short: "P63", system: "hexagonal", setting: "" },
  { number: 176, xhm: "P 63/m", short: "P63/m", system: "hexagonal", setting: "" },
  { number: 194, xhm: "P 63/m m c", short: "P63/mmc", system: "hexagonal", setting: "" },
  { number: 227, xhm: "F d -3 m:1", short: "Fd-3m", system: "cubic", setting: "origin choice 1" },
  { number: 227, xhm: "F d -3 m:2", short: "Fd-3m", system: "cubic", setting: "origin choice 2" },
];
const names = (q: string) => matchGroups(ROWS, q).map((r) => r.xhm);

describe("matchGroups", () => {
  it("narrows by a number's leading digits, the exact number first", () => {
    expect(names("176")).toEqual(["P 63/m"]);
    expect(names("17")).toEqual(["P 2 2 21", "P 63", "P 63/m"]);
    // both settings of a number, neither chosen for the person
    expect(names("227")).toEqual(["F d -3 m:1", "F d -3 m:2"]);
  });

  it("matches a symbol fragment with spaces and case ignored, the exact one first", () => {
    expect(names("P 63")).toEqual(["P 63", "P 63/m", "P 63/m m c"]);
    expect(names("P63/m")).toEqual(["P 63/m", "P 63/m m c"]);
    expect(names("p21/c")).toEqual(["P 1 21/c 1"]);
    expect(names("R -3 m")).toEqual(["R -3 m:H", "R -3 m:R"]);
    expect(names("F d -3 m:2")).toEqual(["F d -3 m:2"]);
    expect(names("")).toHaveLength(ROWS.length);
    expect(names("Q 9")).toEqual([]);
  });
});

const preview = vi.fn(async (_phase: number, _symbol: string) => ({
  changed: true, blocked: false, to: { xhm: "P 63/m", constraints: "a = b, γ = 120°" },
  refusals: [], notes: [], entries: [], sites: [] }));

vi.mock("../api", () => ({
  api: {
    spacegroups: async () => ({ space_groups: ROWS }),
    symmetryPreview: (phase: number, symbol: string) => preview(phase, symbol),
    setSymmetry: async () => ({}),
  },
}));

import SpaceGroup from "./SpaceGroup.svelte";

let app: ReturnType<typeof mount> | null = null;

async function settle() {
  for (let i = 0; i < 12; i++) await tick();
  flushSync();
}

afterEach(() => {
  if (app) unmount(app);
  app = null;
  document.body.innerHTML = "";
  preview.mockClear();
});

describe("the Change space group dialog's list", () => {
  async function open() {
    app = mount(SpaceGroup, { target: document.body, props: {
      phase: 0, name: "fluorapatite", current: "P 1", say: () => {}, onchanged: () => {}, onclose: () => {} } });
    await settle();
    return document.querySelector<HTMLInputElement>('input[aria-label="Space group"]')!;
  }
  const rows = () => [...document.querySelectorAll<HTMLElement>("#sg-list [role=option]")];
  const type = async (field: HTMLInputElement, text: string) => {
    field.value = text;
    field.dispatchEvent(new Event("input", { bubbles: true }));
    await settle();
  };

  it("lists number, symbol, setting and crystal system, and previews a clicked row", async () => {
    const field = await open();
    await type(field, "176");
    expect(rows().map((r) => [...r.children].map((c) => c.textContent!.trim())))
      .toEqual([["176", "P63/m", "", "hexagonal"]]);
    rows()[0].click();
    await settle();
    expect(field.value).toBe("P 63/m");
    expect(preview).toHaveBeenCalledWith(0, "P 63/m");
  });

  it("shows both settings of a symbol, each named, and previews the one walked to", async () => {
    const field = await open();
    await type(field, "227");
    expect(rows().map((r) => r.querySelector(".set")!.textContent)).toEqual(["origin choice 1", "origin choice 2"]);
    for (const key of ["ArrowDown", "ArrowDown"]) {
      field.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true, cancelable: true }));
    }
    flushSync();
    expect(rows()[1].getAttribute("aria-selected")).toBe("true");
    field.form!.requestSubmit();
    await settle();
    expect(preview).toHaveBeenCalledWith(0, "F d -3 m:2");
  });

  it("previews a typed symbol on Enter when no row is walked to", async () => {
    const field = await open();
    await type(field, "P 21/c");
    field.form!.requestSubmit();
    await settle();
    expect(preview).toHaveBeenCalledWith(0, "P 21/c");
  });
});
