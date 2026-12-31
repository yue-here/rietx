<script lang="ts">
  /**
   * The project bar (WP-2438): the projects of one folder, each with its
   * state, and a click opens one.
   *
   * It is drawn one of two ways. **Docked**, it takes a place left of the
   * graphs. **Floating**, it lies over them and moves nothing (`gui/STYLE.md`
   * principle 4), which is how a click calls it up in a window too narrow for
   * all three, and a pointer resting on its button in any. The frame decides
   * which (`next/projectbar.ts:barDocks`), since the frame has the button.
   *
   * The rows are in name order, so opening one moves none of them under the
   * pointer. Its keys are WAI-ARIA's for a tree view. Under a project are the
   * copies an agent works in and the project's files (`treeRows`), folded
   * until its arrow is clicked. A file shows in the platform's file manager,
   * and a copy shows its project with the agent's work in History.
   *
   * In a window that watches a folder the rows are the folder's runs
   * (`next/runbar.ts`), newest first, and a click shows one.
   */
  import { tick, untrack } from "svelte";

  import { api } from "../api";
  import { BUSY, folderOf, projectStem, revealLabel } from "../lib/filemenu";
  import { heldRow, rowTip, treeKey, treeRows, underTip, type ProjectListing, type ProjectRow, type ProjectTreeRow, type TreeRow } from "./projectbar";
  import { heldStill, runRows, runTip, type RunListing } from "./runbar";
  import Browse from "../panels/Browse.svelte";
  import Menu, { type MenuAt, type MenuItem } from "./Menu.svelte";

  let {
    listing = null,
    current,
    docked,
    busy = false,
    failed = "",
    unfolded = new Set(),
    onfold = () => {},
    onopen = async () => "",
    onwork = () => {},
    onnew = () => {},
    onremove = async () => {},
    runs,
    following = false,
    onrun = async () => "",
    onclose,
    onsay = () => {},
    onenter = () => {},
    onleave = () => {},
  }: {
    /** `GET /api/projects`, or null until its first answer */
    listing?: ProjectListing | null;
    /** the open project's path, or the id of the run on screen */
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
    onopen?: (path: string) => Promise<string>;
    /** shows the agent's work on the open project */
    onwork?: () => void;
    onnew?: () => void;
    onremove?: (path: string) => Promise<void>;
    /** in a window that watches a folder, its runs, or null until the first
     *  answer. The bar then lists these and no projects */
    runs?: RunListing | null;
    /** the window follows the newest run, so the row on screen changes by itself */
    following?: boolean;
    /** shows a run; the answer is the refusal's words, or "" */
    onrun?: (id: string) => Promise<string>;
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

  const ofRuns = $derived(runs !== undefined);
  const noun = $derived(ofRuns ? "Runs" : "Projects");
  const folder = $derived(ofRuns ? runs?.folder : listing?.folder);
  /** the pointer is on the rows, so a run that begins waits (`heldStill`) */
  let over = $state(false);
  let drawn = $state.raw<RunListing | null>(null);
  $effect.pre(() => {
    const [now, still] = [runs, over];
    untrack(() => (drawn = now && drawn && still ? heldStill(drawn, now) : now ?? null));
  });

  const groups = $derived<{ label: string; first: boolean; rows: TreeRow[] }[]>(ofRuns
    ? drawn ? [{ label: projectFolder(drawn.folder), first: true, rows: runRows(drawn.runs) }] : []
    : listing ? [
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
  export const holds = (): boolean => !!menu || asks();
  /** The same without the menu, which a resize closes. */
  export const asks = (): boolean => !!browse || opening;

  /** Put the keyboard on the open project's row, for a bar opened by key. */
  export async function focus() {
    await tick();
    (tabStop() ?? el)?.focus();
  }
  /** The run on screen is kept in sight: as the bar opens, and as the window
   *  follows on to another. A list the person scrolled away stays there. */
  let sight: string | null = null;
  $effect(() => {
    if (!ofRuns || !rows.length || current === sight) return;
    const [was, now] = [sight && rowOf(sight), current && rowOf(current)];
    if (!now) return; // not listed yet
    if (!sight || (following && !untrack(() => over) && was && inSight(was))) now.scrollIntoView?.({ block: "nearest" });
    sight = current;
  });
  function inSight(row: HTMLElement): boolean {
    const [r, t] = [row.getBoundingClientRect(), row.closest(".tree")!.getBoundingClientRect()];
    return r.bottom > t.top && r.top < t.bottom;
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
    if (row.kind === "run") void show(row.key);
    else if (row.kind === "project") void open(row.project, event);
    else if (row.kind === "copy") void open(row.project, event, true);
    else if (row.kind === "files") fold(row);
    else void reveal(row.key);
  }

  async function show(id: string) {
    refusal = await onrun(id);
    if (!refusal && !docked) onclose(!!el?.contains(document.activeElement));
  }

  function tipOf(row: ProjectTreeRow, held: string): string {
    return row.kind === "project" ? rowTip(row.project, held) : underTip(row, held, revealLabel(mac, windows));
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

<aside class="bar" class:docked class:runs={ofRuns} bind:this={el} aria-label={noun} tabindex="-1"
  onpointerenter={onenter} onpointerleave={onleave}>
  <!-- a tip over the rows would cover the next one to read -->
  <div class="head" data-tip-side="right">
    <h2 title={folder ?? undefined}>{folder ? projectFolder(folder) : noun}</h2>
    {#if !ofRuns}<button class="ib" aria-label="New project" disabled={busy} onclick={onnew}
      title={busy ? BUSY : "Start a new project"}>
      <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 3v10M3 8h10" /></svg></button>{/if}
  </div>
  {#if ofRuns ? !drawn : !listing}
    <p class="muted">{failed || "Reading the folder…"}</p>
  {:else}
    <!-- the keys are the rows', which hold the focus -->
    <div class="tree" data-tip-side="right" role="tree" aria-label={noun} tabindex="-1" onkeydown={keydown}
      onpointerenter={(e) => (over = e.pointerType === "mouse")} onpointerleave={() => (over = false)}>
      {#each groups as g (g.label + g.first)}
        <div role="group" aria-label={g.label}>
          <!-- read once, as the group's name -->
          <!-- svelte-ignore a11y_hidden -->
          {#if !g.first}<h3 aria-hidden="true">{g.label}</h3>{/if}
          {#each g.rows as row (row.key)}
            {@const project = row.kind === "run" ? null : row.project}
            {@const top = row.kind === "project"}
            {@const held = row.kind === "project" || row.kind === "copy" ? heldRow(row.project, busy, current) : ""}
            {@const isOpen = (top || row.kind === "run") && row.key === current}
            <div class="item" class:current={isOpen} role="none" style:--level={row.level}
              oncontextmenu={(e) => { if (row.kind !== "project") return; e.preventDefault();
                showMenu(row.project, e.currentTarget.querySelector("[role=treeitem]"), e); }}>
              {#if top && row.open !== null}
                <button class="pick twist" tabindex="-1" aria-label="What is under {row.name}"
                  title={row.open ? `Fold ${row.name}` : `Show the agent's copies and the files of ${row.name}`}
                  onclick={() => fold(row)}><span class="chev" class:down={row.open} aria-hidden="true">›</span></button>
              {/if}
              <!-- its level and place are said here, since the rows are drawn flat -->
              <button class="pick row" class:held role="treeitem" aria-selected={isOpen}
                aria-level={row.level} aria-posinset={row.at} aria-setsize={row.of} aria-expanded={row.open ?? undefined}
                aria-disabled={held ? true : undefined} data-key={row.key}
                tabindex={row.key === tabbed ? 0 : -1} title={row.kind === "run" ? runTip(row.run, () => row.started) : tipOf(row, held)}
                onfocus={() => (stop = row.key)} onclick={(e) => pick(row, e)}>
                {#if row.kind === "files"}<span class="chev" class:down={row.open} aria-hidden="true">›</span>{/if}
                <span class="name" class:gone={project?.missing} class:tailed={row.tail}
                  style:min-width={row.tail ? `${Math.min(3, row.name.length)}ch` : undefined}>{row.name || (project && projectStem(project.path))}</span>
                {#if row.tail}<span class="tail">{row.tail}</span>{/if}
                <span class="state">{row.state}</span>
              </button>
              {#if row.kind === "project"}
                <button class="ib more" tabindex="-1" aria-label="More for {row.name}" aria-haspopup="menu"
                  aria-expanded={menu?.row.path === row.project.path} title={`More for ${row.name}`}
                  onclick={(e) => (menu ? (menu = null) : showMenu(row.project, e.currentTarget))}>⋯</button>
              {/if}
            </div>
            {#if row.kind === "files" && row.open && row.project.files?.length === 0}
              <p class="muted none">No files</p>
            {/if}
          {/each}
        </div>
      {/each}
      {#if drawn?.older}<p class="muted">{drawn.older} older run{drawn.older === 1 ? " is" : "s are"} not listed</p>{/if}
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

  /* a run has nothing under it and no menu, so its row keeps no room for the
     arrow or the ⋯ */
  .runs .row {
    padding: 0 12px;
  }

  .runs .head {
    padding-left: 12px;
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

  /* the name gives its width up first, down to its first letters, then the
     tail, and the state never */
  .name.tailed {
    flex: 0 1000 auto;
  }

  .tail {
    flex: 1 1 auto;
    min-width: 0;
    margin-left: -8px; /* the row's gap */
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
