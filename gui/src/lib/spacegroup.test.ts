import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";
import { spaceGroupText, typesetSpaceGroup } from "./spacegroup";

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
    expect(typesetSpaceGroup("F m -3 m")).toEqual([
      { kind: "italic", text: "Fm" }, { kind: "bar", text: "3" }, { kind: "italic", text: "m" }]);
  });

  it("keeps an axes choice small after the symbol", () => {
    expect(typesetSpaceGroup("R -3 c:H").at(-1)).toEqual({ kind: "ext", text: ":H" });
  });

  it("draws one italic run per word when asked (WP-2250's question 1)", () => {
    expect(typesetSpaceGroup("F m -3 m", { mergeItalics: false })).toEqual([
      { kind: "italic", text: "F" }, { kind: "italic", text: "m" },
      { kind: "bar", text: "3" }, { kind: "italic", text: "m" }]);
  });

  it("returns nothing for an empty or missing symbol", () => {
    expect(typesetSpaceGroup("")).toEqual([]);
    expect(typesetSpaceGroup(undefined)).toEqual([]);
  });
});

// ---------------------------------------------------------------------------
// WP-2250: the two parsers became one. This is the kept function as it stood
// on c7fc24447, frozen, so its callers are held to their old tokens over every
// symbol the package spells. `SpaceGroup.svelte`, which drew the other parser's
// tokens, is held to its old markup in `gui/src/SpaceGroup.test.ts`. Delete
// both copies with the `mergeItalics` option once the maintainer rules.

type OldSgToken =
  | { kind: "italic"; text: string } | { kind: "digit"; text: string }
  | { kind: "bar"; text: string } | { kind: "screw"; text: string; sub: string }
  | { kind: "slash" } | { kind: "ext"; text: string };

function oldPiece(token: string): OldSgToken[] {
  if (/^-\d$/.test(token)) return [{ kind: "bar", text: token[1] }];
  if (/^\d\d$/.test(token)) return [{ kind: "screw", text: token[0], sub: token[1] }];
  if (/^\d$/.test(token)) return [{ kind: "digit", text: token }];
  return [{ kind: "italic", text: token }];
}

/** `lib/spacegroup.ts:typesetSpaceGroup` on c7fc24447. */
function oldTypesetSpaceGroup(symbol: string): OldSgToken[] {
  const [main, ext] = symbol.trim().split(":", 2);
  const out: OldSgToken[] = [];
  for (const word of main.split(/\s+/).filter(Boolean)) {
    word.split("/").forEach((part, index) => {
      if (index > 0) out.push({ kind: "slash" });
      if (part) out.push(...oldPiece(part));
    });
  }
  const merged: OldSgToken[] = [];
  for (const token of out) {
    const last = merged.at(-1);
    if (token.kind === "italic" && last?.kind === "italic") last.text += token.text;
    else merged.push({ ...token });
  }
  if (ext) merged.push({ kind: "ext", text: `:${ext}` });
  return merged;
}

const CORPUS: { space_groups: string[]; extinction_symbols: string[] } = JSON.parse(
  readFileSync(fileURLToPath(new URL(
    "../../../tests/data/gui/space_group_symbols.json", import.meta.url)), "utf8"));

/** Spellings no table entry has, which a stored or typed symbol may. */
const EDGES = ["", "  P 1  ", "P 1:", "R -3 c: H", " R -3 c :H ", "P 21/c", "Pbca", "P 1:2:3"];

describe("one typesetter for every caller (WP-2250)", () => {
  it("reads a corpus large enough to mean something", () => {
    expect(CORPUS.space_groups.length).toBeGreaterThan(1000);
    expect(CORPUS.extinction_symbols.length).toBeGreaterThan(200);
  });

  it("gives the Parameters headers the tokens they drew, symbol by symbol", () => {
    const differ = [...CORPUS.space_groups, ...EDGES].filter((s) =>
      JSON.stringify(typesetSpaceGroup(s)) !== JSON.stringify(oldTypesetSpaceGroup(s)));
    expect(differ).toEqual([]);
  });

  it("gives the Judge step its tokens, a word at a time", () => {
    const words = [...CORPUS.extinction_symbols, ...CORPUS.space_groups]
      .flatMap((s) => s.trim().split(/\s+/)).filter((w) => w !== "-");
    const differ = words.filter((w) =>
      JSON.stringify(typesetSpaceGroup(w)) !== JSON.stringify(oldTypesetSpaceGroup(w)));
    expect(differ).toEqual([]);
  });
});
