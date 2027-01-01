import { readFileSync, readdirSync } from "node:fs";
import { parse } from "svelte/compiler";
import { describe, expect, it } from "vitest";

import { TIP_GAP, anchor, place, roomBeside } from "./tooltip";

const view = { width: 800, height: 600 };
const size = { width: 120, height: 40 };

describe("a tooltip's place", () => {
  it("is under its control, centred on it", () => {
    expect(place({ left: 300, top: 10, width: 40, height: 28 }, size, view))
      .toEqual({ left: 260, top: 38 + TIP_GAP });
  });
  it("is above it where the window has no room below", () => {
    const at = place({ left: 300, top: 572, width: 40, height: 28 }, size, view);
    expect(at.top + size.height).toBe(572 - TIP_GAP);
  });
  it("is beside a column's icon, and never outside the window", () => {
    expect(place({ left: 0, top: 100, width: 44, height: 36 }, size, view, "right"))
      .toEqual({ left: 44 + TIP_GAP, top: 98 });
    for (const left of [0, 780]) {
      const at = place({ left, top: 0, width: 20, height: 20 }, size, view);
      expect(at.left).toBeGreaterThanOrEqual(0);
      expect(at.left + size.width).toBeLessThanOrEqual(view.width);
    }
  });
  it("has the room right of a column to wrap in", () => {
    expect(roomBeside({ left: 0, top: 0, width: 236, height: 500 }, view)).toBe(800 - 4 - 236 - TIP_GAP);
    expect(roomBeside({ left: 0, top: 0, width: 900, height: 500 }, view)).toBe(0);
  });
  it("goes by the pointer over a region, and by the control over a button", () => {
    const plot = { left: 0, top: 0, width: 700, height: 400 };
    expect(anchor(plot, { x: 350, y: 200 })).toEqual({ left: 350, width: 0, top: 200, height: 14 });
    const button = { left: 10, top: 10, width: 40, height: 28 };
    expect(anchor(button, { x: 12, y: 12 })).toEqual(button);
    expect(anchor(plot, null)).toEqual(plot);
  });
});

/** Every control says what it does (the maintainer, 2026-12-21: "I do think
 *  everything needs a tooltip"), in each state it can be in. Read off Svelte's
 *  own parse, so no formatting hides a control. */
describe("every control has a tooltip", () => {
  const SRC = `${process.cwd()}/src/`;
  const CONTROLS = ["button", "input", "select", "summary", "textarea"];
  /** a control with no tooltip, and why */
  const NONE: Record<string, string> = {
    "panels/Palette.svelte": "the palette is a list of commands in words, each with its shortcut",
  };
  type Node = Record<string, any>;
  const attr = (el: Node, name: string): Node | undefined =>
    (el.attributes ?? []).find((a: Node) => a.type === "Attribute" && a.name === name);
  const text = (a?: Node): string => (Array.isArray(a?.value) ? a!.value.map((v: Node) => v.data ?? "").join("") : "");

  /** Can this expression come out empty? Its branches are read, not its names. */
  function empty(e: Node | undefined): boolean {
    if (!e) return true;
    if (e.type === "Literal") return e.value === null || e.value === "";
    if (e.type === "Identifier") return e.name === "undefined";
    if (e.type === "ConditionalExpression") return empty(e.consequent) || empty(e.alternate);
    if (e.type === "LogicalExpression") return empty(e.right);
    return false;
  }
  function told(el: Node): boolean {
    const title = attr(el, "title");
    if (!title) return false;
    const v = title.value;
    if (Array.isArray(v)) return v.some((part: Node) => part.type !== "Text" || part.data.trim());
    return v !== true && !empty(v.expression);
  }
  /** a menu row is words, with its shortcut beside them; an axis and a tick row
   *  draw their own tip; a hidden file field is opened by a button */
  function exempt(el: Node): boolean {
    return text(attr(el, "role")).startsWith("menuitem") || /tip/.test(JSON.stringify(attr(el, "aria-describedby") ?? ""))
      || (text(attr(el, "type")) === "file" && /hidden/.test(text(attr(el, "class"))));
  }

  function untold(source: string): string[] {
    const found: string[] = [];
    const walk = (node: any, label: Node | null) => {
      if (!node || typeof node !== "object") return;
      if (Array.isArray(node)) return node.forEach((n) => walk(n, label));
      if (node.type === "RegularElement") {
        if (CONTROLS.includes(node.name) && !told(node) && !exempt(node) && !(label && told(label))) {
          found.push(source.slice(node.start, source.indexOf("\n", node.start)).trim());
        }
        if (node.name === "label") label = node;
      }
      for (const [key, child] of Object.entries(node)) if (key !== "attributes") walk(child, label);
    };
    walk(parse(source, { modern: true }).fragment, null);
    return found;
  }

  it("on every panel", () => {
    const missing: Record<string, string[]> = {};
    let controls = 0;
    for (const dir of ["next", "panels"]) {
      for (const file of readdirSync(SRC + dir).filter((f) => f.endsWith(".svelte"))) {
        const source = readFileSync(`${SRC}${dir}/${file}`, "utf-8");
        controls += source.match(/<(button|input|select|summary|textarea)\b/g)?.length ?? 0;
        const found = untold(source);
        if (found.length && !NONE[`${dir}/${file}`]) missing[`${dir}/${file}`] = found;
      }
    }
    expect(controls).toBeGreaterThan(300);
    expect(missing).toEqual({});
  });

  it("and sees one that is missing, or empty in one state", () => {
    expect(untold("<button>Go</button>")).toHaveLength(1);
    expect(untold('<button title={a ? "Go" : null}>Go</button>')).toHaveLength(1);
    expect(untold('<button title={why || undefined}>Go</button>')).toHaveLength(1);
    expect(untold('<button title={why ?? "Go there"}>Go</button>')).toHaveLength(0);
    expect(untold('<label title="Show it"><input type="checkbox" />It</label>')).toHaveLength(0);
  });
});
