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
