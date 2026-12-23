import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { bootstrapMain, parseWcManifest } from "../src/entries/main";
import type { PyodideInstance } from "../src/core/types";

function renderManifest(manifest: unknown): void {
  document.body.innerHTML = `
    <div id="webcompy-loading">
      <div data-wc-status></div>
      <div data-wc-substatus aria-hidden="true"></div>
      <div data-wc-bar></div>
      <div data-wc-timeout hidden></div>
    </div>
    <div id="webcompy-app"></div>
    <script type="application/json" id="wc-manifest">${JSON.stringify(manifest)}</script>
  `;
}

describe("bootstrapMain", () => {
  beforeEach(() => {
    Reflect.deleteProperty(globalThis, "__webcompy_host__");
  });

  afterEach(() => {
    Reflect.deleteProperty(globalThis, "__webcompy_host__");
  });

  it("[TEST-TSRT-007] parses manifest, registers PWA/dev reload, sets __webcompy_host__, and runs app", async () => {
    renderManifest({
      v: 2,
      app: { selector: "#webcompy-app", module: "my_app", attr: "app" },
      resource_version: "abc12345",
      pwa: { sw_url: "/sw.js", scope: "/" },
      dev_reload_url: "/_webcompy_reload",
      pyodide: { index_url: "https://cdn.example/pyodide/" },
      loading: { stages: true, timeout_seconds: 10 },
    });

    const runPythonAsync = vi.fn().mockResolvedValue(undefined);
    const fakePyodide: PyodideInstance = {
      FS: { mkdirTree: vi.fn(), writeFile: vi.fn() },
      unpackArchive: vi.fn(),
      loadPackage: vi.fn().mockResolvedValue(undefined),
      runPythonAsync,
      pyimport: vi.fn(),
    };
    const registerSW = vi.fn();
    const setupReload = vi.fn();

    const result = await bootstrapMain({
      doc: document,
      win: window,
      importPyodideModule: async () => ({
        loadPyodide: async () => fakePyodide,
      }),
      registerServiceWorker: registerSW,
      setupDevReload: setupReload,
    });

    expect(result).toBe(fakePyodide);
    expect(registerSW).toHaveBeenCalledWith("/sw.js", "/");
    expect(setupReload).toHaveBeenCalledWith("/_webcompy_reload");
    expect(globalThis.__webcompy_host__).toBeDefined();
    expect(globalThis.__webcompy_host__?.resourceVersion).toBe("abc12345");
    expect(typeof globalThis.__webcompy_host__?.defineCustomElement).toBe("function");
    expect(runPythonAsync).toHaveBeenCalledWith(expect.stringContaining('import_module("my_app")'));
  });

  it("[TEST-TSRT-007] shows error on loading controller when Pyodide load fails", async () => {
    renderManifest({
      v: 2,
      app: { selector: "#webcompy-app", module: "my_app", attr: "app" },
      pyodide: { index_url: "https://cdn.example/pyodide/" },
      loading: { stages: true, timeout_seconds: 10 },
    });
    const consoleErr = vi.spyOn(console, "error").mockImplementation(() => undefined);

    const result = await bootstrapMain({
      doc: document,
      win: window,
      importPyodideModule: async () => {
        throw new Error("network down");
      },
    });

    expect(result).toBeNull();
    const sub = document.querySelector("[data-wc-substatus]") as HTMLElement;
    expect(sub.textContent).toBe("network down");
    expect(sub.hasAttribute("aria-hidden")).toBe(false);
    expect(consoleErr).toHaveBeenCalled();
  });

  it("[TEST-TSRT-007] initializes LoadingController even when manifest.loading.dormant is true", async () => {
    renderManifest({
      v: 2,
      app: { selector: "#webcompy-app", module: "my_app", attr: "app" },
      pyodide: { index_url: "https://cdn.example/pyodide/" },
      loading: { stages: true, dormant: true, timeout_seconds: 10 },
    });
    const consoleErr = vi.spyOn(console, "error").mockImplementation(() => undefined);

    const result = await bootstrapMain({
      doc: document,
      win: window,
      importPyodideModule: async () => {
        throw new Error("boot failed");
      },
    });

    expect(result).toBeNull();
    const sub = document.querySelector("[data-wc-substatus]") as HTMLElement;
    expect(sub.textContent).toBe("boot failed");
    expect(sub.hasAttribute("aria-hidden")).toBe(false);
    expect(consoleErr).toHaveBeenCalled();
  });

  it("[TEST-TSRT-007] records runtime_ready when profile is enabled and supports callable entrypoints", async () => {
    renderManifest({
      v: 2,
      app: {
        selector: "#webcompy-app",
        module: "my_app",
        attr: "bootstrap",
        profile: true,
        sys_path_prepend: ["./_wc_app", "./_wc_fw"],
      },
      pyodide: { index_url: "https://cdn.example/pyodide/" },
      loading: { stages: true, timeout_seconds: 10 },
    });

    const runPythonAsync = vi.fn().mockResolvedValue(undefined);
    const fakePyodide: PyodideInstance = {
      FS: { mkdirTree: vi.fn(), writeFile: vi.fn() },
      unpackArchive: vi.fn(),
      loadPackage: vi.fn().mockResolvedValue(undefined),
      runPythonAsync,
      pyimport: vi.fn(),
    };

    const result = await bootstrapMain({
      doc: document,
      win: window,
      importPyodideModule: async () => ({
        loadPyodide: async () => fakePyodide,
      }),
    });

    expect(result).toBe(fakePyodide);
    const startupCall = runPythonAsync.mock.calls.at(-1)?.[0] as string;
    expect(startupCall).toContain("_wc_runtime_ready = time.perf_counter()");
    expect(startupCall).toContain('_wc_app._profile_data["runtime_ready"] = _wc_runtime_ready');
    expect(startupCall).toContain('if hasattr(_wc_app, "run"):');
    expect(startupCall).toContain("elif callable(_wc_app):");
  });

  it("[TEST-TSRT-007] parseWcManifest rejects missing, empty, and malformed manifests", () => {
    document.body.innerHTML = `<div></div>`;
    expect(() => parseWcManifest(document)).toThrow(
      "Missing <script id='wc-manifest'> manifest element",
    );

    document.body.innerHTML = `<script type="application/json" id="wc-manifest"></script>`;
    expect(() => parseWcManifest(document)).toThrow(
      "Missing <script id='wc-manifest'> manifest element",
    );

    const validApp = { selector: "#webcompy-app", module: "my_app", attr: "app" };
    const validPyodide = { index_url: "https://cdn.example/pyodide/" };
    const invalid: unknown[] = [
      "text",
      42,
      null,
      [1, 2],
      {},
      { v: 1, app: validApp, pyodide: validPyodide },
      { v: "2", app: validApp, pyodide: validPyodide },
      { v: 2, pyodide: validPyodide },
      { v: 2, app: null, pyodide: validPyodide },
      { v: 2, app: "x", pyodide: validPyodide },
      { v: 2, app: { module: "my_app", attr: "app" }, pyodide: validPyodide },
      { v: 2, app: { selector: 3, module: "my_app", attr: "app" }, pyodide: validPyodide },
      { v: 2, app: { selector: "#webcompy-app", attr: "app" }, pyodide: validPyodide },
      {
        v: 2,
        app: { selector: "#webcompy-app", module: null, attr: "app" },
        pyodide: validPyodide,
      },
      { v: 2, app: { selector: "#webcompy-app", module: "my_app" }, pyodide: validPyodide },
      {
        v: 2,
        app: { selector: "#webcompy-app", module: "my_app", attr: true },
        pyodide: validPyodide,
      },
      { v: 2, app: validApp },
      { v: 2, app: validApp, pyodide: null },
      { v: 2, app: validApp, pyodide: "x" },
      { v: 2, app: validApp, pyodide: {} },
      { v: 2, app: validApp, pyodide: { index_url: 9 } },
    ];
    for (const candidate of invalid) {
      renderManifest(candidate);
      expect(() => parseWcManifest(document)).toThrow(
        "Invalid WebComPy runtime manifest (expected v=2 with app and pyodide)",
      );
    }

    renderManifest({ v: 2, app: validApp, pyodide: validPyodide });
    expect(parseWcManifest(document)).toEqual({ v: 2, app: validApp, pyodide: validPyodide });
  });

  it("[TEST-TSRT-007] formats non-Error and empty-Error bootstrap failures for the loading controller", async () => {
    vi.spyOn(console, "error").mockImplementation(() => undefined);
    for (const [thrown, expected] of [
      ["plain string failure", "plain string failure"],
      [new Error(""), "Error"],
      [42, "42"],
    ] as const) {
      renderManifest({
        v: 2,
        app: { selector: "#webcompy-app", module: "my_app", attr: "app" },
        pyodide: { index_url: "https://cdn.example/pyodide/" },
        loading: { stages: true, timeout_seconds: 10 },
      });
      const result = await bootstrapMain({
        doc: document,
        win: window,
        importPyodideModule: async () => {
          throw thrown;
        },
      });
      expect(result).toBeNull();
      const sub = document.querySelector("[data-wc-substatus]") as HTMLElement;
      expect(sub.textContent).toBe(expected);
    }
  });

  it("[TEST-TSRT-007] forwards sys_path_prepend only when present in the manifest", async () => {
    const fakePyodideFor = (): PyodideInstance => ({
      FS: { mkdirTree: vi.fn(), writeFile: vi.fn() },
      unpackArchive: vi.fn(),
      loadPackage: vi.fn().mockResolvedValue(undefined),
      runPythonAsync: vi.fn().mockResolvedValue(undefined),
      pyimport: vi.fn(),
    });

    renderManifest({
      v: 2,
      app: { selector: "#webcompy-app", module: "my_app", attr: "app", sys_path_prepend: ["/app"] },
      pyodide: { index_url: "https://cdn.example/pyodide/" },
    });
    const withPrepend = fakePyodideFor();
    await bootstrapMain({
      doc: document,
      win: window,
      importPyodideModule: async () => ({ loadPyodide: async () => withPrepend }),
    });
    const withCalls = (withPrepend.runPythonAsync as ReturnType<typeof vi.fn>).mock.calls.map(
      (call: unknown[]) => String(call[0]),
    );
    expect(withCalls.some((code: string) => code.includes('["/app"]'))).toBe(true);

    renderManifest({
      v: 2,
      app: { selector: "#webcompy-app", module: "my_app", attr: "app" },
      pyodide: { index_url: "https://cdn.example/pyodide/" },
    });
    const withoutPrepend = fakePyodideFor();
    await bootstrapMain({
      doc: document,
      win: window,
      importPyodideModule: async () => ({ loadPyodide: async () => withoutPrepend }),
    });
    const withoutCalls = (withoutPrepend.runPythonAsync as ReturnType<typeof vi.fn>).mock.calls.map(
      (call: unknown[]) => String(call[0]),
    );
    expect(withoutCalls.some((code: string) => code.includes("sys.path.insert"))).toBe(false);
  });
});
