<script lang="ts">
  /**
   * The rebuilt GUI's frame (WP-2215, piece R1 of WP-2214's plan), served at
   * `/next` beside today's page.
   *
   * The prototype's shape, restated in WP-2215 § Context: a top bar holding the
   * graphs toggle, the workflow menu, the project name (the File menu), a gap,
   * Settings and the model toggle; the graphs on the left and the model on the
   * right, split by a sash; the bottom panel (Console, Report) under both,
   * hidden at first; a status bar along the foot with the console toggle at its
   * left. The bars never change shape, so no toggle in them moves
   * (`gui/STYLE.md` § Layout and panels). Both bars are drawn without a project
   * too, their project controls disabled, so opening one moves nothing.
   *
   * Later pieces fill the panes; this one owns where they are and how they
   * show and hide.
   */
  import { onMount, tick, untrack } from "svelte";

  import { ApiError, api, type OpenHow } from "../api";
  import { heard, py } from "../lib/py";
  import FileMenu from "../panels/FileMenu.svelte";
  import NewProject from "../panels/NewProject.svelte";
  import Palette from "../panels/Palette.svelte";
  import Interactive from "./Interactive.svelte";
  import Background from "./Background.svelte";
  import Candidates from "./Candidates.svelte";
  import PeakFits from "./PeakFits.svelte";
  import Peaks from "./Peaks.svelte";
  import Structure from "./Structure.svelte";
  import Recovery from "../panels/Recovery.svelte";
  import InUse from "./InUse.svelte";
  import { refused, type InUseFacts } from "./inuse";
  import HelpPopover, { provideHelp } from "../HelpPopover.svelte";
  import { projectStem, type Picture } from "../lib/filemenu";
  import type { HelpCorpus } from "../lib/help";
  import { PLAN, STAGES_KEY, TICKED, TICKED_STAGE, inStages, planCall, tickedCall, tickedRun, type RefineChoice } from "../lib/refine";
  import { RecoveryWriter, combine, readDraft, restoredText, type Draft } from "../lib/recovery";
  import { FALLBACK_FWHM_DEG, type PreviewAnswer, type RangeContext } from "../lib/interactive";
  import { planMode } from "../lib/method";
  import { isShortcutTarget, menuCommands, type Command } from "../lib/palette";
  import { phasesNamed } from "../lib/paramtree";
  import { peakWindows, widestFwhm } from "../lib/peakwin";
  import { findingCounts, findingWords, followApplied, readDiagnostics, type Applied } from "../lib/report";
  import Splitter from "../panels/Splitter.svelte";
  import { FRAME_MIN_HEIGHT, GRAPHS_MIN_BY_DENSITY, MODEL_DEFAULT, MODEL_MIN_BY_DENSITY, MODEL_MIN_HEIGHT_BY_DENSITY, frameShort,
           frameStacks } from "../lib/resize";
  import { holdsMod, keyText, modifier, tabKeyOf, tabKeyText, tip, withKey } from "../lib/keys";
  import { iconsWhereTheyFit, tabListKey, tabStop } from "../lib/tabstrip";
  import { PROJECTS_POLL_MS, PROJECT_BAR_WIDTH, barDocks, filesAsked, type ProjectListing } from "./projectbar";
  import { DRAWING, runWords, toggleTitle } from "../lib/statusbar";
  import { TIP_DELAY_MS, TIP_WARM_MS } from "../lib/tooltip";
  import Icon from "./Icon.svelte";
  import Rail, { type RailGroup } from "./Rail.svelte";
  import Tooltip from "./Tooltip.svelte";
  import { follow, type EngineEvent, type RunState } from "../lib/stream";
  import { applyTheme, readChoice, resolveTheme, type ThemeChoice } from "../lib/theme";
  import { applyDensity, HISTORY_VIEW_KEY, type HistoryView, numberFormat, PROJECT_BAR_KEY, readAgentView, readDensity, readHistoryView, readNumberFormat, readProjectBar,
           type Density, type NumberFormat } from "../lib/prefs.svelte";
  import type { PeakRow, PeaksPayload } from "../lib/peaks";
  import type { CandidateOverlay } from "../lib/plot";
  import { WORKFLOWS, isNotBuilt, menuLabel, panelWidth, stepGraph, workflow,
           type WorkflowId } from "../lib/workflows";
  import ActionBar from "./ActionBar.svelte";
  import { choseSomething, noticeText, seesText, type Agent, type OnScreen, type Picked, type Seen } from "./agent";
  import Console from "./Console.svelte";
  import { eventLine, makeLine, pushLine, planScript, repeated, serverScript, sessionScript, sharedSay, stageScript, type Line,
           type LineKind } from "./console";
  import type { Overlay as StepOverlay } from "./history";
  import HelpBox from "./HelpBox.svelte";
  import Indexing from "./Indexing.svelte";
  import Series from "./Series.svelte";
  import SeriesMap from "./SeriesMap.svelte";
  import SeriesStrip from "./SeriesStrip.svelte";
  import SeriesTrends from "./SeriesTrends.svelte";
  import type { Against, TrendsView } from "./seriestrends";
  import { arrowStep, type SeriesView } from "./seriespattern";
  import History from "./History.svelte";
  import { howComment, howWords } from "./howran";
  import { MIN_RUN_MS, lastRun, pct } from "./lastrun";
  import { GRAPH_HELP, MODEL_HELP, REPORT_HELP, WORKFLOW_HELP } from "./helpbox";
  import Keys from "./Keys.svelte";
  import Menu, { type MenuAt } from "./Menu.svelte";
  import Params from "./Params.svelte";
  import Plan from "./Plan.svelte";
  import ProjectBar from "./ProjectBar.svelte";
  import Report from "./Report.svelte";
  import Text from "./Text.svelte";
  import { edits } from "./edits";
  import { HEAD, WindowUndo, forward, stepBack } from "./undo";
  import { type PeakView, UI_PINS, emptyView, pinsDiffer, readPins, writePins } from "../lib/peakpins";
  import Pattern from "./Pattern.svelte";
  import { dropsFor, type StatusReadout } from "./readout";
  import Settings from "./Settings.svelte";
  import Start from "./Start.svelte";
  import WatchBar from "./WatchBar.svelte";
  import { namesOf, runName, type RunListing } from "./runbar";
  import { WATCHING_WHY, looks, watchWords, wentWrong, type Watch } from "./watch";
  import { UNFITTED } from "./words";
  import { BOTTOM_TABS, GRAPH_TABS, MODEL_TABS,
           type BottomTab, type GraphTab, type ModelTab } from "./tabs";

  let project = $state<any>(null);
  /** The open project's identity on this page, bumped by `opened` and nowhere
   *  else (WP-2242). `head` cannot tell two projects apart, since node ids
   *  repeat across them (`n0000`, `n0001`, …), and neither can the path, which
   *  a reset example keeps. Every panel whose state is the project's sits
   *  inside `{#key opens}` and starts over. */
  let opens = $state(0);
  let version = $state<any>(null);
  let run = $state<RunState | null>(null);
  let lines = $state.raw<Line[]>([]);
  /** Every call since the page loaded, uncapped: the script export reads it. */
  let calls = $state.raw<Line[]>([]);
  let dropped = $state(0);
  let capabilities = $state<any>(null);
  let docsUrl = $state<string | null>(null);
  let recent = $state<any[]>([]);
  let examples = $state<any[]>([]);
  let openError = $state("");
  let newOpen = $state(false);
  let corpus = $state<HelpCorpus | null>(null);
  /** the page's one help popover, which every `<Help>` term opens (WP-2244) */
  const help = provideHelp();

  /** The last fit (`/api/result`), and a key bumped whenever its curves moved. */
  let result = $state.raw<any>(null);
  let plotKey = $state(0);
  let protocolError = $state("");
  /** The hover readout the Pattern graph hands up, or null off the plot. */
  let reading = $state.raw<StatusReadout | null>(null);
  /** The readout's items a narrow window drops, and the room they are
   *  measured against: the status bar's right half. */
  let readoutDrops = $state.raw<ReadonlySet<string>>(new Set());
  let readoutEl: HTMLSpanElement | undefined = $state();
  let readoutRoom = $state(0);
  /** The action bar's In stages box, kept with the project (`ui.in_stages`). */
  const stagesOn = $derived(inStages(project));
  let planName = $state("");
  let pendingTouched = $state(0);
  let pendingInvalid = $state("");
  let paramsPanel = $state<any>(null);
  let refining = $state(false);
  /** The Interactive tab's pending slider values and the preview they drew
   *  (WP-2128, mounted here by WP-2218). The action bar counts both panels'
   *  edits as one set, as today's page does. */
  let interactivePanel = $state<any>(null);
  let sliderTouched = $state(0);
  /** The slider values not yet applied, which the Structure graph draws. */
  let sliderValues = $state.raw<Record<string, number> | null>(null);
  /** The pattern at the sliders' values and at the Text tab's typed values,
   *  each its own panel's answer (WP-2231, the maintainer's look of
   *  2026-11-21, item 8). The graphs draw the panel that answered last, so
   *  the plot follows what the person touched last, and fall back to the
   *  other's when that one is taken down. One panel's pair at a time: a
   *  refusal is never said over the other panel's curves. */
  let sliderPreview = $state.raw<PreviewAnswer | null>(null);
  let sliderPreviewError = $state("");
  let textPreview = $state.raw<PreviewAnswer | null>(null);
  let textPreviewError = $state("");
  let previewFrom = $state<"slider" | "text">("slider");
  const textUp = $derived(!!textPreview || !!textPreviewError);
  const sliderUp = $derived(!!sliderPreview || !!sliderPreviewError);
  const fromText = $derived(textUp && (previewFrom === "text" || !sliderUp));
  const previewAnswer = $derived(fromText ? textPreview : sliderPreview);
  const previewError = $derived(fromText ? textPreviewError : sliderPreviewError);
  /** The Parameters panel's pending holds, shared with the Background
   *  graph's term chips (WP-2218): one pending set for both. */
  let pendingHolds = $state.raw<ReadonlyMap<string, boolean>>(new Map());
  /** The Plan tab (WP-2231): an edited plan is one pending edit in the bar. */
  let planPanel = $state<any>(null);
  let planEdited = $state(false);
  /** The Text tab (WP-2231): an edited buffer is one pending edit in the bar,
   *  and why it cannot be applied when it cannot. */
  let textPanel = $state<any>(null);
  let textEdited = $state(false);
  let textWhy = $state("");
  /** What the recovery copy counts as waiting at Apply: its words name the
   *  Text document apart (`lib/recovery.ts:keptParts`). */
  const counted = $derived(pendingTouched + sliderTouched + (planEdited ? 1 : 0));
  const touched = $derived(counted + (textEdited ? 1 : 0));
  /** how many parameters are ticked; null until the table loads */
  let ticked = $state<number | null>(null);
  /** Why Apply and Refine are refused: the Parameters panel's reason first. */
  const invalid = $derived(pendingInvalid || textWhy);
  /** The curves the Pattern graph last fetched: the sliders' ranges are
   *  measured over its angles, from its widest peak where they fall back. */
  let baseCurves = $state.raw<any>(null);
  const rangeContext = $derived.by((): RangeContext => {
    const tt = baseCurves?.arrays?.two_theta;
    const fwhm = baseCurves ? widestFwhm(peakWindows(baseCurves)) : 0;
    return { fwhm: fwhm > 0 ? fwhm : FALLBACK_FWHM_DEG,
             thetaMaxDeg: tt?.length ? tt[tt.length - 1] / 2 : 45,
             thetaMinDeg: tt?.length ? tt[0] / 2 : undefined };
  });
  /** One name per phase, in order, read off the structure Parameters holds,
   *  so the Interactive and Plan tabs name a phase as Parameters does. The
   *  last fit's tick rows were the source until the second review
   *  (2026-12-17): with no curve drawn, the sliders read "Phase 1". */
  const phaseNames = $derived<string[]>(paramsPanel?.phaseNames() ?? []);

  let showGraphs = $state(true);
  let showModel = $state(true);
  let showBottom = $state(false);
  /** The bottom panel fills the window's main area (WP-2387), as VS Code's
   *  Maximize Panel does. The choice outlives hiding the panel, as VS Code's
   *  does, and no more than the window: which panels show is not kept either. */
  let maxed = $state(false);
  let graphTab = $state<GraphTab>("pattern");
  /** the graphs the series strip sits under (WP-2243 task 8) */
  const SERIES_STRIP_TABS: readonly GraphTab[] = ["pattern", "trends", "map"];
  let modelTab = $state<ModelTab>("params");
  let bottomTab = $state<BottomTab>("console");
  /** The step whose fit is overlaid on the pattern, by the History tab. */
  let compared = $state.raw<StepOverlay | null>(null);
  /** What the History tab says of an agent (WP-2398): its running fit, drawn over
   *  the graphs as Compare's is; what it last said of the agent; and the 2θ range in
   *  view, which goes with a note. */
  let historyPanel = $state<ReturnType<typeof History>>();
  let agentFit = $state.raw<StepOverlay | null>(null);
  let agentSaid = $state.raw<Agent | null>(null);
  let viewed = $state.raw<[number, number] | null>(null);
  let wf = $state<WorkflowId>("refine");
  let step = $state(0);
  /** The peaks-and-indexing workflow's peak list, as its last answer gave it,
   *  the row chosen in its table, and a request to frame a line (WP-2240):
   *  the Pattern graph draws them while the workflow is up. */
  let peaksPayload = $state.raw<PeaksPayload | null>(null);
  /** the Index and Judge steps' panel, which a run of theirs reports to */
  let candidatesPanel: ReturnType<typeof Candidates> | undefined = $state();
  /** the candidate whose lines the Pattern graph draws (round 11, call 9) */
  let candidateLines = $state.raw<CandidateOverlay | null>(null);
  /** the candidate row under the pointer, drawn dashed (inventory row 56) */
  let candidateHover = $state.raw<CandidateOverlay | null>(null);
  /** the Fit peaks step's windows: the groups its list draws, the one chosen
   *  and how many the list holds (WP-2240 task 6) */
  let fitGroups = $state.raw<{ groups: number[]; focused: number | null; total: number }>(
    { groups: [], focused: null, total: 0 });
  let selectedPeak = $state<number | null>(null);
  /** the line under a pointer, on its lens or its row; each lights the
   *  other (inventory row 55) */
  let hoveredPeak = $state<number | null>(null);
  /** the Pattern and Structure graphs, whose menus the palette lists while
   *  each is up (WP-2214 row 242) */
  let patternPanel: ReturnType<typeof Pattern> | undefined = $state();
  let structurePanel: ReturnType<typeof Structure> | undefined = $state();
  let peaksGraph: ReturnType<typeof Peaks> | undefined = $state();
  let backgroundPanel: ReturnType<typeof Background> | undefined = $state();
  /** the workflow panel, whose verbs the plot's peak gestures call */
  let indexingPanel: ReturnType<typeof Indexing> | undefined = $state();
  /** the series workflow's panel, which folds the run's events (WP-2243) */
  let seriesPanel: ReturnType<typeof Series> | undefined = $state();
  /** the File menu, whose Export dialog Series' Save table… opens (WP-2243 task 12) */
  let fileMenuRef: ReturnType<typeof FileMenu> | undefined = $state();
  /** what the Pattern graph draws while Series is up: the selected member
   *  (WP-2243 task 5), handed up by the panel */
  let seriesView = $state.raw<SeriesView | null>(null);
  /** Series has been chosen once: from then on it stays mounted, hidden under
   *  another workflow, so its list, its run's table and the selection keep,
   *  and a run it started still folds into it */
  let seriesMounted = $state(false);
  /** what the Trends graph draws (WP-2243 task 6), and its view choices,
   *  kept here so a tab switch keeps them */
  let seriesTrends = $state.raw<TrendsView | null>(null);
  /** what the series graphs' axis reads, the coordinate or the pattern
   *  number: one choice, written by the strip's axis menu and read by the
   *  strip, Trends and the Map (WP-2243 Q11; its home settled in round 3) */
  let seriesAgainst = $state<Against>("x");
  /** the series strip's drawer and lead lane (WP-2243 task 8), kept here so
   *  a project switch is the only thing that resets them */
  let stripOpen = $state(false);
  let stripLead = $state("x");
  let trendsHidden = $state<string[]>([]);
  let trendsJoined = $state(false);
  /** the row the Map marks, handed up by the Series panel, which holds the
   *  one selection; a count the staged list moves, so the Map asks again
   *  (WP-2243 task 7) */
  let seriesMark = $state<number | null>(null);
  let seriesStamp = $state(0);
  /** the one 2θ zoom the Map and the series' Pattern graph share (WP-2243
   *  task 7a), null showing it all; kept here, so a tab switch keeps it */
  let seriesZoom = $state.raw<[number, number] | null>(null);
  let frameAt = $state.raw<{ two_theta: number; seq: number; span?: number } | null>(null);
  /** the Report tab's applied suggestion (WP-2247), held here as today's
   *  `App.svelte` holds it: the tab unmounts when the bottom panel closes,
   *  and the toast with its Undo must outlive that */
  let applied = $state.raw<Applied | null>(null);

  /** The model panel's width and the bottom panel's height, kept with the
   *  project (WP-2214 row 251) in today's page's `ProjectDoc.ui` keys, so one
   *  fact keeps one name across the swap: `side_width` and `console_height`
   *  (WP-1029: a splitter reports, the shell persists on release). The model's
   *  height while stacked stays the session's, as it is on today's page: a
   *  height chosen in a narrow window says nothing about the next one. */
  const UI_MODEL_WIDTH = "side_width";
  const UI_BOTTOM_HEIGHT = "console_height";
  const BOTTOM_DEFAULT = 200;
  /** the bottom panel's floor: its tab row and a couple of lines */
  const BOTTOM_MIN = 90;
  let modelWidth = $state(MODEL_DEFAULT);
  /** the width the model is drawn at, which a narrow window holds under
   *  `modelWidth` so the graphs keep their tab strip (WP-2231); a drag starts
   *  from it, so the grip follows the pointer at once */
  let modelShown = $state(0);
  /** the person has sized the panel: a workflow's own width no longer opens it */
  let sized = false;
  /** Settings' Density and Numbers, the person's like the theme */
  let density = $state<Density>("default");
  /** Settings' Agent: an attached agent may read what is on screen (WP-2401).
   *  Null until the settings are read, and then nothing is said. */
  let agentView = $state<boolean | null>(null);
  let historyView = $state<HistoryView>("timeline");
  /** the graph strip's floor, which grows with the words' size */
  const graphsMin = $derived(GRAPHS_MIN_BY_DENSITY[density]);
  const modelMin = $derived(MODEL_MIN_BY_DENSITY[density]);
  /** the model's height floor while stacked (WP-2409) */
  const modelMinHeight = $derived(MODEL_MIN_HEIGHT_BY_DENSITY[density]);
  /** The width this project's atom table needs, measured as the project
   *  opens, or 0 before that. A U^ij matrix counts only where an atom has one.
   *  The maintainer, 2026-12-18: "uij is going to be quite rare, factor that
   *  in and make your decision"; settled by Claude under that instruction
   *  (WP-2378, "panel width"). Measured once an open, so a table that widens
   *  later scrolls sideways and moves no layout (the 2026-11-07 rule). */
  let tableNeed = 0;
  /** the same once its movable coordinates are refined (WP-2388) */
  let tableFitted = 0;
  /** whether the next report opens the panel: from the page's start, and
   *  again at each project read, until a report for that read lands */
  let measureOpen = true;
  /** the head the open read is at, and how many reads there have been. A
   *  report at head null is Parameters' load at mount, before the shell knew
   *  a head: it measured the page's first project. */
  let measuring: string | null | undefined = null;
  let reads = 0;
  /** the last report, kept so a read after it needs no new one */
  let lastTable: { head: string | null; need: number; fitted: number } | null = null;
  let modelEl: HTMLElement | undefined = $state();
  /** the workflow's opening width, leaving the graphs their floor */
  const opening = (id: WorkflowId) =>
    panelWidth(id, appEl?.clientWidth || Infinity, MODEL_DEFAULT, graphsMin, tableNeed, tableFitted, density);

  // graphs first is a share of the window, so it follows the window until a drag
  $effect(() => {
    void windowWidth; void density; void barDocked;
    untrack(() => {
      if (!sized && workflow(wf).split) modelWidth = opening(wf);
    });
  });

  /** Parameters drew its atom tables: `extra` px beyond their box, or null.
   *  The panel's own chrome is its width less the box's, so the need is the
   *  panel's width plus `extra`. A stored or dragged width wins. */
  function atomWidth(extra: { drawn: number; fitted: number } | null, at: string | null) {
    // under a maximised bottom panel the tables have no box to measure, and
    // a report of no need would hold the next project's panel at its floor.
    // Another workflow hides them the same way (WP-2433). Parameters' effect
    // calls this, so it reports again once either stops holding.
    if (filled || wfSteps) {
      lastTable = null;
      return;
    }
    const width = modelEl?.getBoundingClientRect().width ?? 0;
    const need = extra && width ? Math.ceil(width + extra.drawn) : 0;
    const fitted = extra && width ? Math.ceil(width + extra.fitted) : 0;
    lastTable = { head: at, need, fitted };
    if (measureOpen && measures(at)) takeTable(need, fitted);
  }

  /** A project is being read: its atom table is measured afresh, when
   *  Parameters draws it, and its kept width says whether that moves the
   *  panel. `opened` calls this before its first await too, since the server's
   *  next run frame can reload Parameters on the new project before the shell
   *  reads it, and that table must draw at its own width. */
  function aimAt(doc: any) {
    const w = doc?.doc?.ui?.[UI_MODEL_WIDTH];
    sized = typeof w === "number" && w > 0;
    tableNeed = tableFitted = 0;
    measureOpen = true;
    measuring = doc?.head ?? null;
    reads += 1;
  }

  /** whether a report at `at` measured the project read last */
  const measures = (at: string | null) =>
    reads === 0 || measuring === undefined || at === measuring || (at === null && reads === 1);

  /** Another project is being asked for: the server may switch, and its next
   *  run frame reload Parameters, before the open's answer arrives. So any
   *  report until then is the next project's (`measuring` undefined); a run is
   *  refused while an open is in flight, so no fit can report in between. A
   *  refused open shuts the window again. */
  function expectOpen(): () => void {
    measureOpen = true;
    measuring = undefined;
    awaited = true;
    return () => {
      if (measuring === undefined) measureOpen = false;
      arrive();
    };
  }

  /** An open is on its way, and the next project's newest run frame, kept until
   *  `opened` publishes the project. Handed on at once, the frame's head made
   *  the panels load the next project, which `opened` then started over: the
   *  tables drew, went back to "Loading the table…" and drew again (WP-2378). */
  let awaited = false;
  let keptFrame: (() => void) | null = null;
  function arrive() {
    awaited = false;
    const take = keptFrame;
    keptFrame = null;
    take?.();
  }

  function takeTable(need: number, fitted: number) {
    measureOpen = false;
    tableNeed = need;
    tableFitted = fitted;
    if (!sized) modelWidth = opening(wf);
  }
  /** The window's width, and whether it has dropped to one column, the graphs
   *  above the model (WP-2214 row 250; the maintainer, 2026-12-02). */
  let windowWidth = $state(0);
  const stacked = $derived(frameStacks(windowWidth, graphsMin, modelMin));
  /** The model's height while stacked, or `null` for half the frame. The grip
   *  turns with the layout and keeps a size per arrangement, so a height chosen
   *  in a narrow window leaves the width chosen in a wide one alone. A stored
   *  height is drawn under the frame's height less the graphs' floor, since the
   *  Console opening or the window shortening leaves no drag to clamp it. */
  let modelHeight = $state<number | null>(null);
  let modelShownHeight = $state(0);
  /** The stacked frame's room between the bars and the bottom panel. It is
   *  kept while the bottom panel is maximised, which leaves the frame only
   *  the action bar's height and says nothing about the window. */
  let appHeight = $state(0);
  let room = $state(0);
  $effect(() => {
    if (!filled) room = appHeight;
  });
  /** Too short for both panes at their floors, so one shows (WP-2409; the
   *  maintainer, 2026-12-21). */
  const short = $derived(stacked && frameShort(room, FRAME_MIN_HEIGHT, modelMinHeight));
  /** The pane a short window shows when the person has shown both: the one
   *  they last asked for while it was short, else the graphs, since the model
   *  is the side panel and gives its room up first, as it gives its width up
   *  first (WP-2231). A tall window keeps its own choice in `showGraphs` and
   *  `showModel`, as each arrangement keeps its own size. */
  let shortPick = $state<"graphs" | "model" | null>(null);
  let bottomHeight = $state(BOTTOM_DEFAULT);
  let appEl: HTMLDivElement | undefined = $state();
  let mainEl: HTMLDivElement | undefined = $state();

  /** The open project's kept layout, or the defaults where it keeps none. A
   *  stored size is not a settled size: the splitters and the flex basis clamp
   *  it at render (WP-1029), so a width kept in a wide window still leaves a
   *  narrow one its graphs. */
  function readLayout(doc: any) {
    const ui = doc?.doc?.ui ?? {};
    const w = ui[UI_MODEL_WIDTH], h = ui[UI_BOTTOM_HEIGHT];
    aimAt(doc);
    // no kept width: the workflow's own opening width, as `chooseWorkflow` gives
    modelWidth = sized ? w : opening(wf);
    if (lastTable && measures(lastTable.head)) takeTable(lastTable.need, lastTable.fitted);
    // under the floor it is no size chosen here: the first GUI kept its shut
    // Console as 26, which drew this panel's tab row over the status bar (WP-2387)
    bottomHeight = typeof h === "number" && h >= BOTTOM_MIN ? h : BOTTOM_DEFAULT;
    peakView = readPins(ui[UI_PINS]);
    pinsAt = { head: doc?.head ?? null, acted: false, kept: JSON.stringify(ui[UI_PINS] ?? null) };
  }

  /** What the person set on the Peaks graph (WP-2436): the choice in `Show`,
   *  the pins and the removed windows. The frame holds it because the graph
   *  unmounts with its tab. The pins are the project's, kept in its
   *  `peak_pins`; the rest is this session's. */
  let peakView = $state.raw<PeakView>(emptyView());
  /** the head the project opened at, and whether the person has set a window
   *  that is not kept yet: opening a project writes nothing (WP-2397), so a pin
   *  that a first read only looked up again is not written. `kept` is what the
   *  project held when this page last read or wrote it */
  let pinsAt = $state.raw<{ head: string | null; acted: boolean; kept: string }>({ head: null, acted: false, kept: "null" });
  /** One save at a time, so an act taken back while its save is on its way is
   *  not read as another tab's. `pinsSaved` asks again once it lands; a refused
   *  save asks again only where the person has changed something since. */
  let pinsSaving = false, pinsSaved = $state(0);
  function savePins(view: PeakView) {
    const was = project;
    pinsSaving = true;
    void saveUi({ [UI_PINS]: writePins(view) }).finally(() => {
      pinsSaving = false;
      if (project !== was || peakView !== view) pinsSaved += 1;
    });
  }
  // a pin made during a run is refused then, and kept when the run ends. Pins
  // another tab on this project kept since are taken up here, never written over
  // by a page where the person did nothing
  $effect(() => {
    const view = peakView, held = project?.doc?.ui?.[UI_PINS], kept = JSON.stringify(held ?? null);
    void pinsSaved;
    if (!project || busy || pinsSaving) return;
    if (kept !== pinsAt.kept && !pinsAt.acted) {
      const { pins, phases } = readPins(held);
      peakView = { ...view, pins, phases };
      pinsAt = { ...pinsAt, kept };
    } else if (!pinsDiffer(view, held)) {
      if (pinsAt.acted || kept !== pinsAt.kept) pinsAt = { ...pinsAt, acted: false, kept };
    } else if (pinsAt.acted || head !== pinsAt.head) {
      untrack(() => savePins(view));
    }
  });

  let wfAt = $state<MenuAt | null>(null);
  let wfButton: HTMLButtonElement | undefined = $state();
  /** the list of plans over the action bar's Run plan (WP-2341) */
  let planAt = $state<{ at: MenuAt; anchor: HTMLElement } | null>(null);
  const EDIT_PLAN = "edit";
  async function choosePlan(id: string) {
    // a refusal brings the tab that says why forward, as Apply's does
    if (id === EDIT_PLAN || !(await planPanel.choosePlan(id))) modelTab = "plan";
  }
  let settingsOpen = $state(false);
  let paletteOpen = $state(false);
  let keysOpen = $state(false);
  let themeChoice = $state<ThemeChoice>("system");
  let systemDark = $state(false);

  const running = $derived(run?.state === "running" || run?.state === "cancelling");
  /** The window shows a project another process refines (WP-2391), or null.
   *  Everything that edits waits on `busy`, so watching is being busy for
   *  good; what only reads a finished step waits on `running`, or on nothing. */
  const watch = $derived<Watch | null>(run?.watch ?? project?.watch ?? null);
  const watching = $derived(!!watch);
  /** The project bar lists the runs of the folder this window watches. */
  const barOfRuns = $derived(!!watch?.folder);
  /** the run a watching window shows, and how many began since it followed */
  const shownRun = $derived(watch?.run?.id);
  /** the runs of the folder this window watches, as the bar last read them */
  let runListing = $state.raw<RunListing | null>(null);
  /** the runs' names as the list has them, once it has been read */
  const runNames = $derived(namesOf(runListing?.runs ?? []));
  const shownName = $derived(watch?.run ? runNames.get(watch.run.id) ?? runName(watch.run) : "");
  const freshRuns = $derived(barOfRuns ? watch!.fresh : 0);
  /** The same, for what reads the run itself: its words, and its end. */
  const underway = $derived(running || watching);
  /** A run's request is on its way: the server has no run yet, and an edit or a
   *  checkout sent now would move what the run starts from. */
  let asking = $state(false);
  const busy = $derived(underway || asking);
  /** The window follows a folder of runs, so it has no project: no model, no
   *  history and no report, only what the newest run recorded. */
  const record = $derived(!!project?.record);
  /** A run with no view of its own: its name, its state and its last curve. */
  const bare = $derived(record && wf !== "series");
  /** Why an edit is refused; the panels have their own words for a run. */
  const busyWhy = $derived(watching ? WATCHING_WHY : undefined);
  /** Sliders edit, and a watched project takes no edit. */
  const modelTabs = $derived(watching
    ? MODEL_TABS.filter((t) => t.id !== "interactive") : MODEL_TABS);
  /** The dialog saying another program has a project (WP-2397): the one just
   *  asked for, or with `stopped` the one this window has lost. */
  let inUse = $state.raw<{ facts: InUseFacts; stopped: boolean; from_list?: boolean } | null>(null);
  const stopped = $derived((run?.stopped ?? null) as InUseFacts | null);
  // an edit that also dropped something says so where a step put back does
  heard.warning = (line) => {
    say("output", line);
    noteUndo(line);
  };
  // a run or an edit refused for it asks again, beside the line in the Console
  refused.inUse = (facts) => {
    if (project && stopped && facts) inUse = { facts, stopped: true };
  };
  /** the loss this page has already asked about, so Escape is an answer */
  let askedStopped = "";
  $effect(() => {
    const key = stopped ? JSON.stringify(stopped) : "";
    untrack(() => {
      if (key === askedStopped) return;
      askedStopped = key;
      if (stopped) {
        inUse = { facts: stopped, stopped: true };
        // the copy of unapplied edits is the other window's from here: it is
        // kept once more as it stands, and read when that window opened it
        void recoveryWriter.flush().then(() => { if (askedStopped) recoveryWriter.disarm(); });
      } else if (inUse?.stopped) inUse = null;
    });
  });
  /** A re-fit's one stage is said in the title line's words, never by the
   *  stage's internal name (WP-2227, the maintainer's consent of 2026-11-22). */
  const runNow = $derived(!project || !underway ? ""
    : (run?.run?.name !== TICKED_STAGE && howWords(run?.run?.how, corpus)) || runWords(run));
  /** The words of a run that ended within `MIN_RUN_MS` of its start, held for
   *  the rest of it so they can be read. The result and the next run wait for
   *  nothing (WP-2389). */
  let heldText = $state("");
  let holding = $state(false);
  /** The run just asked for. Until the server answers, `run` is still the run
   *  before it, whose words and button would be the wrong ones. */
  let asked = $state.raw<RunState["run"] | null>(null);
  let holdTimer: ReturnType<typeof setTimeout> | undefined;
  $effect(() => {
    if (runNow) heldText = runNow;
  });
  /** How many runs this page has seen end. A run that ends before its route
   *  answers is reported by the stream first, and the answer, which says
   *  `running`, must not be drawn over that. */
  let ended = 0;
  async function starting<T extends RunState>(kind: string, name: string, ask: () => Promise<T>): Promise<T> {
    const at = ended;
    notRun = "";
    asked = { kind, name, stage: null } as RunState["run"];
    heldText = runWords({ state: "running", run: asked } as RunState);
    hold();
    asking = true;
    try {
      const answer = await ask();
      if (ended === at) run = answer;
      return answer;
    } catch (error) {
      holding = false;
      throw error;
    } finally {
      asking = false;
    }
  }
  function hold() {
    holding = true;
    clearTimeout(holdTimer);
    holdTimer = setTimeout(() => (holding = false), MIN_RUN_MS);
  }
  const runText = $derived(watch ? watchWords(watch, run) : runNow || (project && (holding || asking) ? heldText : ""));
  /** Why the last Refine did not start, or "": the line of the run before it
   *  would read as its answer (WP-2341). */
  let notRun = $state("");
  // a run started elsewhere (an agent, another window) answers it too, and
  // one too quick to be seen running does so where its end is read (`ended`)
  $effect(() => {
    if (underway) notRun = "";
  });
  const refineRuns = $derived.by<RefineChoice | null>(() => {
    const now = underway ? run?.run : holding || asking ? asked : null;
    if (!["fit", "stage"].includes(now?.kind ?? "")) return null;
    return now?.name === TICKED_STAGE ? "ticked" : now?.kind === "fit" ? "plan" : null;
  });
  /** What the last run did, until the next one. */
  const last = $derived(!project || watching ? null
    : notRun ? { text: notRun, detail: "", failed: true } : lastRun(run));
  /** The Map's count while it has a saved series' fits recomputed (WP-2376;
   *  Yue 2026-12-17: "Status bar is the right place."), or null. A run in
   *  flight outranks it. */
  let recomputeText = $state<string | null>(null);
  /** The project opened before its curve was computed (`drawLate`). */
  let drawing = $state(false);
  /** The step whose curve came after its project opened. The esds and the
   *  report come with the curve and the head does not move for it, so the
   *  panels that show them read once more (`answerAt`). */
  let drawnLate = $state<string | null>(null);
  /** The workflow's steps across the model panel, or null for Refinement,
   *  which shows the model's tabs. */
  const wfSteps = $derived(workflow(wf).steps ?? null);
  /** The graph tabs the workflow shows (the prototype's: peaks and indexing
   *  draws the pattern and the peak fits). */
  const graphTabs = $derived(GRAPH_TABS.filter((t) => bare ? t.id === "pattern" : workflow(wf).graphs
    ? workflow(wf).graphs!.includes(t.id) : !("workflowOnly" in t)));
  /** The panel is up and maximised: the graphs and the model give their room
   *  up, and the action bar stays at the window's foot. */
  const filled = $derived(!!project && showBottom && maxed);
  /** Which pane a short window shows, or null while both show. */
  const shortShows = $derived(!short || filled ? null
    : !showModel || bare ? "graphs" : !showGraphs ? "model" : shortPick ?? "graphs");
  const graphsUp = $derived(showGraphs && !filled && shortShows !== "model");
  const modelUp = $derived(showModel && !filled && !bare && shortShows !== "graphs");
  const bottomTabs = $derived(record ? BOTTOM_TABS.filter((t) => t.id === "console") : BOTTOM_TABS);
  /** What the Pattern graph draws for a run with no view of its own. */
  const lastCurve = $derived.by((): SeriesView | null => {
    const drew = watch?.run?.drawn;
    if (!bare || !watch?.run) return null;
    return {
      source: { key: `${watch.run.id}:${drew?.written}`, load: () => api.watchCurve() },
      name: shownName, canPrev: false, canNext: false, together: [],
      sub: drew ? `stage ${drew.stage}${drew.rwp == null ? "" : `, Rwp ${pct(drew.rwp)} %`}`
        : watch.run.state === "running" ? "no curve recorded yet" : "recorded no curve",
    };
  });
  /** The pattern the graph draws in place of the project's fit. */
  const seriesShown = $derived(wf === "series" ? seriesView : lastCurve);

  const historyUp = $derived(modelUp && wf === "refine" && modelTab === "history");
  /** What is on screen, told to the server for an agent asked about "this
   *  peak" (WP-2401). A panel that is not up says nothing, so a selection left
   *  on a hidden tab is not taken for the one meant. The graphs unmount with
   *  their tab. As text, so an equal view is not sent twice. */
  const pickedItems = $derived<Picked[]>([
    ...(graphsUp ? [...(structurePanel?.selectedItems() ?? []), ...(backgroundPanel?.selectedItems() ?? [])] : []),
    ...(modelUp && wf === "refine" && modelTab === "params" ? paramsPanel?.selectedItems() ?? [] : []),
  ]);
  const onScreen = $derived.by(() => {
    if (!project) return "";
    const graph = graphsUp ? graphTab : null;
    // drawn on the Pattern graph, and listed in the workflow's first step
    const peak = wf === "index" && (graph === "pattern" || (modelUp && step === 0)) ? peaksPayload?.peaks?.find((p) => p.index === selectedPeak) : null;
    const view: OnScreen = {
      graph, two_theta: graph === "map" ? seriesZoom : graph === "pattern" ? viewed
        : graph === "background" ? backgroundPanel?.zoomedTo() ?? null : null,
      selected: [...new Set(pickedItems.map((item) => item.path))],
      selected_peak: peak?.two_theta ?? null,
      // the Map draws the marked pattern's profile under its rows, by its name
      pattern_label: ((graph === "pattern" || (graph === "map" && seriesMark !== null))
        && seriesShown?.name) || null,
    };
    return JSON.stringify(view);
  });
  /** A drag or a wheel moves the zoom many times a second, and one report as it
   *  settles is enough: the Text tab's own wait (WP-1013). */
  const VIEW_SETTLE_MS = 300;
  /** counts the returns to this window: the page last used is the one meant */
  let returns = $state(0);
  $effect(() => {
    const [path, view] = [project?.path, onScreen];
    void returns; void opens;
    // a tab behind another is not what the person looks at. Asked here and not
    // in the timer, or a click just before they leave the page would go unsaid
    if (!path || !view || !agentView || document.hidden) return;
    const timer = setTimeout(() => void tellView(path, view), VIEW_SETTLE_MS);
    return () => clearTimeout(timer);
  });
  /** What an agent reads now, by the server's last answer: what the status bar
   *  says is what it hands out, never what this page meant to send. */
  let seen = $state.raw<Seen | null>(null);
  let telling = 0;
  async function tellView(path: string, view: string, withhold = false) {
    const seq = ++telling;
    const answer = await api.agentView(path, JSON.parse(view), withhold);
    if (seq === telling && project?.path === path) seen = answer;
  }
  const agentSees = $derived(agentView && run?.agent?.attached && seen && !seen.turned_off
    ? seesText(seen, new Map(pickedItems.map((item) => [item.path, item.words])),
               GRAPH_TABS.find((t) => t.id === seen?.graph)?.label ?? null)
    : "");
  /** The zoom a note carries: none that the agent is kept from. */
  const noteRange = $derived(agentView && !seen?.withheld.includes("two_theta") ? viewed : null);
  const overlays = $derived([...(agentFit ? [{ drawn: agentFit, dashed: true }] : []),
                             ...(compared ? [{ drawn: compared, dashed: false }] : [])]);
  /** The proposal made current by itself that the person has seen in the tab. */
  let agentSeen = $state<string | null>(null);
  $effect(() => {
    if (historyUp && agentSaid?.notice) agentSeen = agentSaid.notice.node;
  });
  /** The waiting proposals whose answers the History tab does not have in
   *  sight, while it is on screen. */
  let agentOut = $state.raw<string[]>([]);
  /** The waiting proposal said on the status bar whose row is out of view. */
  const agentHidden = $derived(historyUp && agentSaid?.notice?.state === "waiting"
    && agentOut.includes(agentSaid.notice.node) ? agentSaid.notice.node : null);
  /** A proposal is said on the status bar while the History tab is not on
   *  screen, as the report's findings are: it waits, or it moved the fit. A
   *  waiting one is said too while its row is scrolled out of view, in the same
   *  words (WP-2409). */
  const agentNote = $derived.by(() => {
    const n = agentSaid?.notice;
    if (!n) return "";
    if (historyUp) return agentHidden ? noticeText(n) : "";
    return n.state === "current" && n.node === agentSeen ? "" : noticeText(n);
  });
  /** What History's label says of an agent, in words for its tooltip. */
  const agentHere = $derived(!watching && !!agentSaid?.attached);
  const agentWords = $derived(!agentHere ? "" : agentSaid?.waiting.length
    ? `, ${agentSaid.waiting.length} waiting for your answer` : ", with an agent attached");
  /** Bring a graph that draws an overlaid fit on screen. */
  function showCompared() {
    openGraphs();
    if (graphTab !== "peaks") graphTab = "pattern";
  }

  /** The History tab answers from any workflow, by going to the one that has it. */
  function openHistory() {
    if (wf !== "refine") chooseWorkflow("refine");
    showModelTab("history");
  }

  const serverHead = $derived(run?.head ?? project?.head ?? null);
  /** The head the panels read at while the Background graph waits for the
   *  curve of its own edit (`onlead`, WP-2431): a new head sends each of them
   *  to the server, ahead of that curve. */
  let leading = $state.raw<{ path: string; head: string | null } | null>(null);
  const head = $derived(leading && leading.path === project?.path && !busy ? leading.head : serverHead);
  /** An offer said on the status bar, its row in sight. */
  async function showOffer() {
    const node = agentSaid?.notice?.node;
    openHistory();
    await tick();
    if (node && agentSaid?.waiting.includes(node)) void historyPanel?.reveal(node);
  }

  /** What the panels re-read on. The other process can also save new settings,
   *  a plan or a range, at the same head. */
  /** The older step a watching window shows, or null while it follows. */
  const olderStep = $derived(watch && !watch.following ? head : null);
  /** What the drawn curve is called where "Last fit" would be untrue: a watched
   *  older step by its number, and a step whose values no fit gave. An Apply
   *  moves the head and keeps the curve on screen (`applyPending`), which is then
   *  at the values of the step it was drawn for, so it is named by that step. */
  const drawnAs = $derived(!result ? null : watch && !watch.following ? `Step ${result.node_id}`
    : result.fitted !== false ? null
    : !watch && result.node_id && result.node_id !== head ? `Step ${result.node_id}` : UNFITTED);
  const readAt = $derived((watch?.settings ?? 0) > 1 ? `${head} ${watch?.settings}` : head);
  const answerAt = $derived(drawnLate !== null && drawnLate === head ? `${readAt} drawn` : readAt);
  const noPhases = $derived(project ? (project.n_phases ?? 1) === 0 : false);
  const blocked = $derived(noPhases ? "Add a phase before refining" : null);
  const protocol = $derived({
    limits: (project?.doc?.two_theta_limits ?? null) as [number, number] | null,
    regions: (project?.doc?.excluded_regions ?? []) as [number, number][],
  });
  /** What changes the background's channels and free set without moving the
   *  head: the mode, the fit range and the excluded regions (WP-2129). */
  const protocolKey = $derived(JSON.stringify([project?.method ?? null, protocol.limits, protocol.regions]));
  const extent = $derived((project?.data?.two_theta_range ?? null) as [number, number] | null);
  const wavelengths = $derived((project?.data?.wavelengths ?? null) as number[] | null);
  const theme = $derived(resolveTheme(themeChoice, systemDark));
  /** What reading the project repaired or assumed (WP-1522), which the Report
   *  tab lists above the fit's own diagnostics. */
  const readDiags = $derived(readDiagnostics(project, result?.diagnostics));
  /** The report's count of findings: the result's errors and warnings, which
   *  the status bar's right half shows at rest (the maintainer's ruling of
   *  2026-11-11, question 3), and the read's (WP-1522). Before any fit the
   *  read's alone, so a repair is counted on open; none, and the half stays
   *  empty as it did. */
  const findings = $derived.by(() => {
    const n = findingCounts([...(result?.diagnostics ?? []), ...readDiags]);
    return result || n.errors || n.warnings ? n : null;
  });
  const findingsText = $derived(findings ? findingWords(findings) : "");
  /** The room the count takes, kept for it whatever else the bar holds: 20 px
   *  a symbol with its gap, a digit's width each, 8 between two and the
   *  button's own padding and border. */
  const findingsRoom = $derived.by(() => {
    const shown = findings ? [findings.errors, findings.warnings].filter((n, i) => n || (i && !findings.errors)) : [];
    return shown.length ? `calc(${18 + shown.length * 20 + (shown.length - 1) * 8}px + ${shown.join("").length}ch)` : "0";
  });
  // A narrow window drops the readout's items from the right, the reflections
  // first and Background next ("try b"). Measured as ink against room: each
  // item's box, laid out even while dropped, against the half's own width,
  // never `scrollWidth`, which equals `clientWidth` wherever overflow shows.
  $effect(() => {
    const r = reading, room = readoutRoom, el = readoutEl;
    if (!r || !el) return;
    untrack(() => {
      const widths = new Map<string, number>();
      for (const item of el.querySelectorAll<HTMLElement>(".ro")) {
        widths.set(item.dataset.id ?? "", item.getBoundingClientRect().width);
      }
      const gap = parseFloat(getComputedStyle(el).columnGap) || 0;
      const next = dropsFor(r.items.map((i) => i.id), widths, gap, room, r.dropOrder);
      if ([...next].join() !== [...readoutDrops].join()) readoutDrops = next;
    });
  });

  /** Rwp and GoF ride on the action bar only while the graphs are hidden ("try B"). */
  const barStats = $derived(!graphsUp && result
    ? { rwp: result.statistics?.rwp ?? null, gof: result.statistics?.gof ?? null,
        immature: Boolean(result.maturity?.immature) }
    : null);

  /** The recovery copy of the pending edits (WP-2209), as today's page keeps
   *  it: armed once the kept copy has been offered and answered, and handed
   *  every change of the Parameters panel's pending map. */
  const recoveryWriter = new RecoveryWriter(
    (path, at, draft) => api.putRecovery(path, at, draft));
  let offer = $state.raw<{ path: string; draft: Draft; savedUtc: string | null;
                           moved: boolean } | null>(null);
  $effect(() => {
    const path = project?.path ?? null;
    const draft = combine(counted,
                          { params: paramsPanel?.draft(),
                            interactive: interactivePanel?.draft(), plan: planPanel?.draft() ?? null,
                            text: textPanel?.draft() ?? null });
    const at = head;
    untrack(() => recoveryWriter.schedule(path, at, draft));
  });

  /** In auto an agent's proposal becomes current unless the server knows of
   *  unapplied edits, which it reads from the recovery copy. So the first edit
   *  is written at once there, and never waits its half second (WP-2392). */
  const edited = $derived(touched > 0);
  $effect(() => {
    if (edited && run?.agent?.mode === "auto") void recoveryWriter.flush();
  });

  /* ---- the window's undo (WP-2214 rows 117 and 236) ------------------- */

  /** One history for every edit in the window, in the order made (`undo.ts`).
   *  The Parameters panel's and the sliders' pending edits are watched through
   *  the drafts the recovery copy reads; the fitted range and the excluded
   *  regions are recorded by their verb; the Plan tab and the peak list keep
   *  their own stacks and say when they push. An applied edit is a history
   *  node, so its pending steps leave this history when Apply lands, and the
   *  head's move takes their place: ⌘Z then checks out the node it left, a
   *  run's or a merge's too (the maintainer's ruling (b) of 2026-12-17). The Text tab
   *  is a text field and keeps its editor's own undo, as every text field does. */
  let undoHistory = new WindowUndo();
  let undoTick = $state(0);
  /** Edits made in one turn of the event loop are one step: the action bar's
   *  Revert takes back every panel's edits at once, and ⌘Z brings them all. */
  let stepOpen = false;
  function openStep() {
    if (stepOpen) return;
    stepOpen = true;
    queueMicrotask(() => (stepOpen = false));
  }

  $effect(() => {
    const states: [string, unknown][] = [["params", paramsPanel?.draft() ?? null],
                                         ["interactive", interactivePanel?.draft() ?? null]];
    const mounted = !!paramsPanel && !!interactivePanel;
    untrack(() => {
      if (!mounted) return;
      const at = performance.now();
      let moved = false;
      for (const [owner, state] of states) {
        if (undoHistory.observe(owner, state, at, stepOpen)) {
          openStep();
          moved = true;
        }
      }
      if (moved) undoTick += 1;
    });
  });

  /** A stack owner pushed a step onto its own stack. */
  function undoEdited(owner: string) {
    undoHistory.edited(owner, stepOpen);
    openStep();
    undoTick += 1;
  }

  /** A panel's pending edits just applied and are history nodes now: their
   *  steps leave the window's history. What the panel still holds was edited
   *  while they were on their way, and is one step. The stream may not have
   *  reported the Apply's node yet, so then the document is asked for it. */
  async function settleUndo(owner: "params" | "interactive") {
    const panel = owner === "params" ? paramsPanel : interactivePanel;
    let node: string | null = null;
    if (panel?.draft()) node = await api.project().then((doc: any) => doc.head, () => null);
    undoHistory.applied(owner, panel?.draft() ?? null, performance.now(),
                        node === headWas?.head ? null : node);
    undoTick += 1;
  }

  /** Each move of the head, in the order made, is a step (`undo.ts`), except
   *  the one ⌘Z or ⇧⌘Z makes itself: `headWas` is the head last seen in the
   *  project last seen, and `headTo` the nodes a step checked out, which the
   *  run frame may report one at a time after the checkouts land. `jumpTo` is
   *  the node History last moved the head to: ⌘Z does not take that move back.
   *  A run is one step: the nodes its stages make while it is in flight are
   *  read as one move, when it ends.
   *
   *  An edit's answer names its node, which is recorded there (`headAt`), so
   *  two edits the page hears of at once are two steps, and a ⌘Z that waited
   *  for an edit finds its step (WP-2431). `headTo` holds each node recorded
   *  that way or checked out, in order, until the page's own head catches up.
   *  `headSeen` is that head, as last read here. */
  let headWas: { path: string; head: string } | null = null;
  let headSeen: string | null = null;
  let headTo: string[] = [];
  let jumpTo: string | null = null;
  /** The head is at `at`, moved by anything but ⌘Z's own step. */
  function headAt(at: string) {
    if (!headWas || headWas.head === at) return;
    undoHistory.moved(headWas.head, at, jumpTo === at);
    jumpTo = null;
    undoTick += 1;
    headWas = { ...headWas, head: at };
  }
  edits.onnode = (node) => {
    // an Apply and a run are one step each, read when they end. One still
    // waiting for this edit has not begun, and the edit is a step of its own
    if (writing || busy || headWas?.path !== project?.path || headWas?.head === node) return;
    headTo.push(node);
    headAt(node);
  };
  $effect(() => {
    const at = head, path = project?.path ?? null, running = underway;
    untrack(() => {
      if (!at || !path) {
        headWas = headSeen = null;
        headTo = [];
        return;
      }
      if (running && headWas?.path === path) return;
      if (!headWas || headWas.path !== path) {
        headWas = { path, head: at };
        headTo = [];
      } else if (at !== headSeen) {
        const known = at === headWas.head ? headTo.length - 1 : headTo.indexOf(at);
        if (known >= 0) headTo.splice(0, known + 1);
        else {
          headTo = [];
          headAt(at);
        }
      }
      headSeen = at;
    });
  });

  /** History moved the head from `from` to `node`: a jump, which ⌘Z does
   *  not take back. The run frame may have reported the move first, so the
   *  move is recorded already, and is marked; else it is still to come. A
   *  branch at the head moves nothing, and marks nothing. The step's regions,
   *  range and mode came back with it, and `said` is the line that names them
   *  (WP-1990): in the Console for good, in the status bar for a few seconds. */
  function historyMoved(node: string, from: string | null, said: string) {
    if (said) {
      say("comment", `# ${said}`);
      noteUndo(said);
    }
    if (from !== node) {
      if (headWas?.head === node) undoHistory.markJump(node);
      else {
        // recorded here: a node still in `headTo`, whose frame never came,
        // would have the page's own head read as a step already known
        jumpTo = node;
        headTo.push(node);
        headAt(node);
      }
    }
    return structureMoved();
  }

  /** The status bar's sentence when a step's checkout is refused, until the
   *  next step or a few seconds pass. */
  let undoNote = $state("");
  /** The status bar's run slot: a run in flight, then a note answering ⌘Z,
   *  then the Map's recompute count or a curve still to come, then what the
   *  last run did. */
  const runSlot = $derived((watching && undoNote) || runText || undoNote
    || (project ? recomputeText ?? (drawing ? DRAWING : "") : "")
    || (last?.text ?? ""));
  const lastShown = $derived(!!last && runSlot === last.text);
  let undoNoteTimer: ReturnType<typeof setTimeout> | undefined;
  function noteUndo(text: string) {
    undoNote = text;
    clearTimeout(undoNoteTimer);
    if (text) undoNoteTimer = setTimeout(() => (undoNote = ""), 5000);
  }

  /** Counts the times the presses still waiting were given up: a step was
   *  refused, so they would be too, or another project opened. */
  let givenUp = 0;
  /** An Apply in flight (`applyPending`). */
  let applying = $state(false);
  /** It has had its turn and is writing its nodes. */
  let writing = false;

  /** Check `node` out as ⌘Z's or ⇧⌘Z's step: the Console shows the call,
   *  and the head's move is this step's, never a new one. The range and the
   *  regions stay, since a change of one is a step of its own in this list;
   *  the Console sets them again after a `checkout` that would not. */
  async function checkoutStep(node: string): Promise<boolean> {
    // the step's own curve, where the Background graph has drawn it before
    backgroundPanel?.ahead(node);
    headTo.push(node);
    try {
      say("call", `ref.checkout(${JSON.stringify(node)})`);
      const out = await api.checkout(node, true);
      for (const line of out.kept ?? []) say("call", line);
      if (headWas && headWas.path === project?.path) headWas = { ...headWas, head: node };
      backgroundPanel?.arrived(node);
    } catch (error) {
      headTo = headTo.filter((n) => n !== node);
      backgroundPanel?.ahead(null);
      givenUp += 1; // the rest would be refused too
      noteUndo((error as Error).message);
      return false;
    }
    await structureMoved();
    return true;
  }

  /** A head step from the list, or, past the list, a walk back from the head. */
  async function nodeStep(back: boolean, step: { before: string; after: string; jump?: boolean } | null) {
    if (!project) return;
    try {
      const tree = await api.history();
      const nodes = tree.nodes ?? [];
      if (step && !back) {
        // ⇧⌘Z: forward again, only from where the step left the head
        if (tree.head === step.before) await checkoutStep(step.after);
        return;
      }
      // an Apply, a run or a merge: the head goes back to where it was
      if (step && !step.jump && tree.head === step.after && forward(nodes, step.before, step.after)) {
        if (await checkoutStep(step.before)) noteUndo("");
        return;
      }
      // a move made in History or elsewhere in the tree: the steps older
      // than it belong to where the head was, and the tree says where to go
      if (step) {
        undoHistory.forgetBehind();
        undoTick += 1;
      }
      const to = stepBack(nodes, tree.head);
      if (to && (await checkoutStep(to))) {
        undoHistory.walked(to, tree.head);
        undoTick += 1;
        noteUndo("");
      }
    } catch (error) {
      givenUp += 1;
      noteUndo((error as Error).message);
    }
  }

  /** The Peaks graph's steps (WP-2436): a window removed, and every pin let go. */
  const PEAK_STEPS = { "peaks.removed": true, "peaks.unpinned": true };

  /** Whether an owner can take a step now, back or forward. A pending edit
   *  waits for a run, as Apply does; the peak list's step waits for its
   *  workflow, which is where the list is drawn. */
  function canAct(owner: string, back: boolean): boolean {
    if (owner === HEAD) return !!project && !busy && !applying;
    if (owner === "params") return !!paramsPanel && !busy;
    if (owner === "interactive") return !!interactivePanel && !busy;
    if (owner === "protocol") return !!project && !busy;
    // a view's step needs its graph on screen and drawn, and can be taken during a run
    if (owner in PEAK_STEPS) return graphsUp && !!peaksGraph?.canTurn();
    if (owner === "plan") return !!planPanel && (back ? planPanel.canUndo() : planPanel.canRedo());
    if (owner === "peaks") {
      return wf === "index" && !!indexingPanel
        && (back ? indexingPanel.canUndo() : indexingPanel.canRedo());
    }
    return false;
  }

  /** The peak list's stack is the server's and outlives the page, so a step
   *  made before a reload is still the workflow's to take back. */
  const peaksFallback = (back: boolean) => wf === "index" && !!indexingPanel
    && (back ? indexingPanel.canUndo() : indexingPanel.canRedo());

  // past the list, ⌘Z still walks the tree from the head (`nodeStep`)
  const canUndo = $derived((void undoTick, undoHistory.canUndo((o) => canAct(o, true))
    || peaksFallback(true) || (!!project && !busy && !applying)));
  const canRedo = $derived((void undoTick, undoHistory.canRedo((o) => canAct(o, false)) || peaksFallback(false)));

  /** ⌘Z and ⇧⌘Z: the latest step any owner of which can act now, put back,
   *  its tab brought forward so what changed is on screen. A key `held` down
   *  steps as fast as the steps land, and stops when it is let go.
   *
   *  A press waits its turn behind every edit and step on its way (`edits.ts`),
   *  so it takes back the edit the person just made, wherever in the window it
   *  was made. Whether it can act is asked at its turn. A refused edit changed
   *  nothing, so the press that waited for it does nothing. */
  function undoWindow(back: boolean, held = false) {
    const waited = !edits.idle, given = givenUp;
    if (waited && held) return;
    void edits.turn(async () => {
      if (!waited) return stepWindow(back);
      if (given !== givenUp || !edits.landed) return;
      // the page may not have heard of the edit's node yet
      const at = await api.history().then((tree: any) => tree.head as string | null, () => null);
      if (at) edits.onnode(at);
      if (back ? canUndo : canRedo) await stepWindow(back);
    });
  }

  async function stepWindow(back: boolean): Promise<void> {
    // a run on its way: its start would move back under it
    if (applying || refining || asking) return;
    const turns = back ? undoHistory.undo((o) => canAct(o, true))
      : undoHistory.redo((o) => canAct(o, false));
    undoTick += 1;
    if (!turns) {
      if (peaksFallback(back)) await (back ? indexingPanel?.undo() : indexingPanel?.redo());
      else if (back) await nodeStep(true, null);
      return;
    }
    const moved = turns.find((t) => t.owner === HEAD);
    if (moved) {
      // a head step is its own step: `moved` never joins another
      await nodeStep(back, moved.state as { before: string; after: string; jump?: boolean });
      return;
    }
    for (const t of turns) {
      if (t.owner === "params") {
        if (t.state) paramsPanel?.restoreDraft(t.state as any);
        else paramsPanel?.revert();
        // a restored draft drops the edits on paths the rows no longer have;
        // read as an edit, that would push a step and loop ⌘Z on it forever
        undoHistory.settle("params", paramsPanel?.draft() ?? null);
      } else if (t.owner === "interactive") {
        if (t.state) interactivePanel?.restoreDraft(t.state as any);
        else interactivePanel?.revert();
      } else if (t.owner === "protocol") {
        void setProtocol(t.state as Record<string, unknown>, false);
      } else if (t.owner in PEAK_STEPS) {
        peaksGraph?.turn(t.owner, t.state);
      } else if (t.owner === "plan") {
        if (back) planPanel?.undo();
        else planPanel?.redo();
      } else if (t.owner === "peaks") {
        void (back ? indexingPanel?.undo() : indexingPanel?.redo());
      }
    }
    const tab = turns.map((t) => t.owner).find((o) => o === "params" || o === "interactive" || o === "plan");
    if (tab && wf === "refine") {
      openModel();
      modelTab = tab as ModelTab;
    }
  }

  /** The fitted range and the excluded regions, as one undo state. */
  function protocolState(doc: any) {
    return { two_theta_limits: doc?.doc?.two_theta_limits ?? null,
             excluded_regions: doc?.doc?.excluded_regions ?? [] };
  }

  function say(kind: LineKind, text: string, script?: string | null) {
    write(makeLine(kind, text, script));
  }

  /**
   * Start a run behind its call: the run's events fold under it. The call is
   * written before the request, since the stream can deliver the run's first
   * events before the route answers; a refused run takes it back, so neither
   * the Console nor the script holds a call that never ran.
   */
  async function startRun(body: any, text: string, script?: string | null) {
    const line = write({ ...makeLine("call", text, script), run: true });
    try {
      const ran: any = await starting(body.kind, body.ticked ? TICKED_STAGE : body.stage?.name ?? "",
                                      () => api.run(body));
      if (body.ticked) {
        const stages = body.staged !== false;
        runs(line, ran?.by_settings ? tickedCall(stages) : planScript(ran?.plan, stages),
             tickedCall(stages, !!ran?.by_settings));
      } else if (ran?.stage_call && line.script) runs(line, line.script, ran.stage_call);
    } catch (error) {
      lines = lines.filter((l) => l !== line);
      calls = calls.filter((l) => l !== line);
      throw error;
    }
  }

  /** Give a written call the runnable form only the route's answer names. */
  function runs(line: Line, script: string, text = line.text) {
    const ran = { ...line, script, text };
    lines = lines.map((l) => (l === line ? ran : l));
    calls = calls.map((l) => (l === line ? ran : l));
  }

  /**
   * The Report tab's Apply (WP-2247): the suggestion's stage, started by the
   * report route under the call the route said it would run, as `startRun`
   * writes a run's call before its request. The call's runnable form is the
   * stage the route ran, which only its answer names.
   */
  async function applySuggestion(kind: string, paths: string[], text: string): Promise<any> {
    // as `runStage`: a Refine still applying its edits has not started its
    // run yet, so `busy` alone would let this stage race it to the route
    if (refining || applying || busy || !project) return null;
    const line = write({ ...makeLine("call", text, serverScript(text)), run: true });
    try {
      const payload: any = await starting("stage", "", () => api.applyAction(kind, paths));
      const stage = payload?.applied?.stage;
      // the project's own verb, which the route ran: the suggestion's line
      // names a `data` nothing here binds
      if (stage) runs(line, stageScript(stage), payload.stage_call);
      return payload;
    } catch (error) {
      lines = lines.filter((l) => l !== line);
      calls = calls.filter((l) => l !== line);
      throw error;
    }
  }

  // the applied toast follows the head and the run while the Report tab is
  // unmounted too (`followApplied`)
  $effect(() => {
    const next = followApplied(applied, head, underway);
    if (next !== applied) applied = next;
  });

  /** The Report's regions and peaks frame a 2θ window on the Pattern graph,
   *  bringing the graph forward first: the request waits a tick so a graph
   *  mounted by the switch takes it as new (`Pattern.svelte`, `framed`). */
  async function frameWindow(lo: number, hi: number) {
    openGraphs();
    graphTab = "pattern";
    await tick();
    frameAt = { two_theta: (lo + hi) / 2, span: hi - lo, seq: (frameAt?.seq ?? 0) + 1 };
  }

  /** The graphs' pictures under File › Export (WP-2378, inventory rows 36 and
   *  79, the prototype's "Pattern plot (PNG)"). Each is saved by its graph's
   *  own writer, the one its context menu uses, so the item brings that graph
   *  forward first, as the Report frames a region (`frameWindow`). */
  const pictures = $derived<Picture[]>([
    { id: "pattern", label: "Pattern plot (PNG)" },
    { id: "structure", label: "Structure image (PNG)",
      disabled: noPhases || !graphTabs.some((t) => t.id === "structure"),
      title: noPhases ? "No phase to draw"
        : !graphTabs.some((t) => t.id === "structure") ? "The Structure graph is in the Refinement workflow"
        : undefined },
  ]);
  /** A request to save a graph's picture, with a count so the same request
   *  made twice saves twice; asked a tick after the graph is brought forward,
   *  so a graph mounted by the switch takes it as new. */
  let pictureAt = $state<{ seq: number } | null>(null);
  let structureSaveAt = $state<{ seq: number } | null>(null);
  async function savePicture(id: string) {
    if (id !== "pattern" && id !== "structure") return;
    openGraphs();
    graphTab = id;
    await tick();
    if (id === "pattern") pictureAt = { seq: (pictureAt?.seq ?? 0) + 1 };
    else structureSaveAt = { seq: (structureSaveAt?.seq ?? 0) + 1 };
  }

  /** The entry the lines written in this turn of the event loop share: one
   *  action's echoes land together, so they draw under one timestamp. */
  let entry = 0;
  let entryOpen = false;

  function write(line: Line): Line {
    if (line.kind !== "event") {
      if (!entryOpen) {
        entry += 1;
        entryOpen = true;
        queueMicrotask(() => (entryOpen = false));
      }
      line = { ...line, entry };
    }
    lines = pushLine(lines, line);
    if (repeated(line)) calls = [...calls, line];
    return line;
  }

  /** What the two shared panels write through (`console.ts:sharedSay`). */
  const sayShared = sharedSay(say);

  $effect(() => {
    applyTheme(theme, document.documentElement);
  });

  $effect(() => {
    applyDensity(density, document.documentElement);
    // the window's floor, which `main.ts` set first. Below `frameThreshold()` the
    // graph tabs are in the rail, so Reading's wider strip asks for no more
    document.getElementById("app")?.style.setProperty("--frame-min-width",
      `${Math.min(graphsMin, GRAPHS_MIN_BY_DENSITY.default)}px`);
  });

  async function chooseTheme(next: ThemeChoice) {
    themeChoice = next;
    try {
      await api.patchSettings({ theme: next });
    } catch {
      // the choice still holds for this page; the store answers next time
    }
  }

  async function chooseDensity(next: Density) {
    density = next;
    try {
      await api.patchSettings({ density: next });
    } catch {
      // as the theme: the choice holds for this page
    }
  }

  async function chooseNumbers(next: NumberFormat) {
    numberFormat.value = next;
    try {
      await api.patchSettings({ numbers: next });
    } catch {
      // as the theme: the choice holds for this page
    }
  }

  async function chooseHistoryView(next: HistoryView) {
    historyView = next;
    try {
      await api.patchSettings({ [HISTORY_VIEW_KEY]: next });
    } catch {
      // as the theme: the choice holds for this page
    }
  }

  async function chooseAgentView(next: boolean) {
    agentView = next;
    seen = null; // the effect tells the server again once it is on
    try {
      await api.patchSettings({ agent_view: next });
    } catch (error) {
      // unlike a theme, a choice the server did not take is not in force
      agentView = !next;
      say("refusal", `# the agent's view of your screen was not changed: ${(error as Error).message}`);
    }
  }

  async function loadResult() {
    result = await readResult();
    plotKey += 1;
  }

  /** The curve of a project that opened without it (its `drawing`): the server
   *  answers for the result once the curve is there (WP-2437). */
  async function drawLate() {
    const at = opens;
    drawing = true;
    const fit = await readResult();
    if (opens !== at) return;
    drawing = false;
    if (!project || !fit) return;
    drawnLate = fit.node_id ?? null;
    // a run or a tick since has shown it already
    if (result) return;
    result = fit;
    plotKey += 1;
  }

  /** The last fit, read but not yet published, so an open can publish it with
   *  the project it belongs to. */
  async function readResult(): Promise<any> {
    try {
      return (await api.result()).result;
    } catch {
      // no fit yet is an empty state; the graph says what it can draw
      return null;
    }
  }

  /**
   * The session's first entry, as the prototype opens it: the lines that bind
   * the names every later call uses, and where the project stands. The script
   * writes its own preamble, so these lines are marked and it skips them.
   * The output line reads as the prototype's: Rwp, the free count and the
   * history nodes. The free count is `GET /api/params`' `n_free`, the rows
   * whose vary flag is set, as the Parameters panel counts them; a plan's
   * stages replace those flags, so it is not what a Refine frees. An
   * unreadable table leaves it out. The count is read beside the result
   * (`freeCount`), so the open waits for neither in turn, and the lines are
   * written in one turn, so they share an entry.
   */
  async function freeCount(): Promise<number | null> {
    try {
      const n = (await api.params())?.n_free;
      return typeof n === "number" ? n : null;
    } catch {
      return null;
    }
  }

  function sayPreamble(free: number | null) {
    if (!project?.path) return;
    const path = project.path;
    const bind = (text: string) => write({ ...makeLine("call", text), preamble: true });
    bind("import rietx as rx");
    bind(`p = rx.Project.open(${JSON.stringify(path)}${watching ? ", read_only=True" : ""})`);
    bind("ref = p.refinement");
    const rwp = result?.statistics?.rwp;
    const nodes = project.n_nodes ?? 0;
    say("output", [typeof rwp === "number" ? `Rwp ${(rwp * 100).toFixed(2)} %` : null,
                   free === null ? null : `${free} free`,
                   `${nodes} history node${nodes === 1 ? "" : "s"}`]
      .filter(Boolean).join(", "));
  }

  async function loadProject() {
    try {
      project = await api.project();
      openOn(project);
      readLayout(project);
      if (project.record) return;  // a folder of runs: no model to read
      if (project.drawing) void drawLate();
      const [, free] = await Promise.all([project.drawing ? null : loadResult(), freeCount()]);
      sayPreamble(free);
      await offerRecovery();
    } catch (error) {
      project = null;
      if (error instanceof ApiError && error.code === "PROJECT_IN_USE")
        inUse = { facts: error.details[0], stopped: false };
      else if (!(error instanceof ApiError && error.code === "NO_PROJECT"))
        openError = (error as Error).message;
      await loadLists();
    }
  }

  /** The watched run brings its view: a series opens on its Run step, and
   *  any other fit on the model. The person's own choice holds until the next. */
  let viewedRun = "";
  $effect(() => {
    const now = watch?.run;
    const key = now && project ? `${now.id} ${now.kind}` : "";
    if (!key || key === viewedRun) return;
    untrack(() => {
      const first = !viewedRun;
      viewedRun = key;
      if (now!.kind === "series") {
        chooseWorkflow("series");
        chooseStep(2);
        graphTab = "pattern";
      } else if (wf !== "refine" || !first) {
        seriesMounted = false;
        if (wf !== "refine") chooseWorkflow("refine");
      }
    });
  });

  /** A project opens on the workflow it holds work for: one holding a series
   *  opens on Series (WP-2433; the maintainer, 2026-12-29: "The save series
   *  should open on series."), as choosing Series from the menu does. The next
   *  project without one goes back to the workflow the person was in, since
   *  Series was the last project's and not their choice. A watched run brings
   *  its own view, above. */
  let beforeSeries: WorkflowId | null = null;
  function openOn(doc: any) {
    if (watch?.run) return;
    if (doc?.has_series) {
      // from Series too, so the last project's step is not this one's; a
      // Series the person chose keeps no workflow to go back to
      const from = wf === "series" ? beforeSeries : wf;
      chooseWorkflow("series");
      beforeSeries = from;
    } else if (beforeSeries) {
      seriesMounted = false;
      chooseWorkflow(beforeSeries);
    }
  }

  /** The start screen's two lists; an unreadable one is empty, not an error. */
  async function loadLists() {
    try {
      recent = (await api.recent()).recent ?? [];
    } catch {
      recent = [];
    }
    try {
      examples = (await api.examples()).examples ?? [];
    } catch {
      examples = [];
    }
  }

  /** Every opener lands here. The panels keyed on `opens` start over by
   *  themselves; this resets what the frame holds for the project beside
   *  them, and reads the layout the project keeps (row 251). What it leaves
   *  is the session's on purpose: the theme, the panels' collapsed state, the
   *  tab and workflow choices (`openOn` says when the project's series counts
   *  for more), the refine choice, the Console. */
  async function opened(doc: any) {
    aimAt(doc);
    awaited = true; // New project comes straight here, with no `expectOpen`
    let fit: any;
    try {
      // after the edits are kept, so a pending value is saved for the project
      // it was typed in before its panel goes
      await leaveEdits();
      // the next project's fit is read before anything is published, so the
      // keyed graphs mount on it in the same flush and fetch their curves once
      fit = doc.drawing ? null : await readResult();
    } catch (error) {
      arrive();
      throw error;
    }
    // the script is this project's session: another project's calls are not
    calls = [];
    // nor is why its last Refine did not start
    notRun = "";
    // the peak list is the project's (`peaks.json`): another project's rows,
    // their chosen line and a frame request are not this one's
    peaksPayload = null;
    selectedPeak = null;
    hoveredPeak = null;
    frameAt = null;
    // another project's applied suggestion: its Undo names a node of that one
    applied = null;
    // the Fit and Index steps hand these up from panels `opens` starts over
    candidateLines = null;
    candidateHover = null;
    fitGroups = { groups: [], focused: null, total: 0 };
    protocolError = "";
    baseCurves = null;
    reading = null;
    // what the keyed panels hand up, which a fresh panel has not said yet
    pendingTouched = 0;
    pendingInvalid = "";
    pendingHolds = new Map();
    sliderTouched = 0;
    sliderValues = null;
    sliderPreview = null;
    sliderPreviewError = "";
    textPreview = null;
    textPreviewError = "";
    planEdited = false;
    textEdited = false;
    textWhy = "";
    // another project's series is not this one's (`GuiSession` drops it)
    seriesZoom = null;
    stripOpen = false;
    stripLead = "x";
    project = doc;
    maxed = false;
    openOn(doc);
    readLayout(doc);
    opens += 1;
    // another project's edits are not this one's to take back
    undoHistory = new WindowUndo();
    givenUp += 1;
    headTo = [];
    undoTick += 1;
    result = fit;
    plotKey += 1;
    drawing = false;
    drawnLate = null;
    if (doc.drawing) void drawLate();
    arrive();
    openError = "";
    newOpen = false;
    const free = await freeCount();
    sayPreamble(free);
    await offerRecovery();
  }

  /** Leave the open project's pending edits behind as its recovery copy, and
   *  clear them from the panels before `opens` starts them over (WP-2242), so
   *  the effect above never writes one project's edits under the next's path. */
  async function leaveEdits() {
    await recoveryWriter.flush();
    recoveryWriter.disarm();
    offer = null;
    paramsPanel?.revert();
    interactivePanel?.revert();
    planPanel?.leave();
    textPanel?.forget();
    // node ids repeat across projects (n0000, n0001, …), so a compared node
    // is cleared here, never by looking for its id in the next history
    compared = null;
    agentSaid = agentFit = agentSeen = viewed = seen = null;
  }

  /** Offer the open project's kept edits, or start keeping new ones. */
  async function offerRecovery() {
    const path = project?.path;
    if (!path || watching) return;
    recoveryWriter.disarm();
    let kept: any = null;
    try {
      kept = await api.recovery();
    } catch {
      // an unreadable copy is no copy
    }
    if (project?.path !== path) return;
    const draft = readDraft(kept?.draft);
    if (draft?.params || draft?.interactive || draft?.plan || draft?.text) {
      offer = { path, draft, savedUtc: kept.saved_utc ?? null,
                moved: !!kept.head && kept.head !== kept.head_now };
      return;
    }
    // nothing kept: a copy holding only the old page's Model arm reads as none
    recoveryWriter.arm(path, null);
  }

  function restoreKept() {
    const o = offer;
    if (!o) return;
    offer = null;
    if (o.draft.params) paramsPanel?.restoreDraft(o.draft.params);
    if (o.draft.interactive) interactivePanel?.restoreDraft(o.draft.interactive);
    if (o.draft.plan) planPanel?.restoreDraft(o.draft.plan);
    if (o.draft.text) textPanel?.restoreDraft(o.draft.text);
    recoveryWriter.arm(o.path, o.draft);
    // the edits are the model's, which only Refinement shows
    if (wf !== "refine") chooseWorkflow("refine");
    modelTab = o.draft.params ? "params" : o.draft.interactive ? "interactive"
      : o.draft.plan ? "plan" : "text";
    say("comment", restoredText(o.draft));
  }

  async function discardKept() {
    const o = offer;
    if (!o) return;
    offer = null;
    try {
      await api.putRecovery(o.path, null, null);
    } catch (error) {
      say("refusal", `refused: ${(error as Error).message}`);
      if (project?.path === o.path) {
        recoveryWriter.arm(o.path, o.draft);
        recoveryWriter.schedule(o.path, head, null);
      }
      return;
    }
    if (project?.path === o.path) recoveryWriter.arm(o.path, null);
  }

  /** Escape on the offer: kept on the server, offered at the next open. */
  function setAsideKept() {
    if (!offer) return;
    offer = null;
    say("comment", "# unapplied edits kept; offered again when the project next opens");
  }

  function pageHidden() {
    const unsent = recoveryWriter.takeUnsent();
    if (unsent) api.putRecoveryOnHide(unsent.project, unsent.head, unsent.draft);
    if (project?.path) void api.agentView(project.path, null);
  }

  /** A range or a region from the Pattern graph, persisted on the verb (WP-1033). */
  async function setProtocol(patch: Record<string, unknown>, record = true) {
    if (!project || busy) return;
    const before = protocolState(project);
    try {
      project = await api.patchProject(patch);
      if (record) {
        undoHistory.change("protocol", before, protocolState(project), performance.now(), stepOpen);
        openStep();
        undoTick += 1;
      }
      if ("two_theta_limits" in patch) {
        const limits = patch.two_theta_limits as number[] | null;
        say("call", `p.doc.two_theta_limits = ${limits ? `(${limits.join(", ")})` : "None"}`);
      }
      if ("excluded_regions" in patch)
        say("call", `p.set_excluded_regions(${py(patch.excluded_regions)})`);
      protocolError = "";
      // a step drawn over other channels than its fit's is drawn again on
      // these, which may be its own (WP-1990)
      if ("excluded_regions" in patch && result?.other_channels) await loadResult();
    } catch (error) {
      protocolError = (error as Error).message;
      say("refusal", `refused: ${(error as Error).message}`);
    }
  }

  /** Keep a view choice with the project, in `ProjectDoc.ui` (WP-1044: a
   *  `ui` key belongs to what it is about). A refusal, such as the 409 while a
   *  run is in flight, leaves the choice on screen and unkept. */
  async function saveUi(patch: Record<string, unknown>) {
    if (!project || watching) return;
    const path = project.path;
    try {
      const doc = await api.patchProject({ ui: patch });
      if (project?.path === path) project = doc;
      for (const [key, value] of Object.entries(patch))
        say("comment", `# view kept: ui[${py(key)}] = ${py(value)}`);
    } catch (error) {
      say("comment", `# not kept: ${(error as Error).message}`);
    }
  }

  /** A structural edit landed (a menu on a phase or an atom): the head moved,
   *  so the document (`n_phases`) and the curves are read again, as today's
   *  `App.svelte:moved` does. */
  async function structureMoved() {
    try {
      project = await api.project();
    } catch {
      // the panel reloads itself; the document answers next time
    }
    await loadResult();
  }

  /** The server's sentence once an edit left it no answer, while the page still
   *  draws the fit before the edit (`applyPending`): the File menu and the
   *  Report say it, so neither offers what the server would refuse. */
  let noAnswer = $state.raw<{ of: any; why: string } | null>(null);
  const outdated = $derived(noAnswer && result && noAnswer.of === result ? noAnswer.why : "");
  $effect(() => {
    const of = result;
    void head;
    if (!of || busy || watching) return;
    api.result().then(() => { if (noAnswer?.of === of) noAnswer = null; }, (error) => {
      if (error instanceof ApiError && error.empty)
        noAnswer = { of, why: error.message[0].toUpperCase() + error.message.slice(1) };
    });
  });

  /** The Text tab's edits are values, flags, settings and a plan, as the
   *  Parameters tab's are, so the curve stays as it does there. The document
   *  is read again: the text can set the mode, the range and the regions. */
  async function textApplied() {
    try {
      project = await api.project();
    } catch {
      // the panel reloads itself; the document answers next time
    }
    if (result?.other_channels) await loadResult();
  }

  /** Apply the pending edits. A refusal is drawn in the panel that made
   *  the edit, so a refused apply brings that tab, and the model panel,
   *  forward. The result is not refetched: a `set_values` keeps the last fit
   *  (today's `App.svelte:moved` says why). */
  let applyRun: Promise<boolean> = Promise.resolve(true);
  async function applyPending(): Promise<boolean> {
    // a second Apply or ⌘⏎ while one is in flight would find each panel
    // mid-apply, read that as a refusal and pull its tab forward. It waits, then
    // applies what is still pending: a press dropped there did nothing and said
    // nothing (WP-2378)
    while (applying) if (!(await applyRun)) return false;
    if (!touched) return true;
    if (busy || invalid) return false;
    applying = true;
    applyRun = edits.turn(() => asOneStep(applyAll).finally(() => (applying = false)));
    return applyRun;
  }

  /** Run an Apply's requests, whose nodes are one step for ⌘Z. */
  async function asOneStep(work: () => Promise<boolean>): Promise<boolean> {
    writing = true;
    try {
      return await work();
    } finally {
      writing = false;
    }
  }

  /** The Parameters edits, then the slider values, so a slider wins a path
   *  both panels touched; each panel's apply is its own node. */
  async function applyValues(): Promise<boolean> {
    for (const owner of ["params", "interactive"] as const) {
      const panel = owner === "params" ? paramsPanel : interactivePanel;
      if (!(await panel?.apply())) {
        modelTab = owner;
        openModel();
        return false;
      }
      await settleUndo(owner);
    }
    return true;
  }

  async function applyAll(): Promise<boolean> {
    if (!(await applyText()) || !(await applyValues())) return false;
    // the plan last: it moves no head, and a refused plan is drawn in its tab
    const planned = planPanel ? !!(await planPanel.save()) : true;
    if (!planned) {
      modelTab = "plan";
      openModel();
      return false;
    }
    return true;
  }

  /** The Text buffer first: it carries the revision it was typed against,
   *  and any other apply moves the head under it, which would leave it stale
   *  (WP-1013: no merge). A path both the text and Parameters change takes
   *  the Parameters value, applied after it. */
  async function applyText(): Promise<boolean> {
    if (!textPanel || !textEdited) return true;
    if (await textPanel.apply()) return true;
    modelTab = "text";
    openModel();
    return false;
  }

  /** ⌘⏎ inside the Text editor: the bar's Apply, under the bar's own rule. */
  function applyFromText() {
    if (touched && !busy && !invalid) void applyPending();
  }

  function revertPending() {
    textPanel?.revert();
    paramsPanel?.revert();
    interactivePanel?.revert();
    planPanel?.revert();
  }

  /** The Plan tab stored a plan: the document is read again, so the action
   *  bar's stage count names the plan the project now holds. */
  async function planSaved() {
    try {
      project = await api.project();
    } catch {
      // the bar's count catches up on the next read
    }
  }

  /** Whether another project was asked for while a run waited for its edits to
   *  apply. The run would go to that project, so it is dropped, and said. */
  function leftFor(path: string): boolean {
    if (!awaited && project?.path === path) return false;
    say("refusal", "not run: another project was opened before the edits had applied");
    return true;
  }

  /** The Plan tab's Run this stage and the `.` key: the stage as it stands on
   *  screen, from where the model stands. The Text, Parameters and slider
   *  edits waiting in the bar are applied first, as Refine applies them; the plan's
   *  own edit is not, since the stage runs as drawn either way. */
  async function runStage(stage: any, echo: string) {
    if (refining || busy || noPhases || invalid || !project) return;
    refining = true;
    const path = project.path;
    try {
      while (applying) if (!(await applyRun)) return;
      if (!(await asOneStep(async () => await applyText()
          && (!(pendingTouched + sliderTouched) || await applyValues())))) return;
      if (!edits.idle) await edits.settled();
      if (leftFor(path)) return;
      await startRun({ kind: "stage", stage }, echo, stageScript(stage));
    } catch (error) {
      say("refusal", `refused: ${(error as Error).message}`);
    } finally {
      refining = false;
    }
  }

  /** The action bar's two runs: apply the pending edits, then refine what is
   *  ticked, or run the project's plan. */
  async function refine(choice: RefineChoice = "ticked") {
    if (refining || busy || noPhases || invalid || !project) return;
    refining = true;
    const path = project.path;
    try {
      if (touched) {
        if (!(await applyPending())) return;
        if (leftFor(path)) return;
      }
      // an edit made just before the press, still on its way, is fitted too
      if (!edits.idle) await edits.settled();
      if (leftFor(path)) return;
      if (choice === "plan") await startRun({ kind: "fit" }, planCall(project));
      else await startRun(tickedRun(stagesOn), tickedCall(stagesOn), null);
    } catch (error) {
      notRun = `Not refined. ${(error as Error).message}`;
      say("refusal", `refused: ${(error as Error).message}`);
    } finally {
      refining = false;
    }
  }

  /** A refused open: in view above the lists, or as the dialog that offers
   *  the ways on where another program has the project. */
  function refusedOpen(error: unknown, from_list = false): string {
    const message = (error as Error).message;
    if (error instanceof ApiError && error.code === "PROJECT_IN_USE") {
      const facts: InUseFacts = error.details[0];
      inUse = { facts, stopped: stopped?.path === facts.path, from_list };
      openError = "";
    } else openError = message;
    return message;
  }

  async function open(path: string, how: OpenHow = {}): Promise<string> {
    // a write still on the timer lands first, for the project it was made in
    await recoveryWriter.flush();
    const refused = expectOpen();
    const answered = inUse;
    try {
      // opened() writes the session's first entry, the open among it
      const doc = await api.openProject(path, how);
      // the stream may have said since that the project is lost again: that
      // question is a new one, and this answer is not its
      if (inUse === answered) inUse = null;
      await opened(doc);
      return "";
    } catch (error) {
      refused();
      return refusedOpen(error, how.from_list);
    }
  }

  async function openExample(name: string, reset = false): Promise<string> {
    // a write still on the timer lands first: after a reset it would otherwise
    // re-create the copy the server has just discarded (WP-2209)
    await recoveryWriter.flush();
    const refused = expectOpen();
    try {
      const doc = reset ? await api.resetExample(name) : await api.openExample(name);
      await opened(doc);
      return "";
    } catch (error) {
      refused();
      return refusedOpen(error);
    }
  }

  /** The project bar (WP-2438). `barOpen` is the person's choice, kept with
   *  their settings, and it shows only where the bar can dock. `barHover` is
   *  the panel a resting pointer called up, and `barCalled` the one a click or
   *  the shortcut did in a window too narrow to dock it. Neither is kept. */
  let barOpen = $state(false);
  let barHover = $state(false);
  let barCalled = $state(false);
  let bar: ReturnType<typeof ProjectBar> | undefined = $state();
  let barButton: HTMLButtonElement | undefined = $state();
  let listing = $state.raw<ProjectListing | null>(null);
  let listError = $state("");
  /** the bar's rows that are unfolded, while this page lives */
  let unfolded = $state.raw<ReadonlySet<string>>(new Set());
  function fold(key: string, open: boolean) {
    const next = new Set(unfolded);
    if (open) next.add(key);
    else next.delete(key);
    unfolded = next;
  }
  /** A window on one watched project has no list to show (`gui/STYLE.md`). */
  const barThere = $derived(!watching || barOfRuns);
  const barNoun = $derived(barOfRuns ? "runs" : "projects");
  /** A watched folder has no model beside its graphs, but a series there has
   *  its table. */
  const barRoom = $derived(barDocks(windowWidth, graphsMin, !barOfRuns ? MODEL_DEFAULT : bare ? 0 : modelMin));
  const barLists = $derived(!!project && barThere);
  const barDocked = $derived(barLists && barOpen && barRoom);
  /** up until it is put away, where the pointer alone called up the other */
  const barKept = $derived(barDocked || (barLists && barCalled && !barRoom));
  const barUp = $derived(barKept || (barLists && barHover));
  // before the bar goes with the window's width: it floats on while a dialog of
  // its own is up or a project is opening, and else a keyboard on it goes to its
  // button
  $effect.pre(() => {
    const docks = barRoom;
    untrack(() => {
      const goes = docks ? barCalled && !barOpen : barOpen && !barCalled;
      const held = goes && !!bar?.asks();
      if (docks) {
        if (held) barHover = true;
        barCalled = false;
      } else if (held) barCalled = true;
      if (goes && !held && !barHover && document.activeElement?.closest?.("aside.bar")) barButton?.focus();
    });
  });

  let barTimer: ReturnType<typeof setTimeout> | undefined;
  /** The pointer is on the button or on the bar. Only a mouse hovers, and a
   *  pointer crossing the button on its way elsewhere opens nothing. */
  function overBar(event: PointerEvent) {
    if (event.pointerType !== "mouse") return;
    clearTimeout(barTimer);
    if (barUp || !project || layered || event.buttons) return;
    void loadProjects(); // on its way while the pointer rests
    barTimer = setTimeout(() => (barHover = true), TIP_DELAY_MS);
  }
  /** It left: a short grace covers the way from the button to the bar, and
   *  the bar stays while a menu or a dialog of its own is up. */
  function offBar() {
    clearTimeout(barTimer);
    if (!barHover) return;
    barTimer = setTimeout(() => {
      if (bar?.holds()) offBar();
      else closeBar(!!document.activeElement?.closest?.("aside.bar"));
    }, TIP_WARM_MS);
  }

  /** The button's click, or its key. Either keeps a bar the pointer floated.
   *  Where the bar cannot dock this is for the moment, and the person's choice
   *  stays as it was. From the keyboard the focus goes to the rows, and comes
   *  back. */
  function toggleBar(keyboard: boolean) {
    if (!project || !barThere) return;
    clearTimeout(barTimer);
    if (barKept) {
      if (barDocked) keepBar(false);
      return closeBar(keyboard || !!document.activeElement?.closest?.("aside.bar"));
    }
    barHover = false;
    if (barRoom) keepBar(true);
    else barCalled = true;
    if (keyboard) void tick().then(() => bar?.focus());
  }

  /** Put a floating bar away. */
  function closeBar(back: boolean) {
    clearTimeout(barTimer);
    barHover = barCalled = false;
    if (back) barButton?.focus();
  }

  function keepBar(next: boolean) {
    barOpen = next;
    // as the theme: the choice holds for this page where it cannot be kept
    api.patchSettings({ [PROJECT_BAR_KEY]: next }).catch(() => {});
  }

  /** Read the bar's list. Asked while an answer is on its way, it reads once
   *  more after that, so the last thing that changed is in it. */
  let listTag: string | null = null;
  /** the day the runs were last named on, since a run of today's goes by its
   *  time alone */
  let namedOn = "";
  let listAsked: "no" | "once" | "again" = "no";
  async function loadProjects() {
    if (listAsked !== "no") {
      listAsked = "again";
      return;
    }
    do {
      listAsked = "once";
      try {
        if (barOfRuns) {
          const answer = await api.watchRuns(listTag);
          const today = new Date().toDateString();
          if (answer) [listTag, runListing] = [answer.tag, answer.listing];
          else if (runListing && today !== namedOn) runListing = { ...runListing };
          namedOn = today;
        } else {
          const answer = await api.projects(listTag, filesAsked(unfolded));
          if (answer) [listTag, listing] = [answer.tag, answer.listing];
        }
        listError = "";
      } catch (error) {
        listError = (error as Error).message;
      }
    } while ((listAsked as string) === "again");
    listAsked = "no";
  }

  // while the bar shows: at once when this window did something, and every
  // two seconds for what other programs do
  // as text, so a frame that changes none of it asks for nothing
  const barMoved = $derived([opens, serverHead, run?.state, run?.run?.stage_index, freshRuns, shownRun].join(" "));
  $effect(() => {
    if (!barUp) return;
    void barMoved; void unfolded;
    untrack(() => void loadProjects());
  });
  $effect(() => {
    if (!barUp) return;
    const timer = setInterval(() => { if (!document.hidden) void loadProjects(); }, PROJECTS_POLL_MS);
    return () => clearInterval(timer);
  });

  const openListed = (path: string) => open(path, { from_list: true });

  async function removeRecent(path: string) {
    try {
      recent = (await api.removeRecent(path)).recent ?? [];
    } catch (error) {
      openError = (error as Error).message;
    }
  }

  async function leaveStopped() {
    try {
      await api.closeProject();
    } catch (error) {
      say("refusal", `refused: ${(error as Error).message}`);
      return;
    }
    inUse = null;
    await closed();
  }

  async function closed() {
    await leaveEdits();
    project = null;
    result = null;
    drawing = false;
    showBottom = false;
    maxed = false;
    barHover = barCalled = false; // a floating bar is for the moment
    await loadLists();
  }

  /** Bring the graphs or the model on screen. A maximised bottom panel over
   *  them is restored, as VS Code restores its panel when a file opens. */
  function openGraphs() {
    showGraphs = true;
    maxed = false;
    if (short) shortPick = "graphs";
  }

  function openModel() {
    showModel = true;
    maxed = false;
    if (short) shortPick = "model";
  }

  /** Graphs and model cannot both be hidden (`gui/STYLE.md` § Layout). In a
   *  window too short for both the two toggles are a switch: hiding one pane
   *  shows the other (WP-2409). */
  function toggleGraphs() {
    if (!project) return;
    if (filled) openGraphs();
    else if (short) {
      if (graphsUp) openModel();
      else openGraphs();
    } else if (showModel) showGraphs = !showGraphs;
  }

  function toggleModel() {
    if (!project) return;
    if (filled) openModel();
    else if (short) {
      if (modelUp) openGraphs();
      else openModel();
    } else if (showGraphs) showModel = !showModel;
  }

  function toggleMaxed() {
    if (!project) return;
    maxed = !filled;
    showBottom = true;
  }

  // the model's own dialogs (Instrument, Space group, Scans) are drawn inside
  // it, so a panel left maximised would come back over an open one and hide it,
  // still taking Esc. It opens at its own height under the dialog instead
  $effect(() => {
    if (filled && modelEl?.querySelector('[aria-modal="true"]')) maxed = false;
  });

  /** `/`: the Parameters tab's filter box, with the model shown and the tab
   *  chosen first, as today's page did (WP-2214 rows 83, 234). */
  async function focusParamFilter() {
    openModel();
    modelTab = "params";
    await tick();
    paramsPanel?.focusFilter();
  }

  /** `f` and `x`: the bulk verb on the filtered rows, with the model shown and
   *  the Parameters tab chosen first, so the rows it changes are on screen. */
  function bulkFromKey(vary: boolean) {
    openModel();
    modelTab = "params";
    void (vary ? paramsPanel?.freeSelection() : paramsPanel?.fixSelection());
  }

  function toggleBottom() {
    if (!project) return;
    showBottom = !showBottom;
  }

  /** The status bar's count of findings opens the Report tab, and closes the
   *  panel when the tab is already up, as VS Code's problem count does with
   *  its Problems panel (WP-2214 question 2). */
  function toggleReport() {
    toggleBottomTab("report");
  }

  /** A watched fit is another process's, and stopping it raises there, so the
   *  press asks first, as `rietx watch` does (WP-1405). */
  let stopAt = $state<MenuAt | null>(null);
  let stopButton: HTMLButtonElement | undefined = $state();
  /** the run the question is about: following can go on to another meanwhile */
  let stopOf: string | undefined;
  $effect(() => {
    void shownRun;
    stopAt = null;
  });
  function askStop() {
    if (!running || stopAt) return (stopAt = null);
    stopOf = watch?.run?.id;
    const r = stopButton!.getBoundingClientRect();
    stopAt = { x: r.left, y: r.top };
  }

  async function stop() {
    if (!running) return;
    try {
      // a run that ends at once is reported before this answers (`ended`)
      const at = ended;
      const answer = await (watching ? api.cancel(stopOf) : api.cancel());
      if (ended === at) run = answer;
    } catch (error) {
      say("refusal", `refused: ${(error as Error).message}`);
    }
  }

  /** What was last read, so a frame that changes none of it reads nothing. */
  let watchedAt = "";
  let watchedLog: string | null = null;
  /** The page's own first read is done. A frame before it waits for it. */
  let booted = false;
  const openedAt = Date.now();
  let catching = false;

  /** The latest frame of a watching window: the project appeared, the node on
   *  screen moved, or the other process wrote a step while an older one is
   *  shown. One read at a time, and the newest frame is read last. */
  async function catchUp() {
    if (!booted || catching) return;
    catching = true;
    try {
      for (;;) {
        const w = run?.watch, at = run?.head ?? null;
        const key = JSON.stringify([w?.log, at, w?.live_head, w?.n_nodes, w?.settings]);
        if (!w || w.waiting || key === watchedAt) return;
        watchedAt = key;
        if (!project) {
          await loadProject();
          if (!project) throw new Error(openError || "the project is not read yet");
        }
        // made again at this path: its node ids mean other nodes
        else if (w.log !== watchedLog) await opened(await api.project());
        else if (at !== project.head || w.n_nodes !== project.n_nodes
          || w.settings !== project.watch?.settings) {
          project = await api.project();
          await loadResult();
        }
        watchedLog = w.log;
      }
    } catch (error) {
      noteUndo((error as Error).message);
      // no frame need come after this one, so the read is tried again
      watchedAt = "";
      setTimeout(() => void catchUp(), 2000);
    } finally {
      catching = false;
    }
  }

  /** Show one step, or follow the newest again with null. */
  async function showStep(node: string | null) {
    try {
      project = await api.watchShow(node);
      if (node !== null) maxed = false;
      await loadResult();
    } catch (error) {
      noteUndo((error as Error).message);
    }
  }

  /** Show one run of the watched folder, or follow the newest again with null.
   *  The frame that follows brings its views (`catchUp`). The answer is the
   *  refusal's words, or "". */
  async function showRun(id: string | null): Promise<string> {
    try {
      await api.watchRun(id);
      return "";
    } catch (error) {
      return (error as Error).message;
    }
  }

  async function backToLive() {
    if (!watch?.folder) return showStep(null);
    const said = await showRun(null);
    if (said) noteUndo(said);
  }

  /** An editing window on a copy. The tab opens with the press, which a
   *  browser allows, and is sent to the copy once its server answers. */
  async function openCopy(): Promise<string> {
    const tab = window.open("about:blank", "_blank");
    try {
      const { url } = await api.watchCopy();
      if (!tab) return `The copy is open at ${url}`;
      tab.location.href = url;
      return "";
    } catch (error) {
      tab?.close();
      return (error as Error).message;
    }
  }

  function openWorkflows() {
    if (wfAt) return (wfAt = null);
    const r = wfButton!.getBoundingClientRect();
    wfAt = { x: r.left, y: r.bottom + 4 };
  }

  function chooseWorkflow(id: string) {
    maxed = false;
    wf = id as WorkflowId;
    beforeSeries = null;
    if (wf === "series") seriesMounted = true;
    if (!sized) modelWidth = opening(wf);
    chooseStep(0);
    // the tabs `graphTabs` shows for this workflow, so a tab only another
    // workflow lists (the series' Trends and Map) never stays chosen behind the strip
    const shown = graphTabs.map((t) => t.id);
    if (!shown.includes(graphTab)) graphTab = shown[0];
  }

  /** A step opens on its graph: the peak fits for Fit peaks, the pattern for
   *  the others (the prototype's, round 11). */
  function chooseStep(i: number) {
    step = i;
    const g = stepGraph(wf, i);
    if (g) graphTab = g;
  }

  /** The chosen row itself arrives through `bind:selected`. */
  function framePeak(row: PeakRow) {
    frameAt = { two_theta: row.two_theta, seq: (frameAt?.seq ?? 0) + 1 };
  }

  /** The palette's tab commands: the model's tabs show in the Refinement
   *  workflow only, so each waits for it, as the filter does. */
  function showModelTab(id: ModelTab) {
    openModel();
    modelTab = id;
  }

  function showGraphTab(id: GraphTab) {
    openGraphs();
    graphTab = id;
  }

  /** A second click on a picked icon hides its pane, and the other pane has
   *  the room, coming back if it was hidden: one always shows. */
  function hideGraphs() {
    openModel();
    if (!short) showGraphs = false;
  }

  function hideModel() {
    openGraphs();
    if (!short) showModel = false;
  }

  /** The tabs ⌃1 to ⌃9 pick, in the rail's order: the graphs, then the model.
   *  A workflow drawn in steps has only the graphs. */
  const placed = $derived<{ id: string; pick: () => void }[]>([
    ...graphTabs.map((t) => ({ id: t.id, pick: () => showGraphTab(t.id) })),
    ...(wfSteps || bare ? [] : modelTabs.map((t) => ({ id: t.id, pick: () => showModelTab(t.id) }))),
  ]);
  const placeKey = (id: string) => {
    const at = placed.findIndex((t) => t.id === id);
    return at < 0 ? "" : tabKeyText(at + 1);
  };

  /** A bottom tab by its key, which closes the panel when that tab is up, as
   *  the status bar's count does with the Report. */
  function toggleBottomTab(id: BottomTab) {
    if (!project) return;
    if (showBottom && bottomTab === id) {
      showBottom = false;
      return;
    }
    bottomTab = id;
    showBottom = true;
  }

  /** Both tab sets down the window's left edge while it is one column
   *  (WP-2410): `next/Rail.svelte`. A watched run's lone graph needs none, and
   *  a workflow drawn in steps keeps its step strip, so the rail has only the
   *  graphs. */
  const railed = $derived(stacked && !bare);
  const railGroups = $derived<RailGroup[]>([
    { label: "Graphs", noun: "graph", current: graphsUp ? graphTab : null,
      tabs: graphTabs.map((t) => ({ ...t, key: placeKey(t.id) })),
      onpick: (id) => showGraphTab(id as GraphTab), onhide: hideGraphs, help: graphHelp },
    ...(wfSteps ? [] : [{ label: "Model", noun: "tab", current: modelUp ? modelTab : null,
      tabs: modelTabs.map((t) => ({ ...t, key: placeKey(t.id),
        count: t.id === "history" ? agentSaid?.waiting.length : 0, live: t.id === "history" && agentHere })),
      onpick: (id: string) => showModelTab(id as ModelTab), onhide: hideModel, help: modelHelp }]),
  ]);

  /** The palette's Run indexing: the Index step's own verb, from wherever the
   *  window is, the workflow and the step brought up first. */
  async function runIndexing() {
    maxed = false;
    if (wf !== "index") chooseWorkflow("index");
    const at = (workflow("index").steps ?? []).findIndex((s) => s.name === "Index");
    chooseStep(at < 0 ? 0 : at);
    await tick();
    candidatesPanel?.index();
  }

  /** The palette's commands for one phase's space group each: the first
   *  GUI's "model" command became Edit the instrument… and Change space
   *  group… (WP-2214 row 242). With several phases each is named. */
  const spaceGroupCommands = $derived.by<Command[]>(() => {
    const names: string[] = paramsPanel?.phaseNames() ?? [];
    const wait = !project || wf !== "refine" || !!paramsPanel?.structureWait();
    return names.map((name, i): Command => ({
      id: `spacegroup:${i}`,
      label: names.length === 1 ? "Change space group…" : `Change space group of ${phasesNamed([name])}…`,
      echo: "ref.edit(structure=…)", disabled: wait,
      run: () => { showModelTab("params"); paramsPanel?.changeSpaceGroup(i); } }));
  });

  /** The menus' rows as commands (WP-2214 row 242): the File menu's always,
   *  and a graph's View and context menus while that graph is up, as VS Code
   *  lists an editor's commands while the editor is open. New project… is
   *  the frame's own command already. */
  const menuRowCommands = $derived<Command[]>([
    // those under Elsewhere are the File menu's Open recent
    ...menuCommands("Projects", (project && !watching ? listing?.projects ?? [] : [])
      .filter((r) => r.path !== project?.path && !r.missing)
      .map((r) => ({ id: r.path, label: `Open ${r.name}`, disabled: busy })), (path) => void openListed(path)),
    ...menuCommands("Runs", (barOfRuns ? runListing?.runs ?? [] : []).filter((r) => r.id !== watch?.run?.id)
      .map((r) => ({ id: r.id, label: `Show ${runNames.get(r.id)}` })), (id) => void showRun(id).then((said) => said && noteUndo(said))),
    ...menuCommands("File", fileMenuRef?.rows() ?? [], (id) => fileMenuRef?.runRow(id))
      .filter((c) => c.id !== "File:new"),
    ...(graphsUp && patternPanel ? menuCommands("Pattern graph", patternPanel.menuRows(),
                                    (id) => patternPanel?.runMenuRow(id)) : []),
    ...(graphsUp && peaksGraph ? menuCommands("Peaks graph", peaksGraph.menuRows(),
                                  (id) => peaksGraph?.runMenuRow(id)) : []),
    ...(graphsUp && structurePanel ? menuCommands("Structure graph", structurePanel.menuRows(),
                                      (id) => structurePanel?.runMenuRow(id)) : []),
    ...(paramsPanel ? menuCommands("Phase", paramsPanel.menuRows(), (id) => {
      showModelTab("params");
      paramsPanel?.runMenuRow(id);
    }, "ref.edit(structure=…)") : []),
    ...(paramsPanel ? menuCommands("Instrument", paramsPanel.instrumentMenuRows(), (id) => {
      showModelTab("params");
      void paramsPanel?.runInstrumentRow(id);
    }, "ref.edit(instrument=…)") : []),
    ...(historyPanel && !watching ? menuCommands("Agent", historyPanel.menuRows(), (id) => historyPanel?.runMenuRow(id)) : []),
  ]);

  // the File menu reads its recent list only on opening, so the palette asks
  // for it too, or its Open recent rows are empty until the menu has opened
  $effect(() => {
    if (paletteOpen) untrack(() => {
      void fileMenuRef?.loadRecent();
      if (project && barThere) void loadProjects();
    });
  });

  /** The stage `.` runs, for the palette's label. */
  const planStageName = $derived(planPanel?.selectedName() ?? "");

  /** Every command the frame has, each with its key and the Python it runs
   *  where it runs any (WP-2214 rows 241-242). Later pieces add theirs. */
  const commands = $derived<Command[]>([
    { id: "projects", label: `${barUp ? "Hide" : "Show"} the ${barNoun}`, echo: "",
      key: keyText("projects"), disabled: !project || !barThere, run: () => toggleBar(true) },
    { id: "graphs", label: graphsUp ? "Hide the graphs" : "Show the graphs", echo: "",
      key: keyText("graphs"), disabled: !project || !(showModel || filled), run: toggleGraphs },
    { id: "model", label: modelUp ? "Hide the model" : "Show the model", echo: "",
      key: keyText("model"), disabled: !project || !(showGraphs || filled), run: toggleModel },
    { id: "console", label: showBottom ? "Hide the console" : "Show the console", echo: "",
      key: keyText("console"), disabled: !project, run: toggleBottom },
    { id: "maximise", label: filled ? "Restore the bottom panel" : "Maximise the bottom panel",
      echo: "", disabled: !project, run: toggleMaxed },
    { id: "report", label: showBottom && bottomTab === "report" ? "Hide the report" : "Show the report",
      echo: "ref.report()", key: tabKeyText(2, true), disabled: !project, run: toggleReport },
    { id: "stop", label: "Stop the run", echo: "token.cancel()", key: keyText("stop"),
      disabled: !running, run: watching ? askStop : stop },
    { id: "refine", label: touched ? "Apply the edits and refine ticked" : TICKED.word,
      echo: tickedCall(stagesOn), key: keyText("refine"),
      disabled: !project || busy || noPhases || !!invalid, run: () => refine() },
    { id: "apply", label: "Apply the edits", echo: "ref.set_values(…)",
      disabled: !touched || busy || !!invalid, run: () => applyPending() },
    { id: "revert", label: "Revert the edits", echo: "",
      disabled: !touched, run: revertPending },
    { id: "stage", label: planStageName ? `Run the stage “${planStageName}”` : "Run this stage",
      echo: "ref.run_stage(Stage(…))", key: keyText("stage"),
      disabled: !project || busy || noPhases || !!invalid || !planStageName,
      run: () => planPanel?.runStage() },
    // the Parameters tab's filter and its bulk verbs (WP-2214 rows 83, 85,
    // 233, 234): `f` and `x` act only while a filter is typed, the only time
    // the tab draws them
    { id: "filter", label: "Filter the parameters", echo: "ref.parameters()", key: keyText("filter"),
      disabled: !project || wf !== "refine", run: focusParamFilter },
    { id: "free", label: "Free the filtered parameters", echo: "ref.set_vary(glob, True)", key: keyText("free"),
      disabled: !project || busy || wf !== "refine" || !paramsPanel?.bulkable(true),
      run: () => bulkFromKey(true) },
    { id: "fix", label: "Stop refining the filtered parameters", echo: "ref.set_vary(glob, None)", key: keyText("fix"),
      disabled: !project || busy || wf !== "refine" || !paramsPanel?.bulkable(false),
      run: () => bulkFromKey(false) },
    // every edit in the window, the plan's and the peaks' among them (rows 117, 236)
    { id: "undo", label: "Undo", echo: "", key: keyText("undo"), disabled: !canUndo,
      run: () => undoWindow(true) },
    { id: "redo", label: "Redo", echo: "", key: keyText("redo"),
      disabled: !canRedo, run: () => undoWindow(false) },
    { id: "plan", label: planName ? `${PLAN.word}: ${planName}` : PLAN.word, echo: planCall(project),
      disabled: !project || busy || noPhases || !!invalid, run: () => refine("plan") },
    ...graphTabs.map((t): Command => ({
      id: `graph:${t.id}`, label: `Show the ${t.label} graph`, echo: "", key: placeKey(t.id),
      disabled: !project, run: () => showGraphTab(t.id) })),
    ...modelTabs.map((t): Command => ({
      id: `model:${t.id}`, label: `Show the ${t.label} tab`, echo: "", key: placeKey(t.id),
      disabled: !project || (wf !== "refine" && t.id !== "history"),
      run: t.id === "history" ? openHistory : () => showModelTab(t.id) })),
    { id: "instrument", label: "Edit the instrument…", echo: "ref.edit(instrument=…)",
      disabled: !project || wf !== "refine" || !!paramsPanel?.structureWait(),
      run: () => { showModelTab("params"); paramsPanel?.openInstrument(); } },
    ...spaceGroupCommands,
    { id: "index", label: "Run indexing", echo: "rx.index_pattern(peaks, data=data, instrument=instrument)",
      disabled: !project || busy || (wf === "index" && !peaksPayload?.peaks?.some((p) => p.usable)),
      run: () => void runIndexing() },
    { id: "new", label: "New project…", echo: "rx.Project.create(…)", disabled: busy,
      run: () => (newOpen = true) },
    ...menuRowCommands,
    ...WORKFLOWS.map((w): Command => ({
      id: `wf:${w.id}`, label: `Workflow: ${menuLabel(w)}`, echo: "", disabled: !project,
      run: () => chooseWorkflow(w.id) })),
    { id: "settings", label: "Settings…", echo: "", key: keyText("settings"),
      run: () => (settingsOpen = true) },
    ...(["system", "light", "dark"] as const).map((t): Command => ({
      id: `theme:${t}`, label: `Theme: ${t === "system" ? "Match system" : t[0].toUpperCase() + t.slice(1)}`,
      echo: "", run: () => chooseTheme(t) })),
    { id: "palette", label: "Show all commands", echo: "", key: keyText("palette"),
      run: () => (paletteOpen = true) },
    { id: "keys", label: "Keyboard shortcuts", echo: "", key: "?", run: () => (keysOpen = true) },
  ]);
  /** What the palette and the key list offer: a watching window's looking only. */
  const offered = $derived(watching ? commands.filter((c) => looks(c.id) && (barOfRuns || c.id !== "projects")
    && !(record && /^(model|filter|report)/.test(c.id) && c.id !== "model")) : commands);

  /** A single letter and the palette command it runs (WP-2214 rows 231, 233,
   *  234). Pressed outside a text field only; `.` and `?` keep their own
   *  branches, since neither is a command's whole run. */
  const LETTER_KEYS: Record<string, string> = { r: "refine", "/": "filter", f: "free", x: "fix" };

  /** Whether a modal layer is up. A key never opens a second one over it:
   *  each layer takes Esc on the window, so two open at once close together. */
  const layered = $derived(!!inUse || settingsOpen || paletteOpen || keysOpen || newOpen || !!wfAt || !!offer);

  /** The frame's keys (WP-2214 rows 12, 228, 239, 240; WP-2410): ⌘B and ⌥⌘B
   *  the side panels, ⌃1 to ⌃9 the tabs, ⌘J the bottom panel, ⌘, Settings, ⌘K the palette, ⌘. stops a
   *  run, and `?` lists them. Ctrl elsewhere. Esc is each layer's own. */
  function keydown(event: KeyboardEvent) {
    if (event.key === "?" && isShortcutTarget(event)) {
      if (layered) return;
      event.preventDefault();
      keysOpen = true;
      return;
    }
    // ↑ ↓ move the series' selected pattern on every view (round 12, call 2)
    // never from inside an open menu (the Trends graph's Plot), whose rows
    // the arrows belong to
    const delta = wf === "series" && !layered && isShortcutTarget(event)
      && !(event.target as Element | null)?.closest?.(".rx-menu") ? arrowStep(event) : 0;
    if (delta) {
      event.preventDefault();
      seriesPanel?.move(delta, graphTab !== "pattern");
      return;
    }
    // `.` runs the Plan tab's selected stage (WP-2214 row 232)
    if (event.key === "." && !event.metaKey && !event.ctrlKey && !event.altKey
        && isShortcutTarget(event)) {
      if (layered || !project || busy || noPhases) return;
      event.preventDefault();
      planPanel?.runStage();
      return;
    }
    // the single-letter verbs (WP-2214 rows 231, 233, 234): `r` refines,
    // applying the edits first as ⌘Enter does; `/`, `f`, `x` are the
    // Parameters tab's, each the palette command of that key
    const letter = LETTER_KEYS[event.key];
    // an open menu or a panel's own dialog (Instrument, Scans, Space group)
    // owns its keys, and neither is in `layered`
    // with a modifier the key is the browser's (⌘R reload, ⌘F find, ⌘X cut)
    if (letter && !event.metaKey && !event.ctrlKey && !event.altKey && isShortcutTarget(event)) {
      const command = commands.find((c) => c.id === letter);
      const owned = (event.target as Element | null)?.closest?.(
        ".rx-menu, [role=menu], [role=dialog]");
      if (layered || owned || wf !== "refine" || !command || command.disabled) return;
      event.preventDefault();
      command.run();
      return;
    }
    // ⌘Z and ⇧⌘Z take back every edit in the window (rows 117, 236), except
    // in a text field or the Text editor, which keep their own undo, and
    // under a dialog, whose fields are the person's to undo
    const again = event.key.toLowerCase() === "y" && event.ctrlKey && !event.shiftKey && modifier() !== "⌘";
    if (holdsMod(event) && !event.altKey && (event.key.toLowerCase() === "z" || again)) {
      const target = event.target as HTMLElement | null;
      // a refine box or a slider keeps the focus after its edit and has no
      // undo of its own, so only a field that takes typing keeps the key
      const typed = target?.closest?.(
        "input:not([type=checkbox]):not([type=radio]):not([type=range]):not([type=button]), "
        + "textarea, select, .cm-editor, [role=dialog]");
      if (layered || target?.isContentEditable || typed) return;
      event.preventDefault();
      const back = !event.shiftKey && !again;
      // while an edit or a step is on its way the press waits its turn, and is
      // asked again there
      if (!edits.idle || (back ? canUndo : canRedo)) undoWindow(back, event.repeat);
      return;
    }
    // a tab by its place, from a text field too: the chord types nothing
    const tab = tabKeyOf(event);
    if (tab) {
      if (layered || !project || (event.target as Element | null)?.closest?.("[role=dialog]")) return;
      const at = tab.place - 1;
      const pick = tab.bottom ? bottomTabs[at] && (() => toggleBottomTab(bottomTabs[at].id)) : placed[at]?.pick;
      if (!pick) return;
      event.preventDefault();
      // a field gives its value up as it does to a click on the tab
      (document.activeElement as HTMLElement | null)?.blur?.();
      pick();
      return;
    }
    // ⇧⌘E the project bar, VS Code's key for its Explorer (WP-2438)
    if (holdsMod(event) && event.shiftKey && !event.altKey && event.key.toLowerCase() === "e") {
      event.preventDefault();
      if (!layered) toggleBar(true);
      return;
    }
    // ⌘B and ⌥⌘B; a Mac's ⌥B types ∫, so the second is read by its place
    if (holdsMod(event) && !event.shiftKey && !event.getModifierState?.("AltGraph")
        && (event.altKey ? event.code === "KeyB" : event.key.toLowerCase() === "b")) {
      event.preventDefault();
      if (!layered) (event.altKey ? toggleModel : toggleGraphs)();
      return;
    }
    if (!holdsMod(event) || event.altKey || event.shiftKey) return;
    if (event.key === "Enter") {
      // the Text editor's ⌘⏎ is its Apply (`lib/editor.ts`), never a Refine
      if (layered || (event.target as Element | null)?.closest?.(".cm-editor")) return;
      event.preventDefault();
      void refine();
      return;
    }
    const act: Record<string, () => void> = {
      j: toggleBottom,
      k: () => (paletteOpen || !layered) && (paletteOpen = !paletteOpen),
      ",": () => (settingsOpen || !layered) && (settingsOpen = !settingsOpen),
      ".": watching ? askStop : stop,
    };
    const fn = act[event.key.toLowerCase()];
    if (!fn) return;
    event.preventDefault();
    fn();
  }

  onMount(() => {
    const query = window.matchMedia?.("(prefers-color-scheme: dark)");
    systemDark = !!query?.matches;
    const listen = () => (systemDark = !!query?.matches);
    query?.addEventListener?.("change", listen);
    (async () => {
      try {
        const ui = (await api.settings()).ui;
        themeChoice = readChoice(ui?.theme);
        density = readDensity(ui?.density);
        numberFormat.value = readNumberFormat(ui?.numbers);
        agentView = readAgentView(ui?.agent_view);
        historyView = readHistoryView(ui?.[HISTORY_VIEW_KEY]);
        barOpen = readProjectBar(ui?.[PROJECT_BAR_KEY]);
      } catch {
        // an unreadable store is the default choice, not a boot failure
      }
      // neither is a reason to skip loading the project: a failure leaves the
      // About line empty and New project without its vocabularies
      try {
        version = await api.version();
      } catch {
        version = null;
      }
      try {
        capabilities = await api.capabilities();
      } catch {
        capabilities = null;
      }
      try {
        corpus = await api.help();
        docsUrl = (corpus as any)?.docs_url ?? null;
      } catch {
        docsUrl = null;
      }
      // before the project, so a window that watches never draws the start screen
      run = await api.runState();
      await loadProject();
      watchedLog = project?.watch?.log ?? null;
      booted = true;
      void catchUp();
    })();
    /** The run outcome this page has already reacted to; null until the first
     *  frame, so a reload does not reload for a run that ended before it. */
    let seen: string | null = null;
    const unfollow = follow(
      (event: EngineEvent) => {
        if (event.kind === "edit") {
          // the stream replays its ring to a new page; the project line has those
          if (event.t * 1000 >= openedAt) say("call", event.data.api_call, serverScript(event.data.api_call));
          return;
        }
        if (event.kind === "run") {
          write({ ...makeLine("comment", "# the other process started a fit", undefined, event.t), run: true });
          return;
        }
        write(eventLine(event));
        // another run of the folder, which the Console tells of and no panel shows
        if (event.run && event.run !== run?.watch?.run?.id) return;
        candidatesPanel?.event(event);
        seriesPanel?.event(event);
      },
      function onFrame(frame: RunState) {
        if (awaited && run && frame.project !== run.project) {
          keptFrame = () => onFrame(frame);
          return;
        }
        run = frame;
        if (frame.watch) return void catchUp();
        // a run just ended, keyed on its outcome rather than on having seen a
        // `running` frame: a stage that starts and ends between two frames
        // sends one idle frame with a new status (today's `App.svelte`)
        // two failures in a row make no node, and the elapsed time tells them apart
        const key = [frame.state, frame.run?.status, frame.run?.node_id, frame.run?.elapsed].join(":");
        if (seen !== null && key !== seen && frame.state === "idle" && frame.run?.status) {
          ended += 1;
          notRun = "";
          // how the fit ran, as `Refinement.summary()` prints it (WP-2227)
          const comment = howComment(frame);
          if (comment) say("comment", comment);
          candidatesPanel?.ran(frame.run?.kind ?? null);
          void loadResult();
          void api.project().then((doc) => {
            project = doc;
          }).catch(() => {});
        }
        seen = key;
      },
      { poll: (since) => api.events(since), onDropped: (n) => (dropped = n) },
    );
    return () => {
      unfollow();
      query?.removeEventListener?.("change", listen);
    };
  });
