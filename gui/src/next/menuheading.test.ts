// @vitest-environment jsdom
// A menu's group heading (WP-2378): the Plan menu heads its saved plans
// "Saved plans" and its presets "Built-in plans" (the maintainer, 2026-12-18). A heading
// is no row: the menu's first focus, Tab and a click pass it by, and a screen
// reader reads it as the name of the group under it.
import { flushSync, mount, unmount } from "svelte";
import { afterEach, describe, expect, it, vi } from "vitest";

import Menu, { menuBlocks, type MenuLine } from "./Menu.svelte";
import menuSource from "./Menu.svelte?raw";

const ITEMS: MenuLine[] = [
  { heading: "Saved plans" }, { id: "a", label: "Cell only" },
  { heading: "Built-in plans" }, { id: "b", label: "McCusker default" }, { id: "c", label: "Pawley" },
  "-", { id: "d", label: "Plan settings…" },
];

let app: ReturnType<typeof mount> | null = null;
afterEach(() => {
  if (app) unmount(app);
  app = null;
  document.body.innerHTML = "";
});

describe("a menu's group heading", () => {
  it("gathers the rows after it, up to a separator or the next heading", () => {
    expect(menuBlocks(ITEMS)).toEqual([
      { heading: "Saved plans", rows: [{ id: "a", label: "Cell only" }] },
      { heading: "Built-in plans", rows: [{ id: "b", label: "McCusker default" }, { id: "c", label: "Pawley" }] },
      "-", { id: "d", label: "Plan settings…" },
    ]);
  });

  it("is skipped by the keyboard, names its group, and takes no click", () => {
    const onchoose = vi.fn(), onclose = vi.fn();
    app = mount(Menu, { target: document.body,
                        props: { at: { x: 0, y: 0 }, items: ITEMS, label: "Plan", onchoose, onclose } });
    flushSync();
    const menu = document.querySelector<HTMLElement>('[role="menu"]')!;
    // the menu opens with focus on its first row, never on a heading
    expect(document.activeElement?.textContent?.trim()).toBe("Cell only");
    // Tab walks the rows alone: a heading is no button and takes no tabindex
    const focusable = [...menu.querySelectorAll<HTMLElement>("button, [tabindex]")];
    expect(focusable.map((b) => b.textContent?.trim()))
      .toEqual(["Cell only", "McCusker default", "Pawley", "Plan settings…"]);
    const headings = [...menu.querySelectorAll<HTMLElement>(".heading")];
    expect(headings.map((h) => h.textContent)).toEqual(["Saved plans", "Built-in plans"]);
    for (const h of headings) {
      expect(h.getAttribute("role")).toBeNull();
      expect(h.getAttribute("aria-hidden")).toBe("true");
    }
    // a screen reader reads each heading as its group's name
    const groups = [...menu.querySelectorAll<HTMLElement>('[role="group"]')];
    const name = (g: HTMLElement) => document.getElementById(g.getAttribute("aria-labelledby")!)?.textContent;
    expect(groups.map(name)).toEqual(["Saved plans", "Built-in plans"]);
    expect([...groups[1].querySelectorAll("button")].map((b) => b.textContent?.trim()))
      .toEqual(["McCusker default", "Pawley"]);
    // a click on a heading chooses nothing and leaves the menu open
    headings[0].click();
    expect(onchoose).not.toHaveBeenCalled();
    expect(onclose).not.toHaveBeenCalled();
  });

  // gui/STYLE.md § Type: a heading is set apart by weight, and every step
  // moves with density. The step below the words moved with none (10.5 px at
  // all three stops) and set the words at regular weight, so a heading takes
  // the page's heading role instead (Yue, 2026-12-17: "I don't like the small
  // text for the plans and rietx preset headings").
  it("takes the page's heading role, at the words' size and the heading weight", () => {
    app = mount(Menu, { target: document.body,
                        props: { at: { x: 0, y: 0 }, items: ITEMS, label: "Plan", onchoose: () => {}, onclose: () => {} } });
    flushSync();
    expect([...document.querySelectorAll(".heading")].map((h) => h.tagName)).toEqual(["H3", "H3"]);
    const rule = /\.heading\s*\{([^}]*)\}/.exec(menuSource)![1];
    expect(rule).not.toMatch(/font-size|font-weight|font:/);
  });
});
