// @vitest-environment jsdom
// Another project opened in the same window at /next (WP-2242). Node ids
// repeat across projects (`n0000`, `n0001`, …), so the next project's head can
// be this one's: both fixtures stand at `n0001`, and a panel that reloads on
// `head` alone keeps the last project's rows. Asserted through the requests,
// as `App.test.ts` asserts today's page; what each panel draws is the browser
// check's (`tests/test_gui_switch_browser.py`).
import { flushSync, mount, tick, unmount } from "svelte";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../lib/stream", async (original) => ({
  ...(await original<typeof import("../lib/stream")>()),
  follow: (_event: unknown, state: (frame: unknown) => void) => { sendFrame = state; return () => {}; },
}));

import Frame from "./Frame.svelte";

/** The stream's run frame, handed to the page as the server would send it. */
let sendFrame: (frame: unknown) => void = () => {};
/** What the stub server does as it answers an open. */
let onOpen: () => void = () => {};
/** what the first read and the open answer beside `A` and `B` */
let firstHolds: Record<string, unknown> = {};
let nextHolds: Record<string, unknown> = {};
/** `GET /api/result`'s answer, or null for the 409 of a project with no fit. */
let onResult: (() => unknown) | null = null;

const A = { path: "/tmp/fap.rex", name: "fap", head: "n0001", n_nodes: 2, n_phases: 1,
            doc: { mode: "rietveld", ui: {}, plan: null, two_theta_limits: null,
                   excluded_regions: [] },
            data: { filename: "FAP.XRA", n_points: 10, has_sigma: true } };
const B = { ...A, path: "/tmp/nac.rex", name: "nac",
            data: { ...A.data, filename: "nac.fxye" } };
const RECENT = [
  { path: A.path, name: "fap.rex", opened_utc: "2026-11-22T10:00:00+00:00", missing: false },
  { path: B.path, name: "nac.rex", opened_utc: "2026-11-21T10:00:00+00:00", missing: false },
];
const IDLE = { state: "idle", run: {}, project: A.path, head: "n0001" };

/** Routes an open need not read again: the session's or the person's, and the
 *  document the open's own answer carries. */
const SESSION = new Set(["/api/settings", "/api/version", "/api/capabilities", "/api/help",
                         "/api/recent", "/api/examples", "/api/events", "/api/run/state",
                         "/api/project"]);

interface Call { method: string; path: string }
let calls: Call[] = [];

/** A stub server: the routes the frame needs answered, and a 409 "nothing to
 *  show" for every other read, which each panel draws as its empty state. */
function serve() {
  const routes: Record<string, () => unknown> = {
    "/api/settings": () => ({ ui: {} }),
    "/api/version": () => ({ package_version: "9.9.9" }),
    "/api/capabilities": () => ({}),
    "/api/help": () => ({ docs_url: "https://example.invalid/docs/" }),
    "/api/project": () => ({ ...A, ...firstHolds }),
    "/api/project/open": () => { onOpen(); return { ...B, ...nextHolds }; },
    "/api/run/state": () => IDLE,
    "/api/recent": () => ({ recent: RECENT }),
    "/api/examples": () => ({ examples: [] }),
    "/api/events": () => ({ events: [], next: 0, oldest: 1, ...IDLE }),
  };
  if (onResult) routes["/api/result"] = onResult;
  vi.stubGlobal("fetch", vi.fn(async (input: any, init: any = {}) => {
    const path = String(input).split("?")[0];
    calls.push({ method: init.method ?? "GET", path });
    const handler = routes[path] as (() => unknown) | undefined;
    const status = handler ? 200 : 409;
    const body = handler ? await handler()
      : { error: { code: "NO_RESULT", message: `nothing at ${path}` } };
    return { ok: status < 400, status, text: async () => JSON.stringify(body) } as any;
  }));
}

let app: ReturnType<typeof mount> | null = null;

/** The status bar's run slot. */
const slot = () => document.querySelector("footer.statusbar .run")!.textContent;
/** Whether the page holds a fit: only then does the bar count its findings. */
const hasFit = () => !!document.querySelector("footer.statusbar .findings");
const said = () => document.querySelector("section.console")!.textContent;
const fitAt = (rwp: number) => ({ result: {
  statistics: { rwp, gof: 1.66 }, fitted: true, node_id: "n0001",
  parameters: [], stages: [], diagnostics: [], unwritable: {} } });

