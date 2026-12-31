import { describe, expect, it } from "vitest";
import { ApiError } from "../api";
import { refusalOf } from "./refusal";

describe("a refused file", () => {
  it("keeps the reader's words beside the sentence", () => {
    const exc = new ApiError(400, { error: { code: "UPLOAD_INVALID", where: [],
      message: "plot.png is not a pattern file.", details: [{ said: "it looks binary" }] } });
    expect(refusalOf(exc)).toEqual({ message: "plot.png is not a pattern file.", said: "it looks binary" });
  });

  it("has no Details where no reader spoke", () => {
    expect(refusalOf(new TypeError("Failed to fetch"))).toEqual({ message: "Failed to fetch", said: "" });
    expect(refusalOf("stopped")).toEqual({ message: "stopped", said: "" });
  });
});
