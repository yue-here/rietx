/**
 * The value popover's `=` (WP-2378 row 94): the text a tied value opens as,
 * and the names a formula may use for a parameter.
 *
 * The server reads a typed formula (`src/rietx/gui/formula.py`), so this
 * module never parses one. It writes a stored tie back as the formula a
 * person would type, in names that formula reader resolves to the same
 * paths: a user variable by its bare name, an atom's field as `Label.field`
 * where the label is unique, a path in the only phase without its
 * `phases.0.` prefix, an instrument path without its `instrument.` prefix
 * where the reader takes the short name back to it, and anything else as
 * its full path.
 */

import { plainFigures, powerText, wantsSci } from "../lib/numslot";
import { atomBase, splitAtom } from "../lib/atompath";

export interface TieLike {
  terms?: readonly (readonly [string, number])[] | null;
  const?: number | null;
  expression?: string | null;
}

export interface NameContext {
  /** atom labels per phase, in table order */
  labels: readonly (readonly string[])[];
  /** the user variables' bare names, pending ones included */
  variables: ReadonlySet<string>;
  /** the table's paths; without them an instrument path keeps its prefix,
   *  since only they show the reader takes the short name back */
  known?: ReadonlySet<string>;
}

/** one word as the server's formula reader takes it */
const NAME = /^[A-Za-z_][A-Za-z0-9_]*$/;

/** The shortest name the server's formula reader takes back to `path`. */
export function formulaName(path: string, ctx: NameContext): string {
  if (path.startsWith("vars.")) return path.slice(5);
  const at = splitAtom(path);
  if (at?.rest && ctx.labels[at.phase]?.includes(at.label)) {
    const label = at.label;
    const count = ctx.labels.flat().filter((l) => l === label).length;
    const short = `${label}.${at.rest}`;
    // a label the reader cannot take as a name (`O1'`, `Ca-2`) keeps the path
    if (count === 1 && NAME.test(label) && !ctx.variables.has(short)) return short;
  }
  if (ctx.labels.length === 1 && path.startsWith("phases.0.")) {
    const short = path.slice(9);
    // a bare word that is also a variable's name would read as the variable
    if (!ctx.variables.has(short)) return short;
  }
  // `geometry.sample_displacement` for `instrument.geometry.sample_displacement`,
  // the name the reader already takes, wherever it resolves back to this
  // path (Yue, 2026-12-18, "go on all", on the round-3 question of item 54)
  if (ctx.known && path.startsWith("instrument.")) {
    const short = path.slice(11);
    if (resolveName(short, { ...ctx, known: ctx.known }) === path) return short;
  }
  return path;
}

/** The linear formulas a person could type for `path`, named as this
 *  project names its atoms: `2*Ca1.biso`, `(Ca1.biso + Ca2.biso)/2` and
 *  `1 - Ca1.occ`, on other atoms of the same phase where the value is an
 *  atom's, else on the first atoms. A formula linear in its names may name
 *  parameters, which a hint that said "a straight sum" hid (the maintainer
 *  asked whether a Biso could be twice another, 2026-12-17). The sum shows
 *  that two parameters may be named at once (his round-3 question,
 *  2026-12-18), and is left out where the phase has one other atom.
 *  `null` where the project has no atom to name. */
export function formulaExamples(path: string, ctx: NameContext): string[] | null {
  const at = splitAtom(path);
  const phase = at ? at.phase : ctx.labels.findIndex((p) => p.length > 0);
  if (phase < 0 || !ctx.labels[phase]?.length) return null;
  const others = ctx.labels[phase].filter((l) => l !== at?.label);
  if (!others.length) return null;
  const name = (label: string, field: string) => formulaName(`${atomBase(phase, label)}.${field}`, ctx);
  const [a, b] = others;
  return [`2*${name(a, "biso")}`,
          ...(b === undefined ? [] : [`(${name(a, "biso")} + ${name(b, "biso")})/2`]),
          `1 - ${name(a, "occ")}`];
}

/** A number as a formula writes it: short, and never `1e-7` for a tidy one. */
function num(value: number): string {
  return String(Number(value.toPrecision(10)));
}

/** A stored tie as the formula that declares it, `=` first. */
export function tieFormula(tie: TieLike, ctx: NameContext): string {
  if (tie.expression) return `= ${tie.expression}`;
  const k = tie.const ?? 0;
  let out = k !== 0 ? num(k) : "";
  for (const [path, c] of tie.terms ?? []) {
    const size = Math.abs(c);
    const name = formulaName(path, ctx);
    const term = size === 1 ? name : `${num(size)}*${name}`;
    if (!out) out = c < 0 ? `-${term}` : term;
    else out += c < 0 ? ` - ${term}` : ` + ${term}`;
  }
  return `= ${out || "0"}`;
}

