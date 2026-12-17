/**
 * The value popover's `=` (WP-2378 row 94): the text a tied value opens as,
 * and the names a formula may use for a parameter.
 *
 * The server reads a typed formula (`src/rietx/gui/formula.py`), so this
 * module never parses one. It writes a stored tie back as the formula a
 * person would type, in names that formula reader resolves to the same
 * paths: a user variable by its bare name, an atom's field as `Label.field`
 * where the label is unique, a path in the only phase without its
 * `phases.0.` prefix, and anything else as its full path.
 */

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
}

const ATOM = /^phases\.(\d+)\.atoms\.(\d+)\.(.+)$/;
/** one word as the server's formula reader takes it */
const NAME = /^[A-Za-z_][A-Za-z0-9_]*$/;

/** The shortest name the server's formula reader takes back to `path`. */
export function formulaName(path: string, ctx: NameContext): string {
  if (path.startsWith("vars.")) return path.slice(5);
  const m = ATOM.exec(path);
  if (m) {
    const label = ctx.labels[Number(m[1])]?.[Number(m[2])];
    const count = ctx.labels.flat().filter((l) => l === label).length;
    const short = `${label}.${m[3]}`;
    // a label the reader cannot take as a name (`O1'`, `Ca-2`) keeps the path
    if (label && count === 1 && NAME.test(label) && !ctx.variables.has(short)) return short;
  }
  if (ctx.labels.length === 1 && path.startsWith("phases.0.")) {
    const short = path.slice(9);
    // a bare word that is also a variable's name would read as the variable
    if (!ctx.variables.has(short)) return short;
  }
  return path;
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
