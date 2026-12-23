// What a panel's pending edits keep when an Apply lands (WP-2378).
import { describe, expect, it } from "vitest";

import { put, unsent, unsentFields } from "./pending";

const m = <V>(o: Record<string, V>) => new Map(Object.entries(o));

describe("the edits an Apply did not take", () => {
  it("drops what still stands as it was sent, and keeps the rest", () => {
    expect(unsent(m({ a: "1", b: "3", c: "4" }), m({ a: "1", b: "2" }))).toEqual(m({ b: "3", c: "4" }));
    expect(unsent(m({ a: "0.50" }), m({ a: "0.5" })).size).toBe(0);
    expect(unsent(m({ a: "" }), m({ a: "0" }))).toEqual(m({ a: "" }));
    expect(unsent(m({ a: { min: 0, max: 1 } }), m({ a: { min: 0, max: 1 } })).size).toBe(0);
  });

  it("weighs each field of one key apart", () => {
    expect(unsentFields(m({ atom: { x: "0.1", y: "0.3" }, two: { x: "0.2" } }),
                        m({ atom: { x: "0.1", y: "0.2" } })))
      .toEqual(m({ atom: { y: "0.3" }, two: { x: "0.2" } }));
    expect(unsentFields(m({ atom: { x: "0.1" } }), m({ atom: { x: "0.10" } })).size).toBe(0);
    expect(unsentFields(m({ atom: { label: "01" } }), m({ atom: { label: "1" } }), Object.is))
      .toEqual(m({ atom: { label: "01" } }));
  });

  it("keeps a value put back to the stored one only while its key is in flight", () => {
    const sent = m({ a: "2" });
    expect(put(sent, "a", "1", true, undefined).size).toBe(0);
    expect(put(sent, "a", "1", true, sent)).toEqual(m({ a: "1" }));
    expect(put(m({ b: "5" }), "b", "1", true, sent).size).toBe(0);
  });
});