/** Whether the editor's text is a formula rather than a number. */
export function isFormula(text: string): boolean {
  return text.trimStart().startsWith("=");
}

/** A user variable's name, as `add_variable` takes it: one identifier,
 *  letters, digits and _, not starting with a digit. Empty when it is
 *  fine, else the sentence that says why not. */
export function variableNameProblem(name: string, taken: ReadonlySet<string>): string {
  if (!name) return "Give the variable a name.";
  if (!/^[A-Za-z_][A-Za-z0-9_]*$/.test(name)) {
    return `${name} is not a name. Use letters, digits and _, starting with a letter.`;
  }
  if (taken.has(name)) return `${name} already exists.`;
  return "";
}

// ---------------------------------------------------------------- the editor
// The rest of the prototype's formula editor (round 10 and 10b, 2026-11-08):
// the name list while typing, a click on a value inserting its name, the
// outlines on the values a formula names, and who follows whom. The server
// still reads every formula; these only help a person write one.

/** What the names in a formula can mean here: the table's paths, the atom
 *  labels and the user variables. */
export interface ResolveContext extends NameContext {
  known: ReadonlySet<string>;
}

/** A word as a formula writes a name, dotted segments allowed, as the
 *  server's reader finds them (`gui/formula.py`'s `_NAME`). */
const WORD = /(?<![\w.])[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+)*/g;

/** The path `name` means, as the server's reader resolves it, or null.
 *  The order is the reader's: a user variable, a full path, a path in the
 *  only phase, a path in the instrument, an atom's label and a field (the
 *  label matched exactly, else without case where that is unique; a label
 *  in two phases means nothing here). */
export function resolveName(name: string, ctx: ResolveContext): string | null {
  if (ctx.variables.has(name)) return `vars.${name}`;
  if (ctx.known.has(name)) return name;
  if (ctx.labels.length === 1 && ctx.known.has(`phases.0.${name}`)) return `phases.0.${name}`;
  if (ctx.known.has(`instrument.${name}`)) return `instrument.${name}`;
  const dot = name.indexOf(".");
  if (dot < 0) return null;
  const label = name.slice(0, dot);
  const rest = name.slice(dot + 1);
  const all = ctx.labels.flat();
  let want = all.includes(label) ? label : null;
  if (want === null) {
    const folded = [...new Set(all.filter((l) => l.toLowerCase() === label.toLowerCase()))];
    want = folded.length === 1 ? folded[0] : null;
  }
  if (want === null) return null;
  const hits: string[] = [];
  ctx.labels.forEach((labels, i) => labels.forEach((l) => {
    const path = `${atomBase(i, l)}.${rest}`;
    if (l === want && ctx.known.has(path)) hits.push(path);
  }));
  return hits.length === 1 ? hits[0] : null;
}

/** The paths a typed formula names, for the outlines on their values. A
 *  name followed by `(` is a function's. */
export function namedPaths(text: string, ctx: ResolveContext): Set<string> {
  const out = new Set<string>();
  if (!isFormula(text)) return out;
  for (const m of text.matchAll(WORD)) {
    if (text.slice(m.index! + m[0].length).trimStart().startsWith("(")) continue;
    const path = resolveName(m[0], ctx);
    if (path) out.add(path);
  }
  return out;
}

/** The paths a stored tie reads: a linear tie's terms, a formula tie's
 *  user variables. */
export function tieSources(tie: TieLike, variables: ReadonlySet<string>): Set<string> {
  const out = new Set<string>((tie.terms ?? []).map(([path]) => path));
  for (const m of (tie.expression ?? "").matchAll(WORD)) {
    if (variables.has(m[0])) out.add(`vars.${m[0]}`);
  }
  return out;
}

/** The name being typed at the caret: where it starts, and its text. */
export function fragmentAt(text: string, caret: number): { start: number; fragment: string } {
  const m = /[A-Za-z_][\w.]*$/.exec(text.slice(0, caret));
  return m ? { start: caret - m[0].length, fragment: m[0] } : { start: caret, fragment: "" };
}

/** One entry of the name list: what Tab inserts, what it is, its value. */
export interface Candidate {
  insert: string;
  what: string;
  value: number | null;
}

