<script lang="ts" module>
  /** One row of a menu: an action, a checkbox or one option of a radio set. */
  export type MenuItem = {
    id: string;
    label: string;
    disabled?: boolean;
    /** greyed like a disabled row, yet the keyboard reaches it and a click
     *  still chooses it, so its owner can refuse with the reason its `title`
     *  gives (WAI-ARIA's menu pattern: an unavailable item stays focusable) */
    dimmed?: boolean;
    /** a verb phrase, or why the row is disabled */
    title?: string;
    /** a checkbox row's state; a radio row is `checked` with `radio` set */
    checked?: boolean;
    radio?: boolean;
    /** a submenu, opened by hover, a click or → on this row */
    sub?: MenuEntry[];
    /** a short fact after the label, in the muted ink: a count */
    note?: string;
  };
  /** A group's heading: the rows after it, up to the next separator or
   *  heading, are one group, which a screen reader announces by this name.
   *  It is not a row: no click, Tab or focus lands on it. */
  export type MenuHeading = { heading: string };
  export type MenuEntry = MenuItem | "-";
  /** A line of a menu: a row, a separator or a group's heading. A panel's
   *  rows that also reach the palette are `MenuEntry`s, which hold no heading. */
  export type MenuLine = MenuEntry | MenuHeading;
  export const isItem = (e: MenuLine): e is MenuItem => e !== "-" && !("heading" in e);
  /** The rows as the menu draws them: a heading gathers the rows after it,
   *  up to the next separator or heading, into one group. */
  export type MenuBlock = MenuItem | "-" | { heading: string; rows: MenuItem[] };
  export function menuBlocks(list: readonly MenuLine[]): MenuBlock[] {
    const out: MenuBlock[] = [];
    let group: { heading: string; rows: MenuItem[] } | null = null;
    for (const e of list) {
      if (e === "-") {
        group = null;
        out.push(e);
      } else if ("heading" in e) {
        group = { heading: e.heading, rows: [] };
        out.push(group);
      } else if (group) group.rows.push(e);
      else out.push(e);
    }
    return out;
  }
  /** Whether a group's heading takes a rule above it: every group but one
   *  that opens the menu or already follows a separator, so the groups are
   *  told apart by structure as a platform menu's sections are (Yue,
   *  2026-12-18: "Can we use structural elements instead to separate them
   *  out?"). */
  export function ruledAbove(blocks: readonly MenuBlock[], i: number): boolean {
    return i > 0 && blocks[i - 1] !== "-";
  }
  /** Whether a menu keeps a column for ticks. Every row keeps it where one row
   *  can carry a tick, so the labels share an edge, and where a heading's rows
   *  hang under it. A menu with neither has nothing to indent for. */
  export const hasTicks = (list: readonly MenuLine[]): boolean =>
    list.some((e) => e !== "-" && ("heading" in e || e.checked !== undefined));
  let menus = 0;
  /** Where the menu opens: `x` is its left edge, or its right edge under `align: "right"`.
   *  `y` is its top edge, or its bottom edge under `up`, for a button at the window's foot. */
  export type MenuAt = { x: number; y: number; align?: "left" | "right"; up?: boolean };
</script>

