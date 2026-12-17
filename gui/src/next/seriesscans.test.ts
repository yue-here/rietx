// Scans of one file as series members (WP-2243 Q12): the names, the reader
// option each is read with, and the File column's words.
import { describe, expect, it } from "vitest";

import { fileText, scanMembers, sigmaText, type ScanFacts } from "./seriesscans";

const scan = (index: number, label: string): ScanFacts => ({
  index, label, n_points: 10, two_theta_range: [5, 50], temperature_k: null, axis: null,
});
const preview = (filename: string, name: string) => ({
  upload: "tok", filename, format: { name }, reader_options: {},
});

describe("scans as members", () => {
  it("reads each chosen scan by its own index and names it by file and place", () => {
    const got = scanMembers(preview("ramp.raw", "bruker_raw"), [scan(0, "2θ 5–50° at 300 K"), scan(2, "2θ 5–50° at 320 K")]);
    expect(got.map((p) => p.reader_options)).toEqual([{ scan: "0" }, { scan: "2" }]);
    expect(got.map((p) => p.label)).toEqual(["ramp scan 1", "ramp scan 3"]);
    expect(got.map(fileText)).toEqual(["ramp.raw, scan 1", "ramp.raw, scan 3"]);
  });

  it("keeps an archive member's own file name", () => {
    const got = scanMembers(preview("ramp.zip", "zip_collection"), [scan(0, "T300.xye")]);
    expect(got[0].label).toBe("T300");
    expect(fileText(got[0])).toBe("T300");
  });

  it("says the file alone for a file of one scan", () => {
    expect(fileText({ ...scanMembers(preview("a.xye", "xy"), [scan(0, "x")])[0], reader_options: {} })).toBe("a.xye");
  });
});

describe("the Patterns table's file facts (WP-2214 row 178)", () => {
  it("says where each file's σ comes from", () => {
    expect(sigmaText({ has_sigma: true })).toBe("file");
    expect(sigmaText({ has_sigma: false })).toBe("Poisson");
  });
});
