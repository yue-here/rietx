/**
 * What a file's reader repaired or assumed, as short lines beside the import.
 *
 * A line names the thing and what happened to it: the last word of the note's
 * path, then the title of the code's help entry. The reader's whole sentence
 * stays in the fold below, and the term opens the explanation.
 */
import { resolve, type HelpCorpus } from "./help";

export interface ReadNote {
  level: string;
  code: string;
  message: string;
  where?: string[];
}

/** PROTOTYPE ONLY, for the review page's pictures: where a structure file's
 *  notes show. "a" at the import, "b" in Report, "c" both, else neither. */
export function notesAt(): { atImport: boolean; inReport: boolean } {
  const pick = globalThis.localStorage?.getItem("rx-import-notes") ?? "c";
  return { atImport: pick === "a" || pick === "c", inReport: pick === "b" || pick === "c" };
}

const SYMBOL: Record<string, string> = { alpha: "α", beta: "β", gamma: "γ" };

/** The thing a dot-path names: `b`, `β`, or an atom by its label. */
function thing(path: string, structure: any): string {
  const atom = /^phases\.(\d+)\.atoms\.(\d+)/.exec(path);
  if (atom) return structure?.phases?.[+atom[1]]?.atoms?.[+atom[2]]?.label ?? "";
  const cell = /\.cell\.(\w+)$/.exec(path);
  return cell ? SYMBOL[cell[1]] ?? cell[1] : "";
}

/** Each warning or error as its short line; a note at info stays in the fold. */
export function shortNotes(
  notes: readonly ReadNote[] | null | undefined,
  corpus: HelpCorpus | null,
  structure: any = null,
): Array<{ code: string; level: string; text: string }> {
  return (notes ?? [])
    .filter((n) => n.level === "warning" || n.level === "error")
    .map((n) => {
      const title = resolve(corpus, `diagnostics:${n.code}`)?.title ?? n.code;
      const names = [...new Set((n.where ?? []).map((w) => thing(w, structure)).filter(Boolean))];
      const text = names.length
        ? `${names.join(", ")}: ${title.charAt(0).toLowerCase()}${title.slice(1)}` : title;
      return { code: n.code, level: n.level, text };
    });
}
