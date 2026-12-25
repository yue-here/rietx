// @vitest-environment jsdom
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, describe, expect, it } from "vitest";
import { escapeDrops } from "./typedbox";

afterEach(() => { document.body.innerHTML = ""; });

function boxed(text: string) {
  const box = document.createElement("input");
  box.value = text;
  document.body.append(box);
  const action = escapeDrops(box);
  box.focus();
  return { box, action };
}

const type = (box: HTMLInputElement, text: string) => {
  box.value = text;
  box.dispatchEvent(new Event("input", { bubbles: true }));
};
const press = (box: HTMLInputElement, key: string) => {
  const event = new KeyboardEvent("keydown", { key, bubbles: true, cancelable: true });
  box.dispatchEvent(event);
  return event;
};

describe("a box that takes its text when the focus leaves", () => {
  it("goes back on Escape, tells its binding, and is left", () => {
    const { box } = boxed("20.000");
    let bound = "20.000", heard = 0;
    box.addEventListener("input", () => (bound = box.value));
    document.addEventListener("keydown", () => (heard += 1), { once: true });
    type(box, "25");
    expect(bound).toBe("25");
    press(box, "Escape");
    expect([box.value, bound]).toEqual(["20.000", "20.000"]);
    expect(document.activeElement).toBe(document.body);
    expect(heard).toBe(0);
  });

  it("goes back to the last kept text, and leaves other keys alone", () => {
    const { box } = boxed("1");
    type(box, "2");
    press(box, "Enter");
    expect(box.value).toBe("2");
    box.dispatchEvent(new Event("change"));   // the browser's own on Enter
    type(box, "3");
    press(box, "Escape");
    expect(box.value).toBe("2");
  });

  it("lets go of the box", () => {
    const { box, action } = boxed("1");
    action.destroy();
    type(box, "2");
    press(box, "Escape");
    expect(box.value).toBe("2");
  });
});

/** The boxes of the page taken on their `change`, as the source writes them. */
function takenOnChange(): { file: string; tag: string }[] {
  const dir = join(process.cwd(), "src", "next");
  return readdirSync(dir).filter((f) => f.endsWith(".svelte")).flatMap((file) => {
    const text = readFileSync(join(dir, file), "utf8");
    // a tag's end is a `>` outside its braces, where an arrow function has one
    return [...text.matchAll(/<input\b(?:[^>{]|\{(?:[^{}]|\{[^{}]*\})*\})*>/g)]
      .map((m) => ({ file, tag: m[0] }))
      .filter(({ tag }) => /\bonchange=/.test(tag) && !/type="(?:checkbox|radio|range|file)"/.test(tag));
  });
}

describe("every box the page takes on its change", () => {
  it("drops its text on Escape, by the action or by the value popover's own keys", () => {
    const boxes = takenOnChange();
    expect(boxes.length).toBeGreaterThan(12);
    expect(boxes.filter(({ tag }) => !/use:escapeDrops|data-box=/.test(tag))).toEqual([]);
  });
});
