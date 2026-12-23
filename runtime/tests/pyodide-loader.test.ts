import { describe, expect, it, vi } from "vitest";
import { loadAsset, loadPyodideRuntime } from "../src/core/pyodide-loader";
import type { PyodideInstance } from "../src/core/types";

function createFakePyodide(options?: { failPackages?: readonly string[] }): {
  instance: PyodideInstance;
  loadPackage: ReturnType<typeof vi.fn>;
  unpackArchive: ReturnType<typeof vi.fn>;
  mkdirTree: ReturnType<typeof vi.fn>;
  writeFile: ReturnType<typeof vi.fn>;
  runPythonAsync: ReturnType<typeof vi.fn>;
  micropipInstall: ReturnType<typeof vi.fn>;
} {
  const failSet = new Set(options?.failPackages ?? []);
  const micropipInstall = vi.fn().mockResolvedValue(undefined);
  const loadPackage = vi.fn(async (pkgs: string | readonly string[]) => {
    if (pkgs === "micropip") return undefined;
    const list = typeof pkgs === "string" ? [pkgs] : pkgs;
    for (const p of list) {
      if (failSet.has(p)) {
        throw new Error(`Unknown package ${p}`);
      }
    }
    return undefined;
  });
  const unpackArchive = vi.fn();
  const mkdirTree = vi.fn();
  const writeFile = vi.fn();
  const runPythonAsync = vi.fn().mockResolvedValue(undefined);
  const pyimport = vi.fn((name: string) => {
    if (name === "micropip") return { install: micropipInstall };
    throw new Error(`Unexpected pyimport ${name}`);
  });
  return {
    instance: {
      FS: { mkdirTree, writeFile },
      unpackArchive,
      loadPackage,
      runPythonAsync,
      pyimport,
    },
    loadPackage,
    unpackArchive,
    mkdirTree,
    writeFile,
    runPythonAsync,
    micropipInstall,
  };
}

