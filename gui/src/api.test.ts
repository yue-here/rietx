// What a route's verbs warned reaches the window whichever panel asked
// (WP-2140): `call` tells it, after the caller's own lines.
import { afterEach, expect, it, vi } from "vitest";
import { api } from "./api";
import { heard } from "./lib/py";
import { edits } from "./next/edits";

afterEach(() => {
  heard.warning = null;
  vi.unstubAllGlobals();
});

const answers = (body: unknown) => vi.stubGlobal("fetch",
  vi.fn(async () => new Response(JSON.stringify(body), { status: 200 })));

it("tells the window each sentence a route warned, under the call", async () => {
  answers({ warnings: ["1 constraint(s) named an atom and were dropped"] });
  const lines: string[] = [];
  heard.warning = (line) => lines.push(line);
  await api.patchStructure({}, "O5 deleted");
  lines.push("the call");
  await new Promise((done) => setTimeout(done));
  expect(lines).toEqual(["the call", "warning: 1 constraint(s) named an atom and were dropped"]);
});

it("leaves the Parameters edit to its panel, which places the lines", async () => {
  answers({ warnings: ["matched nothing"] });
  const told = vi.fn();
  heard.warning = told;
  expect((await api.patchParams({ values: {} })).warnings).toEqual(["matched nothing"]);
  await new Promise((done) => setTimeout(done));
  expect(told).not.toHaveBeenCalled();
});

it("says what a check of the text warned once while it stands", async () => {
  const lines: string[] = [];
  heard.warning = (line) => lines.push(line);
  answers({ warnings: ["left alone"] });
  await api.putTextdoc("a", "r", true);
  await api.putTextdoc("ab", "r", true);
  expect(lines).toEqual(["warning: left alone"]);
  answers({ warnings: [] });
  await api.putTextdoc("abc", "r", true);
  answers({ warnings: ["left alone"] });
  await api.putTextdoc("a", "r", true);
  expect(lines.length).toBe(2);
  await api.putTextdoc("a", "r", false);
  await new Promise((done) => setTimeout(done));
  expect(lines.length).toBe(3);
});

it("opens another project only once the edits queued in this one have landed (WP-2431)", async () => {
  const asked: string[] = [];
  vi.stubGlobal("fetch", vi.fn(async (path: string) => {
    asked.push(path);
    return new Response("{}", { status: 200 });
  }));
  // two edits, each a read and then a write, as the Background graph sends them
  const edit = async () => { await api.instrument(); await api.patchInstrument({}, "point"); };
  void edits.turn(edit);
  void edits.turn(edit);
  await api.openProject("other.rex");
  expect(asked).toEqual([...Array(4).fill("/api/instrument"), "/api/project/open"]);
});
