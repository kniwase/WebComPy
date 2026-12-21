import type { WorkerConfigLayer } from "./types";

function isPlainObject(value: unknown): value is Record<string, unknown> {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    return false;
  }
  const proto = Object.getPrototypeOf(value);
  return proto === Object.prototype || proto === null;
}

function cloneValue(value: unknown): unknown {
  if (Array.isArray(value)) {
    return value.map((item) => cloneValue(item));
  }
  if (isPlainObject(value)) {
    const out: Record<string, unknown> = {};
    for (const [key, entry] of Object.entries(value)) {
      out[key] = cloneValue(entry);
    }
    return out;
  }
  return value;
}

function mergeTwo(base: WorkerConfigLayer, override: WorkerConfigLayer): WorkerConfigLayer {
  const result: WorkerConfigLayer = {};
  for (const [key, value] of Object.entries(base)) {
    result[key] = cloneValue(value);
  }
  for (const [key, value] of Object.entries(override)) {
    if (value === undefined) {
      continue;
    }
    const existing = result[key];
    if (isPlainObject(existing) && isPlainObject(value)) {
      result[key] = mergeTwo(existing, value);
    } else {
      result[key] = cloneValue(value);
    }
  }
  return result;
}

export function mergeWorkerConfig(
  ...layers: ReadonlyArray<WorkerConfigLayer | undefined>
): WorkerConfigLayer {
  let merged: WorkerConfigLayer = {};
  for (const layer of layers) {
    if (layer !== undefined) {
      merged = mergeTwo(merged, layer);
    }
  }
  return merged;
}
