<script lang="ts">
  /**
   * The series workflow's steps at `/next` (WP-2243, piece R7 of WP-2214's
   * plan), mounted across the model panel while the workflow is up.
   *
   * The design is round 12's (2026-11-08, closed "looks great"), restated in
   * WP-2243 § The design. Each step shows only what that step needs, and its
   * one action sits in a foot pinned under it: the workflow hides the action
   * bar, so that action is the view's one filled primary.
   *
   * Patterns. The files in series order: Add files… for many at once, Sort by
   * the axis, a typed coordinate per file and × to remove it (no drag to
   * reorder, call 15). Then the walk: the axis name and Order, a tick per
   * group under "Refined in each pattern" (an unticked group is held on every
   * pattern, `Declaration(held=...)`, task 10), and the carried-over globs
   * under More settings. The order is the series, so every
   * edit sends the whole list in one `PUT /api/series` and the answer replaces
   * this panel's list (WP-1016).
   *
   * First fit. The walk's first pattern refined alone under the project's
   * plan (`run(kind="series_first")`), never the project's own fit: four
   * label-value rows say what it is fitted with, a progress line while it
   * runs, and its Rwp, GoF, iterations and warnings after. A series run then
   * starts from its refined models while the walk starts at that pattern and
   * the model has not moved (calls 18, 19; `seriesfirst.ts`). Open in
   * Refinement hands the pattern to the Refinement workflow when it is the
   * project's own pattern.
   *
   * Run. The run's table fills as fits land, folded from the events the page
   * already follows (`seriesrun.ts`), and the record replaces the fold once
   * the run ends. Stop keeps what finished (call 10).
   *
   * Results. The record read whole (`seriesresults.ts`): three label-value
   * rows with no verdict (call 11), the last two with Plot, one row per
   * pattern, every value at the selected pattern with a tick that plots it
   * on Trends (call 20), that pattern's warnings, and the series' warnings and
   * largest steps under disclosures. A summary row's Plot, and a row of the
   * largest steps, plots its value, selects the pattern it names and shows
   * Trends (`ongraph`); what Trends plots is this panel's (`ontrends`).
   *
   * One selected pattern links the tables and the Pattern graph (round 12,
   * calls 2 and 9; `seriespattern.ts`). A row click, ‹ › in the graph's title
   * and ↑ ↓ move it; during a run it follows the pattern being fitted until a
   * row click, and "Follow the run" resumes. Following, the graph keeps the
   * last finished fit until the next one lands (`graphed`, WP-2430). ⌘-click and Shift-click add rows,
   * and the graph draws their observed patterns together (the maintainer,
   * 2026-12-16; `picked`). The panel hands the frame what
   * the graph draws (`onview`), mid-run too, and the Map the row it marks
   * (`onmark`); a Map click comes back through `select`.
   */
  import { onMount, untrack } from "svelte";

  import { api } from "../api";
  import { asRequest, groupNote, heldAfter, sortByX, type FirstFit, type RefinedGroup, type SeriesEntry,
           type SeriesPattern, type SeriesSetup } from "../lib/series";
  import { stageProgress, type EngineEvent, type RunState } from "../lib/stream";
  import type { Step } from "../lib/workflows";
  import { warned } from "../lib/py";
  import type { HelpCorpus } from "../lib/help";
  import { filesNotes } from "../lib/readnotes";
  import FileRefusal from "../panels/FileRefusal.svelte";
  import ReadNotes from "../panels/ReadNotes.svelte";
  import { refusalOf, type Refusal } from "../lib/refusal";
  import type { Say } from "./console";
  import {
    answerOf, countText, failedText, failureAt, failureLines, gapAt, largestGap, nameParts, pathName, seriesWarnings, sizedSteps, valueGroups,
    valueTag, warningsOf, type SeriesAnswer,
  } from "./seriesresults";
  import { esdText } from "../lib/series";
  import {
    ORDER, agreementLines, axisWord, emptyProgress, excludedText, fitsDone, fittingText, fold,
    inOrder, merged, pastedColumn, rwpText,
    coordText, pointPads, spanOf, walksOf, withheldLine, type RunProgress,
  } from "./seriesrun";
  import {
    drawnPlace, followed, loadMember, markedIn, picked, rowsOf, sameMembers, stepped, subText,
    type ListName, type Member, type Selection, type SeriesView,
  } from "./seriespattern";
  import Scans from "./Scans.svelte";
  import { cutShort, type Watch } from "./watch";
  import { fileText, scanMembers, sigmaText, type ScanFacts } from "./seriesscans";
  import { defaultPlotted, type TrendsView } from "./seriestrends";
  import { escapeDrops } from "../lib/typedbox";
  import {
    fittingLine, keepsText, modelText, planText, rangeText, seeds, startText, startedFromAt, walkStart,
    warningsText,
  } from "./seriesfirst";

  let {
    step = 0,
    steps,
    corpus = null,
    busy = false,
    watch = null,
    run = null,
    say = () => {},
    onstep = () => {},
    onrun = async () => {},
    onstop = () => {},
    onview = () => {},
    ontrends = () => {},
    ongraph = () => {},
    onstaged = () => {},
    onmark = () => {},
    onrefine = () => {},
    onsavetable = () => {},
  }: {
    step?: number;
    steps: readonly Step[];
    /** the help entries, whose titles say what a reader changed */
    corpus?: HelpCorpus | null;
    busy?: boolean;
    /** another process runs the series and this window only looks (WP-2391):
     *  the list and the settings are read, and nothing here starts a run */
    watch?: Watch | null;
    /** the run frame, which says whether the run in flight is a series */
    run?: RunState | null;
    say?: Say;
    /** move the strip to another step */
    onstep?: (step: number) => void;
    /** start a run behind its call (the shell's, so the Console holds it) */
    onrun?: (body: Record<string, unknown>, text: string, script?: string | null) => Promise<void>;
    onstop?: () => void;
    /** what the Pattern graph draws for the series, or null with no pattern */
    onview?: (view: SeriesView | null) => void;
    /** what the Trends graph draws, or null with no record (task 6) */
    ontrends?: (view: TrendsView | null) => void;
    /** show a graph tab: a summary row's Plot shows Trends */
    ongraph?: (tab: "trends") => void;
    /** the server took a new list or walk, so the Map asks again */
    onstaged?: () => void;
    /** the row the Map marks: the drawn pattern's place in the staged list,
     *  or null while the drawn one is the run's on a list since edited */
    onmark?: (staged: number | null) => void;
    /** Open in Refinement: the frame switches to the Refinement workflow */
    onrefine?: () => void;
    /** Save table…: the File menu's export dialog for the series table (WP-2243 task 12) */
    onsavetable?: () => void;
  } = $props();

  let setup = $state.raw<SeriesSetup | null>(null);
  let patterns = $state.raw<SeriesPattern[]>([]);
  let failure = $state("");
  /** the last file that was not read, drawn while `failure` is its sentence */
  let fileRefused = $state.raw<Refusal | null>(null);
  let reading = $state("");
  let carryText = $state("");
  let moreOpen = $state(false);
  /** the record of the last series run in this session */
  let entries = $state.raw<SeriesEntry[] | null>(null);
  /** the record's answer whole, which the Results step reads */
  let answer = $state.raw<SeriesAnswer | null>(null);
  let cancelled = $state(false);
  let progress = $state.raw<RunProgress>(emptyProgress());
  /** a series run this page started or saw in flight */
  let ran = $state(false);
  /** the list or the walk changed after the last run (call 13) */
  let changed = $state(false);
  /** the pattern chosen, on the list it was chosen on; null draws the first */
  let sel = $state.raw<Selection | null>(null);
  /** the selection moves with the pattern being fitted (call 9) */
  let follow = $state(false);
  /** a run's record is being read, at its end, when the run's list still
   *  holds, or as the panel opens on a series that has run */
  let awaiting = $state(false);
  let fileInput: HTMLInputElement | undefined = $state();
  /** the list and the walk the last run ran over, taken when its record is
   *  read: the Run step's rows are keyed by series index, so an edit after the
   *  run must not re-label them. Null while a run is in flight, when the
   *  server's list is the run's, since every edit is refused until it ends. */
  let ranOver = $state.raw<{ patterns: SeriesPattern[]; direction: string } | null>(null);
  /** this panel started the run now rising, so its progress is already reset */
  let startedHere = false;
  /** a run asked for and not yet rising, so the Run step offers no results */
  let starting = $state(false);
  /** the values Trends plots, in the order they were ticked; Rwp and the
   *  first phase's cell until a tick changes them (call 12) */
  let plotted = $state.raw<string[]>([]);
  let plotTouched = false;
  /** the last run's walk started from the First fit's models (task 9) */
  let ranFromFirst = $state(false);

  const settings = $derived(setup?.settings ?? null);
  const axis = $derived(settings?.x_label ?? "index");
  const span = $derived(spanOf(patterns));
  const sorted = $derived(inOrder(patterns));
  /** `run` describes a run in flight. `busy` says more: it is true for good in a
   *  window that watches, and while the next run is only asked for. */
  const inFlight = $derived(watch ? run?.state !== "idle"
    : run?.state === "running" || run?.state === "cancelling");
  const running = $derived(inFlight && run?.run?.kind === "series");
  /** every edit sends the whole list, so none is taken before the server's
   *  own list is here: files added sooner replaced the saved series, or
   *  joined it a second time */
  const editable = $derived(!!setup && !busy && !reading && !watch);
  const walks = $derived(walksOf(settings?.direction ?? "forward"));
  const rows = $derived(ranOver?.patterns ?? patterns);
  const runDirection = $derived(ranOver?.direction ?? settings?.direction ?? "forward");
  const runWalks = $derived(walksOf(runDirection));
  const firstFitBuilt = $derived(!!steps[1]?.built);
  /** a series needs two patterns to run */
  const few = $derived(patterns.length < 2);
  // -- First fit (task 9, `seriesfirst.ts`) ------------------------------
  const ff = $derived(setup?.first_fit ?? null);
  /** where the walk starts in the staged list */
  const ffAt = $derived(ff?.at ?? walkStart(settings?.direction ?? "forward", patterns.length));
  const ffPattern = $derived(patterns[ffAt] ?? null);
  const ffFit = $derived(ff?.fit ?? null);
  /** the held fit seeds the next run */
  const ffDone = $derived(seeds(ff));
  const fitting = $derived(inFlight && run?.run?.kind === "series_first");
  const heading = $derived(patterns.length
    ? `${patterns.length} file${patterns.length === 1 ? "" : "s"}`
      + (span ? `, ${span[0].toFixed(1)}–${span[1].toFixed(1)}° 2θ` : "") : "");

  onMount(() => {
    void load();
  });

  /** Fold one event the page follows; the shell hands every one in. */
  export function event(e: EngineEvent) {
    const next = fold(progress, e);
    if (next !== progress) {
      progress = next;
      ran = true;
    }
  }

  /** Forget the last run's table, for a run about to fill a new one. */
  function clearRun() {
    ranOver = null;
    progress = emptyProgress();
    entries = null;
    answer = null;
    cancelled = false;
  }

  // a series run ending reads its record: the entries replace the fold's guess
  let wasRunning = false;
  $effect(() => {
    const now = running;
    untrack(() => {
      if (now) ran = true;
      // a run another page started folds onto an empty table, never onto the
      // last run's fits and rungs
      if (now && !wasRunning && !startedHere) clearRun();
      if (now) starting = false;
      if (now && !wasRunning) follow = true;
      if (now) startedHere = false;
      // a run that failed left the server's record at the run before it
      if (wasRunning && !now) {
        // only a run whose record will be read keeps its list meanwhile: a
        // failed one left the server at the run before it, which is not the
        // list this panel shows
        // a watched series leaves what landed, however it ended
        const read = !!watch || run?.run?.status !== "failed";
        awaiting = read;
        void load(read);
      }
      wasRunning = now;
    });
  });

  // a first fit ending reads the setup again, which holds its result
  let wasFitting = false;
  $effect(() => {
    const now = fitting;
    untrack(() => {
      if (wasFitting && !now) {
        if (run?.run?.status === "failed") failure = run.run.error?.message ?? "The first fit failed.";
        void load(false);
      }
      wasFitting = now;
    });
  });

  /** the newest read that asked for the record: only it says the record is in,
   *  since one begun before a run ended can finish after that run's own began */
  let recordRead = 0;
  async function load(answer = true) {
    const mine = answer ? ++recordRead : 0;
    try {
      absorb(await api.series() as SeriesSetup);
      failure = "";
      if (setup?.running) await replay();
      if (setup?.running) await readLanded();
      // while a run is in flight the record is still the run before it
      else if (answer && setup?.has_result) {
        awaiting = true;
        await loadAnswer();
      }
    } catch (error) {
      failure = (error as Error).message;
    } finally {
      if (mine === recordRead) awaiting = false;
    }
  }

  /** A panel mounted mid-run folds the run's buffered events, which the
   *  server clears when a run starts; the shell hands in the rest. */
  async function replay() {
    const { events } = await api.events(0) as { events: EngineEvent[] };
    let p = progress;
    // a watching window's buffer holds the runs before this one too
    const from = watch?.run?.created ?? 0;
    for (const e of events) if (e.t >= from && (!e.run || e.run === watch?.run?.id)) p = fold(p, e);
    if (p !== progress) {
      progress = p;
      ran = true;
    }
  }

  /** A watched series' patterns so far, while it runs: its record grows as
   *  each lands, so Trends and Results fill as the run goes. */
  async function readLanded() {
    if (!watch?.run?.landed) return;
    const id = watch.run.id;
    try {
      const payload = await api.seriesResult();
      if (!running || watch?.run?.id !== id) return;  // its end is read whole
      answer = answerOf(payload);
      progress = merged(progress, answer.entries, firstPass);
      if (!plotTouched) plotted = defaultPlotted(answer);
    } catch {
      // nothing has landed yet
    }
  }
  $effect(() => {
    void watch?.run?.landed;
    untrack(() => { if (running) void readLanded(); });
  });

  async function loadAnswer() {
    try {
      const payload = await api.seriesResult();
      answer = answerOf(payload);
      entries = answer.entries;
      // a run keeps what was ticked, less the values its record lacks
      const has = new Set(["rwp", "gof", ...answer.trajectories.map((t) => t.path)]);
      plotted = plotTouched ? plotted.filter((p) => has.has(p)) : defaultPlotted(answer);
      ranFromFirst = !!payload.first_fit;
      cancelled = (payload.result.diagnostics ?? [])
        .some((d: { code: string }) => d.code === "SEQUENTIAL_CANCELLED");
      // the list as the run left it (no edit lands while one is in flight),
      // and the walk the record says ran
      const direction = settings?.direction ?? "forward";
      ranOver ??= { patterns: runList(payload), direction: payload.has_backward ? "both"
        : direction === "both" ? "forward" : direction };
      // the record keeps the second walk as a series of its own; the first
      // walk is merged last, since `merged` puts its walk first
      const second = payload.result.backward?.entries as SeriesEntry[] | undefined;
      if (second) progress = merged(progress, second, "backward");
      progress = merged(progress, entries, ranOver.direction);
      ran = true;
    } catch {
      // nothing has run in this session: the Run step's empty state
    }
  }

  /** The list the record's run fitted, for a page that did not follow it:
   *  the staged list while the record's labels agree with it place by place,
   *  else the record's own labels and coordinates. After an edit and a
   *  reload the staged list is not the run's, and the graph's run-list fetch
   *  must not draw one file under another's name. */
  function runList(payload: any): SeriesPattern[] {
    const named = new Map<number, { label: string; x: number | null }>();
    for (const e of [...(payload.result.entries ?? []), ...(payload.result.failures ?? [])]) {
      named.set(e.index, { label: e.label, x: e.x ?? null });
    }
    const agree = [...named].every(([k, m]) => patterns[k]?.label === m.label);
    if (agree) return patterns;
    const n = Math.max(...named.keys()) + 1;
    return Array.from({ length: n }, (_, k) => ({
      upload: `run:${k}`, filename: named.get(k)?.label ?? `#${k + 1}`,
      label: named.get(k)?.label ?? `#${k + 1}`, x: named.get(k)?.x ?? null,
      reader: "", reader_options: {}, n_points: 0, two_theta_range: [0, 0], has_sigma: false,
    }));
  }

  /** the held globs a tick under "Refined in each pattern" asked for, until
   *  the last PUT's answer lands: a second tick while the first is on the
   *  wire builds on this, never on the answer it has not had (task 10) */
  let heldAsked = $state.raw<string[] | null>(null);

  /** whether a group's box shows it held: what was asked, else the server's */
  function isHeld(g: RefinedGroup): boolean {
    return heldAsked ? heldAsked.includes(g.glob) : g.held;
  }

  /** The server's list becomes this panel's, never merged (WP-1016). */
  function absorb(next: SeriesSetup) {
    setup = next;
    // the server compares the list with the run's, so a series saved in the
    // project reads as changed after a reopen too (WP-2376); while a run is
    // in flight the record is still the run before it, so it is not asked
    if (next.changed_since_run != null && !next.running) changed = next.changed_since_run;
    patterns = [...next.patterns];
    carryText = next.settings.carry.join(" ");
    heldAsked = null;
  }

  /** the PUTs this panel has sent, and the one now on the wire */
  let sent = 0;
  let wire: Promise<unknown> = Promise.resolve();

  /** Send the list and the settings as one PUT: the order is the series.
   *  The body is the list as it stands now. The PUTs go one after another,
   *  and only the last one's answer becomes the panel's list: an earlier
   *  answer lacks an edit typed while it was on the wire, and absorbing it
   *  would drop that edit from every later PUT (gui/CLAUDE.md § Svelte and
   *  browser traps, a stale response is dropped). */
  function put(extra: Record<string, unknown> = {}): Promise<boolean> {
    const mine = ++sent;
    const slow = setTimeout(() => (landing = true), 300);
    const done = send(mine, extra).finally(() => {
      clearTimeout(slow);
      if (mine === sent) [landing, flying] = [false, null];
    });
    flying = done;
    return done;
  }

  /** the last PUT until its answer lands, and whether it has taken long
   *  enough to say so: a list of hundreds takes seconds to check */
  let flying: Promise<boolean> | null = null;
  let landing = $state(false);

  /** Wait for every edit to reach the server, so that a run starts from the
   *  list and settings on screen and never the ones before them. False where
   *  the last edit was refused: it was reverted, and the refusal is shown. */
  async function landed(): Promise<boolean> {
    while (flying) if (!(await flying) && !flying) return false;
    return true;
  }

  async function send(mine: number, extra: Record<string, unknown>): Promise<boolean> {
    failure = "";
    const body = { patterns: asRequest(patterns), ...extra };
    const answer = wire.then(() => api.putSeries(body));
    wire = answer.catch(() => {});
    try {
      const next = await answer as SeriesSetup;
      // a carry pattern that matches no parameter, in the run's own words
      // (WP-2303): each answer's sentences are its own request's
      for (const line of warned(next)) say("output", line);
      // an earlier answer is still what the server holds until the next one
      // lands, so a later PUT that fails reverts to it, never to the list
      // before it
      if (mine === sent) absorb(next);
      else setup = next;
      onstaged();
      // the server's comparison where it has a run to compare with
      if (next.changed_since_run != null) changed = next.changed_since_run;
      else if (ran) changed = true;
      return true;
    } catch (error) {
      fileRefused = refusalOf(error);
      failure = fileRefused.message;
      // a later PUT carries this one's list, so only the last reverts it
      if (mine !== sent) return false;
      // the list the server holds is still the series
      if (setup) patterns = [...setup.patterns];
      heldAsked = null;
      return false;
    }
  }

  /** the file of several scans whose scans are being chosen */
  let choosing = $state.raw<{ filename: string; scans: ScanFacts[];
    done: (chosen: ScanFacts[]) => void } | null>(null);

  /** Ask which scans of a file join the series; none when the person cancels. */
  function chooseScans(filename: string, scans: ScanFacts[]): Promise<ScanFacts[]> {
    return new Promise((resolve) => {
      choosing = { filename, scans, done: (chosen) => { choosing = null; resolve(chosen); } };
    });
  }

  /** Read N files, then send the list once. One at a time, so a file that
   *  does not read names itself and the files before it stay. */
  async function addFiles(event: Event) {
    const input = event.currentTarget as HTMLInputElement;
    const files = Array.from(input.files ?? []);
    input.value = "";   // the same file twice is a legitimate series member
    if (!files.length) return;
    failure = "";
    const added: SeriesPattern[] = [];
    for (const file of files) {
      reading = file.name;
      try {
        const preview = await api.uploadFile("pattern", file);
        if (preview.scan_required) {
          // the reader read nothing (WP-2006): the person names the scans
          added.push(...scanMembers(preview, await chooseScans(preview.filename, preview.scans)));
          continue;
        }
        added.push({
          upload: preview.upload, filename: preview.filename,
          label: preview.filename.replace(/\.[^.]+$/, ""), x: null,
          reader: preview.format.name, reader_options: preview.reader_options ?? {},
          n_points: preview.n_points, two_theta_range: preview.two_theta_range,
          has_sigma: preview.has_sigma,
        });
      } catch (error) {
        const { message, said } = refusalOf(error);
        // the sentence opens with the file's name, unless no reader spoke
        failure = message.startsWith(file.name) ? message : `${file.name}: ${message}`;
        fileRefused = { message: failure, said };
        break;
      }
    }
    reading = "";
    // put() clears the line, so the file the loop stopped at is said again
    const stopped = failure;
    if (added.length) {
      patterns = [...patterns, ...added];
      if (await put()) {
        say("comment", `# added ${added.length} pattern${added.length === 1 ? "" : "s"} to the series`);
        if (stopped) failure = stopped;
      }
    }
  }

  function remove(index: number) {
    patterns = patterns.filter((_, i) => i !== index);
    // a place on the run's list stays: that list did not change
    if (sel?.of === "staged" && sel.index === index) sel = null;
    else if (sel?.of === "staged") {
      sel = { of: "staged", index: sel.index > index ? sel.index - 1 : sel.index };
    }
    void put();
  }

  function setX(index: number, box: HTMLInputElement) {
    const text = box.value.trim();
    const value = text === "" ? null : Number(text);
    if (value !== null && !Number.isFinite(value)) {
      failure = `"${box.value}" is not a number.`;
      box.value = patterns[index].x == null ? "" : String(patterns[index].x);
      return;
    }
    if (value === patterns[index].x) return;
    patterns = patterns.map((p, i) => (i === index ? { ...p, x: value } : p));
    void put();
  }

  /** A column pasted into one row's cell fills that row and the ones below
   *  it (`pastedColumn`), in one PUT; one line is typing, left to the cell. */
  function pasteX(index: number, ev: ClipboardEvent) {
    const got = pastedColumn(ev.clipboardData?.getData("text/plain") ?? "", patterns.length - index);
    if (!got) return;
    ev.preventDefault();
    if ("error" in got) {
      failure = got.error;
      return;
    }
    failure = "";
    if (got.values.every((v, k) => (patterns[index + k].x ?? null) === v)) return;
    patterns = patterns.map((p, i) => (i >= index && i < index + got.values.length
      ? { ...p, x: got.values[i - index] } : p));
    void put();
  }

  function sort() {
    patterns = sortByX(patterns);
    if (sel?.of === "staged") sel = null;
    void put();
  }

  function setAxis(box: HTMLInputElement) {
    const text = box.value.trim();
    if (!text || text === settings?.x_label) {
      box.value = settings?.x_label ?? "";
      return;
    }
    void put({ x_label: text });
  }

  function setCarry(box: HTMLInputElement) {
    const globs = box.value.split(/[\s,]+/).filter(Boolean);
    if (!globs.length) {
      failure = "Name at least one parameter or glob; * carries everything.";
      box.value = carryText;
      return;
    }
    if (globs.join(" ") === carryText) return;
    void put({ carry: globs });
  }

  /** A group's tick under "Refined in each pattern" (task 10): an unticked
   *  group is held on every pattern, so the tick edits the held globs. */
  function setRefined(g: RefinedGroup, refine: boolean) {
    if (refine === !isHeld(g)) return;
    heldAsked = heldAfter(heldAsked ?? settings?.held ?? [], g.glob, refine);
    void put({ held: heldAsked });
  }

  /** the project's fit was told what its two models do not hold */
  const told = $derived(!!(setup?.starts_from?.ties || setup?.starts_from?.variables));
  /** The call the Console shows for a run, in the package's words. */
  function callText(): string {
    const x = setup?.has_x ? `x=[...], x_label=${JSON.stringify(axis)}, ` : "";
    // the globs the run declares: never one it drops (`held_unmatched`)
    const held = (heldAsked ?? settings?.held ?? [])
      .filter((g) => !setup?.held_unmatched?.includes(g));
    const declare = held.length ? `declare=rx.Declaration(held=${JSON.stringify(held)}), ` : "";
    // the fit itself and not its models, so its ties and variables come along
    // (WP-2430); `first` is what `fitFirst` names
    return `rx.refine_sequential(patterns, ${ffDone ? "first" : "p.refinement"}, ${x}`
      + `carry=${JSON.stringify(settings?.carry ?? ["*"])}, ${declare}`
      + `direction=${JSON.stringify(settings?.direction ?? "forward")}, labels=[...], ${protocolArgs()}`
      + `${settings?.refit === "stages" ? ", staged=True" : ""})`;
  }

  /** What a series takes from the project: its mode, its plan and its 2θ range. */
  function protocolArgs(): string {
    const { mode = "rietveld", plan_arg = "p.doc.plan", limits = null } = setup?.protocol ?? {};
    return `mode=${JSON.stringify(mode)}, plan=${plan_arg}`
      + (limits ? `, two_theta_limits=(${limits.join(", ")})` : "");
  }

  async function start() {
    if (!(await landed())) return;
    failure = "";
    const was = { progress, entries, answer, cancelled, ranOver, ranFromFirst };
    clearRun();
    changed = false;
    startedHere = true;
    starting = true;
    ranFromFirst = ffDone;
    onstep(2);
    try {
      if (ffDone && ffPattern) say("comment", `# starts from the first fit of ${ffPattern.label}`);
      // no script: the patterns are files staged in this window
      await onrun({ kind: "series" }, callText(), null);
      ran = true;
    } catch (error) {
      ({ progress, entries, answer, cancelled, ranOver, ranFromFirst } = was);
      startedHere = starting = false;
      failure = (error as Error).message;
    }
  }

  /** Fit the walk's first pattern alone; the Pattern graph shows it. */
  async function fitFirst() {
    if (!(await landed()) || !ffPattern) return;
    failure = "";
    choose("staged", ffAt);
    try {
      const made = "rx.Refinement(p.refinement.structure, p.refinement.instrument)";
      await onrun({ kind: "series_first" },
        `first = ${made}; `
        + (told ? `rx.sequential._constraints_of(p.refinement)(${ffAt}, first); ` : "")
        + `first.fit(patterns[${ffAt}], ${protocolArgs()})`, null);
    } catch (error) {
      failure = (error as Error).message;
    }
  }

  /** A coordinate as the tables print it. */
  const xText = (x: number | null | undefined) => (x == null ? "" : String(x));
  /** the room after each coordinate that lines its decimal point up */
  const xPads = $derived(pointPads(rows.map((p, i) => xText(xOf(i) ?? p.x))));
  /** each pattern's largest walk gap, its size as printed, and the room that
   *  lines the sizes' decimal points up */
  const gapRows = $derived(rows.map((_, i) => gapAt(answer?.gaps ?? null, i)));
  const gapTexts = $derived(gapRows.map((g) => (g ? esdText(g.gap_esd!) : "")));
  const gapPads = $derived(pointPads(gapTexts));

  const nFits = $derived((progress.n ?? rows.length) * runWalks);
  const nDone = $derived(fitsDone(progress));
  const firstPass = $derived(progress.passes[0] ?? (runDirection === "backward" ? "backward" : "forward"));
  const secondPass = $derived(runWalks > 1 ? (firstPass === "forward" ? "backward" : "forward") : null);
  const nConverged = $derived(entries ? entries.filter((e) => e.status === "converged").length : 0);
  const status = $derived.by(() => {
    if (running) return fittingText(progress, runWalks, firstPass, (i) => rows[i]?.x, axis);
    if (starting) return "Starting…";
    if (awaiting) return "Reading the results…";
    const short = cutShort(watch, nDone, nFits);
    if (short) return short;
    const failed = failedText(answer?.failures);
    if (cancelled) return `Stopped after ${nDone} of ${nFits} fits${failed}`;
    if (entries) return `Finished, ${nConverged} of ${rows.length} converged${failed}`;
    return "";
  });
  // -- the selected pattern (seriespattern.ts) ---------------------------

  /** the run's list is the one in flight, or the last run's */
  const hasRun = $derived(running || awaiting || ranOver !== null);
  /** the staged list holds the files the run fitted, in its places */
  const same = $derived(!ranOver || sameMembers(ranOver.patterns, patterns));
  const drawn = $derived(drawnPlace(sel, hasRun, same, rows.length, patterns.length));
  /** what the graph draws, which lags the table's mark while following */
  const graphed = $derived(followed(drawn, running && follow, progress.landed,
    ranFromFirst ? ffAt : null));
  const markStaged = $derived(markedIn(drawn, "staged", same));
  const markRun = $derived(markedIn(drawn, "run", same));
  const stagedRows = $derived(rowsOf(markStaged));
  const runRows = $derived(rowsOf(markRun));

  /** the step's scrolling body */
  let body = $state<HTMLElement>();

  // The selected row stays in sight when a step opens and when ‹ ›, ↑ ↓ or the
  // run moves the selection down a long list. A run moves the list only while the row it
  // leaves is in sight, so it never takes the list from someone reading
  // further down.
  let shown: { step: number; of: ListName; index: number } | null = null;
  $effect(() => {
    const at = drawn, held = follow && running, on = step;
    untrack(() => {
      const rowsNow = body?.querySelectorAll<HTMLElement>("table.places tbody tr");
      const was = shown;
      shown = at && { step: on, of: at.of, index: at.index };
      const row = at && rowsNow?.[at.index], here = was?.step === on;
      if (!row || (here && was!.of === at.of && was!.index === at.index)) return;
      const left = here && rowsNow![was!.index];
      if (held && left && !inSight(left)) return;
      // only the list moves: the step under it stays where the person left it
      const box = boxOf(row), r = row.getBoundingClientRect(), b = box.getBoundingClientRect();
      // clear of the sticky heading, and of the phase key under the Run table
      const top = b.top + 30, bottom = b.bottom - (box === body ? 44 : 2);
      if (r.top < top) box.scrollTop -= top - r.top;
      else if (r.bottom > bottom) box.scrollTop += r.bottom - bottom;
    });
  });

  /** What scrolls a pattern's row: its own box, or the step (Run). */
  const boxOf = (row: HTMLElement) => row.closest<HTMLElement>(".list") ?? body!;

  function inSight(row: HTMLElement): boolean {
    const r = row.getBoundingClientRect(), b = boxOf(row).getBoundingClientRect();
    return r.bottom > b.top && r.top < b.bottom;
  }

  /** Marks a list longer than its box, which then closes with a rule. */
  function boxed(list: HTMLElement) {
    const look = () => list.classList.toggle("long", list.scrollHeight > list.clientHeight);
    const observer = new ResizeObserver(look);
    observer.observe(list);
    observer.observe(list.firstElementChild!);
    return { destroy: () => observer.disconnect() };
  }

  /** Select a row: alone, or with the click's ⌘ or Shift among others. */
  function choose(of: ListName, index: number, ev?: MouseEvent) {
    sel = picked(of === "run" ? markRun : markStaged, of, index,
                 { add: ev?.metaKey || ev?.ctrlKey, range: ev?.shiftKey });
    follow = false;
  }

  /** A Shift-click picks rows, so it must not also select the page's text. */
  function noText(ev: MouseEvent) {
    if (ev.shiftKey && !(ev.target as HTMLElement).closest("input")) ev.preventDefault();
  }

  /** ‹ › and ↑ ↓: the next pattern or the one before, in the list drawn. The
   *  Pattern graph steps from the pattern it draws; Trends and the Map step
   *  from the one they mark (`marked`), which is ahead of it while following. */
  export function move(delta: number, marked = false) {
    const from = marked ? drawn : graphed;
    if (!from) return;
    const n = from.of === "run" ? rows.length : patterns.length;
    choose(from.of, stepped(from.index, delta, n));
  }

  // during a run the selection is the pattern being fitted (call 9)
  $effect(() => {
    const c = progress.current ?? progress.last;
    if (!running || !follow || !c) return;
    untrack(() => {
      if (sel?.of !== "run" || sel.index !== c.index) sel = { of: "run", index: c.index };
    });
  });

  /** the pattern the Results step reads, the first until a row is clicked */
  const at = $derived(drawn?.of === "run" ? drawn.index : entries?.[0]?.index ?? null);
  const atEntry = $derived(entries?.find((e) => e.index === at) ?? null);
  const gap = $derived(answer ? largestGap(answer.gaps) : null);
  const bigSteps = $derived(answer ? sizedSteps(answer.steps) : []);
  /** a pattern's coordinate: the record's, else the list's as it ran */
  const xOf = (index: number) => entries?.find((e) => e.index === index)?.x ?? rows[index]?.x ?? null;
  /** a coordinate where a line needs one, the pattern's number without */
  const xAt = (index: number) => {
    const x = xOf(index);
    return x === null ? `#${index + 1}` : coordText(x, axis);
  };
  const atX = $derived(at === null ? null : xOf(at));
  /** why the pattern failed, in either walk */
  const atFailed = $derived(answer ? failureLines(answer, at) : []);
  const atName = $derived(atEntry ? `${atEntry.label}${atX == null ? "" : `, ${coordText(atX, axis)}`}` : "");
  const view = $derived.by((): SeriesView | null => {
    if (!graphed) return null;
    const { of, index } = graphed;
    const list = of === "run" ? rows : patterns;
    const p = list[index];
    if (!p) return null;
    const fit = of === "run" ? progress.fits[firstPass]?.[index] ?? null : null;
    // a staged pattern carries the First fit while that fit is of its file
    const own = of === "staged" && index === ffAt && ffFit && ffFit.stale !== "pattern"
      ? ffFit : null;
    const busyHere = of === "run" ? running && progress.current?.index === index
      : fitting && index === ffAt;
    return {
      // the key moves when the fit lands or the record replaces it, so the
      // graph asks again then and never on a redraw
      source: { key: `${of}:${index}:${p.upload}:${fit ? `${fit.rwp}:${fit.rung}` : "-"}`
                  + (own ? `:first:${own.rwp}:${own.iterations}` : ""),
                // a staged pattern is asked for once the server holds the
                // list: an added file is on the list before its PUT lands,
                // and asked for sooner the server has no such pattern
                load: () => wire.then(() => loadMember(() => api.seriesPattern(index, of), !!fit)) },
      name: p.label,
      sub: subText(of === "run" ? xOf(index) : p.x, index, list.length, fit?.rwp ?? own?.rwp,
                   busyHere, axis, of === "run" && !!failureAt(answer?.failures, index), awaiting),
      canPrev: index > 0,
      canNext: index < list.length - 1,
      together: graphed.also ? rowsOf(graphed).map((k): Member => ({
        key: `${of}:${k}:${list[k].upload}`, name: list[k].label,
        load: () => wire.then(() => api.seriesPattern(k, of)) })) : [],
    };
  });
  $effect(() => {
    const v = view;
    untrack(() => onview(v));
  });
  $effect(() => () => onview(null));
  $effect(() => {
    const m = markStaged?.index ?? null;
    untrack(() => onmark(m));
  });

  // -- Trends (task 6): the plotted values and the selection it marks -------

  /** Plot the paths on Trends, or take them off. */
  export function plot(paths: string[], on: boolean) {
    plotTouched = true;
    plotted = on ? [...plotted, ...paths.filter((p) => !plotted.includes(p))]
      : plotted.filter((p) => !paths.includes(p));
  }

  /** Select a pattern: a point click on Trends picks from the run's list,
   *  a row click on the Map from the staged one. */
  export function select(index: number, of: ListName = "run") {
    choose(of, index);
  }

  /** A summary row's Plot: the value on Trends, the pattern it names
   *  selected, and the graph switched to Trends (the prototype's). */
  function show(path: string, index: number) {
    plot([path], true);
    choose("run", index);
    ongraph("trends");
  }

  /** A tick in the Plot list plots on Trends and shows it (the prototype's). */
  function tick(path: string, on: boolean) {
    plot([path], on);
    ongraph("trends");
  }

  const trends = $derived.by((): TrendsView | null => {
    if (!answer) return null;
    const selected = drawn?.of === "run" ? drawn.index : null;
    const e = answer.entries.find((x) => x.index === selected);
    return {
      answer, plotted, selected,
      name: selected === null ? "" : e?.label ?? rows[selected]?.label ?? "",
      x: selected === null ? null : xOf(selected),
      canPrev: selected !== null && selected > 0,
      canNext: selected !== null && selected < rows.length - 1,
      axis,
    };
  });
  $effect(() => {
    const t = trends;
    untrack(() => ontrends(t));
  });
  $effect(() => () => ontrends(null));

  /** a finished run is whole, even read by a page that did not follow it */
  const fraction = $derived(!running && entries && !cancelled && !cutShort(watch, 0, 0) ? 1
    : nFits ? Math.min(1, nDone / nFits) : 0);
