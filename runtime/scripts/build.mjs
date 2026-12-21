import { createHash } from "node:crypto";
import { mkdir, readdir, rm, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { build } from "vite";

const scriptDir = path.dirname(fileURLToPath(import.meta.url));
const runtimeRoot = path.resolve(scriptDir, "..");
const outDir = path.resolve(
  runtimeRoot,
  "../packages/webcompy-server/src/webcompy_server/_runtime",
);

const ENTRIES = [
  {
    name: "pre-paint",
    file: "pre-paint.js",
    input: path.resolve(runtimeRoot, "src/entries/pre-paint.ts"),
    format: "iife",
    iifeName: "WebComPyPrePaint",
  },
  {
    name: "main",
    file: "main.js",
    input: path.resolve(runtimeRoot, "src/entries/main.ts"),
    format: "es",
  },
  {
    name: "worker-entry",
    file: "worker-entry.js",
    input: path.resolve(runtimeRoot, "src/entries/worker-entry.ts"),
    format: "es",
  },
];

function shortSha256(content) {
  return createHash("sha256").update(content).digest("hex").slice(0, 8);
}

async function buildEntry(entry) {
  const result = await build({
    root: runtimeRoot,
    configFile: false,
    logLevel: "warn",
    build: {
      write: false,
      emptyOutDir: false,
      minify: "esbuild",
      sourcemap: false,
      target: "es2022",
      lib: {
        entry: entry.input,
        formats: [entry.format],
        name: entry.format === "iife" ? entry.iifeName : undefined,
        fileName: () => entry.file,
      },
      rollupOptions: {
        output: {
          inlineDynamicImports: true,
          entryFileNames: entry.file,
        },
      },
    },
  });

  const outputs = Array.isArray(result) ? result : [result];
  if (outputs.length !== 1 || !("output" in outputs[0])) {
    throw new Error(`Expected single Rollup output for ${entry.file}`);
  }
  const items = outputs[0].output;
  if (items.length !== 1) {
    const names = items.map((item) => item.fileName).join(", ");
    throw new Error(
      `Expected exactly 1 bundle item for ${entry.file}, got ${items.length}: ${names}`,
    );
  }
  const item = items[0];
  if (item.type !== "chunk") {
    throw new Error(
      `Expected chunk output for ${entry.file}, got non-chunk asset ${item.fileName}`,
    );
  }
  return item.code;
}

async function main() {
  await mkdir(outDir, { recursive: true });
  const manifestEntries = [];
  const expectedFiles = new Set(["manifest.json"]);

  for (const entry of ENTRIES) {
    const code = await buildEntry(entry);
    const outPath = path.join(outDir, entry.file);
    await writeFile(outPath, code, "utf8");
    const hash = shortSha256(code);
    manifestEntries.push([entry.file, `${entry.name}.${hash}.js`]);
    expectedFiles.add(entry.file);
  }

  manifestEntries.sort(([a], [b]) => a.localeCompare(b));
  const manifest = Object.fromEntries(manifestEntries);
  const manifestPath = path.join(outDir, "manifest.json");
  await writeFile(manifestPath, `${JSON.stringify(manifest, null, 2)}\n`, "utf8");

  const existing = await readdir(outDir);
  for (const name of existing) {
    if (!expectedFiles.has(name)) {
      await rm(path.join(outDir, name), { recursive: true, force: true });
    }
  }
}

await main();
