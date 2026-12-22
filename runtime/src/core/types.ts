export type PrePaintStorage = "cookie" | "local_storage" | "session_storage";

export interface PrePaintEntry {
  readonly i: number;
  readonly k: string;
  readonly s: PrePaintStorage;
  readonly ci: boolean;
  readonly v: ReadonlyArray<readonly [string, string]>;
}

export type PrePaintManifest = readonly PrePaintEntry[];

export type WorkerConfigLayer = Record<string, unknown>;

export interface PyodideConfig {
  readonly index_url: string;
  readonly lockfile_url?: string;
  readonly packages?: readonly string[];
  readonly files?: Readonly<Record<string, string>>;
  readonly js_modules?: Readonly<Record<string, string>>;
}

export interface WorkerManifestEntry {
  readonly role: "compute" | "executor" | (string & {});
  readonly runtime?: "pyodide" | "js";
  readonly entry_url?: string;
  readonly script_url?: string;
  readonly entrypoint?: string;
  readonly config?: WorkerConfigLayer;
}

export interface WorkersManifest {
  readonly default_entry_url?: string;
  readonly inline_entry_code?: string;
  readonly entries?: Readonly<Record<string, WorkerManifestEntry>>;
}

export interface LoadingManifest {
  readonly selector?: string;
  readonly mode?: string;
  readonly interaction?: string;
  readonly stages?: boolean;
  readonly dormant?: boolean;
  readonly reveal_delay_ms?: number;
  readonly timeout_seconds?: number;
  readonly fade_out_ms?: number;
  readonly messages?: Readonly<Record<string, string>>;
  readonly stage_ceilings?: Readonly<Record<string, number>>;
}

export interface AppManifest {
  readonly selector: string;
  readonly module: string;
  readonly attr: string;
  readonly profile?: boolean | string;
  readonly sys_path_prepend?: readonly string[];
}

export interface PwaManifest {
  readonly sw_url: string;
  readonly scope: string;
}

export interface WcManifestV2 {
  readonly v: 2;
  readonly app: AppManifest;
  readonly resource_version?: string;
  readonly pwa?: PwaManifest;
  readonly dev_reload_url?: string;
  readonly pyodide: PyodideConfig;
  readonly workers?: WorkersManifest;
  readonly loading?: LoadingManifest;
}

export interface WorkerAliveMessage {
  readonly type: "wc_worker_alive";
}

export interface WorkerBootMessage {
  readonly type: "wc_worker_boot";
  readonly role: string;
  readonly name: string;
  readonly pyodide?: PyodideConfig;
  readonly sys_path_prepend?: readonly string[];
  readonly script_url?: string;
  readonly entrypoint?: string;
  readonly config?: WorkerConfigLayer;
}

export interface WorkerErrorMessage {
  readonly type: "wc_error";
  readonly phase: string;
  readonly error: string;
  readonly traceback?: string;
}

export interface WorkerReadyMessage {
  readonly type: "__webcompy_ready__";
}

export interface PyodideFS {
  mkdirTree(path: string): void;
  writeFile(path: string, data: Uint8Array): void;
  analyzePath?(path: string): { exists: boolean };
}

export interface PyodideInstance {
  FS: PyodideFS;
  unpackArchive(
    buffer: ArrayBuffer | Uint8Array,
    format: string,
    options?: { extractDir?: string },
  ): void;
  loadPackage(names: string | readonly string[]): Promise<unknown>;
  runPythonAsync(code: string): Promise<unknown>;
  pyimport(name: string): unknown;
}

export type LoadPyodideFn = (options: {
  indexURL: string;
  lockFileURL?: string;
}) => Promise<PyodideInstance>;

export interface PyodideModule {
  loadPyodide: LoadPyodideFn;
}

export type AssetResolver = (source: string) => Promise<ArrayBuffer>;

export interface WebComPyWorkerHost {
  readonly controlPort: MessagePort;
  readonly role: string;
  readonly name: string;
}

export interface CustomElementBinding {
  notify?(code: 1 | 2 | 3, name?: string, oldValue?: string | null, newValue?: string | null): void;
}

export type CustomElementLifecycleCallback = (
  code: 1 | 2 | 3,
  name?: string,
  oldValue?: string | null,
  newValue?: string | null,
) => void;

export interface WebComPyHost {
  readonly workerHost: WorkerHostLike;
  readonly loading: LoadingControllerLike | null;
  readonly resourceVersion: string | undefined;
  readonly defineCustomElement: (
    name: string,
    observedAttrs: readonly string[],
    definitionKey: string,
    callback?: CustomElementLifecycleCallback,
  ) => CustomElementConstructor;
}

export interface LoadingControllerLike {
  setStage(stage: string): void;
  setSub(text: string): void;
  setBar(value: number): void;
  showError(message: string): void;
  dispose(): void;
}

export type WorkerResetField = "packages" | "files" | "js_modules";

export interface WorkerSpawnOptions {
  readonly name: string;
  readonly role?: string;
  readonly runtime?: "pyodide" | "js";
  readonly entry_url?: string;
  readonly script_url?: string;
  readonly entrypoint?: string;
  readonly config?: WorkerConfigLayer;
  readonly reset_fields?: readonly WorkerResetField[];
  readonly pyodide?: PyodideConfig;
  readonly sys_path_prepend?: readonly string[];
  readonly aliveTimeoutMs?: number;
  readonly readyTimeoutMs?: number;
}

export interface WorkerHandle {
  readonly name: string;
  readonly role: string;
  readonly runtime: "pyodide" | "js";
  readonly port: MessagePort;
  readonly worker: Worker;
  terminate(): void;
}

export interface WorkerHostLike {
  spawn(options: WorkerSpawnOptions): Promise<WorkerHandle>;
}
