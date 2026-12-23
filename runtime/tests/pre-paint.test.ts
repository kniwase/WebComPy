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

  it("[TEST-TSRT-004] ignores cookie segments without '=' and maps empty cookie names", () => {
    const cookieGetter = vi
      .spyOn(document, "cookie", "get")
      .mockReturnValue("dark; =light; theme=dark");
    setupDom(
      [
        { i: 0, k: "dar", s: "cookie", ci: false, v: [["dark", ".bad{}"]] },
        { i: 1, k: "", s: "cookie", ci: false, v: [["light", ".empty{}"]] },
      ],
      { 0: "keep0", 1: "keep1" },
    );
    applyPrePaintManifest(document, window);
    expect(document.querySelector('style[data-webcompy-dynamic="0"]')?.textContent).toBe("keep0");
    expect(document.querySelector('style[data-webcompy-dynamic="1"]')?.textContent).toBe(
      ".empty{}",
    );
    cookieGetter.mockRestore();
  });

  it("[TEST-TSRT-004] URI-decodes cookie names and values before matching", () => {
    const cookieGetter = vi.spyOn(document, "cookie", "get").mockReturnValue("%74heme=%64ark");
    setupDom([{ i: 0, k: "theme", s: "cookie", ci: false, v: [["dark", ".decoded{}"]] }], {
      0: "",
    });
    applyPrePaintManifest(document, window);
    expect(document.querySelector('style[data-webcompy-dynamic="0"]')?.textContent).toBe(
      ".decoded{}",
    );
    cookieGetter.mockRestore();
  });

  it("[TEST-TSRT-004] continues past a missing case-insensitive cookie and a null manifest entry", () => {
    const cookieGetter = vi.spyOn(document, "cookie", "get").mockReturnValue("theme=dark");
    setupDom(
      [
        { i: 0, k: "missing", s: "cookie", ci: true, v: [["dark", ".missing{}"]] },
        null,
        { i: 1, k: "theme", s: "cookie", ci: false, v: [["dark", ".second{}"]] },
      ],
      { 0: "keep0", 1: "keep1" },
    );
    applyPrePaintManifest(document, window);
    expect(document.querySelector('style[data-webcompy-dynamic="0"]')?.textContent).toBe("keep0");
    expect(document.querySelector('style[data-webcompy-dynamic="1"]')?.textContent).toBe(
      ".second{}",
    );
    cookieGetter.mockRestore();
  });

  it("[TEST-TSRT-004] reads the cookie map once for all cookie entries", () => {
    const cookieGetter = vi
      .spyOn(document, "cookie", "get")
      .mockReturnValueOnce("theme=dark; mode=dark")
      .mockReturnValue("theme=light; mode=light");
    setupDom(
      [
        {
          i: 0,
          k: "theme",
          s: "cookie",
          ci: false,
          v: [
            ["dark", ".theme-dark{}"],
            ["light", ".theme-light{}"],
          ],
        },
        {
          i: 1,
          k: "mode",
          s: "cookie",
          ci: false,
          v: [
            ["dark", ".mode-dark{}"],
            ["light", ".mode-light{}"],
          ],
        },
      ],
      { 0: "", 1: "" },
    );
    applyPrePaintManifest(document, window);
    expect(document.querySelector('style[data-webcompy-dynamic="0"]')?.textContent).toBe(
      ".theme-dark{}",
    );
    expect(document.querySelector('style[data-webcompy-dynamic="1"]')?.textContent).toBe(
      ".mode-dark{}",
    );
    cookieGetter.mockRestore();
  });

  it("[TEST-TSRT-004] prefers a raw storage match over the JSON-unwrapped value", () => {
    window.localStorage.setItem("theme", JSON.stringify("dark"));
    setupDom(
      [
        {
          i: 0,
          k: "theme",
          s: "local_storage",
          ci: false,
          v: [
            ['"dark"', ".raw{}"],
            ["dark", ".unwrapped{}"],
          ],
        },
      ],
      { 0: "" },
    );
    applyPrePaintManifest(document, window);
    expect(document.querySelector('style[data-webcompy-dynamic="0"]')?.textContent).toBe(".raw{}");
  });

  it("[TEST-TSRT-004] matches the exact case-insensitive variant, not the first variant", () => {
    window.sessionStorage.setItem("mode", "LIGHT");
    setupDom(
      [
        {
          i: 0,
          k: "mode",
          s: "session_storage",
          ci: true,
          v: [
            ["dark", ".dark{}"],
            ["light", ".light{}"],
          ],
        },
      ],
      { 0: "" },
    );
    applyPrePaintManifest(document, window);
    expect(document.querySelector('style[data-webcompy-dynamic="0"]')?.textContent).toBe(
      ".light{}",
    );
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

  it("[TEST-TSRT-004] entries/pre-paint applies the manifest on import", async () => {
    const cookieGetter = vi.spyOn(document, "cookie", "get").mockReturnValue("theme=dark");
    setupDom([{ i: 0, k: "theme", s: "cookie", ci: false, v: [["dark", ".entry{}"]] }], { 0: "" });
    vi.resetModules();
    await import("../src/entries/pre-paint");
    expect(document.querySelector('style[data-webcompy-dynamic="0"]')?.textContent).toBe(
      ".entry{}",
    );
    cookieGetter.mockRestore();
  });
});
