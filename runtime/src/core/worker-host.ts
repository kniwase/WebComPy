import { mergeWorkerConfig } from "./config-merge";
import type {
  PyodideConfig,
  WorkerBootMessage,
  WorkerErrorMessage,
  WorkerHandle,
  WorkerHostLike,
  WorkerSpawnOptions,
  WorkersManifest,
} from "./types";

const DEFAULT_ALIVE_TIMEOUT_MS = 30_000;
const DEFAULT_READY_TIMEOUT_MS = 120_000;

export interface WorkerHostOptions {
  readonly workersManifest?: WorkersManifest;
  readonly defaultPyodide?: PyodideConfig;
  readonly workerFactory?: (url: string, options: WorkerOptions) => Worker;
  readonly channelFactory?: () => MessageChannel;
  readonly defaultAliveTimeoutMs?: number;
  readonly defaultReadyTimeoutMs?: number;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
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
  private readonly workerFactory: (url: string, options: WorkerOptions) => Worker;
  private readonly channelFactory: () => MessageChannel;
  private readonly defaultAliveTimeoutMs: number;
  private readonly defaultReadyTimeoutMs: number;

  constructor(options: WorkerHostOptions = {}) {
    this.workersManifest = options.workersManifest;
    this.defaultPyodide = options.defaultPyodide;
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
    if (!entryUrl) {
      throw new Error(`No entry_url configured for worker '${options.name}'`);
    }

    const config = mergeWorkerConfig(manifestEntry?.config, options.config);
    const scriptUrl = options.script_url ?? manifestEntry?.script_url;
    const entrypoint = options.entrypoint ?? manifestEntry?.entrypoint;
    const pyodideConfig =
      runtime === "pyodide" ? (options.pyodide ?? this.defaultPyodide) : undefined;

    if (runtime === "pyodide" && pyodideConfig === undefined) {
      throw new Error(`No Pyodide configuration available for worker '${options.name}'`);
    }

    const aliveTimeoutMs = options.aliveTimeoutMs ?? this.defaultAliveTimeoutMs;
    const readyTimeoutMs = options.readyTimeoutMs ?? this.defaultReadyTimeoutMs;

    const worker = this.workerFactory(entryUrl, { type: "module" });
    const channel = this.channelFactory();
    const port1 = channel.port1;
    const port2 = channel.port2;
    let port2Transferred = false;
    let settled = false;

    const cleanup = (): void => {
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
