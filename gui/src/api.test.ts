// What a route's verbs warned reaches the window whichever panel asked
// (WP-2140): `call` tells it, after the caller's own lines.
import { afterEach, expect, it, vi } from "vitest";
import { api } from "./api";
import { heard } from "./lib/py";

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
