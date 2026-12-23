import { describe, expect, it, vi } from "vitest";
import { defineCustomElement } from "../src/core/custom-element";

describe("defineCustomElement", () => {
  it("[TEST-TSRT-005] registers a custom element idempotently and rejects key mismatch", () => {
    const tag = "wc-test-idem";
    const cls1 = defineCustomElement(tag, ["label"], "key-1");
    expect((cls1 as unknown as { webcompyDefinitionKey: string }).webcompyDefinitionKey).toBe(
      "key-1",
    );
    expect((cls1 as unknown as { observedAttributes: string[] }).observedAttributes).toEqual([
      "label",
    ]);

    const cls2 = defineCustomElement(tag, ["label"], "key-1");
    expect(cls2).toBe(cls1);

    expect(() => defineCustomElement(tag, ["label"], "key-2")).toThrow(
      /conflicting definition key/,
    );
  });

  it("[TEST-TSRT-005] dispatches codes 1, 3, and 2 to callback and prefers __webcompyBinding.notify", () => {
    const tag = "wc-test-lifecycle";
    const callback = vi.fn();
    defineCustomElement(tag, ["data-x"], "life-1", callback);

    const el = document.createElement(tag);
    document.body.appendChild(el);
    el.setAttribute("data-x", "42");
    el.remove();

    expect(callback).toHaveBeenNthCalledWith(1, 1);
    expect(callback).toHaveBeenNthCalledWith(2, 3, "data-x", null, "42");
    expect(callback).toHaveBeenNthCalledWith(3, 2);

    callback.mockClear();
    const bindingNotify = vi.fn();
    const el2 = document.createElement(tag) as HTMLElement & {
      __webcompyBinding?: { notify: typeof bindingNotify };
    };
    el2.__webcompyBinding = { notify: bindingNotify };
    document.body.appendChild(el2);
    el2.setAttribute("data-x", "99");
    el2.remove();

    expect(callback).not.toHaveBeenCalled();
    expect(bindingNotify).toHaveBeenNthCalledWith(1, 1);
    expect(bindingNotify).toHaveBeenNthCalledWith(2, 3, "data-x", null, "99");
    expect(bindingNotify).toHaveBeenNthCalledWith(3, 2);
  });
});
