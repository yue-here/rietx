<script lang="ts">
  /**
   * The Instrument dialog at `/next` (WP-2218, inventory rows 133-136): the
   * open project's source and geometry, and a Peak shape row holding the axial
   * pair with its warning and, under Advanced, the profile's shape (Yue's
   * ruling of 2026-11-19, WP-2218 § Rulings 6).
   * Opened from the Instrument band's ⋯ menu in the Parameters tab (the
   * maintainer's ruling of 2026-11-11, WP-2214 question 1).
   *
   * It is drawn as the New project form draws its instrument: a geometry
   * choice, an anode, the numbers in bordered boxes with their units after
   * them, an Advanced disclosure, and "Load an instrument profile…". What it
   * edits is the project's own instrument, so its fields are today's
   * instrument form's (`next/instrument.ts` says why a preset is not sent).
   *
   * A modal form with its own Apply, as New project and Settings are. Apply
   * sends the model fields as one whole-model edit and then the values the
   * parameter table owns as one `set_values` (gui/CLAUDE.md, WP-1014), so it
   * makes one history node for each that has anything to send. A refusal stays
   * in the dialog in the verb's own words, with the typed text kept. Loading a
   * profile replaces the instrument at once, one node, and the dialog then
   * shows what it loaded. Saving a profile is File › Export (row 133).
   */
  import { instrumentScript, type Say } from "./console";
  import { ApiError, api, type InstrumentEdit } from "../api";
  import Help from "../Help.svelte";
  import { py, warned } from "../lib/py";
  import { GEOMETRIES, applyFields, axialWarning, editableValue, fieldParam, fieldText,
           endedBy, registerEcho, splitEdits, type InstrumentField } from "../lib/model";
  import type { ParamRow } from "../lib/table";
  import { CUSTOM_WAVELENGTH, PRESET_TITLES, UNSTATED, anodeLabel, radiationChoices } from "../lib/wizard";
  import type { HelpCorpus } from "../lib/help";
  import { refusalOf, type Refusal } from "../lib/refusal";
  import FileNotes from "../panels/FileNotes.svelte";
  import FileRefusal from "../panels/FileRefusal.svelte";
  import { SHAPE_LABELS, anodeChoices, anodeOf, clearForGeometry, dialogFields, dialogRows,
           draftOf, geometryRefusal, withAnode, type Anode } from "./instrument";
  import { tip } from "../lib/keys";
  import { put, unsent } from "../lib/pending";

  let {
    rows,
    anodes = [],
    corpus = null,
    busy = false,
    say = () => {},
    onlanded = () => {},
    ondropped = (_ended: (path: string) => boolean) => {},
    onclose,
  }: {
    /** `GET /api/params`, the panel's: which fields the table owns, and the
     *  values they show */
    rows: readonly ParamRow[];
    /** `GET /api/capabilities`'s anodes */
    anodes?: readonly Anode[];
    corpus?: HelpCorpus | null;
    busy?: boolean;
    say?: Say;
    /** an edit landed: the head moved */
    onlanded?: () => void;
    /** an instrument edit ended these paths' old parameters (a source cut to
     *  one line, a profile of another background kind), so the pending edits
     *  on them go (WP-2229) */
    ondropped?: (ended: (path: string) => boolean) => void;
    onclose: () => void;
  } = $props();

  /** Say what an instrument edit did, the registers' part included, and drop
   *  the pending edits on the paths it ended. Returns the test for those
   *  paths, or `null` when it ended none. */
  function landedEdit(answer: InstrumentEdit, echo: string,
                      script: string): ((path: string) => boolean) | null {
    for (const line of registerEcho(answer, echo))
      say("call", line, line === echo ? script : undefined);
    const ended = endedBy(answer);
    if (ended) ondropped(ended);
    return ended;
  }

  let model = $state<any>(null);
  let loadError = $state("");
  /** the typed text, by model path */
  let edits = $state(new Map<string, string>());
  /** the text an Apply on its way carries (`lib/pending.ts`), else null */
  let sent: ReadonlyMap<string, string> | null = null;
  /** a verb's refusal, in its own words: its own field, apart from the load's
   *  (gui/CLAUDE.md, WP-1014) */
  let refusal = $state("");
  let loaded = $state("");
  /** what the reader of the file just loaded changed or left out */
  let notes = $state<any[]>([]);
  /** a file that was not loaded, said under the picker it was chosen in */
  let fileRefused = $state.raw<Refusal | null>(null);
  let sending = $state(false);
  let dlg: HTMLElement | undefined = $state();
  let focused = false;

  const owned = $derived(dialogRows(rows));
  const byPath = $derived(new Map(owned.map((r) => [r.path, r])));
  const draft = $derived(draftOf(model, edits));
  const fields = $derived(draft ? dialogFields(draft) : []);
  const fieldAt = $derived(new Map(fields.map((f) => [f.path, f])));
  const delta = $derived(model ? splitEdits(model, fields, edits, owned, "instrument") : null);
  const warning = $derived(draft ? axialWarning(draft) : "");
  const lines = $derived<any[]>(draft?.source?.lines ?? []);
  const xray = $derived(draft?.source?.kind === "xray_cw" && lines.length > 0);
  const choices = $derived(anodeChoices(anodes, lines.length));
  const anode = $derived(anodeOf(anodes, lines.map((l: any) => Number(l?.wavelength?.value))));

  const source = $derived(fields.filter((f) => f.group === "source"));
  const geometry = $derived(fields.filter((f) => f.group === "geometry" && !f.advanced
    && f.path !== "geometry.kind"));
  const advanced = $derived(fields.filter((f) => f.group === "geometry" && f.advanced));
  const axial = $derived(fields.filter((f) => f.group === "profile" && !f.advanced));
  const shape = $derived(fields.find((f) => f.path === "profile.shape"));

  /** why Apply cannot go, or "" */
  const why = $derived(busy ? "A run is in flight"
    : delta?.invalid.length ? `${label(delta.invalid[0].path)}: ${delta.invalid[0].why}`
    : delta?.touched ? geometryRefusal(draft) : "");

  async function load() {
    try {
      model = (await api.instrument()).instrument;
      loadError = "";
    } catch (exc) {
      model = null;
      loadError = (exc as Error).message;
    }
  }

  void load();

  // focus the first control once, when the fields first draw: a reload after
  // Apply or a loaded profile leaves focus where the person put it
  $effect(() => {
    if (!model || !dlg || focused) return;
    focused = true;
    dlg.querySelector<HTMLElement>("select, input:not([disabled]), button")
      ?.focus({ preventScroll: true });
  });

  /** A field's label in sentence case. The form's labels are lower case
   *  where the table names them; a symbol (µR, λ1) keeps its case, since an
   *  upper-case µ reads as a Latin M. */
  function named(label: string): string {
    return /^[a-z]{2}/.test(label) ? label.charAt(0).toUpperCase() + label.slice(1) : label;
  }

  function label(path: string): string {
    const f = fieldAt.get(path);
    return f ? named(f.label) : path;
  }

  function shown(path: string): string {
    const f = fieldAt.get(path);
    return f && model ? fieldText(model, f, byPath, "instrument") : "";
  }

  function text(field: InstrumentField): string {
    return edits.get(field.path) ?? shown(field.path);
  }

  function edited(field: InstrumentField): boolean {
    const t = edits.get(field.path);
    return t !== undefined && t.trim() !== shown(field.path);
  }

  function type(path: string, value: string) {
    edits = put(edits, path, value, value.trim() === shown(path), sent ?? undefined);
    refusal = "";
    loaded = "";
  }

  function chooseAnode(name: string) {
    const hit = choices.find((a) => a.name === name);
    if (!hit) return;
    edits = withAnode(edits, hit, shown, sent ?? undefined);
    refusal = "";
    loaded = "";
  }

  function held(field: InstrumentField): ParamRow | undefined {
    const row = byPath.get(fieldParam("instrument", field));
    return row && !editableValue(row) ? row : undefined;
  }

  function busyWords(exc: unknown): string {
    return exc instanceof ApiError && exc.busy ? "A run is in flight." : (exc as Error).message;
  }

  async function apply() {
    const d = delta;
    if (!d || !d.touched || d.invalid.length || busy || sending) return;
    sending = true;
    const went = edits;
    sent = went;
    let moved = false;
    let ended: ((path: string) => boolean) | null = null;
    try {
      // the model first, read fresh: it carries every value the table holds,
      // so values set before it would be written back by it
      if (d.fields.length) {
        const fresh = (await api.instrument()).instrument;
        const next = clearForGeometry(applyFields(fresh, d.fields, went));
        ended = landedEdit(await api.patchInstrument(next, "instrument edited"),
                           "ref.edit(instrument=...)", instrumentScript(next));
        moved = true;
        // what landed is no longer an edit: kept, it would compare unequal to
        // the reloaded rendering and send the same model again
        edits = unsent(edits, new Map([...went].filter(([path]) =>
          path === "geometry.kind" || d.fields.some((f) => f.path === path))));
      }
      // a value typed against a parameter the model edit ended would be
      // refused once the model had landed, or set the new model's parameter
      // of the same name: the request half applied (WP-2229 review)
      const values = Object.entries(d.values).filter(([path]) => !ended?.(path));
      const gone = Object.keys(d.values).filter((path) => ended?.(path));
      if (gone.length) say("comment", `# typed values dropped: ${gone.sort().join(", ")}`);
      if (values.length) {
        const landed = await api.patchParams({ values: Object.fromEntries(values) });
        say("call", `ref.set_values(${py(Object.fromEntries(values))})`);
        for (const line of warned(landed)) say("output", line);
        moved = true;
      }
      onlanded();
      edits = unsent(edits, went);
      // a field typed into since Apply was pressed is a new edit: the dialog
      // stays open on it, over the settings as they now stand
      if (edits.size) {
        refusal = "";
        await load();
      } else onclose();
    } catch (exc) {
      refusal = busyWords(exc);
      if (moved) {
        onlanded();
        await load();
      }
    } finally {
      sending = false;
      sent = null;
    }
  }

  async function loadProfile(event: Event) {
    const input = event.currentTarget as HTMLInputElement;
    const file = input.files?.[0];
    if (!file) return;
    sending = true;
    // the profile replaces what was typed before it, never what is typed after
    const went = edits;
    fileRefused = null;
    refusal = "";
    try {
      const preview = await api.uploadFile("instrument", file);
      const answer: any = await api.patchInstrument({ upload: preview.upload }, `instrument from ${file.name}`);
      // the browser gives the file's name and no folder, so the script carries
      // the instrument it held
      landedEdit(answer, `ref.edit(instrument=${preview.reader}(${py(file.name)}))`,
                 instrumentScript(answer.instrument));
      edits = unsent(edits, went);
      refusal = "";
      onlanded();
      await load();
      // only once the fields show what was loaded, so "Loaded" never names a
      // file over the values it replaced
      loaded = `Loaded ${file.name}`;
      notes = preview.diagnostics ?? [];
    } catch (exc) {
      if (exc instanceof ApiError && exc.busy) refusal = busyWords(exc);
      else fileRefused = refusalOf(exc);
    } finally {
      sending = false;
      input.value = "";
    }
  }

  function keydown(event: KeyboardEvent) {
    if (event.key !== "Escape") return;
    event.stopPropagation();
    event.preventDefault();
    // a verb in flight keeps the dialog open, so its refusal has somewhere to land
    if (!sending) onclose();
  }

  function submit(event: SubmitEvent) {
    event.preventDefault();
    void apply();
  }