</script>

<!-- a value by its whole name, which a long phase name shortens (hover says it) -->
{#snippet named(path: string, a: SeriesAnswer)}
  {@const n = nameParts(path, a)}
  <span class="named" title={pathName(path, a)}>{#if n.owner}<span class="owner">{n.owner}</span>{" "}{/if}<span>{n.rest}</span></span>
{/snippet}

<!-- where the values come from, and what comes along beside them (WP-2430) -->
<!-- Run and Results with no record to show. Before the server has said whether
     one exists, no sentence is true, so none is drawn. -->
{#snippet notRun()}
  {#if setup}<p class="muted empty">{running ? "Running. The results appear when the run ends."
    : awaiting ? "Reading the results…" : "Not run yet."}</p>{/if}
{/snippet}

{#snippet startsFrom(first: FirstFit | null)}
  {#if setup?.starts_from}
    {@const keeps = keepsText(setup.starts_from)}
    {startText(setup.starts_from, first)}
    {#if keeps}<span class="muted keeps">{keeps}</span>{/if}
  {/if}
{/snippet}

<div class="steppane">
  {#if !steps[step]?.built}
    <div class="body" bind:this={body}><p class="box">{steps[step]?.body}</p></div>
  {:else if step === 0}
    <div class="body" bind:this={body}>
      <h3>Patterns{#if heading}<span class="nt">{heading}</span>{/if}</h3>
      {#if watch}
        {#if setup?.source}<p class="muted">{setup.source}</p>{/if}
      {:else}
      <div class="field">
        <input type="file" multiple hidden bind:this={fileInput} onchange={addFiles}
          title="Add pattern files to the series" />
        <button class="ghost" disabled={!editable} onclick={() => fileInput?.click()}
          title="Add pattern files to the series">Add files…</button>
        {#if patterns.length}
          <button class="ghost" disabled={!editable || sorted} onclick={sort}
            title={sorted ? `Already in order of ${axis}` : `Put the patterns in order of ${axis}`}
            >Sort by {axisWord(axis)}</button>
        {/if}
      </div>
      {/if}
      <!-- why the saved series did not come back, above the list it would
           have filled (WP-2376; Yue 2026-12-17, question 5: option B) -->
      {#if setup?.saved_note}<p class="warn saved">{setup.saved_note}</p>{/if}
      {#if patterns.length}
        <div class="list" use:boxed>
        <table class="rows places">
          <thead>
            <tr><th class="r">#</th><th>File</th><th class="r">{axis}</th>
              <th class="r">Points</th><th class="r">2θ</th><th>σ</th><th class="x"></th></tr>
          </thead>
          <tbody>
            {#each patterns as p, i (p.upload + ":" + i)}
              <tr class:sel={stagedRows.includes(i)} onmousedown={noText} onclick={(ev) => {
                if (!(ev.target as HTMLElement).closest("input, button")) choose("staged", i, ev); }}>
                <td class="r num muted">{i + 1}</td>
                <td class="fname" title={fileText(p)}>{fileText(p)}</td>
                <td class="r" class:num={!!watch}>{#if watch}{xText(p.x)}{:else}<input class="num coord" inputmode="decimal" value={xText(p.x)}
                  aria-label="{axis} of {p.label}" disabled={!editable}
                  onchange={(ev) => setX(i, ev.currentTarget)} use:escapeDrops
                  onpaste={(ev) => pasteX(i, ev)}
                  title="Type this pattern's value. Paste a column to fill the rows below." />{/if}</td>
                <td class="r num">{p.n_points.toLocaleString("en")}</td>
                <td class="r num">{rangeText(p.two_theta_range)}</td>
                <td>{sigmaText(p)}</td>
                <td class="x">{#if !watch}<button class="ib" aria-label="Remove {p.label}" title="Remove from the series"
                  disabled={!editable} onclick={() => remove(i)}>
                  <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4.5 4.5l7 7M11.5 4.5l-7 7" /></svg>
                </button>{/if}</td>
              </tr>
            {/each}
          </tbody>
        </table>
        </div>
        {#if setup?.sigma_mixed}
          <p class="warn">Some files carry esds and some do not, so the series is fitted under two weightings.</p>
        {/if}
        <!-- what reading the files changed, before the run (Yue, 2026-12-23) -->
        <ReadNotes lines={filesNotes(patterns, corpus)} />
        {#if patterns.some((p) => p.diagnostics?.length)}
          <details class="notes">
            <summary title="Show or hide what the reader changed">How the files were read</summary>
            {#each patterns as p, i (p.upload + ":" + i)}
              {#each p.diagnostics ?? [] as d, k (k)}
                <p class="dg"><b>{d.code}</b> {#if !d.message.includes(p.filename)}{p.filename}: {/if}{d.message}</p>
              {/each}
            {/each}
          </details>
        {/if}
        {#each agreementLines(setup?.agreement) as line (line)}
          <p class="warn agree">{line}</p>
        {/each}
        {#if withheldLine(setup?.header_withheld)}
          <p class="muted withheld">{withheldLine(setup?.header_withheld)}</p>
        {/if}
      {:else if setup}
        <p class="muted empty">No patterns yet.</p>
      {/if}
      <h3>Walk</h3>
      {#if setup?.starts_from}
        <div class="field starts">
          <span class="label">Starts from</span>
          <span>{@render startsFrom(ff)}</span>
        </div>
      {/if}
      <div class="field">
        <span class="label">Axis</span>
        <input class="axis" value={axis} disabled={!editable} aria-label="What the series coordinate is called"
          onchange={(ev) => setAxis(ev.currentTarget)} use:escapeDrops title="Name the coordinate, for example Temperature" />
      </div>
      <div class="field">
        <span class="label">Order</span>
        <span class="segmented" role="group" aria-label="Order">
          {#each ORDER.filter((o) => !setup || setup.choices.direction.includes(o.id)) as o (o.id)}
            <button class:on={settings?.direction === o.id} aria-pressed={settings?.direction === o.id}
              title={o.title} disabled={!editable}
              onclick={() => settings?.direction !== o.id && put({ direction: o.id })}>{o.words}</button>
          {/each}
        </span>
      </div>
      {#if setup?.refined?.length}
        <!-- what each later pattern refines, by group (task 10; round 12,
             calls 27 to 29): an unticked group is held on every pattern -->
        <!-- no title: `help.test.ts` holds authored titles to a shrinking
             budget, and the boxes' names say what a tick does -->
        <h3>Refined in each pattern</h3>
        <table class="free">
          <tbody>
            {#each setup.refined as g (g.glob)}
              <!-- a group that only follows a tie has nothing to tick -->
              {@const own = g.members.length > 0}
              <tr class:off={!editable} class:tied={!own} onclick={(ev) => {
                if (own && editable && !(ev.target as HTMLElement).closest("input")) setRefined(g, isHeld(g)); }}>
                <td class="ck">{#if own}<input type="checkbox" checked={!isHeld(g)} disabled={!editable}
                  aria-label="Refine {g.label} in each pattern"
                  onchange={(ev) => setRefined(g, ev.currentTarget.checked)}
                  title={isHeld(g) ? `Refine ${g.label} in each pattern` : `Hold ${g.label} in every pattern`} />{/if}</td>
                <td>{g.label}</td>
                <td class="muted">{groupNote(g)}</td>
              </tr>
            {/each}
          </tbody>
        </table>
      {/if}
      <details class="more" bind:open={moreOpen}>
        <summary title="Show or hide the rest of the settings">More settings</summary>
        <div class="field">
          <span class="label">Carried over</span>
          <input class="carry" value={carryText} disabled={!editable}
            aria-label="Parameters carried from one pattern to the next"
            onchange={(ev) => setCarry(ev.currentTarget)} use:escapeDrops
            title="List the parameters each pattern takes from the one before" />
        </div>
        <!-- the project's protocol, quoted and never offered here
             (gui/CLAUDE.md § Series): every member is fitted under it -->
        <div class="field">
          <span class="label">2θ range</span>
          <span class:num={!!setup?.protocol.limits}>{rangeText(setup?.protocol.limits ?? null)}</span>
        </div>
        <div class="field">
          <span class="label">Excluded</span>
          <span class:num={!!setup?.protocol.excluded_regions?.length}>{excludedText(setup?.protocol.excluded_regions)}</span>
        </div>
        <!-- where the two are edited: the Pattern graph's View menu under
             Refinement (WP-2243 Q8) -->
        {#if !watch}
        <div class="field">
          <span class="label"></span>
          <button class="link" disabled={busy} onclick={onrefine}
            title="The 2θ range and excluded regions are the project's: set them from the Pattern graph's View menu in the Refinement workflow"
            >Edit in Refinement</button>
        </div>
        {/if}
      </details>
      {#if fileRefused && fileRefused.message === failure}<FileRefusal refusal={fileRefused} />
      {:else if failure}<p class="bad">{failure}</p>{/if}
    </div>
    {#if !watch}
    <div class="foot">
      <!-- First fit is the view's one primary once its step is built; until
           then Run series is, as in the Run step's foot -->
      <button class:ghost={!firstFitBuilt} disabled={few} onclick={() => onstep(1)}
        title="Go to the First fit step">First fit</button>
      <button class:ghost={firstFitBuilt} disabled={!editable || few} onclick={start}
        title={ffDone ? "The series starts from the first fit"
          : "Run without a first fit: the first pattern starts from the project's values"}>Run series</button>
      <span class="muted">{#if reading}Reading {reading}…{:else if landing}Checking {patterns.length} patterns…{:else if few}Needs two patterns{:else if changed}Changed since the last run{:else}{patterns.length} patterns, {walks === 2 ? "two walks" : "one walk"}{/if}</span>
    </div>
    {/if}
  {:else if step === 1}
    <div class="body" bind:this={body}>
      {#if !ffPattern || few}
        <p class="muted empty">Needs two patterns.</p>
      {:else}
        <h3>First fit<span class="nt">{ffPattern.label}{#if ffPattern.x != null}{" "}at {coordText(ffPattern.x, axis)}{/if}</span></h3>
        <dl class="kv">
          {#if setup?.starts_from}
            <dt>Starts from</dt><dd>{@render startsFrom(null)}</dd>
          {/if}
          <dt>Model</dt><dd>{modelText(ff?.phases ?? [], setup?.protocol.mode ?? "rietveld", ff?.intensities)}</dd>
          <dt>Plan</dt><dd>{planText(ff?.plan ?? null, setup?.protocol.n_stages ?? 0)}</dd>
          <dt>2θ</dt><dd>{rangeText(ff?.limits ?? null)}</dd>
        </dl>
        {#if fitting}
          <p class="status">{fittingLine(ffPattern.label, run?.run?.stage_index ?? null, run?.run?.n_stages ?? null)}</p>
          <div class="gauge" role="progressbar" aria-label="First fit progress" aria-valuemin="0"
            aria-valuemax="100" aria-valuenow={Math.round((run ? stageProgress(run) ?? 0 : 0) * 100)}>
            <i style:width="{((run ? stageProgress(run) ?? 0 : 0) * 100).toFixed(1)}%"></i></div>
        {:else if ffFit && ffDone}
          <h3>Result</h3>
          <dl class="kv">
            <dt>Rwp</dt><dd><span class="num">{rwpText(ffFit.rwp)}</span> %</dd>
            <dt>GoF</dt><dd class="num">{ffFit.gof == null ? "" : ffFit.gof.toFixed(2)}</dd>
            <dt>Iterations</dt><dd class="num">{ffFit.iterations}</dd>
            <dt>Warnings</dt><dd>{warningsText(ffFit.warnings)}</dd>
          </dl>
        {:else if ffFit?.stale === "pattern"}
          <p class="status">The fit is of {ffFit.label}; the walk now starts at {ffPattern.label}.</p>
        {:else if ffFit?.stale === "model"}
          <p class="status">The model has changed since the fit of {ffFit.label}.</p>
        {:else if ffFit?.stale === "settings"}
          <p class="status">The project's settings have changed since the fit of {ffFit.label}.</p>
        {:else if ffFit?.stale === "rejected"}
          <p class="status">The fit of {ffFit.label} {ffFit.status === "diverged" ? "diverged"
            : "carries an error or fits no better than the background alone"}; the series would start from the project's values.</p>
        {/if}
      {/if}
      {#if failure}<p class="bad">{failure}</p>{/if}
    </div>
    <div class="foot">
      {#if ffDone}
        <button disabled={!editable || few} onclick={start}
          title="The series starts from this fit">Run series</button>
        <button class="ghost" disabled={!editable || few} onclick={fitFirst}
          title="Refine the first pattern again with the plan">Fit again</button>
      {:else}
        <button disabled={!editable || few || !ffPattern} onclick={fitFirst}
          title="Refine {ffPattern?.label ?? 'the first pattern'} alone with the plan. The series then starts from this result."
          >Fit {ffPattern?.label ?? "the first pattern"}</button>
      {/if}
      <button class="ghost" disabled={busy || few || !ff?.own} onclick={onrefine}
        title={ff?.own ? `Refine ${ffPattern?.label ?? "it"} in the Refinement workflow, then come back`
          : `${ffPattern?.label ?? "The first pattern"} is not this project's pattern`}
        >Open in Refinement</button>
    </div>
  {:else if step === 2}
    {#if !ran && !entries}
      <div class="body" bind:this={body}>{@render notRun()}
        {#if failure}<p class="bad">{failure}</p>{/if}</div>
      {#if !watch}<div class="foot">
        <button disabled={!editable || few || awaiting} onclick={start} title="Fit every pattern in order">Run series</button>
      </div>{/if}
    {:else}
      <div class="body" bind:this={body}>
        <p class="status">{status}{#if running && !follow}<button class="link follow"
            title="Move the selection with the pattern being fitted"
            onclick={() => (follow = true)}>Follow the run</button>{/if}</p>
        <div class="gauge" role="progressbar" aria-label="Series progress" aria-valuemin="0"
          aria-valuemax="100" aria-valuenow={Math.round(fraction * 100)}>
          <i style:width="{(fraction * 100).toFixed(1)}%"></i></div>
        <!-- the two walks' Rwp in columns side by side (ruled 2026-12-01: "the
             two rwps should be close to each other"), and the walk gap away
             from them with the value it is of, since it is no difference of
             the two (2026-12-16) -->
        <table class="rows packed places">
          <thead>
            <tr><th class="r">#</th><th>Pattern</th><th class="r">{axis}</th>
              <th class="r">Rwp (%)</th>
              {#if secondPass}<th class="r">2nd Rwp (%)</th>{/if}
              <th>Started from</th>
              {#if secondPass}<th colspan="2">Largest walk gap (esd)</th>{/if}</tr>
          </thead>
          <tbody>
            {#each rows as p, i (p.upload + ":" + i)}
              {@const fit = progress.fits[firstPass]?.[i]}
              {@const cur = running && progress.current?.index === i ? progress.current.pass : null}
              <tr class:sel={runRows.includes(i)} onmousedown={noText} onclick={(ev) => choose("run", i, ev)}>
                <td class="r num muted">{i + 1}</td>
                <td class="fname">{p.label}</td>
                <td class="r num" style:padding-right="calc(var(--cell) + {xPads[i]}ch)">{xText(p.x)}</td>
                <td class="r num">{fit ? rwpText(fit.rwp) : cur === firstPass ? "…" : ""}</td>
                {#if secondPass}
                  {@const back = progress.fits[secondPass]?.[i]}
                  <!-- as its fit lands or from the record -->
                  <td class="r" class:num={!!back}>{back ? rwpText(back.rwp) || "✓" : cur === secondPass ? "…"
                    : failureAt(answer?.backFailures, i) ? "failed" : ""}</td>
                {/if}
                <td>{fit ? startedFromAt(fit.rung, ranFromFirst) : failureAt(answer?.failures, i) ? "failed" : ""}</td>
                {#if secondPass}
                  <!-- once the record is read -->
                  <td class="r num" style:padding-right="calc(var(--cell) + {gapPads[i]}ch)">{gapTexts[i]}</td>
                  <td title={gapRows[i] && answer ? pathName(gapRows[i]!.path, answer) : undefined}>{gapRows[i] && answer ? valueTag(gapRows[i]!.path, answer) : ""}</td>
                {/if}
              </tr>
            {/each}
          </tbody>
        </table>
        {#if secondPass && answer && (answer.phaseNames?.length ?? 0) > 1}
          <ul class="phasekey">
            {#each answer.phaseNames! as name, k (k)}<li title={name}>phase {k + 1} <span>{name}</span></li>{/each}
          </ul>
        {/if}
        {#if failure}<p class="bad">{failure}</p>{/if}
      </div>
      <div class="foot">
        {#if running || starting || awaiting}
          <button class="ghost" disabled={starting || awaiting || run?.state === "cancelling"} onclick={onstop}
            title="Patterns already fitted keep their results">Stop</button>
        {:else}
          <button onclick={() => onstep(3)} title="Go to the Results step">See results</button>
          {#if !watch}<button class="ghost" disabled={!editable || few} onclick={start}
            title="Replaces these results">Run again</button>{/if}
        {/if}
      </div>
    {/if}
  {:else if step === 3}
    {#if !answer}
      <div class="body" bind:this={body}>{@render notRun()}
        {#if failure}<p class="bad">{failure}</p>{/if}</div>
      {#if !watch}<div class="foot">
        <button disabled={!editable || few || awaiting} onclick={start} title="Fit every pattern in order">Run series</button>
      </div>{/if}
    {:else}
      {@const a = answer}
      <div class="body" bind:this={body}>
        <dl class="kv summary">
          <dt>Converged</dt>
          <dd><span class="num">{nConverged}</span> of <span class="num">{a.entries.length}</span>{#if a.entries.length < rows.length}{" "}fitted{/if}{failedText(a.failures)}</dd>
          {#if gap}
            <dt>Largest walk gap</dt>
            <dd>{@render named(gap.path, a)} at {xAt(gap.index)}, <span class="num">{esdText(gap.gap_esd!)}</span> esd
              <button class="link" title="Plot this value on Trends"
                onclick={() => show(gap.path, gap.index)}>Plot</button></dd>
          {/if}
          {#if bigSteps[0]}
            {@const s = bigSteps[0]}
            <dt>Largest step</dt>
            <dd>{@render named(s.path, a)} from {xAt(s.indices[0])} to {xAt(s.indices[1])}, <span class="num">{esdText(s.size_esd!)}</span> esd
              <button class="link" title="Plot this value on Trends"
                onclick={() => show(s.path, s.indices[1])}>Plot</button></dd>
          {/if}
        </dl>
        {#if changed}<p class="warn">Changed since this run</p>{/if}
        <h3>Patterns</h3>
        <div class="list" use:boxed>
        <table class="rows places">
          <thead>
            <tr><th class="r">#</th><th class="r">{axis}</th><th class="r">Rwp (%)</th>
              <th class="r">GoF</th><th>Started from</th><th class="r">Warnings</th></tr>
          </thead>
          <tbody>
            {#each rows as p, i (p.upload + ":" + i)}
              {@const e = a.entries.find((x) => x.index === i)}
              {@const nw = warningsOf(e).length}
              <tr class:sel={runRows.length ? runRows.includes(i) : at === i} onmousedown={noText} onclick={(ev) => choose("run", i, ev)}>
                <td class="r num muted">{i + 1}</td>
                <td class="r num" style:padding-right="calc(var(--cell) + {xPads[i]}ch)">{xText(e?.x ?? p.x)}</td>
                <td class="r num">{e?.statistics ? rwpText(e.statistics.rwp) : "—"}</td>
                <td class="r num">{e?.statistics ? e.statistics.gof.toFixed(2) : ""}</td>
                <td>{e ? startedFromAt(e.rung, ranFromFirst) : failureAt(a.failures, i) ? "failed" : "not fitted"}</td>
                <td class="r num">{nw || ""}</td>
              </tr>
            {/each}
          </tbody>
        </table>
        </div>
        <h3>Plot{#if atName}<span class="nt">values at {atName}</span>{/if}</h3>
        <table class="rows values">
          <tbody>
            {#each valueGroups(a, at) as g (g.key)}
              <tr class="gh"><td colspan="3" title={g.title}>{g.title}</td></tr>
              {#each g.rows as v (v.path)}
                {@const on = plotted.includes(v.path)}
                <!-- a tick plots the value on Trends; the row is the target too -->
                <tr onclick={(ev) => { if (!(ev.target as HTMLElement).closest("input")) tick(v.path, !on); }}>
                  <td class="ck"><input type="checkbox" checked={on} aria-label="Plot {g.key === '#fit' ? v.name : pathName(v.path, a)}"
                    onchange={(ev) => tick(v.path, ev.currentTarget.checked)}
                    title={on ? "Take this off the Trends graph" : "Plot this on the Trends graph"} /></td>
                  <td class="vname" title={v.name}>{v.name}{#if v.count < v.n}<span class="nt num">{v.count}/{v.n}</span>{/if}</td>
                  <td class="r num">{v.value}</td>
                </tr>
              {/each}
            {/each}
          </tbody>
        </table>
        {#if at !== null && (atEntry || atFailed.length)}
          <h3>{atEntry?.label ?? rows[at]?.label}{#if atX != null}<span class="nt">{atX}</span>{/if}</h3>
          <!-- why a pattern failed, where its warnings would be -->
          {#each atFailed as why, k (k)}
            <p class="dg"><b>SERIES_PATTERN_FAILED</b> {why}</p>
          {/each}
          {#each warningsOf(atEntry) as d, k (k)}
            <p class="dg"><b>{d.code}</b> {d.message}</p>
          {:else}
            {#if !atFailed.length}<p class="muted">No warnings.</p>{/if}
          {/each}
        {/if}
        {#if seriesWarnings(a.codes).length}
          <details class="notes">
            <summary title="Show or hide the warnings">Warnings across the series</summary>
            {#each seriesWarnings(a.codes).slice(0, 8) as c, k (k)}
              <p class="dg"><b>{c.code}</b>{#if c.path}{" "}<span class="muted">{c.path}</span>{/if}: {countText(c)}</p>
            {/each}
          </details>
        {/if}
        {#if bigSteps.length}
          <details class="notes">
            <summary title="Show or hide where the values jump most">Largest steps between neighbours</summary>
            <table class="rows">
              <tbody>
                {#each bigSteps.slice(0, 10) as s, k (k)}
                  <tr onclick={() => show(s.path, s.indices[1])}>
                    <td>{@render named(s.path, a)}</td>
                    <td class="muted">{xAt(s.indices[0])} → {xAt(s.indices[1])}</td>
                    <td class="r num">{esdText(s.size_esd!)} esd</td>
                  </tr>
                {/each}
              </tbody>
            </table>
          </details>
        {/if}
        {#if failure}<p class="bad">{failure}</p>{/if}
      </div>
      {#if !watch}<div class="foot">
        <!-- the server writes no export while any run is in flight -->
        <button class="ghost" disabled={busy} onclick={onsavetable} title="Save the results as a table">Save table…</button>
      </div>{/if}
    {/if}
  {/if}
</div>

{#if choosing}
  <Scans filename={choosing.filename} scans={choosing.scans} onadd={choosing.done}
    onclose={() => choosing?.done([])} />
{/if}

<style>
  .steppane {
    container-type: size;
    flex: 1 1 auto;
    min-height: 0;
    display: flex;
    flex-direction: column;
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

  .box {
    margin: 10px 4px;
    padding: 12px 14px;
    border: 1px dashed var(--line-strong);
    border-radius: 6px;
    color: var(--muted);
  }

  h3 {
    margin: 14px 0 6px;
  }

  h3 .nt {
    margin-left: 8px;
    font-weight: 400;
    color: var(--muted);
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

  /* its second line sits under the first, clear of the label */
  .field.starts {
    flex-wrap: nowrap;
    align-items: baseline;
  }

  .keeps {
    display: block;
  }

  /* as wide as the carried-over globs' box, so "Temperature (K)" shows whole */
  input.axis {
    width: 20ch;
  }

  input.carry {
    width: 20ch;
  }

  table.free {
    border-collapse: collapse;
  }

  .free td {
    height: 26px;
    padding: 0 6px;
    white-space: nowrap;
  }

  .free td.ck {
    width: 30px;
    padding: 0 0 0 2px;
  }

  .free tr {
    cursor: pointer;
  }

  .free tr.off,
  .free tr.tied {
    cursor: default;
  }

  table.rows {
    --cell: 6px;
    width: 100%;
    margin-top: 4px;
    border-collapse: collapse;
  }

  .rows th {
    position: sticky;
    top: -6px;
    z-index: 1;
    height: 28px;
    padding: 0 var(--cell);
    background: var(--bg);
    border-bottom: 1px solid var(--line);
    text-align: left;
    font-weight: 400;
    color: var(--muted);
    white-space: nowrap;
  }

  .rows td {
    height: 30px;
    padding: 1px var(--cell);
    white-space: nowrap;
    vertical-align: middle;
  }

  .rows .r {
    text-align: right;
  }

  /* a list of patterns with more of the step under it scrolls in its own box,
     so what follows stays in sight however many there are (the maintainer,
     2026-12-16). Its share of the pane is fixed, so nothing opened under it
     moves it */
  .list {
    max-height: max(188px, 42cqh);
    margin-top: 4px;
    overflow: auto;
  }

  .list:global(.long) {
    border-bottom: 1px solid var(--line);
  }

  .list table.rows {
    margin-top: 0;
  }

  .list .rows th {
    top: 0;
  }

  .rows td.fname {
    max-width: 24ch;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .rows .x {
    width: 34px;
    padding: 0;
    text-align: center;
  }

  .rows input.coord {
    width: 9ch;
    height: 26px;
    text-align: right;
  }

  .rows tbody tr {
    cursor: pointer;
  }

  @media (hover: hover) {
    .rows tbody tr:hover td {
      background: var(--hover);
    }
  }

  .rows tr.sel td {
    background: color-mix(in srgb, var(--accent) 14%, transparent);
  }

  .num {
    font-family: var(--mono-family);
  }

  .muted {
    color: var(--muted);
  }

  .empty {
    margin: 14px 0;
  }

  .warn,
  .withheld {
    margin: 8px 0;
  }

  .warn {
    color: var(--warn);
  }

  .bad {
    margin: 8px 0;
    color: var(--bad);
  }

  .more summary {
    margin: 12px 0 4px;
    cursor: pointer;
  }

  .status {
    margin: 10px 0 6px;
  }

  /* the label-value rows, as the Candidates step's checks draw them */
  .kv {
    display: grid;
    grid-template-columns: max-content auto;
    gap: 4px 16px;
    margin: 10px 0 0;
  }

  .kv dt {
    color: var(--muted);
  }

  .kv dd {
    margin: 0;
  }

  /* a phase names its fraction's row and its values' heading: cut, so the
     values stay in sight */
  .rows td.vname {
    width: 100%;
    max-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .rows tr.gh td {
    max-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    padding-top: 10px;
    color: var(--muted);
  }

  .rows .ck {
    width: 26px;
    padding: 0 0 0 2px;
  }
  .rows .ck input {
    margin: 0;
    vertical-align: middle;
  }
  .kv dd .link,
  .status .follow {
    margin-left: 8px;
  }

  /* each column as wide as its words and numbers, the last taking what is
     left, so columns to compare stand together at any pane width */
  .packed {
    --cell: 10px;
  }

  .packed :is(th, td):not(:last-child) {
    width: 1px;
  }

  /* which phase each number in the table is: under a short table, and held at
     the pane's foot while a long one scrolls past it */
  .phasekey {
    position: sticky;
    bottom: -12px;
    z-index: 1;
    display: flex;
    flex-wrap: wrap;
    gap: 2px 20px;
    max-height: 72px;
    margin: 4px 0 -12px;
    padding: 6px 10px;
    overflow: auto;
    list-style: none;
    background: var(--bg);
    color: var(--muted);
  }

  .phasekey li {
    max-width: 100%;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .phasekey li span {
    color: var(--fg);
  }

  /* a value's name: its phase is cut first, the rest never */
  .named {
    display: inline-flex;
    gap: 0.5ch;
    max-width: 100%;
    vertical-align: bottom;
    white-space: nowrap;
  }

  .named .owner {
    flex: 0 1 auto;
    min-width: 2ch;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  :is(.kv, .notes) .named .owner {
    max-width: 24ch;
  }

  .rows .nt {
    margin-left: 8px;
    color: var(--muted);
  }

  .dg {
    margin: 6px 0 0;
  }

  details.notes {
    margin: 12px 0;
    color: var(--muted);
  }

  details.notes summary {
    cursor: pointer;
    color: var(--fg);
  }

  /* the run's progress: a hairline track, filled in the accent */
  .gauge {
    height: 6px;
    margin-bottom: 10px;
    border-radius: 3px;
    background: var(--line);
    overflow: hidden;
  }

  /* the filled part is an accent wash, the pages' one way of laying the
     accent over an area (test_gui_palette: never a solid accent fill) */
  .gauge i {
    display: block;
    height: 100%;
    background: color-mix(in srgb, var(--accent) 70%, var(--line));
  }
</style>
