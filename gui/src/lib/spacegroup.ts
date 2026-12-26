/**
 * A Hermann-Mauguin symbol typeset as crystallographers print it (WP-2126).
 *
 * Ruled 2026-11-06 and 2026-11-07: space groups are typeset, in a serif face,
 * with no comma and no spaces — `P6₃/m`, `Fm3̄m`, `I2₁3`. A letter is italic, a
 * `-d` rotoinversion is the digit under an overbar, and a two-digit token is a
 * screw axis, the second digit a subscript. An origin or axes choice after `:`
 * (`R -3 c:H`) is kept, small, after the symbol. Adjacent letters are one
 * italic run, as print sets a word (the maintainer, 2026-12-03, WP-2250
 * question 1). A lone `-` is an extinction symbol's empty position, drawn as an
 * en dash.
 *
 * A phase may carry a label no table spells (WP-2221). `R-3m [unnamed in
 * 2a,a+b,a+c]` names a group given by its operations: the part before the
 * bracket is typeset, and the bracket follows upright with its spaces. That
 * part may be written without spaces, which `spaced` puts back. A group given
 * as its number (`62`) is upright digits, never a screw axis.
 *
 * The output is tokens, so `SpaceGroup.svelte` renders them with elements and
 * the function stays testable without a DOM. Every typeset symbol in the GUI
 * comes from here, through that component (WP-2250).
 */
export type SgToken =
  | { kind: "italic"; text: string }
  | { kind: "digit"; text: string }
  | { kind: "bar"; text: string }
  | { kind: "screw"; text: string; sub: string }
  | { kind: "slash" }
  | { kind: "dash" }
  | { kind: "text"; text: string }
  | { kind: "ext"; text: string };

function piece(token: string): SgToken[] {
  if (token === "-") return [{ kind: "dash" }];
  if (/^-\d$/.test(token)) return [{ kind: "bar", text: token[1] }];
  if (/^\d\d$/.test(token)) return [{ kind: "screw", text: token[0], sub: token[1] }];
  if (/^\d$/.test(token)) return [{ kind: "digit", text: token }];
  // anything else is letters (and the odd digit run a setting symbol carries),
  // italic as a whole so adjacent letters of one word stay one run
  return [{ kind: "italic", text: token }];
}

/**
 * The digit runs a left-to-right reading splits wrongly in a symbol written
 * without spaces: it takes `43` of `P432` for a screw axis. The table is
 * complete over gemmi's symbols, which `spacegroup.test.ts` checks.
 */
const RUNS: Record<string, string> = {
  "121": "1 2 1", "211": "2 1 1", "312": "3 1 2", "321": "3 2 1",
  "422": "4 2 2", "432": "4 3 2", "622": "6 2 2", "3121": "31 2 1",
  "3221": "32 2 1", "4132": "41 3 2", "4212": "4 21 2", "4221": "4 2 21",
  "4232": "42 3 2", "4332": "43 3 2",
};

/** `R-3m` as `R -3 m`: a symbol written without spaces, with them put back. */
export function spaced(symbol: string): string {
  if (/\s/.test(symbol)) return symbol;
  const [main, ext] = symbol.split(":", 2);
  const out = main.replace(/-\d|\d+|[A-Za-z]/g, (piece, at: number) => {
    if (!/^\d\d/.test(piece)) return `${piece} `;
    const next = main[at + piece.length] ?? "";
    const lone = (piece === "32" && /^[RH]/.test(main))   // R 3 2 (H32 to the PDB), never a 3_2 axis
      || (piece === "31" && /[a-z]/.test(next));       // P 3 1 m
    const run = lone ? piece.split("").join(" ")
      : (next !== "/" && RUNS[piece])                  // P 1 21/c 1
        || piece.replace(/21|3[12]|4[123]|6[1-5]|\d/g, "$& ").trim();
    return `${run} `;
  });
  return out.replace(/ ?\/ ?/g, "/").trim() + (ext === undefined ? "" : `:${ext}`);
}

export function typesetSpaceGroup(symbol: string | null | undefined): SgToken[] {
  const label = (symbol ?? "").trim();
  // the bracket form is `crystallography.symmetry.split_group_label`'s
  const bracket = /^(.*?)\s*(\[[^\]]+\])$/.exec(label);
  if (bracket) {
    const head = typesetHead(bracket[1], spaced);
    return [...head, { kind: "text", text: (head.length ? " " : "") + bracket[2] }];
  }
  return typesetHead(label);
}

/** What stands before any bracket: a group's number upright, or its symbol. */
function typesetHead(head: string, respell = (s: string) => s): SgToken[] {
  if (/^\d+$/.test(head)) return [{ kind: "text", text: head }];
  return typesetSymbol(respell(head));
}

function typesetSymbol(symbol: string): SgToken[] {
  const [main, ext] = symbol.split(":", 2);
  const out: SgToken[] = [];
  for (const word of main.split(/\s+/).filter(Boolean)) {
    word.split("/").forEach((part, index) => {
      if (index > 0) out.push({ kind: "slash" });
      if (part) out.push(...piece(part));
    });
  }
  // merge adjacent italics, as `</i><i>` would be in print
  const merged: SgToken[] = [];
  for (const token of out) {
    const last = merged.at(-1);
    if (token.kind === "italic" && last?.kind === "italic") last.text += token.text;
    else merged.push({ ...token });
  }
  if (ext?.trim()) merged.push({ kind: "ext", text: `:${ext.trim()}` });
  return merged;
}

/** The plain-text reading of the typeset symbol, for an accessible name and a
 *  copy: `P6_3/m`, `Fm-3m`. */
export function spaceGroupText(symbol: string): string {
  return typesetSpaceGroup(symbol).map((t) => {
    if (t.kind === "slash") return "/";
    if (t.kind === "dash") return "-";
    if (t.kind === "bar") return `-${t.text}`;
    if (t.kind === "screw") return `${t.text}_${t.sub}`;
    return t.text;
  }).join("");
}
