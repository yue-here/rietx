/**
 * How a dot-path names an atom: the one place the page spells it and reads it
 * back (`rietx._atom_paths` is the server's; WP-2140).
 *
 * `phases.0.atoms.O1.biso` names an atom by its label, which is unique in its
 * phase and never all digits.  Where a phase's list is needed as an index (the
 * whole-model edits), {@link atomIndex} turns the label into one.
 */

/** An atom's segment, as regex text. */
export const SEGMENT = "[A-Za-z0-9_]+";

const ATOM = new RegExp(`^(phases\\.(\\d+)\\.atoms\\.(${SEGMENT}))(?:\\.(.+))?$`);

export interface AtomPath {
  /** `phases.0.atoms.O1` */
  base: string;
  phase: number;
  label: string;
  /** what follows the atom, "" for the atom itself */
  rest: string;
}

/** `path` taken apart, or null where it names no atom. */
export function splitAtom(path: string): AtomPath | null {
  const m = ATOM.exec(path);
  return m && { base: m[1], phase: Number(m[2]), label: m[3], rest: m[4] ?? "" };
}

export function atomBase(phase: number, label: string): string {
  return `phases.${phase}.atoms.${label}`;
}

/** The atom's place in its phase's list, or -1. */
export function atomIndex(atoms: readonly { label: string }[] | undefined, label: string): number {
  return (atoms ?? []).findIndex((a) => a.label === label);
}

/** The atom object a path names in `structure`, or undefined. */
export function atomAt(structure: any, path: string): any {
  const at = splitAtom(path);
  return at ? structure?.phases?.[at.phase]?.atoms?.find((a: any) => a.label === at.label) : undefined;
}
