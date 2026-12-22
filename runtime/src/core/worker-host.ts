import { mergeWorkerConfig } from "./config-merge";
import type {
  PyodideConfig,
  WorkerBootMessage,
  WorkerErrorMessage,
  WorkerHandle,
  WorkerHostLike,
  WorkerResetField,
  WorkerSpawnOptions,
  WorkersManifest,
} from "./types";

const DEFAULT_ALIVE_TIMEOUT_MS = 30_000;
const DEFAULT_READY_TIMEOUT_MS = 120_000;

export interface WorkerHostOptions {
  readonly workersManifest?: WorkersManifest;
  readonly defaultPyodide?: PyodideConfig;
  readonly defaultSysPathPrepend?: readonly string[];
  readonly workerFactory?: (url: string, options: WorkerOptions) => Worker;
  readonly channelFactory?: () => MessageChannel;
  readonly defaultAliveTimeoutMs?: number;
  readonly defaultReadyTimeoutMs?: number;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function interpreterToIndexUrl(value: string): string {
  let stripped = value.trim();
  if (stripped.endsWith("pyodide.mjs")) {
    stripped = stripped.slice(0, -"pyodide.mjs".length);
  }
  return !stripped || stripped.endsWith("/") ? stripped : `${stripped}/`;
}

function mergePackagesUnion(base: unknown, override: unknown): unknown {
  if (override === null) {
    return null;
  }
  if (!Array.isArray(override)) {
    return override;
  }
  const merged = new Set<string>();
  if (Array.isArray(base)) {
    for (const item of base) {
      if (typeof item === "string" && item.length > 0) {
        merged.add(item);
      }
    }
  }
  for (const item of override) {
    if (typeof item === "string" && item.length > 0) {
      merged.add(item);
    }
  }
  return Array.from(merged);
}

function mergeWorkerConfigForHost(
  base: Record<string, unknown> | undefined,
  override: Record<string, unknown> | undefined,
): Record<string, unknown> {
  const merged = mergeWorkerConfig(base, override);
  if (override !== undefined) {
    if ("packages" in override && override["packages"] !== undefined) {
      merged["packages"] = mergePackagesUnion(base?.["packages"], override["packages"]);
    }
    if ("lockFileURL" in override && !("lockfile_url" in override)) {
      delete merged["lockfile_url"];
      merged["lockFileURL"] = override["lockFileURL"];
    } else if ("lockfile_url" in override && !("lockFileURL" in override)) {
      delete merged["lockFileURL"];
      merged["lockfile_url"] = override["lockfile_url"];
    }
    if ("interpreter" in override && !("index_url" in override)) {
      delete merged["index_url"];
      merged["interpreter"] = override["interpreter"];
    } else if ("index_url" in override && !("interpreter" in override)) {
      delete merged["interpreter"];
      merged["index_url"] = override["index_url"];
    }
  }
  return merged;
}

function mergeConfigIntoPyodide(
  base: PyodideConfig,
  config: Record<string, unknown>,
): PyodideConfig {
  const rawIndexUrl = config["index_url"];
  const rawInterpreter = config["interpreter"];
  const rawPackages = config["packages"];
  const rawFiles = config["files"];
  const hasLockfileKey = "lockfile_url" in config || "lockFileURL" in config;
  const rawLockfile = "lockfile_url" in config ? config["lockfile_url"] : config["lockFileURL"];
  const rawJsModules = config["js_modules"];

  const indexUrl =
    typeof rawIndexUrl === "string" && rawIndexUrl.length > 0
      ? rawIndexUrl
      : typeof rawInterpreter === "string" && rawInterpreter.trim().length > 0
        ? interpreterToIndexUrl(rawInterpreter)
        : base.index_url;

  let packages: readonly string[] | undefined = base.packages;
  if (rawPackages === null) {
    packages = undefined;
  } else if (Array.isArray(rawPackages)) {
    const mergedSet = new Set<string>(base.packages ?? []);
    for (const item of rawPackages) {
      if (typeof item === "string" && item.length > 0) {
        mergedSet.add(item);
      }
    }
    packages = Array.from(mergedSet);
  }

  let files: Readonly<Record<string, string>> | undefined = base.files;
  if (rawFiles === null) {
    files = undefined;
  } else if (isRecord(rawFiles)) {
    const mergedFiles: Record<string, string> = { ...(base.files ?? {}) };
    for (const [src, dest] of Object.entries(rawFiles)) {
      if (dest === null) {
        delete mergedFiles[src];
      } else if (typeof dest === "string") {
        mergedFiles[src] = dest;
      }
    }
    files = mergedFiles;
  }

  const lockfileUrl = hasLockfileKey
    ? rawLockfile === null
      ? undefined
      : typeof rawLockfile === "string"
        ? rawLockfile
        : base.lockfile_url
    : base.lockfile_url;

  let jsModules: Readonly<Record<string, string>> | undefined = base.js_modules;
  if (rawJsModules === null) {
    jsModules = undefined;
  } else if (isRecord(rawJsModules)) {
    const mergedModules: Record<string, string> = { ...(base.js_modules ?? {}) };
    for (const [k, v] of Object.entries(rawJsModules)) {
      if (v === null) {
        delete mergedModules[k];
      } else if (typeof v === "string") {
        mergedModules[k] = v;
      }
    }
    jsModules = mergedModules;
  }

  return {
    index_url: indexUrl,
    ...(lockfileUrl !== undefined ? { lockfile_url: lockfileUrl } : {}),
    ...(packages !== undefined && packages.length > 0 ? { packages } : {}),
    ...(files !== undefined && Object.keys(files).length > 0 ? { files } : {}),
    ...(jsModules !== undefined && Object.keys(jsModules).length > 0
      ? { js_modules: jsModules }
      : {}),
  };
}

function applyResetFields(
  base: PyodideConfig,
  resetFields: readonly WorkerResetField[],
): PyodideConfig {
  const resetSet = new Set<WorkerResetField>(resetFields);
  return {
    index_url: base.index_url,
    ...(base.lockfile_url !== undefined ? { lockfile_url: base.lockfile_url } : {}),
    ...(base.packages !== undefined && !resetSet.has("packages")
      ? { packages: base.packages }
      : {}),
    ...(base.files !== undefined && !resetSet.has("files") ? { files: base.files } : {}),
    ...(base.js_modules !== undefined && !resetSet.has("js_modules")
      ? { js_modules: base.js_modules }
      : {}),
  };
}

function formatWorkerError(name: string, data: Record<string, unknown>): Error {
  const err = data as Partial<WorkerErrorMessage>;
  const phase = typeof err.phase === "string" && err.phase ? `[${err.phase}] ` : "";
  const message = typeof err.error === "string" && err.error ? err.error : "Worker runtime error";
  return new Error(`Worker '${name}' ${phase}${message}`);
}

export class WorkerHost implements WorkerHostLike {
  private readonly workersManifest: WorkersManifest | undefined;
  private readonly defaultPyodide: PyodideConfig | undefined;
  private readonly defaultSysPathPrepend: readonly string[] | undefined;
  private readonly workerFactory: (url: string, options: WorkerOptions) => Worker;
  private readonly channelFactory: () => MessageChannel;
  private readonly defaultAliveTimeoutMs: number;
  private readonly defaultReadyTimeoutMs: number;

