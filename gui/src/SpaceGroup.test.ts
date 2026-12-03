// @vitest-environment jsdom
// WP-2250: `SpaceGroup.svelte` (the start screen, the New project dialog) drew
// `lib/symmetry.ts:symbolTokens`'s tokens until WP-2250 routed it through
// `lib/spacegroup.ts:typesetSpaceGroup`. `test-SpaceGroupOld.svelte` is the
// component and that parser as they stood on c7fc24447. Both are mounted for
// every symbol the package spells and must write the same markup, so the
// component draws the same pixels, bar the setting: the maintainer ruled on
// 2026-12-03 (question 2) that it is set small in the serif face, inside the
// symbol, so the old markup's muted setting is moved there before comparing.
// Delete both when he rules on question 1.
import { readFileSync } from "node:fs";

import { flushSync, mount, unmount } from "svelte";
import { describe, expect, it } from "vitest";

import SpaceGroup from "./SpaceGroup.svelte";
import SpaceGroupOld from "./test-SpaceGroupOld.svelte";

// a jsdom test's module URL is vite's `/@fs/…`, so drop that prefix
const CORPUS: { space_groups: string[] } = JSON.parse(readFileSync(decodeURIComponent(
  new URL("../../tests/data/gui/space_group_symbols.json", import.meta.url).pathname)
  .replace(/^\/@fs/, ""), "utf8"));

/** Spellings no table entry has, which a stored or typed symbol may. */
const EDGES = ["", "  P 1  ", "P 1:", "R -3 c: H", " R -3 c :H ", "P 21/c", "Pbca", "P 1:2:3"];

function markup(component: typeof SpaceGroup, symbol: string): string {
  const target = document.createElement("div");
  document.body.append(target);
  const app = mount(component, { target, props: { symbol } });
  flushSync();
  // Svelte's block anchors are comments, which draw nothing
  const html = target.innerHTML.replace(/<!--[^]*?-->/g, "");
  unmount(app);
  target.remove();
  return html;
}

/** The old markup with its setting where question 2's ruling puts it. */
function settingInside(html: string): string {
  return html.replace(/<\/span><span class="muted"> ?:([^<]*)<\/span>$/, "<small>:$1</small></span>");
}

describe("SpaceGroup.svelte through the one typesetter (WP-2250)", () => {
  it("writes the markup it wrote before, for every symbol the package spells", () => {
    expect(CORPUS.space_groups.length).toBeGreaterThan(1000);
    const differ = [...CORPUS.space_groups, ...EDGES].filter((symbol) =>
      markup(SpaceGroup, symbol) !== settingInside(markup(SpaceGroupOld, symbol)));
    expect(differ).toEqual([]);
  // ~2300 mounts take under a second alone; the limit is a runaway guard for a
  // machine running suites side by side, where vitest's 5 s default tripped
  }, 60_000);

  it("sets the setting small inside the symbol, in its face (question 2)", () => {
    expect(markup(SpaceGroup, "R -3 c:H"))
      .toBe('<span class="sg"><i>R</i><span class="bar">3</span><i>c</i><small>:H</small></span>');
    expect(markup(SpaceGroupOld, "R -3 c:H"))
      .toBe('<span class="sg"><i>R</i><span class="bar">3</span><i>c</i></span><span class="muted">:H</span>');
  });

  it("is held to something: the old markup italicises and bars", () => {
    expect(markup(SpaceGroupOld, "F m -3 m"))
      .toBe('<span class="sg"><i>F</i><i>m</i><span class="bar">3</span><i>m</i></span>');
  });
});
