// @vitest-environment jsdom
// The peaks-and-indexing workflow's Index step at /next (WP-2240 task 7): the
// short form committed whole to the project document (WP-1045), the run's
// progress with Stop, the coverage line said whatever the search found
// (WP-1042, round 11 call 6), and the candidate table whose row draws the
// cell's lines on the Pattern graph (call 9). Real clicks are
// `tests/test_gui_layout_browser.py`'s.
import { flushSync, mount, tick, unmount } from "svelte";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { Candidate } from "../lib/peaks";

const indexing = () => ({
  search: { systems: null, centrings: null, min_d_axis: 2, max_d_axis: 25, min_volume: 20,
    max_volume: null, n_unindexed: 2, n_search_lines: 20, k_sigma: 3, shift_allowance_deg: 0.1,
    shift_template: null, budget_seconds: 30, total_budget_seconds: null, preset: null,
    max_candidates: 12, seed: 0, prior_cells: null, prior_spacegroups: null },
  engines: null, validate_candidates: true, check_top: null, formula: null, temperature: null,
});
const capabilities = {
  crystal_systems: ["cubic", "hexagonal", "tetragonal"],
  indexing_engines: [{ name: "dichotomy", description: "" }, { name: "svd", description: "" }],
  search_presets: [{ name: "full", default: false, total_budget_seconds: null },
                   { name: "quick", default: true, total_budget_seconds: 120 }],
  centrings: { cubic: ["P", "I", "F"], hexagonal: ["P"], tetragonal: ["P", "I"] },
  shift_templates: [],
};
const cand = (a: number, c: number, over: Partial<Candidate> = {}): Candidate => ({
  cell: [a, a, c, 90, 90, 120], cell_esd: [], system: "hexagonal", centring: "P",
  lattice_group: "P6/mmm", volume: 0.866 * a * a * c, n_indexed: 18, n_lines: 20,
  fom: [{ name: "m20", value: 41.25, n_lines: 20, blind_spot: "" }], found_by: ["svd"],
  confidence: "low", confidence_caveats: [], ambiguity: [],
  pawley: { rwp: 0.183, predicted_but_absent: 34, n_reflections: 200, status: "ok",
            absent_source: "line_screen", n_lines_screened: 189 },
  diagnostics: [], ...over,
});
const answered = {
  result: {
    candidates: [cand(9.375, 6.89), cand(9.375, 6.89, { system: "trigonal" })],
    systems_searched: ["cubic", "hexagonal"], search_complete: { cubic: true, hexagonal: false },
    diagnostics: [{ level: "warning", code: "INDEX_BUDGET_EXHAUSTED",
      message: "The run hit its declared ceiling of 120 s, so the answer covers what was reached.",
      where: ["truncated: hexagonal", "not reached: tetragonal"] }],
  },
  adopt: [{ why: "grade 'low'" }, { why: "grade 'low'" }],
};

let doc: any;
let screen: any = null;
const screenExtinctions = vi.fn(async (_i: number) => ({}));
const adoptCandidate = vi.fn(async (i: number, sg?: string, _mode?: string) => ({
  api_call: `s = rx.structure_from_candidate(result.candidates[${i}], space_group="${sg}")` }));
const adopted: number[] = [];
let answer: any = null;
const patchProject = vi.fn(async (body: any) => (doc = { ...doc, indexing: body.indexing }));
const index = vi.fn(async () => ({}));
const candidateTicks = vi.fn(async (i: number) => ({ two_theta: [10 + i, 20], hkl: [[1, 0, 0], [1, 1, 0]],
                                                    n_total: 2 }));
vi.mock("../api", () => ({
  ApiError: class extends Error {},
  api: {
    indexResult: async () => {
      if (!answer) throw new Error("no index result");
      return answer;
    },
    patchProject: (b: any) => patchProject(b),
    project: async () => doc,
    index: () => index(),
    cancel: async () => ({}),
    candidateTicks: (i: number) => candidateTicks(i),
    extinctionResult: async () => {
      if (!screen) throw new Error("no screen");
      return screen;
    },
    screenExtinctions: (i: number) => screenExtinctions(i),
    adoptCandidate: (i: number, sg?: string, mode?: string) => adoptCandidate(i, sg, mode),
  },
}));

