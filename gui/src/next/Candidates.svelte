<script lang="ts">
  /**
   * The peaks-and-indexing workflow's Index and Judge steps at `/next`
   * (WP-2240, tasks 7 and 8), mounted beside the Pick and Fit steps for the
   * workflow's life, so a step switch keeps the answer and the chosen row.
   *
   * Index (round 11, calls 4-9). The short form holds the crystal systems,
   * the largest volume ("from data" until typed) and the time limit; the rest
   * sits under More settings. The form is `ProjectDoc.indexing`, committed
   * whole on each edit (WP-1045), so the search a person set is the one the
   * next run reads. While the search runs: each system's state, the cells
   * found so far ungraded, and a foot with Stop and the clock (calls 5, 15).
   * When it ends, a line edged in the danger colour names the systems not
   * searched and those stopped early (call 6, WP-1042's "not reached is
   * loud"). Then the candidates, ranked by rietx, each a row with its
   * relation to another marked rather than merged (calls 7, 8). A row chooses
   * the candidate and draws its lines on the Pattern graph (call 9). Never a
   * confident singleton: the list is the answer, and the gate's pick is said
   * in Judge beside Adopt (`src/rietx/indexing/CLAUDE.md`).
   *
   * Judge (calls 10-12, 17). One candidate's evidence: its cell with esds,
   * its relation to another row, the grade and its caveats in words (a
   * refuting one in the danger colour), the Pawley check, every figure of
   * merit with its blind spot a click away, and the engines that found it.
   * Screen extinctions ranks the extinction classes by ΔBIC; a refuted class
   * stays, muted, as evidence, and "rietx's pick" marks the class the gate
   * names. A class offers its space groups, its representative first. Adopt
   * takes any candidate (the maintainer's ruling B, 2026-11-08) with its
   * grade and caveats beside it, and is pending until Apply, which adopts the
   * cell as a Pawley start (the maintainer, 2026-11-23: Pawley is the
   * structure-free default) and returns the window to Refinement (call 11).
   *
   * The answer outlives this page: it is read from the server on mount and
   * after each run, and every index into it is dropped when a new answer
   * renumbers the candidates.
   */
  import { onMount, untrack } from "svelte";

  import { api } from "../api";
  import Help from "../Help.svelte";
  import SpaceGroup from "../SpaceGroup.svelte";
  import {
    CONTROL_FIELDS, SEARCH_FIELDS, controlsFromDoc, foldSnapshots, parsePriorCell,
    priorCellText, searchHelp, setFormula, type IndexingControls,
  } from "../lib/controls";
  import { labelFor, type HelpCorpus } from "../lib/help";
  import { clone } from "../lib/model";
  import {
    absentOf, candidateRelation, cellColumns, cellLine, cellText, clock, collectTo, coverageLine,
    fomOf,
    formatHkl, limitWord,
    unindexedOf, type AdoptVerdict, type Candidate,
  } from "../lib/peaks";
  import type { CandidateOverlay } from "../lib/plot";
  import { levelWord } from "../lib/report";
  import type { RunState } from "../lib/stream";
  import { serverScript, type Say } from "./console";
  import { tip } from "../lib/keys";

  let {
    step = 2,
    busy = false,
    run = null,
    doc = null,
    capabilities = null,
    corpus = null,
    nLines = 0,
    say = () => {},
    onstep = () => {},
    onproject = () => {},
    oncandidate = () => {},
    onhover = () => {},
    onadopted = () => {},
  }: {
    step?: number;
    busy?: boolean;
    run?: RunState | null;
    /** the project document; `doc.indexing` is the form's one authority */
    doc?: any;
    /** `/api/capabilities`: the vocabularies the form draws from */
    capabilities?: any;
    corpus?: HelpCorpus | null;
    /** how many picked lines the search would use */
    nLines?: number;
    say?: Say;
    onstep?: (step: number) => void;
    /** the document after a settings edit landed */
    onproject?: (doc: any) => void;
    /** the chosen candidate's lines for the Pattern graph, or none */
    oncandidate?: (overlay: CandidateOverlay | null) => void;
    /** the lines of the candidate row under the pointer, or none: the Pattern
     *  graph draws them dashed before a click chooses the row (inventory row 56) */
    onhover?: (overlay: CandidateOverlay | null) => void;
    /** a candidate was adopted: the model moved and the window goes back to
     *  Refinement */
    onadopted?: () => void;
  } = $props();

  // -- the answer ----------------------------------------------------------

  let answer = $state.raw<any>(null);
  /** the streamed per-system shortlists of the run in flight (WP-1045) */
  let snapshots = $state.raw<Array<Record<string, any>>>([]);
  let failure = $state("");
  /** the candidate chosen in the table, which Judge shows */
  let chosen = $state<number | null>(null);

  const candidates = $derived<Candidate[]>(answer?.result?.candidates ?? []);
  const verdicts = $derived<AdoptVerdict[]>(answer?.adopt ?? []);
  /** `run` describes a run in flight. While the next one is only asked for,
   *  `busy` is true and `run` is still the last one's. */
  const live = $derived(run?.state === "running" || run?.state === "cancelling");
  const indexing = $derived(live && run?.run?.kind === "index");
  const shortlists = $derived(foldSnapshots(snapshots));

  onMount(async () => {
    await loadAnswer();
    await loadExtinction();
  });

  async function loadAnswer() {
    try {
      answer = await api.indexResult();
    } catch {
      // nothing has run in this session: the empty state, not a failure
      answer = null;
    }
    // new candidates, new numbering: the screen and the pending adopt are
    // about cells that no longer have these indices (the server 409s too)
    extinction = null;
    pending = null;
    void choose(null);
    // a row under a still pointer gets no pointerleave when its candidate
    // is renumbered, so the old answer's dashed lines go here
    void hover(null);
  }

  /** An engine event from the shell's stream: a search starting clears the
   *  shortlists, and each system's consensus is one more (WP-1045). */
  export function event(e: { kind: string; data?: Record<string, any> }) {
    if (e.kind === "index_start") snapshots = [];
    else if (e.kind === "stage_end" && e.data?.consensus) snapshots = [...snapshots, e.data];
  }

  /** A run of this workflow's ended: read what it left. */
  export function ran(kind: string | null) {
    if (kind === "index") void loadAnswer();
    else if (kind === "extinction") void loadExtinction();
  }

  // -- Judge -----------------------------------------------------------------

  /** the last extinction screen, about one candidate (`extinction.candidate`) */
  let extinction = $state.raw<any>(null);
  const screen = $derived(extinction?.candidate === chosen ? extinction?.result ?? null : null);
  const screening = $derived(live && run?.run?.kind === "extinction");
  /** the class and the space group chosen; until then the gate's pick and
   *  its representative (calls 10, 12) */
  let chosenClass = $state<number | null>(null);
  let chosenGroup = $state<string | null>(null);
  /** Adopt pressed and not yet applied: the space group it will adopt in */
  let pending = $state<{ index: number; group: string | null } | null>(null);

  async function loadExtinction() {
    try {
      extinction = await api.extinctionResult();
    } catch {
      // none run, or cleared by a new indexing run
      extinction = null;
    }
    chosenClass = null;
    chosenGroup = null;
    // an Adopt pressed before this screen named a group from no screen, or
    // from the last one
    pending = null;
  }

  const classOrder = $derived.by(() => {
    const list = (screen?.candidates ?? []).map((c: any, k: number) => ({ c, k }));
    // live classes first, then by ΔBIC (the prototype's order)
    return list.sort((x: any, y: any) => Number(x.c.refuted) - Number(y.c.refuted)
      || (x.c.screened ? x.c.delta_bic : Infinity) - (y.c.screened ? y.c.delta_bic : Infinity));
  });
  const activeClass = $derived<number | null>(chosenClass
    ?? (screen ? extinction?.best ?? classOrder.find((x: any) => !x.c.refuted)?.k ?? null : null));
  const activeGroups = $derived.by<string[]>(() => {
    const cls = activeClass === null ? null : screen?.candidates?.[activeClass];
    if (!cls) return [];
    // the representative first: rietx's default within the class (call 12)
    return [...cls.space_groups].sort((a: string, b: string) =>
      Number(b === cls.representative) - Number(a === cls.representative));
  });
  const activeGroup = $derived(chosenGroup ?? activeGroups[0] ?? null);

  /** Show candidate `i` in Judge, as its row's click and ‹ › do. */
  export function judge(i: number) {
    pending = null;
    chosenClass = null;
    chosenGroup = null;
    void choose(i);
  }

  async function screenExtinctions(i: number) {
    failure = "";
    try {
      await api.screenExtinctions(i);
      say("call", `screen = rx.determine_extinction_symbol(data, result.candidates[${i}], instrument)`, null);
    } catch (exc) {
      failure = (exc as Error).message;
    }
  }

  async function apply() {
    if (!pending) return;
    failure = "";
    try {
      // Pawley is the structure-free default (the maintainer, 2026-11-23)
      const a = await api.adoptCandidate(pending.index, pending.group ?? undefined, "pawley");
      if (a?.api_call) say("call", a.api_call, serverScript(a.api_call));
      pending = null;
      onadopted();
    } catch (exc) {
      failure = (exc as Error).message;
    }
  }

  /** A grade's caveat and an engine in words: `rietx.help`'s label, the
   *  code's name until the corpus lands (WP-2249); a caveat's name without
   *  its underscores, as before the corpus had words, since a failed help
   *  fetch leaves the corpus null for the page's life */
  const caveat = (k: string) => labelFor(corpus, `indexing_caveats:${k}`).replaceAll("_", " ");
  const engine = (k: string) => labelFor(corpus, `indexing_engines:${k}`);
  /** the lines a refuted class forbids and the data shows, at most three */
  const refutation = (cls: any) => {
    const seen = (cls.forbidden_hkl ?? []).slice(0, 3).map((hkl: number[], j: number) =>
      `${formatHkl(hkl)} at ${cls.forbidden_two_theta?.[j]?.toFixed(2) ?? "?"}°`);
    return `This class forbids lines the data shows: ${seen.join(", ")}.`;
  };
  const refuting = $derived<string[]>(answer?.refuting_caveats ?? []);
  const FOM: Record<string, { word: string; sub?: string; pct?: boolean }> = {
    m20: { word: "M", sub: "20" }, f_n: { word: "F", sub: "N" },
    m_rev: { word: "M", sub: "rev" }, m_sym: { word: "M", sub: "sym" },
    indexed_fraction: { word: "Lines indexed", pct: true },
    indexed_intensity_fraction: { word: "Intensity indexed", pct: true },
    predicted_seen_fraction: { word: "Predicted lines seen", pct: true },
  };
  const fomValue = (f: { name: string; value: number | null }) =>
    f.value == null ? "–" : FOM[f.name]?.pct ? `${Math.round(100 * f.value)} %` : f.value.toFixed(2);

  // -- the candidate's lines on the Pattern graph (call 9) -----------------

  /** Each row's lines, asked for once per answer: a hovered row's lines are
   *  the chosen row's when it is clicked. A cell too large to enumerate draws
   *  no lines (null), and its volume says why. */
  let linesOf = new Map<number, Promise<CandidateOverlay | null>>();
  let linesFor: readonly Candidate[] | null = null;
  function lines(i: number): Promise<CandidateOverlay | null> {
    if (linesFor !== candidates) {
      linesFor = candidates;
      linesOf = new Map();
    }
    let got = linesOf.get(i);
    if (!got) {
      const map = linesOf;
      got = api.candidateTicks(i).then(
        (t: any) => ({ label: `#${i + 1}`, two_theta: t.two_theta ?? [], hkl: t.hkl ?? [],
                       line: t.line, n_total: t.n_total ?? (t.two_theta?.length ?? 0) }),
        () => {
          // a failure is not remembered: the next hover or click asks again
          if (map.get(i) === got) map.delete(i);
          return null;
        });
      linesOf.set(i, got);
    }
    return got;
  }

  /** which choice a lines fetch belongs to: each choice bumps it */
  let era = 0;
  async function choose(i: number | null) {
    chosen = i;
    const mine = ++era;
    if (i === null || !candidates[i]) return oncandidate(null);
    const got = await lines(i);
    if (mine === era) oncandidate(got);
  }

  /** The row under the pointer, whose lines the graph draws dashed. */
  let hoverSeq = 0;
  async function hover(i: number | null) {
    const mine = ++hoverSeq;
    if (i === null || !candidates[i]) return onhover(null);
    const got = await lines(i);
    if (mine === hoverSeq) onhover(got);
  }
  // the table leaving takes its hover with it: on unmount, and when a search
  // replaces the table, since a removed row sends no pointerleave
  $effect(() => () => untrack(() => onhover(null)));
  $effect(() => {
    if (indexing) untrack(() => void hover(null));
  });

  // -- the form (WP-1045) --------------------------------------------------

  let draft = $state<IndexingControls | null>(null);
  let formError = $state("");
  /** Saves on their way, sent one at a time so the last press is the one the
   *  server keeps. Until all are answered the form holds what was pressed: an
   *  earlier answer would put a later press back (WP-2378). */
  let saving = $state(0);
  let wire: Promise<unknown> = Promise.resolve();
  $effect(() => {
    // re-synced from the document whenever it moves, refusals included
    const held = doc;
    if (!saving) draft = held ? clone(controlsFromDoc(held)) : null;
  });

  const caps = $derived(capabilities ?? {});
  const systemsVocab = $derived<string[]>(caps.crystal_systems ?? []);
  const enginesVocab = $derived<Array<{ name: string; description: string }>>(
    caps.indexing_engines ?? []);
  const presetsVocab = $derived<Array<Record<string, any>>>(caps.search_presets ?? []);
  const centringsVocab = $derived<Record<string, string[]>>(caps.centrings ?? {});
  const templatesVocab = $derived<string[]>(caps.shift_templates ?? []);
  const defaultPreset = $derived<string>(presetsVocab.find((p) => p.default)?.name ?? "quick");
  /** the limits in rising order, the unbounded one last (the prototype's) */
  const limits = $derived([...presetsVocab].sort((x, y) =>
    (x.total_budget_seconds ?? Infinity) - (y.total_budget_seconds ?? Infinity)));
  const preset = $derived(draft?.search.preset ?? defaultPreset);
  const budget = $derived(draft?.search.total_budget_seconds
    ?? presetsVocab.find((p) => p.name === preset)?.total_budget_seconds ?? null);
  const asked = $derived<string[]>(draft?.search.systems ?? systemsVocab);
  const field = (name: string) => [...SEARCH_FIELDS, ...CONTROL_FIELDS].find((f) => f.name === name)!;
  /** a field's label in sentence case: the inventory's are lower case */
  const label = (name: string) => {
    const l = field(name).label;
    return l[0].toUpperCase() + l.slice(1);
  };

  function commit() {
    if (!draft) return;
    formError = "";
    saving += 1;
    const pressed = clone(draft);
    wire = wire.then(() => save(pressed));
  }

  async function save(indexing: IndexingControls) {
    try {
      onproject(await api.patchProject({ indexing }));
    } catch (exc) {
      formError = (exc as Error).message;
      // the document the server kept re-syncs the form
      try { onproject(await api.project()); } catch { /* the next head move does */ }
    } finally {
      saving -= 1;
    }
  }

  function setSearch(name: string, value: unknown) {
    if (!draft) return;
    (draft.search as any)[name] = value;
    void commit();
  }

  /** empty text is the package default, sent as null */
  function numOrNull(text: string): number | null {
    const v = Number(text);
    return text.trim() === "" || !Number.isFinite(v) ? null : v;
  }

  /** Toggle one member of a list whose null means "all of them". */
  function toggled(list: string[] | null, all: string[], name: string): string[] | null | "empty" {
    const on = new Set(list ?? all);
    if (on.has(name)) on.delete(name);
    else on.add(name);
    if (!on.size) return "empty";
    return on.size === all.length ? null : all.filter((s) => on.has(s));
  }

  function toggleSystem(s: string) {
    const next = toggled(draft!.search.systems, systemsVocab, s);
    if (next === "empty") return (formError = "Keep at least one crystal system.");
    setSearch("systems", next);
  }

  function toggleEngine(name: string) {
    const next = toggled(draft!.engines, enginesVocab.map((e) => e.name), name);
    if (next === "empty") return (formError = "Keep at least one engine.");
    draft!.engines = next;
    void commit();
  }

  function toggleCentring(system: string, letter: string) {
    const allowed = centringsVocab[system] ?? [];
    const next = toggled(draft!.search.centrings?.[system] ?? null, allowed, letter);
    if (next === "empty") return (formError = `Keep one centring for ${system}, or leave the system out.`);
    const all = { ...(draft!.search.centrings ?? {}) };
    if (next === null) delete all[system];
    else all[system] = next;
    setSearch("centrings", Object.keys(all).length ? all : null);
  }

  function setLimit(name: string) {
    if (!draft) return;
    draft.search.preset = name === defaultPreset ? null : name;
    draft.search.total_budget_seconds = null;
    void commit();
  }

  let priorText = $state("");
  let sgText = $state("");
  function addPriorCell() {
    const parsed = parsePriorCell(priorText);
    if (typeof parsed === "string") return (formError = parsed);
    priorText = "";
    setSearch("prior_cells", [...(draft!.search.prior_cells ?? []), parsed]);
  }
  function addPriorSg() {
    if (!sgText.trim()) return;
    // validated by the server in gemmi's words (WP-1045)
    setSearch("prior_spacegroups", [...(draft!.search.prior_spacegroups ?? []), sgText.trim()]);
    sgText = "";
  }
  function dropPrior(name: "prior_cells" | "prior_spacegroups", i: number) {
    const kept = ((draft!.search as any)[name] ?? []).filter((_: unknown, k: number) => k !== i);
    setSearch(name, kept.length ? kept : null);
  }

  // -- the run -------------------------------------------------------------

  /** the systems the shown run asked for, kept from its start, so a form
   *  edited afterwards does not change what the coverage line says about it;
   *  a run started before a reload falls back to the form */
  let runAsked = $state<string[] | null>(null);
  /** The palette's Run indexing (WP-2214 row 242): the Index button's verb. */
  export const index = () => startIndex();

  async function startIndex() {
    failure = "";
    try {
      // the settings pressed just before are on their way: the search reads them
      await wire;
      const sent = [...asked];
      await api.index();
      runAsked = sent;
      say("call", "result = rx.index_pattern(peaks, data=data, instrument=instrument)", null);
    } catch (exc) {
      failure = (exc as Error).message;
    }
  }

  async function stop() {
    try {
      await api.cancel();
      say("call", "token.cancel()", null);
    } catch (exc) {
      failure = (exc as Error).message;
    }
  }

  /** The run frame carries the elapsed time only when its state changes, so
   *  the clock counts on from the last frame by the browser's own time. */
  let frameElapsed = $state(0);
  let frameAt = $state(0);
  let now = $state(0);
  const stamped = $derived<number | null>(run?.run?.elapsed ?? null);
  /** a run's frames over the stream carry no elapsed time (only the polled
   *  state does), so a frame without one keeps the clock counting rather
   *  than restarting it at zero */
  let wasIndexing = false;
  $effect(() => {
    const on = indexing, s = stamped;
    if (s == null && on === wasIndexing) return;
    wasIndexing = on;
    frameElapsed = s ?? 0;
    frameAt = now = performance.now();
  });
  $effect(() => {
    if (!indexing) return;
    const id = setInterval(() => (now = performance.now()), 1000);
    return () => clearInterval(id);
  });
  const elapsed = $derived(frameElapsed + (indexing ? (now - frameAt) / 1000 : 0));

  function systemState(s: string): string {
    if (shortlists.some((snap) => snap.system === s)) return "searched";
    if (run?.run?.stage?.includes(s)) return "searching…";
    return "waiting";
  }
  /** the latest cells found, newest first, ungraded (call 5) */
  const found = $derived(shortlists.flatMap((snap) => (snap.candidates ?? [])
    .map((c: any) => ({ cell: c.cell as number[], system: snap.system }))).reverse().slice(0, 8));

  const coverage = $derived(coverageLine(answer?.result, runAsked ?? asked));
  const notes = $derived<any[]>(answer?.result?.diagnostics ?? []);
  /** a run with a formula adds Z, the formula units each cell holds (WP-2030) */
  const zColumn = $derived(answer?.result?.formula != null);

  /**
   * The candidate table's cells as text, and each number column's width in
   * `ch`. A head sits centred over its column's values (the maintainer, the
   * third look, 2026-11-23: a head over white space was the defect). The
   * values keep their alignment inside a block as wide as the column's widest
   * value, and the block is centred under the head, so a head wider than its
   * numbers overhangs them evenly. The numbers are Plex Mono, where one `ch`
   * is one character.
   */
  const rows = $derived(candidates.map((c, i) => {
    const m20 = fomOf(c, "m20");
    const ab = absentOf(c);
    return {
      c, i, rel: candidateRelation(candidates, i), cell: cellColumns(c),
      v: c.volume.toFixed(0),
      z: c.formula_units == null ? "–" : c.formula_units.toFixed(2),
      m20: m20 === null ? "–" : m20.toFixed(1),
      un: String(unindexedOf(c)),
      abs: ab ? String(ab.absent) : null, of: ab ? `of ${ab.of}` : null,
      // a failed check counted nothing and its Rwp is infinite (WP-2329)
      rwp: ab && c.pawley ? (c.pawley.rwp * 100).toFixed(1) : "–",
    };
  }));
  const ch = $derived.by(() => {
    const most = (f: (r: (typeof rows)[number]) => string | null) =>
      Math.max(1, ...rows.map((r) => (f(r) ?? "").length));
    return {
      i: most((r) => String(r.i + 1)),
      cell: [0, 1, 2, 3, 4, 5].map((k) => most((r) => r.cell[k].value + r.cell[k].pad)),
      rel: most((r) => (r.rel ? `#${r.rel.of}` : "")),
      v: most((r) => r.v), z: most((r) => r.z), m20: most((r) => r.m20),
      un: most((r) => r.un), abs: most((r) => r.abs), of: most((r) => r.of),
      rwp: most((r) => r.rwp),
    };
  });

