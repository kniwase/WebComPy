import type { AssetResolver, PyodideConfig, PyodideInstance, PyodideModule } from "./types";

const SCHEME_RE = /^([a-zA-Z][a-zA-Z0-9+.-]*):/;

function ensureTrailingSlash(url: string): string {
  return url.endsWith("/") ? url : `${url}/`;
}

function dirname(filePath: string): string {
  const normalized = filePath.replace(/\\/g, "/");
  const idx = normalized.lastIndexOf("/");
  if (idx <= 0) return "/";
  return normalized.slice(0, idx);
}

function isZipSource(source: string): boolean {
  const clean = (source.split(/[?#]/, 1)[0] ?? source).toLowerCase();
  return clean.endsWith(".zip") || clean.endsWith(".whl");
}

function normalizeExtractDir(dest: string): string {
  if (dest === "*" || dest === "/*" || dest === "./*") {
    return ".";
  }
  if (dest.endsWith("/*")) {
    const trimmed = dest.slice(0, -2);
    return trimmed || ".";
  }
  return dest;
}

export async function loadAsset(
  source: string,
  resolvers?: Readonly<Record<string, AssetResolver>>,
): Promise<ArrayBuffer> {
  const match = SCHEME_RE.exec(source);
  const scheme = match?.[1]?.toLowerCase();
  if (scheme && resolvers && Object.prototype.hasOwnProperty.call(resolvers, scheme)) {
    const resolver = resolvers[scheme];
    if (resolver) {
      return resolver(source);
    }
  }
  const response = await fetch(source);
  if (!response.ok) {
    throw new Error(`Failed to fetch asset '${source}': HTTP ${response.status}`);
  }
  return response.arrayBuffer();
}

export async function defaultImportPyodideModule(indexUrl: string): Promise<PyodideModule> {
  const moduleUrl = `${ensureTrailingSlash(indexUrl)}pyodide.mjs`;
  const mod: unknown = await import(/* @vite-ignore */ moduleUrl);
  if (
    typeof mod !== "object" ||
    mod === null ||
    !("loadPyodide" in mod) ||
    typeof mod.loadPyodide !== "function"
  ) {
    throw new Error(`Pyodide module '${moduleUrl}' does not export loadPyodide()`);
  }
  return { loadPyodide: mod.loadPyodide as PyodideModule["loadPyodide"] };
}

export interface LoadPyodideRuntimeOptions {
  readonly config: PyodideConfig;
  readonly sysPathPrepend?: readonly string[];
  readonly resolvers?: Readonly<Record<string, AssetResolver>>;
  readonly importPyodideModule?: (indexUrl: string) => Promise<PyodideModule>;
  readonly onStage?: (stage: string) => void;
  readonly onSub?: (text: string) => void;
}

async function installPackages(
  pyodide: PyodideInstance,
  packages: readonly string[],
  onSub?: (text: string) => void,
): Promise<void> {
  if (packages.length === 0) return;
  try {
    await pyodide.loadPackage(packages);
    return;
  } catch {
    void 0;
  }

  const unresolved: string[] = [];
  for (const pkg of packages) {
    onSub?.(pkg);
    try {
      await pyodide.loadPackage(pkg);
    } catch {
      unresolved.push(pkg);
    }
  }

  if (unresolved.length > 0) {
    await pyodide.loadPackage("micropip");
    const micropip = pyodide.pyimport("micropip");
    if (
      typeof micropip !== "object" ||
      micropip === null ||
      !("install" in micropip) ||
      typeof micropip.install !== "function"
    ) {
      throw new Error("micropip module does not provide an install() function");
    }
    await (micropip.install as (pkgs: readonly string[]) => Promise<unknown>)(unresolved);
  }
}

export async function loadPyodideRuntime(
  options: LoadPyodideRuntimeOptions,
): Promise<PyodideInstance> {
  const { config, resolvers, onStage, onSub } = options;
  const importMod = options.importPyodideModule ?? defaultImportPyodideModule;
  const fileEntries = Object.entries(config.files ?? {});

  const loadOptions: { indexURL: string; lockFileURL?: string } = {
    indexURL: ensureTrailingSlash(config.index_url),
  };
  if (config.lockfile_url !== undefined) {
    loadOptions.lockFileURL = config.lockfile_url;
  }
  const [pyodide, fetchedFiles] = await Promise.all([
    importMod(config.index_url).then((mod) => {
      onStage?.("runtime_download");
      return mod.loadPyodide(loadOptions);
    }),
    Promise.all(
      fileEntries.map(async ([source, dest]) => ({
        source,
        dest,
        buffer: await loadAsset(source, resolvers),
      })),
    ),
  ]);

  for (const file of fetchedFiles) {
    if (isZipSource(file.source)) {
      pyodide.unpackArchive(file.buffer, "zip", {
        extractDir: normalizeExtractDir(file.dest),
      });
    } else {
      const parentDir = dirname(file.dest);
      if (parentDir) {
        pyodide.FS.mkdirTree(parentDir);
      }
      pyodide.FS.writeFile(file.dest, new Uint8Array(file.buffer));
    }
  }

  const packages = config.packages ?? [];
  if (packages.length > 0) {
    onStage?.("packages");
    await installPackages(pyodide, packages, onSub);
  }

  const prependPaths = options.sysPathPrepend ?? [];
  if (prependPaths.length > 0) {
    const serialized = JSON.stringify(prependPaths);
    await pyodide.runPythonAsync(
      `import sys\nfor _p in reversed(${serialized}):\n    if _p not in sys.path:\n        sys.path.insert(0, _p)\n`,
    );
  }

  onStage?.("runtime_ready");
  return pyodide;
}
