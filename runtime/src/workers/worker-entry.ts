import { loadAsset, loadPyodideRuntime } from "../core/pyodide-loader";
import type {
  AssetResolver,
  PyodideConfig,
  PyodideInstance,
  PyodideModule,
  WebComPyWorkerHost,
  WorkerAliveMessage,
  WorkerBootMessage,
  WorkerErrorMessage,
} from "../core/types";

declare global {
  var __webcompy_worker_host__: WebComPyWorkerHost | undefined;
}

export interface WorkerScopeLike {
  postMessage(message: unknown, transfer?: Transferable[]): void;
  onmessage: ((event: MessageEvent<unknown>) => void) | null;
}

export interface WorkerRuntimeOptions {
  readonly scope: WorkerScopeLike;
  readonly importPyodideModule?: (indexUrl: string) => Promise<PyodideModule>;
  readonly resolvers?: Readonly<Record<string, AssetResolver>>;
}

function isBootMessage(
  value: unknown,
): value is WorkerBootMessage & { readonly pyodide: PyodideConfig } {
  if (typeof value !== "object" || value === null) return false;
  const candidate = value as Partial<WorkerBootMessage>;
  return (
    candidate.type === "wc_worker_boot" &&
    typeof candidate.role === "string" &&
    typeof candidate.name === "string" &&
    typeof candidate.pyodide === "object" &&
    candidate.pyodide !== null
  );
}

function toErrorMessage(phase: string, err: unknown): WorkerErrorMessage {
  if (err instanceof Error) {
    return {
      type: "wc_error",
      phase,
      error: err.message || String(err),
      ...(err.stack !== undefined ? { traceback: err.stack } : {}),
    };
  }
  return {
    type: "wc_error",
    phase,
    error: String(err),
  };
}

function postWorkerError(
  scope: WorkerScopeLike,
  controlPort: MessagePort | null,
  phase: string,
  err: unknown,
): void {
  const payload = toErrorMessage(phase, err);
  if (controlPort) {
    try {
      controlPort.postMessage(payload);
      return;
    } catch {
      void 0;
    }
  }
  scope.postMessage(payload);
}

function hasWorkerDepsDir(pyodide: PyodideInstance): boolean {
  if (typeof pyodide.FS.analyzePath === "function") {
    try {
      return pyodide.FS.analyzePath("./_wc_worker_deps").exists;
    } catch {
      return false;
    }
  }
  return false;
}

export function startWorkerEntry(options: WorkerRuntimeOptions): void {
  const { scope } = options;
  let booted = false;
  let controlPort: MessagePort | null = null;

  scope.onmessage = (event: MessageEvent<unknown>) => {
    if (booted || !isBootMessage(event.data)) {
      return;
    }
    const port = event.ports?.[0];
    if (!port) {
      postWorkerError(scope, null, "boot", new Error("Missing transferred controlPort"));
      return;
    }
    booted = true;
    controlPort = port;
    const bootData = event.data;

    globalThis.__webcompy_worker_host__ = {
      controlPort: port,
      role: bootData.role,
      name: bootData.name,
    };

    void (async () => {
      let phase = "pyodide_load";
      try {
        const pyodide = await loadPyodideRuntime({
          config: bootData.pyodide,
          ...(bootData.sys_path_prepend !== undefined
            ? { sysPathPrepend: bootData.sys_path_prepend }
            : {}),
          ...(options.importPyodideModule !== undefined
            ? { importPyodideModule: options.importPyodideModule }
            : {}),
          ...(options.resolvers !== undefined ? { resolvers: options.resolvers } : {}),
        });

        if (hasWorkerDepsDir(pyodide)) {
          phase = "worker_deps";
          await pyodide.runPythonAsync(
            "import os, sys\n_wc_deps = os.path.abspath('./_wc_worker_deps')\nif os.path.isdir(_wc_deps) and _wc_deps not in sys.path:\n    sys.path.insert(0, _wc_deps)\n",
          );
        }

        if (bootData.script_url) {
          phase = "worker_script_fetch";
          const scriptBuf = await loadAsset(bootData.script_url, options.resolvers);
          const scriptCode = new TextDecoder("utf-8").decode(scriptBuf);
          phase = "worker_script_exec";
          await pyodide.runPythonAsync(scriptCode);
        } else if (bootData.entrypoint) {
          phase = "worker_entrypoint";
          const epLiteral = JSON.stringify(bootData.entrypoint);
          await pyodide.runPythonAsync(
            `import importlib\n_wc_ep = ${epLiteral}\nif ":" in _wc_ep:\n    _wc_mod_name, _wc_attr = _wc_ep.split(":", 1)\n    _wc_mod = importlib.import_module(_wc_mod_name)\n    _wc_target = _wc_mod\n    for _wc_part in _wc_attr.split("."):\n        _wc_target = getattr(_wc_target, _wc_part)\n    from webcompy.worker._definition import WebWorker\n    if isinstance(_wc_target, WebWorker):\n        from webcompy.worker._runtime import run_worker\n        run_worker(_wc_target)\n    elif callable(_wc_target):\n        _wc_target()\nelse:\n    importlib.import_module(_wc_ep)\n`,
          );
        } else if (bootData.role === "executor") {
          phase = "worker_executor";
          await pyodide.runPythonAsync(
            "from webcompy.worker._executor_worker import executor_worker\nfrom webcompy.worker._runtime import run_worker\nrun_worker(executor_worker)\n",
          );
        }
      } catch (err) {
        postWorkerError(scope, controlPort, phase, err);
      }
    })();
  };

  const alive: WorkerAliveMessage = { type: "wc_worker_alive" };
  scope.postMessage(alive);
}