import Candidates from "./Candidates.svelte";

let app: any = null;
const said: string[] = [];
const drawn: any[] = [];
const steps: number[] = [];

async function settle() {
  for (let i = 0; i < 12; i++) await tick();
  flushSync();
}
const text = (el: Element | null) => (el?.textContent ?? "").replace(/\s+/g, " ").trim();
const button = (words: string) => [...document.querySelectorAll<HTMLButtonElement>("button")]
  .find((b) => text(b) === words)!;

async function boot(props: Record<string, unknown> = {}) {
  app = mount(Candidates, { target: document.body, props: {
    step: 2, doc, capabilities, nLines: 20,
    say: (_k: string, t: string) => said.push(t),
    onstep: (i: number) => steps.push(i),
    onproject: (d: any) => app && app.$set?.({ doc: d }),
    oncandidate: (c: any) => drawn.push(c),
    onadopted: () => adopted.push(1),
    ...props,
  } });
  await settle();
}

afterEach(() => {
  if (app) unmount(app);
  app = null;
  document.body.innerHTML = "";
  said.length = 0;
  drawn.length = 0;
  steps.length = 0;
  answer = null;
  screen = null;
  adopted.length = 0;
  vi.clearAllMocks();
});

describe("the Index step", () => {
  it("draws the short form, commits an edit to the document, and indexes", async () => {
    doc = { indexing: indexing() };
    await boot();
    expect([...document.querySelectorAll(".field > .label")].slice(0, 3).map(text))
      .toEqual(["Crystal systems", "Largest volume", "Time limit"]);
    expect([...document.querySelectorAll(".tgs")][0].querySelectorAll("button").length).toBe(3);
    expect(document.querySelector<HTMLInputElement>("input[aria-label='Largest cell volume']")!
      .placeholder).toBe("from data");
    // the time limits in rising order, the unbounded one last; quick by default
    expect([...document.querySelectorAll(".segmented button")].map(text)).toEqual(["2 minutes", "None"]);
    expect(button("2 minutes").getAttribute("aria-pressed")).toBe("true");
    button("tetragonal").click();
    await settle();
    expect(patchProject).toHaveBeenCalledTimes(1);
    expect(patchProject.mock.calls[0][0].indexing.search.systems).toEqual(["cubic", "hexagonal"]);
    // the one filled action, in the foot
    const go = button("Index");
    expect(go.closest(".foot")).not.toBeNull();
    expect(go.classList.contains("ghost")).toBe(false);
    go.click();
    await settle();
    expect(index).toHaveBeenCalled();
  });

  it("starts the search once the settings pressed before it are saved, in order (WP-2378)", async () => {
    doc = { indexing: indexing() };
    await boot();
    let first = () => {};
    patchProject.mockImplementationOnce(async (body: any) => {
      await new Promise<void>((done) => (first = done));
      return (doc = { ...doc, indexing: body.indexing });
    });
    button("tetragonal").click();
    await settle();
    button("hexagonal").click();
    button("Index").click();
    await settle();
    expect(index).not.toHaveBeenCalled();
    first();
    await settle();
    await settle();
    expect(patchProject.mock.calls.map(([body]) => body.indexing.search.systems))
      .toEqual([["cubic", "hexagonal"], ["cubic"]]);
    expect(index).toHaveBeenCalledTimes(1);
    expect(index.mock.invocationCallOrder[0]).toBeGreaterThan(patchProject.mock.invocationCallOrder[1]);
  });

  it("names the engines in words, and turns one off by its name (WP-2249)", async () => {
    doc = { indexing: indexing() };
    const corpus = { indexing_engines: { svd: { title: "SVD", description: "", unit: null,
      default: null, typical: null, anchor: null, label: "SVD" } } };
    await boot({ corpus });
    const engines = [...document.querySelectorAll("[aria-label='Engines'] button")];
    // a name the corpus does not describe still prints, as its name
    expect(engines.map(text)).toEqual(["dichotomy", "SVD"]);
    (engines[1] as HTMLElement).click();
    await settle();
    expect(patchProject.mock.calls.at(-1)![0].indexing.engines).toEqual(["dichotomy"]);
  });

  it("shows each system's state and the cells found so far while the search runs, with Stop", async () => {
    doc = { indexing: indexing() };
    await boot({ busy: true, run: { state: "running", run: { kind: "index", stage: "hexagonal",
                                                              elapsed: 12 } } });
    expect(text(document.querySelector("h3"))).toBe("Searching");
    const sys = () => [...document.querySelectorAll("table.sys tr")]
      .map((tr) => [...tr.querySelectorAll("td")].map(text).join(" "));
    expect(sys()).toEqual(["cubic waiting", "hexagonal searching…", "tetragonal waiting"]);
    app.event({ kind: "stage_end", data: { consensus: true, system: "cubic", n_candidates: 1,
                                           candidates: [{ cell: [4.1, 4.1, 4.1, 90, 90, 90] }] } });
    flushSync();
    expect(sys()[0]).toBe("cubic searched");
    expect(text(document.querySelector("table.found td"))).toBe("a = 4.1000 Å");
    expect(text(document.querySelector(".foot .why"))).toMatch(/^0:1\d elapsed, about 1:4\d left$/);
    expect(button("Stop").classList.contains("ghost")).toBe(true);
  });

  it("says what the search did not cover, lists the candidates, and draws a chosen row's lines", async () => {
    doc = { indexing: indexing() };
    answer = answered;
    await boot();
    expect(text(document.querySelector(".coverage")))
      .toBe("Not searched: tetragonal. Stopped early: hexagonal. The 2-minute limit ran out.");
    // the cell in six columns (the maintainer, 2026-11-23), lengths and
    // angles under a spanner each, a unit in its head and never in a cell
    const heads = (k: number) =>
      [...document.querySelectorAll(`table.cands thead tr:nth-child(${k}) th`)].map(text);
    // a unit sits under its name, in the head's second row (the third look)
    expect(heads(1)).toEqual(["#", "", "Lengths (Å)", "Angles (°)", "Lattice", "V", "M₂₀",
                              "Unindexed", "Absent", "Rwp", "Grade"]);
    expect(heads(2)).toEqual(["a", "b", "c", "α", "β", "γ", "(Å³)", "(%)"]);
    const rows = [...document.querySelectorAll("table.cands tbody tr")];
    expect([...rows[0].querySelectorAll("td")].map(text))
      .toEqual(["1", "", "9.3750", "9.3750", "6.8900", "90", "90", "120",
                "hexagonal P", "524", "41.3", "2", "34", "of 189", "18.3", "low"]);
    // what the hexagonal system sets is muted: b, and every angle. A set
    // angle is written whole, and keeps the room of the `.00` it leaves out
    // so its integer part sits under a refined angle's (the third look)
    const fixed = [...rows[0].querySelectorAll("td.fixed")];
    expect(fixed.map(text)).toEqual(["9.3750", "90", "90", "120"]);
    expect(fixed.map((td) => (td.querySelector(".pad") as HTMLElement | null)?.style.width ?? null))
      .toEqual([null, "3ch", "3ch", "3ch"]);
    // the values sit in a block as wide as the column's widest, which is
    // what centres them under the head and keeps their points aligned
    const blk = (k: number) => (rows[0].querySelectorAll("td")[k]
      .querySelector(".blk") as HTMLElement).style.minWidth;
    expect([2, 5, 7, 9, 10, 11].map(blk)).toEqual(["6ch", "5ch", "6ch", "3ch", "4ch", "1ch"]);
    // a related row is marked on its own line, never merged (call 8): its
    // mark and the row it names, a click away from what the relation means
    const rel = rows[1].querySelector("td.rel")!;
    expect([text(rel.querySelector(".relm")), text(rel.querySelector(".relt"))]).toEqual(["≡", "#1"]);
    expect(rel.querySelector(".help")?.getAttribute("aria-haspopup")).toBe("dialog");
    expect(rel.hasAttribute("title")).toBe(false);
    expect(rows[1].querySelectorAll("td").length).toBe(16);
    expect(button("Judge ›").disabled).toBe(true);
    (rows[1] as HTMLElement).click();
    await settle();
    expect(candidateTicks).toHaveBeenCalledWith(1);
    expect(drawn.at(-1)).toMatchObject({ label: "#2", two_theta: [11, 20], n_total: 2 });
    expect(rows[1].classList.contains("sel")).toBe(true);
    button("Judge #2 ›").click();
    expect(steps).toEqual([3]);
    expect(button("Index again").classList.contains("ghost")).toBe(true);
  });

  it("hands up a hovered row's lines, once per row, and none when the pointer leaves (WP-2378)", async () => {
    doc = { indexing: indexing() };
    answer = answered;
    const hovered: any[] = [];
    await boot({ onhover: (c: any) => hovered.push(c) });
    const rows = [...document.querySelectorAll<HTMLElement>("table.cands tbody tr")];
    rows[1].dispatchEvent(new PointerEvent("pointerenter"));
    await settle();
    expect(hovered.at(-1)).toMatchObject({ label: "#2", two_theta: [11, 20] });
    rows[1].dispatchEvent(new PointerEvent("pointerleave"));
    await settle();
    expect(hovered.at(-1)).toBeNull();
    // the click after a hover draws the same lines, asked for once
    rows[1].dispatchEvent(new PointerEvent("pointerenter"));
    rows[1].click();
    await settle();
    expect(drawn.at(-1)).toMatchObject({ label: "#2" });
    expect(candidateTicks).toHaveBeenCalledTimes(1);
    // a failed fetch is not remembered: the next hover asks again
    candidateTicks.mockRejectedValueOnce(new Error("offline"));
    rows[0].dispatchEvent(new PointerEvent("pointerenter"));
    await settle();
    expect(hovered.at(-1)).toBeNull();
    rows[0].dispatchEvent(new PointerEvent("pointerleave"));
    rows[0].dispatchEvent(new PointerEvent("pointerenter"));
    await settle();
    expect(hovered.at(-1)).toMatchObject({ label: "#1" });
    expect(candidateTicks).toHaveBeenCalledTimes(3);
    // the table going takes its hover with it
    unmount(app);
    app = null;
    expect(hovered.at(-1)).toBeNull();
  });

  it("says what the run asked for, whatever the form says after it", async () => {
    doc = { indexing: indexing() };
    await boot();
    button("Index").click();
    await settle();
    // the form changes after the run started: tetragonal is left out now
    button("tetragonal").click();
    await settle();
    answer = { ...answered, result: { ...answered.result, systems_searched: ["cubic", "hexagonal"],
                                      search_complete: { cubic: true, hexagonal: true },
                                      diagnostics: [] } };
    app.ran("index");
    await settle();
    expect(text(document.querySelector(".coverage"))).toBe("Not searched: tetragonal.");
  });
});

