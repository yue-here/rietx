<script lang="ts">
  /**
   * The start screen (WP-2131): what the window shows with no project open.
   * Moved into the rebuild by WP-2215, which dropped its wordmark and version
   * (WP-2214 row 213). Yue brought them back on 2026-12-17: "I think it's okay
   * to have the lockup and the version number on the start screen." The
   * lockup and the version head the left column, where the prototype draws
   * them. The version stays in Settings' About line too.
   *
   * The maintainer's round-9 design of 2026-11-08, after the four-part screen
   * of VS Code, JetBrains, Xcode and Blender: New, Open, a recent list and a
   * small learning area, with no tour and no news.  Left: New project… (the
   * view's one filled button), Open…, and links to
   * the manual and the tutorials.  Right: Recent, then Examples.  A first run
   * has no recent list, so it shows Examples alone, which is the list being
   * empty rather than a remembered flag (WP-1017's rule for a first-run aid).
   *
   * Recent shows the newest few and a button for the rest (WP-2386), so a long
   * list never pushes Examples out of the window.
   *
   * Each row is one target, with a ⋯ button and a right-click for the rest of
   * its verbs (interaction rules, adopted 2026-11-08).  A recent project that
   * has moved stays listed as "Not found", with Locate… and Remove from list,
   * because a row that vanished between two launches says nothing about why.
   * Show in Finder waits for the desktop app: a browser page cannot reveal a
   * folder.
   */
  import { tick } from "svelte";
  import SpaceGroup from "../SpaceGroup.svelte";
  import Lockup from "./Lockup.svelte";
  import { lastSeparator } from "../lib/wizard";
  import Browse from "../panels/Browse.svelte";

  let {
    recent = [],
    examples = [],
    busy = false,
    docsUrl = null,
    error = "",
    hasProject = false,
    version = "",
    onnew = () => {},
    onopen = async (_path: string) => "",
    onexample = async (_name: string, _reset?: boolean) => "",
    onremove = async (_path: string) => {},
    onback = () => {},
  }: {
    /** `GET /api/recent`: newest first, a moved project marked `missing` */
    recent?: any[];
    /** `GET /api/examples`: each with whether it has been built yet */
    examples?: any[];
    busy?: boolean;
    /** the manual's root for this version, from the help corpus */
    docsUrl?: string | null;
    /** the last refused open, in the verb's own words */
    error?: string;
    /** shown over an open project, from the header's Open… */
    hasProject?: boolean;
    /** the package's version, `GET /api/version`; "" until it answers */
    version?: string;
    onnew?: () => void;
    onopen?: (path: string) => Promise<string>;
    onexample?: (name: string, reset?: boolean) => Promise<string>;
    onremove?: (path: string) => Promise<void>;
    onback?: () => void;
  } = $props();

  type Item = { label: string; run: () => void; disabled?: boolean };
  /** the one open row menu: which row, and its items */
  let menu = $state<{ key: string; items: Item[] } | null>(null);
  /** the folder browser, for Open… or for Locate…ing a moved project */
  let browse = $state<{ locate: string | null } | null>(null);

  /** how many recent rows show before Show all: VS Code's and Blender's five */
  const SHOWN = 5;
  let all = $state(false);
  const rows = $derived(all ? recent : recent.slice(0, SHOWN));
  let recentEl = $state<HTMLUListElement | null>(null);

  /** Show the rest, or fold them away.  The rest opens under the keyboard's
   *  focus, since the button has moved to the foot of the longer list. */
  async function toggleAll() {
    all = !all;
    await tick();
    if (all) recentEl?.querySelectorAll<HTMLElement>("button.row")[SHOWN]
      ?.focus({ preventScroll: true });
  }

  const manual = $derived(docsUrl ? `${docsUrl.replace(/\/+$/, "")}/` : null);
  const tutorials = $derived(manual ? `${manual}start/tutorials.html` : null);

  /** A date a person reads, from the list's UTC stamp; "" when it has none. */
  function when(utc: string): string {
    const t = Date.parse(utc);
    if (!Number.isFinite(t)) return "";
    return new Date(t).toLocaleDateString(undefined,
      { day: "numeric", month: "short", year: "numeric" });
  }

  /** The folder a project sits in. */
  function folder(path: string): string {
    const cut = lastSeparator(path);
    return cut > 0 ? path.slice(0, cut) : path;
  }

  function recentItems(entry: any): Item[] {
    return entry.missing
      ? [{ label: "Locate…", run: () => (browse = { locate: entry.path }) },
         { label: "Remove from list", run: () => onremove(entry.path) }]
      : [{ label: "Open", run: () => onopen(entry.path), disabled: busy },
         { label: "Remove from list", run: () => onremove(entry.path) }];
  }

  function exampleItems(ex: any): Item[] {
    return [
      { label: "Open", run: () => onexample(ex.name), disabled: busy },
      // the old Reset: the built copy is thrown away and made again
      { label: "Open a fresh copy", run: () => onexample(ex.name, true),
        disabled: busy || !ex.built },
    ];
  }

  function toggle(key: string, items: Item[]) {
    menu = menu?.key === key ? null : { key, items };
  }

  function choose(item: Item) {
    menu = null;
    item.run();
  }

  function openRecent(entry: any) {
    if (entry.missing) toggle(`r:${entry.path}`, recentItems(entry));
    else onopen(entry.path);
  }

  /** Locate…: open the project where it now is, then drop the stale row. */
  async function located(path: string): Promise<string> {
    const stale = browse?.locate;   // read first: an open replaces this screen
    const refusal = await onopen(path);
    if (!refusal && stale && stale !== path) await onremove(stale);
    return refusal;
  }

  function away(event: MouseEvent) {
    if (!menu) return;
    const target = event.target as HTMLElement | null;
    // a click on the row that owns the menu is that row's own business
    if (target?.closest?.("li")?.dataset.key !== menu.key) menu = null;
  }

  function keydown(event: KeyboardEvent) {
    if (event.key === "Escape" && menu) menu = null;
  }
