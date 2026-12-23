/**
 * What a file's reader repaired or assumed, as short lines where the file is
 * chosen (Yue, 2026-12-23: the line in New project and the row in Report).
 *
 * A line names the thing and what happened to it: the parameter or atom of the
 * note's path, then the title of the code's help entry. The reader's whole
 * sentence stays in the fold below, and the term opens the explanation.
 */
import { resolve, type HelpCorpus } from "./help";

export interface ReadNote {
  level: string;
  code: string;
  message: string;
  where?: string[];
}

export interface NoteLine {
  code: string;
  level: string;
  text: string;
}

const SYMBOL: Record<string, string> = { alpha: "α", beta: "β", gamma: "γ" };

/** The thing a dot-path names: `b`, `β`, an atom by its label, or an
 *  instrument parameter by its help entry's title. */
function thing(path: string, structure: any, corpus: HelpCorpus | null): string {
  const atom = /^phases\.(\d+)\.atoms\.(\d+)/.exec(path);
  if (atom) return structure?.phases?.[+atom[1]]?.atoms?.[+atom[2]]?.label ?? "";
  if (path.startsWith("instrument.")) return resolve(corpus, `parameters:${path}`)?.title ?? "";
  const cell = /\.cell\.(\w+)$/.exec(path);
  return cell ? SYMBOL[cell[1]] ?? cell[1] : "";
}

const loud = (n: ReadNote) => n.level === "warning" || n.level === "error";

/** One line per warning or error code, naming everything it is about. A note
 *  at info stays in the fold. */
function lines(notes: ReadNote[], corpus: HelpCorpus | null,
               names: (n: ReadNote) => string[], most: number): NoteLine[] {
  const byCode = new Map<string, { level: string; names: Set<string> }>();
  for (const n of notes.filter(loud)) {
    const held = byCode.get(n.code) ?? { level: n.level, names: new Set<string>() };
    if (n.level === "error") held.level = "error";
    for (const name of names(n)) if (name) held.names.add(name);
    byCode.set(n.code, held);
  }
  return [...byCode].map(([code, { level, names: of }]) => {
    const title = resolve(corpus, `diagnostics:${code}`)?.title ?? code;
    if (!of.size) return { code, level, text: title };
    const all = [...of];
    const more = all.length - most;
    const said = more > 0 ? `${all.slice(0, most).join(", ")} and ${more} more` : all.join(", ");
    // an acronym keeps its capitals
    const rest = /^[A-Z](?![A-Z])/.test(title) ? title[0].toLowerCase() + title.slice(1) : title;
    return { code, level, text: `${said}: ${rest}` };
  });
}

/** One file's lines. `structure` is the one the notes' paths index. */
export function shortNotes(notes: readonly ReadNote[] | null | undefined,
                           corpus: HelpCorpus | null, structure: any = null): NoteLine[] {
  return lines([...(notes ?? [])], corpus, (n) => (n.where ?? []).map((w) => thing(w, structure, corpus)), 6);
}

/** Many files' lines: one per code, naming the files it came from. */
export function filesNotes(files: ReadonlyArray<{ filename: string; diagnostics?: ReadNote[] }>,
                           corpus: HelpCorpus | null): NoteLine[] {
  const of = new Map<ReadNote, string>();
  for (const f of files) for (const n of f.diagnostics ?? []) of.set(n, f.filename);
  return lines([...of.keys()], corpus, (n) => [of.get(n)!], 3);
}
