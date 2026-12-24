/** What every strip of tabs does the same way, across or down (WP-2410): the
 * keys of the ARIA tabs pattern, one Tab stop a strip, and the icons beside
 * the words where they fit.
 */

const STEP: Record<string, (at: number, n: number) => number> = {
  ArrowRight: (at, n) => (at + 1) % n,
  ArrowDown: (at, n) => (at + 1) % n,
  ArrowLeft: (at, n) => (at - 1 + n) % n,
  ArrowUp: (at, n) => (at - 1 + n) % n,
  Home: () => 0,
  End: (_, n) => n - 1,
};

/** An arrow, Home or End on a focused tab picks the tab it lands on (WAI-ARIA
 *  Authoring Practices, Tabs, automatic activation). A strip across takes ←
 *  and → and leaves ↑ and ↓ to the page, and a column takes ↑ and ↓. A tab
 *  already picked is only focused: in the rail its click would hide its panel. */
export function tabListKey(event: KeyboardEvent) {
  if (event.metaKey || event.ctrlKey || event.altKey || event.shiftKey) return;
  const list = event.currentTarget as HTMLElement;
  const from = (event.target as Element | null)?.closest?.<HTMLElement>("[role=tab]");
  const down = list.getAttribute("aria-orientation") === "vertical";
  const wrong = down ? /^Arrow(Left|Right)$/ : /^Arrow(Up|Down)$/;
  if (!from || !(event.key in STEP) || wrong.test(event.key)) return;
  const tabs = [...list.querySelectorAll<HTMLElement>("[role=tab]:not(:disabled)")];
  const to = tabs[STEP[event.key](tabs.indexOf(from), tabs.length)];
  // the series' ↑ and ↓ pick a pattern on the window, and these are the tabs'
  event.preventDefault();
  event.stopPropagation();
  if (!to || to === from) return;
  to.focus();
  if (to.getAttribute("aria-selected") !== "true") to.click();
}

/** The one tab of a strip that Tab stops at: the picked one, or the first. */
export const tabStop = (picked: string | null, id: string, first: string): 0 | -1 =>
  id === (picked ?? first) ? 0 : -1;

/** Give a strip its icons while they fit beside the words, so a person learns
 *  them before a narrow window shows nothing else. The strip is measured with
 *  them on, so the answer does not depend on what it shows now. A strip too
 *  narrow for its words alone closes them up (`tight`, WP-2417). */
export function iconsWhereTheyFit(strip: HTMLElement) {
  if (typeof ResizeObserver === "undefined") return;
  const read = () => {
    strip.classList.remove("tight");
    strip.classList.add("iconed");
    const right = strip.getBoundingClientRect().right - parseFloat(getComputedStyle(strip).paddingRight || "0");
    const last = strip.lastElementChild?.getBoundingClientRect().right ?? 0;
    const fits = last <= right + 0.5;
    strip.classList.toggle("iconed", fits);
    strip.classList.toggle("tight",
      !fits && (strip.lastElementChild?.getBoundingClientRect().right ?? 0) > right + 0.5);
  };
  // the tabs too: a density's words and the Agent tab's count change widths
  const sizes = new ResizeObserver(read);
  const watch = () => {
    sizes.disconnect();
    for (const el of [strip, ...strip.children]) sizes.observe(el);
  };
  const tabs = new MutationObserver(watch);
  tabs.observe(strip, { childList: true });
  watch();
  return { destroy: () => { sizes.disconnect(); tabs.disconnect(); } };
}
