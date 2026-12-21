function I(t, e, r, o, i = customElements) {
  const n = i.get(t);
  if (n !== void 0) {
    if (n.webcompyDefinitionKey === r)
      return n;
    throw new Error(`Custom element '${t}' is already defined with conflicting definition key`);
  }
  const p = [...e];
  class h extends HTMLElement {
    static observedAttributes = p;
    static webcompyDefinitionKey = r;
    dispatch(c, a, d, s) {
      const l = this.__webcompyBinding;
      if (l && typeof l.notify == "function") {
        c === 3 ? l.notify(c, a, d, s) : l.notify(c);
        return;
      }
      typeof o == "function" && (c === 3 ? o(c, a, d, s) : o(c));
    }
    connectedCallback() {
      this.dispatch(1);
    }
    disconnectedCallback() {
      this.dispatch(2);
    }
    attributeChangedCallback(c, a, d) {
      this.dispatch(3, c, a, d);
    }
  }
  return i.define(t, h), h;
}
const R = {
  runtime_prepare: "Preparing Python runtime…",
  runtime_download: "Downloading Python runtime…",
  packages: "Installing packages…",
  runtime_ready: "Runtime ready…",
  app_start: "Starting app…"
}, j = {
  runtime_prepare: 35,
  runtime_download: 60,
  packages: 85,
  runtime_ready: 93,
  app_start: 97
}, L = 97;
class U {
  doc;
  win;
  root;
  statusEl;
  substatusEl;
  barEl;
  timeoutEl;
  reloadEl;
  stagesEnabled;
  timeoutSeconds;
  appSelector;
  interaction;
  messages;
  ceilings;
  stageKeys;
  reducedMotion;
  startTime;
  ceiling;
  progress = 0;
  showSub = !1;
  watchdog = null;
  rafId = null;
  observer = null;
  disposed = !1;
  onReloadClick;
  onDomContentLoaded;
  constructor(e = {}) {
    this.doc = e.doc ?? document, this.win = e.win ?? window;
    const r = e.manifest, o = r?.selector ?? "#webcompy-loading", i = o.startsWith("#") ? this.doc.getElementById(o.slice(1)) : this.doc.querySelector(o);
    if (this.root = i instanceof HTMLElement ? i : null, this.stagesEnabled = r?.stages ?? !0, this.timeoutSeconds = r?.timeout_seconds ?? 0, this.appSelector = e.appSelector ?? "", this.interaction = r?.interaction ?? this.root?.getAttribute("data-wc-interaction") ?? "", this.messages = {
      ...R,
      ...r?.messages ?? {}
    }, this.ceilings = {
      ...j,
      ...r?.stage_ceilings ?? {}
    }, this.stageKeys = Object.keys(this.ceilings), this.ceiling = this.stagesEnabled ? this.ceilings.runtime_prepare ?? L : L, this.startTime = Date.now(), this.reducedMotion = typeof this.win.matchMedia == "function" && this.win.matchMedia("(prefers-reduced-motion: reduce)").matches, this.statusEl = this.queryChild("[data-wc-status]"), this.substatusEl = this.queryChild("[data-wc-substatus]"), this.barEl = this.queryChild("[data-wc-bar]"), this.timeoutEl = this.queryChild("[data-wc-timeout]"), this.reloadEl = this.queryChild("[data-wc-reload]"), this.onReloadClick = () => {
      this.win.location.reload();
    }, this.onDomContentLoaded = () => {
      this.applyMountState();
    }, !!this.root) {
      if (this.root.hasAttribute("data-wc-fade")) {
        const n = this.root.getAttribute("data-wc-fade");
        n !== null && this.root.style.setProperty("--wc-fade", `${n}ms`);
      } else r?.fade_out_ms !== void 0 && this.root.style.setProperty("--wc-fade", `${r.fade_out_ms}ms`);
      this.timeoutEl && (this.timeoutEl.hidden = !0), this.reloadEl && this.reloadEl.addEventListener("click", this.onReloadClick), this.doc.readyState === "loading" ? this.doc.addEventListener("DOMContentLoaded", this.onDomContentLoaded) : this.applyMountState(), typeof MutationObserver < "u" && (this.observer = new MutationObserver(() => {
        this.root?.hasAttribute("data-wc-complete") && this.dispose();
      }), this.observer.observe(this.root, {
        attributes: !0,
        attributeFilter: ["data-wc-complete"]
      })), this.resetWatchdog(), this.stagesEnabled && this.setStage("runtime_prepare"), this.trickle();
    }
  }
  queryChild(e) {
    if (!this.root) return null;
    const r = this.root.querySelector(e);
    return r instanceof HTMLElement ? r : null;
  }
  applyMountState() {
    if (!this.appSelector) return;
    const e = this.doc.querySelector(this.appSelector);
    e && (e.setAttribute("aria-busy", "true"), this.interaction === "inert" && e.setAttribute("inert", ""));
  }
  stopTimersAndObserver() {
    this.watchdog !== null && (clearTimeout(this.watchdog), this.watchdog = null), this.rafId !== null && typeof this.win.cancelAnimationFrame == "function" && (this.win.cancelAnimationFrame(this.rafId), this.rafId = null), this.observer !== null && (this.observer.disconnect(), this.observer = null);
  }
  trickle() {
    if (this.disposed || !this.root || this.root.hasAttribute("data-wc-complete") || !this.root.isConnected || this.reducedMotion || typeof this.win.requestAnimationFrame != "function") {
      this.rafId = null;
      return;
    }
    const e = (Date.now() - this.startTime) / 1e3, r = this.ceiling * (2 / Math.PI) * Math.atan(e / 6);
    this.setBar(r), this.rafId = this.win.requestAnimationFrame(() => this.trickle());
  }
  resetWatchdog() {
    this.disposed || !this.root || !this.timeoutSeconds || this.timeoutSeconds <= 0 || (this.watchdog !== null && (clearTimeout(this.watchdog), this.watchdog = null), this.watchdog = setTimeout(() => {
      this.watchdog = null, !this.disposed && this.timeoutEl && this.timeoutEl.hidden && this.root && !this.root.hasAttribute("data-wc-complete") && (this.timeoutEl.hidden = !1);
    }, this.timeoutSeconds * 1e3));
  }
  setStage(e) {
    if (this.disposed || !this.root || (this.resetWatchdog(), !this.stagesEnabled)) return;
    const r = this.stageKeys.indexOf(e);
    if (r > 0) {
      const i = this.stageKeys[r - 1];
      if (i !== void 0) {
        const n = this.ceilings[i];
        n !== void 0 && this.setBar(n);
      }
    }
    const o = this.ceilings[e];
    o !== void 0 && (this.ceiling = o), this.showSub = e === "packages", this.statusEl && (this.statusEl.textContent = this.messages[e] ?? e);
  }
  setSub(e) {
    this.disposed || !this.root || !this.stagesEnabled || !this.substatusEl || !this.showSub || (this.substatusEl.textContent = e, this.resetWatchdog());
  }
  setBar(e) {
    this.disposed || !this.barEl || e <= this.progress || (this.progress = e, this.barEl.style.setProperty("--wc-progress", String(e / 100)));
  }
  showError(e) {
    this.disposed || (this.stopTimersAndObserver(), this.substatusEl && (this.substatusEl.textContent = e, this.substatusEl.removeAttribute("aria-hidden")), this.timeoutEl && this.reloadEl && this.timeoutEl.contains(this.reloadEl) && (this.timeoutEl.hidden = !1));
  }
  dispose() {
    this.disposed || (this.disposed = !0, this.stopTimersAndObserver(), this.reloadEl && this.reloadEl.removeEventListener("click", this.onReloadClick), this.doc.removeEventListener("DOMContentLoaded", this.onDomContentLoaded));
  }
}
const q = /^([a-zA-Z][a-zA-Z0-9+.-]*):/;
function W(t) {
  return t.endsWith("/") ? t : `${t}/`;
}
function B(t) {
  const e = t.replace(/\\/g, "/"), r = e.lastIndexOf("/");
  return r <= 0 ? "/" : e.slice(0, r);
}
function N(t) {
  return (t.split(/[?#]/, 1)[0] ?? t).toLowerCase().endsWith(".zip");
}
async function z(t, e) {
  const o = q.exec(t)?.[1]?.toLowerCase();
  if (o && e && Object.prototype.hasOwnProperty.call(e, o)) {
    const n = e[o];
    if (n)
      return n(t);
  }
  const i = await fetch(t);
  if (!i.ok)
    throw new Error(`Failed to fetch asset '${t}': HTTP ${i.status}`);
  return i.arrayBuffer();
}
async function H(t) {
  const e = `${W(t)}pyodide.mjs`, r = await import(
    /* @vite-ignore */
    e
  );
  if (typeof r != "object" || r === null || !("loadPyodide" in r) || typeof r.loadPyodide != "function")
    throw new Error(`Pyodide module '${e}' does not export loadPyodide()`);
  return { loadPyodide: r.loadPyodide };
}
async function K(t, e, r) {
  if (e.length === 0) return;
  try {
    await t.loadPackage(e);
    return;
  } catch {
  }
  const o = [];
  for (const i of e) {
    r?.(i);
    try {
      await t.loadPackage(i);
    } catch {
      o.push(i);
    }
  }
  if (o.length > 0) {
    await t.loadPackage("micropip");
    const i = t.pyimport("micropip");
    if (typeof i != "object" || i === null || !("install" in i) || typeof i.install != "function")
      throw new Error("micropip module does not provide an install() function");
    await i.install(o);
  }
}
async function G(t) {
  const { config: e, resolvers: r, onStage: o, onSub: i } = t, n = t.importPyodideModule ?? H, p = Object.entries(e.files ?? {});
  o?.("runtime_download");
  const h = {
    indexURL: W(e.index_url)
  };
  e.lockfile_url !== void 0 && (h.lockFileURL = e.lockfile_url);
  const [u, c] = await Promise.all([
    n(e.index_url).then((s) => s.loadPyodide(h)),
    Promise.all(
      p.map(async ([s, l]) => ({
        source: s,
        dest: l,
        buffer: await z(s, r)
      }))
    )
  ]);
  for (const s of c)
    if (N(s.source))
      u.unpackArchive(s.buffer, "zip", { extractDir: s.dest });
    else {
      const l = B(s.dest);
      l && u.FS.mkdirTree(l), u.FS.writeFile(s.dest, new Uint8Array(s.buffer));
    }
  const a = e.packages ?? [];
  a.length > 0 && (o?.("packages"), await K(u, a, i));
  const d = t.sysPathPrepend ?? [];
  if (d.length > 0) {
    const s = JSON.stringify(d);
    await u.runPythonAsync(
      `import sys
for _p in reversed(${s}):
    if _p not in sys.path:
        sys.path.insert(0, _p)
`
    );
  }
  return o?.("runtime_ready"), u;
}
function S(t) {
  if (typeof t != "object" || t === null || Array.isArray(t))
    return !1;
  const e = Object.getPrototypeOf(t);
  return e === Object.prototype || e === null;
}
function b(t) {
  if (Array.isArray(t))
    return t.map((e) => b(e));
  if (S(t)) {
    const e = {};
    for (const [r, o] of Object.entries(t))
      e[r] = b(o);
    return e;
  }
  return t;
}
function $(t, e) {
  const r = {};
  for (const [o, i] of Object.entries(t))
    r[o] = b(i);
  for (const [o, i] of Object.entries(e)) {
    if (i === void 0)
      continue;
    const n = r[o];
    S(n) && S(i) ? r[o] = $(n, i) : r[o] = b(i);
  }
  return r;
}
function J(...t) {
  let e = {};
  for (const r of t)
    r !== void 0 && (e = $(e, r));
  return e;
}
const Z = 3e4, V = 12e4;
function O(t) {
  return typeof t == "object" && t !== null;
}
function F(t, e) {
  const r = e, o = typeof r.phase == "string" && r.phase ? `[${r.phase}] ` : "", i = typeof r.error == "string" && r.error ? r.error : "Worker runtime error";
  return new Error(`Worker '${t}' ${o}${i}`);
}
class X {
  workersManifest;
  defaultPyodide;
  workerFactory;
  channelFactory;
  defaultAliveTimeoutMs;
  defaultReadyTimeoutMs;
  constructor(e = {}) {
    this.workersManifest = e.workersManifest, this.defaultPyodide = e.defaultPyodide, this.workerFactory = e.workerFactory ?? ((r, o) => new Worker(r, o)), this.channelFactory = e.channelFactory ?? (() => new MessageChannel()), this.defaultAliveTimeoutMs = e.defaultAliveTimeoutMs ?? Z, this.defaultReadyTimeoutMs = e.defaultReadyTimeoutMs ?? V;
  }
  async spawn(e) {
    const r = this.workersManifest?.entries?.[e.name], o = e.runtime ?? r?.runtime ?? "pyodide", i = e.role ?? r?.role ?? "compute", n = e.entry_url ?? r?.entry_url ?? this.workersManifest?.default_entry_url;
    if (!n)
      throw new Error(`No entry_url configured for worker '${e.name}'`);
    const p = J(r?.config, e.config), h = e.script_url ?? r?.script_url, u = e.entrypoint ?? r?.entrypoint, c = e.pyodide ?? this.defaultPyodide;
    if (o === "pyodide" && c === void 0)
      throw new Error(`No Pyodide configuration available for worker '${e.name}'`);
    const a = e.aliveTimeoutMs ?? this.defaultAliveTimeoutMs, d = e.readyTimeoutMs ?? this.defaultReadyTimeoutMs, s = this.workerFactory(n, { type: "module" }), l = this.channelFactory(), y = l.port1, v = l.port2;
    let M = !1, _ = !1;
    const P = () => {
      try {
        y.onmessage = null, y.onmessageerror = null, y.close();
      } catch {
      }
      if (!M)
        try {
          v.close();
        } catch {
        }
      try {
        s.onmessage = null, s.onerror = null, s.onmessageerror = null, s.terminate();
      } catch {
      }
    };
    try {
      await new Promise((k, D) => {
        let T = !1, C = !1, w = null, E = null;
        const A = () => {
          w !== null && (clearTimeout(w), w = null), E !== null && (clearTimeout(E), E = null);
        }, g = (m) => {
          _ || (_ = !0, A(), D(m));
        };
        s.onerror = (m) => {
          const f = m.message || "Unhandled worker error";
          g(new Error(`Worker '${e.name}' error: ${f}`));
        }, s.onmessageerror = () => {
          g(new Error(`Worker '${e.name}' message deserialization error`));
        }, y.onmessageerror = () => {
          g(new Error(`Worker '${e.name}' controlPort deserialization error`));
        }, y.onmessage = (m) => {
          const f = m.data;
          if (O(f)) {
            if (f.type === "__webcompy_ready__") {
              C || (C = !0, _ = !0, A(), k());
              return;
            }
            f.type === "wc_error" && g(F(e.name, f));
          }
        };
        const x = () => {
          const m = {
            type: "wc_worker_boot",
            role: i,
            name: e.name,
            pyodide: c ?? { index_url: "" },
            ...h !== void 0 ? { script_url: h } : {},
            ...u !== void 0 ? { entrypoint: u } : {},
            ...Object.keys(p).length > 0 ? { config: p } : {}
          };
          s.postMessage(m, [v]), M = !0, typeof y.start == "function" && y.start(), E = setTimeout(() => {
            g(
              new Error(
                `Worker '${e.name}' ready handshake timed out after ${d}ms`
              )
            );
          }, d);
        };
        s.onmessage = (m) => {
          const f = m.data;
          if (O(f)) {
            if (f.type === "wc_worker_alive") {
              if (T) return;
              T = !0, w !== null && (clearTimeout(w), w = null), x();
              return;
            }
            f.type === "wc_error" && g(F(e.name, f));
          }
        }, w = setTimeout(() => {
          g(
            new Error(
              `Worker '${e.name}' alive watchdog timed out after ${a}ms`
            )
          );
        }, a);
      });
    } catch (k) {
      throw P(), k;
    }
    return {
      name: e.name,
      role: i,
      runtime: o,
      port: y,
      worker: s,
      terminate: P
    };
  }
}
function Y(t) {
  return typeof t != "object" || t === null || !("v" in t) || t.v !== 2 || !("app" in t) || typeof t.app != "object" || t.app === null || !("selector" in t.app) || typeof t.app.selector != "string" || !("module" in t.app) || typeof t.app.module != "string" || !("attr" in t.app) || typeof t.app.attr != "string" || !("pyodide" in t) || typeof t.pyodide != "object" || t.pyodide === null ? !1 : "index_url" in t.pyodide && typeof t.pyodide.index_url == "string";
}
function Q(t = document) {
  const e = t.getElementById("wc-manifest");
  if (!e || !e.textContent)
    throw new Error("Missing <script id='wc-manifest'> manifest element");
  const r = JSON.parse(e.textContent);
  if (!Y(r))
    throw new Error("Invalid WebComPy runtime manifest (expected v=2 with app and pyodide)");
  return r;
}
function ee(t, e, r, o) {
  const i = r.navigator;
  if (!("serviceWorker" in i) || !i.serviceWorker) return;
  const n = () => {
    i.serviceWorker.register(t, { scope: e });
  };
  o.readyState === "complete" ? n() : r.addEventListener("load", n);
}
function te(t, e) {
  if (typeof EventSource > "u") return;
  new EventSource(t).addEventListener("error", () => {
    e.location.reload();
  });
}
function re(t) {
  return t instanceof Error && t.message ? t.message : String(t);
}
async function ie(t = {}) {
  const e = t.doc ?? document, r = t.win ?? window;
  let o = null;
  try {
    const i = Q(e);
    i.loading && (o = new U({
      doc: e,
      win: r,
      manifest: i.loading,
      appSelector: i.app.selector
    })), i.pwa && (t.registerServiceWorker ?? ((d, s) => ee(d, s, r, e)))(i.pwa.sw_url, i.pwa.scope), i.dev_reload_url && (t.setupDevReload ?? ((d) => te(d, r)))(i.dev_reload_url);
    const n = await G({
      config: i.pyodide,
      ...i.app.sys_path_prepend !== void 0 ? { sysPathPrepend: i.app.sys_path_prepend } : {},
      ...t.resolvers !== void 0 ? { resolvers: t.resolvers } : {},
      ...t.importPyodideModule !== void 0 ? { importPyodideModule: t.importPyodideModule } : {},
      ...o ? {
        onStage: (a) => o?.setStage(a),
        onSub: (a) => o?.setSub(a)
      } : {}
    }), p = new X({
      ...i.workers !== void 0 ? { workersManifest: i.workers } : {},
      defaultPyodide: i.pyodide,
      ...t.workerFactory !== void 0 ? { workerFactory: t.workerFactory } : {},
      ...t.channelFactory !== void 0 ? { channelFactory: t.channelFactory } : {}
    });
    globalThis.__webcompy_host__ = {
      workerHost: p,
      loading: o,
      resourceVersion: i.resource_version,
      defineCustomElement: (a, d, s, l) => I(a, d, s, l, r.customElements)
    }, o?.setStage("app_start");
    const h = JSON.stringify(i.app.module), u = JSON.stringify(i.app.attr), c = JSON.stringify(i.app.selector);
    return await n.runPythonAsync(
      `import importlib
_wc_mod = importlib.import_module(${h})
_wc_app = getattr(_wc_mod, ${u})
_wc_app.run(selector=${c})
`
    ), n;
  } catch (i) {
    const n = re(i);
    return console.error("WebComPy bootstrap failed:", i), o?.showError(n), null;
  }
}
typeof document < "u" && typeof window < "u" && document.getElementById("wc-manifest") !== null && ie();
export {
  ie as bootstrapMain,
  Q as parseWcManifest
};
