// @vitest-environment jsdom
/** Which of the action bar's two runs is filled (WP-2341). The colours and the
 *  widths are `tests/test_gui_refine_browser.py`'s. */
import { flushSync, mount, unmount } from "svelte";
import { describe, expect, it } from "vitest";

import ActionBar from "./ActionBar.svelte";

describe("the action bar's filled run", () => {
  it.each([
    [0, ["plan", "arrow"]],
    [1, ["refine"]],
    [12, ["refine"]],
    // not known until the table loads, so the wrong one never flashes
    [null, []],
  ])("with %s ticked is %j", (ticked, filled) => {
    const app = mount(ActionBar, { target: document.body, props: { ticked, planName: "Standard" } });
    flushSync();
    const runs = [...document.querySelectorAll<HTMLElement>(".plan, .arrow, .refine")];
    expect(runs.length).toBe(3);
    expect(runs.filter((b) => !b.classList.contains("pale")).map((b) => b.classList[0])).toEqual(filled);
    unmount(app);
  });
});
