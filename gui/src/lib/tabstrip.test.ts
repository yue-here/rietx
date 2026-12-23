// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from "vitest";

import { tabListKey, tabStop } from "./tabstrip";

function strip(vertical = false) {
  document.body.innerHTML = `<div role="tablist" ${vertical ? 'aria-orientation="vertical"' : ""}>
    <button role="tab" id="a" aria-selected="true">A</button><button role="tab" id="b">B</button>
    <button role="tab" id="off" disabled>Off</button><button role="tab" id="c">C</button><button id="help">?</button></div>`;
  const list = document.querySelector<HTMLElement>("[role=tablist]")!;
  list.addEventListener("keydown", tabListKey);
  const picked = vi.fn();
  for (const t of list.querySelectorAll<HTMLElement>("[role=tab]")) t.addEventListener("click", () => picked(t.id));
  return picked;
}
const press = (key: string, more: KeyboardEventInit = {}) =>
  document.activeElement!.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true, cancelable: true, ...more }));
const focus = (id: string) => document.getElementById(id)!.focus();

afterEach(() => (document.body.innerHTML = ""));

describe("the keys of a strip of tabs", () => {
  it("move and pick along it, round its ends, over a disabled tab", () => {
    const picked = strip();
    focus("b");
    press("ArrowRight");
    expect(document.activeElement!.id).toBe("c");
    press("ArrowRight");
    expect(document.activeElement!.id).toBe("a");
    press("End");
    press("Home");
    // the tab already picked is focused and not clicked, which would hide its panel
    expect(picked.mock.calls.flat()).toEqual(["c", "c"]);
  });

  it("are ↑ and ↓ in a column, kept from the window's own", () => {
    const picked = strip(true), window_ = vi.fn();
    window.addEventListener("keydown", window_);
    focus("a");
    press("ArrowRight");
    expect(document.activeElement!.id).toBe("a");
    expect(window_).toHaveBeenCalledTimes(1);
    press("ArrowDown");
    expect(picked).toHaveBeenLastCalledWith("b");
    expect(window_).toHaveBeenCalledTimes(1);
    window.removeEventListener("keydown", window_);
  });

  it("leave a modifier's chord, and the ? beside them, alone", () => {
    const picked = strip();
    focus("a");
    press("ArrowRight", { metaKey: true });
    expect(document.activeElement!.id).toBe("a");
    focus("help");
    press("ArrowRight");
    expect(document.activeElement!.id).toBe("help");
    expect(picked).not.toHaveBeenCalled();
  });

  it("take one Tab stop: the picked tab, or the first where none is", () => {
    expect(["a", "b"].map((id) => tabStop("b", id, "a"))).toEqual([-1, 0]);
    expect(["a", "b"].map((id) => tabStop(null, id, "a"))).toEqual([0, -1]);
  });
});
