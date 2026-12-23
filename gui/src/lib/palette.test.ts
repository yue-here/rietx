// The palette holds every menu's rows (WP-2214 row 242).
import { describe, expect, it } from "vitest";

import { menuCommands } from "./palette";

describe("a menu's rows as palette commands", () => {
  it("names each leaf under its menu and its parent row, once, and runs it by its id", () => {
    const ran: string[] = [];
    const commands = menuCommands("File", [
      { id: "open", label: "Open…", key: "⌘O" },
      "-",
      { id: "export", label: "Export", sub: [{ id: "export:cif", label: "CIF…" },
                                             { id: "export:qpa", label: "Phase fractions…", disabled: true }] },
      { id: "open", label: "Open…" },
    ], (id) => ran.push(id));
    expect(commands.map((c) => [c.label, c.key, !!c.disabled])).toEqual([
      ["File: Open…", "⌘O", false],
      ["File: Export › CIF…", undefined, false],
      ["File: Export › Phase fractions…", undefined, true],
    ]);
    commands[1].run();
    expect(ran).toEqual(["export:cif"]);
  });

  it("disables every leaf under a disabled submenu", () => {
    const commands = menuCommands("File", [
      { id: "recent", label: "Open recent", disabled: true, sub: [{ id: "recent:/a.rex", label: "a" }] }],
      () => {});
    expect(commands.map((c) => [c.label, c.disabled])).toEqual([["File: Open recent › a", true]]);
  });
});
