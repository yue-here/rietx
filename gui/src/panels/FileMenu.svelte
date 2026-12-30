<script lang="ts">
  /**
   * The File menu, on the project's name in the top bar (WP-2133).
   *
   * The maintainer's save model A (2026-11-07): work saves itself, so there is
   * no Save, and ⌘S only says "Saved". The menu acts on the project's folder:
   * Save a copy… copies it with its history and the window stays on this one,
   * Rename… edits the name in place, Move to… picks a folder, Close returns to
   * the start screen. Export writes the server's export kinds into a folder
   * the person picks, starting in the server's `save_in`. A browser cannot show the
   * system's save dialog, so every folder comes from the folder browser
   * (WP-1205), which is confined to the home and working directories.
   *
   * The menu, its submenus, the dialogs and the toast are all overlays in
   * viewport coordinates: the header clips its project line, and no click
   * here may move the layout (the maintainer's rule of 2026-11-07). The rename
   * box is laid over the name for the same reason.
   */
  import { ApiError, api } from "../api";
  import { EXPORT_KINDS, FOREIGN_LABEL, FOREIGN_ROW, PROGRAMS, type Entry, type ExportKind,
           type LostGroup, type MenuItem, type Picture, LOST_HEADING, fileMenu, folderOf, lostFirst,
           lostState,
           projectStem, projectTip, shortcut } from "../lib/filemenu";
  import Browse from "./Browse.svelte";
  import { py } from "../lib/py";
  import { tip } from "../lib/keys";

  let {
    project = null,
    busy = false,
    hasResult = false,
    unfitted = false,
    outdated = "",
    unwritable = {},
    hasSeries = false,
    say = (_line: string) => {},
    onnew = () => {},
    onopen = async (_path: string) => "",
    onproject = (_doc: any) => {},
    onclosed = () => {},
    script = null,
    pictures = [],
    onpicture = (_id: string) => {},
  }: {
    /** `GET /api/project`, or null on the start screen */
    project?: any;
    busy?: boolean;
    hasResult?: boolean;
    /** the drawn curve is calculated at a step no fit gave (WP-2406) */
    unfitted?: boolean;
    outdated?: string;
    /** the server's reason, by export kind, no file may state it (WP-1990) */
    unwritable?: Partial<Record<ExportKind["kind"], string>>;
    /** a series answer is loaded, so its table can be exported (WP-2243 task 12) */
    hasSeries?: boolean;
    say?: (line: string) => void;
    onnew?: () => void;
    onopen?: (path: string) => Promise<string>;
    /** a rename or a move answered with the project document */
    onproject?: (doc: any) => void;
    onclosed?: () => void;
    /** the session as a script, where the page keeps its calls (WP-2212) */
    script?: (() => string) | null;
    /** the graphs' pictures, listed under Export where a page draws them
     *  (the rebuilt page, WP-2378); today's page hands in none */
    pictures?: readonly Picture[];
    /** one of `pictures` was chosen: the page's graph saves it */
    onpicture?: (id: string) => void;
  } = $props();

  const mac = typeof navigator !== "undefined" && /Mac|iPhone|iPad/.test(navigator.platform ?? "");
  const windows = typeof navigator !== "undefined" && /Win/.test(navigator.platform ?? "");

  let trigger = $state<HTMLButtonElement | null>(null);
  let menuEl = $state<HTMLDivElement | null>(null);
  /** where the menu and its open submenu sit, in viewport pixels */
  let menuAt = $state<{ left: number; top: number } | null>(null);
  let sub = $state<{ id: string; left: number; top: number } | null>(null);
  let recent = $state<any[]>([]);
  let renaming = $state(false);
  let renameText = $state("");
  let renameEl = $state<HTMLInputElement | null>(null);
  /** the Save a copy and Export dialogs, which share one shape. `foreign` is
   *  the one dialog for another program's input (WP-2378): `lost` is what the
   *  chosen program's file does not state, `null` while it is asked, and
   *  `manual` the manual's section on that program */
  let dialog = $state<{ kind: "copy" | ExportKind; name: string; where: string;
                        error: string; replace: boolean; working: boolean;
                        foreign?: boolean; lost?: LostGroup[] | null;
                        manual?: string } | null>(null);
  /** the preview in flight, so an older program's answer is dropped */
  let previewSeq = 0;
  /** the folder browser, and what it was opened for */
  let browse = $state<null | "open" | "move" | "where">(null);
  let toast = $state<{ text: string; left: number; top: number } | null>(null);
  let toastTimer: ReturnType<typeof setTimeout> | undefined;

  const path = $derived<string | null>(project?.path ?? null);
  const name = $derived(path ? projectStem(path) : "");
  /** where Save a copy and Export start: beside the project, or the home
   *  folder where the server may not write beside it */
  const saveIn = $derived<string>(project?.save_in ?? (path ? folderOf(path) : ""));
  const items = $derived(fileMenu({
    hasProject: !!project, busy, hasResult, unfitted, outdated, unwritable, hasSeries, nPhases: project?.n_phases ?? 0,
    method: project?.method ?? "", hasAtoms: project?.has_atoms ?? true, recent, current: path, mac, windows, scriptable: !!script,
    pictures, scratchOf: project?.scratch_of ?? null,
  }));
  const subItems = $derived<Entry[]>(
    sub ? ((items.find((e) => e !== "-" && e.id === sub!.id) as MenuItem)?.sub ?? []) : []);

  async function openMenu() {
    if (menuAt) return closeMenu();
    const r = trigger!.getBoundingClientRect();
    menuAt = { left: r.left, top: r.bottom + 4 };
    await loadRecent();
  }

  /** Read the recent list again: the menu does on opening, and the palette,
   *  which lists the menu's rows, does on opening too. */
  export async function loadRecent() {
    try {
      recent = (await api.recent()).recent ?? [];
    } catch {
      recent = [];
    }
  }

  function closeMenu() {
    menuAt = null;
    sub = null;
  }

  function showSub(item: MenuItem, el: HTMLElement) {
    if (!item.sub || item.disabled) return;
    const r = el.getBoundingClientRect();
    // to the right of the item; to its left where the window ends first
    const left = r.right + 220 > window.innerWidth ? r.left - 222 : r.right + 2;
    sub = { id: item.id, left, top: r.top - 5 };
  }

  function flash(text: string, ms = 1600) {
    const r = trigger?.getBoundingClientRect();
    toast = { text, left: r?.left ?? 8, top: (r?.bottom ?? 40) + 6 };
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => (toast = null), ms);
  }

  function refused(error: unknown): string {
    const message = error instanceof ApiError ? error.message : String(error);
    say(`refused: ${message}`);
    return message;
  }

  function choose(item: MenuItem) {
    if (item.disabled) return;
    if (item.sub) return;
    closeMenu();
    const id = item.id;
    if (id === "new") onnew();
    else if (id === "open") browse = "open";
    else if (id.startsWith("recent:")) {
      onopen(id.slice("recent:".length)).then((error) => { if (error) flash(error, 4000); });
    }
    else if (id === "recent-clear") clearRecent();
    else if (id === "copy") startCopy();
    else if (id === "rename") startRename();
    else if (id === "move") browse = "move";
    else if (id === "reveal") reveal();
    else if (id === FOREIGN_ROW) startForeign();
    else if (id.startsWith("export:")) startExport(id.slice("export:".length));
    else if (id.startsWith("picture:")) onpicture(id.slice("picture:".length));
    else if (id === "close") close();
  }

  async function clearRecent() {
    try {
      recent = (await api.clearRecent()).recent ?? [];
      say("session.recent_clear()");
    } catch (error) {
      flash(refused(error), 4000);
    }
  }

  /** Show in Finder (WP-2378): the server runs the platform's own command on
   *  the open project's folder, the one thing a page cannot do itself. */
  async function reveal() {
    try {
      const out = await api.revealProject();
      say(`subprocess.Popen(${JSON.stringify(out.command)})`);
      if (out.scratch_of) flash("Showing the scratch copy", 2400);
    } catch (error) {
      flash(refused(error), 4000);
    }
  }

  function startCopy() {
    if (!path || busy) return;
    dialog = { kind: "copy", name: `${name} copy`, where: saveIn, error: "",
               replace: false, working: false };
  }

  /** A menu label inside a sentence: only its first letter drops, so a
   *  proper name in it (Python) keeps its capital. */
  function lowerFirst(label: string): string {
    return label.charAt(0).toLowerCase() + label.slice(1);
  }

  /** The menu's rows, for the palette (WP-2214 row 242: the palette holds
   *  every command), and a row's verb by its id, as a click on it runs it. */
  export function rows(): Entry[] {
    return items;
  }

  export function runRow(id: string) {
    const find = (entries: Entry[]): MenuItem | null => {
      for (const e of entries) {
        if (e === "-") continue;
        if (e.id === id) return e;
        const inner = e.sub ? find(e.sub) : null;
        if (inner) return inner;
      }
      return null;
    };
    const item = find(items);
    if (item) choose(item);
  }

  /** Open the Export dialog for one kind. Exported so a panel's own button
   *  reaches the same dialog: the Series panel's Save table… (WP-2243 task 12). */
  export function startExport(kind: string) {
    const k = EXPORT_KINDS.find((e) => e.kind === kind);
    if (!k || !path) return;
    // the script and the other programs' inputs are named after the project,
    // as the prototype names the script
    const file = k.kind === "script" ? `${name}.py` : "ext" in k ? `${name}${k.ext}` : k.file;
    dialog = { kind: k, name: file, where: saveIn,
               error: "", replace: false, working: false };
  }

  /** The one dialog for another program's input (the maintainer's ruling of
   *  2026-12-17, WP-2378): pick the program, read what its file cannot hold,
   *  and export anyway. The list is the writer's own, from a write the server
   *  throws away, so it cannot say what the file does not do. */
  export function startForeign(kind: string = PROGRAMS[0].kind) {
    const k = PROGRAMS.find((e) => e.kind === kind);
    if (!k || !path) return;
    dialog = { kind: k, name: `${name}${k.ext}`, where: saveIn, error: "",
               replace: false, working: false, foreign: true, lost: null };
    preview();
  }

  function pickProgram(kind: string) {
    const d = dialog;
    const k = PROGRAMS.find((e) => e.kind === kind);
    if (!d || !k || d.kind === "copy" || d.kind.kind === kind) return;
    // a name still the program's own default follows the program
    if ("ext" in d.kind && d.name === `${name}${d.kind.ext}`) d.name = `${name}${k.ext}`;
    d.kind = k;
    d.replace = false;
    d.error = "";
    preview();
  }

  async function preview() {
    const d = dialog;
    if (!d || d.kind === "copy") return;
    const seq = ++previewSeq;
    d.lost = null;
    d.manual = undefined;
    try {
      const out = await api.export(d.kind.kind, { preview: true });
      if (seq === previewSeq && dialog === d) { d.lost = out.lost ?? []; d.manual = out.manual; }
    } catch (error) {
      if (seq === previewSeq && dialog === d) { d.lost = []; d.error = refused(error); }
    }
  }

  async function submit() {
    if (!dialog || dialog.working) return;
    const d = dialog;
    d.working = true;
    d.error = "";
    try {
      if (d.kind === "copy") {
        const out = await api.copyProject(d.where, d.name);
        say(`shutil.copytree(${py(path)}, ${py(out.path)})  # the folder, history included`);
        dialog = null;
        flash(`Saved a copy as ${out.name}`);
      } else {
        const out = await api.export(d.kind.kind, {
          directory: d.where, filename: d.name, overwrite: d.replace,
          ...(d.kind.kind === "script" && script ? { script: script() } : {}) });
        say(exportEcho(d.kind.kind, out.path, out.title));
        // what the writer changed, narrowed or left out, in its own words (WP-2378)
        for (const note of out.notes ?? []) say(`# ${note.message}`);
        dialog = null;
        flash(`Exported ${(out.files ?? [out.name]).join(" and ")}`);
      }
    } catch (error) {
      d.error = refused(error);
      // a file already there is asked about once, with the dialog's own button;
      // a folder is never replaced, so Save a copy only says so
      d.replace = d.kind !== "copy" && error instanceof ApiError
        && error.code === "DESTINATION_EXISTS";
      d.working = false;
    }
  }

  /** The Python call an export makes, for the console. */
  function exportEcho(kind: string, to: string, title = ""): string {
    const limits = project?.doc?.two_theta_limits;
    const data = limits ? `p.data.crop(${limits.join(", ")})` : "p.data";
    const calls: Record<string, string> = {
      cif: `ref.write_cif(${py(to)})`,
      reflections: `ref.write_reflection_table(${py(to)})`,
      qpa: `ref.write_qpa_table(${py(to)})`,
      html: `rx.viz.write_html(ref.result_, ${py(to)})`,
      result_json: `open(${py(to)}, "w", encoding="utf-8").write(ref.result_.model_dump_json(indent=2))`,
      instrument_profile: `rx.save_instrument_profile(ref.instrument, ${py(to)})`,
      script: `# the console written to "${to}" as a script`,
      // the run's call binds no name, so the echo is a comment (WP-2243 task 12)
      series_table: `# the series written to "${to}" by SeriesResult.write_csv`,
      // the other programs' inputs (WP-2378), as `examples/guides/foreign.py`
      // writes them after a fit. `strict=False` writes what the format cannot
      // state as its closest equivalent and lists it in `diagnostics` (the
      // dialog's list)
      topas: `rx.write_topas_inp(ref.structure, ${py(to)}, free=ref, scale="topas", `
        + `instrument=ref.instrument, pattern=${data}, strict=False, diagnostics=[])`,
      fullprof: `rx.write_fullprof_pcr(ref.structure, ${py(to)}, instrument=ref.instrument, `
        + `write_zero_shift=True, strict=False, diagnostics=[])`,
      gsas2: `rx.write_gsas2_phase_cif(ref.structure, ${py(to)}); `
        + `rx.write_gsas2_instprm(ref.instrument, ${py(to.replace(/\.cif$/, ".instprm"))}, `
        + `strict=False, diagnostics=[])`,
      gsas: `rx.write_gsas_exp(ref.structure, ${py(to)}${title ? `, title=${py(title)}` : ""}); `
        + `rx.write_gsas_prm(ref.instrument, ${py(to.replace(/\.EXP$/, ".prm"))}, `
        + `strict=False, diagnostics=[])`,
    };
    return calls[kind] ?? `# export ${kind} to ${to}`;
  }

  function startRename() {
    if (!path || busy) return;
    renameText = name;
    renaming = true;
    queueMicrotask(() => { renameEl?.focus(); renameEl?.select(); });
  }

  async function endRename(commit: boolean) {
    if (!renaming) return;
    renaming = false;
    const text = renameText.trim();
    if (!commit || !text || text === name || !path) return;
    try {
      const doc = await api.renameProject(text);
      say(`Path(${py(path)}).rename(${py(doc.path)})`);
      onproject(doc);
      flash(`Renamed to ${projectStem(doc.path)}.rex`);
    } catch (error) {
      flash(refused(error), 4000);
    }
    trigger?.focus();
  }

  async function moveTo(directory: string) {
    browse = null;
    try {
      const doc = await api.moveProject(directory);
      say(`shutil.move(${py(path)}, ${py(doc.path)})`);
      onproject(doc);
      flash(`Moved to ${folderOf(doc.path)}`);
    } catch (error) {
      flash(refused(error), 4000);
    }
  }

  async function close() {
    try {
      await api.closeProject();
      say("# project closed");
      onclosed();
    } catch (error) {
      flash(refused(error), 4000);
    }
  }

  async function saved() {
    if (!project) return;
    try {
      await api.save();
      flash("Saved");
    } catch (error) {
      flash(refused(error), 4000);
    }
  }

  function keydown(event: KeyboardEvent) {
    // capture phase, so Escape closing a menu never reaches the shell's own
    // Escape, which cancels a running fit; the folder browser answers its own
    if (event.key === "Escape" && !browse && (menuAt || dialog)) {
      event.stopPropagation();
      event.preventDefault();
      if (sub) sub = null;
      else if (menuAt) { closeMenu(); trigger?.focus(); }
      else dialog = null;
      return;
    }
    const which = shortcut(event);
    if (!which || browse || renaming) return;
    event.preventDefault();
    event.stopPropagation();
    if (which === "open" && !busy) browse = "open";
    else if (which === "copy") startCopy();
    else if (which === "saved") saved();
  }

  function away(event: MouseEvent) {
    if (!menuAt) return;
    const target = event.target as Node | null;
    if (target && (menuEl?.contains(target) || trigger?.contains(target))) return;
    if (target && (target as HTMLElement).closest?.(".fm-sub")) return;
    closeMenu();
  }
