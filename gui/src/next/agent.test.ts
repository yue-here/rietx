import { describe, expect, it } from "vitest";
import { ageText, changes, changeText, choseSomething, doingText, feed, HEARD_AGE_AFTER, HELD_WORDS, isLeft, liveText,
         movedOnText, noticeText, outOfView, rowsText, seesText, stateText, turnTitle, type Doing, type Live, type Note,
         type Row, type Seen, type Turn } from "./agent";
import { differsMost } from "./compare";

const turn = (over: Partial<Turn> = {}): Turn => ({
  id: "n0003", tip: "n0004", nodes: ["n0003", "n0004"], kind: "fit", who: "person", index: 3, n_stages: 2,
  rwp_before: 0.0925, rwp_after: 0.0907, freed: 0, held: 0, released: [], current: true, ...over,
});
const note = (id: number, after: number, seq = id): Note =>
  ({ id, seq, after, text: `note ${id}`, two_theta: null, read: false });
const fit = (id: number, after: number, over: Partial<Row> = {}): Row =>
  ({ id, seq: id, after, kind: "fit", state: "done", stopped: false, rwp: 0.1, ...over });

describe("the agent panel's one list (WP-2398)", () => {
  it("puts a note before the first step made after it", () => {
    const items = feed([turn({ id: "a", index: 0 }), turn({ id: "b", index: 3 })], [note(0, 3), note(1, 5)], []);
    expect(items.map((i) => i.key)).toEqual(["ta", "n0", "tb", "n1"]);
  });

  it("folds the fits an agent tried one after another, and stops at a row of another kind", () => {
    const items = feed([], [note(0, 2)], [fit(0, 1), fit(1, 1), fit(2, 2), fit(3, 2),
                                          { id: 4, seq: 4, after: 2, kind: "no_proposal", title: "A smaller cell" }]);
    expect(items.map((i) => ("rows" in i ? rowsText(i.rows) : i.key))).toEqual(
      ["2 fits", "n0", "2 fits", "A smaller cell"]);
    expect(rowsText([fit(0, 0, { stopped: true })])).toBe("Fit stopped");
    expect(rowsText([fit(0, 0, { title: "A" }), fit(1, 0, { title: "A", stopped: true })])).toBe("Fit stopped");
    // a try the agent named and never closed keeps its name, apart from the next
    expect(feed([], [], [fit(0, 1, { title: "A" }), fit(1, 1, { title: "A" }), fit(2, 1, { title: "B" })])
      .map((i) => "rows" in i && rowsText(i.rows))).toEqual(["A", "B"]);
  });

  it("puts checks and notes with no step between them in the order they happened", () => {
    const check = (id: number, seq: number, title: string): Row => fit(id, 2, { seq, title });
    const said = feed([turn({ id: "a", index: 1 }), turn({ id: "b", index: 2 })], [note(0, 2, 1), note(1, 2, 3)],
                      [check(0, 0, "Strain"), check(1, 2, "Size")]);
    expect(said.map((i) => ("rows" in i ? rowsText(i.rows) : i.key))).toEqual(["ta", "Strain", "n0", "Size", "n1", "tb"]);
    // a note between two fits of one name keeps them apart
    expect(feed([], [note(0, 2, 1)], [check(0, 0, "Strain"), check(1, 2, "Strain")]).length).toBe(3);
  });

  it("names a turn", () => {
    const nodes = new Map();
    expect(turnTitle(turn(), nodes)).toBe("Refined in 2 stages");
    expect(turnTitle(turn({ kind: "edits", n_stages: 0 }), nodes)).toBe("2 edits");
    expect(turnTitle(turn({ kind: "proposal", title: "Free the positions" }), nodes)).toBe("Free the positions");
  });

  it("says each setting and hold a proposal changes, in a line of its own", () => {
    expect(changes(turn({ released: ["phases.0.cell.a"], settings: {
      two_theta_limits: [null, [20, 130]], mode: ["rietveld", "pawley"],
      excluded_regions: [[[30, 31]], [[5, 20]]] }, methods: { NAC: "pawley" }, n_phases: 1 }))).toEqual([
      "Fits 20.0–130.0° 2θ", "Excludes 5.0–20.0° 2θ", "Includes 30.0–31.0° 2θ again", "Fits by Pawley",
      "Releases your hold on phases.0.cell.a"]);
  });

  it("names a phase's method where the phases differ", () => {
    expect(changes(turn({ methods: { NAC: "pawley" }, n_phases: 2 }))).toEqual(["Fits phase 'NAC' by Pawley"]);
    expect(changes(turn({ methods: { NAC: "rietveld", CaF2: "rietveld" }, n_phases: 2 }))).toEqual(["Fits by Rietveld"]);
  });

  it("gives the change, or one number where the two do not compare", () => {
    expect(changeText(0.0925, 0.0907)).toBe("9.25 → 9.07 %");
    expect(changeText(null, 0.0907)).toBe("9.07 %");
    expect(changeText(0.0925, null)).toBe("");
  });

  it("says that the agent is fitting before anything else", () => {
    const live: Live = { id: "r", stage: "cell", index: 1, n_stages: 5, stopping: false, written: 1,
                         drawn_rwp: 0.12, range: [25, 60] };
    expect(doingText(true, { state: "away", title: null }, live)).toBe("Agent is fitting");
    expect(doingText(true, { state: "away", title: null }, null)).toBe("Agent checks notes when you message it");
    expect(doingText(false, null, null)).toBe("No agent yet");
    // a Decline or a Go back is an answer, never a note
    expect(doingText(true, { state: "read", title: null, heard: "answer" }, null)).toBe("Agent has read your answer");
    expect(doingText(true, { state: "read", title: null, heard: "both" }, null)).toBe("Agent has read your note and answer");
    expect(doingText(true, { state: "read", title: null }, null)).toBe("Agent has read your note");
    expect(liveText(live)).toBe("stage 2 of 5, Rwp 12.00 %, 25.0–60.0° 2θ only");
    expect(liveText({ ...live, index: null, drawn_rwp: undefined, range: null })).toBe("starting");
    expect(liveText({ ...live, index: 5, drawn_rwp: undefined, range: null })).toBe("stage 6");
  });

  it("adds the age of what it last heard after a minute, in minutes then hours (WP-2409)", () => {
    const at = 1_800_000_000;
    const working: Doing = { state: "working", title: "Freeing the cell", since: at };
    expect(doingText(true, working, null, at + HEARD_AGE_AFTER - 1)).toBe("Agent is working");
    expect(doingText(true, working, null, at + 60)).toBe("Agent is working, last heard 1 min ago");
    expect(doingText(true, working, null, at + 6 * 60 + 59)).toBe("Agent is working, last heard 6 min ago");
    expect(doingText(true, { state: "read", title: null, heard: "answer", since: at }, null, at + 3599))
      .toBe("Agent has read your answer, last heard 59 min ago");
    expect(doingText(true, working, null, at + 2 * 3600 + 5)).toBe("Agent is working, last heard 2 h ago");
    // a wait still open is heard now, and `since` does not date the end of one
    expect(doingText(true, { state: "waiting", title: null, since: at }, null, at + 600)).toBe("Agent is waiting for you");
    expect(doingText(true, { state: "away", title: null, since: at }, null, at + 600)).toBe("Agent checks notes when you message it");
    // a live fit is followed live, and no time yet is no age
    expect(doingText(true, working, { id: "r", stage: null, n_stages: 1, stopping: false, written: null }, at + 600))
      .toBe("Agent is fitting");
    expect(doingText(true, { ...working, since: 0 }, null, at)).toBe("Agent is working");
    expect(doingText(true, working, null)).toBe("Agent is working");
    expect(ageText(60)).toBe("1 min ago");
    expect(ageText(3600)).toBe("1 h ago");
  });

  it("counts a waiting row's answers out of view when the list's edge cuts them (WP-2409)", () => {
    const room = { top: 100, bottom: 200 };
    expect(outOfView({ top: 120, bottom: 150 }, room)).toBe(false);
    // a fractional layout's rounding is no cut
    expect(outOfView({ top: 99.4, bottom: 200.6 }, room)).toBe(false);
    expect(outOfView({ top: 180, bottom: 210 }, room)).toBe(true);
    expect(outOfView({ top: 90, bottom: 120 }, room)).toBe(true);
    expect(outOfView({ top: 300, bottom: 330 }, room)).toBe(true);
  });

  it("keeps an answered proposal open to a changed mind (WP-2417)", () => {
    const offer = (over: Partial<Turn>) => turn({ kind: "proposal", nodes: ["b"], tip: "b", current: false, ...over });
    expect(stateText(offer({ answer: "declined" }), "a", false)).toBe("declined");
    // accepted, then stepped back from by any route: never "declined"
    expect(stateText(offer({ answer: "accepted" }), "a", false)).toBe("you left it");
    expect(stateText(offer({ answer: "accepted", current: true }), "c", false)).toBe("accepted");
    expect(stateText(offer({ answer: "accepted", current: true }), "b", false)).toBe("current");
    expect(stateText(offer({}), "a", true)).toBe("waiting");
    expect([offer({ answer: "declined" }), offer({ answer: "accepted" }), offer({ answer: "accepted", current: true }),
            offer({}), turn({ current: false })].map(isLeft)).toEqual([true, true, false, false, false]);
    // offered again under its own step (WP-2404): its old answer is blank, and it waits
    expect(stateText(offer({ answer: "" }), "a", true)).toBe("waiting");
    expect(isLeft(offer({ answer: "" }))).toBe(false);
    // a → b is the offer, a → c the person's own work since
    const nodes = new Map([["a", []], ["b", ["a"]], ["c", ["a"]]].map(([id, parents]) => [id, { id, parents }])) as any;
    expect(movedOnText(offer({}), "a", nodes)).toBe("");
    expect(movedOnText(offer({}), "c", nodes)).toMatch(/Your later steps stay in History/);
  });

  it("says each reason in one sentence, and the notice by its title", () => {
    for (const words of Object.values(HELD_WORDS)) expect(words).toMatch(/^[A-Z][^.]*\.$/);
    expect(noticeText({ state: "current", node: "n", title: "A try", why: "because" }))
      .toBe("Agent's fit is current: A try");
  });
});

