<script lang="ts">
  /**
   * The window's one tooltip (WP-2410), mounted once by the frame. A tooltip
   * is written as a control's `title`, its shortcut on the last line
   * (`lib/keys.ts:tip`), and this draws it: after a short hover, at once on
   * keyboard focus, and at once on the next control of a sweep.
   *
   * The control it is on keeps an empty `title` meanwhile, or the browser
   * draws its own over this one, and gets the words back when it is left. A
   * control that sends no event (a disabled button, in some browsers) is never
   * blanked, so it keeps the browser's own.
   *
   * A button that floats a panel of its own on hover (`data-hover-panel`, the
   * project bar's) shows that in the tip's place under a pointer, since the two
   * would open at one spot. The keyboard, which opens no panel, still gets the
   * words.
   *
   * It takes no pointer events, as VS Code's plain tooltips hide under the
   * pointer: one that caught the pointer would cover the control below it.
   * Esc puts it away and goes on to whatever else Esc closes.
   */
  import { onMount, tick } from "svelte";

  import { splitTip } from "../lib/keys";
  import { TIP_DELAY_MS, TIP_WARM_MS, anchor, place, roomBeside, type Point } from "../lib/tooltip";

  let shown = $state<{ words: string; key: string } | null>(null);
  let at = $state<{ left: number; top: number } | null>(null);
  /** the width right of a column, for a tip that stands there */
  let room = $state<number | null>(null);
  let box: HTMLDivElement | undefined = $state();

  /** the control in hand, what its tip sits by, and the words taken off it */
  let owner: Element | null = null;
  let beside: Element | null = null;
  let words = "";
  /** the attributes lent to it, taken back with the words */
  let lent: string[] = [];
  /** null while the keyboard has it, which places the tip by the control */
  let pointer: Point | null = null;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let leftAt = -Infinity;
  /** a key that moves the focus is down, so a focus it makes is the keyboard's */
  let moving = false;

  /** The words changed under the pointer (a toggle's Hide to Show), or went. */
  const watchOwner = new MutationObserver(() => {
    const now = owner?.getAttribute("title");
    if (now === "" || !owner) return;
    words = now ?? "";
    if (!words) return void drop();
    owner.setAttribute("title", "");
    watchOwner.takeRecords();
    if (shown) void draw();
  });
  /** A control taken off the page sends no event as it goes. */
  const watchPage = new MutationObserver(() => {
    if (owner && !owner.isConnected) drop();
  });

  function lend(el: Element, name: string, value: string) {
    if (el.hasAttribute(name)) return;
    el.setAttribute(name, value);
    lent.push(name);
  }

  function take(el: Element, from: Point | null, by: Element = el) {
    const title = el.getAttribute("title") ?? "";
    if (!title.trim()) return;
    owner = el;
    beside = by;
    words = title;
    pointer = from;
    el.setAttribute("title", "");
    // a control whose only name was its title keeps one while it is blank
    if (!el.textContent?.trim() && !(el as HTMLInputElement).labels?.length) lend(el, "aria-label", splitTip(title).words);
    lend(el, "aria-describedby", "window-tip");
    watchOwner.observe(el, { attributes: true, attributeFilter: ["title"] });
    if (from && el.hasAttribute("data-hover-panel")) return;
    if (!from || performance.now() - leftAt < TIP_WARM_MS) void draw();
    else timer = setTimeout(draw, TIP_DELAY_MS);
  }

  function hide() {
    clearTimeout(timer);
    if (shown) leftAt = performance.now();
    shown = null;
    at = null;
    watchPage.disconnect();
  }

  function drop() {
    hide();
    watchOwner.disconnect();
    if (owner) {
      if (words) owner.setAttribute("title", words);
      for (const name of lent) owner.removeAttribute(name);
    }
    owner = null;
    lent = [];
    words = "";
  }

  async function draw() {
    if (!owner?.isConnected) return drop();
    shown = splitTip(words);
    watchPage.observe(document.body, { childList: true, subtree: true });
    const view = { width: window.innerWidth, height: window.innerHeight };
    const column = owner.closest("[data-tip-side='right']")?.getBoundingClientRect();
    room = column ? roomBeside(column, view) : null;
    await tick();
    if (!shown || !owner || !box) return;
    const on = (beside ?? owner).getBoundingClientRect();
    const size = { width: box.offsetWidth, height: box.offsetHeight };
    // level with the control, and clear of the whole column it is in
    at = column ? place({ left: column.left, width: column.width, top: on.top, height: on.height }, size, view, "right")
      : place(anchor(on, pointer), size, view);
  }

  /** The control under the event, and what its tip sits by: a field's label
   *  shows the field's own, and is where a hidden file field is drawn. */
  function titled(event: Event): [Element, Element] | null {
    const target = event.target as Element | null;
    const own = target?.closest?.("[title]");
    if (own) return [own, own];
    const label = target?.closest?.("label");
    const field = label?.control;
    return label && field?.hasAttribute("title") && !target!.closest(".help") ? [field, label] : null;
  }

  function over(event: PointerEvent) {
    if (event.pointerType === "touch" || event.buttons) return;
    const at = titled(event);
    if ((at?.[0] ?? null) === owner) return;
    drop();
    if (at) take(at[0], { x: event.clientX, y: event.clientY }, at[1]);
  }

  function move(event: PointerEvent) {
    if (owner && !shown && pointer) pointer = { x: event.clientX, y: event.clientY };
  }

  function focused(event: FocusEvent) {
    if (!moving) return;
    const at = titled(event);
    if ((at?.[0] ?? null) === owner) return;
    drop();
    if (at) take(at[0], null, at[1]);
  }

  /** The pointer left the window, or the focus left the control. */
  function left(event: Event) {
    if (!owner || (event.type === "focusout" ? pointer !== null : (event as PointerEvent).relatedTarget)) return;
    // after the event: a focused control taken off the page sends this from
    // inside the page's own update, where no state may change
    const was = owner;
    queueMicrotask(() => {
      if (owner === was) drop();
    });
  }

  function keydown(event: KeyboardEvent) {
    moving = event.key === "Tab" || event.key.startsWith("Arrow");
    if (!["Shift", "Control", "Alt", "Meta"].includes(event.key)) hide();
  }

  onMount(() => {
    const on = [["pointerover", over], ["pointermove", move], ["pointerout", left],
      ["focusin", focused], ["focusout", left], ["pointerdown", hide], ["scroll", hide],
      ["keydown", keydown], ["keyup", () => (moving = false)]] as [string, EventListener][];
    // on the way down, so a panel that stops an event does not keep a tip up
    for (const [name, fn] of on) document.addEventListener(name, fn, { capture: true, passive: true });
    window.addEventListener("blur", drop);
    window.addEventListener("resize", hide);
    return () => {
      drop();
      for (const [name, fn] of on) document.removeEventListener(name, fn, { capture: true });
      window.removeEventListener("blur", drop);
      window.removeEventListener("resize", hide);
    };
  });
