import { afterEach, describe, expect, it, vi } from "vitest";
import { WorkerHost } from "../src/core/worker-host";

interface FakePort {
  onmessage: ((event: MessageEvent<unknown>) => void) | null;
  onmessageerror: ((event: MessageEvent<unknown>) => void) | null;
  postMessage: ReturnType<typeof vi.fn>;
  start: ReturnType<typeof vi.fn>;
  close: ReturnType<typeof vi.fn>;
  emit: (data: unknown) => void;
}

function createFakeChannel(): { port1: FakePort; port2: FakePort; channel: MessageChannel } {
  const makePort = (): FakePort => {
    const port: FakePort = {
      onmessage: null,
      onmessageerror: null,
      postMessage: vi.fn(),
      start: vi.fn(),
      close: vi.fn(),
      emit(data: unknown) {
        port.onmessage?.({ data } as MessageEvent<unknown>);
      },
    };
    return port;
  };
  const port1 = makePort();
  const port2 = makePort();
  return {
    port1,
    port2,
    channel: { port1, port2 } as unknown as MessageChannel,
  };
}

interface FakeWorker {
  worker: Worker;
  postMessage: ReturnType<typeof vi.fn>;
  terminate: ReturnType<typeof vi.fn>;
  emitMessage: (data: unknown) => void;
}

function createFakeWorker(): FakeWorker {
  const obj = {
    onmessage: null as ((event: MessageEvent<unknown>) => void) | null,
    onerror: null as ((event: ErrorEvent) => void) | null,
    onmessageerror: null as ((event: MessageEvent<unknown>) => void) | null,
    postMessage: vi.fn(),
    terminate: vi.fn(),
  };
  return {
    worker: obj as unknown as Worker,
    postMessage: obj.postMessage,
    terminate: obj.terminate,
    emitMessage(data: unknown) {
      obj.onmessage?.({ data } as MessageEvent<unknown>);
    },
  };
}

