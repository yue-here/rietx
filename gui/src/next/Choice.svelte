<script lang="ts" generics="T extends string | number">
  /**
   * One of N views on a graph's title line (WP-2368). Where the line has room
   * it is the page's segmented choice. Where it has none it is the page's menu
   * button, the current value and a chevron, and its menu lists the same
   * options with a tick. `lib/foldline.ts` decides which, by measuring.
   *
   * Both forms are in the page. The one that is off is hidden from the eye,
   * the keyboard and a screen reader, and is there to be measured. The menu
   * button keeps room for its widest value, so a choice moves no neighbour.
   */
  import { onMount, tick } from "svelte";

  import { join } from "../lib/foldline";
  import Menu, { type MenuAt } from "./Menu.svelte";

  type Option = {
    id: T;
    label: string;
    /** what a click does, as the option's tooltip */
    title: string;
    /** the option's words where it stands alone, in the menu and on its
     *  button; the label where absent */
    alone?: string;
  };

  let {
    label,
    options,
    value,
    onchoose,
    disabled = false,
    rank = 1,
    before = "",
    after = "",
    lead = "",
    hint,
    about = "",
  }: {
    /** the choice's name for a screen reader */
    label: string;
    options: readonly Option[];
    value: T;
    onchoose: (id: T) => void;
    disabled?: boolean;
    /** the lowest rank on a line folds first */
    rank?: number;
    /** the words on each side of the buttons */
    before?: string;
    after?: string;
    /** the word before the value on the menu button, where the value alone
     *  does not say what it is */
    lead?: string;
    /** the menu button's tooltip */
    hint: string;
    /** what the choice is about, over its words and on the menu button */
    about?: string;
  } = $props();

  const words = (o: Option) => o.alone ?? o.label;
  const current = $derived(options.find((o) => o.id === value));

  let root: HTMLElement | undefined = $state();
  let wide: HTMLElement | undefined = $state();
  let menu: HTMLElement | undefined = $state();
  let button: HTMLButtonElement | undefined = $state();
  let folded = $state(false);
  let menuAt = $state<MenuAt | null>(null);

  /** Change form, and carry the focus over to the same choice. */
  function fold(next: boolean) {
    if (next === folded) return;
    const focused = !!root?.contains(document.activeElement);
    menuAt = null;
    folded = next;
    if (focused) void tick().then(() =>
      (next ? button : wide?.querySelector<HTMLElement>('[aria-pressed="true"]'))?.focus({ preventScroll: true }));
  }

  /** what had the focus as the choice was disabled: a browser takes the focus
   *  off a disabled button, so it is given back once the edit has landed */
  let held: HTMLElement | null = null;
  $effect.pre(() => {
    const at = document.activeElement as HTMLElement | null;
    if (disabled && at && root?.contains(at)) held = at;
  });
  $effect(() => {
    if (disabled || !held) return;
    if (document.activeElement === document.body) held.focus({ preventScroll: true });
    held = null;
  });

  onMount(() => join({ rank, root: root!, wide: wide!, menu: menu!, fold }));

  function open() {
    if (menuAt) return (menuAt = null);
    const r = button!.getBoundingClientRect();
    menuAt = { x: r.left, y: r.bottom + 4 };
  }

  /** The menu's focus goes back to its button before the menu goes. */
  function close() {
    if (document.activeElement?.closest(".rx-menu")) button?.focus({ preventScroll: true });
    menuAt = null;
  }
</script>

<span class="choice" bind:this={root}>
  <span class:off={folded}>
    <span class="vg form" bind:this={wide} title={about || null}>{before}
      <span class="segmented" role="group" aria-label={label}>
        {#each options as o (o.id)}
          <button class:on={o.id === value} aria-pressed={o.id === value} {disabled} title={o.title}
            aria-label={o.alone ?? null} onclick={() => onchoose(o.id)}>{o.label}</button>
        {/each}
      </span>
      {after}
    </span>
  </span>
  <span class:off={!folded}>
    <span class="form menu" bind:this={menu}>
      <button class="mbtn" bind:this={button} {disabled} aria-haspopup="menu" aria-expanded={!!menuAt}
        aria-label="{label}: {current ? words(current) : ''}" title={about ? `${hint}\n${about}` : hint}
        onclick={open}>{#if current}{@render face(words(current))}{/if}</button>
      {#each options as o (o.id)}<span class="mbtn widest" aria-hidden="true">{@render face(words(o))}</span>{/each}
    </span>
  </span>
  <!-- inside the choice, so focus in the menu is focus in the choice -->
  {#if menuAt}
    <Menu at={menuAt} {label} anchor={button} onclose={close}
      items={options.map((o) => ({ id: String(o.id), label: words(o), title: o.title, radio: true, checked: o.id === value }))}
      onchoose={(id) => onchoose(options.find((o) => String(o.id) === id)!.id)} />
  {/if}
</span>

{#snippet face(value: string)}{#if lead}<span class="lead">{lead}</span>{/if}{value}<svg class="chev"
  viewBox="0 0 16 16" aria-hidden="true"><path d="M4.5 6.25 8 9.75l3.5-3.5" /></svg>{/snippet}

<style>
  .choice {
    display: inline-flex;
    align-items: center;
  }

  .form {
    display: inline-flex;
    align-items: center;
    width: max-content;
    white-space: nowrap;
  }

  /* off the page, and still at its own width for `lib/foldline.ts` to read */
  .off {
    position: absolute;
    width: 0;
    height: 0;
    overflow: hidden;
    visibility: hidden;
  }

  .lead {
    color: var(--muted);
  }

  /* every value in one cell, so the place kept is as wide as the widest. The
     button stands at its right, against its neighbour, and the room to spare
     is on the left. A chevron with the room before it read as the next
     control's. */
  .menu {
    display: inline-grid;
    justify-items: end;
  }

  .menu > * {
    grid-area: 1 / 1;
  }

  .widest {
    height: 0;
    overflow: hidden;
    visibility: hidden;
  }
</style>
