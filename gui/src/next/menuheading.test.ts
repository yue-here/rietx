// @vitest-environment jsdom
// A menu's group heading (WP-2378): the Plan menu heads its saved plans
// "Plans" and its presets "rietx presets", the prototype's words. A heading
// is no row: the menu's first focus, Tab and a click pass it by, and a screen
// reader reads it as the name of the group under it.
import { flushSync, mount, unmount } from "svelte";
import { afterEach, describe, expect, it, vi } from "vitest";

import Menu, { menuBlocks, type MenuLine } from "./Menu.svelte";

const ITEMS: MenuLine[] = [
  { heading: "Plans" }, { id: "a", label: "Cell only" },
  { heading: "rietx presets" }, { id: "b", label: "McCusker default" }, { id: "c", label: "Pawley" },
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
      { heading: "Plans", rows: [{ id: "a", label: "Cell only" }] },
      { heading: "rietx presets", rows: [{ id: "b", label: "McCusker default" }, { id: "c", label: "Pawley" }] },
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
    expect(headings.map((h) => h.textContent)).toEqual(["Plans", "rietx presets"]);
    for (const h of headings) {
      expect(h.getAttribute("role")).toBeNull();
      expect(h.getAttribute("aria-hidden")).toBe("true");
    }
    // a screen reader reads each heading as its group's name
    const groups = [...menu.querySelectorAll<HTMLElement>('[role="group"]')];
    const name = (g: HTMLElement) => document.getElementById(g.getAttribute("aria-labelledby")!)?.textContent;
    expect(groups.map(name)).toEqual(["Plans", "rietx presets"]);
    expect([...groups[1].querySelectorAll("button")].map((b) => b.textContent?.trim()))
      .toEqual(["McCusker default", "Pawley"]);
    // a click on a heading chooses nothing and leaves the menu open
    headings[0].click();
    expect(onchoose).not.toHaveBeenCalled();
    expect(onclose).not.toHaveBeenCalled();
  });
});