<script lang="ts">
  /**
   * A menu floating over the page (written for WP-2213's graph window, carried
   * into the rebuild by WP-2215 as the one menu every piece uses), drawn as the File menu is
   * (`gui/STYLE.md` § Components: floating layers share one drawing). It opens
   * over the page, so opening it moves nothing (principle 4).
   *
   * A row closes the menu, except a checkbox row, since "a menu of checkboxes
   * stays open while you tick" (2026-11-08). Esc, a click elsewhere and a
   * resize close it; Esc is taken in the capture phase, so it backs out of the
   * menu and no further (`gui/STYLE.md` § Interaction, rule 2).
   *
   * A row with `sub` opens its submenu beside it on hover, a click or →, and
   * ← or Esc backs out of it (`gui/STYLE.md` § Components: "Submenus open on
   * hover, click or the arrow key"). The open submenu is the row's id, so it
   * stays open while its checkboxes are ticked and the items re-render.
   */
  let {
    at,
    items,
    label,
    anchor = null,
    onchoose,
    onclose,
  }: {
    at: MenuAt;
    items: MenuLine[];
    label: string;
    /** the button that opened the menu: a click on it toggles, never re-opens */
    anchor?: HTMLElement | null;
    onchoose: (id: string) => void;
    onclose: () => void;
  } = $props();

  /** names each group heading's id, unique on the page */
  const uid = `rx-menu-${menus++}`;
  let el: HTMLDivElement | undefined = $state();
  let width = $state(0);
  let height = $state(0);
  /** the row whose submenu is open, and where that submenu opens */
  let openSub = $state<string | null>(null);
  let subAt = $state<{ x: number; y: number; left: number } | null>(null);
  let subEl: HTMLDivElement | undefined = $state();
  let subWidth = $state(0);
  let subHeight = $state(0);
  const subRow = $derived(items.find((e): e is MenuItem => isItem(e) && e.id === openSub) ?? null);
  const subItems = $derived(subRow?.sub ?? null);
  const subLabel = $derived(subRow?.label ?? "");
  /** The submenu's left edge: right of its row, or left of the menu where
   *  the window has no room to the right. */
  const subLeft = $derived(subAt ? (subAt.x + subWidth + 4 > window.innerWidth
    ? Math.max(4, subAt.left - subWidth) : subAt.x) : 0);
  const subTop = $derived(subAt ? Math.max(4, Math.min(subAt.y - 4,
    window.innerHeight - subHeight - 4)) : 0);

  function showSub(item: MenuItem, row: HTMLElement, focus = false) {
    if (item.disabled || !item.sub) return;
    const r = row.getBoundingClientRect(), m = el!.getBoundingClientRect();
    subAt = { x: m.right - 2, y: r.top, left: m.left + 2 };
    openSub = item.id;
    if (focus) {
      queueMicrotask(() => subEl?.querySelector<HTMLButtonElement>("button:not(:disabled)")
        ?.focus({ preventScroll: true }));
    }
  }

  function closeSub(back = false) {
    const id = openSub;
    openSub = null;
    subAt = null;
    if (back && id) el?.querySelector<HTMLButtonElement>(`[data-sub="${CSS.escape(id)}"]`)?.focus();
  }

  /** The left edge, kept inside the window. */
  const left = $derived(Math.max(4, Math.min(
    at.align === "right" ? at.x - width : at.x,
    window.innerWidth - width - 4)));
  /** The top edge: below the point, or above it where the window has no room
   * below, as a desktop's context menu turns (a History row sits at the
   * window's foot, WP-2211). */
  const top = $derived(at.up || at.y + height + 4 > window.innerHeight
    ? Math.max(4, at.y - height) : at.y);

  function choose(item: MenuItem, row?: HTMLElement) {
    if (item.disabled) return;
    // a click opens, never toggles: the pointer's hover opened it a moment ago
    if (item.sub) {
      if (row) showSub(item, row, true);
      return;
    }
    onchoose(item.id);
    if (item.checked === undefined || item.radio) onclose();
  }

  /** The person has pressed a key or the pointer in the open menu, so focus is theirs. */
  let theirs = false;

  function keydown(event: KeyboardEvent) {
    theirs = true;
    const target = event.target as HTMLElement | null;
    if (event.key === "ArrowRight" && target?.dataset.sub) {
      const item = items.find((e): e is MenuItem => isItem(e) && e.id === target.dataset.sub);
      if (item) showSub(item, target, true);
      event.preventDefault();
      return;
    }
    if (openSub && (event.key === "ArrowLeft" || event.key === "Escape")
        && (event.key === "Escape" || subEl?.contains(target))) {
      event.stopPropagation();
      event.preventDefault();
      closeSub(true);
      return;
    }
    if (event.key !== "Escape") return;
    event.stopPropagation();
    event.preventDefault();
    // read before closing: the opener's props are getters over the state
    // onclose clears, so the anchor is gone once it has run
    const back = anchor;
    onclose();
    back?.focus();
  }

  function away(event: MouseEvent) {
    theirs = true;
    const target = event.target as Node | null;
    if (target && (el?.contains(target) || subEl?.contains(target) || anchor?.contains(target))) return;
    onclose();
  }

  // on the first row, again when rows arrive above it: the plan menu opens
  // before the server has named its plans, and focus left on the row under
  // them has Tab walk away from every plan
  $effect(() => {
    if (!items.length || theirs) return;
    el?.querySelector<HTMLButtonElement>("button:not(:disabled)")?.focus({ preventScroll: true });
  });
</script>

<svelte:window onkeydowncapture={keydown} onpointerdowncapture={away} onresize={onclose} />

<div class="rx-menu" class:bare={!hasTicks(items)} role="menu" aria-label={label} bind:this={el} bind:offsetWidth={width}
  bind:offsetHeight={height} style="left: {left}px; top: {top}px">
  {@render rows(items, false)}
</div>

