import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";
import { spaceGroupText, typesetSpaceGroup, type SgToken } from "./spacegroup";

describe("space-group typesetting (WP-2126)", () => {
  it("joins the words with no space and no comma", () => {
    expect(spaceGroupText("P 63/m")).toBe("P6_3/m");
    expect(spaceGroupText("F m -3 m")).toBe("Fm-3m");
    expect(spaceGroupText("I 21 3")).toBe("I2_13");
  });

  it("makes a screw a subscript, a rotoinversion an overbar, a letter italic", () => {
    expect(typesetSpaceGroup("P 63/m")).toEqual([
      { kind: "italic", text: "P" }, { kind: "screw", text: "6", sub: "3" },
      { kind: "slash" }, { kind: "italic", text: "m" }]);
  });

  it("sets neighbouring letters as one italic run (WP-2250 question 1)", () => {
    expect(typesetSpaceGroup("F m -3 m")).toEqual([
      { kind: "italic", text: "Fm" }, { kind: "bar", text: "3" }, { kind: "italic", text: "m" }]);
  });

  it("draws an extinction symbol's empty position as a dash, which ends a run", () => {
    expect(typesetSpaceGroup("P n - a")).toEqual([
      { kind: "italic", text: "Pn" }, { kind: "dash" }, { kind: "italic", text: "a" }]);
    expect(typesetSpaceGroup("P 63 - -").slice(2)).toEqual([{ kind: "dash" }, { kind: "dash" }]);
  });

  it("keeps an axes choice small after the symbol, trimmed", () => {
    expect(typesetSpaceGroup("R -3 c:H").at(-1)).toEqual({ kind: "ext", text: ":H" });
    expect(typesetSpaceGroup("R -3 c: H").at(-1)).toEqual({ kind: "ext", text: ":H" });
    expect(typesetSpaceGroup("P 1:").at(-1)).toEqual({ kind: "digit", text: "1" });
  });

  it("returns nothing for an empty or missing symbol", () => {
    expect(typesetSpaceGroup("")).toEqual([]);
    expect(typesetSpaceGroup(undefined)).toEqual([]);
  });
});

// Every symbol the package spells (tests/test_gui_space_groups.py writes the
// corpus from gemmi's table and the derived extinction symbols).
const CORPUS: { space_groups: string[]; extinction_symbols: string[] } = JSON.parse(
  readFileSync(fileURLToPath(new URL(
    "../../../tests/data/gui/space_group_symbols.json", import.meta.url)), "utf8"));

/** Spellings no table entry has, which a stored or typed symbol may. */
const EDGES = ["", "  P 1  ", "P 1:", "R -3 c: H", " R -3 c :H ", "P 21/c", "Pbca", "P 1:2:3"];

/** A token's characters as the symbol stored them. */
function source(t: SgToken): string {
  if (t.kind === "slash") return "/";
  if (t.kind === "dash") return "-";
  if (t.kind === "bar") return `-${t.text}`;
  if (t.kind === "screw") return `${t.text}${t.sub}`;
  return t.text;
}

describe("the typesetter over every symbol the package spells (WP-2250)", () => {
  const all = [...CORPUS.space_groups, ...CORPUS.extinction_symbols, ...EDGES];

  it("reads a corpus large enough to mean something", () => {
    expect(CORPUS.space_groups.length).toBeGreaterThan(1000);
    expect(CORPUS.extinction_symbols.length).toBeGreaterThan(200);
  });

  it("loses no character but the spaces", () => {
    const differ = all.filter((s) => {
      const [main, ext = ""] = s.trim().split(":", 2);
      const want = main.replace(/\s+/g, "") + (ext.trim() ? `:${ext.trim()}` : "");
      return typesetSpaceGroup(s).map(source).join("") !== want;
    });
    expect(differ).toEqual([]);
  });

  it("never leaves two italic runs side by side", () => {
    const split = all.filter((s) => typesetSpaceGroup(s).some((t, i, ts) =>
      t.kind === "italic" && ts[i + 1]?.kind === "italic"));
    expect(split).toEqual([]);
  });
});
