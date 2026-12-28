// @vitest-environment jsdom
// WP-2250: every typeset symbol in the GUI is drawn by `SpaceGroup.svelte`, so
// its markup is the whole drawing bar app.css's `.sg` sheet. The maintainer's
// rulings of 2026-12-03 are pinned here: neighbouring letters are one italic
// run (question 1), and the setting is set small inside the symbol (question 2).
import { readFileSync } from "node:fs";

import { flushSync, mount, unmount } from "svelte";
import { describe, expect, it } from "vitest";

import SpaceGroup from "./SpaceGroup.svelte";

// a jsdom test's module URL is vite's `/@fs/…`, `/@fs/C:/…` on Windows, so drop that prefix
const CORPUS: { space_groups: string[]; extinction_symbols: string[] } = JSON.parse(readFileSync(
  decodeURIComponent(new URL("../../tests/data/gui/space_group_symbols.json", import.meta.url).pathname)
    .replace(/^\/@fs(?:\/(?=[A-Za-z]:\/))?/, ""), "utf8"));

function markup(symbol: string): string {
  const target = document.createElement("div");
  document.body.append(target);
  const app = mount(SpaceGroup, { target, props: { symbol } });
  flushSync();
  // Svelte's block anchors are comments, which draw nothing
  const html = target.innerHTML.replace(/<!--[^]*?-->/g, "");
  unmount(app);
  target.remove();
  return html;
}

describe("SpaceGroup.svelte, the one drawing of a symbol (WP-2250)", () => {
  it("sets neighbouring letters as one italic run (question 1)", () => {
    expect(markup("F m -3 m")).toBe(
      '<span class="sg" aria-label="F m -3 m"><i>Fm</i><span class="bar">3</span><i>m</i></span>');
  });

  it("sets the setting small inside the symbol (question 2)", () => {
    expect(markup("R -3 c:H")).toBe(
      '<span class="sg" aria-label="R -3 c:H"><i>R</i><span class="bar">3</span><i>c</i><small>:H</small></span>');
  });

  it("subscripts a screw axis and dashes an extinction symbol's empty position", () => {
    expect(markup("P 63/m")).toBe('<span class="sg" aria-label="P 63/m"><i>P</i>6<sub>3</sub>/<i>m</i></span>');
    expect(markup("P n - a")).toBe('<span class="sg" aria-label="P n - a"><i>Pn</i>–<i>a</i></span>');
  });

  it("draws a label for an unnamed group as its symbol, then the bracket upright (WP-2221)", () => {
    expect(markup("R-3m [unnamed in 2a,a+b,a+c]")).toBe(
      '<span class="sg" aria-label="R-3m [unnamed in 2a,a+b,a+c]"><i>R</i><span class="bar">3</span>'
      + '<i>m</i> [unnamed in 2a,a+b,a+c]</span>');
    expect(markup("62")).toBe('<span class="sg" aria-label="62">62</span>');
  });

  it("writes no space and no split italic run for any symbol the package spells", () => {
    const all = [...CORPUS.space_groups, ...CORPUS.extinction_symbols];
    expect(all.length).toBeGreaterThan(1200);
    const bad = all.filter((symbol) => {
      const html = markup(symbol);
      const text = html.replace(/<[^>]*>/g, "");
      return html.includes("</i><i>") || /\s/.test(text);
    });
    expect(bad).toEqual([]);
  // ~1400 mounts take under a second alone; the limit is a runaway guard for a
  // machine running suites side by side, where vitest's 5 s default tripped
  }, 60_000);
});
