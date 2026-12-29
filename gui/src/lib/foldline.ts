/** Which choices on a graph's title line show as a menu button (WP-2368).
 *
 * The line is one row where it can be. Its title gives way first, down to its
 * `min-width`. After that a segmented choice turns into a menu button, the
 * lowest `rank` first, until the row fits. Where even the menus leave two rows,
 * a choice folds only if that saves a row, since two rows have room for its
 * buttons. `next/Choice.svelte` draws both forms.
 *
 * Every width is measured from what is drawn, so the point where a choice
 * folds follows Density, the font and the words. Both forms stay in the page
 * and the hidden one is measured in place, so no width depends on which form
 * shows. The answer is a function of the line's width alone and cannot flicker.
 */

/** One item of the line in px, in the order drawn: a choice has a `rank` and
 *  the width of its menu button beside its own. */
export interface Item { width: number; menu?: number; rank?: number }

/** How many rows items of these widths take, as a wrapping flex row lays them. */
function rows(widths: readonly number[], room: number, gap: number): number {
  let n = 1, x = 0;
  for (const w of widths) {
    // half a pixel, since a row of fractional widths wraps on a hair
    if (x && x + gap + w > room - 0.5) {
      n++;
      x = w;
    } else x += (x ? gap : 0) + w;
  }
  return n;
}

/** Which of `items` fold on a line with `room`: the fewest that give the
 *  fewest rows. */
export function folds(items: readonly Item[], room: number, gap = 0): boolean[] {
  const order = items.map((_, i) => i).filter((i) => (items[i].menu ?? Infinity) < items[i].width)
    .sort((a, b) => items[a].rank! - items[b].rank!);
  let best = Infinity, count = 0;
  for (let n = 0; n <= order.length; n++) {
    const menus = new Set(order.slice(0, n));
    const r = rows(items.map((it, i) => (menus.has(i) ? it.menu! : it.width)), room, gap);
    if (r < best) [best, count] = [r, n];
  }
  const menus = new Set(order.slice(0, count));
  return items.map((_, i) => menus.has(i));
}

export interface Member {
  rank: number;
  /** the element on the line, and its two forms */
  root: HTMLElement;
  wide: HTMLElement;
  menu: HTMLElement;
  fold: (folded: boolean) => void;
}

const px = (v: string) => parseFloat(v) || 0;

/** An element's width with its margins. */
function outer(el: Element): number {
  const s = getComputedStyle(el);
  return el.getBoundingClientRect().width + px(s.marginLeft) + px(s.marginRight);
}

interface Line { members: Set<Member>; watch: ResizeObserver }
const lines = new WeakMap<Element, Line>();

function settle(head: HTMLElement, members: ReadonlySet<Member>) {
  if (!head.clientWidth) return;  // a hidden tab has no widths to read
  const s = getComputedStyle(head), title = head.querySelector(".gtitle");
  const of = new Map([...members].map((m) => [m.root as Element, m]));
  const drawn = [...head.querySelectorAll(".gctl > *")];
  const items: Item[] = drawn.map((el) => {
    const m = of.get(el);
    return m ? { width: outer(m.wide), menu: outer(m.menu), rank: m.rank } : { width: outer(el) };
  });
  if (title) {
    const t = getComputedStyle(title);
    items.unshift({ width: px(t.minWidth) + px(t.marginLeft) + px(t.marginRight) });
  }
  const room = head.clientWidth - px(s.paddingLeft) - px(s.paddingRight), gap = px(s.columnGap);
  let next = folds(items, room, gap);
  const wraps = rows(items.map((it, i) => (next[i] ? it.menu! : it.width)), room, gap) > 1;
  if (title) {
    next.shift();
    items.shift();
  }
  // `data-title-first`: where one row is not enough, the title and the icon
  // buttons take the first, so the choices fold by the room under them
  if (wraps && head.hasAttribute("data-title-first")) {
    const under = drawn.flatMap((el, i) => (el.matches(".ib") ? [] : [i]));
    const f = folds(under.map((i) => items[i]), room, gap);
    next = drawn.map((_, i) => f[under.indexOf(i)] ?? false);
  }
  head.toggleAttribute("data-wraps", wraps);
  drawn.forEach((el, i) => of.get(el)?.fold(next[i]));
}

/** Put a choice on its title line. The answer takes it off again. */
export function join(member: Member): () => void {
  const head = member.root.closest<HTMLElement>(".ghead");
  if (!head) return () => {};
  let line = lines.get(head);
  if (!line) {
    const members = new Set<Member>();
    line = { members, watch: new ResizeObserver(() => settle(head, members)) };
    lines.set(head, line);
    line.watch.observe(head);
    // the title takes what the row leaves, so its size also tells of a control
    // that came or went
    const title = head.querySelector(".gtitle");
    if (title) line.watch.observe(title);
  }
  const { members, watch } = line;
  members.add(member);
  watch.observe(member.wide);
  watch.observe(member.menu);
  settle(head, members);
  return () => {
    members.delete(member);
    watch.unobserve(member.wide);
    watch.unobserve(member.menu);
    if (members.size) return settle(head, members);
    watch.disconnect();
    lines.delete(head);
  };
}
