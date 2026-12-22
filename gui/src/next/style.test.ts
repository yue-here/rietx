// The rebuilt page starts in sentence case (WP-2215, carrying WP-2201's guard).
// The maintainer's rulings of 2026-11-06 and 2026-11-09: a heading is set apart
// by weight, never by capitals and tracking. A selected tab keeps its weight
// (`gui/STYLE.md` § Type), since a bolder word is wider and moves what follows.
import { readFileSync, readdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const DIR = fileURLToPath(new URL(".", import.meta.url));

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
    "ActionBar.svelte": 1, "Ask.svelte": 1, "Background.svelte": 2, "Candidates.svelte": 2,
    "Console.svelte": 1, "Frame.svelte": 1, "HelpBox.svelte": 1, "Indexing.svelte": 1,
    "Instrument.svelte": 2, "Interactive.svelte": 2, "Keys.svelte": 1, "Params.svelte": 3,
    "Pattern.svelte": 2, "PeakFits.svelte": 3, "Peaks.svelte": 2, "Plan.svelte": 6,
    "Series.svelte": 1, "SeriesMap.svelte": 1, "SeriesTrends.svelte": 2, "Settings.svelte": 1,
    "Start.svelte": 2, "Structure.svelte": 4,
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

  // The maintainer's word of 2026-12-03, "We should strive for consistency on
  // font sizes": a pane's words, numbers, fields and controls are all at the
  // words' size. In a file listed here a size names `--text`, or `--text-xs`
  // for a number set in a ring (a stage's badge, a step's number), and never
  // the step below the words. A file joins the list when its pane is done
  // (WP-2211 History, WP-2252 the rest, WP-2253 the four panes open PRs held
  // back), and does not leave it.
  const ONE_SIZE = [
    "ActionBar.svelte", "Candidates.svelte", "Console.svelte", "HelpBox.svelte", "History.svelte",
    "Indexing.svelte", "Interactive.svelte", "Menu.svelte", "Params.svelte", "Pattern.svelte", "Plan.svelte",
    "Series.svelte", "SpaceGroup.svelte", "Text.svelte", "next.css",
  ];

  // The one size above the words a listed file may name: a Parameters band's
  // name at 17 px, the maintainer's reversal of 2026-12-03 ("the smaller name
  // looks bad", WP-2246 § Rulings).
  const ALSO: Record<string, string[]> = { "Params.svelte": ["var(--text-band)"] };

  function sizesIn(text: string): string[] {
    const out: string[] = [];
    for (const m of text.matchAll(/(?<![\w-])font-size\s*:\s*([^;}]+)/g)) out.push(m[1].trim());
    for (const m of text.matchAll(/(?<![\w-])font\s*:\s*([^;}]+)/g))
      for (const v of m[1].matchAll(/var\(--text[\w-]*\)|\d[\d.]*(px|em|rem|%)/g)) out.push(v[0]);
    return out;
  }

  it("set every listed pane at the words' size", () => {
    const all = sheets();
    const off: string[] = [];
    for (const [name, text] of all) {
      if (!ONE_SIZE.includes(name)) continue;
      for (const size of sizesIn(text))
        if (!["var(--text)", "var(--text-xs)", "inherit", ...(ALSO[name] ?? [])].includes(size))
          off.push(`${name}: ${size}`);
    }
    expect(ONE_SIZE.filter((n) => !all.some(([s]) => s === n))).toEqual([]);
    expect(off).toEqual([]);
  });

  it("would see a smaller step and a literal, in a shorthand too", () => {
    expect(sizesIn(".a { font-size: var(--text-sm); }")).toEqual(["var(--text-sm)"]);
    expect(sizesIn(".a { font: 400 13px / 1 serif; }")).toEqual(["13px"]);
    expect(sizesIn(".a { font: var(--text) / 1.5 var(--mono-family); }")).toEqual(["var(--text)"]);
  });

  it("would see a component's own family and weight, and pass a reset", () => {
    expect(resets.test("font-weight: 400")).toBe(true);
    expect(resets.test("font-weight: 500")).toBe(false);
    expect(resets.test("font-family: var(--mono-family)")).toBe(false);
  });

  // Yue, 2026-12-17: "the placeholder text in the text fields is in monospace
  // font. Why is that?" A number box sets its value in mono, and a placeholder
  // inherits its box's face. A placeholder is a word (`gui/STYLE.md` § Numbers
  // and words on screen), so one rule gives every placeholder the words' face.
  it("set every placeholder in the words' face, whatever face its box takes", () => {
    const next = sheets().find(([n]) => n === "next.css")![1];
    const rule = /input::placeholder,\s*textarea::placeholder\s*\{([^}]*)\}/.exec(next)![1];
    expect(rule).toMatch(/font-family:\s*var\(--sans-family\)/);
    expect(next).toMatch(/--sans-family:\s*"Instrument Sans"/);
  });

  it("never change a tab's weight when it is selected", () => {
    const next = sheets().find(([n]) => n === "next.css")![1];
    const selected = /\.tab\[aria-selected="true"\][^{]*\{([^}]*)\}/.exec(next)![1];
    expect(selected).not.toMatch(/font-weight/);
  });

  // Yue, 2026-12-17: the peak-picking settings' tickboxes differed from the
  // rest of the interface. They were native, so the platform filled them blue.
  it("draw every tickbox once, in next.css, and no panel tints its own", () => {
    const next = sheets().find(([n]) => n === "next.css")![1];
    expect(next).toMatch(/input\[type="checkbox"\]\s*\{[^}]*appearance:\s*none/);
    const own: string[] = [];
    for (const [name, text] of sheets()) {
      for (const m of text.matchAll(/([^{}]*)\{([^}]*)\}/g))
        if (/accent-color/.test(m[2]) && !/type="range"|type=range/.test(m[1])) own.push(`${name}: ${m[1].trim()}`);
    }
    expect(own).toEqual([]);
  });
});

describe("density reaches every bar (WP-2378)", () => {
  // `gui/STYLE.md` § Spacing and density: the type, the rows and the bars move
  // together. A bar whose height is a literal stays put at every stop, as the
  // graph title bar and the action bar did until 2026-12-17.
  const css = sheets();
  const next = css.find(([n]) => n === "next.css")![1];
  const block = (sel: string) => new RegExp(`${sel.replace(/[[\]"=]/g, "\\$&")}\\s*\\{([^}]*)\\}`).exec(next)?.[1] ?? "";
  const tokens = (body: string) => [...body.matchAll(/(--[\w-]+)\s*:/g)].map((m) => m[1]).sort();

  it("sets each height token at every stop", () => {
    const root = tokens(block(":root")).filter((t) => /-h$/.test(t));
    expect(root).toEqual(expect.arrayContaining(["--actions-h", "--bar-h", "--row-h", "--tab-h"]));
    for (const stop of ["reading", "compact"]) {
      const here = tokens(block(`:root[data-density="${stop}"]`)).filter((t) => /-h$/.test(t));
      expect(here, stop).toEqual(root);
    }
  });

  it("sizes the graph title bar and the action bar by those tokens", () => {
    expect(block(".ghead")).toMatch(/min-height:\s*var\(--bar-h\)/);
    const bar = css.find(([n]) => n === "ActionBar.svelte")![1];
    expect(/\.actions\s*\{([^}]*)\}/.exec(bar)?.[1]).toMatch(/min-height:\s*var\(--actions-h\)/);
  });
});
