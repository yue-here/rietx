/**
 * The Change space group dialog's search (the maintainer's ruling of
 * 2026-12-17: "a selector of some sort that can look through for a space
 * group number or symbol", with the crystal system beside it).
 *
 * The rows are `GET /api/spacegroups`, gemmi's own table, so nothing here
 * knows a space group. A number narrows by its leading digits; anything else
 * is a symbol fragment, matched with spaces and case ignored against both the
 * full symbol (`P 1 21/c 1`) and the short one a person types (`P21/c`).
 */

export interface SpaceGroupRow {
  number: number;
  /** gemmi's canonical symbol, what a change stores: `F d -3 m:2` */
  xhm: string;
  /** the short symbol: `P21/c` */
  short: string;
  /** the crystal system in gemmi's words */
  system: string;
  /** an origin choice or a choice of axes, or "" */
  setting: string;
}

const squash = (text: string) => text.toLowerCase().replace(/[\s_]+/g, "");

/** The rows a query keeps, best first: an exact number or symbol, then a
 *  symbol that starts with the query, then one that holds it, each in the
 *  table's own order (by number, settings together). An empty query keeps
 *  every row. */
export function matchGroups(rows: readonly SpaceGroupRow[], query: string): SpaceGroupRow[] {
  const q = query.trim();
  if (!q) return [...rows];
  if (/^\d+$/.test(q)) {
    const exact = rows.filter((r) => String(r.number) === q);
    return [...exact, ...rows.filter((r) => String(r.number) !== q && String(r.number).startsWith(q))];
  }
  const n = squash(q);
  const rank = (r: SpaceGroupRow): number => {
    const names = [squash(r.xhm), squash(r.xhm.split(":")[0]), squash(r.short)];
    if (names.includes(n)) return 0;
    if (names.some((x) => x.startsWith(n))) return 1;
    if (names.some((x) => x.includes(n))) return 2;
    return 3;
  };
  const ranked = rows.map((r, i) => ({ r, i, k: rank(r) })).filter((x) => x.k < 3);
  ranked.sort((a, b) => a.k - b.k || a.i - b.i);
  return ranked.map((x) => x.r);
}

/** The rows a query names outright: the one setting whose full symbol it is
 *  (`F d -3 m:2`), or else every row whose number, bare symbol or short
 *  symbol it is. More than one row means the text leaves the setting open,
 *  so the dialog asks for a pick instead of letting gemmi choose (design
 *  Rule 1). None means the text is not in the table, and the server judges
 *  it. */
export function namedRows(rows: readonly SpaceGroupRow[], query: string): SpaceGroupRow[] {
  const q = query.trim();
  if (!q) return [];
  if (/^\d+$/.test(q)) return rows.filter((r) => String(r.number) === q);
  const n = squash(q);
  const full = rows.filter((r) => squash(r.xhm) === n);
  if (full.length) return full;
  return rows.filter((r) => squash(r.xhm.split(":")[0]) === n || squash(r.short) === n);
}