</script>

<svelte:window onkeydowncapture={keydown} />

{#snippet field(f: InstrumentField)}
  {@const row = held(f)}
  <label class="fld">
    <span>
      {#if row}<Help text={row.held_because ?? ""}>{named(f.label)}</Help>
      {:else if f.help}<Help for={f.help}>{named(f.label)}</Help>
      {:else}{named(f.label)}{/if}
    </span>
    <input class="textfield num" class:edited={edited(f)} data-field={f.path} value={text(f)}
      disabled={!!row} autocomplete="off" spellcheck="false" inputmode="decimal"
      placeholder={f.kind === "optnumber" ? "unset" : ""}
      oninput={(e) => type(f.path, (e.currentTarget as HTMLInputElement).value)}
      title={row ? "Edit this one in the Parameters table" : "Type a new value. Apply writes it."} />
    <span class="u">{f.unit ?? ""}</span>
  </label>
{/snippet}

<div class="scrim" role="presentation"
  onpointerdown={(e) => e.target === e.currentTarget && !delta?.touched && !sending && onclose()}>
  <div class="dlg" role="dialog" aria-modal="true" aria-labelledby="instrument-title"
    bind:this={dlg}>
  <form onsubmit={submit}>
    <h2 id="instrument-title">Instrument</h2>
    {#if loadError}
      <p class="bad">{loadError}</p>
    {:else if !model}
      <p class="muted">Loading…</p>
    {:else}
      {#if (xray && choices.length) || source.length}
      <div class="nrow">
        <span class="nl">Source</span>
        <div class="nbody">
          {#if xray && choices.length}
            <label class="fld">
              <span>Radiation</span>
              <select value={anode}
                onchange={(e) => chooseAnode((e.currentTarget as HTMLSelectElement).value)}
                title="Choose the X-ray tube's anode">
                <!-- a custom wavelength is typed in its own box below, so it is
                     listed only while it is the answer -->
                {#each radiationChoices(choices, !anode) as a (a?.name ?? "")}
                  {#if a}
                    <option value={a.name}>
                      {anodeLabel(a.name)} ({a.wavelengths.map((w) => w.toFixed(5)).join(", ")} Å)
                    </option>
                  {:else}
                    <option value="">{CUSTOM_WAVELENGTH}</option>
                  {/if}
                {/each}
              </select>
            </label>
          {/if}
          {#each source as f (f.path)}{@render field(f)}{/each}
        </div>
      </div>
      {/if}
      <div class="nrow">
        <span class="nl">Geometry</span>
        <div class="nbody">
          <!-- the row names it, so the choice takes the label's column too -->
          <label class="fld wide">
            <select aria-label="Geometry" class:edited={edits.has("geometry.kind")} value={draft.geometry.kind}
              onchange={(e) => type("geometry.kind", (e.currentTarget as HTMLSelectElement).value)}
              title="Choose how the specimen was measured">
              {#each GEOMETRIES as kind (kind)}
                <option value={kind}>{PRESET_TITLES[kind] ?? UNSTATED}</option>
              {/each}
            </select>
          </label>
          {#if draft.geometry.kind === "unstated"}
            <p class="warn" role="note">{loaded ? "The file states no geometry" : "No geometry is stated"}. Choose it here.</p>
          {/if}
          {#each geometry as f (f.path)}{@render field(f)}{/each}
          {#if advanced.length}
            <details class="more">
              <summary class="muted" title="Show or hide the advanced settings">Advanced</summary>
              <div class="nbody">
                {#each advanced as f (f.path)}{@render field(f)}{/each}
              </div>
            </details>
          {/if}
        </div>
      </div>
      {#if axial.length || shape}
        <div class="nrow">
          <span class="nl">Peak shape</span>
          <div class="nbody">
            {#each axial as f (f.path)}{@render field(f)}{/each}
            {#if warning}<p class="warn" role="note">{warning}</p>{/if}
            {#if shape}
              <!-- a model choice, never a refined value: it applies with the
                   dialog's Apply, in the whole-model edit -->
              <details class="more">
                <summary class="muted" title="Show or hide the advanced settings">Advanced</summary>
                <div class="nbody">
                  <label class="fld">
                    <span>{named(shape.label)}</span>
                    <select class:edited={edited(shape)} data-field={shape.path} value={text(shape)}
                      onchange={(e) => type(shape.path, (e.currentTarget as HTMLSelectElement).value)}
                      title="Choose the peak shape">
                      {#each shape.choices ?? [] as c (c)}
                        <option value={c}>{SHAPE_LABELS[c] ?? c}</option>
                      {/each}
                    </select>
                  </label>
                </div>
              </details>
            {/if}
          </div>
        </div>
      {/if}
      <!-- under the fields, as New project's form puts it: it replaces them all -->
      <div class="nrow last">
        <span class="nl"></span>
        <div class="nbody">
          <label class="file" class:off={busy || sending || !!delta?.touched}>
            <input type="file" accept=".json,.prm,.instprm" disabled={busy || sending || !!delta?.touched}
              onchange={loadProfile} title="Read a rietx .json, a GSAS .prm or a GSAS-II .instprm" />
            <span>Load an instrument profile…</span>
          </label>
          {#if fileRefused}<FileRefusal refusal={fileRefused} />
          {:else}<FileNotes {notes} {corpus} />{/if}
        </div>
      </div>
    {/if}
    <div class="foot">
      <span class="reason" class:bad={!!refusal} role="status">{refusal || why || loaded}</span>
      <button type="button" class="ghost" disabled={sending} onclick={onclose}
        title={tip("Close without changing anything", "close")}>Cancel</button>
      <button type="submit" disabled={!delta?.touched || !!why || sending}
        title={tip("Write these settings into the project", "enter")}>Apply</button>
    </div>
  </form>
  </div>
</div>

<style>
  .scrim {
    position: fixed;
    inset: 0;
    z-index: 30;
    display: flex;
    align-items: flex-start;
    justify-content: center;
    padding: 6vh 16px 16px;
    background: color-mix(in srgb, var(--fg) 22%, transparent);
    overflow: auto;
  }

  .dlg {
    width: min(660px, 100%);
    padding: 16px 20px 12px;
    background: var(--panel);
    border: 1px solid var(--line);
    border-radius: 10px;
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.18);
  }

  /* sentence case, as every heading at /next (`gui/STYLE.md` § Type) */
  h2 {
    margin: 0 0 4px;
    font-size: var(--text);
    font-weight: 600;
    color: var(--fg);
    text-transform: none;
    letter-spacing: normal;
  }

  /* a row: its name, then its fields, as New project's rows */
  .nrow {
    display: grid;
    grid-template-columns: 7.5em minmax(0, 1fr);
    gap: 12px;
    padding: 12px 0;
    border-top: 1px solid var(--line);
  }

  /* the button under the fields belongs to them, so no rule above it */
  .nrow.last {
    padding-top: 0;
    border-top: 0;
  }

  .nl,
  .fld > span {
    color: var(--muted);
  }

  .nbody {
    display: flex;
    flex-direction: column;
    gap: 6px;
    min-width: 0;
  }

  /* a dialog field: label, box, unit. The label column fits the longest
     label; every number box has one width, wide enough for any value it
     holds, and a choice runs to the row's end */
  .fld {
    display: grid;
    grid-template-columns: 7em 14ch minmax(0, 1fr);
    align-items: center;
    gap: 8px;
  }

  .fld select {
    grid-column: 2 / 4;
  }

  .fld.wide select {
    grid-column: 1 / 4;
  }

  .nrow.last .file {
    align-self: flex-start;
  }

  /* a field is drawn as every dialog field is (`textfield`, next.css); a
     choice keeps the control's own box */
  .fld input {
    min-width: 0;
    width: 100%;
  }

  .fld select {
    min-width: 0;
    width: 100%;
    padding: var(--s1) var(--s2);
    color: var(--fg);
    background: var(--panel);
    border: 1px solid var(--line-strong);
    border-radius: var(--r-control);
  }

  .fld input.num {
    font-family: var(--mono-family);
  }

  .fld input:disabled {
    color: var(--muted);
    background: transparent;
  }

  /* a typed value, as the Parameters tab tints one */
  .fld .edited {
    background: color-mix(in srgb, var(--accent) 12%, var(--panel));
    color: var(--accent-ink, var(--accent));
  }

  .u {
    color: var(--muted);
  }

  .more > summary {
    cursor: pointer;
  }

  .more > .nbody {
    margin-top: 6px;
  }

  .warn {
    margin: 0;
    color: var(--warn);
  }

  .bad {
    color: var(--bad);
  }

  .foot {
    display: flex;
    align-items: center;
    gap: 8px;
    padding-top: 12px;
    border-top: 1px solid var(--line);
  }

  .reason {
    flex: 1 1 auto;
    min-width: 0;
    color: var(--muted);
  }

  .reason.bad {
    color: var(--bad);
  }

  /* a profile cannot load over typed values, nor during a run */
  .file.off > span {
    color: var(--muted);
    cursor: default;
  }

  .file.off > span:hover {
    background: none;
  }
</style>
