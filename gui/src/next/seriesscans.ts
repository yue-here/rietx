/** Scans of one file as series members (WP-2243 Q12). DOM-free. */
import type { SeriesPattern } from "../lib/series";

/** One scan as the server lists it (`gui/imports.py:scan_facts`). */
export interface ScanFacts {
  index: number;
  label: string;
  n_points: number;
  two_theta_range: [number, number];
  temperature_k: number | null;
  axis: string | null;
}

const stem = (name: string) => name.replace(/\.[^.]+$/, "");

/** The reader whose scans are files of their own, named by their labels. */
const ARCHIVE = "zip_collection";

/** The chosen scans as members, each read with its own `scan`. A scan is
 *  named by its file and place, since its label spells a range too long for a
 *  list; an archive's scan is a file, so it keeps its own name. The server's
 *  answer fills in what its read of each scan finds. */
export function scanMembers(
  preview: { upload: string; filename: string; format: { name: string };
             reader_options?: Record<string, string> },
  chosen: readonly ScanFacts[],
): SeriesPattern[] {
  return chosen.map((s) => ({
    upload: preview.upload, filename: preview.filename,
    label: preview.format.name === ARCHIVE ? stem(s.label)
      : `${stem(preview.filename)} scan ${s.index + 1}`,
    x: null, reader: preview.format.name,
    reader_options: { ...(preview.reader_options ?? {}), scan: String(s.index) },
    n_points: s.n_points, two_theta_range: s.two_theta_range, has_sigma: false,
  }));
}

/** What the File column says: the file, and which of its scans a member is. */
export function fileText(p: SeriesPattern): string {
  const scan = p.reader_options?.scan;
  if (scan === undefined) return p.filename;
  return p.reader === ARCHIVE ? p.label : `${p.filename}, scan ${Number(scan) + 1}`;
}

/** What the σ column says (row 178): whether the file carries its own esds
 *  or the fit falls back on Poisson's √max(y, 1), in today's page's words.
 *  The weights are a correctness property invisible once a file is read. */
export function sigmaText(p: Pick<SeriesPattern, "has_sigma">): string {
  return p.has_sigma ? "file" : "Poisson";
}
