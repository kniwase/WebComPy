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

  it("[TEST-TSRT-006] treats class instances as opaque values and skips undefined overrides", () => {
    class Widget {
      v = 1;
      label(): string {
        return "widget";
      }
    }
    const widget = new Widget();
    const merged = mergeWorkerConfig({ a: widget, keep: 1 }, { keep: undefined, extra: undefined });
    expect(merged["a"]).toBe(widget);
    expect((merged["a"] as Widget).label()).toBe("widget");
    expect(merged["keep"]).toBe(1);
    expect("extra" in merged).toBe(false);
    expect(Object.keys(merged).sort()).toEqual(["a", "keep"]);
  });

  it("[TEST-TSRT-006] clones null-prototype objects as plain objects", () => {
    const bare: Record<string, unknown> = Object.create(null) as Record<string, unknown>;
    bare["x"] = 1;
    const merged = mergeWorkerConfig({ nested: bare });
    expect(merged["nested"]).toEqual({ x: 1 });
    (merged["nested"] as Record<string, unknown>)["x"] = 2;
    expect(bare["x"]).toBe(1);
  });

  it("[TEST-TSRT-006] clones objects and arrays so inputs are not mutated", () => {
    const base = { nested: { v: 1 }, list: [1] };
    const merged = mergeWorkerConfig(base);
    (merged["nested"] as { v: number }).v = 99;
    (merged["list"] as number[]).push(2);
    expect(base).toEqual({ nested: { v: 1 }, list: [1] });
  });
});
