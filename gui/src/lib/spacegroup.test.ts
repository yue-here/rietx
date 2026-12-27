import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";
import { spaceGroupText, spaced, typesetSpaceGroup, type SgToken } from "./spacegroup";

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

  it("typesets what stands before a bracket and prints the bracket upright, spaces kept (WP-2221)", () => {
    // the two spellings `unnamed_label` writes, and a label with no symbol to give
    expect(typesetSpaceGroup("R-3m [unnamed in 2a,a+b,a+c]")).toEqual([
      { kind: "italic", text: "R" }, { kind: "bar", text: "3" }, { kind: "italic", text: "m" },
      { kind: "text", text: " [unnamed in 2a,a+b,a+c]" }]);
    expect(typesetSpaceGroup("P -1 [unnamed in this cell]")).toEqual([
      { kind: "italic", text: "P" }, { kind: "bar", text: "1" },
      { kind: "text", text: " [unnamed in this cell]" }]);
    expect(typesetSpaceGroup("R -3 m:R [unnamed in 2a,b,c]").slice(-2)).toEqual([
      { kind: "ext", text: ":R" }, { kind: "text", text: " [unnamed in 2a,b,c]" }]);
    // gemmi reads the PDB's H32 as R 3 2:H, so a label may carry it
    expect(typesetSpaceGroup("H32 [unnamed in this cell]")).toEqual([
      { kind: "italic", text: "H" }, { kind: "digit", text: "3" }, { kind: "digit", text: "2" },
      { kind: "text", text: " [unnamed in this cell]" }]);
    expect(typesetSpaceGroup("[unnamed in 2a,b,c]")).toEqual([
      { kind: "text", text: "[unnamed in 2a,b,c]" }]);
  });

  it("prints a group given as its number upright, never as a screw axis (WP-2221)", () => {
    for (const number of ["2", "62", "225"]) {
      expect(typesetSpaceGroup(number)).toEqual([{ kind: "text", text: number }]);
      // the label `Phase`'s refusal suggests for a list the number does not generate
      expect(typesetSpaceGroup(`${number} [unnamed in this cell]`)).toEqual([
        { kind: "text", text: number }, { kind: "text", text: " [unnamed in this cell]" }]);
    }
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

  it("reads a bracketed label's symbol the same written without its spaces (WP-2221)", () => {
    const symbols = CORPUS.space_groups.filter((s) => /\s/.test(s));
    expect(symbols.length).toBeGreaterThan(500);
    const differ = symbols.filter((s) => {
      const compact = typesetSpaceGroup(`${s.replace(/\s/g, "")} [x]`).slice(0, -1);
      return JSON.stringify(compact) !== JSON.stringify(typesetSpaceGroup(s));
    });
    // gemmi's names for seven shifted-origin settings, whose suffix it writes
    // onto the last axis; no bracketed label is built from one
    expect(differ).toEqual(["P 21212(a)", "C 2 2 21a)", "C 2 2 2a", "F 2 2 2a", "I 2 2 2a",
      "P 42 21 2a", "I 2 3a"]);
    expect(symbols.filter((s) => spaced(s) !== s)).toEqual([]);
  });

  it("never leaves two italic runs side by side", () => {
    const split = all.filter((s) => typesetSpaceGroup(s).some((t, i, ts) =>
      t.kind === "italic" && ts[i + 1]?.kind === "italic"));
    expect(split).toEqual([]);
  });
});