describe("where two fits differ most (WP-2398)", () => {
  it("is in esd, on the channels both have", () => {
    const n = 100, tt = Float64Array.from({ length: n }, (_, i) => 10 + i);
    const fitted = Int32Array.from({ length: n }, (_, i) => i);
    const zero = new Float64Array(n), delta = new Float64Array(n);
    const curves = { header: { fit: true }, arrays: { two_theta: tt, y_obs: zero, kept: fitted, fitted,
                                                      y_calc: zero, delta: zero } } as any;
    delta[40] = 3; delta[70] = -8;
    const [lo, hi] = differsMost(curves, { tt, delta })!;
    expect((lo + hi) / 2).toBeCloseTo(80);
    // part of the pattern alone
    const [a, b] = differsMost(curves, { tt: tt.slice(0, 60), delta: delta.slice(0, 60) })!;
    expect((a + b) / 2).toBeCloseTo(50);
    expect(differsMost(curves, { tt, delta: zero })).toBeNull();
    expect(differsMost(null, { tt, delta })).toBeNull();
    // a synchrotron's step of 0.0005°: each channel meets itself, not its neighbour
    const fine = Float64Array.from({ length: 400 }, (_, i) => 5 + i * 0.0005);
    const noise = fine.map((_, i) => Math.sin(i * 7));
    const same = { arrays: { ...curves.arrays, two_theta: fine, fitted: Int32Array.from(fine.keys()), delta: noise } } as never;
    expect(differsMost(same, { tt: fine.map((x) => Number(x.toFixed(5))), delta: noise })).toBeNull();
  });
});