</script>

{#snippet blk(text: string, width: number)}<span class="blk" style:min-width="{width}ch">{text}</span>{/snippet}

{#snippet toggles(names: string[], on: (n: string) => boolean, flip: (n: string) => void, aria: string,
                  word: (n: string) => string = (n) => n)}
  <span class="tgs" role="group" aria-label={aria}>
    {#each names as n (n)}
      <button class="ib tg" aria-pressed={on(n)} disabled={busy} onclick={() => flip(n)}
        title={`${on(n) ? "Leave out" : "Include"} ${word(n)}`}>{word(n)}</button>
    {/each}
  </span>
{/snippet}

{#snippet fomName(name: string)}
  {#if FOM[name]}{FOM[name].word}{#if FOM[name].sub}<sub>{FOM[name].sub}</sub>{/if}{:else}{name}{/if}
{/snippet}

{#snippet noteList(list: any[])}
  {#each list as d, i (i)}
    <p class="dg"><span class="lvl" data-level={d.level}>{levelWord(d.level)}</span>
      {d.message}{#if d.where?.length}{" "}<span class="muted">({d.where.join("; ")})</span>{/if}</p>
  {/each}
{/snippet}

<div class="steppane" class:gone={step !== 2}>
  <div class="body">
    {#if failure}<p class="bad">{failure}</p>{/if}
    {#if draft}
      <div class="form">
        <div class="field">
          <span class="label"><Help for={searchHelp(field("systems"))}>Crystal systems</Help></span>
          {@render toggles(systemsVocab, (s) => draft!.search.systems === null
            || draft!.search.systems.includes(s), toggleSystem, "Crystal systems")}
        </div>
        <div class="field">
          <span class="label"><Help for={searchHelp(field("max_volume"))}>Largest volume</Help></span>
          <input class="num" inputmode="decimal" placeholder="from data" disabled={busy}
            aria-label="Largest cell volume" value={draft.search.max_volume ?? ""}
            onchange={(ev) => setSearch("max_volume", numOrNull((ev.currentTarget as HTMLInputElement).value))}
            title="Search no cell larger than this volume" />
          <span class="u">Å³</span>
        </div>
        <div class="field">
          <span class="label"><Help for={searchHelp(field("preset"))}>Time limit</Help></span>
          <span class="segmented" role="group" aria-label="Time limit">
            {#each limits as p (p.name)}
              {@const on = draft.search.total_budget_seconds == null && preset === p.name}
              <button class:on aria-pressed={on} disabled={busy}
                onclick={() => setLimit(p.name)}
                title={`Stop the search after ${limitWord(p.total_budget_seconds)}`}>{limitWord(p.total_budget_seconds)}</button>
            {/each}
          </span>
        </div>
        <details class="notes more">
          <summary title="Show or hide the rest of the search's settings">More settings</summary>
          <div class="field">
            <span class="label"><Help for={searchHelp(field("engines"))}>{label("engines")}</Help></span>
            {@render toggles(enginesVocab.map((e) => e.name), (n) => draft!.engines === null
              || draft!.engines.includes(n), toggleEngine, "Engines", engine)}
          </div>
          {#each asked.filter((s) => (centringsVocab[s]?.length ?? 0) > 1) as s (s)}
            <div class="field">
              <span class="label"><Help for={searchHelp(field("centrings"))}>Centrings, {s}</Help></span>
              {@render toggles(centringsVocab[s], (c) => !draft!.search.centrings?.[s]
                || draft!.search.centrings[s].includes(c), (c) => toggleCentring(s, c), `Centrings, ${s}`)}
            </div>
          {/each}
          {#each ["min_d_axis", "max_d_axis", "min_volume", "n_search_lines", "n_unindexed",
                  "k_sigma", "shift_allowance_deg", "budget_seconds", "total_budget_seconds",
                  "max_candidates", "seed"] as name (name)}
            {@const v = (draft.search as any)[name]}
            <div class="field">
              <span class="label"><Help for={searchHelp(field(name))}>{label(name)}</Help></span>
              <input class="num" inputmode="decimal" disabled={busy} value={v ?? ""}
                placeholder={field(name).optional ? "default" : undefined} aria-label={label(name)}
                onchange={(ev) => setSearch(name, numOrNull((ev.currentTarget as HTMLInputElement).value)
                  ?? (field(name).optional ? null : v))} title="Set this limit. Empty uses the default." />
            </div>
          {/each}
          <div class="field">
            <span class="label"><Help for={searchHelp(field("shift_template"))}>{label("shift_template")}</Help></span>
            <select disabled={busy} value={draft.search.shift_template ?? ""} aria-label={label("shift_template")}
              onchange={(ev) => setSearch("shift_template", (ev.currentTarget as HTMLSelectElement).value || null)}
              title="Choose the 2θ correction the search allows for">
              <option value="">none</option>
              {#each templatesVocab as t (t)}<option value={t}>{t}</option>{/each}
            </select>
          </div>
          <div class="field">
            <span class="label"><Help for={searchHelp(field("validate_candidates"))}>Validation</Help></span>
            <label class="check"><input type="checkbox" disabled={busy} checked={draft.validate_candidates}
              onchange={(ev) => { draft!.validate_candidates = (ev.currentTarget as HTMLInputElement).checked;
                                  void commit(); }} title="Fit each of the best cells to the whole pattern" /> Check the best cells by a Pawley fit</label>
          </div>
          <div class="field">
            <span class="label"><Help for={searchHelp(field("check_top"))}>{label("check_top")}</Help></span>
            <input class="num" inputmode="numeric" disabled={busy} placeholder="default"
              aria-label={label("check_top")} value={draft.check_top ?? ""}
              onchange={(ev) => { draft!.check_top = numOrNull((ev.currentTarget as HTMLInputElement).value);
                                  void commit(); }} title="Set how many of the best cells to check" />
          </div>
          <div class="field">
            <span class="label"><Help for={searchHelp(field("formula"))}>{label("formula")}</Help></span>
            <input class="text" spellcheck="false" disabled={busy} placeholder="none"
              aria-label="Formula" value={draft.formula ?? ""}
              onchange={(ev) => { setFormula(draft!, (ev.currentTarget as HTMLInputElement).value);
                                  void commit(); }}
                                  title="Give the sample's formula, to judge each cell's volume" />
          </div>
          <div class="field">
            <span class="label"><Help for={searchHelp(field("temperature"))}>{label("temperature")}</Help></span>
            <input class="num" inputmode="decimal" disabled={busy || draft.formula === null}
              placeholder="default" aria-label={label("temperature")} value={draft.temperature ?? ""}
              onchange={(ev) => { draft!.temperature = numOrNull((ev.currentTarget as HTMLInputElement).value);
                                  void commit(); }} title="Set the temperature the pattern was measured at" />
          </div>
          {#each [["prior_cells", priorCellText], ["prior_spacegroups", (s: string) => s]] as const as [name, show] (name)}
            <div class="field">
              <span class="label"><Help for={searchHelp(field(name))}>{label(name)}</Help></span>
              {#each (draft.search as any)[name] ?? [] as item, i (i)}
                <span class="prior num">{(show as (x: any) => string)(item)}<button class="ib" disabled={busy}
                  title="Drop this prior" onclick={() => dropPrior(name, i)}>×</button></span>
              {/each}
              {#if name === "prior_cells"}
                <input class="text" disabled={busy} placeholder="a b c α β γ" bind:value={priorText}
                  aria-label="Add an analogue cell" onkeydown={(ev) => ev.key === "Enter" && addPriorCell()}
                  title={tip("Type a known cell to try first: a b c α β γ", "enter")} />
              {:else}
                <input class="text" disabled={busy} placeholder="symbol" bind:value={sgText}
                  aria-label="Add an analogue space group" onkeydown={(ev) => ev.key === "Enter" && addPriorSg()}
                  title={tip("Type a space group to try first", "enter")} />
              {/if}
            </div>
          {/each}
        </details>
        {#if formError}<p class="bad">{formError}</p>{/if}
      </div>
    {/if}

    {#if indexing}
      <h3>Searching</h3>
      <table class="lines sys">
        <tbody>
          {#each asked as s (s)}
            {@const state = systemState(s)}
            <tr><td>{s}</td><td class="note" class:live={state === "searching…"}>{state}</td></tr>
          {/each}
        </tbody>
      </table>
      {#if found.length}
        <h3>Found so far <span class="muted">not graded until the search ends</span></h3>
        <table class="lines found">
          <tbody>
            {#each found as f, i (i)}
              <tr><td class="num">{cellLine({ cell: f.cell, cell_esd: [], system: f.system })}</td>
                <td class="note">{f.system}</td></tr>
            {/each}
          </tbody>
        </table>
      {/if}
    {:else if answer}
      {#if coverage.notSearched.length || coverage.stopped.length}
        <!-- what the search did not cover, said whatever it found (WP-1042) -->
        <p class="coverage">
          {#if coverage.notSearched.length}Not searched: {coverage.notSearched.join(", ")}.{/if}
          {#if coverage.stopped.length}Stopped early: {coverage.stopped.join(", ")}.{/if}
          {#if coverage.ceiling != null}The {coverage.ceiling % 60 ? `${coverage.ceiling}-second`
            : `${coverage.ceiling / 60}-minute`} limit ran out.{/if}
        </p>
      {/if}
      {#if !candidates.length}
        <p class="muted">No candidate cells.{#if answer.result?.quality?.abstained_reason}
          {" "}{answer.result.quality.abstained_reason}{/if}</p>
      {:else}
        <h3>Candidates <span class="muted">{candidates.length}, ranked by rietx</span></h3>
        <div class="candsw">
        <table class="lines cands">
          <!-- the cell as six columns, and a row's relation to another on its own
               line, compact, its explanation one click away (the maintainer,
               2026-11-23). Every head is centred over its column's values,
               which keep their own alignment inside a block (the third look);
               a unit sits in the head, under its name, and never in a cell;
               a spanner groups the lengths and the angles -->
          <thead>
            <tr><th rowspan="2">#</th><th rowspan="2" aria-label="Relation"></th>
              <th class="span" colspan="3"><span>Lengths (Å)</span></th>
              <th class="span ang" colspan="3"><span>Angles (°)</span></th>
              <th class="text" rowspan="2">Lattice</th><th>V</th>
              {#if zColumn}<th rowspan="2"><Help for={searchHelp(field("formula"))}>Z</Help></th>{/if}
              <th rowspan="2">M₂₀</th><th rowspan="2">Unindexed</th>
              <th colspan="2" rowspan="2">Absent</th>
              <th class="gap">Rwp</th><th class="text" rowspan="2">Grade</th></tr>
            <tr>{#each ["a", "b", "c", "α", "β", "γ"] as n, k (n)}<th class:ang={k === 3}>{n}</th>{/each}
              <th class="unit">(Å³)</th><th class="unit gap">(%)</th></tr>
          </thead>
          <tbody>
            {#each rows as r (r.i)}
              <tr class:sel={chosen === r.i} data-cand={r.i}
                onpointerenter={() => void hover(r.i)} onpointerleave={() => void hover(null)}
                onclick={() => { if (r.i !== chosen) judge(r.i); }}>
                <td class="num">{@render blk(String(r.i + 1), ch.i)}</td>
                <!-- the mark right-aligned in a fixed room and the row it names
                     after it, so each lines up from row to row; a click opens
                     the row's summary and the manual link of the relation's
                     `cell_relations` entry (the maintainer, 2026-11-23) -->
                <td class="rel num">{#if r.rel}<Help for={r.rel.key} title={r.rel.text}><span
                  class="relm">{r.rel.mark}</span><span class="relt"
                  style:min-width="{ch.rel}ch">#{r.rel.of}</span></Help>{/if}</td>
                {#each r.cell as col, k (k)}
                  <td class="num" class:ang={k === 3} class:fixed={col.fixed}><span class="blk"
                    style:min-width="{ch.cell[k]}ch">{col.value}{#if col.pad}<span class="pad"
                    style:width="{col.pad.length}ch"></span>{/if}</span></td>
                {/each}
                <td class="text">{r.c.system} {r.c.centring}</td>
                <td class="num">{@render blk(r.v, ch.v)}</td>
                {#if zColumn}<td class="num">{@render blk(r.z, ch.z)}</td>{/if}
                <td class="num">{@render blk(r.m20, ch.m20)}</td>
                <td class="num">{@render blk(r.un, ch.un)}</td>
                {#if r.abs === null}
                  <td class="num" colspan="2">–</td>
                {:else}
                  <td class="num abs">{@render blk(r.abs, ch.abs)}</td>
                  <td class="num of"><span class="blk" style:min-width="{ch.of}ch"><span
                    class="u">of</span>{r.of?.slice(2)}</span></td>
                {/if}
                <td class="num gap">{@render blk(r.rwp, ch.rwp)}</td>
                <td class="text grade">{r.c.confidence}</td>
              </tr>
            {/each}
          </tbody>
        </table>
        </div>
      {/if}
      {#if notes.length}
        <details class="notes">
          <summary title="Show or hide what the search reported">Notes from the search ({notes.length})</summary>
          {@render noteList(notes)}
        </details>
      {/if}
    {/if}
  </div>
  <div class="foot">
    {#if indexing}
      <button class="ghost" onclick={stop} title="Stop the search and keep the cells found so far">Stop</button>
      <span class="why num">{clock(elapsed)} elapsed{#if budget != null}, about
        {clock(Math.max(0, budget - elapsed))} left{/if}</span>
    {:else if answer && candidates.length}
      <button disabled={chosen === null} onclick={() => onstep(3)} title="Go to the Judge step"
        >Judge{chosen === null ? "" : ` #${chosen + 1}`} ›</button>
      <button class="ghost" disabled={busy || !nLines} onclick={startIndex}
        title="Search again with these settings">Index again</button>
    {:else}
      <button disabled={busy || !nLines} onclick={startIndex}
        title="Search for cells that explain the used lines">{answer ? "Index again" : "Index"}</button>
      {#if !nLines}<span class="why">Pick peaks first.</span>{/if}
    {/if}
  </div>
</div>

<div class="steppane" class:gone={step !== 3}>
  {#if chosen === null || !candidates[chosen]}
    <div class="body">
      <p class="empty"><button class="ghost" onclick={() => onstep(2)} title="Go back to the Index step">Choose a candidate in Index</button></p>
    </div>
  {:else}
    {@const i = chosen}
    {@const c = candidates[i]}
    {@const ab = absentOf(c)}
    <div class="body">
      {#if failure}<p class="bad">{failure}</p>{/if}
      <div class="nav">
        <button class="ib" aria-label="Previous candidate" disabled={i === 0}
          onclick={() => judge(i - 1)} title="Show the previous candidate">‹</button>
        <span><b>#{i + 1}</b> <span class="muted">of {candidates.length}</span></span>
        <button class="ib" aria-label="Next candidate" disabled={i >= candidates.length - 1}
          onclick={() => judge(i + 1)} title="Show the next candidate">›</button>
        <span class="grow"></span>
        <span class="muted">{c.system} {c.centring}</span>
      </div>
      <p class="num cellline">{cellLine(c, true)}, V = {c.volume.toFixed(1)} Å³</p>
      <!-- the relation line keeps its height when empty, so stepping between
           candidates moves nothing under it -->
      <p class="relline">{candidateRelation(candidates, i)?.text ?? " "}</p>

      <h3>Grade <span class="muted">{c.confidence}</span></h3>
      <p class="caveats">
        {#each c.confidence_caveats as k, ki (k)}{#if ki}{", "}{/if}<span
          class:bad={refuting.includes(k)}>{caveat(k)}</span>{:else}<span class="muted">no caveats</span>{/each}
      </p>

      <!-- the check's own mode (`PawleyValidation.mode`): a Pawley fit since WP-2011,
           a Le Bail one when asked for or in a record written before, which carries no mode -->
      <h3>{c.pawley && c.pawley.mode !== "pawley" ? "Le Bail" : "Pawley"} check</h3>
      {#if c.pawley && ab}
        <dl class="kv">
          <dt>Rwp</dt><dd class="num">{(c.pawley.rwp * 100).toFixed(1)} %</dd>
          <dt>Predicted lines with no peak</dt>
          <dd><span class="num">{ab.absent}</span> of <span class="num">{ab.of}</span></dd>
          <dt>Peaks no line explains</dt><dd class="num">{c.pawley.unmatched_observed ?? "–"}</dd>
        </dl>
      {:else if c.pawley}
        <!-- the fit raised, so the check counted nothing (WP-2329); why is the
             check's own diagnostic (INDEX_VALIDATION_FAILED), which the cell's
             notes do not carry -->
        <p class="muted">The whole-pattern fit failed, so nothing was checked.</p>
        {#if c.pawley.diagnostics?.length}{@render noteList(c.pawley.diagnostics)}{/if}
      {:else}
        <p class="muted">Not checked by a whole-pattern fit.</p>
      {/if}

      <h3>Figures of merit</h3>
      <dl class="kv">
        {#each c.fom as f (f.name)}
          <!-- each figure's blind spot is one click away -->
          <dt>{#if f.blind_spot}<Help text={f.blind_spot}>{@render fomName(f.name)}</Help>
            {:else}{@render fomName(f.name)}{/if}</dt>
          <dd class="num">{fomValue(f)}</dd>
        {/each}
        <dt>Found by</dt><dd>{c.found_by.map(engine).join(", ")}</dd>
      </dl>
      {#each c.ambiguity ?? [] as partner, k (k)}
        <p class="partner">Geometrically indistinguishable from <span class="num"
          >{cellText(partner.cell)}</span> ({partner.system}, index {partner.index}).</p>
      {/each}
      {#if collectTo(c) !== null}
        <p class="warn">Collect to 2θ ≈ {collectTo(c)?.toFixed(1)}° to tell this cell from its partner.</p>
      {/if}
      {#if c.diagnostics?.length}
        <details class="notes">
          <summary title="Show or hide what the search reported about this cell">Notes on this cell ({c.diagnostics.length})</summary>
          {@render noteList(c.diagnostics)}
        </details>
      {/if}

      <h3>Space group</h3>
      {#if !screen}
        <button class="ghost" disabled={busy} onclick={() => screenExtinctions(i)} title="Rank the space groups this cell's absent lines allow"
          >{screening ? "Screening extinctions…" : "Screen extinctions"}</button>
      {:else}
        <table class="lines classes">
          <thead>
            <tr><th>Class</th><th class="r">ΔBIC</th><th class="r">Tested</th><th>Groups</th></tr>
          </thead>
          <tbody>
            {#each classOrder as { c: cls, k } (k)}
              <!-- a refuted class stays, muted, as evidence (call 17) -->
              <tr class:off={cls.refuted} class:sel={activeClass === k} data-class={k}
                onclick={() => { chosenClass = k; chosenGroup = null; pending = null; }}>
                <td><SpaceGroup symbol={cls.symbol} />{#if extinction?.best === k}<span class="mark">rietx's pick</span>{/if}</td>
                <td class="r num">{cls.screened ? cls.delta_bic.toFixed(1) : "–"}</td>
                <td class="r num">{#if cls.n_absent}{cls.screened ? cls.n_testable ?? "–" : "–"}<span
                  class="u">{" "}of {cls.n_absent}</span>{:else}–{/if}</td>
                <!-- the lines that refute a class are one click away, so each row
                     keeps one line as the prototype draws it -->
                <td class="note">{#if cls.refuted && cls.n_present}<Help text={refutation(cls)}>refuted</Help>{:else}{cls.refuted
                  ? "refuted" : !cls.screened ? "not screened"
                  : cls.space_groups.length === 1 ? "" : `${cls.space_groups.length} groups`}{/if}{#if
                  !cls.refuted && cls.screened && cls.space_groups.length === 1}<SpaceGroup symbol={cls.space_groups[0]} />{/if}</td>
              </tr>
            {/each}
          </tbody>
        </table>
        {#if activeGroups.length}
          <div class="field">
            <span class="label">Adopt in</span>
            <span class="segmented sgs" role="group" aria-label="Space group">
              {#each activeGroups as g (g)}
                <button class:on={activeGroup === g} aria-pressed={activeGroup === g}
                  onclick={() => { chosenGroup = g; pending = null; }} title={`Adopt the cell in ${g}`}><SpaceGroup symbol={g} /></button>
              {/each}
            </span>
          </div>
        {/if}
        {#if screen.diagnostics?.length}
          <details class="notes">
            <summary title="Show or hide what the screen reported">Notes from the screen ({screen.diagnostics.length})</summary>
            {@render noteList(screen.diagnostics)}
          </details>
        {/if}
      {/if}
    </div>
    <div class="foot">
      {#if pending}
        <span class="why">Adopt #{pending.index + 1}{#if pending.group}{" "}in <SpaceGroup symbol={pending.group} />{/if}
          {" "}as a Pawley start</span>
        <button class="ghost" onclick={() => (pending = null)} title="Leave the project as it is">Revert</button>
        <button disabled={busy} onclick={apply} title="Put this cell in the project as a Pawley phase">Apply</button>
      {:else}
        <button disabled={busy} onclick={() => (pending = { index: i, group: activeGroup })} title="Choose this cell. Nothing changes until you apply it."
          >Adopt as a Pawley start</button>
        <!-- the grade and its caveats beside Adopt, and the gate's own
             sentence a click away (ruling B, WP-2124) -->
        <span class="why">{#if verdicts[i]?.picked}rietx's pick, grade {c.confidence}{:else}<Help
          text={verdicts[i]?.why || "The grade and its caveats are recorded with the adoption."}
          >Grade {c.confidence}{c.confidence_caveats.length ? `: ${c.confidence_caveats.map(caveat).join(", ")}` : ""}</Help>{/if}</span>
      {/if}
    </div>
  {/if}
</div>

<style>
  .steppane {
    flex: 1 1 auto;
    min-height: 0;
    display: flex;
    flex-direction: column;
  }

  .steppane.gone {
    display: none;
  }

  .body {
    flex: 1 1 auto;
    min-height: 0;
    overflow: auto;
    padding: 6px 12px 12px;
  }

  /* the step's one action, pinned under its body (the prototype's foot) */
  .foot {
    flex: none;
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 6px 12px;
    border-top: 1px solid var(--line);
  }

  h3 {
    margin: 14px 0 6px;
  }

  h3 .muted {
    font-weight: 400;
    margin-left: 4px;
  }

  .field {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 10px;
    min-height: 36px;
  }

  .field .label {
    flex: none;
    width: 8.5em;
    color: var(--muted);
  }

  .field input.num {
    width: 10ch;
  }

  .field input.text {
    width: 16ch;
  }

  .tgs {
    display: inline-flex;
    flex-wrap: wrap;
    gap: 4px;
  }

  /* a toggle among several that may all be on: the accent's text role while
     on, a faint dashed box while off, as the fit windows' line toggles */
  .tg {
    border: 1px solid var(--accent-ink);
    color: var(--accent-ink);
  }

  .tg[aria-pressed="false"] {
    border: 1px dashed var(--line-strong);
    color: var(--muted);
  }

  .check {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    cursor: pointer;
  }

  .prior {
    display: inline-flex;
    align-items: center;
    gap: 2px;
  }

  details.notes {
    margin: 12px 0;
    color: var(--muted);
  }

  details.notes summary {
    cursor: pointer;
    color: var(--fg);
  }

  details.more[open] {
    padding-bottom: 6px;
  }

  .dg {
    margin: 6px 0 0 14px;
  }

  /* a note's level is a word in its level's ink, as the Pick peaks step
     draws one (WP-2252) */
  .dg .lvl {
    color: var(--fg);
  }

  .dg .lvl[data-level="warning"] {
    color: var(--warn);
  }

  .dg .lvl[data-level="error"] {
    color: var(--bad);
  }

  table.lines {
    width: 100%;
    border-collapse: collapse;
  }

  .lines th {
    position: sticky;
    top: 0;
    z-index: 1;
    height: 28px;
    padding: 0 6px;
    background: var(--bg);
    border-bottom: 1px solid var(--line);
    text-align: left;
    font-weight: 400;
    color: var(--muted);
    white-space: nowrap;
  }

  .lines td {
    height: 28px;
    padding: 2px 6px;
    white-space: nowrap;
  }

  .lines .r {
    text-align: right;
  }

  .cands tbody tr {
    cursor: pointer;
  }

  @media (hover: hover) {
    .cands tbody tr:hover td {
      background: var(--hover);
    }
  }

  .lines tr.sel td {
    background: color-mix(in srgb, var(--accent) 14%, transparent);
  }

  /* each column as wide as its widest head or value and no wider, so no
     column carries slack for a head to sit over (the third look) */
  table.cands {
    width: auto;
  }

  /* a value the crystal system sets is muted. A set angle is written whole,
     and its missing places stay as empty room (`.pad`), so its integer part
     sits under a refined angle's */
  .cands td.fixed {
    color: var(--muted);
  }

  .cands .pad {
    display: inline-block;
  }

  /* tabular figures, so equal places put the points under each other */
  .cands td.num {
    font-variant-numeric: tabular-nums;
  }

  /* every head is centred over its column on the column's baseline, and the
     values sit in a block as wide as the widest of them, centred under it:
     numbers right-aligned in the block, so the decimal points line up */
  .cands th {
    vertical-align: bottom;
    text-align: center;
  }

  .cands td.num {
    text-align: center;
  }

  .cands .blk {
    display: inline-block;
    text-align: right;
  }

  /* a word column's values are as wide as the column, so they read from the
     left; a grade is one short word and sits under its head */
  .cands td.text {
    text-align: left;
  }

  .cands td.grade {
    text-align: center;
  }

  /* a unit under its name: one head over two rows, with no rule between */
  .cands thead tr:first-child th:not([rowspan]):not(.span) {
    border-bottom: none;
    height: auto;
  }

  .cands th.unit {
    height: auto;
  }

  /* a spanner names a group of columns, centred over them, with a rule
     under it that stops short of its neighbour's */
  .cands th.span {
    text-align: center;
    border-bottom: none;
  }

  .cands th.span span {
    display: block;
    padding-bottom: 2px;
    border-bottom: 1px solid var(--line-strong);
  }

  /* the relation: its mark right-aligned in a room of its own, so a one-
     glyph mark and `2×` end at one x, then the row it names, read from the
     left, then a gap before the cell */
  .cands td.rel {
    color: var(--muted);
    text-align: left;
    padding-right: 14px;
  }

  .cands .relm {
    display: inline-block;
    min-width: 2.5ch;
    text-align: right;
  }

  .cands .relt {
    display: inline-block;
    padding-left: 0.4ch;
    text-align: left;
  }

  /* space separates the lengths from the angles (STYLE.md § Spacing), a
     word from the right-aligned number before it, and the two-cell absent
     column from Rwp */
  .cands .ang,
  .cands .text {
    padding-left: 14px;
  }

  .cands .gap {
    padding-left: 12px;
  }

  /* the absent count and the lines it is a share of: two cells, so each
     number is right-aligned in its own column; an unchecked row's dash spans
     both, centred under the head */
  .cands td.abs {
    padding-right: 0;
  }

  .cands td.of {
    padding-left: 4px;
  }

  /* past the panel's width the table scrolls in its own box (Params' atom
     table), never the step's form with it */
  .candsw {
    overflow-x: auto;
  }

  .cands th,
  .cands td {
    padding-left: 4px;
    padding-right: 4px;
  }

  .note {
    color: var(--muted);
  }

  .live {
    color: var(--accent-ink);
  }

  /* what the search did not cover: edged in the danger colour (call 6) */
  .coverage {
    margin: 10px 0;
    padding: 6px 10px;
    border-left: 2px solid var(--bad);
    background: var(--hover);
  }

  .num {
    font-family: var(--mono-family);
  }

  .u,
  .muted {
    color: var(--muted);
  }

  .why {
    flex: 1 1 12em;
    min-width: 0;
    color: var(--muted);
  }

  .bad {
    color: var(--bad);
  }

  .warn {
    color: var(--warn);
  }

  .empty {
    margin: 10px 0;
  }

  .nav {
    display: flex;
    align-items: center;
    gap: 6px;
    min-height: 34px;
  }

  /* the candidate's number heads what follows it, so it takes a heading's
     weight, never the browser's heavier bold (WP-2253) */
  .nav b {
    font-weight: 600;
  }

  .grow {
    flex: 1 1 auto;
  }

  .cellline {
    margin: 6px 0 0;
  }

  /* one line high even when empty */
  .relline {
    margin: 2px 0 0;
    min-height: 1.4em;
    color: var(--muted);
  }

  .caveats {
    margin: 0;
  }

  .kv {
    display: grid;
    grid-template-columns: max-content auto;
    gap: 4px 16px;
    margin: 0;
  }

  .kv dt {
    color: var(--muted);
  }

  .kv dd {
    margin: 0;
  }

  .partner {
    margin: 8px 0 0;
  }

  .classes tbody tr {
    cursor: pointer;
  }

  .classes tr.off td {
    color: var(--muted);
  }

  /* "rietx's pick": the gate's class, in the accent's text role */
  .mark {
    margin-left: 8px;
    color: var(--accent-ink);
  }

  .sgs {
    margin: 0;
  }
</style>
