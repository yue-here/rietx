<script lang="ts">
  /**
   * The project bar (WP-2438): the projects of one folder, each with its
   * state, and a click opens one.
   *
   * It is drawn one of two ways. **Docked**, it takes a place left of the
   * graphs. **Floating**, it lies over them and moves nothing (`gui/STYLE.md`
   * principle 4), which is how a window too narrow for all three has it, and
   * how a pointer resting on the bar's button calls it up. The frame decides
   * which (`next/projectbar.ts:barDocks`), since the frame has the button.
   *
   * The rows are in name order, so opening one moves none of them under the
   * pointer. Its keys are WAI-ARIA's for a tree view. Under a project are the
   * copies an agent works in and the project's files (`treeRows`), folded
   * until its arrow is clicked. A file shows in the platform's file manager,
   * and a copy shows its project with the agent's work in History.
   */
  import { tick } from "svelte";

  import { api } from "../api";
  import { BUSY, folderOf, projectStem, revealLabel } from "../lib/filemenu";
  import { heldRow, rowTip, treeKey, treeRows, underTip, type ProjectListing, type ProjectRow, type TreeRow } from "./projectbar";
  import Browse from "../panels/Browse.svelte";
  import Menu, { type MenuAt, type MenuItem } from "./Menu.svelte";

  let {
    listing,
    current,
    docked,
    busy = false,
    failed = "",
    unfolded = new Set(),
    onfold = () => {},
    onopen,
    onwork = () => {},
    onnew,
    onremove,
    onclose,
    onsay = () => {},
    onenter = () => {},
    onleave = () => {},
  }: {
    /** `GET /api/projects`, or null until its first answer */
    listing: ProjectListing | null;
    /** the open project's path */
    current: string | null;
    docked: boolean;
    /** a run is in flight, so no other project opens */
    busy?: boolean;
    /** why the list could not be read */
    failed?: string;
    /** the rows whose own rows show, by `TreeRow.key`. The frame keeps them,
     *  since a bar the pointer called up is drawn anew each time */
    unfolded?: ReadonlySet<string>;
    onfold?: (key: string, open: boolean) => void;
    /** opens a project; the answer is the refusal's words, or "" */
    onopen: (path: string) => Promise<string>;
    /** shows the agent's work on the open project */
    onwork?: () => void;
    onnew: () => void;
    onremove: (path: string) => Promise<void>;
    /** put a floating bar away; `back` hands the focus to its button */
    onclose: (back: boolean) => void;
    /** the Python a click ran, for the Console */
    onsay?: (code: string) => void;
    onenter?: (event: PointerEvent) => void;
    onleave?: (event: PointerEvent) => void;
  } = $props();

  let el: HTMLElement | undefined = $state();
  let menu = $state<{ row: ProjectRow; at: MenuAt; anchor: HTMLElement | null } | null>(null);
  let browse = $state<string | null>(null);
  let refusal = $state("");
  let opening = $state(false);
  // a refusal is about the project that did not open, so it goes once one has:
  // the dialog over a project in use opens it from outside the bar
  $effect(() => {
    void current;
    refusal = "";
  });

  const groups = $derived(listing ? [
    { label: listing.folder ? projectFolder(listing.folder) : "Projects", rows: listing.projects, first: true },
    { label: "Elsewhere", rows: listing.elsewhere, first: false },
  ].filter((g) => g.rows.length).map((g) => ({ ...g, rows: treeRows(g.rows, unfolded) })) : []);
  const rows = $derived(groups.flatMap((g) => g.rows));
  const outside = $derived(new Set(listing?.elsewhere.map((r) => r.path) ?? []));

  /** The one row Tab stops at: the last the keyboard was on, else the open
   *  project's. */
  let stop = $state<string | null>(null);
  const tabbed = $derived(rows.some((r) => r.key === stop) ? stop
    : rows.some((r) => r.key === current) ? current : rows[0]?.key ?? null);

  function projectFolder(path: string): string {
    return path.slice(folderOf(path).length).replace(/^[\\/]/, "") || path;
  }

  /** Whether something the bar opened holds it: a row's menu, or the folder
   *  browser. The frame asks before it puts a hovered bar away. */
  export const holds = (): boolean => !!menu || !!browse || opening;

  /** Put the keyboard on the open project's row, for a bar opened by key. */
  export async function focus() {
    await tick();
    (tabStop() ?? el)?.focus();
  }
  const tabStop = () => el?.querySelector<HTMLElement>("[role=treeitem][tabindex='0']");
  // opened before its first list is in, the bar holds the focus until then
  $effect(() => {
    if (rows.length && el && document.activeElement === el) tabStop()?.focus();
  });

  /** A row picked while another project was still opening: it opens next, so
   *  no click is lost. The newest pick is the one meant. `work` is a pick of
   *  an agent's copy under it. */
  let picked: { row: ProjectRow; work: boolean } | null = null;

  async function open(row: ProjectRow, event?: MouseEvent, work = false) {
    refusal = "";
    if (opening) return void (picked = { row, work });
    if (row.missing) return void showMenu(row, event?.currentTarget as HTMLElement);
    if (heldRow(row, busy, current)) return;
    if (row.path !== current) {
      opening = true;
      try {
        refusal = await onopen(row.path);
      } finally {
        opening = false;
      }
      const then = picked;
      picked = null;
      if (then && then.row.path !== row.path) return void open(then.row, undefined, then.work);
      if (refusal) return;
      work ||= !!then?.work;
    }
    if (work) onwork();
    if (!docked) onclose(!!el?.contains(document.activeElement));
  }

  /** A click on a row, or Enter on it. */
  function pick(row: TreeRow, event: MouseEvent) {
    if (row.kind === "project") void open(row.project, event);
    else if (row.kind === "copy") void open(row.project, event, true);
    else if (row.kind === "files") fold(row);
    else void reveal(row.key);
  }

  function fold(row: TreeRow) {
    onfold(row.key, !row.open);
    // the keyboard goes on from the row, never from its arrow, whose keys are
    // the window's, nor from a row that has just gone
    stop = row.key;
    rowOf(row.key)?.focus();
  }
  const rowOf = (key: string) => [...el?.querySelectorAll<HTMLElement>("[role=treeitem]") ?? []]
    .find((item) => item.dataset.key === key);

  async function reveal(path: string) {
    refusal = "";
    try {
      onsay(`subprocess.Popen(${JSON.stringify((await api.revealProject(path)).command)})`);
    } catch (error) {
      refusal = (error as Error).message;
    }
  }

  /** Locate…: open the project where it now is, then drop the stale row. */
  async function located(path: string): Promise<string> {
    const stale = browse;
    const said = await onopen(path);
    if (!said && stale && stale !== path) await onremove(stale);
    if (!said && !docked) onclose(true);
    return said;
  }

  const mac = typeof navigator !== "undefined" && /Mac|iPhone|iPad/.test(navigator.platform ?? "");
  const windows = typeof navigator !== "undefined" && /Win/.test(navigator.platform ?? "");

  function items(row: ProjectRow): MenuItem[] {
    // a project of the listed folder is listed for being there, so only a
    // recent one from elsewhere, or one that has moved, can be taken off
    const remove = row.path !== current && (row.missing || outside.has(row.path))
      ? [{ id: "remove", label: "Remove from list", title: "Take it off the recent list. The project itself is kept" }] : [];
    const why = heldRow(row, busy, current);
    return row.missing
      ? [{ id: "locate", label: "Locate…", disabled: !!why, title: why || "Find where the project is now" }, ...remove]
      : [{ id: "open", label: "Open", disabled: !!why || row.path === current,
           title: why || (row.path === current ? "This project is open" : "Open this project") },
         ...remove,
         { id: "reveal", label: revealLabel(mac, windows), title: "Show the project's folder" }];
  }

  function showMenu(row: ProjectRow, from: HTMLElement | null, event?: MouseEvent) {
    const box = from?.getBoundingClientRect();
    // a right click carries its place; the keyboard's menu key has none
    const placed = event && (event.clientX || event.clientY);
    menu = { row, anchor: from,
      at: placed ? { x: event.clientX, y: event.clientY } : { x: (box?.left ?? 0) + 12, y: box?.bottom ?? 0 } };
  }

  async function choose(id: string) {
    const row = menu?.row;
    if (!row) return;
    refusal = "";
    if (id === "open") void open(row);
    else if (id === "remove") await onremove(row.path);
    else if (id === "locate") browse = row.path;
    else if (id === "reveal") await reveal(row.path);
  }

  function keydown(event: KeyboardEvent) {
    if (event.metaKey || event.ctrlKey || event.altKey) return;
    const item = (event.target as HTMLElement).closest<HTMLElement>("[role=treeitem]");
    if (!item) return;
    const at = rows.findIndex((r) => r.key === item.dataset.key);
    const to = treeKey(event.key, at, rows);
    // a letter is the tree's here, never the window's shortcut of that letter,
    // whether or not a row begins with it: `r` refines and `x` fixes
    if (to !== null || /^\p{L}$/u.test(event.key)) event.stopPropagation();
    if (to === null) return;
    event.preventDefault();
    if (typeof to !== "number") return fold(rows[at]);
    stop = rows[to].key;
    rowOf(rows[to].key)?.focus();
  }

  /** Esc puts a floating bar away, and only that: a menu or a dialog over it
   *  goes first, and so does a field being typed in, the palette's among them.
   *  Read on the way down, before any has closed itself. */
  function escape(event: KeyboardEvent) {
    if (event.key !== "Escape" || docked) return;
    if (document.querySelector(".rx-menu, [role=menu], [role=dialog]")) return;
    if ((event.target as Element | null)?.closest?.(
      "input:not([type=checkbox]):not([type=radio]):not([type=range]), textarea, [contenteditable=true]")) return;
    event.stopPropagation();
    event.preventDefault();
    onclose(!!el?.contains(document.activeElement));
  }
