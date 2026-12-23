import { beforeEach, describe, expect, it, vi } from "vitest";
import { applyPrePaintManifest } from "../src/core/pre-paint";

function setupDom(entries: unknown, initialStyles: Record<number, string> = {}): void {
  document.head.innerHTML = "";
  document.body.innerHTML = "";
  for (const [idx, css] of Object.entries(initialStyles)) {
    const style = document.createElement("style");
    style.setAttribute("data-webcompy-dynamic", idx);
    style.textContent = css;
    document.head.appendChild(style);
  }
  const script = document.createElement("script");
  script.type = "application/json";
  script.id = "wc-pre-paint";
  script.textContent = JSON.stringify(entries);
  document.head.appendChild(script);
}

describe("applyPrePaintManifest", () => {
  beforeEach(() => {
    window.localStorage.clear();
    window.sessionStorage.clear();
    document.cookie = "theme=; max-age=0; path=/";
    document.cookie = "bad=; max-age=0; path=/";
  });

  it("[TEST-TSRT-004] applies matching cookie variant and keeps first occurrence", () => {
    const cookieGetter = vi
      .spyOn(document, "cookie", "get")
      .mockReturnValue("theme=dark; theme=light");
    setupDom(
      [
        {
          i: 0,
          k: "theme",
          s: "cookie",
          ci: false,
          v: [
            ["light", ":root{color:#000}"],
            ["dark", ":root{color:#fff}"],
          ],
        },
      ],
      { 0: ":root{color:#000}" },
    );

    applyPrePaintManifest(document, window);

    const style = document.querySelector('style[data-webcompy-dynamic="0"]');
    expect(style?.textContent).toBe(":root{color:#fff}");
    cookieGetter.mockRestore();
  });

  it("[TEST-TSRT-004] handles malformed URI encoding in cookie gracefully", () => {
    const cookieGetter = vi
      .spyOn(document, "cookie", "get")
      .mockReturnValue("bad=%E0%A4%A; theme=dark");
    setupDom(
      [
        {
          i: 0,
          k: "theme",
          s: "cookie",
          ci: false,
          v: [["dark", ":root{--t:dark}"]],
        },
      ],
      { 0: "" },
    );

    applyPrePaintManifest(document, window);

    const style = document.querySelector('style[data-webcompy-dynamic="0"]');
    expect(style?.textContent).toBe(":root{--t:dark}");
    cookieGetter.mockRestore();
  });

  it("[TEST-TSRT-004] reads local_storage and unwraps JSON string values", () => {
    window.localStorage.setItem("wc-theme", JSON.stringify("dark"));
    setupDom(
      [
        {
          i: 1,
          k: "wc-theme",
          s: "local_storage",
          ci: false,
          v: [
            ["light", "body{background:white}"],
            ["dark", "body{background:black}"],
          ],
        },
      ],
      { 1: "body{background:white}" },
    );

    applyPrePaintManifest(document, window);

    const style = document.querySelector('style[data-webcompy-dynamic="1"]');
    expect(style?.textContent).toBe("body{background:black}");
  });

  it("[TEST-TSRT-004] reads session_storage with case-insensitive matching", () => {
    window.sessionStorage.setItem("mode", "DaRk");
    setupDom(
      [
        {
          i: 2,
          k: "mode",
          s: "session_storage",
          ci: true,
          v: [["dark", ".m{opacity:1}"]],
        },
      ],
      { 2: "" },
    );

    applyPrePaintManifest(document, window);

    const style = document.querySelector('style[data-webcompy-dynamic="2"]');
    expect(style?.textContent).toBe(".m{opacity:1}");
  });

  it("[TEST-TSRT-004] does not write style textContent when css is unchanged", () => {
    window.localStorage.setItem("theme", "light");
    setupDom(
      [
        {
          i: 3,
          k: "theme",
          s: "local_storage",
          ci: false,
          v: [["light", ".same{color:red}"]],
        },
      ],
      { 3: ".same{color:red}" },
    );
    const style = document.querySelector('style[data-webcompy-dynamic="3"]') as HTMLStyleElement;
    const setter = vi.fn();
    Object.defineProperty(style, "textContent", {
      get: () => ".same{color:red}",
      set: setter,
      configurable: true,
    });

    applyPrePaintManifest(document, window);
    expect(setter).not.toHaveBeenCalled();
  });

  it("[TEST-TSRT-004] swallows invalid JSON and storage exceptions", () => {
    setupDom([]);
    const script = document.getElementById("wc-pre-paint") as HTMLScriptElement;
    script.textContent = "{not-json";
    expect(() => applyPrePaintManifest(document, window)).not.toThrow();

    setupDom([{ i: 0, k: "x", s: "local_storage", ci: false, v: [["a", "b"]] }], { 0: "orig" });
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    expect(() => applyPrePaintManifest(document, window)).not.toThrow();
    expect(document.querySelector('style[data-webcompy-dynamic="0"]')?.textContent).toBe("orig");
  });

  it("[TEST-TSRT-004] handles null origin SecurityError without throwing", () => {
    setupDom([{ i: 0, k: "theme", s: "local_storage", ci: false, v: [["dark", ".d{}"]] }], {
      0: ".light{}",
    });
    const localStorageGetter = vi.spyOn(window, "localStorage", "get").mockImplementation(() => {
      throw new DOMException("Access is denied for this document.", "SecurityError");
    });
    expect(() => applyPrePaintManifest(document, window)).not.toThrow();
    expect(document.querySelector('style[data-webcompy-dynamic="0"]')?.textContent).toBe(
      ".light{}",
    );
    localStorageGetter.mockRestore();
  });
});
