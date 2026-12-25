/**
 * A box that takes what is typed in it when the focus leaves (`onchange`).
 *
 * Every box a person types a value into follows one rule: Enter keeps the text,
 * Escape drops it, and a click elsewhere keeps it. The browser's own `change`
 * gives the first and the last. Escape did nothing in such a box, so the text
 * a person had given up was taken by their next click.
 */

/** Escape puts the box back at the text it held when the focus came, and
 *  leaves it. The key goes no further: it backs out of the typing alone, and
 *  the next one out of what is around it (interaction rule 2). */
export function escapeDrops(box: HTMLInputElement) {
  let opened = box.value;
  const focus = () => (opened = box.value);
  // a kept text is the one a later Escape goes back to
  const change = () => (opened = box.value);
  const keydown = (event: KeyboardEvent) => {
    if (event.key !== "Escape") return;
    event.stopPropagation();
    if (box.value !== opened) {
      // a value set by script is no edit, so leaving fires no `change`
      box.value = opened;
      box.dispatchEvent(new Event("input", { bubbles: true }));
    }
    box.blur();
  };
  box.addEventListener("focus", focus);
  box.addEventListener("change", change);
  box.addEventListener("keydown", keydown);
  return {
    destroy() {
      box.removeEventListener("focus", focus);
      box.removeEventListener("change", change);
      box.removeEventListener("keydown", keydown);
    },
  };
}