  constructor(options: WorkerHostOptions = {}) {
    this.workersManifest = options.workersManifest;
    this.defaultPyodide = options.defaultPyodide;
    this.defaultSysPathPrepend = options.defaultSysPathPrepend;
    this.workerFactory =
      options.workerFactory ?? ((url, workerOptions) => new Worker(url, workerOptions));
    this.channelFactory = options.channelFactory ?? (() => new MessageChannel());
    this.defaultAliveTimeoutMs = options.defaultAliveTimeoutMs ?? DEFAULT_ALIVE_TIMEOUT_MS;
    this.defaultReadyTimeoutMs = options.defaultReadyTimeoutMs ?? DEFAULT_READY_TIMEOUT_MS;
  }

  async spawn(options: WorkerSpawnOptions): Promise<WorkerHandle> {
    const manifestEntry = this.workersManifest?.entries?.[options.name];
    const runtime = options.runtime ?? manifestEntry?.runtime ?? "pyodide";
    const role = options.role ?? manifestEntry?.role ?? "compute";
    const entryUrl =
      options.entry_url ?? manifestEntry?.entry_url ?? this.workersManifest?.default_entry_url;
    const inlineEntryCode = this.workersManifest?.inline_entry_code;
    const usableInlineEntryCode =
      typeof inlineEntryCode === "string" && inlineEntryCode.length > 0 ? inlineEntryCode : null;
    if (!entryUrl && usableInlineEntryCode === null) {
      throw new Error(`No entry_url configured for worker '${options.name}'`);
    }

    const config = mergeWorkerConfigForHost(manifestEntry?.config, options.config);
    const scriptUrl = options.script_url ?? manifestEntry?.script_url;
    const entrypoint = options.entrypoint ?? manifestEntry?.entrypoint;
    if (runtime === "pyodide" && role !== "executor" && !scriptUrl && !entrypoint) {
      throw new Error(
        `Worker '${options.name}' requires either script_url or entrypoint for Pyodide compute workers`,
      );
    }
    let pyodideConfig: PyodideConfig | undefined;
    if (runtime === "pyodide") {
      if (options.pyodide !== undefined) {
        pyodideConfig = options.pyodide;
      } else if (this.defaultPyodide !== undefined) {
        let acc = this.defaultPyodide;
        if (manifestEntry?.config !== undefined) {
          acc = mergeConfigIntoPyodide(acc, manifestEntry.config);
        }
        if (options.reset_fields !== undefined && options.reset_fields.length > 0) {
          acc = applyResetFields(acc, options.reset_fields);
        }
        if (options.config !== undefined) {
          acc = mergeConfigIntoPyodide(acc, options.config);
        }
        pyodideConfig = acc;
      }
    }
    const sysPathPrepend =
      runtime === "pyodide"
        ? (options.sys_path_prepend ??
          (options.pyodide === undefined ? this.defaultSysPathPrepend : undefined))
        : undefined;

    if (runtime === "pyodide" && pyodideConfig === undefined) {
      throw new Error(`No Pyodide configuration available for worker '${options.name}'`);
    }

    const aliveTimeoutMs = options.aliveTimeoutMs ?? this.defaultAliveTimeoutMs;
    const readyTimeoutMs = options.readyTimeoutMs ?? this.defaultReadyTimeoutMs;

    let blobUrl: string | null = null;
    const revokeBlobUrl = (): void => {
      if (blobUrl !== null) {
        try {
          URL.revokeObjectURL(blobUrl);
        } catch {
          void 0;
        }
        blobUrl = null;
      }
    };

    let spawnUrl: string;
    if (entryUrl) {
      spawnUrl = entryUrl;
    } else if (usableInlineEntryCode !== null) {
      const blob = new Blob([usableInlineEntryCode], { type: "text/javascript" });
      blobUrl = URL.createObjectURL(blob);
      spawnUrl = blobUrl;
    } else {
      throw new Error(`No entry_url configured for worker '${options.name}'`);
    }

    let worker: Worker;
    try {
      worker = this.workerFactory(spawnUrl, { type: "module" });
    } catch (err) {
      revokeBlobUrl();
      throw err;
    }

    let channel: MessageChannel;
    let port1: MessagePort;
    let port2: MessagePort;
    try {
      channel = this.channelFactory();
      port1 = channel.port1;
      port2 = channel.port2;
    } catch (err) {
      revokeBlobUrl();
      try {
        worker.terminate();
      } catch {
        void 0;
      }
      throw err;
    }

    let port2Transferred = false;
    let settled = false;

    const cleanup = (): void => {
      revokeBlobUrl();
      try {
        port1.onmessage = null;
        port1.onmessageerror = null;
        port1.close();
      } catch {
        void 0;
      }
      if (!port2Transferred) {
        try {
          port2.close();
        } catch {
          void 0;
        }
      }
      try {
        worker.onmessage = null;
        worker.onerror = null;
        worker.onmessageerror = null;
        worker.terminate();
      } catch {
        void 0;
      }
    };

    try {
      await new Promise<void>((resolve, reject) => {
        let aliveDone = false;
        let readyDone = false;
        let aliveTimer: ReturnType<typeof setTimeout> | null = null;
        let readyTimer: ReturnType<typeof setTimeout> | null = null;

        const clearTimers = (): void => {
          if (aliveTimer !== null) {
            clearTimeout(aliveTimer);
            aliveTimer = null;
          }
          if (readyTimer !== null) {
            clearTimeout(readyTimer);
            readyTimer = null;
          }
        };

        const detachHandshakeListeners = (): void => {
          worker.onmessage = null;
          worker.onerror = null;
          worker.onmessageerror = null;
          port1.onmessage = null;
          port1.onmessageerror = null;
        };

        const failOnce = (err: Error): void => {
          if (settled) return;
          settled = true;
          clearTimers();
          detachHandshakeListeners();
          reject(err);
        };

        worker.onerror = (event: ErrorEvent) => {
          const msg = event.message || "Unhandled worker error";
          failOnce(new Error(`Worker '${options.name}' error: ${msg}`));
        };

        worker.onmessageerror = () => {
          failOnce(new Error(`Worker '${options.name}' message deserialization error`));
        };

        port1.onmessageerror = () => {
          failOnce(new Error(`Worker '${options.name}' controlPort deserialization error`));
        };

        port1.onmessage = (event: MessageEvent<unknown>) => {
          const data = event.data;
          if (!isRecord(data)) return;
          if (data["type"] === "__webcompy_ready__") {
            if (!readyDone) {
              readyDone = true;
              settled = true;
              clearTimers();
              detachHandshakeListeners();
              resolve();
            }
            return;
          }
          if (data["type"] === "wc_error") {
            failOnce(formatWorkerError(options.name, data));
          }
        };

        const sendBoot = (): void => {
          const bootMessage: WorkerBootMessage = {
            type: "wc_worker_boot",
            role,
            name: options.name,
            ...(pyodideConfig !== undefined ? { pyodide: pyodideConfig } : {}),
            ...(sysPathPrepend !== undefined && sysPathPrepend.length > 0
              ? { sys_path_prepend: sysPathPrepend }
              : {}),
            ...(scriptUrl !== undefined ? { script_url: scriptUrl } : {}),
            ...(entrypoint !== undefined ? { entrypoint } : {}),
            ...(Object.keys(config).length > 0 ? { config } : {}),
          };
          worker.postMessage(bootMessage, [port2]);
          port2Transferred = true;
          if (typeof port1.start === "function") {
            port1.start();
          }
          readyTimer = setTimeout(() => {
            failOnce(
              new Error(
                `Worker '${options.name}' ready handshake timed out after ${readyTimeoutMs}ms`,
              ),
            );
          }, readyTimeoutMs);
        };

        worker.onmessage = (event: MessageEvent<unknown>) => {
          const data = event.data;
          if (!isRecord(data)) return;
          if (data["type"] === "wc_worker_alive") {
            if (aliveDone) return;
            aliveDone = true;
            if (aliveTimer !== null) {
              clearTimeout(aliveTimer);
              aliveTimer = null;
            }
            sendBoot();
            return;
          }
          if (data["type"] === "wc_error") {
            failOnce(formatWorkerError(options.name, data));
          }
        };

        aliveTimer = setTimeout(() => {
          failOnce(
            new Error(
              `Worker '${options.name}' alive watchdog timed out after ${aliveTimeoutMs}ms`,
            ),
          );
        }, aliveTimeoutMs);
      });
    } catch (err) {
      cleanup();
      throw err;
    }

    return {
      name: options.name,
      role,
      runtime,
      port: port1,
      worker,
      terminate: cleanup,
    };
  }
}
