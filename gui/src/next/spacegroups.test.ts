// @vitest-environment jsdom
// The Change space group dialog's search (the maintainer's ruling of
// 2026-12-17): a number or a symbol fragment narrows gemmi's table, each row
// naming its crystal system and any setting, and a click previews the row.
import { flushSync, mount, tick, unmount } from "svelte";
import { afterEach, describe, expect, it, vi } from "vitest";

import { filterGroups, matchGroups, namedRows, readQuery, type SpaceGroupRow } from "./spacegroups";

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

describe("the crystal system and the centring (WP-2399)", () => {
  it("reads a word of two letters or more that begins a system as that system", () => {
    expect(names("cubic")).toEqual(["F d -3 m:1", "F d -3 m:2"]);
    expect(names("MONO")).toEqual(["P 1 21/c 1", "P 1 21/n 1"]);
    expect(names("hex")).toEqual(["P 63", "P 63/m", "P 63/m m c"]);
    // beside a number or a symbol, in either order
    expect(names("hex 17")).toEqual(["P 63", "P 63/m"]);
    expect(names("63/m hexagonal")).toEqual(["P 63/m", "P 63/m m c"]);
    expect(names("cubic P")).toEqual([]);
  });

  it("leaves one letter to the symbols", () => {
    expect(readQuery(ROWS, "c")).toEqual({ systems: [], rest: "c" });
    expect(names("c")).toEqual(["P 1 21/c 1", "P 63/m m c"]);
    expect(readQuery(ROWS, "P m m m")).toEqual({ systems: [], rest: "P m m m" });
  });

  it("filters by system, and by the letter the symbol opens with", () => {
    const kept = (system: string, letter: string) => filterGroups(ROWS, system, letter).map((r) => r.xhm);
    expect(kept("", "")).toHaveLength(ROWS.length);
    expect(kept("cubic", "F")).toEqual(["F d -3 m:1", "F d -3 m:2"]);
    // both settings of 166 are R, though gemmi calls the second primitive
    // and the first one's short symbol opens with H
    expect(kept("", "R")).toEqual(["R -3 m:H", "R -3 m:R"]);
    expect(kept("cubic", "R")).toEqual([]);
  });

  it("names a setting by what stands beside the system, and none by a system alone", () => {
    expect(namedRows(ROWS, "cubic")).toEqual([]);
    expect(namedRows(ROWS, "cubic 227")).toHaveLength(2);
    expect(namedRows(ROWS, "hex P63/m").map((r) => r.xhm)).toEqual(["P 63/m"]);
  });
});

