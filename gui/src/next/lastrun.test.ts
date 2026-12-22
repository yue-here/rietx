import { describe, expect, it } from "vitest";

import { nodeLabel } from "../lib/history";
import { refineChoice } from "../lib/refine";
import { planBlock } from "../lib/rxt";
import type { RunState } from "../lib/stream";
import { initial, reduce } from "../lib/sync";
import { lastRun, seconds, shiftText } from "./lastrun";
import { bracketed } from "./words";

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
      text: "Refined together: Rwp 10.41 → 9.25 %, largest shift 4.2 esd, 3 cycles, 0.20 s",
      detail: "The largest shift is phases.0.cell.a", failed: false });
  });

  it("gives one Rwp where the one before compares with nothing", () => {
    expect(lastRun(frame({ kind: "fit", name: "", name: "", completed_stages: ["a", "b"],
                           moves: { ...MOVES, rwp_before: null, cycles: 1 } }))!.text)
      .toBe("Staged, 2 stages: Rwp 9.25 %, largest shift 4.2 esd, 1 cycle, 0.20 s");
  });

  it("says when nothing changed, and when nothing was free", () => {
    const still = { ...MOVES, rwp_before: 0.0925, n_moved: 0, max_shift: null, cycles: 0 };
    expect(lastRun(frame({ kind: "fit", name: "", how: { ran: "one_stage" }, moves: still }))!.text)
      .toBe("Staged, in one stage: no value changed. The fit had already converged. Rwp 9.25 %, 0.20 s");
    expect(lastRun(frame({ moves: { ...still, n_free: 0 } }))!.text)
      .toBe("Refined together: no parameter is free, so nothing was refined.");
    // at its limit of cycles the fit has not converged, whatever moved
    expect(lastRun(frame({ status: "max_iter", moves: still }))!.text)
      .toBe("Refined together: stopped at its limit of cycles, Rwp 9.25 → 9.25 %, 0 cycles, 0.20 s");
  });

  it("never says nothing was refined where intensities were", () => {
    // Le Bail and Pawley refine intensities that no parameter lists
    const still = { ...MOVES, rwp_before: 0.0925, n_free: 0, n_moved: 0, max_shift: null,
                    cycles: 1, intensities: true };
    expect(lastRun(frame({ moves: still }))!.text)
      .toBe("Refined together: Rwp 9.25 → 9.25 %, 1 cycle, 0.20 s");
    expect(lastRun(frame({ moves: { ...still, n_free: 4 } }))!.text)
      .toBe("Refined together: Rwp 9.25 → 9.25 %, 1 cycle, 0.20 s");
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
      text: "Refining together failed after 0.20 s: no reflection in range", detail: "", failed: true });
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

describe("a run of Together, which is a fit", () => {
  const fit = { kind: "fit", name: "cycle", n_stages: 6, completed_stages: ["scale_bkg", "cell"],
                how: { ran: "stages" } };
  it("is named by the choice, finished, failed or stopped", () => {
    expect(lastRun(frame(fit))!.text).toMatch(/^Refined together: Rwp/);
    expect(lastRun(frame({ ...fit, status: "failed", error: { message: "ValueError: no line" } }))!.text)
      .toBe("Refining together failed after 0.20 s: no line");
    expect(lastRun(frame({ ...fit, status: "cancelled" }))!.text)
      .toBe("Stopped after 0.20 s. The model keeps the first 2 stages of 6.");
  });
  it("is never Staged", () => {
    expect(lastRun(frame({ ...fit, name: "" }))!.text).toMatch(/^Staged/);
  });
});

describe("the Refine choice", () => {
  it("is Staged unless the project says otherwise", () => {
    expect(refineChoice(null)).toBe("staged");
    expect(refineChoice({ doc: { ui: { refine: "ticked" } } })).toBe("ticked");
  });

  it("turns a title's own brackets into a comma", () => {
    expect(bracketed("Standard (profile only)")).toBe("Standard, profile only");
    expect(bracketed("my plan")).toBe("my plan");
  });

  it("names a run of the first choice in History by the bar's word", () => {
    const node = (name: string, turn_on: string[]) =>
      ({ id: "n1", kind: "stage", name, action: { kind: "stage", name, turn_on, turn_off: [] }, turn_on }) as any;
    expect(nodeLabel(node("cycle", []))).toBe("Together");
    expect(nodeLabel(node("cycle", ["phases.*"]))).toBe("cycle");
  });
});

describe("the plan block follows the choice in an edited buffer", () => {
  const ON = "rxt 1\nmode rietveld\n\nplan custom\nstage a  free x\n\nphase 0\n  scale 1\n";
  const OFF = "rxt 1\nmode rietveld\n\n# Together refines.\nplan none\n# plan custom\n# stage a  free x\n\nphase 0\n  scale 1\n";
  const at = (text: string, buffer: string) => reduce(
    reduce(initial(), { kind: "rendered", text, revision: "r1" }), { kind: "edited", text: buffer });
  const turned = (text: string, replace = false) =>
    ({ kind: "replanned", text, revision: "r2", replace }) as const;

  it("finds the block, its note included", () => {
    expect(planBlock(OFF.split("\n"))).toEqual({ from: 3, to: 7 });
    expect(planBlock(["rxt 1"])).toBeNull();
  });

  it("keeps an edit elsewhere", () => {
    const next = reduce(at(ON, ON.replace("scale 1", "scale 2")), turned(OFF));
    expect(next.buffer).toBe(OFF.replace("scale 1", "scale 2"));
    expect([next.phase, next.stale, next.revision]).toEqual(["dirty", false, "r2"]);
  });

  it("never drops an edit to the plan itself", () => {
    const typed = ON.replace("free x", "free y");
    const next = reduce(at(ON, typed), turned(OFF));
    expect([next.buffer, next.stale]).toEqual([typed, true]);
  });

  it("takes back a choice that was only typed", () => {
    const typed = OFF.replace("# plan custom\n# stage", "plan custom\nstage");
    const next = reduce(at(OFF, typed), turned(OFF, true));
    expect([next.buffer, next.phase]).toEqual([OFF, "clean"]);
  });

  it("puts back a block deleted whole, around an edit elsewhere", () => {
    const typed = "rxt 1\nmode rietveld\n\nphase 0\n  scale 2\n";
    const next = reduce(at(ON, typed), turned(ON, true));
    expect([next.buffer, next.stale]).toEqual([ON.replace("scale 1", "scale 2"), false]);
  });

  it("leaves a comment of the person's own that opens as a plan line does", () => {
    const note = "rxt 1\n# plan: cell first\nmode rietveld\nlimits 10 90\n";
    const typed = note + OFF.slice(OFF.indexOf("\n\n") + 1).replace("plan none", "plan custom\nstage a  free x");
    const next = reduce(at(OFF, typed), turned(OFF, true));
    expect(next.buffer).toBe(note + OFF.slice(OFF.indexOf("\n\n") + 1));
  });

  it("takes a block with a blank line typed inside it as one", () => {
    const typed = OFF.replace("# plan custom\n# stage", "\nplan custom\nstage");
    const next = reduce(at(OFF, typed), turned(OFF, true));
    expect([next.buffer, next.phase]).toEqual([OFF, "clean"]);
  });
});
