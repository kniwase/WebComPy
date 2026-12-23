import { afterEach, describe, expect, it, vi } from "vitest";
import { startWorkerEntry } from "../src/workers/worker-entry";
import type { WorkerScopeLike } from "../src/workers/worker-entry";

describe("startWorkerEntry", () => {
  afterEach(() => {
    Reflect.deleteProperty(globalThis, "__webcompy_worker_host__");
  });

  it("[TEST-TSRT-008] posts alive, installs __webcompy_worker_host__, prepends _wc_worker_deps, and runs script/entrypoint", async () => {
    const scopePost = vi.fn();
    const scope: WorkerScopeLike = {
      postMessage: scopePost,
      onmessage: null,
    };
    const runPythonAsync = vi.fn().mockResolvedValue(undefined);
    const portPost = vi.fn();
    const port = { postMessage: portPost } as unknown as MessagePort;

    startWorkerEntry({
      scope,
      importPyodideModule: async () => ({
        loadPyodide: async () => ({
          FS: {
            mkdirTree: vi.fn(),
            writeFile: vi.fn(),
            analyzePath: (p: string) => ({ exists: p === "./_wc_worker_deps" }),
          },
          unpackArchive: vi.fn(),
          loadPackage: vi.fn().mockResolvedValue(undefined),
          runPythonAsync,
          pyimport: vi.fn(),
        }),
      }),
      resolvers: {
        inline: async () => new TextEncoder().encode("print('hi')").buffer,
      },
    });

    expect(scopePost).toHaveBeenCalledWith({ type: "wc_worker_alive" });

    scope.onmessage?.({
      data: {
        type: "wc_worker_boot",
        role: "compute",
        name: "calc",
        pyodide: { index_url: "https://cdn.example/pyodide/" },
        script_url: "inline:script",
        entrypoint: "calc_mod:main",
      },
      ports: [port],
    } as unknown as MessageEvent<unknown>);

    await vi.waitFor(() => {
      expect(runPythonAsync).toHaveBeenCalledTimes(2);
    });

    expect(globalThis.__webcompy_worker_host__).toEqual({
      controlPort: port,
      role: "compute",
      name: "calc",
    });
    expect(runPythonAsync).toHaveBeenNthCalledWith(1, expect.stringContaining("./_wc_worker_deps"));
    expect(runPythonAsync).toHaveBeenNthCalledWith(2, "print('hi')");
    expect(portPost).not.toHaveBeenCalled();
  });

  it("[TEST-TSRT-008] runs entrypoint supporting dotted WebWorker instances when script_url is absent", async () => {
    const scope: WorkerScopeLike = { postMessage: vi.fn(), onmessage: null };
    const runPythonAsync = vi.fn().mockResolvedValue(undefined);
    const port = { postMessage: vi.fn() } as unknown as MessagePort;

    startWorkerEntry({
      scope,
      importPyodideModule: async () => ({
        loadPyodide: async () => ({
          FS: { mkdirTree: vi.fn(), writeFile: vi.fn() },
          unpackArchive: vi.fn(),
          loadPackage: vi.fn().mockResolvedValue(undefined),
          runPythonAsync,
          pyimport: vi.fn(),
        }),
      }),
    });

    scope.onmessage?.({
      data: {
        type: "wc_worker_boot",
        role: "compute",
        name: "calc",
        pyodide: { index_url: "https://cdn.example/pyodide/" },
        entrypoint: "calc_mod:ns.worker",
      },
      ports: [port],
    } as unknown as MessageEvent<unknown>);

    await vi.waitFor(() => {
      expect(runPythonAsync).toHaveBeenCalledTimes(1);
    });

    expect(runPythonAsync).toHaveBeenCalledWith(expect.stringContaining('"calc_mod:ns.worker"'));
    expect(runPythonAsync).toHaveBeenCalledWith(
      expect.stringContaining("isinstance(_wc_target, WebWorker)"),
    );
  });

  it("[TEST-TSRT-008] reports wc_error to scope when controlPort is missing and to controlPort on boot failure", async () => {
    const scopePost1 = vi.fn();
    const scope1: WorkerScopeLike = { postMessage: scopePost1, onmessage: null };
    startWorkerEntry({ scope: scope1 });
    scope1.onmessage?.({
      data: {
        type: "wc_worker_boot",
        role: "compute",
        name: "w",
        pyodide: { index_url: "https://cdn.example/pyodide/" },
      },
      ports: [],
    } as unknown as MessageEvent<unknown>);

    expect(scopePost1).toHaveBeenCalledWith(
      expect.objectContaining({ type: "wc_error", phase: "boot" }),
    );

    const scopePost2 = vi.fn();
    const scope2: WorkerScopeLike = { postMessage: scopePost2, onmessage: null };
    const portPost = vi.fn();
    const port = { postMessage: portPost } as unknown as MessagePort;
    startWorkerEntry({
      scope: scope2,
      importPyodideModule: async () => {
        throw new Error("worker pyodide boom");
      },
    });
    scope2.onmessage?.({
      data: {
        type: "wc_worker_boot",
        role: "compute",
        name: "w2",
        pyodide: { index_url: "https://cdn.example/pyodide/" },
      },
      ports: [port],
    } as unknown as MessageEvent<unknown>);

    await vi.waitFor(() => {
      expect(portPost).toHaveBeenCalled();
    });
    expect(portPost).toHaveBeenCalledWith(
      expect.objectContaining({
        type: "wc_error",
        phase: "pyodide_load",
        error: "worker pyodide boom",
      }),
    );
  });

  it("[TEST-TSRT-008] boots built-in executor_worker when role is executor without script_url or entrypoint", async () => {
    const scope: WorkerScopeLike = { postMessage: vi.fn(), onmessage: null };
    const runPythonAsync = vi.fn().mockResolvedValue(undefined);
    const port = { postMessage: vi.fn() } as unknown as MessagePort;

    startWorkerEntry({
      scope,
      importPyodideModule: async () => ({
        loadPyodide: async () => ({
          FS: { mkdirTree: vi.fn(), writeFile: vi.fn() },
          unpackArchive: vi.fn(),
          loadPackage: vi.fn().mockResolvedValue(undefined),
          runPythonAsync,
          pyimport: vi.fn(),
        }),
      }),
    });

    scope.onmessage?.({
      data: {
        type: "wc_worker_boot",
        role: "executor",
        name: "__webcompy_executor__",
        pyodide: { index_url: "https://cdn.example/pyodide/" },
        sys_path_prepend: ["./_wc_app", "./_wc_fw"],
      },
      ports: [port],
    } as unknown as MessageEvent<unknown>);

    await vi.waitFor(() => {
      expect(runPythonAsync).toHaveBeenCalledTimes(2);
    });

    expect(runPythonAsync).toHaveBeenNthCalledWith(
      1,
      expect.stringContaining('["./_wc_app","./_wc_fw"]'),
    );
    expect(runPythonAsync).toHaveBeenNthCalledWith(
      2,
      expect.stringContaining("from webcompy.worker._executor_worker import executor_worker"),
    );
  });
});