</script>

{#if shown}
  <div class="windowtip" id="window-tip" role="tooltip" bind:this={box} class:placed={!!at}
    style:left="{at?.left ?? 0}px" style:top="{at?.top ?? 0}px" style:max-width={room === null ? undefined : `min(320px, ${room}px)`}
    ><span class="words">{shown.words}</span>{#if shown.key}<kbd>{shown.key}</kbd>{/if}</div>
{/if}

<style>
  /* over every floating layer and dialog, the drawing they share */
  .windowtip {
    position: fixed;
    z-index: 100;
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: 2px;
    width: max-content;
    max-width: min(320px, calc(100vw - 8px));
    padding: 5px 8px;
    border: 1px solid var(--line);
    border-radius: 6px;
    background: var(--panel);
    color: var(--fg);
    font-size: var(--text-sm);
    line-height: 1.4;
    box-shadow: 0 4px 14px color-mix(in srgb, var(--fg) 14%, transparent);
    pointer-events: none;
    visibility: hidden;
  }

  .windowtip.placed {
    visibility: visible;
  }

  /* a path or a glob longer than the tip breaks rather than leaving it */
  .words {
    white-space: pre-line;
    overflow-wrap: anywhere;
  }

  kbd {
    color: var(--muted);
    font-family: inherit;
  }
</style>