async function settle() {
  for (let i = 0; i < 24; i++) await tick();
  await new Promise((resolve) => setTimeout(resolve, 0));
  for (let i = 0; i < 24; i++) await tick();
  flushSync();
}

const byLabel = (label: string) =>
  document.querySelector<HTMLButtonElement>(`button[aria-label="${label}"]`);
const tab = (name: string) =>
  [...document.querySelectorAll<HTMLButtonElement>('[role="tab"]')]
    .find((b) => b.textContent!.replace(/\s+/g, " ").trim().replace(/\d+$/, "") === name);
const item = (name: string) =>
  [...document.querySelectorAll<HTMLButtonElement>('[role="menuitem"]')]
    .find((b) => b.textContent!.trim().startsWith(name));

/** Open B, or the recent project `name` answered as B, from the File menu's Open recent, as a person does. */
async function openB(name = "nac") {
  document.querySelector<HTMLButtonElement>("header .proj button")!.click();
  await settle();
  item("Open recent")!.click();
  await settle();
  item(name)!.click();
  await settle();
}

const TOUR = ["Peaks", "Background", "Structure", "Pattern",
              "Interactive", "Plan", "Text", "Parameters", "Console", "History"];

async function tour() {
  for (const name of TOUR) {
    tab(name)!.click();
    await settle();
  }
}

/** How often each project route was read, from `calls[from]` on. */
function reads(from = 0): Map<string, number> {
  const out = new Map<string, number>();
  for (const c of calls.slice(from)) {
    if (c.method !== "GET" || SESSION.has(c.path)) continue;
    out.set(c.path, (out.get(c.path) ?? 0) + 1);
  }
  return out;
}

beforeEach(() => {
  calls = [];
  onOpen = () => {};
  firstHolds = {};
  nextHolds = {};
  onResult = null;
  serve();
  vi.stubGlobal("matchMedia", () => ({ matches: false, addEventListener() {}, removeEventListener() {} }));
});

afterEach(() => {
  if (app) unmount(app);
  app = null;
  document.body.innerHTML = "";
  vi.unstubAllGlobals();
});

describe("another project opened in the same window (WP-2242)", () => {
  it("reads every project route again, as often as it did for the first", async () => {
    app = mount(Frame, { target: document.body });
    await settle();
    byLabel("Show the console")!.click();
    await settle();
    await tour();
    const first = reads();
    const mark = calls.length;

    await openB();
    expect(calls.some((c) => c.path === "/api/project/open")).toBe(true);
    await tour();
    const second = reads(mark);
    // the curves are owed once, not as often: the first load asks for them on
    // mount and again when the fit lands, an open in one flush (the test below)
    const owed = (path: string, n: number) => (path === "/api/result/curves" ? 1 : n);
    const short = [...first].filter(([path, n]) => (second.get(path) ?? 0) < owed(path, n))
      .map(([path, n]) => `${path} ${second.get(path) ?? 0} of ${n}`);
    expect(short).toEqual([]);
  });

  it("reads the shown panels again with no tab touched", async () => {
    // the tour above remounts each graph as it is chosen, which would read
    // again whatever the open did; here only the open happens
    app = mount(Frame, { target: document.body });
    await settle();
    byLabel("Show the console")!.click();
    await settle();
    tab("History")!.click();
    await settle();
    const before = reads();
    const mark = calls.length;

    await openB();
    const after = reads(mark);
    const missed = [...before.keys()].filter((path) => !after.has(path));
    expect(missed).toEqual([]);
    // the fit is read before the project is published, so the Pattern graph
    // mounts once on the next project's and asks for its curves once
    expect(after.get("/api/result/curves")).toBe(1);
  });

  it("loads the next project once, where its run frame comes before the open's answer (WP-2378)", async () => {
    // the frame made the last project's panels load the next one, and the
    // open then started them over: the tables drew, went blank and drew again
    app = mount(Frame, { target: document.body });
    await settle();
    sendFrame(IDLE);
    await settle();
    let mark = calls.length;
    await openB();
    const plain = reads(mark);
    unmount(app);
    document.body.innerHTML = "";

    app = mount(Frame, { target: document.body });
    await settle();
    sendFrame({ ...IDLE, head: "n0002" });
    await settle();
    onOpen = () => sendFrame({ ...IDLE, project: B.path });
    mark = calls.length;
    await openB();
    expect([...reads(mark)]).toEqual([...plain]);
  });
});

