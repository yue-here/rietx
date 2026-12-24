import { describe, expect, it } from "vitest";

import { KEYS, holdsMod, isKeyLine, keyText, splitTip, tabKeyOf, tabKeyText, tip, type KeyId } from "./keys";

describe("a shortcut is written once", () => {
  it("as each platform writes it", () => {
    expect(keyText("console", "MacIntel")).toBe("⌘J");
    expect(keyText("console", "Win32")).toBe("Ctrl+J");
    expect(keyText("redo", "MacIntel")).toBe("⇧⌘Z");
    expect(keyText("redo", "Linux x86_64")).toBe("Ctrl+Shift+Z");
    expect(keyText("filter", "MacIntel")).toBe("/");
    expect(keyText("model", "MacIntel")).toBe("⌥⌘B");
    expect(keyText("model", "Win32")).toBe("Ctrl+Alt+B");
    expect([tabKeyText(1, false, "MacIntel"), tabKeyText(2, true, "MacIntel")]).toEqual(["⌃1", "⌃⇧2"]);
    expect([tabKeyText(1, false, "Win32"), tabKeyText(2, true, "Win32")]).toEqual(["Alt+1", "Alt+Shift+2"]);
    expect(tabKeyText(10, false, "MacIntel")).toBe("⌃0");
  });

  it("and every one is read back as a shortcut on either platform", () => {
    for (const id of Object.keys(KEYS) as KeyId[]) {
      for (const on of ["MacIntel", "Win32"]) expect(isKeyLine(keyText(id, on)), `${id} on ${on}`).toBe(true);
    }
    for (const on of ["MacIntel", "Win32"]) {
      for (const bottom of [false, true]) expect(isKeyLine(tabKeyText(3, bottom, on)), on).toBe(true);
    }
  });
});

describe("a key press", () => {
  const press = (init: KeyboardEventInit) => ({ ctrlKey: false, altKey: false, metaKey: false, shiftKey: false,
    ...init }) as KeyboardEvent;

  it("asks for a tab by the key's place, whatever it types", () => {
    expect(tabKeyOf(press({ key: "!", code: "Digit1", ctrlKey: true, shiftKey: true }), "MacIntel")).toEqual({ place: 1, bottom: true });
    expect(tabKeyOf(press({ key: "&", code: "Digit1", altKey: true }), "Win32")).toEqual({ place: 1, bottom: false });
    // the browser's own tabs, and AltGr, which types
    expect(tabKeyOf(press({ key: "1", code: "Digit1", metaKey: true }), "MacIntel")).toBeNull();
    expect(tabKeyOf(press({ key: "1", code: "Digit1", ctrlKey: true }), "Win32")).toBeNull();
    expect(tabKeyOf(press({ key: "¹", code: "Digit1", ctrlKey: true, altKey: true }), "Win32")).toBeNull();
  });

  it("leaves a Mac's Ctrl to its text fields", () => {
    expect(holdsMod({ ctrlKey: true, metaKey: false }, "MacIntel")).toBe(false);
    expect(holdsMod({ ctrlKey: true, metaKey: false }, "Win32")).toBe(true);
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