{#if subItems && subAt}
  <div class="rx-menu sub" class:bare={!hasTicks(subItems)} role="menu" aria-label={subLabel || label} bind:this={subEl} bind:offsetWidth={subWidth} bind:offsetHeight={subHeight}
    style="left: {subLeft}px; top: {subTop}px">
    {@render rows(subItems, true)}
  </div>
{/if}

{#snippet rows(list: MenuLine[], inSub: boolean)}
  {#each menuBlocks(list) as block, i (block === "-" ? `-${i}` : "heading" in block ? `h${i}` : block.id)}
    {#if block === "-"}
      <div class="sep" role="separator"></div>
    {:else if "heading" in block}
      <!-- the heading names the group for a screen reader, and is no row. It is
           an h3 for the page's heading role, and hidden so it is read once,
           as the group's name. A rule above it parts it from the group before -->
      <!-- svelte-ignore a11y_hidden -->
      <div class="group" role="group" aria-labelledby="{uid}-{inSub ? 's' : ''}{i}">
        {#if ruledAbove(menuBlocks(list), i)}<div class="sep" aria-hidden="true"></div>{/if}
        <h3 class="heading" id="{uid}-{inSub ? 's' : ''}{i}" aria-hidden="true">{block.heading}</h3>
        {#each block.rows as entry (entry.id)}
          {@render row(entry, inSub)}
        {/each}
      </div>
    {:else}
      {@render row(block, inSub)}
    {/if}
  {/each}
{/snippet}

{#snippet row(entry: MenuItem, inSub: boolean)}
  {#if entry.sub}
    <button class="pick item" class:open={openSub === entry.id} disabled={entry.disabled}
      title={entry.title} role="menuitem" aria-haspopup="menu" aria-expanded={openSub === entry.id}
      data-sub={entry.id}
      onpointerenter={(ev) => showSub(entry, ev.currentTarget)}
      onclick={(ev) => choose(entry, ev.currentTarget)}>
      <span class="mark" aria-hidden="true"></span>
      <span class="label">{entry.label}</span>
      {#if entry.note}<span class="note">{entry.note}</span>{/if}
      <svg class="chev" viewBox="0 0 12 12" aria-hidden="true"><path d="M4.5 3l3 3-3 3" /></svg>
    </button>
  {:else}
    <button class="pick item" class:dim={entry.dimmed} disabled={entry.disabled} title={entry.title}
      aria-disabled={entry.dimmed || undefined}
      role={entry.checked === undefined ? "menuitem"
        : entry.radio ? "menuitemradio" : "menuitemcheckbox"}
      aria-checked={entry.checked === undefined ? undefined : entry.checked}
      onpointerenter={() => { if (!inSub && openSub) closeSub(); }}
      onclick={() => choose(entry)}>
      <span class="mark" aria-hidden="true">{#if entry.checked}<svg viewBox="0 0 16 16"
        ><path d="M3.5 8.5l3 3 6-7" /></svg>{/if}</span>
      <span class="label">{entry.label}</span>
      {#if entry.note}<span class="note">{entry.note}</span>{/if}
    </button>
  {/if}
{/snippet}

<style>
  .rx-menu {
    position: fixed;
    z-index: 20;
    display: flex;
    flex-direction: column;
    min-width: 200px;
    padding: 4px;
    background: var(--panel);
    color: var(--fg);
    border: 1px solid var(--line);
    border-radius: 8px;
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.18);
  }

  .item {
    display: flex;
    align-items: center;
    gap: 6px;
    width: 100%;
    padding: 5px 10px 5px 6px;
    border-radius: var(--r-control);
    white-space: nowrap;
    text-align: left;
    font-weight: 400;
  }

  .item:hover:not(:disabled):not(.dim) {
    background: var(--hover);
  }

  .item:disabled,
  .item.dim {
    color: var(--muted);
  }

  /* a greyed row reads as a disabled one does (app.css's button:disabled),
     so the menu has one grey */
  .item.dim {
    opacity: 0.45;
    cursor: default;
  }

  /* the tick's column, on every row so the labels share one edge, or on none */
  .mark {
    flex: none;
    display: inline-flex;
    width: 16px;
  }

  .bare > .item {
    padding-left: 10px;
  }

  .bare .mark {
    display: none;
  }

  .mark svg {
    width: 14px;
    height: 14px;
    fill: none;
    stroke: var(--accent-ink);
    stroke-width: 1.6;
    stroke-linecap: round;
    stroke-linejoin: round;
  }

  .label {
    flex: 1 1 auto;
  }

  .note {
    flex: none;
    margin-left: 12px;
    color: var(--muted);
  }

  /* a submenu's row: its chevron at the right, lit while its submenu shows */
  .chev {
    flex: none;
    width: 10px;
    height: 10px;
    margin-left: 8px;
    fill: none;
    stroke: var(--muted);
    stroke-width: 1.6;
    stroke-linecap: round;
    stroke-linejoin: round;
  }

  .item.open {
    background: var(--hover);
  }

  .group {
    display: flex;
    flex-direction: column;
  }

  /* a group's heading: the page's heading role (`h3`, the words' size and
     the heading weight, which move with density; gui/STYLE.md § Type) in the
     muted ink. It was the step below the words, which no density moved (Yue,
     2026-12-17: "I don't like the small text for the plans and rietx preset
     headings"). Weight alone did not part it from the rows (Yue, 2026-12-18:
     "It's almost impossible to see the difference between the heading and the
     actual plans"), so structure does: a rule above each group after the
     first (`ruledAbove`), and the heading set out to the tick's column, the
     row's own padding, so the rows hang under it */
  .heading {
    margin: 0;
    padding: 6px 10px 2px 6px;
    color: var(--muted);
    white-space: nowrap;
  }

  .sep {
    height: 1px;
    margin: 4px 6px;
    background: var(--line);
  }
</style>
