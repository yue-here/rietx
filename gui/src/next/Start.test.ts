// @vitest-environment jsdom
// The start screen's recent list (WP-2386): five rows, and the rest on request,
// so the examples stay near the top. What fits a window is the browser
// check's (`tests/test_gui_start_browser.py`).
import { flushSync, mount, tick, unmount } from "svelte";
import { afterEach, expect, it } from "vitest";

import Start from "./Start.svelte";

let app: ReturnType<typeof mount> | null = null;

function start(n: number) {
  app = mount(Start, { target: document.body, props: {
    recent: Array.from({ length: n }, (_, i) => ({
      path: `/w/p${i}.rex`, name: `p${i}.rex`, opened_utc: "", phases: [], missing: false })),
    examples: [{ name: "fap", title: "Fluorapatite", description: "A pattern.", built: false }],
  } });
  flushSync();
}

const rows = () => [...document.querySelectorAll<HTMLElement>('li[data-key^="r:"]')]
  .map((li) => li.querySelector(".name")!.textContent);
const rest = () => document.querySelector<HTMLButtonElement>("button[aria-expanded]:not(.more)");

afterEach(() => {
  if (app) unmount(app);
  app = null;
  document.body.replaceChildren();
});

it("shows every recent project up to five, with no button", () => {
  start(5);
  expect(rows()).toHaveLength(5);
  expect(rest()).toBeNull();
});

it("leaves the Recent heading out when there are none", () => {
  start(0);
  expect([...document.querySelectorAll("h2")].map((h) => h.textContent)).toEqual(["Examples"]);
});

it("shows five of a longer list, then all of it, then five again", async () => {
  start(7);
  expect(rows()).toEqual(["p0", "p1", "p2", "p3", "p4"]);
  expect(rest()!.textContent).toBe("Show all 7");
  rest()!.click();
  await tick();
  await tick();
  expect(rows()).toHaveLength(7);
  expect(document.activeElement!.closest<HTMLElement>("li")!.dataset.key).toBe("r:/w/p5.rex");
  expect(rest()!.textContent).toBe("Show fewer");
  rest()!.click();
  flushSync();
  expect(rows()).toHaveLength(5);
});
