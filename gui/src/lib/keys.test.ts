import { describe, expect, it } from "vitest";

import { KEYS, isKeyLine, keyText, splitTip, tip, type KeyId } from "./keys";

describe("a shortcut is written once", () => {
  it("as each platform writes it", () => {
    expect(keyText("console", "MacIntel")).toBe("⌘J");
    expect(keyText("console", "Win32")).toBe("Ctrl+J");
    expect(keyText("redo", "MacIntel")).toBe("⇧⌘Z");
    expect(keyText("redo", "Linux x86_64")).toBe("Ctrl+Shift+Z");
    expect(keyText("filter", "MacIntel")).toBe("/");
  });

  it("and every one is read back as a shortcut on either platform", () => {
    for (const id of Object.keys(KEYS) as KeyId[]) {
      for (const on of ["MacIntel", "Win32"]) expect(isKeyLine(keyText(id, on)), `${id} on ${on}`).toBe(true);
    }
  });
});

describe("a tooltip's last line is its shortcut", () => {
  it("and only where the line is a shortcut", () => {
    const t = tip("Refine", "refine", "refineLetter");
    expect(splitTip(t).words).toBe("Refine");
    expect(splitTip(t).key).toMatch(/Enter or r$/);
    expect(splitTip("Show the whole path\n/data/fap.rex")).toEqual({ words: "Show the whole path\n/data/fap.rex", key: "" });
    expect(splitTip("Run the project's plan\np.fit()").key).toBe("");
    expect(splitTip("Settings")).toEqual({ words: "Settings", key: "" });
  });
});
