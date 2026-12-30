/** The command palette's data and its ranking — the actions live in the shell.
 *
 * Every command carries an **echo**: the Python call it is a button for.  That
 * is the GUI's teaching device rather than decoration — this package is
 * API-first, the console already prints what each control did (WP-1010), and a
 * user who learns `ref.set_vary("phases.*.cell.*", True)` from the palette can
 * leave the browser without leaving the package.
 *
 * Ranking is a subsequence match, not a substring one, so `sv` finds "set vary"
 * — but the *score* prefers a contiguous prefix, so typing `run` puts "Run" above
 * "Run this stage" instead of ordering by whatever the array happened to hold.
 */

export interface Command {
  id: string;
  label: string;
  /** the Python call this command is a button for */
  echo: string;
  /** the single-key shortcut, if it has one */
  key?: string;
  /** true when the command cannot run right now (a run in flight, no project) */
  disabled?: boolean;
  run: () => void;
}

/** Score a command against a query: lower is better, `null` when it does not match. */
export function score(label: string, query: string): number | null {
  // a keyboard types a hyphen where a name has a dash (March–Dollase)
  const text = label.toLowerCase().replace(/–/g, "-");
  const want = query.trim().toLowerCase().replace(/–/g, "-");
  if (!want) return 0;
  const at = text.indexOf(want);
  if (at >= 0) return at;                       // contiguous: rank by how early
  let i = 0;
  let spread = 0;
  for (const ch of want) {
    const next = text.indexOf(ch, i);
    if (next < 0) return null;
    spread += next - i;
    i = next + 1;
  }
  return 1000 + spread;                          // subsequence: always after
}

/** The commands matching `query`, best first, disabled ones last.
 *
 * Disabled commands are *shown*: "Cancel" greyed out while nothing runs is how
 * a user learns the shortcut exists, and hiding it would make the palette's
 * contents depend on state in a way nobody can memorise. */
export function rank(commands: readonly Command[], query: string): Command[] {
  return commands
    .map((command, index) => ({ command, index, s: score(command.label, query) }))
    .filter((entry) => entry.s !== null)
    .sort((a, b) =>
      Number(a.command.disabled ?? false) - Number(b.command.disabled ?? false) ||
      (a.s as number) - (b.s as number) ||
      a.index - b.index)
    .map((entry) => entry.command);
}

/**
 * Whether a single-letter shortcut should fire for this event.
 *
 * False while a text field has focus (`f` belongs to the filter box being typed
 * into, not to "free the selection") and false under any modifier, which is
 * where the browser's own bindings live.
 */
export function isShortcutTarget(event: KeyboardEvent): boolean {
  if (event.metaKey || event.ctrlKey || event.altKey) return false;
  const target = event.target as HTMLElement | null;
  if (!target) return true;
  if (target.isContentEditable) return false;
  return !/^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName);
}

/** One row of a menu, as both menu modules spell it. */
export type MenuRow = { id: string; label: string; key?: string; disabled?: boolean;
                        sub?: readonly (MenuRow | "-")[] };

/**
 * A menu's rows as palette commands (WP-2214 row 242: the palette holds every
 * command, the menus' entries among them, as VS Code's palette does). Each
 * leaf becomes a command named `prefix: label`, the palette's own grammar
 * ("Workflow: Series"); a submenu's leaf is named under its parent's label,
 * `File: Export › CIF…`. Separators and a second row with an id already taken
 * drop, so a row both of a panel's menus hold is listed once. `run` gets the
 * row's id, the one its menu's own handler takes.
 */
export function menuCommands(prefix: string, rows: readonly (MenuRow | "-")[],
                             run: (id: string) => void, echo = ""): Command[] {
  const out: Command[] = [];
  const seen = new Set<string>();
  const walk = (entries: readonly (MenuRow | "-")[], path: string, blocked: boolean) => {
    for (const row of entries) {
      if (row === "-") continue;
      const label = path ? `${path} › ${row.label}` : row.label;
      if (row.sub) {
        walk(row.sub, label, blocked || !!row.disabled);
        continue;
      }
      if (seen.has(row.id)) continue;
      seen.add(row.id);
      out.push({ id: `${prefix}:${row.id}`, label: `${prefix}: ${label}`, echo, key: row.key,
                 disabled: blocked || !!row.disabled, run: () => run(row.id) });
    }
  };
  walk(rows, "", false);
  return out;
}
