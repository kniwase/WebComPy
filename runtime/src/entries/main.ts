import { defineCustomElement } from "../core/custom-element";
import { LoadingController } from "../core/loading";
import { loadPyodideRuntime } from "../core/pyodide-loader";
import type {
  AssetResolver,
  PyodideInstance,
  PyodideModule,
  WcManifestV2,
  WebComPyHost,
} from "../core/types";
import { WorkerHost } from "../core/worker-host";

declare global {
  var __webcompy_host__: WebComPyHost | undefined;
}

export interface BootstrapMainOptions {
  readonly doc?: Document;
  readonly win?: Window;
  readonly importPyodideModule?: (indexUrl: string) => Promise<PyodideModule>;
  readonly resolvers?: Readonly<Record<string, AssetResolver>>;
  readonly workerFactory?: (url: string, options: WorkerOptions) => Worker;
  readonly channelFactory?: () => MessageChannel;
  readonly registerServiceWorker?: (swUrl: string, scope: string) => void;
  readonly setupDevReload?: (url: string) => void;
}

function isWcManifestV2(value: unknown): value is WcManifestV2 {
  if (typeof value !== "object" || value === null) return false;
  if (!("v" in value) || value.v !== 2) return false;
  if (!("app" in value) || typeof value.app !== "object" || value.app === null) return false;
  if (
    !("selector" in value.app) ||
    typeof value.app.selector !== "string" ||
    !("module" in value.app) ||
    typeof value.app.module !== "string" ||
    !("attr" in value.app) ||
    typeof value.app.attr !== "string"
  ) {
    return false;
  }
  if (!("pyodide" in value) || typeof value.pyodide !== "object" || value.pyodide === null) {
    return false;
  }
  return "index_url" in value.pyodide && typeof value.pyodide.index_url === "string";
}

export function parseWcManifest(doc: Document = document): WcManifestV2 {
  const el = doc.getElementById("wc-manifest");
  if (!el || !el.textContent) {
    throw new Error("Missing <script id='wc-manifest'> manifest element");
  }
  const parsed: unknown = JSON.parse(el.textContent);
  if (!isWcManifestV2(parsed)) {
    throw new Error("Invalid WebComPy runtime manifest (expected v=2 with app and pyodide)");
  }
  return parsed;
}

function defaultRegisterServiceWorker(
  swUrl: string,
  scope: string,
  win: Window,
  doc: Document,
): void {
  const nav = win.navigator;
  if (!("serviceWorker" in nav) || !nav.serviceWorker) return;
  const doRegister = () => {
    void nav.serviceWorker.register(swUrl, { scope });
  };
  if (doc.readyState === "complete") {
    doRegister();
  } else {
    win.addEventListener("load", doRegister);
  }
}

function defaultSetupDevReload(url: string, win: Window): void {
  if (typeof EventSource === "undefined") return;
  const stream = new EventSource(url);
  stream.addEventListener("error", () => {
    win.location.reload();
  });
}

function formatErrorMessage(err: unknown): string {
  if (err instanceof Error && err.message) {
    return err.message;
  }
  return String(err);
}

export async function bootstrapMain(
  options: BootstrapMainOptions = {},
): Promise<PyodideInstance | null> {
  const doc = options.doc ?? document;
  const win = options.win ?? window;
  let loading: LoadingController | null = null;

  try {
    const manifest = parseWcManifest(doc);
    if (manifest.loading) {
      loading = new LoadingController({
        doc,
        win,
        manifest: manifest.loading,
        appSelector: manifest.app.selector,
      });
    }

    if (manifest.pwa) {
      const register =
        options.registerServiceWorker ??
        ((swUrl: string, scope: string) => defaultRegisterServiceWorker(swUrl, scope, win, doc));
      register(manifest.pwa.sw_url, manifest.pwa.scope);
    }

    if (manifest.dev_reload_url) {
      const setupReload =
        options.setupDevReload ?? ((url: string) => defaultSetupDevReload(url, win));
      setupReload(manifest.dev_reload_url);
    }

    const pyodide = await loadPyodideRuntime({
      config: manifest.pyodide,
      ...(manifest.app.sys_path_prepend !== undefined
        ? { sysPathPrepend: manifest.app.sys_path_prepend }
        : {}),
      ...(options.resolvers !== undefined ? { resolvers: options.resolvers } : {}),
      ...(options.importPyodideModule !== undefined
        ? { importPyodideModule: options.importPyodideModule }
        : {}),
      ...(loading
        ? {
            onStage: (stage: string) => loading?.setStage(stage),
            onSub: (text: string) => loading?.setSub(text),
          }
        : {}),
    });

    const workerHost = new WorkerHost({
      ...(manifest.workers !== undefined ? { workersManifest: manifest.workers } : {}),
      defaultPyodide: manifest.pyodide,
      ...(manifest.app.sys_path_prepend !== undefined
        ? { defaultSysPathPrepend: manifest.app.sys_path_prepend }
        : {}),
      ...(options.workerFactory !== undefined ? { workerFactory: options.workerFactory } : {}),
      ...(options.channelFactory !== undefined ? { channelFactory: options.channelFactory } : {}),
    });

    globalThis.__webcompy_host__ = {
      workerHost,
      loading,
      resourceVersion: manifest.resource_version,
      defineCustomElement: (name, observedAttrs, definitionKey, callback) =>
        defineCustomElement(name, observedAttrs, definitionKey, callback, win.customElements),
    };

    loading?.setStage("app_start");
    const moduleLiteral = JSON.stringify(manifest.app.module);
    const attrLiteral = JSON.stringify(manifest.app.attr);
    const selectorLiteral = JSON.stringify(manifest.app.selector);
    const startupLines: string[] = ["import importlib"];
    if (manifest.app.profile) {
      startupLines.push("import time", "_wc_runtime_ready = time.perf_counter()");
    }
    startupLines.push(
      `_wc_mod = importlib.import_module(${moduleLiteral})`,
      `_wc_app = getattr(_wc_mod, ${attrLiteral})`,
    );
    if (manifest.app.profile) {
      startupLines.push(
        'if hasattr(_wc_app, "_profile_data"):',
        '    _wc_app._profile_data["runtime_ready"] = _wc_runtime_ready',
      );
    }
    startupLines.push(
      'if hasattr(_wc_app, "run"):',
      `    _wc_app.run(selector=${selectorLiteral})`,
      "elif callable(_wc_app):",
      "    _wc_app()",
    );
    await pyodide.runPythonAsync(`${startupLines.join("\n")}\n`);

    return pyodide;
  } catch (err) {
    const message = formatErrorMessage(err);
    console.error("WebComPy bootstrap failed:", err);
    loading?.showError(message);
    return null;
  }
}

if (
  typeof document !== "undefined" &&
  typeof window !== "undefined" &&
  document.getElementById("wc-manifest") !== null
) {
  void bootstrapMain();
}
