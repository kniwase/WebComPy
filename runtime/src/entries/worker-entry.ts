import { startWorkerEntry } from "../workers/worker-entry";
import type { WorkerScopeLike } from "../workers/worker-entry";

function isWorkerScope(value: unknown): value is WorkerScopeLike {
  return (
    typeof WorkerGlobalScope !== "undefined" &&
    value instanceof WorkerGlobalScope &&
    "postMessage" in value &&
    typeof value.postMessage === "function"
  );
}

if (typeof self !== "undefined" && isWorkerScope(self)) {
  startWorkerEntry({ scope: self });
}
