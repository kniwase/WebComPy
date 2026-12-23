import { describe, expect, it } from "vitest";
import { mergeWorkerConfig } from "../src/core/config-merge";

describe("mergeWorkerConfig", () => {
  it("[TEST-TSRT-006] deep-merges plain objects and replaces arrays", () => {
    const result = mergeWorkerConfig(
      { a: 1, nested: { x: true, y: 2 }, list: [1, 2] },
      undefined,
      { b: 2, nested: { y: 3, z: "ok" }, list: [9] },
      { nested: { x: false }, opt: undefined },
    );

    expect(result).toEqual({
      a: 1,
      b: 2,
      nested: { x: false, y: 3, z: "ok" },
      list: [9],
    });
  });

  it("[TEST-TSRT-006] clones objects and arrays so inputs are not mutated", () => {
    const base = { nested: { v: 1 }, list: [1] };
    const merged = mergeWorkerConfig(base);
    (merged["nested"] as { v: number }).v = 99;
    (merged["list"] as number[]).push(2);
    expect(base).toEqual({ nested: { v: 1 }, list: [1] });
  });
});