describe("the Judge step", () => {
  const cls = (symbol: string, over: Record<string, unknown> = {}) => ({
    symbol, representative: "P 63/m", space_groups: ["P 63", "P 63/m"], screened: true,
    refuted: false, delta_bic: 0, n_absent: 4, n_testable: 3, n_present: 0, ...over });

  it("sends a person with no candidate chosen back to Index", async () => {
    doc = { indexing: indexing() };
    answer = answered;
    await boot({ step: 3 });
    button("Choose a candidate in Index").click();
    expect(steps).toEqual([2]);
  });

  it("shows one candidate's evidence, screens its extinctions, and adopts it pending Apply", async () => {
    doc = { indexing: indexing() };
    answer = { ...answered, refuting_caveats: ["validation_failed"],
      result: { ...answered.result, candidates: [cand(9.375, 6.89, {
        cell_esd: [0.0006, 0, 0.0008],
        confidence_caveats: ["validation_failed", "shift_allowance_assumed"] }),
        cand(9.375, 6.89)] } };
    // the words are rietx.help's labels, never the code's names (WP-2249)
    const words = (label: string) => ({ title: label, description: "", unit: null, default: null,
                                        typical: null, anchor: null, label });
    const corpus = {
      indexing_caveats: { validation_failed: words("whole-pattern check failed"),
                          shift_allowance_assumed: words("zero shift not measured") },
      indexing_engines: { svd: words("SVD") },
    };
    await boot({ step: 3, corpus });
    app.judge(0);
    await settle();
    expect(text(document.querySelector(".cellline"))).toBe("a = 9.3750(6), c = 6.8900(8) Å, V = 524.4 Å³");
    // the relation line holds its height when there is none
    expect(document.querySelector(".relline")!.textContent).toBe(" ");
    // a refuting caveat in the danger colour, a capping one plain
    const cav = [...document.querySelectorAll(".caveats > span")];
    expect(cav.map(text)).toEqual(["whole-pattern check failed", "zero shift not measured"]);
    expect(text(document.querySelector(".caveats"))).toBe("whole-pattern check failed, zero shift not measured");
    const dts = [...document.querySelectorAll(".steppane:not(.gone) dt")];
    expect(text(dts.find((d) => text(d) === "Found by")!.nextElementSibling)).toBe("SVD");
    // and the grade beside Adopt says the same words
    expect(text(document.querySelector(".foot .why"))).toBe(
      "Grade low: whole-pattern check failed, zero shift not measured");
    expect(cav.map((e) => e.classList.contains("bad"))).toEqual([true, false]);
    // the check is named by the mode it ran: a record with none predates
    // WP-2011's Pawley check
    const heads = () => [...document.querySelectorAll(".steppane:not(.gone) h3")].map(text);
    expect(heads()).toContain("Le Bail check");
    answer = { ...answer, result: { ...answer.result, candidates: answer.result.candidates.map(
      (c: any) => ({ ...c, pawley: { ...c.pawley, mode: "pawley" } })) } };
    app.ran("index");
    await settle();
    app.judge(0);
    await settle();
    expect(heads()).toContain("Pawley check");
    expect(button("‹").disabled).toBe(true);
    // the extinction screen, then its ranked classes, no row marked as a pick
    button("Screen extinctions").click();
    await settle();
    expect(screenExtinctions).toHaveBeenCalledWith(0);
    screen = { candidate: 0, result: { candidates: [
      cls("P - - -", { refuted: true, n_present: 2, delta_bic: 3, forbidden_hkl: [[0, 0, 1]],
                       forbidden_two_theta: [12.84], representative: "P 6/m", space_groups: ["P 6/m"] }),
      cls("P 63 - -")], diagnostics: [] } };
    app.ran("extinction");
    await settle();
    const rows = [...document.querySelectorAll("table.classes tbody tr")];
    // live classes first; a refuted one stays, muted (call 17)
    expect(rows.map((r) => r.querySelector(".sg")!.getAttribute("aria-label"))).toEqual(["P 63 - -", "P - - -"]);
    expect(text(rows[0])).not.toContain("pick");
    expect(rows[0].classList.contains("sel")).toBe(true);
    expect(rows[1].classList.contains("off")).toBe(true);
    // its refuting lines are one click away, so the row stays one line
    expect(text(rows[1].querySelector("td.note [role=button]"))).toBe("refuted");
    // the class's space groups, its representative first and chosen (call 12)
    const sgs = [...document.querySelectorAll(".sgs button")];
    expect(sgs.map((b) => b.querySelector(".sg")!.getAttribute("aria-label"))).toEqual(["P 63/m", "P 63"]);
    expect(sgs[0].getAttribute("aria-pressed")).toBe("true");
    (sgs[1] as HTMLElement).click();
    flushSync();
    // Adopt is pending until Apply (call 11)
    button("Adopt as a Pawley start").click();
    flushSync();
    expect(adoptCandidate).not.toHaveBeenCalled();
    expect(text(document.querySelector(".foot .why"))).toBe("Adopt #1 in P63 as a Pawley start");
    button("Revert").click();
    flushSync();
    button("Adopt as a Pawley start").click();
    flushSync();
    button("Apply").click();
    await settle();
    expect(adoptCandidate).toHaveBeenCalledWith(0, "P 63", "pawley");
    expect(said.at(-1)).toContain("structure_from_candidate(result.candidates[0]");
    expect(adopted).toEqual([1]);
  });

  it("says a failed check counted nothing, in its panel and its table row", async () => {
    // WP-2329: a check whose fit raised carries null counts and an infinite
    // Rwp, which the page used to show as "Infinity %" and "0 of 0"
    doc = { indexing: indexing() };
    const failed = { rwp: Infinity, predicted_but_absent: null, unmatched_observed: null,
      n_reflections: 0, status: "failed", mode: "pawley" as const,
      diagnostics: [{ level: "warning", code: "INDEX_VALIDATION_FAILED",
        message: "The Pawley validation of cubic P m -3 m raised ValueError." }] };
    answer = { ...answered, result: { ...answered.result, candidates: [
      cand(9.375, 6.89, { pawley: failed }), cand(9.375, 6.89)] } };
    await boot({ step: 3 });
    app.judge(0);
    await settle();
    const pane = document.querySelector(".steppane:not(.gone)")!;
    expect(text(pane)).toContain("The whole-pattern fit failed, so nothing was checked.");
    // why it failed is the check's own note, which the cell's notes lack
    expect(text(pane)).toContain("raised ValueError");
    expect(text(pane)).not.toContain("Infinity");
    const row = document.querySelectorAll("table.cands tbody tr")[0];
    expect(text(row)).not.toContain("Infinity");
    expect(text(row)).not.toMatch(/\b0 of 0\b/);
  });

  it("leads each note on a cell with its own level's word, so an error never says Warning", async () => {
    // WP-2253: an error was drawn in the error's ink under the word "Warning."
    doc = { indexing: indexing() };
    const notes = [
      { level: "info", code: "CELL_NOTE", message: "Two lines sit at a shoulder." },
      { level: "warning", code: "CELL_WARN", message: "The cell's volume is large." },
      { level: "error", code: "CELL_FAIL", message: "The cell leaves a line unindexed." }];
    answer = { ...answered, result: { ...answered.result, candidates: [
      cand(9.375, 6.89, { diagnostics: notes }), cand(9.375, 6.89)] } };
    await boot({ step: 3 });
    app.judge(0);
    await settle();
    const words = [...document.querySelectorAll(".steppane:not(.gone) details.notes .dg .lvl")]
      .map((el) => [el.getAttribute("data-level"), text(el)]);
    expect(words).toEqual([["info", "Note."], ["warning", "Warning."], ["error", "Error."]]);
  });

  it("drops a pending Adopt when Index chooses another candidate", async () => {
    doc = { indexing: indexing() };
    answer = answered;
    await boot({ step: 3 });
    app.judge(0);
    await settle();
    button("Adopt as a Pawley start").click();
    flushSync();
    expect(text(document.querySelector(".foot .why"))).toBe("Adopt #1 as a Pawley start");
    // the Index pane is mounted under Judge: its row is the same click
    (document.querySelectorAll("table.cands tbody tr")[1] as HTMLElement).click();
    await settle();
    expect(document.querySelector(".nav b")!.textContent).toBe("#2");
    expect(button("Adopt as a Pawley start")).toBeTruthy();
  });
});