describe("namedRows", () => {
  const named = (q: string) => namedRows(ROWS, q).map((r) => r.xhm);
  it("names one setting by its full symbol, and every setting a bare one could mean", () => {
    expect(named("F d -3 m:2")).toEqual(["F d -3 m:2"]);
    expect(named("227")).toEqual(["F d -3 m:1", "F d -3 m:2"]);
    expect(named("Fd-3m")).toEqual(["F d -3 m:1", "F d -3 m:2"]);
    expect(named("R -3 m")).toEqual(["R -3 m:H", "R -3 m:R"]);
    expect(named("p21/c")).toEqual(["P 1 21/c 1"]);
    expect(named("176")).toEqual(["P 63/m"]);
    expect(named("P 63")).toEqual(["P 63"]);
    expect(named("-P 2ybc")).toEqual([]);
    expect(named("")).toEqual([]);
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
  async function open(current = "P 1") {
    app = mount(SpaceGroup, { target: document.body, props: {
      phase: 0, name: "fluorapatite", current, say: () => {}, onchanged: () => {}, onclose: () => {} } });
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
      .toEqual([["176", "P63/m", "hexagonal"]]);
    rows()[0].click();
    await settle();
    expect(field.value).toBe("P 63/m");
    expect(preview).toHaveBeenCalledWith(0, "P 63/m");
  });

  it("heads its three columns, outside the options a reader walks (round 3)", async () => {
    const field = await open();
    await type(field, "227");
    const head = document.querySelector<HTMLElement>("#sg-list .head")!;
    expect([...head.children].map((c) => c.textContent)).toEqual(["No.", "Symbol", "Crystal system"]);
    expect(head.getAttribute("aria-hidden")).toBe("true");
    expect(head.getAttribute("role")).toBeNull();
    // a setting is a muted word in the symbol's column, after the symbol
    expect(rows().map((r) => [...r.children].length)).toEqual([3, 3]);
    expect(rows()[1].children[1].querySelector(".set")!.textContent).toBe("origin choice 2");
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

  it("previews the row a typed symbol names on Enter, in its full symbol", async () => {
    const field = await open();
    await type(field, "P 21/c");
    field.form!.requestSubmit();
    await settle();
    expect(field.value).toBe("P 1 21/c 1");
    expect(preview).toHaveBeenCalledWith(0, "P 1 21/c 1");
  });

  it("sends text the table does not hold to the server as typed", async () => {
    const field = await open();
    await type(field, "-P 2ybc");
    field.form!.requestSubmit();
    await settle();
    expect(preview).toHaveBeenCalledWith(0, "-P 2ybc");
  });

  it("asks for a pick, and previews nothing, when the text names two settings", async () => {
    // Enter on "227" once previewed gemmi's origin choice 1 with no word
    // about origin choice 2 (design Rule 1)
    const field = await open();
    for (const text of ["227", "Fd-3m"]) {
      await type(field, text);
      field.form!.requestSubmit();
      await settle();
      expect(preview).not.toHaveBeenCalled();
      expect(document.querySelector(".warn")!.textContent).toContain("more than one setting");
      expect(rows()[0].getAttribute("aria-selected")).toBe("true");
    }
    await type(field, "F d -3 m:2");
    expect(document.querySelector(".warn")).toBeNull();
    field.form!.requestSubmit();
    await settle();
    expect(preview).toHaveBeenCalledWith(0, "F d -3 m:2");
  });

  const set = async (label: string, value: string) => {
    const box = document.querySelector<HTMLSelectElement>(`select[aria-label="${label}"]`)!;
    box.value = value;
    box.dispatchEvent(new Event("change", { bubbles: true }));
    await settle();
  };
  const numbers = () => rows().map((r) => r.children[0].textContent!.trim());

  it("offers every system and centring in its table, each starting at any", async () => {
    await open();
    const options = [...document.querySelectorAll("select")].map((s) => [...s.options].map((o) => o.text));
    expect(options).toEqual([
      ["Any crystal system", "monoclinic", "orthorhombic", "trigonal", "hexagonal", "cubic"],
      ["Any centring", "F", "P", "R"]]);
  });

  it("filters past the symbol it opened on, and keeps text the person typed", async () => {
    // the dialog opens on "P 1", which no trigonal row holds
    const field = await open();
    await set("Crystal system", "trigonal");
    expect(numbers()).toEqual(["166", "166"]);
    expect(field.value).toBe("P 1");
    await set("Crystal system", "hexagonal");
    await type(field, "63/m");
    expect(numbers()).toEqual(["176", "194"]);
    await set("Crystal system", "");
    await set("Centring", "P");
    expect(numbers()).toEqual(["176", "194"]);
  });

  it("keeps a filtered list in place when a row is picked, with the row marked", async () => {
    await open();
    await set("Crystal system", "hexagonal");
    rows()[1].click();
    await settle();
    expect(preview).toHaveBeenCalledWith(0, "P 63/m");
    expect(numbers()).toEqual(["173", "176", "194"]);
    expect(rows()[1].getAttribute("aria-selected")).toBe("true");
  });

  it("starts the next filter from no text once a row is picked", async () => {
    const field = await open();
    await set("Crystal system", "hexagonal");
    await type(field, "63/m");
    rows()[0].click();
    await settle();
    expect(field.value).toBe("P 63/m");
    await set("Crystal system", "cubic");
    expect(numbers()).toEqual(["227", "227"]);
  });

  it("narrows to the settings Enter asks about, under a filter too", async () => {
    const field = await open("14");
    await set("Centring", "P");
    expect(numbers()).toHaveLength(6);
    field.form!.requestSubmit();
    await settle();
    expect(preview).not.toHaveBeenCalled();
    expect(numbers()).toEqual(["14", "14"]);
    expect(rows()[0].getAttribute("aria-selected")).toBe("true");
  });

  it("drops filters that hide the symbol the text names, and settles no setting", async () => {
    const field = await open();
    await set("Crystal system", "hexagonal");
    await type(field, "Fd-3m");
    expect(rows()).toHaveLength(0);
    field.form!.requestSubmit();
    await settle();
    expect(preview).not.toHaveBeenCalled();
    expect(numbers()).toEqual(["227", "227"]);
    expect(document.querySelector(".warn")!.textContent).toContain("more than one setting");
    expect(document.querySelector<HTMLSelectElement>('select[aria-label="Crystal system"]')!.value).toBe("");
  });

  it("never sends a crystal system to the server as a symbol", async () => {
    const field = await open();
    await type(field, "cubic");
    field.form!.requestSubmit();
    await settle();
    expect(preview).not.toHaveBeenCalled();
    expect(rows()[0].getAttribute("aria-selected")).toBe("true");
  });
});
