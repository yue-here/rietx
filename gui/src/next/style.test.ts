// The rebuilt page starts in sentence case (WP-2215, carrying WP-2201's guard).
// The maintainer's rulings of 2026-11-06 and 2026-11-09: a heading is set apart
// by weight, never by capitals and tracking. A selected tab keeps its weight
// (`gui/STYLE.md` § Type), since a bolder word is wider and moves what follows.
import { readFileSync, readdirSync } from "node:fs";
import { describe, expect, it } from "vitest";

const DIR = new URL(".", import.meta.url).pathname;

function sheets(): Array<[string, string]> {
  const out: Array<[string, string]> = [];
  // files only: `static/` holds the fonts the second pass copies
  for (const name of readdirSync(DIR).sort()) {
    if (!/\.(css|svelte)$/.test(name)) continue;
    const text = readFileSync(DIR + name, "utf-8");
    if (name.endsWith(".css")) out.push([name, text]);
    else out.push([name, /<style>([\s\S]*?)<\/style>/.exec(text)?.[1] ?? ""]);
  }
  return out.map(([n, t]) => [n, t.replace(/\/\*[\s\S]*?\*\//g, "")]);
}

describe("the rebuilt page's stylesheets", () => {
  it("are read, next.css among them", () => {
    expect(sheets().map(([n]) => n)).toContain("next.css");
  });

  it("uppercase, capitalise, small-cap and track nothing", () => {
    const found: string[] = [];
    for (const [name, text] of sheets()) {
      for (const m of text.matchAll(/text-transform\s*:\s*(uppercase|capitalize)/g)) found.push(`${name}: ${m[0]}`);
      for (const m of text.matchAll(/letter-spacing\s*:\s*([0-9.]+)/g))
        if (Number(m[1]) > 0) found.push(`${name}: ${m[0]}`);
      for (const m of text.matchAll(/font-variant(-caps)?\s*:[^;]*small-caps/g)) found.push(`${name}: ${m[0]}`);
    }
    expect(found).toEqual([]);
  });

  it("turn off the uppercase heading rule today's app.css carries", () => {
    const next = sheets().find(([n]) => n === "next.css")![1];
    expect(next).toMatch(/h2,\s*h3\s*\{[^}]*text-transform:\s*none/);
  });

  // A component that declares its own family, italic or weight adds a style
  // the page's other text does not share, and enough of them read as chaos
  // (the maintainer on the History panes, 2026-12-02: "the mixture of fonts
  // and emphasis in the details panel is chaotic"). The roles are the
  // page's: words in the body's face and weight, a heading's weight from
  // `h3`, numbers and code through `.mono`. Setting a heading cell back to
  // the words' weight adds nothing, so `400`, `normal` and `inherit` pass.
  // The counts are what each file declared on 2026-12-02 (WP-2211), and they
  // may only fall: a file going down lowers its line here, and a file not
  // listed declares none. The sweep behind them is in WP-2211's handover.
  const ROLE_DECLARATIONS: Record<string, number> = {
    "ActionBar.svelte": 1, "Ask.svelte": 1, "Background.svelte": 2, "Candidates.svelte": 4,
    "Console.svelte": 2, "Frame.svelte": 1, "HelpBox.svelte": 2, "Indexing.svelte": 3,
    "Instrument.svelte": 2, "Interactive.svelte": 2, "Keys.svelte": 1, "Params.svelte": 7,
    "Pattern.svelte": 2, "PeakFits.svelte": 3, "Peaks.svelte": 2, "Plan.svelte": 7,
    "Series.svelte": 3, "SeriesMap.svelte": 1, "SeriesTrends.svelte": 2, "Settings.svelte": 1,
    "SpaceGroup.svelte": 1, "Start.svelte": 2, "Structure.svelte": 4,
  };

  const resets = /^(font-weight\s*:\s*(400|normal|inherit)|font-style\s*:\s*(normal|inherit)|font(-family)?\s*:\s*inherit)$/;

  it("add no family, italic or weight of a component's own past what each had", () => {
    const over: string[] = [];
    for (const [name, text] of sheets()) {
      if (!name.endsWith(".svelte")) continue;
      const roles = [...text.matchAll(/(?<![\w-])(font-family|font-style|font-weight|font)\s*:\s*([^;}]+)/g)]
        .map((m) => `${m[1]}: ${m[2].trim()}`)
        .filter((d) => !resets.test(d));
      if (roles.length > (ROLE_DECLARATIONS[name] ?? 0)) over.push(`${name}: ${roles.join("; ")}`);
    }
    expect(over).toEqual([]);
  });

  it("would see a component's own family and weight, and pass a reset", () => {
    expect(resets.test("font-weight: 400")).toBe(true);
    expect(resets.test("font-weight: 500")).toBe(false);
    expect(resets.test("font-family: var(--mono-family)")).toBe(false);
  });

  it("never change a tab's weight when it is selected", () => {
    const next = sheets().find(([n]) => n === "next.css")![1];
    const selected = /\.tab\[aria-selected="true"\][^{]*\{([^}]*)\}/.exec(next)![1];
    expect(selected).not.toMatch(/font-weight/);
  });
});
