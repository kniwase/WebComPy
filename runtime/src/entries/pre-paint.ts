import type { PrePaintEntry, PrePaintManifest } from "../core/types";

function readCookieMap(cookieString: string): Map<string, string> {
  const map = new Map<string, string>();
  const parts = cookieString ? cookieString.split(";") : [];
  for (let i = 0; i < parts.length; i += 1) {
    const raw = parts[i];
    if (raw === undefined) continue;
    const trimmed = raw.trim();
    if (!trimmed) continue;
    const eq = trimmed.indexOf("=");
    if (eq < 0) continue;
    let name = trimmed.slice(0, eq);
    let value = trimmed.slice(eq + 1);
    try {
      name = decodeURIComponent(name);
    } catch {
      void 0;
    }
    try {
      value = decodeURIComponent(value);
    } catch {
      void 0;
    }
    if (!map.has(name)) {
      map.set(name, value);
    }
  }
  return map;
}

function matchVariant(entry: PrePaintEntry, raw: string | null): string | null {
  if (typeof raw !== "string") return null;
  const lower = entry.ci ? raw.toLowerCase() : "";
  const variants = entry.v;
  for (let i = 0; i < variants.length; i += 1) {
    const pair = variants[i];
    if (pair === undefined) continue;
    const key = pair[0];
    if (key === raw || (entry.ci && key.toLowerCase() === lower)) {
      return pair[1];
    }
  }
  return null;
}

export function applyPrePaintManifest(doc: Document = document, win: Window = window): void {
  try {
    const manifestEl = doc.getElementById("wc-pre-paint");
    if (!manifestEl || !manifestEl.textContent) return;
    const parsed: unknown = JSON.parse(manifestEl.textContent);
    if (!Array.isArray(parsed)) return;
    const entries = parsed as PrePaintManifest;
    let cookieMap: Map<string, string> | null = null;

    for (let i = 0; i < entries.length; i += 1) {
      const entry = entries[i];
      if (!entry) continue;
      let raw: string | null = null;
      try {
        if (entry.s === "cookie") {
          if (cookieMap === null) {
            cookieMap = readCookieMap(doc.cookie);
          }
          raw = cookieMap.get(entry.k) ?? null;
        } else {
          const storage = entry.s === "local_storage" ? win.localStorage : win.sessionStorage;
          const stored = storage ? storage.getItem(entry.k) : null;
          if (stored !== null) {
            if (matchVariant(entry, stored) !== null) {
              raw = stored;
            } else {
              try {
                const unwrapped: unknown = JSON.parse(stored);
                if (typeof unwrapped === "string") {
                  raw = unwrapped;
                }
              } catch {
                raw = stored;
              }
            }
          }
        }
      } catch {
        void 0;
      }
      const css = matchVariant(entry, raw);
      if (css !== null) {
        const styleEl = doc.querySelector(`style[data-webcompy-dynamic="${entry.i}"]`);
        if (styleEl && styleEl.textContent !== css) {
          styleEl.textContent = css;
        }
      }
    }
  } catch {
    void 0;
  }
}

if (typeof document !== "undefined" && typeof window !== "undefined") {
  applyPrePaintManifest(document, window);
}
