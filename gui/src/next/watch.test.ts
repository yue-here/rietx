// @vitest-environment jsdom
import { mount, unmount } from "svelte";
import { describe, expect, it, vi } from "vitest";

import type { RunState } from "../lib/stream";
import { GUARD } from "../test-guard";
import WatchBar from "./WatchBar.svelte";
import { cutShort, looks, watchWords, wentWrong, type Watch } from "./watch";

const watch = (over: Partial<Watch> = {}): Watch => ({
  path: "/w/fap.rex", log: "a", waiting: false, folder: false, drawn_stage: null, following: true, live_head: "n0004",
  n_nodes: 5, fresh: 0, settings: 1, reads: 1, run: null, unreadable: null, ...over });
const ended = (state: string, kind: "fit" | "series" = "fit") => watch({ run: { state, name: null, project: null,
  id: "r", created: 0, stoppable: false, kind, landed: null, drawn: null } });

describe("the watching window's words (WP-2391)", () => {
  it("say what the other process is doing, or last did", () => {
    expect(watchWords(watch({ waiting: true }), null)).toBe("");
    expect(watchWords(watch(), null)).toBe("No fit yet");
    expect(watchWords(ended("done"), null)).toBe("Last fit finished");
    const idle = { state: "idle", run: { rwp: 0.0932, elapsed: 12.34 } } as RunState;
    expect(watchWords(ended("done"), idle)).toBe("Last fit finished: Rwp 9.32 %, 12.3 s");
    expect(watchWords(ended("failed"), idle)).toBe("Last fit failed");
    expect(watchWords(ended("failed"), null)).toBe("Last fit failed");
    expect(watchWords(ended("cancelled"), null)).toBe("Last fit stopped");
    expect(watchWords(ended("abandoned"), null)).toBe("Last fit ended without finishing");
    // beside an older step, which is a fit too
    expect(watchWords({ ...ended("done"), following: false }, idle))
      .toBe("Newest fit finished: Rwp 9.32 %, 12.3 s");
    // a run picked in a folder is the one on screen, whatever came after it
    expect(watchWords({ ...ended("done"), following: false, folder: true }, idle))
      .toBe("Fit finished: Rwp 9.32 %, 12.3 s");
    expect(watchWords({ ...ended("cancelled", "series"), following: false, folder: true }, idle)).toBe("Series stopped");
    expect(watchWords(watch({ unreadable: "no such file" }), null)).toBe("Not read: no such file");
  });

  it("name the stage running, and the one drawn where it is another", () => {
    // a run counts a stage as it starts, and its curve lands as it ends
    const on = (at: number) => ({ state: "running",
      run: { stage: "cell", stage_index: at, n_stages: 5 } }) as RunState;
    const w = (over: Partial<Watch>) => ({ ...ended("running"), ...over });
    expect(watchWords(w({ drawn_stage: 2 }), on(3))).toBe("cell (3/5), showing stage 2");
    expect(watchWords(w({ drawn_stage: 3 }), on(3))).toBe("cell (3/5)");
    expect(watchWords(w({}), on(1))).toBe("cell (1/5), showing the step before this fit");
    // nothing is drawn yet, or the top bar names the older step picked
    expect(watchWords(w({ folder: true }), on(1))).toBe("cell (1/5)");
    expect(watchWords(w({ drawn_stage: 2, following: false }), on(3))).toBe("cell (3/5)");
    expect(watchWords(w({ drawn_stage: 2, following: false, folder: true }), on(3))).toBe("cell (3/5), showing stage 2");
    // a series counts its patterns, and its graphs name the one they draw
    expect(watchWords({ ...ended("running", "series"), drawn_stage: 1 }, on(3))).toBe("cell (3/5)");
  });

  it("say a series is one, and how far one that was cut short came", () => {
    const idle = { state: "idle", run: { rwp: 0.0932, elapsed: 12.34 } } as RunState;
    expect(watchWords(ended("done", "series"), idle)).toBe("Last series finished: 12.3 s");
    expect(cutShort(ended("failed", "series"), 3, 12)).toBe("Failed after 3 of 12 fits");
    expect(cutShort(ended("abandoned", "series"), 3, 12))
      .toBe("Ended without finishing, after 3 of 12 fits");
    expect(cutShort(ended("cancelled", "series"), 3, 12) + cutShort(null, 3, 12)).toBe("");
  });

  it("are in the danger colour only where something went wrong", () => {
    expect(["done", "cancelled", "failed", "abandoned"].map((s) => wentWrong(ended(s))))
      .toEqual([false, false, true, true]);
    expect(wentWrong(null)).toBe(false);
  });

  it("leave every command that changes something out of the palette", () => {
    for (const id of ["graphs", "stop", "model:plan", "graph:peaks", "theme:dark", "Pattern graph:zoom", "projects", "Runs:a1"])
      expect(looks(id), id).toBe(true);
    for (const id of ["refine", "apply", "revert", "stage", "free", "fix", "undo", "redo", "cycle",
                      "instrument", "spacegroup:0", "index", "new", "wf:series", "File:save", "Projects:/a.rex", "unheard"])
      expect(looks(id), id).toBe(false);
  });
});

describe("the top bar", () => {
  it("shows why a copy did not open", async () => {
    const target = document.createElement("div");
    const bar = mount(WatchBar, { target,
      props: { watch: watch(), name: "fap", shown: "n0004", oncopy: async () => "no room" } });
    [...target.querySelectorAll("button")].find((b) => b.textContent === "Open a working copy")!.click();
    await vi.waitFor(() => expect(target.querySelector(".bad")?.textContent).toBe("no room"), GUARD);
    expect(target.textContent).toContain("Following the newest step");
    void unmount(bar);
  });

  it("follows runs in a folder, and counts those that came since a pick", () => {
    const said = (over: Partial<Watch>) => {
      const target = document.createElement("div");
      const bar = mount(WatchBar, { target, props: { watch: watch({ folder: true, ...over }), name: "a" } });
      const live = [...target.querySelectorAll("button")].find((b) => b.textContent === "Back to live")!;
      const out = [target.querySelector(".what")!.textContent, live.disabled, target.querySelectorAll("button").length];
      void unmount(bar);
      return out;
    };
    expect(said({})).toEqual(["Following the newest run", true, 1]);
    expect(said({ following: false })).toEqual(["Showing this run", false, 1]);
    expect(said({ following: false, fresh: 1 })).toEqual(["Showing this run, 1 new run", false, 1]);
    expect(said({ following: false, fresh: 3 })[0]).toBe("Showing this run, 3 new runs");
  });
});