describe("loadAsset and loadPyodideRuntime", () => {
  it("[TEST-TSRT-003] supports custom scheme resolvers and fetch fallback", async () => {
    const inlineBuf = new Uint8Array([1, 2, 3]).buffer;
    const res = await loadAsset("inline:abc", {
      inline: async () => inlineBuf,
    });
    expect(res).toBe(inlineBuf);

    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(new Response(new Uint8Array([4, 5]), { status: 200 }));
    const fetched = await loadAsset("https://example.com/file.bin");
    expect(new Uint8Array(fetched)).toEqual(new Uint8Array([4, 5]));
    expect(fetchSpy).toHaveBeenCalledWith("https://example.com/file.bin");
  });

  it("[TEST-TSRT-003] fetches files in parallel, mounts zip and single file, skips micropip, and prepends sys.path", async () => {
    const events: string[] = [];
    const fake = createFakePyodide();
    const importMod = vi.fn(async () => {
      events.push("import-start");
      await Promise.resolve();
      events.push("import-done");
      return {
        loadPyodide: vi.fn(async () => {
          events.push("loadPyodide");
          return fake.instance;
        }),
      };
    });
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
      events.push(`fetch:${url}`);
      return new Response(new Uint8Array([9, 8, 7]), { status: 200 });
    });

    const stages: string[] = [];
    await loadPyodideRuntime({
      config: {
        index_url: "https://cdn.example/pyodide",
        lockfile_url: "https://cdn.example/lock.json",
        packages: ["numpy"],
        files: {
          "https://cdn.example/app.zip": "/app",
          "https://cdn.example/cfg/settings.toml": "/app/cfg/settings.toml",
        },
      },
      sysPathPrepend: ["/app", "/fw"],
      importPyodideModule: importMod,
      onStage: (stage) => stages.push(stage),
    });

    expect(events.slice(0, 3)).toEqual([
      "import-start",
      "fetch:https://cdn.example/app.zip",
      "fetch:https://cdn.example/cfg/settings.toml",
    ]);
    expect(fake.unpackArchive).toHaveBeenCalledWith(expect.any(ArrayBuffer), "zip", {
      extractDir: "/app",
    });
    expect(fake.mkdirTree).toHaveBeenCalledWith("/app/cfg");
    expect(fake.writeFile).toHaveBeenCalledWith("/app/cfg/settings.toml", expect.any(Uint8Array));
    expect(fake.loadPackage).toHaveBeenCalledWith(["numpy"]);
    expect(fake.loadPackage).not.toHaveBeenCalledWith("micropip");
    expect(fake.micropipInstall).not.toHaveBeenCalled();
    expect(fake.runPythonAsync).toHaveBeenCalledWith(expect.stringContaining('["/app","/fw"]'));
    expect(stages).toEqual(["runtime_download", "packages", "runtime_ready"]);
    fetchSpy.mockRestore();
  });

  it("[TEST-TSRT-003] starts loadPyodide before pending asset fetch completes", async () => {
    const fake = createFakePyodide();
    let resolveFetch: (() => void) | undefined;
    let loadPyodideStarted = false;

    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(
      () =>
        new Promise<Response>((resolve) => {
          resolveFetch = () => resolve(new Response(new Uint8Array([1, 2]), { status: 200 }));
        }),
    );

    const promise = loadPyodideRuntime({
      config: {
        index_url: "https://cdn.example/pyodide/",
        files: { "https://cdn.example/slow.zip": "/app" },
      },
      importPyodideModule: async () => ({
        loadPyodide: async () => {
          loadPyodideStarted = true;
          return fake.instance;
        },
      }),
    });

    await vi.waitFor(() => {
      expect(loadPyodideStarted).toBe(true);
    });
    resolveFetch?.();
    await promise;
    fetchSpy.mockRestore();
  });

  it("[TEST-TSRT-003] falls back to micropip only for unresolved packages", async () => {
    const fake = createFakePyodide({ failPackages: ["custom-pkg"] });
    const subs: string[] = [];

    await loadPyodideRuntime({
      config: {
        index_url: "https://cdn.example/pyodide/",
        packages: ["numpy", "custom-pkg"],
      },
      importPyodideModule: async () => ({
        loadPyodide: async () => fake.instance,
      }),
      onSub: (text) => subs.push(text),
    });

    expect(fake.loadPackage).toHaveBeenCalledWith("micropip");
    expect(fake.micropipInstall).toHaveBeenCalledWith(["custom-pkg"]);
    expect(subs).toEqual(["numpy", "custom-pkg"]);
  });

  it("[TEST-TSRT-003] normalizes trailing /* on zip archive extractDir destinations", async () => {
    const fake = createFakePyodide();
    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockImplementation(async () => new Response(new Uint8Array([1, 2, 3]), { status: 200 }));

    await loadPyodideRuntime({
      config: {
        index_url: "https://cdn.example/pyodide/",
        files: {
          "https://cdn.example/root.zip": "./*",
          "https://cdn.example/fw.zip": "./_wc_fw/*",
          "https://cdn.example/app.zip": "./_wc_app",
        },
      },
      importPyodideModule: async () => ({
        loadPyodide: async () => fake.instance,
      }),
    });

    expect(fake.unpackArchive).toHaveBeenCalledWith(expect.any(ArrayBuffer), "zip", {
      extractDir: ".",
    });
    expect(fake.unpackArchive).toHaveBeenCalledWith(expect.any(ArrayBuffer), "zip", {
      extractDir: "./_wc_fw",
    });
    expect(fake.unpackArchive).toHaveBeenCalledWith(expect.any(ArrayBuffer), "zip", {
      extractDir: "./_wc_app",
    });
    fetchSpy.mockRestore();
  });

  it("[TEST-TSRT-003] emits runtime_download after importPyodideModule resolves and before loadPyodide runs", async () => {
    const fake = createFakePyodide();
    const events: string[] = [];
    let resolveImport: (() => void) | undefined;

    const promise = loadPyodideRuntime({
      config: { index_url: "https://cdn.example/pyodide/" },
      importPyodideModule: () =>
        new Promise((resolve) => {
          resolveImport = () => {
            events.push("import-resolved");
            resolve({
              loadPyodide: async () => {
                events.push("loadPyodide");
                return fake.instance;
              },
            });
          };
        }),
      onStage: (stage) => events.push(`stage:${stage}`),
    });

    expect(events).toEqual([]);
    resolveImport?.();
    await promise;
    expect(events).toEqual([
      "import-resolved",
      "stage:runtime_download",
      "loadPyodide",
      "stage:runtime_ready",
    ]);
  });

  it("[TEST-TSRT-003] decodes inline: Base64 URIs directly with zero fetch calls and detects zip magic bytes", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch");
    const zipBytes = new Uint8Array([0x50, 0x4b, 0x03, 0x04, 0x14, 0x00]);
    const zipB64 = btoa(String.fromCharCode(...zipBytes));
    const pyText = "print('hello from inline')\n";
    const pyB64 = btoa(pyText);

    const decodedZip = await loadAsset(`inline:app.zip;base64,${zipB64}`);
    expect(new Uint8Array(decodedZip)).toEqual(zipBytes);
    const decodedRawZip = await loadAsset(`inline:${zipB64}`);
    expect(new Uint8Array(decodedRawZip)).toEqual(zipBytes);
    const decodedPy = await loadAsset(`inline:worker.py;base64,${pyB64}`);
    expect(new TextDecoder().decode(decodedPy)).toBe(pyText);
    expect(fetchSpy).not.toHaveBeenCalled();

    const fake = createFakePyodide();
    await loadPyodideRuntime({
      config: {
        index_url: "https://cdn.example/pyodide/",
        files: {
          [`inline:app.zip;base64,${zipB64}`]: "./_wc_app",
          [`inline:${zipB64}`]: "./_wc_raw",
          [`inline:worker.py;base64,${pyB64}`]: "./worker.py",
        },
      },
      importPyodideModule: async () => ({
        loadPyodide: async () => fake.instance,
      }),
    });

    expect(fetchSpy).not.toHaveBeenCalled();
    expect(fake.unpackArchive).toHaveBeenCalledTimes(2);
    expect(fake.unpackArchive).toHaveBeenNthCalledWith(1, expect.any(ArrayBuffer), "zip", {
      extractDir: "./_wc_app",
    });
    expect(fake.unpackArchive).toHaveBeenNthCalledWith(2, expect.any(ArrayBuffer), "zip", {
      extractDir: "./_wc_raw",
    });
    expect(fake.writeFile).toHaveBeenCalledWith("./worker.py", expect.any(Uint8Array));
    fetchSpy.mockRestore();
  });

  it("[TEST-TSRT-003] unpacks .whl URLs in config.files as zip archives", async () => {
    const fake = createFakePyodide();
    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockImplementation(async () => new Response(new Uint8Array([1, 2, 3]), { status: 200 }));

    await loadPyodideRuntime({
      config: {
        index_url: "https://cdn.example/pyodide/",
        files: {
          "https://cdn.example/webcompy-0.0.19-py3-none-any.whl": "./_wc_fw",
        },
      },
      importPyodideModule: async () => ({
        loadPyodide: async () => fake.instance,
      }),
    });

    expect(fake.unpackArchive).toHaveBeenCalledWith(expect.any(ArrayBuffer), "zip", {
      extractDir: "./_wc_fw",
    });
    expect(fake.writeFile).not.toHaveBeenCalled();
    fetchSpy.mockRestore();
  });
});