describe("WorkerHost", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it("[TEST-TSRT-006] rejects and terminates when wc_worker_alive watchdog expires", async () => {
    vi.useFakeTimers();
    const fakeWorker = createFakeWorker();
    const fakeChannel = createFakeChannel();
    const host = new WorkerHost({
      defaultPyodide: { index_url: "https://cdn.example/pyodide/" },
      workerFactory: () => fakeWorker.worker,
      channelFactory: () => fakeChannel.channel,
      defaultAliveTimeoutMs: 500,
    });

    const spawnPromise = host.spawn({
      name: "calc",
      entry_url: "/worker.js",
      script_url: "/workers/calc.py",
    });
    const expectation = expect(spawnPromise).rejects.toThrow(/alive watchdog timed out/);
    vi.advanceTimersByTime(500);
    await expectation;
    expect(fakeWorker.terminate).toHaveBeenCalledTimes(1);
    expect(fakeChannel.port1.close).toHaveBeenCalledTimes(1);
    expect(fakeChannel.port2.close).toHaveBeenCalledTimes(1);
  });

  it("[TEST-TSRT-006] transfers controlPort on wc_worker_boot and resolves on __webcompy_ready__", async () => {
    const fakeWorker = createFakeWorker();
    const fakeChannel = createFakeChannel();
    const host = new WorkerHost({
      defaultPyodide: { index_url: "https://cdn.example/pyodide/" },
      workersManifest: {
        default_entry_url: "/_webcompy-runtime/worker-entry.js",
        entries: {
          calc: {
            role: "compute",
            script_url: "/workers/calc.py",
            config: { a: 1, nested: { x: 10 } },
          },
        },
      },
      workerFactory: () => fakeWorker.worker,
      channelFactory: () => fakeChannel.channel,
    });

    const spawnPromise = host.spawn({
      name: "calc",
      config: { nested: { y: 20 } },
    });

    fakeWorker.emitMessage({ type: "wc_worker_alive" });
    expect(fakeWorker.postMessage).toHaveBeenCalledWith(
      {
        type: "wc_worker_boot",
        role: "compute",
        name: "calc",
        pyodide: { index_url: "https://cdn.example/pyodide/" },
        script_url: "/workers/calc.py",
        config: { a: 1, nested: { x: 10, y: 20 } },
      },
      [fakeChannel.port2],
    );
    expect(fakeChannel.port1.start).toHaveBeenCalledTimes(1);

    fakeChannel.port1.emit({ type: "__webcompy_ready__" });
    const handle = await spawnPromise;
    expect(handle.name).toBe("calc");
    expect(handle.runtime).toBe("pyodide");
    expect(fakeWorker.worker.onmessage).toBeNull();
    expect(fakeWorker.worker.onerror).toBeNull();
    expect(fakeWorker.worker.onmessageerror).toBeNull();
    expect(fakeChannel.port1.onmessage).toBeNull();
    expect(fakeChannel.port1.onmessageerror).toBeNull();
    handle.terminate();
    expect(fakeWorker.terminate).toHaveBeenCalledTimes(1);
  });

  it("[TEST-TSRT-006] supports runtime:'js' workers and rejects on wc_error", async () => {
    const fakeWorker = createFakeWorker();
    const fakeChannel = createFakeChannel();
    const host = new WorkerHost({
      defaultPyodide: { index_url: "https://cdn.example/pyodide/" },
      workersManifest: {
        entries: {
          jsw: {
            role: "compute",
            runtime: "js",
            entry_url: "/workers/jsw.js",
          },
        },
      },
      workerFactory: () => fakeWorker.worker,
      channelFactory: () => fakeChannel.channel,
    });

    const spawnPromise = host.spawn({ name: "jsw" });
    fakeWorker.emitMessage({ type: "wc_worker_alive" });
    const bootCall = fakeWorker.postMessage.mock.calls[0];
    expect(bootCall).toBeDefined();
    const bootMessage = bootCall?.[0] as Record<string, unknown>;
    expect(bootMessage["type"]).toBe("wc_worker_boot");
    expect("pyodide" in bootMessage).toBe(false);
    fakeChannel.port1.emit({ type: "__webcompy_ready__" });
    const handle = await spawnPromise;
    expect(handle.runtime).toBe("js");
    expect(fakeWorker.worker.onmessage).toBeNull();
    expect(fakeChannel.port1.onmessage).toBeNull();

    const failingWorker = createFakeWorker();
    const failingChannel = createFakeChannel();
    const failHost = new WorkerHost({
      defaultPyodide: { index_url: "https://cdn.example/pyodide/" },
      workerFactory: () => failingWorker.worker,
      channelFactory: () => failingChannel.channel,
    });
    const failPromise = failHost.spawn({
      name: "bad",
      entry_url: "/worker.js",
      script_url: "/workers/bad.py",
    });
    failingWorker.emitMessage({ type: "wc_worker_alive" });
    failingChannel.port1.emit({ type: "wc_error", phase: "worker_script_exec", error: "boom" });
    await expect(failPromise).rejects.toThrow(/\[worker_script_exec\] boom/);
    expect(failingWorker.terminate).toHaveBeenCalledTimes(1);
  });

  it("[TEST-TSRT-006] merges per-worker config into pyodide and forwards defaultSysPathPrepend", async () => {
    const fakeWorker = createFakeWorker();
    const fakeChannel = createFakeChannel();
    const host = new WorkerHost({
      defaultPyodide: {
        index_url: "https://cdn.example/pyodide/",
        packages: ["numpy"],
        files: { "/app.zip": "./_wc_app" },
      },
      defaultSysPathPrepend: ["./_wc_app", "./_wc_fw"],
      workersManifest: {
        default_entry_url: "/_webcompy-runtime/worker-entry.js",
        entries: {
          chart: {
            role: "compute",
            script_url: "/_webcompy-worker/chart.py",
            config: {
              packages: ["numpy", "matplotlib"],
              files: { "/worker_deps.zip": "./_wc_worker_deps" },
              lockFileURL: "/pyodide-lock.json",
            },
          },
        },
      },
      workerFactory: () => fakeWorker.worker,
      channelFactory: () => fakeChannel.channel,
    });

    const spawnPromise = host.spawn({ name: "chart" });
    fakeWorker.emitMessage({ type: "wc_worker_alive" });
    expect(fakeWorker.postMessage).toHaveBeenCalledWith(
      expect.objectContaining({
        type: "wc_worker_boot",
        role: "compute",
        name: "chart",
        sys_path_prepend: ["./_wc_app", "./_wc_fw"],
        pyodide: {
          index_url: "https://cdn.example/pyodide/",
          lockfile_url: "/pyodide-lock.json",
          packages: ["numpy", "matplotlib"],
          files: {
            "/app.zip": "./_wc_app",
            "/worker_deps.zip": "./_wc_worker_deps",
          },
        },
      }),
      [fakeChannel.port2],
    );
    fakeChannel.port1.emit({ type: "__webcompy_ready__" });
    await spawnPromise;

    const isolatedWorker = createFakeWorker();
    const isolatedChannel = createFakeChannel();
    const isoHost = new WorkerHost({
      defaultPyodide: {
        index_url: "https://cdn.example/pyodide/",
        packages: ["numpy"],
        files: { "/app.zip": "./_wc_app" },
      },
      defaultSysPathPrepend: ["./_wc_app"],
      workerFactory: () => isolatedWorker.worker,
      channelFactory: () => isolatedChannel.channel,
    });
    const isoPromise = isoHost.spawn({
      name: "iso",
      entry_url: "/_webcompy-runtime/worker-entry.js",
      script_url: "/workers/iso.py",
      pyodide: { index_url: "https://cdn.example/pyodide/" },
    });
    isolatedWorker.emitMessage({ type: "wc_worker_alive" });
    const isoBoot = isolatedWorker.postMessage.mock.calls[0]?.[0] as Record<string, unknown>;
    expect(isoBoot["pyodide"]).toEqual({ index_url: "https://cdn.example/pyodide/" });
    expect("sys_path_prepend" in isoBoot).toBe(false);
    isolatedChannel.port1.emit({ type: "__webcompy_ready__" });
    await isoPromise;
  });

  it("[TEST-TSRT-006] allows worker config to override index_url and clear lockfile_url with null", async () => {
    const fakeWorker = createFakeWorker();
    const fakeChannel = createFakeChannel();
    const host = new WorkerHost({
      defaultPyodide: {
        index_url: "/_webcompy-assets/314.0.3/pyodide/",
        lockfile_url: "/_webcompy-assets/314.0.3/pyodide/pyodide-lock.json",
      },
      workersManifest: {
        default_entry_url: "/_webcompy-runtime/worker-entry.js",
        entries: {
          cdn: {
            role: "compute",
            script_url: "/workers/cdn.py",
            config: {
              index_url: "https://cdn.jsdelivr.net/pyodide/v314.0.3/full/",
              lockFileURL: null,
            },
          },
        },
      },
      workerFactory: () => fakeWorker.worker,
      channelFactory: () => fakeChannel.channel,
    });

    const spawnPromise = host.spawn({ name: "cdn" });
    fakeWorker.emitMessage({ type: "wc_worker_alive" });
    const boot = fakeWorker.postMessage.mock.calls[0]?.[0] as Record<string, unknown>;
    expect(boot["pyodide"]).toEqual({
      index_url: "https://cdn.jsdelivr.net/pyodide/v314.0.3/full/",
    });
    fakeChannel.port1.emit({ type: "__webcompy_ready__" });
    await spawnPromise;
  });

  it("[TEST-TSRT-006] unions packages, clears null fields, and honors lockFileURL and interpreter overrides", async () => {
    const fakeWorker = createFakeWorker();
    const fakeChannel = createFakeChannel();
    const host = new WorkerHost({
      defaultPyodide: {
        index_url: "/_webcompy-assets/314.0.3/pyodide/",
        lockfile_url: "/_webcompy-assets/314.0.3/pyodide/pyodide-lock.json",
        packages: ["micropip"],
        files: { "/app.zip": "./_wc_app", "/keep.py": "./keep.py" },
        js_modules: { "/a.js": "modA", "/b.js": "modB" },
      },
      workersManifest: {
        default_entry_url: "/_webcompy-runtime/worker-entry.js",
        entries: {
          merged: {
            role: "compute",
            script_url: "/workers/merged.py",
            config: {
              index_url: "/old/pyodide/",
              lockfile_url: "/old/pyodide-lock.json",
              packages: ["numpy", "scipy"],
            },
          },
        },
      },
      workerFactory: () => fakeWorker.worker,
      channelFactory: () => fakeChannel.channel,
    });

    const spawnPromise = host.spawn({
      name: "merged",
      config: {
        interpreter: "https://cdn.example/v314/pyodide.mjs",
        lockFileURL: null,
        packages: ["scipy", "matplotlib"],
        files: { "/app.zip": null },
        js_modules: { "/a.js": null },
      },
    });
    fakeWorker.emitMessage({ type: "wc_worker_alive" });
    const boot = fakeWorker.postMessage.mock.calls[0]?.[0] as Record<string, unknown>;
    expect(boot["pyodide"]).toEqual({
      index_url: "https://cdn.example/v314/",
      packages: ["micropip", "numpy", "scipy", "matplotlib"],
      files: { "/keep.py": "./keep.py" },
      js_modules: { "/b.js": "modB" },
    });
    fakeChannel.port1.emit({ type: "__webcompy_ready__" });
    await spawnPromise;

    const clearedWorker = createFakeWorker();
    const clearedChannel = createFakeChannel();
    const clearHost = new WorkerHost({
      defaultPyodide: {
        index_url: "/_webcompy-assets/314.0.3/pyodide/",
        packages: ["numpy"],
        files: { "/app.zip": "./_wc_app" },
        js_modules: { "/a.js": "modA" },
      },
      workersManifest: {
        default_entry_url: "/_webcompy-runtime/worker-entry.js",
        entries: { clear: { role: "compute", script_url: "/workers/clear.py" } },
      },
      workerFactory: () => clearedWorker.worker,
      channelFactory: () => clearedChannel.channel,
    });
    const clearPromise = clearHost.spawn({
      name: "clear",
      config: { packages: null, files: null, js_modules: null },
    });
    clearedWorker.emitMessage({ type: "wc_worker_alive" });
    const clearBoot = clearedWorker.postMessage.mock.calls[0]?.[0] as Record<string, unknown>;
    expect(clearBoot["pyodide"]).toEqual({
      index_url: "/_webcompy-assets/314.0.3/pyodide/",
    });
    clearedChannel.port1.emit({ type: "__webcompy_ready__" });
    await clearPromise;
  });

  it("[TEST-TSRT-006] rejects pyodide compute workers missing script_url and entrypoint but allows executor", async () => {
    const workerFactory = vi.fn();
    const host = new WorkerHost({
      defaultPyodide: { index_url: "https://cdn.example/pyodide/" },
      workersManifest: {
        default_entry_url: "/_webcompy-runtime/worker-entry.js",
        entries: {
          incomplete: { role: "compute" },
        },
      },
      workerFactory,
      channelFactory: () => createFakeChannel().channel,
    });

    await expect(host.spawn({ name: "incomplete" })).rejects.toThrow(
      /Worker 'incomplete' requires either script_url or entrypoint/,
    );
    await expect(host.spawn({ name: "unknown" })).rejects.toThrow(
      /Worker 'unknown' requires either script_url or entrypoint/,
    );
    expect(workerFactory).not.toHaveBeenCalled();

    const execWorker = createFakeWorker();
    const execChannel = createFakeChannel();
    const execHost = new WorkerHost({
      defaultPyodide: { index_url: "https://cdn.example/pyodide/" },
      workersManifest: {
        default_entry_url: "/_webcompy-runtime/worker-entry.js",
      },
      workerFactory: () => execWorker.worker,
      channelFactory: () => execChannel.channel,
    });
    const execPromise = execHost.spawn({ name: "__webcompy_executor__", role: "executor" });
    execWorker.emitMessage({ type: "wc_worker_alive" });
    execChannel.port1.emit({ type: "__webcompy_ready__" });
    const handle = await execPromise;
    expect(handle.name).toBe("__webcompy_executor__");
    handle.terminate();
  });

  it("[TEST-TSRT-006] drops defaultPyodide fields when manifestEntry clears with null and options.config replaces them", async () => {
    const fakeWorker = createFakeWorker();
    const fakeChannel = createFakeChannel();
    const host = new WorkerHost({
      defaultPyodide: {
        index_url: "/_webcompy-assets/314.0.3/pyodide/",
        lockfile_url: "/_webcompy-assets/314.0.3/pyodide/pyodide-lock.json",
        packages: ["micropip", "numpy"],
        files: { "/app.zip": "./_wc_app" },
        js_modules: { "/base.js": "baseMod" },
      },
      workersManifest: {
        default_entry_url: "/_webcompy-runtime/worker-entry.js",
        entries: {
          replaced: {
            role: "compute",
            script_url: "/workers/replaced.py",
            config: {
              packages: null,
              files: null,
              js_modules: null,
            },
          },
        },
      },
      workerFactory: () => fakeWorker.worker,
      channelFactory: () => fakeChannel.channel,
    });

    const spawnPromise = host.spawn({
      name: "replaced",
      config: {
        packages: ["scipy"],
        files: { "/extra.py": "./extra.py" },
        js_modules: { "/extra.js": "extraMod" },
      },
    });
    fakeWorker.emitMessage({ type: "wc_worker_alive" });
    const boot = fakeWorker.postMessage.mock.calls[0]?.[0] as Record<string, unknown>;
    expect(boot["pyodide"]).toEqual({
      index_url: "/_webcompy-assets/314.0.3/pyodide/",
      lockfile_url: "/_webcompy-assets/314.0.3/pyodide/pyodide-lock.json",
      packages: ["scipy"],
      files: { "/extra.py": "./extra.py" },
      js_modules: { "/extra.js": "extraMod" },
    });
    fakeChannel.port1.emit({ type: "__webcompy_ready__" });
    await spawnPromise;
  });

  it("[TEST-TSRT-006] drops defaultPyodide and manifestEntry fields listed in options.reset_fields before applying options.config", async () => {
    const fakeWorker = createFakeWorker();
    const fakeChannel = createFakeChannel();
    const host = new WorkerHost({
      defaultPyodide: {
        index_url: "/_webcompy-assets/314.0.3/pyodide/",
        lockfile_url: "/_webcompy-assets/314.0.3/pyodide/pyodide-lock.json",
        packages: ["micropip"],
        files: { "/app.zip": "./_wc_app" },
        js_modules: { "/base.js": "baseMod" },
      },
      workersManifest: {
        default_entry_url: "/_webcompy-runtime/worker-entry.js",
        entries: {
          reset: {
            role: "compute",
            script_url: "/workers/reset.py",
            config: {
              packages: ["numpy"],
              files: { "/manifest.py": "./manifest.py" },
              js_modules: { "/manifest.js": "manifestMod" },
            },
          },
        },
      },
      workerFactory: () => fakeWorker.worker,
      channelFactory: () => fakeChannel.channel,
    });

    const spawnPromise = host.spawn({
      name: "reset",
      reset_fields: ["packages", "files", "js_modules"],
      config: {
        packages: ["scipy"],
        files: { "/extra.py": "./extra.py" },
        js_modules: { "/extra.js": "extraMod" },
      },
    });
    fakeWorker.emitMessage({ type: "wc_worker_alive" });
    const boot = fakeWorker.postMessage.mock.calls[0]?.[0] as Record<string, unknown>;
    expect(boot["pyodide"]).toEqual({
      index_url: "/_webcompy-assets/314.0.3/pyodide/",
      lockfile_url: "/_webcompy-assets/314.0.3/pyodide/pyodide-lock.json",
      packages: ["scipy"],
      files: { "/extra.py": "./extra.py" },
      js_modules: { "/extra.js": "extraMod" },
    });
    fakeChannel.port1.emit({ type: "__webcompy_ready__" });
    await spawnPromise;
  });

  it("[TEST-TSRT-006] launches Blob Worker when inline_entry_code is set and revokes Blob URL on terminate", async () => {
    const createObjectURL = vi
      .spyOn(URL, "createObjectURL")
      .mockReturnValue("blob:single-file-worker-1");
    const revokeObjectURL = vi.spyOn(URL, "revokeObjectURL").mockImplementation(() => undefined);
    const fakeWorker = createFakeWorker();
    const fakeChannel = createFakeChannel();
    const workerFactory = vi.fn(() => fakeWorker.worker);

    const host = new WorkerHost({
      defaultPyodide: { index_url: "https://cdn.example/pyodide/" },
      workersManifest: {
        inline_entry_code: "self.postMessage({ type: 'wc_worker_alive' });",
        entries: {
          calc: {
            role: "compute",
            script_url: "inline:calc.py;base64,cHJpbnQoMSk=",
          },
        },
      },
      workerFactory,
      channelFactory: () => fakeChannel.channel,
    });

    const spawnPromise = host.spawn({ name: "calc" });
    expect(createObjectURL).toHaveBeenCalledTimes(1);
    const blobArg = createObjectURL.mock.calls[0]?.[0];
    expect(blobArg).toBeInstanceOf(Blob);
    expect(workerFactory).toHaveBeenCalledWith("blob:single-file-worker-1", { type: "module" });

    fakeWorker.emitMessage({ type: "wc_worker_alive" });
    fakeChannel.port1.emit({ type: "__webcompy_ready__" });
    const handle = await spawnPromise;
    expect(revokeObjectURL).not.toHaveBeenCalled();

    handle.terminate();
    expect(revokeObjectURL).toHaveBeenCalledWith("blob:single-file-worker-1");
    handle.terminate();
    expect(revokeObjectURL).toHaveBeenCalledTimes(1);

    createObjectURL.mockRestore();
    revokeObjectURL.mockRestore();
  });

  it("[TEST-TSRT-006] never creates Blob URLs when default_entry_url is configured", async () => {
    const createObjectURL = vi.spyOn(URL, "createObjectURL");
    const fakeWorker = createFakeWorker();
    const fakeChannel = createFakeChannel();
    const workerFactory = vi.fn(() => fakeWorker.worker);

    const host = new WorkerHost({
      defaultPyodide: { index_url: "https://cdn.example/pyodide/" },
      workersManifest: {
        default_entry_url: "/_webcompy-runtime/worker-entry.js",
        entries: {
          calc: { role: "compute", script_url: "/_webcompy-worker/calc.py" },
        },
      },
      workerFactory,
      channelFactory: () => fakeChannel.channel,
    });

    const spawnPromise = host.spawn({ name: "calc" });
    fakeWorker.emitMessage({ type: "wc_worker_alive" });
    fakeChannel.port1.emit({ type: "__webcompy_ready__" });
    const handle = await spawnPromise;
    expect(createObjectURL).not.toHaveBeenCalled();
    expect(workerFactory).toHaveBeenCalledWith("/_webcompy-runtime/worker-entry.js", {
      type: "module",
    });
    handle.terminate();
    createObjectURL.mockRestore();
  });

  it("[TEST-TSRT-006] does not allocate a Blob URL when spawn validation fails before worker creation", async () => {
    const createObjectURL = vi.spyOn(URL, "createObjectURL");
    const workerFactory = vi.fn();

    try {
      const hostWithoutPyodide = new WorkerHost({
        workersManifest: {
          inline_entry_code: "self.postMessage({ type: 'wc_worker_alive' });",
          entries: {
            calc: {
              role: "compute",
              script_url: "inline:calc.py;base64,cHJpbnQoMSk=",
            },
          },
        },
        workerFactory,
      });

      await expect(hostWithoutPyodide.spawn({ name: "unknown" })).rejects.toThrow(
        /requires either script_url or entrypoint/,
      );
      await expect(hostWithoutPyodide.spawn({ name: "calc" })).rejects.toThrow(
        /No Pyodide configuration available/,
      );
      expect(createObjectURL).not.toHaveBeenCalled();
      expect(workerFactory).not.toHaveBeenCalled();
    } finally {
      createObjectURL.mockRestore();
    }
  });

  it("[TEST-TSRT-006] revokes Blob URL if workerFactory throws synchronously", async () => {
    const createObjectURL = vi
      .spyOn(URL, "createObjectURL")
      .mockReturnValue("blob:single-file-worker-sync-err");
    const revokeObjectURL = vi.spyOn(URL, "revokeObjectURL").mockImplementation(() => undefined);

    try {
      const host = new WorkerHost({
        defaultPyodide: { index_url: "https://cdn.example/pyodide/" },
        workersManifest: {
          inline_entry_code: "self.postMessage({ type: 'wc_worker_alive' });",
          entries: {
            calc: {
              role: "compute",
              script_url: "inline:calc.py;base64,cHJpbnQoMSk=",
            },
          },
        },
        workerFactory: () => {
          throw new Error("workerFactory boom");
        },
      });

      await expect(host.spawn({ name: "calc" })).rejects.toThrow("workerFactory boom");
      expect(createObjectURL).toHaveBeenCalledTimes(1);
      expect(revokeObjectURL).toHaveBeenCalledTimes(1);
      expect(revokeObjectURL).toHaveBeenCalledWith("blob:single-file-worker-sync-err");
    } finally {
      createObjectURL.mockRestore();
      revokeObjectURL.mockRestore();
    }
  });

  it("[TEST-TSRT-006] revokes Blob URL and terminates worker if channelFactory throws synchronously", async () => {
    const createObjectURL = vi
      .spyOn(URL, "createObjectURL")
      .mockReturnValue("blob:single-file-worker-chan-err");
    const revokeObjectURL = vi.spyOn(URL, "revokeObjectURL").mockImplementation(() => undefined);
    const fakeWorker = createFakeWorker();

    try {
      const host = new WorkerHost({
        defaultPyodide: { index_url: "https://cdn.example/pyodide/" },
        workersManifest: {
          inline_entry_code: "self.postMessage({ type: 'wc_worker_alive' });",
          entries: {
            calc: {
              role: "compute",
              script_url: "inline:calc.py;base64,cHJpbnQoMSk=",
            },
          },
        },
        workerFactory: () => fakeWorker.worker,
        channelFactory: () => {
          throw new Error("channelFactory boom");
        },
      });

      await expect(host.spawn({ name: "calc" })).rejects.toThrow("channelFactory boom");
      expect(createObjectURL).toHaveBeenCalledTimes(1);
      expect(revokeObjectURL).toHaveBeenCalledTimes(1);
      expect(revokeObjectURL).toHaveBeenCalledWith("blob:single-file-worker-chan-err");
      expect(fakeWorker.terminate).toHaveBeenCalledTimes(1);
    } finally {
      createObjectURL.mockRestore();
      revokeObjectURL.mockRestore();
    }
  });
});