describe("a project opens on its last fit (WP-2437)", () => {
  /** An answer held until the test lets it go. */
  function held() {
    let go!: (value: unknown) => void;
    const answer = new Promise((resolve) => { go = resolve; });
    return { answer, go };
  }

  it("holds the last fit at boot and after an open, with no word in the status bar", async () => {
    onResult = () => fitAt(0.0928);
    serve();
    app = mount(Frame, { target: document.body });
    await settle();
    byLabel("Show the console")!.click();
    await settle();
    expect(hasFit()).toBe(true);
    expect(said()).toContain("Rwp 9.28 %");
    onResult = () => fitAt(0.1234);
    serve();
    await openB();
    expect(hasFit()).toBe(true);
    expect(said()).toContain("Rwp 12.34 %");
    expect(slot()).not.toContain("Recomputing");
  });

  it("opens on the data where the curve follows, and says so until it is there", async () => {
    app = mount(Frame, { target: document.body });
    await settle();
    const slow = held();
    onResult = () => slow.answer;
    serve();
    nextHolds = { drawing: true };
    await openB();
    expect(document.querySelector("header .proj")!.textContent).toContain("nac");
    expect(hasFit()).toBe(false);
    expect(slot()).toBe("Recomputing the curve");
    slow.go(fitAt(0.1234));
    const mark = calls.length;
    await settle();
    expect(hasFit()).toBe(true);
    expect(reads(mark).get("/api/result/curves")).toBe(1);
    // the esds came with the curve and the head did not move
    expect(reads(mark).get("/api/params")).toBe(1);
    expect(slot()).not.toContain("Recomputing");
  });

  it("drops a curve that lands after another project opened", async () => {
    const slow = held();
    onResult = () => slow.answer;
    firstHolds = { drawing: true };
    serve();
    app = mount(Frame, { target: document.body });
    await settle();
    expect(slot()).toBe("Recomputing the curve");
    onResult = null;
    serve();
    await openB();
    expect(slot()).not.toContain("Recomputing");
    slow.go(fitAt(0.1234));
    await settle();
    expect(hasFit()).toBe(false);
  });
});

describe("the workflow a project opens in (WP-2433)", () => {
  // the maintainer, 2026-12-29: "The save series should open on series."
  const shown = () => document.querySelector("button.wf")!.textContent!.trim();
  async function choose(name: string) {
    document.querySelector<HTMLButtonElement>("button.wf")!.click();
    await settle();
    [...document.querySelectorAll<HTMLButtonElement>('[role="menuitemradio"]')]
      .find((b) => b.textContent!.trim() === name)!.click();
    await settle();
  }
  async function start() {
    app = mount(Frame, { target: document.body });
    await settle();
  }

  it("opens a project holding a series on Series, and the next one without on Refinement", async () => {
    firstHolds = { has_series: true };
    await start();
    expect(shown()).toBe("Series");
    await openB();
    expect(shown()).toBe("Refinement");
  });

  it("goes to Series from another workflow, and back with the next project", async () => {
    nextHolds = { has_series: true };
    await start();
    expect(shown()).toBe("Refinement");
    await choose("Peaks and indexing");
    await openB();
    expect(shown()).toBe("Series");
    nextHolds = {};
    await openB("fap");
    expect(shown()).toBe("Peaks and indexing");
  });

  it("opens the next project holding a series on Patterns, whatever step was up", async () => {
    firstHolds = nextHolds = { has_series: true };
    await start();
    const at = () => document.querySelector('nav.steps button.step[aria-current="step"]')!.textContent;
    [...document.querySelectorAll<HTMLButtonElement>("nav.steps button.step")]
      .find((b) => b.textContent!.includes("Results"))!.click();
    await settle();
    expect(at()).toContain("Results");
    await openB();
    expect(shown()).toBe("Series");
    expect(at()).toContain("Patterns");
    // and the workflow before the first of them still comes back
    nextHolds = {};
    await openB("fap");
    expect(shown()).toBe("Refinement");
  });

  it("leaves a Series the person chose alone", async () => {
    firstHolds = { has_series: true };
    await start();
    await choose("Refinement");
    await choose("Series");
    await openB();
    expect(shown()).toBe("Series");
  });
});
