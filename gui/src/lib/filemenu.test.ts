import { describe, expect, it } from "vitest";
import { EXPORT_KINDS, FOREIGN_ROW, PROGRAMS, type Entry, type MenuItem, type MenuState, exportBlocked, fileMenu,
         folderOf, keyLabel, LOST_HEADING, lostFirst, lostState, projectStem, projectTip, revealLabel,
         shortcut } from "./filemenu";

const OPEN: MenuState = {
  hasProject: true, busy: false, hasResult: true, nPhases: 2, method: "rietveld", hasAtoms: true,
  recent: [{ path: "/w/a.rex", name: "a.rex" }, { path: "/w/b.rex", name: "b.rex" },
           { path: "/w/gone.rex", name: "gone.rex", missing: true }],
  current: "/w/a.rex", mac: true,
};

function item(entries: Entry[], id: string): MenuItem {
  return entries.find((e) => e !== "-" && e.id === id) as MenuItem;
}

describe("the File menu", () => {
  it("lists the round-6 items in order, with no Save", () => {
    const ids = fileMenu(OPEN).map((e) => (e === "-" ? "-" : e.id));
    expect(ids).toEqual(["new", "open", "recent", "-", "copy", "rename", "move", "reveal", "-",
                         "export", "-", "close"]);
    expect(fileMenu(OPEN).some((e) => e !== "-" && /^Save$/.test(e.label))).toBe(false);
  });

  it("spells each shortcut for the platform", () => {
    expect(item(fileMenu(OPEN), "open").key).toBe("⌘O");
    expect(item(fileMenu(OPEN), "copy").key).toBe("⇧⌘S");
    expect(item(fileMenu({ ...OPEN, mac: false }), "copy").key).toBe("Ctrl+Shift+S");
    expect(keyLabel(false, "open")).toBe("Ctrl+O");
  });

  it("leaves the open project off Open recent and disables a missing one", () => {
    const sub = item(fileMenu(OPEN), "recent").sub!;
    const rows = sub.filter((e): e is MenuItem => e !== "-");
    expect(rows.map((r) => r.id)).toEqual(["recent:/w/b.rex", "recent:/w/gone.rex", "recent-clear"]);
    expect(rows[0].label).toBe("b");
    expect(rows[1].disabled).toBe(true);
    expect(rows[1].title).toBe("Not found: /w/gone.rex");
    expect(rows[2].disabled).toBe(false);
  });

  it("names the folder of two recent projects that share a name", () => {
    const s = { ...OPEN, recent: [{ path: "/w/a/apatite.rex", name: "apatite.rex" },
      { path: "C:\\w\\b\\apatite.rex", name: "apatite.rex" }, { path: "/w/c.rex", name: "c.rex" }] };
    const rows = item(fileMenu(s), "recent").sub!.filter((e) => e !== "-") as MenuItem[];
    expect(rows.map((r) => r.label)).toEqual(
      ["apatite (a)", "apatite (b)", "c", "Clear the list"]);
  });

  it("goes further up where the folders share a name too", () => {
    const paths = ["/w/a/run/x.rex", "/w/b/run/x.rex", "/w/c/x.rex"];
    const s = { ...OPEN, recent: paths.map((path) => ({ path, name: "x.rex" })) };
    const rows = item(fileMenu(s), "recent").sub!.filter((e) => e !== "-") as MenuItem[];
    expect(rows.map((r) => r.label)).toEqual(
      ["x (a/run)", "x (b/run)", "x (c)", "Clear the list"]);
  });

  it("disables Open recent when only the open project is listed", () => {
    const s = { ...OPEN, recent: [{ path: "/w/a.rex", name: "a.rex" }] };
    expect(item(fileMenu(s), "recent").disabled).toBe(true);
  });

  it("holds the folder verbs without a project and while a run is in flight", () => {
    for (const [s, why] of [[{ ...OPEN, hasProject: false, current: null }, "No project is open"],
                            [{ ...OPEN, busy: true }, "A run is in flight"]] as const) {
      for (const id of ["copy", "rename", "move", "close"]) {
        expect(item(fileMenu(s), id).disabled).toBe(true);
        expect(item(fileMenu(s), id).title).toBe(why);
      }
    }
    expect(item(fileMenu({ ...OPEN, hasProject: false }), "new").disabled).toBe(false);
    expect(item(fileMenu({ ...OPEN, busy: true }), "open").disabled).toBe(true);
    for (const id of ["copy", "rename", "move", "close", "export"]) {
      expect(item(fileMenu(OPEN), id).disabled).toBe(false);
    }
  });

  it("says why each export is unavailable", () => {
    const k = (kind: string) => EXPORT_KINDS.find((e) => e.kind === kind)!;
    expect(exportBlocked(k("cif"), OPEN)).toBeUndefined();
    expect(exportBlocked(k("cif"), { ...OPEN, hasResult: false })).toBe("Run a fit first");
    // the instrument profile is answered from the project, fit or no fit
    expect(exportBlocked(k("instrument_profile"), { ...OPEN, hasResult: false })).toBeUndefined();
    expect(exportBlocked(k("qpa"), { ...OPEN, nPhases: 1 })).toBe("One phase: nothing to quantify");
    expect(exportBlocked(k("qpa"), { ...OPEN, method: "lebail" }))
      .toBe("Phase fractions need a Rietveld fit");
    expect(exportBlocked(k("qpa"), { ...OPEN, method: "pawley" }))
      .toBe("Phase fractions need a Rietveld fit");
    // a phase on Pawley beside a Rietveld one leaves the Rietveld fractions
    expect(exportBlocked(k("qpa"), { ...OPEN, method: "mixed" })).toBeUndefined();
    expect(exportBlocked(k("html"), { ...OPEN, busy: true })).toBe("A run is in flight");
    // the series table needs a series answer and no fit (WP-2243 task 12)
    expect(exportBlocked(k("series_table"), OPEN)).toBe("Run a series first");
    expect(exportBlocked(k("series_table"), { ...OPEN, hasResult: false, hasSeries: true }))
      .toBeUndefined();
    expect(exportBlocked(k("series_table"), { ...OPEN, hasSeries: true, busy: true }))
      .toBe("A run is in flight");
    const sub = item(fileMenu({ ...OPEN, nPhases: 1 }), "export").sub!
      .filter((e): e is MenuItem => e !== "-");
    // the Console's script is offered only by a page that keeps the calls (WP-2212)
    const kinds = [...EXPORT_KINDS.filter((e) => !("program" in e)).map((e) => `export:${e.kind}`),
                   FOREIGN_ROW];
    // the other programs' row sits last, after the menu's one rule (WP-2378)
    expect(sub.map((e) => e.id)).toEqual(kinds.filter((id) => id !== "export:script"));
    expect(sub.find((e) => e.id === "export:qpa")!.disabled).toBe(true);
    const scripted = item(fileMenu({ ...OPEN, hasResult: false, scriptable: true }), "export").sub!
      .filter((e): e is MenuItem => e !== "-");
    expect(scripted.map((e) => e.id)).toEqual(kinds);
    // the script describes the session, so it needs no fit
    expect(scripted.find((e) => e.id === "export:script")!.disabled).toBe(false);
  });

  it("lists the graphs' pictures after the server's files, ahead of the script (WP-2378)", () => {
    const pictures = [{ id: "pattern", label: "Pattern plot (PNG)" },
                      { id: "structure", label: "Structure image (PNG)", disabled: true,
                        title: "No phase to draw" }];
    const sub = item(fileMenu({ ...OPEN, scriptable: true, busy: true, pictures }), "export").sub!;
    const ids = sub.map((e) => (e === "-" ? "-" : e.id));
    expect(ids.slice(ids.indexOf("export:instrument_profile"), ids.indexOf("export:script") + 1))
      .toEqual(["export:instrument_profile", "-", "picture:pattern", "picture:structure",
                "export:script"]);
    // a picture is of the graph as drawn, so a run in flight holds back no picture
    expect(item(sub, "picture:pattern")).toMatchObject({ label: "Pattern plot (PNG)…", disabled: false });
    expect(item(sub, "picture:structure")).toMatchObject({ disabled: true, title: "No phase to draw" });
    // today's page hands in none: its one rule is the programs'
    const plain = item(fileMenu(OPEN), "export").sub!;
    expect(plain.filter((e) => e === "-").length).toBe(1);
    expect(plain[plain.indexOf("-") + 1]).toMatchObject({ id: FOREIGN_ROW });
  });

  it("names Show in Finder for each platform, and says when it shows a scratch copy (WP-2378)", () => {
    expect(item(fileMenu(OPEN), "reveal").label).toBe("Show in Finder");
    expect(revealLabel(false, true)).toBe("Show in File Explorer");
    expect(revealLabel(false, false)).toBe("Open containing folder");
    // it changes nothing, so a run in flight does not hold it back
    expect(item(fileMenu({ ...OPEN, busy: true }), "reveal").disabled).toBe(false);
    expect(item(fileMenu({ ...OPEN, hasProject: false }), "reveal"))
      .toMatchObject({ disabled: true, title: "No project is open" });
    expect(item(fileMenu(OPEN), "reveal").title).toBeUndefined();
    expect(item(fileMenu({ ...OPEN, scratchOf: "/w/real.rex" }), "reveal").title)
      .toBe("Shows the scratch copy. /w/real.rex is not written to.");
  });

  // which file each kind may write of a step drawn from the history: only what
  // the step can support (WP-2406), held to the server's by test_gui_server.py
  it.each(EXPORT_KINDS.map((k) => [k.kind, k] as const))("gates %s at a step drawn from the history", (kind, k) => {
    const needsTheFit = ["cif", "qpa", "html", "result_json"].includes(kind);
    const ready = { ...OPEN, hasSeries: true };
    expect(exportBlocked(k, ready)).toBeUndefined();
    // the reason is the server's, whichever kinds it names (WP-1990)
    const unwritable = needsTheFit ? { [kind]: "Step n0005 was fitted over other points" } : {};
    expect(exportBlocked(k, { ...ready, unwritable })).toBe(unwritable[kind]);
    expect(exportBlocked(k, { ...ready, unwritable: {} })).toBeUndefined();
    expect(exportBlocked(k, { ...ready, unwritable, unfitted: true }))
      .toBe(needsTheFit ? "Run a fit first" : undefined);
  });

  it.each(EXPORT_KINDS.map((k) => [k.kind, k] as const))("gates %s after an edit past the fit on screen", (_, k) => {
    const outdated = "The model was edited after the last fit, step n0005";
    const needsAnAnswer = !k.modelOnly && !("series" in k);
    expect(exportBlocked(k, { ...OPEN, hasSeries: true, outdated })).toBe(needsAnAnswer ? outdated : undefined);
  });

  it("offers the other programs through one row and one dialog (WP-2378, ruling of 2026-12-17)", () => {
    const sub = item(fileMenu({ ...OPEN, hasResult: false }), "export").sub!;
    const rows = sub.slice(sub.indexOf("-") + 1) as MenuItem[];
    // one row, which describes the model, so it needs no fit
    expect(rows).toEqual([{ id: FOREIGN_ROW, label: "For another program…",
                            disabled: false, title: undefined }]);
    // the dialog picks among the four, in this order
    expect(PROGRAMS.map((k) => k.program)).toEqual(["TOPAS", "FullProf", "GSAS-II", "GSAS"]);
    const k = EXPORT_KINDS.find((e) => e.kind === "fullprof")!;
    // a phase on Pawley keeps its atoms, so there is a structure to write (WP-2393)
    expect(exportBlocked(k, { ...OPEN, method: "pawley" })).toBeUndefined();
    expect(exportBlocked(k, { ...OPEN, method: "pawley", hasAtoms: false }))
      .toBe("A phase has a cell and no atoms");
    expect(exportBlocked(k, { ...OPEN, busy: true })).toBe("A run is in flight");
    expect(item(fileMenu({ ...OPEN, method: "lebail" }), "export").sub!
      .find((e) => e !== "-" && e.id === FOREIGN_ROW)).toMatchObject({
        disabled: true, title: "Needs a Rietveld project" });
  });

  it("reads ⌘O, ⇧⌘S and ⌘S, and leaves ⌘N, ⌘W and ⌥ to the browser", () => {
    const ev = (key: string, mods: Partial<Record<"metaKey" | "ctrlKey" | "shiftKey" | "altKey", boolean>>) =>
      ({ key, metaKey: false, ctrlKey: false, shiftKey: false, altKey: false, ...mods });
    expect(shortcut(ev("o", { metaKey: true }))).toBe("open");
    expect(shortcut(ev("S", { metaKey: true, shiftKey: true }))).toBe("copy");
    expect(shortcut(ev("s", { ctrlKey: true }), "Win32")).toBe("saved");
    // a Mac's Ctrl is its text fields' own
    expect(shortcut(ev("s", { ctrlKey: true }), "MacIntel")).toBeNull();
    expect(shortcut(ev("n", { metaKey: true }))).toBeNull();
    expect(shortcut(ev("w", { metaKey: true }))).toBeNull();
    expect(shortcut(ev("s", { metaKey: true, altKey: true }))).toBeNull();
    expect(shortcut(ev("s", {}))).toBeNull();
  });

  it("splits a project path into its folder and its name", () => {
    expect(projectStem("/a/b/sample.rex")).toBe("sample");
    expect(folderOf("/a/b/sample.rex")).toBe("/a/b");
    // a project at the root sits in the root, not in itself
    expect(folderOf("/sample.rex")).toBe("/");
    expect(projectStem("C:\\w\\x.rex")).toBe("x");
  });

  it("names the data file and its point count under the path (row 6)", () => {
    const project = { path: "/a/b/sample.rex", data: { filename: "synth.xye", n_points: 4001 } };
    expect(projectTip(project)).toBe("/a/b/sample.rex\nsynth.xye, 4001 points");
    expect(projectTip({ path: "/a/x.rex", data: { filename: "one.xy", n_points: 1 } }))
      .toBe("/a/x.rex\none.xy, 1 point");
    // what the document does not carry is left out, never guessed
    expect(projectTip({ path: "/a/x.rex", data: null })).toBe("/a/x.rex");
    expect(projectTip(null)).toBe("File");
  });
});

describe("the export dialog's list", () => {
  it("marks a setting stated approximately with its equivalent, and leads with what is lost", () => {
    // the maintainer's ruling of 2026-12-17 (WP-2378): a heading, then a
    // structured list of what is not exported or partly exported. On
    // 2026-12-18 the heading became "Cannot be exported:", and a setting left
    // out wholly takes no words of its own beside it, since the heading says them
    expect(LOST_HEADING).toBe("Cannot be exported:");
    expect(lostState({ setting: "Background", instead: null })).toBe("");
    expect(lostState({ setting: "Exact Voigt peak shape", instead: "as TCH pseudo-Voigt" }))
      .toBe("partly: as TCH pseudo-Voigt");
    const items = [{ setting: "Axial divergence", instead: "as S_L, D_L" }, { setting: "Background", instead: null },
                   { setting: "Voigt", instead: "as TCH" }, { setting: "Box", instead: null }];
    expect(lostFirst(items).map((it) => it.setting)).toEqual(["Background", "Box", "Axial divergence", "Voigt"]);
  });
});
