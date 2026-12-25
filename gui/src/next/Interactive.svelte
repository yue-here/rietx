<script lang="ts">
  /**
   * The Interactive tab (WP-2128): the model moved by hand.
   *
   * The rebuild's copy (WP-2218, piece R3), moved here from
   * `panels/Interactive.svelte` under gui/CLAUDE.md's rule for a shared panel
   * the new page changes, so today's page is untouched. It differs from the
   * original in its drawing and in one behaviour, each from the prototype:
   * each group is a tinted band; the name carries a chevron and opens the
   * scale pop-up; the range's ends are fields either side of the track (Yue,
   * 2026-12-17); the number sits in a tinted box, accent-tinted while
   * edited; a drag that lands within half a percent of the track from the
   * last fit's mark lets go of the edit, so a person can drag a value back
   * without typing it; the pop-up labels its scale.
   *
   * The maintainer's rulings of 2026-11-07: sliders are visual fitting without
   * refinement, against data and model; the tab is a mode beside Parameters,
   * and the two never show at once; some tracks are non-linear, with a range
   * and scale pop-up opened from the parameter's name; the unit lives in that
   * pop-up only; a number never changes format while it is dragged, and a click
   * on it lets the person type a value. WP-2128 § Context restates each.
   *
   * The values are pending edits, held here until the action bar's Apply sends
   * them through `PATCH /api/params`. Every change asks `POST /api/preview` for
   * the pattern at the edited values through one `PreviewQueue`, which keeps one
   * request in flight and sends the newest values when it lands, so a drag
   * throttles itself to the route's latency. The answer goes to the shell,
   * which hands it to the graphs. Nothing here draws a curve.
   *
   * Like the Parameters panel, the edits survive a head move: the rows reload,
   * each range nobody set is rebuilt at the new values, and an edit equal to
   * the new value is no longer an edit.
   */
  import { type Say } from "./console";
  import { py, warned } from "../lib/py";
  import { untrack } from "svelte";
  import type { Curves } from "rxplot";

  import { ApiError, api } from "../api";
  import type { HelpCorpus } from "../lib/help";
  import {
    STEPS,
    PreviewQueue,
    buildSliders,
    defaults,
    effectModel,
    fixFormat,
    formatParts,
    labSource,
    maxDecimals,
    parseTyped,
    posFrac,
    rangeText,
    readNumber,
    roundRange,
    valueAt,
    type PreviewAnswer,
    type RangeContext,
    type Slider,
    type Track,
  } from "../lib/interactive";
  // the box opens as a Parameters cell does: one editor rule (WP-2223)
  import { editText } from "../lib/numslot";
  import { numberFormat } from "../lib/prefs.svelte";
  import type { InteractiveDraft } from "../lib/recovery";
  import { panelRows, type ParamRow } from "../lib/table";
  import { anodeOf, type Anode } from "./instrument";
  import { unitText } from "./words";
  import { tip } from "../lib/keys";
  import { put, unsent } from "../lib/pending";

  let {
    head = null,
    busy = false,
    corpus = null,
    context,
    anodes = [],
    phaseNames = [],
    say = () => {},
    onpending = () => {},
    onpreview = () => {},
    onvalues = () => {},
  }: {
    head?: string | null;
    busy?: boolean;
    corpus?: HelpCorpus | null;
    /** the last fit's widest window peak and highest angle, the ranges' unit */
    context: RangeContext;
    /** `GET /api/capabilities`'s anodes: a source that is one opens the
     *  sliders on help.py's typical ranges (`lib/interactive.ts:TYPICAL`) */
    anodes?: readonly Anode[];
    phaseNames?: readonly string[];
    say?: Say;
    /** how many slider values are pending */
    onpending?: (n: number) => void;
    /** the preview to draw, or null when nothing is pending; `error` is a refusal */
    onpreview?: (answer: PreviewAnswer | null, error: string) => void;
    /** the unapplied slider values, or null: the Structure graph draws them */
    onvalues?: (values: Record<string, number> | null) => void;
  } = $props();

  let rows = $state<ParamRow[]>([]);
  let sliders = $state<Slider[]>([]);
  let edits = $state(new Map<string, number>());
  /** the values an Apply on its way carries (`lib/pending.ts`), else null */
  let sent: ReadonlyMap<string, number> | null = null;
  let error = $state("");
  /** the rows' load error, apart from a verb's refusal (gui/CLAUDE.md, WP-1014) */
  let loadError = $state("");
  /** the slider whose range pop-up is open, and where it is anchored */
  let popFor = $state<string | null>(null);
  let popAt = $state<{ left: number; top: number } | null>(null);
  /** the slider whose number is being typed, and the text so far */
  let typing = $state<string | null>(null);
  let typed = $state("");
  /** the text the box opened on: Enter on it records nothing (WP-2223) */
  let opened = "";

  const decimals = $derived(maxDecimals(sliders));
  // a band is one phase (or the instrument), keyed by the phase's index:
  // two phases may carry one name, and must not merge into one band
  const groups = $derived.by(() => {
    const out: { key: string; title: string; items: Slider[] }[] = [];
    for (const s of sliders) {
      const key = /^phases\.(\d+)\./.exec(s.path)?.[1] ?? "instrument";
      const last = out[out.length - 1];
      if (last && last.key === key) last.items.push(s);
      else out.push({ key, title: s.group, items: [s] });
    }
    return out;
  });
  const popSlider = $derived(sliders.find((s) => s.path === popFor) ?? null);

  /** the goniometer radius, mm, which a displacement's shift needs */
  let radiusMm = $state<number | null>(null);

  /** an answer to a question asked before a newer set of rows came is dropped */
  let asks = 0;
  async function load() {
    const at = ++asks;
    try {
      const [params, instrument] = await Promise.all([
        api.params(), Promise.resolve().then(() => api.instrument()).catch(() => null)]);
      if (at === asks) rows = panelRows(params.parameters);
      radiusMm = instrument?.instrument?.geometry?.goniometer_radius_mm ?? null;
      loadError = "";
    } catch (exc) {
      if (at !== asks) return;
      rows = [];
      loadError = exc instanceof ApiError && exc.empty ? "" : (exc as Error).message;
    }
  }

  // reload on a head move: the rows are the last fit's values, the track marks
  // and the ranges are built from them
  $effect(() => {
    void head;
    load();
  });

  // keyed by value: the shell builds a new context and name list on every
  // curves fetch, and an unchanged one must not rebuild the sliders or send
  // the preview again
  const lab = $derived(labSource(rows, (w) => anodeOf(anodes, w) !== ""));
  const ranges = $derived<RangeContext>({ ...context, lab, radiusMm });
  const contextKey = $derived(`${context.fwhm} ${context.thetaMinDeg} ${context.thetaMaxDeg} ${lab} ${radiusMm}`);
  const namesKey = $derived(phaseNames.join("\n"));

  // the sliders follow the rows and the curves the ranges are measured on; a
  // range the person set is kept (`prior`). Settings' Numbers choice fixes
  // each slider's format (`fixFormat`), so a change rebuilds them too.
  $effect(() => {
    const r = rows, c = corpus;
    void contextKey;
    void namesKey;
    void numberFormat.value;
    untrack(() => {
      const ctx = ranges, names = phaseNames;
      const prior = new Map(sliders.map((s) => [s.path, s]));
      // a computed range reads in the value box's digits (WP-2218)
      sliders = buildSliders(r, c, ctx, names, prior).map((s) => (s.custom ? s : roundRange(s)));
      endChars = endWidth(sliders);
      const next = new Map(edits);
      for (const [path, v] of edits) {
        const row = r.find((x) => x.path === path);
        // (a value put back while an Apply is on its way waits for it to land)
        if (!row || !row.refinable || (row.value === v && !sent?.has(path))) next.delete(path);
      }
      if (next.size !== edits.size) edits = next;
      if (edits.size) ask();
    });
  });

  $effect(() => {
    onpending(edits.size);
    onvalues(edits.size ? Object.fromEntries(edits) : null);
  });

  // the chart module is a chunk off the boot path (gui/CLAUDE.md), so its
  // reader is fetched with the first answer rather than imported here
  const queue = new PreviewQueue<Curves>(
    async (values) => {
      const [buffer, chart] = await Promise.all([api.preview(values), import("rxplot")]);
      return chart.unpack(buffer);
    },
    (curves, _values, sentAt) => {
      error = "";
      onpreview({ curves, sentAt }, "");
    },
    (exc) => {
      error = (exc as Error).message;
      onpreview(null, error);
    },
  );

  /** Ask for the pattern at the pending values, or take the preview down. */
  function ask() {
    if (!edits.size) {
      queue.clear();
      onpreview(null, "");
      return;
    }
    queue.push(Object.fromEntries(edits));
  }

  function current(s: Slider): number {
    return edits.get(s.path) ?? s.ref;
  }

  function set(s: Slider, v: number) {
    edits = put(edits, s.path, v, v === s.ref, sent ?? undefined);
    ask();
  }

  /** A thumb this close to the last fit's mark, as a share of the track, is
   *  back at the last fit: the edit goes, as the prototype's does. */
  const SNAP = 0.005;

  function dragged(s: Slider, event: Event) {
    const f = Number((event.currentTarget as HTMLInputElement).value) / STEPS;
    // only a mark on the track snaps: `posFrac` clamps a last fit outside a
    // set range to an end, where snapping would jump past that end
    const onTrack = s.ref >= s.lo && s.ref <= s.hi && (s.track !== "log" || s.ref > 0);
    set(s, onTrack && Math.abs(f - posFrac(s, s.ref)) < SNAP ? s.ref : valueAt(s, f));
  }

  function startTyping(s: Slider) {
    typing = s.path;
    typed = opened = editText(current(s));
  }

  const typedCheck = $derived.by(() => {
    const s = sliders.find((x) => x.path === typing);
    return s ? parseTyped(s, typed) : null;
  });

  function typeKey(s: Slider, event: KeyboardEvent) {
    if (event.key === "Escape") {
      typing = null;
      event.stopPropagation();
    } else if (event.key === "Enter") {
      takeTyped(s);
    }
  }

  /** Take the typed number, or leave the box open on a refused one. */
  function takeTyped(s: Slider) {
    // the text as it opened is no edit, whatever the value's digits (WP-2223)
    if (typed.trim() !== opened) {
      if (!typedCheck || !("value" in typedCheck)) return;
      set(s, typedCheck.value);
    }
    typing = null;
  }

  /** Leaving the box takes what it says, or drops a refused text, as an end's
   *  field does. */
  function typeBlur(s: Slider) {
    if (typing !== s.path) return;
    takeTyped(s);
    typing = null;
  }

  function focusInput(node: HTMLInputElement) {
    node.focus();
    node.select();
  }

  // -- the range's ends, a field at each end of the track ------------------
  /** the end being typed, and the text so far */
  let endFor = $state<{ path: string; side: "lo" | "hi" } | null>(null);
  let endTyped = $state("");

  const ending = (s: Slider, side: "lo" | "hi") =>
    endFor?.path === s.path && endFor.side === side;

  /** What an end field shows: the text being typed, or the range's end. */
  function endShown(s: Slider, side: "lo" | "hi"): string {
    return ending(s, side) ? endTyped : rangeText(s, s[side]);
  }

  /** Why a typed end is refused, or "". A range past the row's bounds would
   *  let a drag reach a value the preview and Apply both refuse. */
  function endWhy(s: Slider, side: "lo" | "hi", text: string): string {
    if (text.trim() === rangeText(s, s[side])) return "";
    const v = readNumber(text);
    if (!Number.isFinite(v)) return "not a number";
    if (side === "lo" && !(v < s.hi)) return "must be below the highest value";
    if (side === "hi" && !(v > s.lo)) return "must be above the lowest value";
    if (v < s.bound[0]) return `below the lower bound ${s.bound[0]}`;
    if (v > s.bound[1]) return `above the upper bound ${s.bound[1]}`;
    return "";
  }

  /** The width every end field takes, so every track starts and ends in one
   *  column: the longest end any slider writes as the sliders are built. Set
   *  where they are rebuilt and never by a typed end, so an edit moves no
   *  track (gui/STYLE.md principle 4: a slot comes from the last fit). */
  let endChars = $state(4);
  const endWidth = (all: readonly Slider[]) => Math.min(11, Math.max(4, ...all.flatMap(
    (s) => [rangeText(s, s.lo).length, rangeText(s, s.hi).length])));

  function startEnd(s: Slider, side: "lo" | "hi", event: FocusEvent) {
    endFor = { path: s.path, side };
    endTyped = rangeText(s, s[side]);
    (event.currentTarget as HTMLInputElement).select();
  }

  /** Take a typed end. The text as it opened is no edit; a refused one stays
   *  in the field, marked, until it is fixed or Escape drops it. */
  function commitEnd(s: Slider, side: "lo" | "hi"): boolean {
    if (endWhy(s, side, endTyped)) return false;
    if (endTyped.trim() !== rangeText(s, s[side])) {
      const v = readNumber(endTyped);
      const lo = side === "lo" ? v : s.lo;
      replace(s, { [side]: v, custom: true, track: s.track === "log" && !(lo > 0) ? "lin" : s.track });
    }
    return true;
  }

  function endKey(s: Slider, side: "lo" | "hi", event: KeyboardEvent) {
    const field = event.currentTarget as HTMLInputElement;
    if (event.key === "Escape") {
      endFor = null;
      field.blur();
      event.stopPropagation();
    } else if (event.key === "Enter" && commitEnd(s, side)) {
      endFor = null;
      field.blur();
    }
  }

  /** Leaving a field takes what it says, or drops a refused text. */
  function endBlur(s: Slider, side: "lo" | "hi") {
    if (ending(s, side)) commitEnd(s, side);
    endFor = null;
  }

  // -- the scale pop-up, opened from the parameter's name ------------------
  function openPop(s: Slider, event: MouseEvent) {
    if (popFor === s.path) return closePop();
    const box = (event.currentTarget as HTMLElement).getBoundingClientRect();
    const below = window.innerHeight - box.bottom > 260;
    popAt = { left: Math.max(8, Math.min(box.left, window.innerWidth - 300)),
              top: below ? box.bottom + 6 : Math.max(8, box.top - 250) };
    popFor = s.path;
  }

  function closePop() {
    popFor = null;
    popAt = null;
  }

  function replace(s: Slider, patch: Partial<Slider>) {
    sliders = sliders.map((x) => {
      if (x.path !== s.path) return x;
      const y = { ...x, ...patch };
      return { ...y, ...fixFormat(y.lo, y.hi, y.ref) };
    });
  }

  function setTrack(s: Slider, track: Track) {
    if (track === "log" && !(s.lo > 0)) return;
    replace(s, { track, custom: true });
  }

  function restoreDefault(s: Slider) {
    const raw = defaults(s.kind, s.ref, s.bound, ranges, s.path, effectModel(rows, ranges));
    const d = roundRange({ ...s, ...raw, ...fixFormat(raw.lo, raw.hi, s.ref) });
    replace(s, { lo: d.lo, hi: d.hi, track: d.track, custom: false });
  }

  function clickAway(event: MouseEvent) {
    const t = event.target as HTMLElement;
    if (popFor && !t.closest(".rangepop") && !t.closest("[data-pop]")) closePop();
  }

  function keydown(event: KeyboardEvent) {
    if (event.key === "Escape" && popFor) closePop();
  }

  // -- the action bar's verbs ---------------------------------------------
  /** Apply the slider values; true when there were none or they all landed. */
  export async function apply(): Promise<boolean> {
    if (!edits.size) return true;
    const went = edits, values = Object.fromEntries(went);
    sent = went;
    let warnings: string[] = [];
    try {
      const landed: any = await api.patchParams({ values });
      warnings = warned(landed);
      // the values as they now stand, so a slider put back from here on reads
      // against them and not against the ones the Apply replaced
      asks += 1;
      rows = panelRows(landed.parameters);
    } catch (exc) {
      error = exc instanceof ApiError && exc.busy
        ? "a run is in flight — the values wait until it ends"
        : (exc as Error).message;
      return false;
    } finally {
      sent = null;
    }
    say("call", `ref.set_values(${py(values)})`);
    for (const line of warnings) say("output", line);
    // a slider moved since the request went keeps its value, still pending
    edits = unsent(edits, went);
    error = "";
    ask();
    return true;
  }

  /** The slider values, for the recovery copy (WP-2209), or `null`. */
  export function draft(): InteractiveDraft | null {
    return edits.size ? { values: Object.fromEntries(edits) } : null;
  }

  /** Put recovered slider values back as pending values. */
  export function restoreDraft(d: InteractiveDraft) {
    edits = new Map(Object.entries(d.values ?? {}));
    error = "";
    ask();
  }

  /** Drop every slider value: the graphs go back to the last fit. */
  export function revert() {
    edits = new Map();
    error = "";
    ask();
  }