</script>

<!-- a resize can move the name, a scroll cannot: the header does not scroll,
     and a panel scrolling itself (the console during a run) must not close it -->
<svelte:window onkeydowncapture={keydown} onclick={away} onresize={() => closeMenu()} />

<span class="fm">
  <button class="pick fm-name" bind:this={trigger} aria-haspopup="menu"
    aria-expanded={!!menuAt} title={projectTip(project)} onclick={openMenu}
    class:muted={!project} class:hidden={renaming}
    >{project ? name : "No project"}<svg class="chev" viewBox="0 0 16 16" aria-hidden="true"
      ><path d="M4.5 6.25 8 9.75l3.5-3.5" /></svg></button>
  {#if renaming}
    <input class="fm-rename mono" bind:this={renameEl} bind:value={renameText}
      aria-label="Project name"
      onkeydown={(e) => {
        if (e.key === "Enter") { e.preventDefault(); endRename(true); }
        if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); endRename(false); }
      }}
      onblur={() => endRename(true)} title={tip("Rename the project", "enter")} />
  {/if}
</span>

{#if menuAt}
  <div class="fm-menu" role="menu" bind:this={menuEl} aria-label="File"
    style="left: {menuAt.left}px; top: {menuAt.top}px">
    {@render list(items, true)}
  </div>
  {#if sub}
    <div class="fm-menu fm-sub" role="menu"
      style="left: {sub.left}px; top: {sub.top}px; max-height: calc(100vh - {sub.top}px)">
      {@render list(subItems, false)}
    </div>
  {/if}
{/if}

{#snippet list(entries: Entry[], top: boolean)}
  {#each entries as entry, i (entry === "-" ? `-${i}` : entry.id)}
    {#if entry === "-"}
      <div class="sep" role="separator"></div>
    {:else}
      <button class="pick item" role="menuitem" disabled={entry.disabled} title={entry.title}
        aria-haspopup={entry.sub ? "menu" : undefined}
        aria-expanded={entry.sub ? sub?.id === entry.id : undefined}
        onmouseenter={(e) => { if (top) { if (entry.sub) showSub(entry, e.currentTarget); else sub = null; } }}
        onclick={(e) => { if (entry.sub) showSub(entry, e.currentTarget); else choose(entry); }}>
        <span class="label">{entry.label}</span>
        {#if entry.key}<span class="key muted">{entry.key}</span>{/if}
        {#if entry.sub}<span class="key muted" aria-hidden="true">›</span>{/if}
      </button>
    {/if}
  {/each}
{/snippet}

{#if toast}
  <div class="fm-toast" role="status" style="left: {toast.left}px; top: {toast.top}px"
    >{toast.text}</div>
{/if}

{#if dialog}
  <div class="backdrop">
    <div class="fm-dialog" role="dialog" aria-modal="true" aria-labelledby="fm-title">
    <form onsubmit={(e) => { e.preventDefault(); submit(); }}>
      <h2 id="fm-title">{dialog.kind === "copy" ? "Save a copy"
        : dialog.foreign ? `Export ${lowerFirst(FOREIGN_LABEL)}`
        : `Export ${lowerFirst(dialog.kind.label.replace(/ \(.*\)$/, ""))}`}</h2>
      {#if dialog.foreign && dialog.kind !== "copy"}
        {@const chosen = dialog.kind.kind}
        <div class="fld">
          <span class="muted">Program</span>
          <div class="segmented" role="radiogroup" aria-label="Program">
            {#each PROGRAMS as k (k.kind)}
              <button type="button" role="radio" aria-checked={chosen === k.kind}
                class:on={chosen === k.kind} onclick={() => pickProgram(k.kind)}
                title={`Write files for ${k.program}`}>{k.program}</button>
            {/each}
          </div>
        </div>
      {/if}
      <label class="fld">
        <span class="muted">Name</span>
        <span class="pjn">
          <!-- svelte-ignore a11y_autofocus -->
          <input class="textfield" bind:value={dialog.name} autofocus
            oninput={() => { if (dialog) { dialog.replace = false; dialog.error = ""; } }}
            title="Name the file" />
          {#if dialog.kind === "copy"}<span class="muted">.rex</span>{/if}
        </span>
      </label>
      <label class="fld">
        <span class="muted">Where</span>
        <span class="pjn">
          <input class="textfield" bind:value={dialog.where}
            oninput={() => { if (dialog) { dialog.replace = false; dialog.error = ""; } }}
            title="Type the directory to write to" />
          <button type="button" class="ghost" onclick={() => (browse = "where")}
            title="Choose the directory from a list">Browse…</button>
        </span>
      </label>
      {#if dialog.foreign && dialog.kind !== "copy" && "also" in dialog.kind}
        {@const k = dialog.kind}
        {#if k.also}
          <p class="muted also">Also writes {dialog.name.replace(/\.[^.]*$/, "")}{k.also} beside it.</p>
        {/if}
        <section class="carry" aria-live="polite" aria-label="Cannot be exported">
          {#if !dialog.lost}
            <p class="muted">Checking…</p>
          {:else if dialog.lost.length}
            <!-- the eye goes to the settings: the heading in the heading
                 weight, each group's name muted, each setting in the ink with
                 what the file states instead muted beside it, and a setting
                 lost wholly first (Yue, 2026-12-18) -->
            <h3>{LOST_HEADING}</h3>
            <!-- keyed by position: two phases may share a name -->
            {#each dialog.lost as g, gi (gi)}
              <h4>{g.group}</h4>
              <ul>{#each lostFirst(g.items) as it, i (i)}
                <li><span>{it.setting}</span>{#if it.instead}<span class="muted">{lostState(it)}</span>{/if}</li>
              {/each}</ul>
            {/each}
          {:else if !dialog.error}
            <p class="muted">Every setting is exported.</p>
          {/if}
          {#if dialog.manual}
            <a href={dialog.manual} target="_blank" rel="noreferrer">Details in the manual</a>
          {/if}
        </section>
      {/if}
      {#if dialog.error}<p class="bad">{dialog.error}</p>{/if}
      <footer>
        <button type="button" class="ghost" onclick={() => (dialog = null)}
          title={tip("Write nothing", "close")}>Cancel</button>
        <button type="submit"
          disabled={dialog.working || !dialog.name.trim() || dialog.lost === null}
          title={tip(dialog.replace ? "Replace the file that is there" : "Write the file", "enter")}>
          {dialog.kind === "copy" ? "Save" : dialog.replace ? "Replace" : "Export"}</button>
      </footer>
    </form>
    </div>
  </div>
{/if}

{#if browse === "open"}
  <Browse mode="open" onclose={() => (browse = null)} onopen={onopen} />
{:else if browse === "move"}
  <Browse mode="pick" heading="Move to" start={path ? folderOf(folderOf(path)) : undefined}
    onclose={() => (browse = null)} onpick={moveTo} />
{:else if browse === "where"}
  <Browse mode="pick" heading="Choose a folder" start={dialog?.where}
    onclose={() => (browse = null)}
    onpick={(p) => { if (dialog) { dialog.where = p; dialog.replace = false; dialog.error = ""; } browse = null; }} />
{/if}

<style>
  .fm {
    position: relative;
    display: inline-flex;
    max-width: 100%;
    vertical-align: baseline;
  }

  /* the `.pick` register gives up its box, so the name carries its own hover,
     as the start screen's rows do */
  .fm-name {
    max-width: 28em;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    border-radius: var(--r-control);
    font-family: inherit;
  }

  .fm-name:hover:not(:disabled),
  .fm-name[aria-expanded="true"] {
    background: color-mix(in srgb, var(--fg) 6%, var(--panel));
  }

  .fm-name.hidden {
    visibility: hidden;
  }

  /* laid over the name, so typing in it moves nothing beside it */
  .fm-rename {
    position: absolute;
    left: 0;
    top: 0;
    height: 100%;
    width: max(100%, 16em);
    box-sizing: border-box;
  }

  .fm-menu {
    position: fixed;
    z-index: 20;
    display: flex;
    flex-direction: column;
    min-width: 220px;
    padding: 4px;
    background: var(--panel);
    border: 1px solid var(--line);
    border-radius: 8px;
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.18);
    font-family: var(--font, inherit);
  }

  /* a full Open recent scrolls in a window too short for it (WP-2386) */
  /* a recent project's name is any length: it is cut, and the menu stays in
     the window (its tooltip holds the whole path) */
  .fm-sub {
    box-sizing: border-box;
    max-width: min(420px, 100vw - 16px);
    overflow-y: auto;
  }

  .item {
    display: flex;
    align-items: baseline;
    gap: 18px;
    width: 100%;
    padding: 5px 10px;
    border-radius: var(--r-control);
    white-space: nowrap;
    text-align: left;
  }

  .item:hover:not(:disabled),
  .item[aria-expanded="true"] {
    background: color-mix(in srgb, var(--fg) 6%, var(--panel));
  }

  .item:disabled {
    color: var(--muted);
  }

  .label {
    flex: 1 1 auto;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .key {
    flex: none;
  }

  .sep {
    flex: none;
    height: 1px;
    margin: 4px 6px;
    background: var(--line);
  }

  .fm-toast {
    position: fixed;
    z-index: 21;
    padding: 3px 10px;
    border-radius: var(--r-control);
    background: var(--fg);
    color: var(--panel);
    font-size: var(--text-sm);
    white-space: nowrap;
    pointer-events: none;
  }

  .backdrop {
    position: fixed;
    inset: 0;
    z-index: 9;
    display: flex;
    align-items: flex-start;
    justify-content: center;
    padding: 10vh 16px 16px;
    background: rgba(0, 0, 0, 0.35);
  }

  .fm-dialog {
    width: min(480px, 100%);
  }

  form {
    display: flex;
    flex-direction: column;
    gap: 10px;
    background: var(--panel);
    border: 1px solid var(--line);
    border-radius: 8px;
    box-shadow: 0 12px 40px rgba(0, 0, 0, 0.25);
    padding: 16px 20px 12px;
  }

  /* sentence case, the maintainer's heading ruling of 2026-11-06 */
  h2 {
    margin: 0;
    font-size: var(--text);
    font-weight: 600;
    color: var(--fg);
    text-transform: none;
    letter-spacing: normal;
  }

  .fld {
    display: grid;
    grid-template-columns: 4em minmax(0, 1fr);
    align-items: center;
    gap: 10px;
  }

  /* the program choice is as wide as its words: `.segmented` is a flex box
     and would fill its grid cell with empty track (Yue, 2026-12-18: "I don't
     like how the program selection bar extends far beyond the text") */
  .fld > .segmented {
    justify-self: start;
  }

  .pjn {
    display: flex;
    align-items: center;
    gap: 6px;
    min-width: 0;
  }

  .pjn input {
    flex: 1 1 auto;
    min-width: 0;
  }

  .bad {
    margin: 0;
    overflow-wrap: anywhere;
  }

  /* what another program's file does not state (WP-2378): one short line a
     setting, grouped as the parameter table groups them, scrolled when a
     model loses many */
  .also {
    margin: 0;
  }

  .carry {
    max-height: 40vh;
    overflow-y: auto;
  }

  /* Three levels, told apart by ink and weight at one size (Yue, 2026-12-18:
     "It looks like a lot of similar text, and there's not enough to
     distinguish where the eye should be drawn"): the heading in the heading
     weight, a group's name in the muted ink, and each setting in the ink,
     set in under it. What the file states instead follows its setting in the
     muted ink, beside it rather than at the far edge. */
  .carry h3,
  .carry h4 {
    margin: 0;
    font-size: var(--text);
    font-weight: 600;
    color: var(--fg);
    text-transform: none;
    letter-spacing: normal;
  }

  .carry h3 {
    margin-bottom: 2px;
  }

  .carry h4 {
    margin-top: 8px;
    font-weight: normal;
    color: var(--muted);
  }

  /* a flex row draws no bullet, so the group's items are set in by an indent */
  .carry ul {
    margin: 2px 0 0;
    padding-left: 1em;
    list-style: none;
  }

  /* the setting, then how the file states it; where the two do not fit, the
     state wraps under the setting */
  .carry li {
    display: flex;
    flex-wrap: wrap;
    column-gap: 0.75em;
    line-height: 1.5;
  }

  .carry a {
    display: inline-block;
    margin-top: 6px;
    color: var(--accent-ink);
  }

  .carry p {
    margin: 0;
  }

  footer {
    display: flex;
    justify-content: flex-end;
    gap: 8px;
  }
</style>
