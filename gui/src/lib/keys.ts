/** Every shortcut of the window, written once (WP-2410): the tooltips, the
 * palette and the `?` list read it, so no two can name different keys. The
 * handlers are `next/Frame.svelte`'s `keydown` and each layer's own Esc.
 */
export const KEYS = {
  graphs: "mod+B",
  model: "mod+alt+B",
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
export function modifier(on: string = platform()): string {
  return /Mac|iPhone|iPad/.test(on) ? "⌘" : "Ctrl+";
}

const platform = () => (typeof navigator === "undefined" ? "" : navigator.platform ?? "");

/** Whether an event holds the platform's command modifier: ⌘ on a Mac, where
 *  Ctrl is the text fields' own (⌃K cuts a line, ⌃B steps back), Ctrl elsewhere. */
export const holdsMod = (e: { metaKey: boolean; ctrlKey: boolean }, on: string = platform()): boolean =>
  modifier(on) === "⌘" ? e.metaKey && !e.ctrlKey : e.metaKey || e.ctrlKey;

/** A chord as this platform writes it, a Mac's modifiers in its own order.
 *  `tab` is the modifier VS Code picks a tab by its place with: Ctrl on a Mac,
 *  Alt elsewhere. The browser's own tabs keep ⌘1, or Ctrl+1 (WP-2410). */
function spell(chord: string, on: string): string {
  const parts = chord.split("+");
  const key = parts.pop()!;
  const [marks, join] = modifier(on) === "⌘"
    ? [{ tab: "⌃", alt: "⌥", shift: "⇧", mod: "⌘" }, ""]
    : [{ mod: "Ctrl", tab: "Alt", alt: "Alt", shift: "Shift" }, "+"];
  return [...Object.entries(marks).filter(([k]) => parts.includes(k)).map(([, mark]) => mark), key].join(join);
}

/** A shortcut as this platform writes it: `⇧⌘Z` on a Mac, `Ctrl+Shift+Z` elsewhere. */
export const keyText = (id: KeyId, on: string = platform()): string => spell(KEYS[id], on);

/** The key of the tab at a place, counted from 1: the graphs then the model,
 *  as the narrow window's column has them, or with Shift the bottom panel's.
 *  The tenth is 0, the digit after 9 on a keyboard; VS Code gives ⌃0 to the
 *  last of its tabs. */
export const tabKeyText = (place: number, bottom = false, on: string = platform()): string =>
  spell(`tab+${bottom ? "shift+" : ""}${place % 10}`, on);

/** The tab an event asks for, or null. It reads the key's place, since a Mac's
 *  ⇧1 types `!` and a French keyboard's digits are shifted. */
export function tabKeyOf(e: KeyboardEvent, on: string = platform()): { place: number; bottom: boolean } | null {
  const digit = /^Digit([0-9])$/.exec(e.code);
  const held = modifier(on) === "⌘" ? e.ctrlKey && !e.altKey : e.altKey && !e.ctrlKey;
  return digit && held && !e.metaKey ? { place: Number(digit[1]) || 10, bottom: e.shiftKey } : null;
}

/** A tooltip: what a click does, then its shortcut on the last line. */
export function tip(words: string, ...ids: KeyId[]): string {
  return withKey(words, ids.map((id) => keyText(id)).join(" or "));
}
/** The same, for a key that is not a row of `KEYS`. */
export const withKey = (words: string, key: string): string => (key ? `${words}\n${key}` : words);

const ONE = /^(?:(?:⌥?⇧?⌘|⌃⇧?|⌥|(?:Ctrl\+(?:Alt\+)?|Alt\+)(?:Shift\+)?)(?:[^\s⌘]|Enter)|Enter|Esc|[a-z/?.]|[↑↓←→](?: [↑↓←→])*)$/;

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