</script>

<svelte:window onclick={away} onkeydown={keydown} />

<section class="start" aria-label="Start">
  <div class="cols">
    <div class="left">
      <div class="brand">
        <Lockup />
        {#if version}<span class="muted">Version <span class="mono">{version}</span></span>{/if}
      </div>
      <button disabled={busy} onclick={onnew} title="Start a project from a pattern">New project…</button>
      <button class="ghost" disabled={busy} onclick={() => (browse = { locate: null })} title="Open a project on this computer"
        >Open…</button>
      {#if hasProject}
        <button class="ghost" onclick={onback} title="Go back to the open project">Back to the project</button>
      {/if}
      {#if manual}
        <div class="links">
          <a class="link" href={manual} target="_blank" rel="noopener">Manual</a>
          <a class="link" href={tutorials} target="_blank" rel="noopener">Tutorials</a>
        </div>
      {/if}
    </div>

    <div class="right">
      {#if error}<p class="bad">{error}</p>{/if}
      {#if recent.length}
        <h2>Recent</h2>
        <ul bind:this={recentEl}>
          {#each rows as entry (entry.path)}
            {@const key = `r:${entry.path}`}
            <li class:missing={entry.missing} data-key={key}
              oncontextmenu={(e) => { e.preventDefault(); menu = { key, items: recentItems(entry) }; }}>
              <button class="pick row" disabled={busy && !entry.missing} title={entry.path}
                onclick={() => openRecent(entry)}>
                <span class="name">{entry.name.replace(/\.rex$/, "")}</span>
                <span class="muted when">{entry.missing ? "Not found"
                  : entry.in_use ? "In use" : when(entry.opened_utc)}</span>
                <span class="muted sub">{#if entry.phases?.length}<span class="phases"
                  >{#each entry.phases as p, i (i)}{i ? ", " : ""}{p[0]}
                  <SpaceGroup symbol={p[1]} />{/each}</span>{/if}<span class="folder"
                  ><bdi dir="ltr">{folder(entry.path)}</bdi></span></span>
              </button>
              <button class="ghost more" aria-label="More for {entry.name}"
                aria-haspopup="menu" aria-expanded={menu?.key === key}
                onclick={() => toggle(key, recentItems(entry))} title={`More for ${entry.name}`}>⋯</button>
              {#if menu?.key === key}
                {@render menuList(menu.items)}
              {/if}
            </li>
          {/each}
          {#if recent.length > SHOWN}
            <li class="rest">
              <button class="ghost" aria-expanded={all} onclick={toggleAll} title={all ? "List only the newest projects" : "List every recent project"}
                >{all ? "Show fewer" : `Show all ${recent.length}`}</button>
            </li>
          {/if}
        </ul>
      {/if}
      {#if examples.length}
        <h2>Examples</h2>
        <ul>
          {#each examples as ex (ex.name)}
            {@const key = `x:${ex.name}`}
            <li data-key={key}
              oncontextmenu={(e) => { e.preventDefault(); menu = { key, items: exampleItems(ex) }; }}>
              <button class="pick row" disabled={busy} title={ex.description}
                onclick={() => onexample(ex.name)}>
                <span class="name">{ex.title}</span>
                <span class="when"></span>
                <span class="muted sub">{ex.description}</span>
              </button>
              <button class="ghost more" aria-label="More for the {ex.title} example"
                aria-haspopup="menu" aria-expanded={menu?.key === key}
                onclick={() => toggle(key, exampleItems(ex))} title={`More for the ${ex.title} example`}>⋯</button>
              {#if menu?.key === key}
                {@render menuList(menu.items)}
              {/if}
            </li>
          {/each}
        </ul>
      {/if}
    </div>
  </div>
</section>

{#snippet menuList(items: Item[])}
  <div class="menu" role="menu">
    {#each items as item (item.label)}
      <button class="pick" role="menuitem" disabled={item.disabled}
        onclick={() => choose(item)}>{item.label}</button>
    {/each}
  </div>
{/snippet}

{#if browse}
  <Browse mode="open" onclose={() => (browse = null)}
    onopen={browse.locate ? located : onopen} />
{/if}

<style>
  .start {
    height: 100%;
    overflow: auto;
    background: var(--bg);
  }

  /* the prototype's measure: a 188 px left column and the lists beside it,
     centred in at most 940 px */
  .cols {
    display: flex;
    gap: 56px;
    max-width: 940px;
    margin: 0 auto;
    padding: clamp(24px, 9vh, 96px) 32px 48px;
  }

  .left {
    flex: none;
    width: 188px;
    display: flex;
    flex-direction: column;
    gap: var(--s3);
  }

  /* the prototype's: the version 10 px under the wordmark, in the muted ink
     at the secondary size, and 20 px clear of New project… */
  .brand {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: 10px;
    margin-bottom: 20px;
    font-size: var(--text-sm);
  }

  .left > button {
    height: 34px;
    text-align: left;
  }

  .links {
    display: flex;
    gap: 16px;
    margin-top: 20px;
  }

  /* the prototype's links: underlined at rest, in the accent's text role, at
     the weight of the words around them */
  .links a {
    font-weight: 400;
    text-decoration: underline;
    text-underline-offset: 2px;
  }

  .right {
    flex: 1 1 auto;
    min-width: 0;
  }

  /* a refused open says so in view, however far down the list its row is
     (WP-2386) */
  .right > .bad {
    position: sticky;
    top: 0;
    z-index: 4;
    padding: 4px 10px;
    background: var(--bg);
  }

  /* sentence case, the maintainer's heading ruling of 2026-11-06, over the
     app's uppercase section heading (app.css); placed over the rows' text */
  h2 {
    margin: 0 0 4px;
    padding-left: 10px;
    font-size: var(--text-sm);
    font-weight: 500;
    color: var(--muted);
    text-transform: none;
    letter-spacing: normal;
  }

  ul {
    list-style: none;
    margin: 0 0 28px;
    padding: 0;
  }

  li {
    position: relative;
  }

  /* the `.pick` register gives up its box, so the row carries its own hover
     (gui/CLAUDE.md, the examples' rule) */
  .row {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    column-gap: 16px;
    width: 100%;
    padding: 7px 44px 7px 10px;
    border-radius: 8px;
    cursor: pointer;
  }

  .row:hover:not(:disabled) {
    background: color-mix(in srgb, var(--fg) 5%, var(--panel));
  }

  .name {
    font-weight: 500;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .when {
    font-size: var(--text-sm);
    white-space: nowrap;
    align-self: center;
  }

  .sub {
    grid-column: 1 / -1;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .sub:has(.folder) {
    display: flex;
    align-items: baseline;
    gap: 12px;
  }

  .phases,
  .folder {
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .phases {
    flex: none;
    max-width: 60%;
  }

  /* a long path is cut at its start, because its end tells two projects of one
     name apart; the <bdi> keeps the path itself left to right */
  .folder {
    min-width: 0;
    direction: rtl;
  }

  /* the button stands over the rows' text */
  .rest {
    padding: 4px 10px 0;
  }

  .missing .name {
    color: var(--muted);
  }

  /* shown on hover, on focus and while its menu is open; opacity, so its
     appearing moves nothing */
  .more {
    position: absolute;
    right: 8px;
    top: 50%;
    transform: translateY(-50%);
    opacity: 0;
  }

  li:hover .more,
  .more:focus-visible,
  .more[aria-expanded="true"] {
    opacity: 1;
  }

  .menu {
    position: absolute;
    right: 8px;
    top: calc(100% - 4px);
    z-index: 5;
    display: flex;
    flex-direction: column;
    min-width: 180px;
    padding: 4px;
    background: var(--panel);
    border: 1px solid var(--line);
    border-radius: 8px;
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.18);
  }

  .menu .pick {
    padding: 6px 10px;
    border-radius: var(--r-control);
  }

  .menu .pick:hover:not(:disabled) {
    background: color-mix(in srgb, var(--fg) 6%, var(--panel));
  }

  .menu .pick:disabled {
    color: var(--muted);
  }

  /* below 640 px the two columns stack (the round-9 design) */
  @media (max-width: 640px) {
    .cols {
      flex-direction: column;
      gap: 24px;
      padding: 24px 16px;
    }

    .left {
      width: auto;
      flex-direction: row;
      flex-wrap: wrap;
      align-items: center;
    }

    .brand,
    .links {
      flex-basis: 100%;
    }

    .brand {
      margin-bottom: 4px;
    }


    .links {
      margin-top: 4px;
    }
  }
</style>
