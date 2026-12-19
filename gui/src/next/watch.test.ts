// @vitest-environment jsdom
import { mount, unmount } from "svelte";
import { describe, expect, it, vi } from "vitest";

import type { RunState } from "../lib/stream";
import WatchBar from "./WatchBar.svelte";
import { looks, watchWords, wentWrong, type Watch } from "./watch";

const watch = (over: Partial<Watch> = {}): Watch => ({
  path: "/w/fap.rex", log: "a", waiting: false, following: true, live_head: "n0004",
  n_nodes: 5, fresh: 0, settings: 1, reads: 1, run: null, unreadable: null, ...over });
const ended = (state: string) => watch({ run: { state, label: "", id: "r", stoppable: false } });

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
    expect(watchWords(watch({ unreadable: "no such file" }), null)).toBe("Not read: no such file");
  });

  it("are in the danger colour only where something went wrong", () => {
    expect(["done", "cancelled", "failed", "abandoned"].map((s) => wentWrong(ended(s))))
      .toEqual([false, false, true, true]);
    expect(wentWrong(null)).toBe(false);
  });

  it("leave every command that changes something out of the palette", () => {
    for (const id of ["graphs", "stop", "model:plan", "graph:peaks", "theme:dark", "Pattern graph:zoom"])
      expect(looks(id), id).toBe(true);
    for (const id of ["refine", "apply", "revert", "stage", "free", "fix", "undo", "redo", "cycle",
                      "instrument", "spacegroup:0", "index", "new", "wf:series", "File:save", "unheard"])
      expect(looks(id), id).toBe(false);
  });
});

describe("the top bar", () => {
  it("shows why a copy did not open", async () => {
    const target = document.createElement("div");
    const bar = mount(WatchBar, { target,
      props: { watch: watch(), name: "fap", shown: "n0004", oncopy: async () => "no room" } });
    [...target.querySelectorAll("button")].find((b) => b.textContent === "Open a working copy")!.click();
    await vi.waitFor(() => expect(target.querySelector(".bad")?.textContent).toBe("no room"));
    expect(target.textContent).toContain("Following the newest step");
    void unmount(bar);
  });
});
