import { applyPrePaintManifest } from "../core/pre-paint";

if (typeof document !== "undefined" && typeof window !== "undefined") {
  applyPrePaintManifest(document, window);
}