</script>

<svelte:window onkeydowncapture={escape} />

<aside class="bar" class:docked bind:this={el} aria-label="Projects" tabindex="-1"
  onpointerenter={onenter} onpointerleave={onleave}>
  <div class="head">
    <h2 title={listing?.folder ?? undefined}>{listing?.folder ? projectFolder(listing.folder) : "Projects"}</h2>
    <button class="ib" aria-label="New project" disabled={busy} onclick={onnew}
      title={busy ? BUSY : "Start a new project"}>
      <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 3v10M3 8h10" /></svg></button>
  </div>
  {#if !listing}
    <p class="muted">{failed || "Reading the folder…"}</p>
  {:else}
    <!-- the keys are the rows', which hold the focus -->
    <div class="tree" role="tree" aria-label="Projects" tabindex="-1" onkeydown={keydown}>
      {#each groups as g (g.label + g.first)}
        <div role="group" aria-label={g.label}>
          <!-- read once, as the group's name -->
          <!-- svelte-ignore a11y_hidden -->
          {#if !g.first}<h3 aria-hidden="true">{g.label}</h3>{/if}
          {#each g.rows as row (row.key)}
            {@const project = row.project}
            {@const top = row.kind === "project"}
            {@const held = row.kind === "project" || row.kind === "copy" ? heldRow(project, busy, current) : ""}
            {@const isOpen = top && project.path === current}
            <div class="item" class:current={isOpen} role="none" style:--level={row.level}
              oncontextmenu={(e) => { if (!top) return; e.preventDefault();
                showMenu(project, e.currentTarget.querySelector("[role=treeitem]"), e); }}>
              {#if top && row.open !== null}
                <button class="pick twist" tabindex="-1" aria-label="What is under {row.name}"
                  title={row.open ? `Fold ${row.name}` : `Show the agent's copies and the files of ${row.name}`}
                  onclick={() => fold(row)}><span class="chev" class:down={row.open} aria-hidden="true">›</span></button>
              {/if}
              <!-- its level and place are said here, since the rows are drawn flat -->
              <button class="pick row" class:held role="treeitem" aria-selected={isOpen}
                aria-level={row.level} aria-posinset={row.at} aria-setsize={row.of} aria-expanded={row.open ?? undefined}
                aria-disabled={held ? true : undefined} data-key={row.key}
                tabindex={row.key === tabbed ? 0 : -1} title={top ? rowTip(project, held) : underTip(row, held, revealLabel(mac, windows))}
                onfocus={() => (stop = row.key)} onclick={(e) => pick(row, e)}>
                {#if row.kind === "files"}<span class="chev" class:down={row.open} aria-hidden="true">›</span>{/if}
                <span class="name" class:gone={project.missing}>{row.name || projectStem(project.path)}</span>
                <span class="state">{row.state}</span>
              </button>
              {#if top}
                <button class="ib more" tabindex="-1" aria-label="More for {row.name}" aria-haspopup="menu"
                  aria-expanded={menu?.row.path === project.path} title={`More for ${row.name}`}
                  onclick={(e) => (menu ? (menu = null) : showMenu(project, e.currentTarget))}>⋯</button>
              {/if}
            </div>
            {#if row.kind === "files" && row.open && project.files?.length === 0}
              <p class="muted none">No files</p>
            {/if}
          {/each}
        </div>
      {/each}
    </div>
  {/if}
  {#if refusal}<p class="bad" role="alert">{refusal}</p>{/if}

  {#if menu}
    <Menu at={menu.at} label="{menu.row.name}'s menu" anchor={menu.anchor} items={items(menu.row)}
      onchoose={(id) => void choose(id)} onclose={() => (menu = null)} />
  {/if}
  {#if browse}
    <Browse mode="open" onclose={() => (browse = null)} onopen={located} />
  {/if}
</aside>

<style>
  .bar {
    flex: none;
    box-sizing: border-box;
    width: var(--project-bar);
    min-height: 0;
    display: flex;
    flex-direction: column;
    border-right: 1px solid var(--line);
    background: var(--bg);
  }

  /* over the panes and what they float, under the menus and the dialogs */
  .bar:not(.docked) {
    position: absolute;
    inset: 0 auto 0 0;
    z-index: 8;
    max-width: 100%;
    background: var(--panel);
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.18);
  }

  .bar:focus {
    outline: none;
  }

  .head {
    flex: none;
    display: flex;
    align-items: center;
    gap: 8px;
    height: var(--tab-h);
    padding: 0 6px 0 24px;
  }

  h2 {
    flex: 1 1 0;
    min-width: 0;
    margin: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    font-size: var(--text);
  }

  h3 {
    margin: 0;
    padding: 12px 12px 4px 24px;
    color: var(--muted);
  }

  .tree {
    flex: 1 1 auto;
    min-height: 0;
    padding-bottom: 8px;
    overflow: hidden auto;
  }

  .item {
    position: relative;
  }

  .row {
    display: flex;
    align-items: center;
    gap: 8px;
    width: 100%;
    height: var(--row-h);
    padding: 0 34px 0 calc(8px + 16px * var(--level));
    white-space: nowrap;
  }

  /* the arrows hang in the gutter left of the names, which share one edge at
     each level */
  .twist {
    position: absolute;
    top: 0;
    left: 3px;
    z-index: 1;
    width: 20px;
    height: 100%;
    cursor: pointer;
  }

  .chev {
    display: block;
    width: 12px;
    color: var(--muted);
    text-align: center;
    transition: transform 0.1s;
  }

  .twist .chev {
    margin: 0 auto;
  }

  .row > .chev {
    flex: none;
    margin: 0 -4px 0 -16px;
  }

  .chev.down {
    transform: rotate(90deg);
  }

  .none {
    padding: 4px 12px 4px 56px;
  }

  .current > .row {
    background: color-mix(in srgb, var(--accent) 12%, transparent);
    box-shadow: inset 3px 0 0 var(--accent);
  }

  @media (hover: hover) {
    .item:not(.current) > .row:hover:not(.held) {
      background: var(--hover);
    }
  }

  .row:focus-visible {
    outline-offset: -2px;
  }

  .name {
    flex: 1 1 0;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .state {
    flex: none;
    color: var(--muted);
    font-variant-numeric: tabular-nums;
  }

  .gone {
    color: var(--muted);
  }

  .held {
    opacity: 0.45;
    cursor: default;
  }

  /* shown on hover, on focus and while its menu is open; opacity, so its
     appearing moves nothing */
  .more {
    position: absolute;
    top: 50%;
    right: 4px;
    transform: translateY(-50%);
    opacity: 0;
  }

  .item:hover > .more,
  .item:focus-within > .more,
  .more[aria-expanded="true"] {
    opacity: 1;
  }

  .muted,
  .bad {
    margin: 0;
    padding: 8px 12px;
    overflow-wrap: anywhere;
  }

  .bad {
    flex: none;
    max-height: 40%;
    overflow: auto;
    border-top: 1px solid var(--line);
  }
</style>
