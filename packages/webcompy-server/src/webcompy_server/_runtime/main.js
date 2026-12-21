function R(t, e, r, o, i = customElements) {
  const n = i.get(t);
  if (n !== void 0) {
    if (n.webcompyDefinitionKey === r)
      return n;
    throw new Error(`Custom element '${t}' is already defined with conflicting definition key`);
  }
  const y = [...e];
  class h extends HTMLElement {
    static observedAttributes = y;
    static webcompyDefinitionKey = r;
    dispatch(d, a, l, s) {
      const c = this.__webcompyBinding;
      if (c && typeof c.notify == "function") {
        d === 3 ? c.notify(d, a, l, s) : c.notify(d);
        return;
      }
      typeof o == "function" && (d === 3 ? o(d, a, l, s) : o(d));
    }
    connectedCallback() {
      this.dispatch(1);
    }
    disconnectedCallback() {
      this.dispatch(2);
    }
    attributeChangedCallback(d, a, l) {
      this.dispatch(3, d, a, l);
    }
  }
  return i.define(t, h), h;
}
const j = {
  runtime_prepare: "Preparing Python runtime…",
  runtime_download: "Downloading Python runtime…",
  packages: "Installing packages…",
  runtime_ready: "Runtime ready…",
  app_start: "Starting app…"
}, U = {
  runtime_prepare: 35,
  runtime_download: 60,
  packages: 85,
  runtime_ready: 93,
  app_start: 97
}, O = 97;
class q {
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
      ...j,
      ...r?.messages ?? {}
    }, this.ceilings = {
      ...U,
      ...r?.stage_ceilings ?? {}
    }, this.stageKeys = Object.keys(this.ceilings), this.ceiling = this.stagesEnabled ? this.ceilings.runtime_prepare ?? O : O, this.startTime = Date.now(), this.reducedMotion = typeof this.win.matchMedia == "function" && this.win.matchMedia("(prefers-reduced-motion: reduce)").matches, this.statusEl = this.queryChild("[data-wc-status]"), this.substatusEl = this.queryChild("[data-wc-substatus]"), this.barEl = this.queryChild("[data-wc-bar]"), this.timeoutEl = this.queryChild("[data-wc-timeout]"), this.reloadEl = this.queryChild("[data-wc-reload]"), this.onReloadClick = () => {
      this.win.location.reload();
    }, this.onDomContentLoaded = () => {
      this.applyMountState();
    }, !this.root)
      return;
    const n = this.root.getAttribute("data-wc-fade")?.trim();
    n ? this.root.style.setProperty("--wc-fade", `${n}ms`) : r?.fade_out_ms !== void 0 && this.root.style.setProperty("--wc-fade", `${r.fade_out_ms}ms`), this.timeoutEl && (this.timeoutEl.hidden = !0), this.reloadEl && this.reloadEl.addEventListener("click", this.onReloadClick), this.doc.readyState === "loading" ? this.doc.addEventListener("DOMContentLoaded", this.onDomContentLoaded) : this.applyMountState(), typeof MutationObserver < "u" && (this.observer = new MutationObserver(() => {
      this.root?.hasAttribute("data-wc-complete") && this.dispose();
    }), this.observer.observe(this.root, {
      attributes: !0,
      attributeFilter: ["data-wc-complete"]
    })), this.resetWatchdog(), this.stagesEnabled && this.setStage("runtime_prepare"), this.trickle();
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
const B = /^([a-zA-Z][a-zA-Z0-9+.-]*):/;
function $(t) {
  return t.endsWith("/") ? t : `${t}/`;
}
function N(t) {
  const e = t.replace(/\\/g, "/"), r = e.lastIndexOf("/");
  return r <= 0 ? "/" : e.slice(0, r);
}
function z(t) {
  return (t.split(/[?#]/, 1)[0] ?? t).toLowerCase().endsWith(".zip");
}
async function H(t, e) {
  const o = B.exec(t)?.[1]?.toLowerCase();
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
async function K(t) {
  const e = `${$(t)}pyodide.mjs`, r = await import(
    /* @vite-ignore */
    e
  );
  if (typeof r != "object" || r === null || !("loadPyodide" in r) || typeof r.loadPyodide != "function")
    throw new Error(`Pyodide module '${e}' does not export loadPyodide()`);
  return { loadPyodide: r.loadPyodide };
}
async function G(t, e, r) {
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
async function J(t) {
  const { config: e, resolvers: r, onStage: o, onSub: i } = t, n = t.importPyodideModule ?? K, y = Object.entries(e.files ?? {});
  o?.("runtime_download");
  const h = {
    indexURL: $(e.index_url)
  };
  e.lockfile_url !== void 0 && (h.lockFileURL = e.lockfile_url);
  const [u, d] = await Promise.all([
    n(e.index_url).then((s) => s.loadPyodide(h)),
    Promise.all(
      y.map(async ([s, c]) => ({
        source: s,
        dest: c,
        buffer: await H(s, r)
      }))
    )
  ]);
  for (const s of d)
    if (z(s.source))
      u.unpackArchive(s.buffer, "zip", { extractDir: s.dest });
    else {
      const c = N(s.dest);
      c && u.FS.mkdirTree(c), u.FS.writeFile(s.dest, new Uint8Array(s.buffer));
    }
  const a = e.packages ?? [];
  a.length > 0 && (o?.("packages"), await G(u, a, i));
  const l = t.sysPathPrepend ?? [];
  if (l.length > 0) {
    const s = JSON.stringify(l);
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
function v(t) {
  if (typeof t != "object" || t === null || Array.isArray(t))
    return !1;
  const e = Object.getPrototypeOf(t);
  return e === Object.prototype || e === null;
}
function b(t) {
  if (Array.isArray(t))
    return t.map((e) => b(e));
  if (v(t)) {
    const e = {};
    for (const [r, o] of Object.entries(t))
      e[r] = b(o);
    return e;
  }
  return t;
}
function D(t, e) {
  const r = {};
  for (const [o, i] of Object.entries(t))
    r[o] = b(i);
  for (const [o, i] of Object.entries(e)) {
    if (i === void 0)
      continue;
    const n = r[o];
    v(n) && v(i) ? r[o] = D(n, i) : r[o] = b(i);
  }
  return r;
}
function Z(...t) {
  let e = {};
  for (const r of t)
    r !== void 0 && (e = D(e, r));
  return e;
}
const V = 3e4, X = 12e4;
function F(t) {
  return typeof t == "object" && t !== null;
}
function W(t, e) {
  const r = e, o = typeof r.phase == "string" && r.phase ? `[${r.phase}] ` : "", i = typeof r.error == "string" && r.error ? r.error : "Worker runtime error";
  return new Error(`Worker '${t}' ${o}${i}`);
}
class Y {
  workersManifest;
  defaultPyodide;
  workerFactory;
  channelFactory;
  defaultAliveTimeoutMs;
  defaultReadyTimeoutMs;
  constructor(e = {}) {
    this.workersManifest = e.workersManifest, this.defaultPyodide = e.defaultPyodide, this.workerFactory = e.workerFactory ?? ((r, o) => new Worker(r, o)), this.channelFactory = e.channelFactory ?? (() => new MessageChannel()), this.defaultAliveTimeoutMs = e.defaultAliveTimeoutMs ?? V, this.defaultReadyTimeoutMs = e.defaultReadyTimeoutMs ?? X;
  }
  async spawn(e) {
    const r = this.workersManifest?.entries?.[e.name], o = e.runtime ?? r?.runtime ?? "pyodide", i = e.role ?? r?.role ?? "compute", n = e.entry_url ?? r?.entry_url ?? this.workersManifest?.default_entry_url;
    if (!n)
      throw new Error(`No entry_url configured for worker '${e.name}'`);
    const y = Z(r?.config, e.config), h = e.script_url ?? r?.script_url, u = e.entrypoint ?? r?.entrypoint, d = o === "pyodide" ? e.pyodide ?? this.defaultPyodide : void 0;
    if (o === "pyodide" && d === void 0)
      throw new Error(`No Pyodide configuration available for worker '${e.name}'`);
    const a = e.aliveTimeoutMs ?? this.defaultAliveTimeoutMs, l = e.readyTimeoutMs ?? this.defaultReadyTimeoutMs, s = this.workerFactory(n, { type: "module" }), c = this.channelFactory(), m = c.port1, S = c.port2;
    let M = !1, _ = !1;
    const P = () => {
      try {
        m.onmessage = null, m.onmessageerror = null, m.close();
      } catch {
      }
      if (!M)
        try {
          S.close();
        } catch {
        }
      try {
        s.onmessage = null, s.onerror = null, s.onmessageerror = null, s.terminate();
      } catch {
      }
    };
    try {
      await new Promise((k, I) => {
        let T = !1, C = !1, g = null, E = null;
        const A = () => {
          g !== null && (clearTimeout(g), g = null), E !== null && (clearTimeout(E), E = null);
        }, L = () => {
          s.onmessage = null, s.onerror = null, s.onmessageerror = null, m.onmessage = null, m.onmessageerror = null;
        }, w = (p) => {
          _ || (_ = !0, A(), L(), I(p));
        };
        s.onerror = (p) => {
          const f = p.message || "Unhandled worker error";
          w(new Error(`Worker '${e.name}' error: ${f}`));
        }, s.onmessageerror = () => {
          w(new Error(`Worker '${e.name}' message deserialization error`));
        }, m.onmessageerror = () => {
          w(new Error(`Worker '${e.name}' controlPort deserialization error`));
        }, m.onmessage = (p) => {
          const f = p.data;
          if (F(f)) {
            if (f.type === "__webcompy_ready__") {
              C || (C = !0, _ = !0, A(), L(), k());
              return;
            }
            f.type === "wc_error" && w(W(e.name, f));
          }
        };
        const x = () => {
          const p = {
            type: "wc_worker_boot",
            role: i,
            name: e.name,
            ...d !== void 0 ? { pyodide: d } : {},
            ...h !== void 0 ? { script_url: h } : {},
            ...u !== void 0 ? { entrypoint: u } : {},
            ...Object.keys(y).length > 0 ? { config: y } : {}
          };
          s.postMessage(p, [S]), M = !0, typeof m.start == "function" && m.start(), E = setTimeout(() => {
            w(
              new Error(
                `Worker '${e.name}' ready handshake timed out after ${l}ms`
              )
            );
          }, l);
        };
        s.onmessage = (p) => {
          const f = p.data;
          if (F(f)) {
            if (f.type === "wc_worker_alive") {
              if (T) return;
              T = !0, g !== null && (clearTimeout(g), g = null), x();
              return;
            }
            f.type === "wc_error" && w(W(e.name, f));
          }
        }, g = setTimeout(() => {
          w(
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
      port: m,
      worker: s,
      terminate: P
    };
  }
}
function Q(t) {
  return typeof t != "object" || t === null || !("v" in t) || t.v !== 2 || !("app" in t) || typeof t.app != "object" || t.app === null || !("selector" in t.app) || typeof t.app.selector != "string" || !("module" in t.app) || typeof t.app.module != "string" || !("attr" in t.app) || typeof t.app.attr != "string" || !("pyodide" in t) || typeof t.pyodide != "object" || t.pyodide === null ? !1 : "index_url" in t.pyodide && typeof t.pyodide.index_url == "string";
}
function ee(t = document) {
  const e = t.getElementById("wc-manifest");
  if (!e || !e.textContent)
    throw new Error("Missing <script id='wc-manifest'> manifest element");
  const r = JSON.parse(e.textContent);
  if (!Q(r))
    throw new Error("Invalid WebComPy runtime manifest (expected v=2 with app and pyodide)");
  return r;
}
function te(t, e, r, o) {
  const i = r.navigator;
  if (!("serviceWorker" in i) || !i.serviceWorker) return;
  const n = () => {
    i.serviceWorker.register(t, { scope: e });
  };
  o.readyState === "complete" ? n() : r.addEventListener("load", n);
}
function re(t, e) {
  if (typeof EventSource > "u") return;
  new EventSource(t).addEventListener("error", () => {
    e.location.reload();
  });
}
function ie(t) {
  return t instanceof Error && t.message ? t.message : String(t);
}
async function oe(t = {}) {
  const e = t.doc ?? document, r = t.win ?? window;
  let o = null;
  try {
    const i = ee(e);
    i.loading && (o = new q({
      doc: e,
      win: r,
      manifest: i.loading,
      appSelector: i.app.selector
    })), i.pwa && (t.registerServiceWorker ?? ((l, s) => te(l, s, r, e)))(i.pwa.sw_url, i.pwa.scope), i.dev_reload_url && (t.setupDevReload ?? ((l) => re(l, r)))(i.dev_reload_url);
    const n = await J({
      config: i.pyodide,
      ...i.app.sys_path_prepend !== void 0 ? { sysPathPrepend: i.app.sys_path_prepend } : {},
      ...t.resolvers !== void 0 ? { resolvers: t.resolvers } : {},
      ...t.importPyodideModule !== void 0 ? { importPyodideModule: t.importPyodideModule } : {},
      ...o ? {
        onStage: (a) => o?.setStage(a),
        onSub: (a) => o?.setSub(a)
      } : {}
    }), y = new Y({
      ...i.workers !== void 0 ? { workersManifest: i.workers } : {},
      defaultPyodide: i.pyodide,
      ...t.workerFactory !== void 0 ? { workerFactory: t.workerFactory } : {},
      ...t.channelFactory !== void 0 ? { channelFactory: t.channelFactory } : {}
    });
    globalThis.__webcompy_host__ = {
      workerHost: y,
      loading: o,
      resourceVersion: i.resource_version,
      defineCustomElement: (a, l, s, c) => R(a, l, s, c, r.customElements)
    }, o?.setStage("app_start");
    const h = JSON.stringify(i.app.module), u = JSON.stringify(i.app.attr), d = JSON.stringify(i.app.selector);
    return await n.runPythonAsync(
      `import importlib
_wc_mod = importlib.import_module(${h})
_wc_app = getattr(_wc_mod, ${u})
_wc_app.run(selector=${d})
`
    ), n;
  } catch (i) {
    const n = ie(i);
    return console.error("WebComPy bootstrap failed:", i), o?.showError(n), null;
  }
}
typeof document < "u" && typeof window < "u" && document.getElementById("wc-manifest") !== null && oe();
export {
  oe as bootstrapMain,
  ee as parseWcManifest
};
