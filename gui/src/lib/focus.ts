/** Give a layer's first field the keyboard as the layer opens, and give it back
 *  as the layer goes, unless what it did put the keyboard elsewhere (WP-2438).
 *
 *  Svelte's `autofocus` focuses only while nothing else has the focus. A layer
 *  opened by key from a row or a button then left the keyboard there, so what
 *  was typed went to the control behind the layer. */
export function takeFocus(field: HTMLElement): { destroy: () => void } {
  const before = document.activeElement as HTMLElement | null;
  field.focus();
  return {
    destroy() {
      const now = document.activeElement;
      if ((!now || now === document.body || now === field) && before?.isConnected) before.focus();
    },
  };
}
