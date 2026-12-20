/**
 * What the window says when another program has a project (WP-2397): one
 * program saves to a project at a time, so a second window asks how to go on.
 * The facts are the server's (`GuiSession._writer_payload`).
 */

export interface InUseFacts {
  path: string;
  /** the project folder's name */
  name: string;
  /** `changed`: nobody has it now, and its files moved under this window */
  reason: "in_use" | "changed";
  /** the other program in words, such as "a rietx window on lab-mac" */
  who?: string;
  /** when it began, as a clock time, with the day where that is not today */
  since?: string;
  /** another rietx window; otherwise a script, for as long as its fit runs */
  window?: boolean;
  /** the other window's address, where it is on this computer */
  url?: string;
  /** false where this computer cannot tell whether it is still running */
  sure?: boolean;
  running?: boolean;
  can_take_over?: boolean;
}

/** Told when something the person did was refused because another program has
 *  the project (WP-2397). The window's own note of its layout is not theirs. */
export const refused: { inUse: ((facts: InUseFacts) => void) | null } = { inUse: null };

const bare = (name: string) => name.replace(/\.rex$/, "");
const capital = (words: string) => words.charAt(0).toUpperCase() + words.slice(1);

/** The dialog's heading. `stopped`: this window had the project and lost it. */
export function inUseTitle(f: InUseFacts, stopped: boolean): string {
  const name = bare(f.name);
  if (f.reason === "changed") return `${name} was changed outside this window`;
  if (!f.window) return f.sure ? `A script is refining ${name}` : `${name} is in use`;
  if (stopped) return `Another window took over ${name}`;
  return f.sure ? `${name} is open in another window` : `${name} is in use`;
}

/** The sentences under it, one fact each. */
export function inUseText(f: InUseFacts, stopped: boolean): string[] {
  if (f.reason === "changed")
    return ["Another program saved to it, so this window no longer does.",
            "Open it again to go on from its last step."];
  const out: string[] = [];
  if (!f.sure)
    out.push(`${capital(f.who ?? "")} has had it open since ${f.since}.`,
             "This computer cannot tell whether it is still open there. "
             + "Take over only if it is closed.");
  else if (!f.window)
    out.push(`${capital(f.who ?? "")} began at ${f.since}.`,
             "You can open the project when it finishes.");
  else if (stopped) out.push(`It has had the project since ${f.since}.`,
                             "This window no longer saves to it.");
  else out.push(`It has been open there since ${f.since}.`,
                "Only one window at a time can save to a project.");
  if (f.window && f.running) out.push("A refinement is running there.");
  return out;
}