</script>

<svelte:window onkeydown={keydown} onpagehide={pageHidden} onfocus={() => (returns += 1)} bind:innerWidth={windowWidth} />
<svelte:document onvisibilitychange={() => { if (!document.hidden) returns += 1; }} />

<!-- stacked, the graphs' toggle draws the top half and the model's the bottom
     strip, as the prototype's do (round 11) -->
{#snippet sideIcon(side: "left" | "right" | "top" | "bottom", on: boolean)}
  <svg viewBox="0 0 16 16" aria-hidden="true">
    <rect x="1.5" y="2.5" width="13" height="11" rx="1.5" />
    {#if side === "top"}
      <rect class="fill" class:on x="2" y="3" width="12" height="5" /><path d="M1.5 8h13" />
    {:else if side === "left"}
      <rect class="fill" class:on x="2" y="3" width="4.5" height="10" /><path d="M6.5 2.5v11" />
    {:else if side === "right"}
      <rect class="fill" class:on x="9.5" y="3" width="4.5" height="10" /><path d="M9.5 2.5v11" />
    {:else}
      <rect class="fill" class:on x="2" y="9.5" width="12" height="3.5" /><path d="M1.5 9.5h13" />
    {/if}
  </svg>
{/snippet}

<!-- each tab set's `?`, on its strip or in the rail -->
{#snippet graphHelp()}
  {#if project}
    <HelpBox entry={GRAPH_HELP[graphTab]} {docsUrl} beside={railed}
      label="About the {GRAPH_TABS.find((t) => t.id === graphTab)?.label} graph" />
  {/if}
{/snippet}

{#snippet modelHelp()}
  {#if project}
    <HelpBox entry={MODEL_HELP[modelTab]} {docsUrl} beside={railed}
      label="About the {MODEL_TABS.find((t) => t.id === modelTab)?.label} tab" />
  {/if}
{/snippet}

<header class="topbar">
  {#if barThere}
    <!-- a click from the keyboard has no `detail` -->
    <button class="ib" bind:this={barButton} aria-pressed={barKept} disabled={!project}
      aria-label={`${barKept ? "Hide" : "Show"} the ${barNoun}`}
      title={tip(`${barKept ? "Hide" : "Show"} the ${barNoun}`, "projects")}
      data-hover-panel={project && !barKept ? "" : undefined}
      onpointerenter={overBar} onpointerleave={offBar}
      onclick={(e) => toggleBar(e.detail === 0)}><Icon name="projects" /></button>
  {/if}
  <button class="ib" aria-pressed={graphsUp} disabled={!project || bare || !(showModel || filled)}
    onclick={toggleGraphs} aria-label={graphsUp ? "Hide the graphs" : "Show the graphs"}
    title={tip(`${graphsUp ? "Hide" : "Show"} the graphs`, "graphs")}
    >{@render sideIcon(stacked ? "top" : "left", graphsUp)}</button>
  {#if watch}
    <WatchBar {watch} name={record ? shownName : projectStem(watch.path)} {wf} onworkflow={chooseWorkflow} shown={head} onlive={backToLive} oncopy={openCopy} />
  {:else}
  <button class="mbtn wf" bind:this={wfButton} aria-haspopup="menu" aria-expanded={!!wfAt}
    disabled={!project} onclick={openWorkflows} title="Change the workflow">
    {workflow(wf).name}<svg class="chev" viewBox="0 0 16 16" aria-hidden="true"
      ><path d="M4.5 6.25 8 9.75l3.5-3.5" /></svg></button>
  <span class="proj">
    <FileMenu bind:this={fileMenuRef} {project} {busy} hasResult={!!result} unfitted={result?.fitted === false} {outdated} unwritable={result?.unwritable} hasSeries={!!seriesTrends} say={sayShared} script={() => sessionScript(calls, project?.path ?? "")}
      onnew={() => (newOpen = true)} onopen={open}
      onproject={(doc) => (project = doc)} onclosed={closed}
      {pictures} onpicture={(id) => void savePicture(id)} />
  </span>
  <span class="gap"></span>
  {/if}
  <button class="ib" aria-label="Settings" title={tip(settingsOpen ? "Close the settings" : "Open the settings", "settings")}
    aria-haspopup="dialog" aria-expanded={settingsOpen}
    onclick={() => (settingsOpen = !settingsOpen)}>
    <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M6.61 3.51 6.95 1.89h2.1l.34 1.62.8.33 1.39-.9 1.48 1.48-.9 1.39.33.8 1.62.34v2.1l-1.62.34-.33.8.9 1.39-1.48 1.48-1.39-.9-.8.33-.34 1.62h-2.1l-.34-1.62-.8-.33-1.39.9-1.48-1.48.9-1.39-.33-.8-1.62-.34v-2.1l1.62-.34.33-.8-.9-1.39 1.48-1.48 1.39.9Z" /><circle cx="8" cy="8" r="2.1" /></svg>
  </button>
  <button class="ib" aria-pressed={modelUp} disabled={!project || bare || !(showGraphs || filled)}
    onclick={toggleModel} aria-label={modelUp ? "Hide the model" : "Show the model"}
    title={tip(`${modelUp ? "Hide" : "Show"} the model`, "model")}
    >{@render sideIcon(stacked ? "bottom" : "right", modelUp)}</button>
</header>

<div class="body" style:--project-bar="{PROJECT_BAR_WIDTH}px">
{#if barUp && barOfRuns}
  <ProjectBar bind:this={bar} runs={runListing} current={watch?.run?.id ?? null} docked={barDocked} failed={listError}
    following={watch?.following} onrun={showRun} onclose={closeBar} onenter={overBar} onleave={offBar} />
{:else if barUp}
  <ProjectBar bind:this={bar} {listing} current={project?.path ?? null} docked={barDocked} {busy} failed={listError}
    {unfolded} onfold={fold} onwork={openHistory}
    onopen={openListed} onnew={() => (newOpen = true)} onclose={closeBar} onsay={sayShared}
    onremove={async (path) => { await removeRecent(path); await loadProjects(); }}
    onenter={overBar} onleave={offBar} />
{/if}
<div class="main" bind:this={mainEl}>
  {#if !project && watch}
    <p class="waiting">{#if watch.unreadable}{watch.unreadable}{:else}Waiting for a {watch.folder ? "run in" : "project at"}
      <span class="mono">{watch.path}</span>{/if}</p>
  {:else if !project}
    <!-- with no project the start screen is the window (WP-2131), between the
         bars, which keep their shape so opening a project moves nothing -->
    <Start {recent} {examples} {busy} {docsUrl} error={openError}
      version={version?.package_version ?? ""}
      onnew={() => (newOpen = true)} onopen={open} onexample={openExample}
      onremove={removeRecent} />
  {:else}
  <div class="work" class:filled>
  {#if railed && !filled}<Rail groups={railGroups} />{/if}
  <div class="app" class:stacked class:filled bind:this={appEl} bind:clientHeight={appHeight}>
    {#if showGraphs || bare}
      <!-- a short window hides the pane it does not show and keeps it
           mounted, as a maximised bottom panel does, so a switch back brings
           the same view -->
      <section class="graphs" class:gone={shortShows === "model"} aria-label="Graphs" style:--graphs-min="{stacked ? 0 : graphsMin}px">
        {#if !railed}
        <div class="tabs" role="tablist" aria-label="Graphs" tabindex="-1" onkeydown={tabListKey} use:iconsWhereTheyFit>
          {#each graphTabs as t (t.id)}
            <button class="tab" role="tab" aria-selected={graphTab === t.id} disabled={!project}
              tabindex={tabStop(graphTab, t.id, graphTabs[0].id)}
              onclick={() => (graphTab = t.id)} title={withKey(`Show the ${t.label} graph`, placeKey(t.id))}><Icon name={t.id} />{t.label}</button>
          {/each}
          {@render graphHelp()}
        </div>
        {/if}
        <div class="pane">
          {#key opens}
          {#if graphTab === "pattern"}
            <!-- while Series is up the graph draws its selected member, not
                 the project's fit (WP-2243 task 5): no preview, no compared
                 node, and the sliders keep the project's curves -->
            <Pattern bind:this={patternPanel} result={seriesShown ? null : result} {plotKey} {theme} {protocol} {extent} {wavelengths} {busy}
              {protocolError} onprotocol={setProtocol} onreadout={(r) => (reading = r)}
              projectPath={project?.path ?? null} ui={project?.doc?.ui ?? null} onui={saveUi}
              preview={seriesShown ? null : previewAnswer} previewError={seriesShown ? "" : previewError}
              noAtoms={seriesShown ? [] : project?.without_atoms ?? []}
              oncurves={(c) => { if (!seriesShown) baseCurves = c; }}
              source={seriesShown?.source ?? null}
              zoom={seriesZoom} onzoom={seriesShown ? (z) => (seriesZoom = z) : null}
              nav={seriesShown ? { ...seriesShown, alone: bare, onstep: (d: number) => seriesPanel?.move(d) } : null}
              compared={seriesShown ? null : compared} live={seriesShown ? null : agentFit}
              onview={(range) => (viewed = range)} howText={howWords(result?.how, corpus)}
              peaksActive={wf === "index"} peaks={wf === "index" ? peaksPayload?.peaks ?? null : null}
              groups={wf === "index" ? peaksPayload?.groups ?? null : null}
              candidate={wf === "index" ? candidateLines : null}
              candidateHover={wf === "index" ? candidateHover : null}
              named={seriesShown ? null : drawnAs}
              onscreen={graphsUp} {pictureAt} onrefine={() => refine("plan")} refineDisabled={!project || busy || noPhases || !!invalid}
              bind:selectedPeak bind:hoveredPeak {frameAt}
              onpeakedit={(e) => indexingPanel?.edit(e) ?? Promise.resolve(false)}
              onpeakundo={() => {
                // the drag's own Esc takes its step back by itself
                undoHistory.dropLatest("peaks");
                undoTick += 1;
                return indexingPanel?.undo() ?? Promise.resolve(false);
              }} />
          {:else if graphTab === "peaks" && wf === "index"}
            <!-- while the peaks-and-indexing workflow is up, the Peaks graph
                 holds the picker's group fits (round 11, call 1) -->
            <PeakFits peaks={peaksPayload} {theme} {busy} groups={fitGroups.groups}
              focused={fitGroups.focused} total={fitGroups.total}
              onrefit={(g) => void indexingPanel?.refit(g)} />
          {:else if graphTab === "peaks"}
            <Peaks bind:this={peaksGraph} {plotKey} {theme} {overlays} preview={previewAnswer} {previewError} named={drawnAs}
              rwp={result?.statistics?.rwp ?? null} oncurves={(c) => (baseCurves = c)}
              view={peakView} onview={(v, acted) => {
                peakView = v;
                if (acted) pinsAt = { ...pinsAt, acted };
              }}
              onstep={(owner, before, after) => {
                undoHistory.aside(owner, before, after);
                undoTick += 1;
              }}
              ontakeback={(owner) => {
                const turn = undoHistory.takeAside(owner);
                undoTick += 1;
                if (turn) peaksGraph?.turn(turn.owner, turn.state);
              }}
              onforget={(owner) => {
                undoHistory.reset(owner);
                undoTick += 1;
              }} />
          {:else if graphTab === "background"}
            <Background bind:this={backgroundPanel} {head} {busy} {watching} step={olderStep} {theme} {say} protocol={protocolKey} holds={pendingHolds}
              onhold={(path, held, serverHeld) => paramsPanel?.setHold(path, held, serverHeld)}
              ondropped={(gone) => paramsPanel?.dropPending(gone)}
              onmoved={structureMoved} onundo={() => undoWindow(true)}
              onlead={(on) => (leading = on && project ? { path: project.path, head } : null)} onscreen={graphsUp} />
          {:else if graphTab === "structure"}
            <Structure bind:this={structurePanel} saveAt={structureSaveAt} {head} {busy} {theme} {say} step={olderStep}
              values={sliderValues}
              projectPath={project?.path ?? null} onreadout={(r) => (reading = r)} />
          {:else if graphTab === "trends" && wf === "series"}
            <SeriesTrends trends={seriesTrends} running={running && run?.run?.kind === "series"} filling={watching}
              {corpus} {theme} against={seriesAgainst} bind:hidden={trendsHidden}
              bind:joined={trendsJoined}
              onplot={(paths, on) => seriesPanel?.plot(paths, on)}
              onselect={(i) => seriesPanel?.select(i)} onstep={(d) => seriesPanel?.move(d, true)}
              onreadout={(r) => (reading = r)} {say} />
          {:else if graphTab === "map" && wf === "series"}
            <SeriesMap {theme} {busy} stamp={seriesStamp + (watch?.run?.landed ?? 0)} selected={seriesMark} bind:zoom={seriesZoom}
              against={seriesAgainst}
              onselect={(i) => seriesPanel?.select(i, "staged")}
              onrecompute={(t) => (recomputeText = t)}
              onreadout={(r) => (reading = r)} {say} />
          {:else}
            <p class="unbuilt">Not built yet.</p>
          {/if}
          {/key}
        </div>
        {#if wf === "series" && seriesTrends && SERIES_STRIP_TABS.includes(graphTab)}
          <!-- the strip under the series graphs (WP-2243 task 8, ruled B):
               mounted across Pattern, Trends and Map, so its lane and drawer keep -->
          <SeriesStrip trends={seriesTrends} bind:against={seriesAgainst} {corpus} {theme}
            bind:open={stripOpen} bind:lead={stripLead}
            onselect={(i) => seriesPanel?.select(i)}
            onreadout={(r) => (reading = r)} />
        {/if}
      </section>
    {/if}
    <!-- mounted while hidden, so hiding the model or choosing a workflow not
         built yet keeps the Parameters panel's pending edits (and the recovery
         copy the effect above writes from them) -->
      <section class="model" class:gone={(!showModel && !filled) || bare || shortShows === "graphs"} aria-label="Model"
        bind:this={modelEl} style:--model-min-h="{modelMinHeight}px"
        bind:offsetWidth={modelShown} bind:offsetHeight={modelShownHeight}
        style:flex={!graphsUp ? "1 1 auto"
          : stacked ? (modelHeight === null ? null
            : `0 1 min(${modelHeight}px, calc(100% - ${FRAME_MIN_HEIGHT}px))`)
          : `0 1 ${Math.max(modelWidth, modelMin)}px`}>
        {#if graphsUp && project}
          <!-- one grip, turned by the layout: along the model's left edge side
               by side, along its top edge stacked, as today's page turns its
               sash (WP-2123); each arrangement keeps its own size -->
          <Splitter size={stacked ? modelShownHeight : modelShown || modelWidth}
            grow={stacked ? "up" : "left"}
            min={stacked ? modelMinHeight : modelMin}
            keep={stacked ? FRAME_MIN_HEIGHT : graphsMin}
            extent={() => (stacked ? appEl?.clientHeight : appEl?.clientWidth) ?? 0}
            onsize={(size, done) => {
              if (stacked) modelHeight = size;
              else {
                modelWidth = size;
                sized = true;
                if (done) void saveUi({ [UI_MODEL_WIDTH]: size });
              }
            }}
            onreset={() => {
              if (stacked) modelHeight = null;
              else {
                sized = false;
                modelWidth = opening(wf);
                void saveUi({ [UI_MODEL_WIDTH]: null });
              }
            }}
            title="Drag to resize the panels; double-click resets them" />
        {/if}
        {#if wfSteps}
          <!-- the prototype's step strip (round 4, 2026-11-07; round 11): each
               step its number in a ring and its name, the current one raised,
               a › between them -->
          <nav class="steps" aria-label="Steps">
            <!-- a watched series has no first fit of its own to show -->
            {#each wfSteps.filter((_, i) => !watching || wf !== "series" || i !== 1) as s, k (s.name)}
              {@const i = wfSteps.indexOf(s)}
              {#if k}<span class="ar" aria-hidden="true">›</span>{/if}
              <button class="step" aria-current={step === i ? "step" : undefined}
                onclick={() => chooseStep(i)} title={`Go to step ${k + 1}, ${s.name}`}><b>{k + 1}</b><span class="sname">{s.name}</span></button>
            {/each}
            <span class="sright">
              {#if workflow(wf).loop}
                <button class="step loop" onclick={() => chooseStep(0)}
                  title={workflow(wf).loop}>↺ iterate</button>
              {/if}
              {#if WORKFLOW_HELP[wf]}
                <HelpBox entry={WORKFLOW_HELP[wf]!} {docsUrl}
                  label="About the {workflow(wf).name} workflow" />
              {/if}
            </span>
          </nav>
          {#if isNotBuilt(wf)}
            <div class="pane wfpane">
              <p class="box">{wfSteps[step].body}</p>
            </div>
          {/if}
        {:else if !railed}
          <div class="tabs" role="tablist" aria-label="Model" tabindex="-1" onkeydown={tabListKey} use:iconsWhereTheyFit>
            {#each modelTabs as t (t.id)}
              <button class="tab" role="tab" aria-selected={modelTab === t.id} disabled={!project}
                tabindex={tabStop(modelTab, t.id, modelTabs[0].id)}
                onclick={() => (modelTab = t.id)} title={withKey(`Show the ${t.label} tab${t.id === "history" ? agentWords : ""}`, placeKey(t.id))}><Icon name={t.id} />{t.label}{#if t.id === "history" && agentHere}<span
                  class="attached" role="img" aria-label="agent attached"></span>{#if agentSaid?.waiting.length}<span
                  class="count">{agentSaid.waiting.length}</span>{/if}{/if}</button>
            {/each}
            {@render modelHelp()}
          </div>
        {/if}
        <!-- each pane is the project's, so another project's open starts each
             over (`opens`); the Indexing list is mounted for the workflow's
             life, so a step switch keeps its filter and the chosen row -->
        {#key opens}
        {#if wf === "index"}
          <div class="pane wfsteps">
            <Indexing bind:this={indexingPanel} {step} steps={wfSteps ?? []} {busy} {corpus} {say}
              onedit={() => undoEdited("peaks")}
              bind:selected={selectedPeak} bind:hovered={hoveredPeak}
              onpeaks={(p) => (peaksPayload = p)} onframe={framePeak} onstep={chooseStep}
              onfitgroups={(groups, focused, total) => (fitGroups = { groups, focused, total })} />
            <Candidates bind:this={candidatesPanel} {step} {busy} {run} {capabilities} {corpus} {say}
              doc={project?.doc ?? null} nLines={peaksPayload?.peaks?.filter((p) => p.usable).length ?? 0}
              onstep={chooseStep} onproject={(doc) => (project = doc)}
              oncandidate={(c) => (candidateLines = c)} onhover={(c) => (candidateHover = c)}
              onadopted={() => { chooseWorkflow("refine"); void structureMoved(); }} />
          </div>
        {/if}
        {#if seriesMounted}
          {#key watch?.run?.id ?? project.path}
            <div class="pane wfsteps" class:gone={wf !== "series"}>
              <Series bind:this={seriesPanel} step={wf === "series" ? step : 0}
                steps={workflow("series").steps ?? []} {corpus} {busy} {watch} {run} {say}
                onstep={chooseStep} onrun={startRun} onstop={watching ? askStop : stop}
                onview={(v) => (seriesView = v)} ontrends={(t) => (seriesTrends = t)}
                ongraph={(g) => { if (graphTabs.some((t) => t.id === g)) graphTab = g; }}
                onstaged={() => (seriesStamp += 1)} onmark={(m) => (seriesMark = m)}
                onrefine={() => chooseWorkflow("refine")}
                onsavetable={() => fileMenuRef?.startExport("series_table")} />
            </div>
          {/key}
        {/if}
        {#if !record}
        <div class="pane" class:gone={!!wfSteps || modelTab !== "params"}>
          <Params bind:this={paramsPanel} head={answerAt} {busy} {busyWhy} {corpus} {say} onmoved={structureMoved}
            anodes={capabilities?.anodes ?? []}
            onpending={(n, why) => { pendingTouched = n; pendingInvalid = why; }}
            onticked={(n) => (ticked = n)}
            onholds={(h) => (pendingHolds = h)} onatomwidth={atomWidth} />
        </div>
        <!-- mounted while hidden too: its slider values are pending edits -->
        <div class="pane" class:gone={!!wfSteps || modelTab !== "interactive"}>
          <Interactive bind:this={interactivePanel} {head} {busy} {corpus} {say}
            context={rangeContext} anodes={capabilities?.anodes ?? []} {phaseNames}
            onpending={(n) => (sliderTouched = n)}
            onvalues={(v) => (sliderValues = v)}
            onpreview={(answer, why) => {
              sliderPreview = answer; sliderPreviewError = why;
              if (answer || why) previewFrom = "slider";
            }} />
        </div>
        <!-- mounted while hidden too: an edited plan is a pending edit -->
        <div class="pane" class:gone={!!wfSteps || modelTab !== "plan"}>
          <Plan bind:this={planPanel} mode={planMode(project?.method)} head={readAt} {busy} {busyWhy}
            onedit={() => undoEdited("plan")}
            noPhasesReason={blocked} {corpus} {phaseNames} {say} onrun={runStage}
            onpending={(edited) => (planEdited = edited)} onsaved={planSaved}
            onname={(name) => (planName = name)} />
        </div>
        <!-- mounted while hidden too: an edited buffer is a pending edit -->
        <div class="pane" class:gone={!!wfSteps || modelTab !== "text"}>
          <Text bind:this={textPanel} head={readAt} {busy} readonly={watching} {say} dark={theme === "dark"}
            active={!wfSteps && showModel && modelTab === "text"}
            name={project?.path ? projectStem(project.path) : "project"}
            onmoved={textApplied} onapply={applyFromText}
            onplanned={() => planPanel?.reread()}
            onpreview={(answer, why) => {
              textPreview = answer; textPreviewError = why;
              if (answer || why) previewFrom = "text";
            }}
            onpending={(edited, why) => { textEdited = edited; textWhy = why; }} />
        </div>
        {/if}
        {#if !record}
        <!-- mounted while hidden too: it follows the agent's fit for the graphs -->
        <div class="pane" class:gone={!!wfSteps || modelTab !== "history"}>
          <History bind:this={historyPanel} stamp={run?.agent?.n ?? 0} {head} {busy} applying={applying || refining} active={historyUp}
            view={historyView} onview={(v) => void chooseHistoryView(v)} {watch} onshow={(id) => void showStep(id)} {say}
            compared={compared?.id ?? null} oncompare={(c) => { compared = c; if (c) showCompared(); }} range={noteRange}
            onmoved={historyMoved} onanswered={() => void structureMoved()}
            onlive={(c) => (agentFit = c)} onagent={(a) => (agentSaid = a)} onout={(out) => (agentOut = out)} />
        </div>
        {/if}
        {/key}
        {#if !wfSteps && !watching}
          <ActionBar inStages={stagesOn} onstages={(on) => saveUi({ [STAGES_KEY]: on })} {planName} call={planCall(project)} refining={refineRuns} {ticked} {touched} {invalid}
            {busy} {blocked} stats={barStats} stages={project?.doc?.plan?.stages?.length ?? null} onapply={() => applyPending()}
            onrevert={revertPending} onrefine={refine} planMenu={!!planAt}
            onplanmenu={(at, anchor) => {
              if (planAt) return (planAt = null);
              planPanel?.rereadChoices();
              planAt = { at, anchor };
            }} />
        {/if}
      </section>
  </div>
  </div>

  {/if}
  {#if project && showBottom}
    <section class="bottom" class:filled aria-label="Console and report"
      style:--bottom-min="{BOTTOM_MIN}px" style:flex={filled ? "1 1 0px" : `0 0 ${bottomHeight}px`}>
      {#if !filled}
      <Splitter size={bottomHeight} grow="up" min={BOTTOM_MIN} keep={240}
        extent={() => mainEl?.clientHeight ?? 0}
        onsize={(size, done) => {
          bottomHeight = size;
          if (done) void saveUi({ [UI_BOTTOM_HEIGHT]: size });
        }}
        onreset={() => {
          bottomHeight = BOTTOM_DEFAULT;
          void saveUi({ [UI_BOTTOM_HEIGHT]: null });
        }}
        title="Drag to resize the console; double-click resets it" />
      {/if}
      <!-- a double click on the row's empty part maximises too, as on a
           JetBrains tool window's header; a tab's own click only picks it -->
      <div class="tabs" role="tablist" tabindex="-1" aria-label="Console and report"
        onkeydown={tabListKey}
        ondblclick={(e) => { if (e.target === e.currentTarget) toggleMaxed(); }}>
        {#each bottomTabs as t, i (t.id)}
          <button class="tab" role="tab" aria-selected={bottomTab === t.id}
            tabindex={tabStop(bottomTab, t.id, bottomTabs[0].id)}
            onclick={() => (bottomTab = t.id)} title={withKey(`Show the ${t.label} tab`, tabKeyText(i + 1, true))}>{t.label}</button>
        {/each}
        <span class="hright">
        {#if bottomTab === "report"}
          <HelpBox entry={REPORT_HELP} {docsUrl} label="About the Report tab" />
        {/if}
          <!-- last, so it holds one place whichever tab shows -->
          <button class="ib" onclick={toggleMaxed}
            aria-label={filled ? "Restore the panel" : "Maximise the panel"}
            title={filled ? "Restore the panel to its size" : "Maximise the panel"}>
            <svg viewBox="0 0 16 16" aria-hidden="true">{#if filled}<path
              d="M6.5 2.5v4h-4M9.5 2.5v4h4M6.5 13.5v-4h-4M9.5 13.5v-4h4" />{:else}<path
              d="M2.5 6V2.5H6M10 2.5h3.5V6M2.5 10v3.5H6M10 13.5h3.5V10" />{/if}</svg></button>
        </span>
      </div>
      <div class="pane" class:gone={bottomTab !== "console"}>
        <Console {lines} {dropped} shown={bottomTab === "console"} />
      </div>
      {#if !record}
      <div class="pane" class:gone={bottomTab !== "report"}>
        <!-- keyed on the project: a head id names a node of one project only -->
        {#key opens}
          <Report head={answerAt} {busy} applying={applying || refining} {watching} {say} bind:applied shown={bottomTab === "report"}
            chi2={result?.statistics?.chi2 ?? null} diagnostics={result?.diagnostics ?? []}
            channels={result?.other_channels ? JSON.stringify(project?.doc?.excluded_regions ?? []) : null}
            read={readDiags} {outdated} onapply={applySuggestion} onframe={frameWindow} onmoved={structureMoved} />
        {/key}
      </div>
      {/if}
    </section>
  {/if}
</div>
</div>

<footer class="statusbar">
  <button class="ib console" aria-pressed={project && showBottom} disabled={!project}
    onclick={toggleBottom} aria-label={showBottom ? "Hide the console" : "Show the console"}
    title={toggleTitle(!!project, showBottom)}><Icon name="console" /></button>
  <span class="run" class:bad={(lastShown && last?.failed) || (runText && ((watching && undoNote) || wentWrong(watch)))} role="status"
    title={[runSlot, lastShown ? last?.detail : ""].filter(Boolean).join("\n")}>{runSlot}</span>
  <!-- the slot is kept while no run is in flight, so Stop appearing moves nothing -->
  <span class="stopslot">
    <button class="ghost" class:gone={!running} disabled={!running} bind:this={stopButton}
      onclick={watching ? askStop : stop} title={tip("Stop the run", "stop")}>Stop</button>
  </span>
  {#if project && stopped}
    <button class="ib words lost" onclick={() => (inUse = { facts: stopped, stopped: true })} title="See why the project is not being saved"
      >Not saving</button>
  {/if}
  {#if agentNote}
    <button class="ib words offered" onclick={() => void showOffer()}
      title={`${agentNote}\n${agentHidden ? "Show the proposal" : "Show the History tab"}`}
      ><span role="status">{agentNote}</span></button>
  {/if}
  {#if agentSees}
    <!-- a press here takes no focus, which an atom row holds while selected -->
    <span class="sees">
      <button class="ib words" onmousedown={(e) => e.preventDefault()} onclick={() => (settingsOpen = true)}
        title={`${agentSees}\nOpen the settings`}><span>{agentSees}</span></button>
      {#if seen && choseSomething(seen)}
        <button class="ib" aria-label="Withhold from the agent" onmousedown={(e) => e.preventDefault()}
          onclick={() => project && void tellView(project.path, onScreen, true)}
          title="Withhold this from the agent until you select something else">×</button>
      {/if}
    </span>
  {/if}
  <span class="right" role="status" bind:this={readoutEl} bind:clientWidth={readoutRoom} style:min-width={findingsRoom}>
    {#if reading}
      {#each reading.items as it (it.id)}
        <span class="ro" class:dropped={readoutDrops.has(it.id)} data-id={it.id}><span
          class="k">{it.label}</span><span class="v" class:left={it.left}
          style:min-width="{it.slot}ch">{it.value}</span></span>
      {/each}
    {:else if findings}
      <!-- a symbol and a count for each level, as VS Code's problems count, so
           a narrow bar holds it whole; the words are its name and its tooltip -->
      <button class="ib words findings" aria-pressed={showBottom && bottomTab === "report"}
        aria-label={findingsText} onclick={toggleReport}
        title={`${findingsText}\n${showBottom && bottomTab === "report" ? "Hide the report" : "Show the report"}`}
        >{#if findings.errors}<span class="level bad"><Icon name="error" /><b>{findings.errors}</b></span>{/if}{#if findings.warnings || !findings.errors}<span
          class="level" class:warn={findings.warnings}><Icon name="warning" /><b>{findings.warnings}</b></span>{/if}</button>
    {/if}
  </span>
</footer>

{#if wfAt}
  <Menu at={wfAt} label="Workflows" anchor={wfButton}
    items={WORKFLOWS.map((w) => ({ id: w.id, label: menuLabel(w), checked: w.id === wf, radio: true }))}
    onchoose={chooseWorkflow} onclose={() => (wfAt = null)} />
{/if}

{#if planAt && !busy}
  <Menu at={planAt.at} label="Plan" anchor={planAt.anchor} onclose={() => (planAt = null)}
    items={[...(planPanel?.planChoices() ?? []), "-", { id: EDIT_PLAN, label: "Edit this plan…", title: "Show its stages in the Plan tab" }]}
    onchoose={(id) => void choosePlan(id)} />
{/if}

{#if stopAt && running}
  <Menu at={stopAt} label="Stop the run" anchor={stopButton} onclose={() => (stopAt = null)}
    items={[watch?.run?.kind === "series"
      ? { id: "stop", label: "Stop the other process's series",
          title: "Its series returns the patterns that have landed" }
      : { id: "stop", label: "Stop the other process's fit",
          title: "Its fit raises RefinementCancelled and keeps the stages it finished" }]}
    onchoose={() => void stop()} />
{/if}

{#if newOpen}
  <NewProject {capabilities} {corpus} {busy} say={sayShared} onclose={() => (newOpen = false)} onopened={opened} />
{/if}

{#if paletteOpen}
  <Palette commands={offered} onclose={() => (paletteOpen = false)} />
{/if}

{#if keysOpen}
  <Keys commands={offered} onclose={() => (keysOpen = false)} />
{/if}

{#if offer}
  <Recovery draft={offer.draft} savedUtc={offer.savedUtc} moved={offer.moved}
    onrestore={restoreKept} ondiscard={discardKept} onlater={setAsideKept} />
{/if}

{#if inUse}
  <InUse facts={inUse.facts} stopped={inUse.stopped}
    onopen={(how) => open(inUse!.facts.path, { ...how, from_list: inUse!.from_list })} onclose={() => (inUse = null)}
    onleave={leaveStopped} />
{/if}

{#if settingsOpen}
  <Settings choice={themeChoice} onchoose={chooseTheme}
    {density} ondensity={chooseDensity} numbers={numberFormat.value} onnumbers={chooseNumbers}
    agentView={agentView === true} onagentview={chooseAgentView}
    version={version?.package_version ?? ""} onclose={() => (settingsOpen = false)} />
{/if}

<HelpPopover host={help} {corpus} />
<Tooltip />

<style>
  .topbar,
  .statusbar {
    flex: none;
    display: flex;
    align-items: center;
    gap: 6px;
    padding: 0 8px;
    background: var(--bar);
  }

  /* a pixel above for the rule below (`next.css`, `.tabs`) */
  .topbar {
    height: var(--frame-h);
    padding-top: 1px;
    border-bottom: 1px solid var(--line);
  }

  .waiting {
    margin: auto;
    padding: 16px;
    color: var(--muted);
  }

  .statusbar {
    height: var(--status-h);
    color: var(--muted);
  }

  .gap {
    flex: 1 1 auto;
  }

  .proj {
    display: inline-flex;
    min-width: 0;
  }

  /* it draws the rule over the status bar, so the bar's whole height is its
     buttons' to take a click on (`next.css`, WP-2387) */
  .body {
    position: relative;
    flex: 1 1 auto;
    min-height: 0;
    border-bottom: 1px solid var(--line);
    display: flex;
  }

  /* beside the project bar while that is docked (WP-2438) */
  .main {
    flex: 1 1 0;
    min-width: 0;
    display: flex;
    flex-direction: column;
  }

  /* the rail, while there is one, beside the panels */
  .work {
    flex: 1 1 auto;
    min-height: 0;
    display: flex;
  }

  .app {
    flex: 1 1 auto;
    min-width: 0;
    min-height: 0;
    display: flex;
  }

  /* The graphs never get narrower than their tab strip's words and `?` box:
     the model gives the width up first (its basis shrinks, below), so a
     narrow window keeps every graph tab on the strip (WP-2231). The pane under
     the strip adds nothing to that floor, since a plot's canvas is as wide as
     it was last drawn. */
  .graphs {
    flex: 1 1 0;
    /* the strip's words, which its icons give way to (`lib/tabstrip.ts`) */
    min-width: var(--graphs-min);
    display: flex;
    flex-direction: column;
    /* the page ground, as the prototype's columns: the plot is a panel-ground card on it */
    background: var(--bg);
  }

  .model {
    position: relative;
    min-width: 0;
    display: flex;
    flex-direction: column;
    background: var(--bg);
  }

  .graphs > .pane {
    contain: inline-size;
  }

  .graphs + .model {
    border-left: 1px solid var(--line);
  }

  /* One column below `frameThreshold()` (WP-2214 row 250): the graphs above
     the model, the grip along the model's top edge, half and half until a
     drag says otherwise, as the prototype and today's page stack. */
  /* each panel keeps its strips whole, and what a short window cannot hold
     scrolls here: the action bar was drawn over the bottom panel (WP-2387) */
  .app.stacked {
    flex-direction: column;
    overflow: hidden auto;
  }

  .app.stacked > .graphs {
    min-height: var(--tab-h);
  }

  /* a stated minimum, since a column flex item's automatic one is its
     content's height, which let today's page's panel column take the whole
     window (WP-2123): `MODEL_MIN_HEIGHT_BY_DENSITY` (`lib/resize.ts`), what
     the History tab keeps whole. Under the two floors' sum one pane shows */
  .app.stacked > .model {
    flex: 0 0 50%;
    min-height: var(--model-min-h);
  }

  .app.stacked > .graphs + .model {
    border-left: 0;
    border-top: 1px solid var(--line);
  }

  /* the graphs a short window hides stay mounted, and the model under the top
     bar draws no second rule */
  .app.stacked > .graphs.gone + .model {
    border-top: 0;
  }

  /* under a maximised bottom panel only the action bar is left, at the
     window's foot, where it stands while the panel is hidden. The rest stays
     mounted, so a restore brings back the same view */
  .work.filled {
    order: 1;
    flex: none;
  }

  .app.filled > .graphs,
  .app.filled > .model > :global(:not(.actions)) {
    display: none;
  }

  .app.filled > .model,
  .app.filled > .graphs + .model {
    min-height: 0;
    border: 0;
  }

  /* with Rwp and GoF on it, the bar's button group is wider than a narrow
     window, and Refine ran past the edge: the group wraps instead */
  .model > :global(.actions > .go) {
    flex-wrap: wrap;
    justify-content: flex-end;
  }

  .bottom {
    position: relative;
    display: flex;
    flex-direction: column;
    min-height: var(--bottom-min);
    max-height: max(var(--bottom-min), calc(100vh - 300px));
    border-top: 1px solid var(--line);
    background: var(--panel);
  }

  .bottom.filled {
    min-height: 0;
    max-height: none;
    border-top: 0;
  }

  .pane {
    flex: 1 1 auto;
    min-height: 0;
    display: flex;
    flex-direction: column;
    overflow: auto;
  }

  .gone {
    display: none;
  }

  /* History's mark while an agent is attached, and the count of its offers
     that wait, both in the muted register */
  .attached {
    display: inline-block;
    width: 6px;
    height: 6px;
    margin-left: 6px;
    border-radius: 50%;
    background: var(--muted);
    vertical-align: 2px;
  }

  .count {
    margin-left: 6px;
    color: var(--muted);
  }

  /* the ? box and the maximise button, at the strip's right */
  .hright {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-left: auto;
  }

  .wfpane {
    padding: 16px;
  }

  /* the steps hold their own scroll and their foot */
  .wfsteps {
    overflow: hidden;
  }

  .box {
    margin: 0;
    padding: 12px 14px;
    border: 1px dashed var(--line-strong);
    border-radius: 6px;
    color: var(--muted);
  }

  /* at most half the bar: the readout on the right keeps its room. It shortens
     before the agent's words do, which wait on the person (WP-2410) */
  .run {
    flex: 0 1000 auto;
    min-width: 0;
    max-width: 50%;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
    color: var(--fg);
  }

  .run.bad {
    color: var(--bad);
  }

  /* a state, so the warning ink (gui/STYLE.md) */
  .lost {
    flex: none;
    color: var(--warn);
  }

  .stopslot button.gone {
    display: inline-block;
    visibility: hidden;
  }

  .unbuilt {
    margin: 16px;
    color: var(--muted);
  }

  /* the right half: the findings count at rest, the hover readout while the
     pointer is over a plot. Every value has a slot in ch, so a sweep moves no
     label (WP-1213's strip rule, one bar down) */
  /* the bar's free room whatever it holds, so the readout replacing the
     findings count resizes no box; set from the right end, and from the left
     (2θ first) when a narrow window cannot hold the whole reading */
  /* the bar's full height whatever it holds, so the readout's mixed faces
     never change the half's box (1 px, measured in the browser) */
  /* what an agent sees: its words shorten and its × stays whole */
  .sees {
    display: flex;
    align-items: center;
    flex: 0 1 auto;
    min-width: 0;
    max-width: 45%;
  }

  .sees .ib:not(.words) {
    flex: none;
  }

  .sees .words {
    min-width: 0;
  }

  .sees .words span {
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
  }

  .offered {
    flex: 0 1 auto;
    min-width: 0;
    max-width: 45%;
    color: var(--fg);
  }

  .offered span {
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
  }

  .right {
    position: relative;
    align-self: stretch;
    flex: 1 1 0;
    display: flex;
    justify-content: safe flex-end;
    align-items: center;
    gap: 14px;
    min-width: 0;
    overflow: hidden;
    white-space: nowrap;
  }

  /* a label in the text face and the muted colour, its number in the mono
     face and the ink ("try b", 2026-11-11). The item's own line is at the
     bar's size, which sets both on the bar's baseline (WP-2387) */
  .ro > span {
    font-size: var(--text-sm);
  }

  .ro .k {
    margin-right: 5px;
  }

  .ro .v {
    display: inline-block;
    color: var(--fg);
    font-family: var(--mono-family);
    text-align: right;
  }

  .ro .v.left {
    text-align: left;
  }

  /* dropped from the right when the room is short: still laid out, so its
     width is measured on the next sweep, but it takes no room */
  .ro.dropped {
    position: absolute;
    visibility: hidden;
  }

  .console {
    flex: none;
  }

  .findings {
    gap: 8px;
  }

  .level {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    color: var(--muted);
  }

  .level b {
    color: var(--fg);
    font-weight: 400;
    font-variant-numeric: tabular-nums;
  }

  .level.bad {
    color: var(--bad);
  }

  .level.warn {
    color: var(--warn);
  }
</style>