describe("what an attached agent sees, on the status bar (WP-2401)", () => {
  const seen = (over: Partial<Seen> = {}): Seen => ({ graph: "pattern", two_theta: null, selected: [],
    selected_peak: null, pattern_label: null, withheld: [], turned_off: false, ...over });
  const named = new Map([["phases.0.atoms.O4", "atom O1"], ["phases.0.cell.a", "a"]]);
  const said = (over: Partial<Seen>) => seesText(seen(over), named, "Pattern").replace("Agent sees: ", "");

  it("names the range and the one thing selected, as the window does", () => {
    expect(said({ two_theta: [24, 31], selected: ["phases.0.atoms.O4"] })).toBe("24.0–31.0° 2θ, atom O1");
    expect(said({ selected: ["phases.0.atoms.O4", "phases.0.cell.a"] })).toBe("2 selected");
    expect(said({ two_theta: [24, 31], selected_peak: 25.816 })).toBe("24.0–31.0° 2θ, peak at 25.82°");
    expect(said({ pattern_label: "T300" })).toBe("pattern T300");
  });

  it("names the graph where nothing is chosen, since the agent reads that too", () => {
    expect(said({})).toBe("Pattern graph");
    expect(seesText(seen({ graph: null }), named, null)).toBe("Agent sees: no graph");
    expect(choseSomething(seen())).toBe(false);
  });

  it("says what is withheld, and takes no second × for it", () => {
    const kept = { selected: null, withheld: ["two_theta", "selected"] };
    expect(said(kept)).toBe("Pattern graph, range and selection withheld");
    expect(choseSomething(seen(kept))).toBe(false);
    expect(said({ selected: ["phases.0.cell.a"], withheld: ["two_theta"] })).toBe("a, range withheld");
    expect(said({ two_theta: [24, 31], selected: null, withheld: ["selected"] })).toBe("24.0–31.0° 2θ, selection withheld");
  });
});