/** The name list for the text at the caret, as Excel's Formula
 *  AutoComplete and Google Sheets' list do (the prototype, round 10b).
 *  Right after the `=` the whole list shows, so a person who does not know
 *  the names can browse them. Mid-formula it waits for a letter, so it
 *  does not cover the values a person points at. Names starting with what
 *  is typed come first, then those containing it, in the name or in what
 *  it is. A list that holds only what is already typed is no list. */
export function nameList(text: string, caret: number, all: readonly Candidate[]): Candidate[] {
  const { start, fragment } = fragmentAt(text, caret);
  if (!fragment && !/^\s*=\s*$/.test(text.slice(0, start))) return [];
  if (!fragment) return [...all];
  const q = fragment.toLowerCase();
  // a name typed whole comes first, so Enter commits it rather than
  // swapping it for a longer name that starts the same way
  const starts = all.filter((c) => c.insert.toLowerCase().startsWith(q));
  const first = [...starts.filter((c) => c.insert === fragment),
                 ...starts.filter((c) => c.insert !== fragment)];
  const rest = all.filter((c) => !c.insert.toLowerCase().startsWith(q)
    && (c.insert.toLowerCase().includes(q) || c.what.toLowerCase().includes(q)));
  const list = [...first, ...rest];
  return list.length === 1 && list[0].insert === fragment ? [] : list;
}

/** `name` in place of the name being typed at the caret: the new text and
 *  where the caret lands. */
export function insertName(text: string, caret: number, name: string): { text: string; caret: number } {
  const { start } = fragmentAt(text, caret);
  return { text: text.slice(0, start) + name + text.slice(caret), caret: start + name.length };
}

/** A candidate's value as the list prints it: a hint beside a name (the
 *  prototype's list), at four significant figures and by the person's
 *  Numbers choice, `5.007×10⁻⁴` or under Plain `0.0005007`. */
export function hintValue(value: number | null): string {
  if (value === null || !Number.isFinite(value)) return "";
  if (!wantsSci(value)) return plainFigures(value, 4).replace("-", "\u2212");
  let exp = Math.floor(Math.log10(Math.abs(value)));
  let mant = plainFigures(value / 10 ** exp, 4);
  if (Math.abs(Number(mant)) >= 10) {
    exp += 1;               // 9.99996e-4 rounds to 10.00: renormalise once
    mant = plainFigures(value / 10 ** exp, 4);
  }
  return `${mant.replace("-", "\u2212")}${powerText(exp)}`;
}

/** The user variable a parameter becomes under "Make … a user variable":
 *  its formula name with `_` for each character a variable's name cannot
 *  hold, and `_` added until no name has it. */
export function variableFor(name: string, taken: ReadonlySet<string>,
                            reserved: ReadonlySet<string>): string {
  let out = name.replace(/\W/g, "_");
  if (/^\d/.test(out)) out = `_${out}`;
  while (taken.has(out) || reserved.has(out)) out += "_";
  return out;
}

/** `text` with each atom named by the label it is about to take, `labels`
 *  (atom path to typed label), written in the name it has now. A rename
 *  waits for Apply, and the server reads a formula in the stored names. A
 *  word that already means something here keeps that meaning. */
export function storedNames(text: string, labels: ReadonlyMap<string, string>,
                            ctx: ResolveContext): string {
  if (!labels.size || !isFormula(text)) return text;
  const was = new Map<string, string>();
  for (const path of ctx.known) {
    const at = splitAtom(path);
    const label = at && labels.get(at.base);
    if (label) was.set(`${atomBase(at.phase, label)}.${at.rest}`, path);
  }
  const next: ResolveContext = {
    labels: ctx.labels.map((phase, i) => phase.map((l) => labels.get(atomBase(i, l)) ?? l)),
    variables: ctx.variables,
    known: new Set([...ctx.known, ...was.keys()]),
  };
  return text.replace(WORD, (word, offset: number) => {
    if (text.slice(offset + word.length).trimStart().startsWith("(")) return word;
    if (resolveName(word, ctx)) return word;
    const path = was.get(resolveName(word, next) ?? "");
    return path ? formulaName(path, ctx) : word;
  });
}

/** Every name in a formula that means `path` here, however it was typed
 *  (the full path, a label without case, the instrument's short name),
 *  written as `other`. A name followed by `(` is a function's. */
export function renamePath(text: string, path: string, other: string,
                           ctx: ResolveContext): string {
  return text.replace(WORD, (word, offset: number) =>
    text.slice(offset + word.length).trimStart().startsWith("(")
      || resolveName(word, ctx) !== path ? word : other);
}
