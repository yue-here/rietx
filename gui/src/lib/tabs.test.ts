/** The page's strips, written out for the manual to be held to (WP-1017).
 *
 * The `fnmatch`/`controls` mechanism with the authorities swapped. There,
 * python owns the vocabulary and TypeScript replays a committed corpus to
 * prove the form states it. Here the strips are the *app's* — no python
 * object knows the panels exist — so this side writes the corpus and
 * `tests/test_gui_manual.py` reads it, failing when a GUI chapter does not
 * name a tab, a workflow or a workflow's step.
 *
 * The corpus is the rebuilt page's (`next/tabs.ts`, `lib/workflows.ts`),
 * since the manual describes the page `/` serves from the swap on (WP-2378).
 *
 * Writing rather than asserting is deliberate: a renamed panel should update
 * the corpus and fail the *manual*, which is the file that is now wrong. A
 * committed corpus also keeps the python suite node-free, the same property
 * `test_gui_dist.py` protects for the built dist.
 */
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";

import { describe, expect, it } from "vitest";

import { BOTTOM_TABS, GRAPH_TABS, MODEL_TABS } from "../next/tabs";
import { WORKFLOWS } from "./workflows";

const CORPUS = resolve(__dirname, "../../../tests/data/gui/panels.json");

const STRIPS = { tabs: MODEL_TABS, graph_tabs: GRAPH_TABS, bottom_tabs: BOTTOM_TABS } as const;

/** The built workflows and their steps: an unbuilt one says so on the page,
 *  and the manual names it once without describing its steps. */
const BUILT = WORKFLOWS.filter((w) => !w.steps || w.built);

describe("the panel corpus", () => {
  it("writes the live strips for the python suite", () => {
    const payload = {
      _comment:
        "Written by gui/src/lib/tabs.test.ts from gui/src/next/tabs.ts and " +
        "gui/src/lib/workflows.ts. Do not edit: edit the strip. Read by " +
        "tests/test_gui_manual.py, which fails when a GUI chapter of the " +
        "manual does not name a tab, a workflow or a step.",
      ...Object.fromEntries(
        Object.entries(STRIPS).map(([key, strip]) => [
          key, strip.map((tab) => ({ id: tab.id, label: tab.label })),
        ]),
      ),
      workflows: BUILT.map((w) => ({
        id: w.id, label: w.name, steps: (w.steps ?? []).map((s) => s.name),
      })),
    };
    mkdirSync(dirname(CORPUS), { recursive: true });
    writeFileSync(CORPUS, `${JSON.stringify(payload, null, 2)}\n`, "utf8");

    const back = JSON.parse(readFileSync(CORPUS, "utf8"));
    for (const [key, strip] of Object.entries(STRIPS)) {
      expect(back[key].map((t: { label: string }) => t.label)).toEqual(strip.map((t) => t.label));
    }
    expect(back.workflows.map((w: { label: string }) => w.label)).toEqual(BUILT.map((w) => w.name));
  });

  it("has an id and a label on every tab, and no duplicates within a strip", () => {
    // The corpus is keyed by label in the manual, so two tabs of one strip
    // sharing one would make a chapter that names it cover both by accident.
    for (const strip of Object.values(STRIPS)) {
      const labels = strip.map((t) => t.label);
      const ids = strip.map((t) => t.id);
      expect(new Set(labels).size).toBe(labels.length);
      expect(new Set(ids).size).toBe(ids.length);
      for (const tab of strip) {
        expect(tab.label.length).toBeGreaterThan(0);
        expect(tab.id.length).toBeGreaterThan(0);
      }
    }
  });
});
