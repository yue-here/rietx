import { describe, expect, it } from "vitest";
import { changeText, HELD_WORDS, noticeTitle, type Notice } from "./agent";

const notice = (over: Partial<Notice> = {}): Notice => ({
  state: "waiting", node: "n0009", from: "n0006", count: 1, more: 0, why: "positions freed",
  held: null, rwp_before: 0.0925, rwp: 0.0907, ...over,
});

describe("an agent's proposal in words (WP-2392)", () => {
  it("gives the change, or one number where the two do not compare", () => {
    expect(changeText(notice())).toBe("9.25 → 9.07 %");
    expect(changeText(notice({ rwp_before: null }))).toBe("9.07 %");
    expect(changeText(notice({ rwp: null }))).toBe("");
  });

  it("counts the proposals one notice stands for", () => {
    expect(noticeTitle(notice())).toBe("Agent proposes");
    expect(noticeTitle(notice({ state: "current", count: 3 }))).toBe("Agent's fit is current (3 proposals)");
  });

  it("says each reason in one sentence", () => {
    for (const words of Object.values(HELD_WORDS)) expect(words).toMatch(/^[A-Z][^.]*\.$/);
  });
});
