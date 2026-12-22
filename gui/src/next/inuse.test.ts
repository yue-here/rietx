import { describe, expect, it } from "vitest";
import { inUseText, inUseTitle, type InUseFacts } from "./inuse";

const window_: InUseFacts = { path: "/a/LaB6.rex", name: "LaB6.rex", reason: "in_use",
  who: "another rietx window", since: "14:20", window: true, sure: true,
  running: false, can_take_over: true, url: "http://127.0.0.1:8740/" };
const words = (f: InUseFacts, stopped = false) =>
  [inUseTitle(f, stopped), ...inUseText(f, stopped)].join(" | ");

describe("what the window says when another program has the project", () => {
  it("names the project, since when, and why", () => {
    expect(words(window_)).toBe("LaB6 is open in another window"
      + " | It has been open there since 14:20."
      + " | Only one window at a time can save to a project.");
  });

  it("says what a window lost", () => {
    expect(words(window_, true)).toBe("Another window took over LaB6"
      + " | It has had the project since 14:20. | This window no longer saves to it.");
    expect(words({ path: "", name: "LaB6.rex", reason: "changed" }, true))
      .toMatch(/^LaB6 was changed outside this window \| .*Open it again/);
  });

  it("claims nothing about another computer it cannot look at", () => {
    const said = words({ ...window_, sure: false, who: "a rietx window on lab-mac" });
    expect(said).toContain("A rietx window on lab-mac has had it open since 14:20.");
    expect(said).toContain("cannot tell whether it is still open there");
    expect(said).not.toContain("is open in another window");
  });

  it("says a fit is what a script is waiting on", () => {
    expect(words({ ...window_, window: false, who: "a Python script (ramp.py)" }))
      .toBe("A script is refining LaB6 | A Python script (ramp.py) began at 14:20."
        + " | You can open the project when it finishes.");
    expect(words({ ...window_, running: true })).toContain("A refinement is running there.");
  });
});