</script>

<svelte:window onclick={clickAway} onkeydown={keydown} />

{#snippet end(s: Slider, side: "lo" | "hi")}
  {@const why = ending(s, side) ? endWhy(s, side, endTyped) : ""}
  <input class={`end ${side} mono`} class:bad={!!why} aria-invalid={!!why}
    aria-label={`${side === "lo" ? "Lowest" : "Highest"} value of ${s.name}`}
    title={why || (side === "lo" ? "The track's lowest value" : "The track's highest value")}
    value={endShown(s, side)} onfocus={(e) => startEnd(s, side, e)}
    oninput={(e) => (endTyped = (e.currentTarget as HTMLInputElement).value)}
    onkeydown={(e) => endKey(s, side, e)} onblur={() => endBlur(s, side)} />
{/snippet}

{#snippet chevron()}
  <svg class="chev" viewBox="0 0 10 10" aria-hidden="true"><path d="M2.5 3.75 5 6.25 7.5 3.75" /></svg>
{/snippet}

<div class="interactive" style:--dec={`${decimals + 1}ch`} style:--endw={`${endChars + 1}ch`}>
  {#if loadError}<p class="bad err">{loadError}</p>{/if}
  {#if error}<p class="bad err">{error}</p>{/if}
  {#if !sliders.length && !loadError}
    <p class="muted empty">No value here can be moved by hand.</p>
  {/if}
  {#each groups as group (group.key)}
    <h3 class="grp">{group.title}</h3>
    {#each group.items as s (s.path)}
      {@const v = current(s)}
      {@const parts = formatParts(s, v)}
      <div class="slider" class:changed={edits.has(s.path)}>
        <div class="line">
          <button class="pname" data-pop={s.path} aria-haspopup="dialog"
            aria-expanded={popFor === s.path} title="Change the slider's range and scale"
            onclick={(e) => openPop(s, e)}><span class="nm">{s.name}</span>{@render chevron()}</button>
          <span class="value">
            {#if typing === s.path}
              <input class="typed mono" class:bad={typedCheck && "why" in typedCheck}
                title={typedCheck && "why" in typedCheck ? typedCheck.why : tip("Type a value", "enter")}
                aria-label={s.name} bind:value={typed} use:focusInput
                onkeydown={(e) => typeKey(s, e)} onblur={() => typeBlur(s)} />
            {/if}
            <button class="num mono tabular" class:ghosted={typing === s.path}
              aria-label={`Type a value for ${s.name}`} title="Click to type a value"
              onclick={() => startTyping(s)}
              ><span class="int">{parts.int}</span><span class="frac">{parts.frac}</span
              ><span class="exp">{#if parts.exp}×10<sup>{parts.exp}</sup>{/if}</span></button>
          </span>
          <button class="reset" class:shown={edits.has(s.path)}
            aria-label={`Back to the last fit's ${s.name}`} title="Back to the last fit"
            disabled={!edits.has(s.path)} onclick={() => set(s, s.ref)}>↺</button>
        </div>
        <div class="track">
          {@render end(s, "lo")}
          <span class="rail">
            <input type="range" min="0" max={STEPS} step="1" aria-label={s.name}
              value={Math.round(posFrac(s, v) * STEPS)} disabled={busy}
              oninput={(e) => dragged(s, e)} title={`Drag to change ${s.name}`} />
            <!-- the last fit's value on the track; the ↺ beside the number says it in words -->
            <span class="mark" aria-hidden="true"
              style:left={`calc(8px + (100% - 16px) * ${posFrac(s, s.ref)})`}></span>
          </span>
          {@render end(s, "hi")}
        </div>
      </div>
    {/each}
  {/each}
</div>

{#if popSlider && popAt}
  {@const s = popSlider}
  {@const last = formatParts(s, s.ref)}
  <div class="rangepop" role="dialog" aria-label={`Scale for ${s.name}`}
    style:left={`${popAt.left}px`} style:top={`${popAt.top}px`}>
    <strong>{s.name}{#if s.unit}<span class="muted unit">({unitText(s.unit)})</span>{/if}</strong>
    <p class="muted">Last fit <span class="mono">{last.int}{last.frac}{#if last.exp}×10<sup>{last.exp}</sup>{/if}</span></p>
    <div class="scale">
      <span>Scale</span>
      <div class="segmented" role="group" aria-label="Scale">
        <button class:on={s.track === "lin"} aria-pressed={s.track === "lin"}
          onclick={() => setTrack(s, "lin")} title="Space the slider evenly">Linear</button>
        <button class:on={s.track === "log"} aria-pressed={s.track === "log"}
          disabled={!(s.lo > 0)} title={s.lo > 0 ? "Space the slider by powers of ten" : "Needs a range above zero"}
          onclick={() => setTrack(s, "log")}>Logarithmic</button>
      </div>
    </div>
    <div class="popactions">
      <button class="ghost" disabled={!s.custom} onclick={() => restoreDefault(s)}
        title="Put back the slider's own range and scale">Default</button>
      <button class="ghost" onclick={closePop} title={tip("Close", "close")}>Done</button>
    </div>
  </div>
{/if}

<style>
  .interactive {
    flex: 1 1 auto;
    min-height: 0;
    overflow-y: auto;
    /* the three slots every number is drawn in, shared by every slider so the
       decimal points form one column and no digit moves while dragging */
    --int: 5ch;
    --exp: 5ch;
  }

  /* a group is a tinted band, as the prototype's are */
  .grp {
    display: flex;
    align-items: center;
    min-height: 32px;
    margin: 0;
    padding: 0 12px;
    background: var(--hover);
    font-size: var(--text);
    font-weight: 600;
    color: var(--fg);
  }

  .slider {
    padding: 6px 12px 8px;
    border-top: 1px solid var(--line);
  }

  .grp + .slider {
    border-top: 0;
  }

  .line {
    display: flex;
    align-items: center;
    gap: 6px;
    height: 28px;
  }

  /* the name: a word that opens its range pop-up, the chevron saying so */
  .pname {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    flex: 0 1 auto;
    min-width: 0;
    height: 26px;
    margin-left: -6px;
    margin-right: auto;
    padding: 0 6px;
    border: 1px solid transparent;
    border-radius: 6px;
    background: transparent;
    color: var(--fg);
    font-weight: 400;
    cursor: pointer;
  }

  .nm {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .pname[aria-expanded="true"] {
    border-color: var(--line-strong);
    background: var(--panel);
  }

  @media (hover: hover) {
    .pname:hover {
      border-color: var(--line-strong);
      background: var(--panel);
    }
  }

  .chev {
    flex: none;
    width: 10px;
    height: 10px;
    fill: none;
    stroke: var(--muted);
    stroke-width: 1.4;
  }

  .value {
    position: relative;
    flex: 0 0 auto;
  }

  /* an editable number is a tinted box, the whole box the target (gui/STYLE.md
     § Components); accent-tinted while it differs from the last fit */
  .num {
    display: inline-flex;
    align-items: baseline;
    height: 26px;
    box-sizing: border-box;
    padding: 0 6px;
    border: 1px solid transparent;
    border-radius: 4px;
    background: color-mix(in srgb, var(--hover) 55%, var(--panel));
    color: var(--fg);
    font-weight: 400;
    line-height: 24px;
    white-space: nowrap;
    cursor: text;
  }

  @media (hover: hover) {
    .num:hover {
      background: var(--hover);
    }
  }

  .changed .num {
    background: color-mix(in srgb, var(--accent) 12%, var(--panel));
    color: var(--accent-ink);
  }

  .num.ghosted {
    visibility: hidden;
  }

  .int {
    width: var(--int);
    text-align: right;
  }

  .frac {
    width: var(--dec);
    text-align: left;
  }

  .exp {
    width: var(--exp);
    text-align: left;
    color: var(--muted);
  }

  .changed .exp {
    color: inherit;
  }

  .exp sup {
    line-height: 0;
  }

  /* over the number it replaces, as wide as the whole number or wider, so a
     typed value is never clipped and nothing beside it moves */
  .typed {
    position: absolute;
    right: 0;
    top: 50%;
    transform: translateY(-50%);
    width: max(100%, 16ch);
    z-index: 2;
    border-color: var(--accent);
  }

  .typed.bad {
    border-color: var(--bad);
  }

  /* its slot is kept while hidden, so the ↺ appearing moves nothing */
  .reset {
    flex: 0 0 auto;
    width: 18px;
    height: 22px;
    padding: 0;
    border: 0;
    background: transparent;
    visibility: hidden;
    color: var(--muted);
    cursor: pointer;
  }

  .reset.shown {
    visibility: visible;
  }

  @media (hover: hover) {
    .reset:hover {
      color: var(--fg);
    }
  }

  /* the track between its two ends, each a field the person can type in
     (Yue, 2026-12-17); every end takes one width, so the tracks align */
  .track {
    display: flex;
    align-items: center;
    gap: 6px;
    height: 22px;
  }

  .rail {
    position: relative;
    display: flex;
    align-items: center;
    flex: 1 1 0;
    min-width: 0;
  }

  .rail input[type="range"] {
    width: 100%;
    margin: 0;
    accent-color: var(--accent);
  }

  /* an editable value: a tinted cell, its end's number in the muted ink until
     it is typed in (gui/STYLE.md § Components) */
  .end {
    flex: 0 0 var(--endw);
    width: var(--endw);
    height: 20px;
    box-sizing: border-box;
    padding: 0 3px;
    border: 1px solid transparent;
    border-radius: 4px;
    background: color-mix(in srgb, var(--hover) 55%, var(--panel));
    color: var(--muted);
  }

  .end.lo {
    text-align: right;
  }

  .end:focus {
    border-color: var(--accent);
    color: var(--fg);
  }

  .end.bad {
    border-color: var(--bad);
  }

  .mark {
    position: absolute;
    top: 50%;
    width: 2px;
    height: 12px;
    margin: -6px 0 0 -1px;
    background: color-mix(in srgb, var(--fg) 80%, var(--muted));
    pointer-events: none;
  }

  .err,
  .empty {
    margin: 12px;
  }

  /* a floating layer's one drawing: the panel ground, a hairline, one shadow */
  .rangepop {
    position: fixed;
    z-index: 30;
    width: 300px;
    box-sizing: border-box;
    padding: 12px;
    border: 1px solid var(--line-strong);
    border-radius: 10px;
    background: var(--panel);
    box-shadow: 0 8px 28px color-mix(in srgb, var(--fg) 14%, transparent);
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .rangepop strong {
    font-size: var(--text);
    font-weight: 600;
  }

  .rangepop .unit {
    font-weight: 400;
    margin-left: 4px;
  }

  .rangepop p {
    margin: 0;
  }

  /* the prototype's: the word above, the choice across the pop-up */
  .scale {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }

  .popactions {
    display: flex;
    justify-content: space-between;
  }
</style>
