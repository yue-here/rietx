/** Every shortcut of the window, written once (WP-2410): the tooltips, the
 * palette and the `?` list read it, so no two can name different keys. The
 * handlers are `next/Frame.svelte`'s `keydown` and each layer's own Esc.
 */
export const KEYS = {
  graphs: "mod+1",
  model: "mod+2",
  console: "mod+J",
  stop: "mod+.",
  refine: "mod+Enter",
  refineLetter: "r",
  open: "mod+O",
  copy: "mod+shift+S",
  settings: "mod+,",
  palette: "mod+K",
  undo: "mod+Z",
  redo: "mod+shift+Z",
  stage: ".",
  filter: "/",
  free: "f",
  fix: "x",
  keys: "?",
  enter: "Enter",
  close: "Esc",
} as const;
export type KeyId = keyof typeof KEYS;

/** The modifier a shortcut is written with on this platform. */
export function modifier(platform: string): string {
  return /Mac|iPhone|iPad/.test(platform) ? "⌘" : "Ctrl+";
}

const platform = () => (typeof navigator === "undefined" ? "" : navigator.platform ?? "");

/** A shortcut as this platform writes it: `⇧⌘Z` on a Mac, `Ctrl+Shift+Z` elsewhere. */
export function keyText(id: KeyId, on: string = platform()): string {
  const mod = modifier(on);
  const parts = KEYS[id].split("+");
  const key = parts.at(-1)!;
  const shift = parts.includes("shift");
  if (!parts.includes("mod")) return key;
  return mod === "⌘" ? `${shift ? "⇧" : ""}⌘${key}` : `${mod}${shift ? "Shift+" : ""}${key}`;
}

/** A tooltip: what a click does, then its shortcut on the last line. */
export function tip(words: string, ...ids: KeyId[]): string {
  return ids.length ? `${words}\n${ids.map((id) => keyText(id)).join(" or ")}` : words;
}

const ONE = /^(?:(?:⇧?⌘|⌥|Ctrl\+(?:Shift\+)?)(?:[^\s⌘]|Enter)|Enter|Esc|[a-z/?.]|[↑↓←→](?: [↑↓←→])*)$/;

/** Whether a line is shortcuts and nothing else, one or several ("⌘Enter or r"). */
export const isKeyLine = (line: string): boolean =>
  line.length > 0 && line.split(" or ").every((part) => ONE.test(part));

/** A `title` split into its words and the shortcut on its last line, if any. */
export function splitTip(title: string): { words: string; key: string } {
  const at = title.lastIndexOf("\n");
  if (at < 0) return { words: title.trim(), key: "" };
  const last = title.slice(at + 1).trim();
  return isKeyLine(last) ? { words: title.slice(0, at).trim(), key: last }
    : { words: title.trim(), key: "" };
}
