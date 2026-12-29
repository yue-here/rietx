// A canvas names its face in `ctx.font`, and the page's faces are web fonts
// (`fonts.css`). A face still loading draws in a fallback, and nothing repaints
// a canvas when the face arrives, so on a fresh load a canvas kept its text in
// the fallback until something else redrew it (WP-2253). A canvas's draw
// effect reads `fontLoads()` and so draws again after each finished load.
// `rxplot.mjs` listens for itself, since it knows nothing of svelte.
import { createSubscriber } from "svelte/reactivity";

let loads = 0;

const subscribe = createSubscriber((update) => {
  const fonts = typeof document === "undefined" ? undefined : document.fonts;
  if (!fonts?.addEventListener) return;
  const done = () => {
    loads++;
    update();
  };
  fonts.addEventListener("loadingdone", done);
  return () => fonts.removeEventListener("loadingdone", done);
});

/** How many font loads have finished while an effect listened; reading it
 *  in an effect runs the effect again after each one. */
export function fontLoads(): number {
  subscribe();
  return loads;
}

/** The faces the atom table is set in as it opens: its words and its numbers. */
const TABLE_FACES = ['400 1em "Instrument Sans"', '400 1em "IBM Plex Mono"'];

/** How long the first table waits for them. CSS Fonts 4 gives a browser about
 *  3 s for the same wait, its font block period. */
const TABLE_FACES_WAIT_MS = 3000;

let ready: Promise<void> | undefined;

/** Settles once the atom table's faces have loaded, so that its opening width
 *  is measured in the faces it is read in (WP-2378). It never rejects: a face
 *  that fails settles it at once and one that hangs settles it at the bound,
 *  and the table is then measured in the fallback. */
export function tableFonts(): Promise<void> {
  const fonts = typeof document === "undefined" ? undefined : document.fonts;
  if (!fonts?.load) return Promise.resolve();
  ready ??= new Promise((settle) => {
    const bound = setTimeout(settle, TABLE_FACES_WAIT_MS);
    Promise.allSettled(TABLE_FACES.map((face) => fonts.load(face))).then(() => {
      clearTimeout(bound);
      settle();
    });
  });
  return ready;
}
