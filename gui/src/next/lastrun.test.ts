import { describe, expect, it } from "vitest";

import { nodeLabel } from "../lib/history";
import { inStages, planCall, tickedCall } from "../lib/refine";
import type { RunState } from "../lib/stream";
import { lastRun, seconds, shiftText } from "./lastrun";

const MOVES = { rwp_before: 0.1041, n_free: 23, n_moved: 23, cycles: 3,
                max_shift: { esd: 4.21, path: "phases.0.cell.a" } };

function frame(run: Record<string, unknown>, state = "idle"): RunState {
  return { state, run: { kind: "stage", name: "cycle", status: "converged", elapsed: 0.204,
                         rwp: 0.0925, gof: 1.6, stage: null, stage_index: null, n_stages: 1,
                         completed_stages: ["cycle"], error: null, node_id: "n1",
                         moves: MOVES, ...run } } as unknown as RunState;
}

describe("the last run's line", () => {
  it("gives what ran, Rwp before and after, the largest shift, the cycles and the time", () => {
    expect(lastRun(frame({}))).toEqual({
      text: "Refined ticked: Rwp 10.41 → 9.25 %, largest shift 4.2 esd, 3 cycles, 0.20 s",
      detail: "The largest shift is phases.0.cell.a", failed: false });
  });

  it("gives one Rwp where the one before compares with nothing", () => {
    expect(lastRun(frame({ kind: "fit", name: "", completed_stages: ["a", "b"],
                           moves: { ...MOVES, rwp_before: null, cycles: 1 } }))!.text)
      .toBe("Ran plan, 2 stages: Rwp 9.25 %, largest shift 4.2 esd, 1 cycle, 0.20 s");
  });

  it("says when nothing changed, and when nothing was free", () => {
    const still = { ...MOVES, rwp_before: 0.0925, n_moved: 0, max_shift: null, cycles: 0 };
    expect(lastRun(frame({ kind: "fit", name: "", how: { ran: "one_stage" }, moves: still }))!.text)
      .toBe("Ran plan, in one stage: no value changed. The fit had already converged. Rwp 9.25 %, 0.20 s");
    expect(lastRun(frame({ moves: { ...still, n_free: 0 } }))!.text)
      .toBe("Nothing is ticked, so nothing was refined. Tick parameters, or press Run plan.");
    // at its limit of cycles the fit has not converged, whatever moved
    expect(lastRun(frame({ status: "max_iter", moves: still }))!.text)
      .toBe("Refined ticked: stopped at its limit of cycles, Rwp 9.25 → 9.25 %, 0 cycles, 0.20 s");
  });

  it("never says nothing was refined where intensities were", () => {
    // Le Bail and Pawley refine intensities that no parameter lists
    const still = { ...MOVES, rwp_before: 0.0925, n_free: 0, n_moved: 0, max_shift: null,
                    cycles: 1, intensities: true };
    expect(lastRun(frame({ moves: still }))!.text)
      .toBe("Refined ticked: Rwp 9.25 → 9.25 %, 1 cycle, 0.20 s");
    expect(lastRun(frame({ moves: { ...still, n_free: 4 } }))!.text)
      .toBe("Refined ticked: Rwp 9.25 → 9.25 %, 1 cycle, 0.20 s");
  });

  it("says what a stop kept", () => {
    const stopped = { kind: "fit", status: "cancelled", n_stages: 6, elapsed: 12.34, moves: null };
    expect(lastRun(frame({ ...stopped, completed_stages: ["a", "b"] }))!.text)
      .toBe("Stopped after 12.3 s. The model keeps the first 2 stages of 6.");
    expect(lastRun(frame({ ...stopped, completed_stages: [] }))!.text)
      .toBe("Stopped after 12.3 s. The model is as it was before the run.");
  });

  it("gives a failure its reason, for every kind of run", () => {
    const error = { message: "ValueError: no reflection in range" };
    expect(lastRun(frame({ status: "failed", error, moves: null }))).toEqual({
      text: "Refine ticked failed after 0.20 s: no reflection in range", detail: "", failed: true });
    expect(lastRun(frame({ kind: "index", status: "failed", error }))!.text)
      .toMatch(/^Indexing failed/);
  });

  it("is silent before a run, during one, and after a workflow's own", () => {
    expect(lastRun(null)).toBeNull();
    expect(lastRun(frame({ status: null }))).toBeNull();
    expect(lastRun(frame({}, "running"))).toBeNull();
    expect(lastRun(frame({ kind: "index" }))).toBeNull();
  });

  it("writes times and shifts to the figure a person reads", () => {
    expect([0.1649, 9.999, 59.96, 125.2].map(seconds)).toEqual(["0.16 s", "10.0 s", "1 min 0 s", "2 min 5 s"]);
    expect([0.003, 0.46, 159.7, 4000].map(shiftText))
      .toEqual(["under 0.01 esd", "0.46 esd", "160 esd", "over 1000 esd"]);
  });
});

describe("a run of Refine ticked, which is a fit", () => {
  const fit = { kind: "fit", name: "cycle", n_stages: 6, completed_stages: ["scale_bkg", "cell"],
                how: { ran: "stages" } };
  it("is named by the choice, finished, failed or stopped", () => {
    expect(lastRun(frame(fit))!.text).toMatch(/^Refined ticked: Rwp/);
    expect(lastRun(frame({ ...fit, status: "failed", error: { message: "ValueError: no line" } }))!.text)
      .toBe("Refine ticked failed after 0.20 s: no line");
    expect(lastRun(frame({ ...fit, status: "cancelled" }))!.text)
      .toBe("Stopped after 0.20 s. The model keeps the first 2 stages of 6.");
  });
  it("is never Run plan", () => {
    expect(lastRun(frame({ ...fit, name: "" }))!.text).toMatch(/^Ran plan/);
  });
});

describe("the two runs", () => {
  it("walks the stages unless the project says otherwise", () => {
    expect(inStages(null)).toBe(true);
    expect(inStages({ doc: { ui: {} } })).toBe(true);
    expect(inStages({ doc: { ui: { in_stages: false } } })).toBe(false);
  });

  it("is one Python call each", () => {
    expect(tickedCall(true)).toBe("p.fit()");
    expect(tickedCall(false)).toBe("p.fit(staged=False)");
    expect(tickedCall(false, false)).toBe("p.fit(plan=rx.PlanSpec(stages=[...]), staged=False)  # the ticked parameters");
    expect(planCall({ doc: { plan: { stages: [] } } })).toBe("p.fit(plan=p.doc.plan)");
    expect(planCall({ doc: {} })).toBe('p.fit(plan="mccusker_default")');
    // every phase marked Pawley, which the project's mode does not say
    expect(planCall({ doc: { mode: "rietveld" }, method: "pawley" })).toBe('p.fit(plan="pawley_default")');
  });

  it("names a run of the first choice in History by its button", () => {
    const node = (name: string, turn_on: string[]) =>
      ({ id: "n1", kind: "stage", name, action: { kind: "stage", name, turn_on, turn_off: [] }, turn_on }) as any;
    expect(nodeLabel(node("cycle", []))).toBe("Refine ticked");
    expect(nodeLabel(node("cycle", ["phases.*"]))).toBe("cycle");
  });
});
