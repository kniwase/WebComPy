function I(t, e, r, o, i = customElements) {
  const s = i.get(t);
  if (s !== void 0) {
    if (s.webcompyDefinitionKey === r)
      return s;
    throw new Error(`Custom element '${t}' is already defined with conflicting definition key`);
  }
  const p = [...e];
  class h extends HTMLElement {
    static observedAttributes = p;
    static webcompyDefinitionKey = r;
    dispatch(c, n, l, d) {
      const a = this.__webcompyBinding;
      if (a && typeof a.notify == "function") {
        c === 3 ? a.notify(c, n, l, d) : a.notify(c);
        return;
      }
      typeof o == "function" && (c === 3 ? o(c, n, l, d) : o(c));
    }
    connectedCallback() {
      this.dispatch(1);
    }
    disconnectedCallback() {
      this.dispatch(2);
    }
    attributeChangedCallback(c, n, l) {
      this.dispatch(3, c, n, l);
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
}, O = 97;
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
    }, this.stageKeys = Object.keys(this.ceilings), this.ceiling = this.stagesEnabled ? this.ceilings.runtime_prepare ?? O : O, this.startTime = Date.now(), this.reducedMotion = typeof this.win.matchMedia == "function" && this.win.matchMedia("(prefers-reduced-motion: reduce)").matches, this.statusEl = this.queryChild("[data-wc-status]"), this.substatusEl = this.queryChild("[data-wc-substatus]"), this.barEl = this.queryChild("[data-wc-bar]"), this.timeoutEl = this.queryChild("[data-wc-timeout]"), this.reloadEl = this.queryChild("[data-wc-reload]"), this.onReloadClick = () => {
      this.win.location.reload();
    }, this.onDomContentLoaded = () => {
      this.applyMountState();
    }, !!this.root) {
      if (this.root.hasAttribute("data-wc-fade")) {
        const s = this.root.getAttribute("data-wc-fade");
        s !== null && this.root.style.setProperty("--wc-fade", `${s}ms`);
      } else r?.fade_out_ms !== void 0 && this.root.style.setProperty("--wc-fade", `${r.fade_out_ms}ms`);
      this.timeoutEl && (this.timeoutEl.hidden = !0), this.reloadEl && this.reloadEl.addEventListener("click", this.onReloadClick), this.doc.readyState === "loading" ? this.doc.addEventListener("DOMContentLoaded", this.onDomContentLoaded) : this.applyMountState(), typeof MutationObserver < "u" && (this.observer = new MutationObserver(() => {
        this.root?.hasAttribute("data-wc-complete") && this.stopTimersAndObserver();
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
    if (this.disposed || !this.root) return;
    const r = this.stageKeys.indexOf(e);
    if (r > 0) {
      const i = this.stageKeys[r - 1];
      if (i !== void 0) {
        const s = this.ceilings[i];
        s !== void 0 && this.setBar(s);
      }
    }
    const o = this.ceilings[e];
    o !== void 0 && (this.ceiling = o), this.showSub = e === "packages", this.resetWatchdog(), this.stagesEnabled && this.statusEl && (this.statusEl.textContent = this.messages[e] ?? e);
  }
  setSub(e) {
    this.disposed || !this.root || !this.stagesEnabled || !this.substatusEl || !this.showSub || (this.substatusEl.textContent = e, this.resetWatchdog());
  }
  setBar(e) {
    this.disposed || !this.barEl || e <= this.progress || (this.progress = e, this.barEl.style.setProperty("--wc-progress", String(e / 100)));
  }
  showError(e) {
    this.disposed || (this.stopTimersAndObserver(), this.substatusEl && (this.substatusEl.textContent = e, this.substatusEl.removeAttribute("aria-hidden")));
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
    const s = e[o];
    if (s)
      return s(t);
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
  const { config: e, resolvers: r, onStage: o, onSub: i } = t, s = t.importPyodideModule ?? H, p = Object.entries(e.files ?? {});
  o?.("runtime_download");
  const [h, y] = await Promise.all([
    s(e.index_url),
    Promise.all(
      p.map(async ([a, u]) => ({
        source: a,
        dest: u,
        buffer: await z(a, r)
      }))
    )
  ]), c = {
    indexURL: W(e.index_url)
  };
  e.lockfile_url !== void 0 && (c.lockFileURL = e.lockfile_url);
  const n = await h.loadPyodide(c);
  for (const a of y)
    if (N(a.source))
      n.unpackArchive(a.buffer, "zip", { extractDir: a.dest });
    else {
      const u = B(a.dest);
      u && n.FS.mkdirTree(u), n.FS.writeFile(a.dest, new Uint8Array(a.buffer));
    }
  const l = e.packages ?? [];
  l.length > 0 && (o?.("packages"), await K(n, l, i));
  const d = t.sysPathPrepend ?? [];
  if (d.length > 0) {
    const a = JSON.stringify(d);
    await n.runPythonAsync(
      `import sys
for _p in reversed(${a}):
    if _p not in sys.path:
        sys.path.insert(0, _p)
`
    );
  }
  return o?.("runtime_ready"), n;
}
function S(t) {
  if (typeof t != "object" || t === null || Array.isArray(t))
    return !1;
  const e = Object.getPrototypeOf(t);
  return e === Object.prototype || e === null;
}
function E(t) {
  if (Array.isArray(t))
    return t.map((e) => E(e));
  if (S(t)) {
    const e = {};
    for (const [r, o] of Object.entries(t))
      e[r] = E(o);
    return e;
  }
  return t;
}
function $(t, e) {
  const r = {};
  for (const [o, i] of Object.entries(t))
    r[o] = E(i);
  for (const [o, i] of Object.entries(e)) {
    if (i === void 0)
      continue;
    const s = r[o];
    S(s) && S(i) ? r[o] = $(s, i) : r[o] = E(i);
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
function L(t) {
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
    const r = this.workersManifest?.entries?.[e.name], o = e.runtime ?? r?.runtime ?? "pyodide", i = e.role ?? r?.role ?? "compute", s = e.entry_url ?? r?.entry_url ?? this.workersManifest?.default_entry_url;
    if (!s)
      throw new Error(`No entry_url configured for worker '${e.name}'`);
    const p = J(r?.config, e.config), h = e.script_url ?? r?.script_url, y = e.entrypoint ?? r?.entrypoint, c = e.pyodide ?? this.defaultPyodide;
    if (o === "pyodide" && c === void 0)
      throw new Error(`No Pyodide configuration available for worker '${e.name}'`);
    const n = e.aliveTimeoutMs ?? this.defaultAliveTimeoutMs, l = e.readyTimeoutMs ?? this.defaultReadyTimeoutMs, d = this.workerFactory(s, { type: "module" }), a = this.channelFactory(), u = a.port1, v = a.port2;
    let M = !1, _ = !1;
    const P = () => {
      try {
        u.onmessage = null, u.onmessageerror = null, u.close();
      } catch {
      }
      if (!M)
        try {
          v.close();
        } catch {
        }
      try {
        d.onmessage = null, d.onerror = null, d.onmessageerror = null, d.terminate();
      } catch {
      }
    };
    try {
      await new Promise((k, D) => {
        let T = !1, C = !1, w = null, b = null;
        const A = () => {
          w !== null && (clearTimeout(w), w = null), b !== null && (clearTimeout(b), b = null);
        }, g = (m) => {
          _ || (_ = !0, A(), D(m));
        };
        d.onerror = (m) => {
          const f = m.message || "Unhandled worker error";
          g(new Error(`Worker '${e.name}' error: ${f}`));
        }, d.onmessageerror = () => {
          g(new Error(`Worker '${e.name}' message deserialization error`));
        }, u.onmessageerror = () => {
          g(new Error(`Worker '${e.name}' controlPort deserialization error`));
        }, u.onmessage = (m) => {
          const f = m.data;
          if (L(f)) {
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
            ...y !== void 0 ? { entrypoint: y } : {},
            ...Object.keys(p).length > 0 ? { config: p } : {}
          };
          d.postMessage(m, [v]), M = !0, typeof u.start == "function" && u.start(), b = setTimeout(() => {
            g(
              new Error(
                `Worker '${e.name}' ready handshake timed out after ${l}ms`
              )
            );
          }, l);
        };
        d.onmessage = (m) => {
          const f = m.data;
          if (L(f)) {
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
              `Worker '${e.name}' alive watchdog timed out after ${n}ms`
            )
          );
        }, n);
      });
    } catch (k) {
      throw P(), k;
    }
    return {
      name: e.name,
      role: i,
      runtime: o,
      port: u,
      worker: d,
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
  const s = () => {
    i.serviceWorker.register(t, { scope: e });
  };
  o.readyState === "complete" ? s() : r.addEventListener("load", s);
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
    i.loading && i.loading.dormant !== !0 && (o = new U({
      doc: e,
      win: r,
      manifest: i.loading,
      appSelector: i.app.selector
    })), i.pwa && (t.registerServiceWorker ?? ((l, d) => ee(l, d, r, e)))(i.pwa.sw_url, i.pwa.scope), i.dev_reload_url && (t.setupDevReload ?? ((l) => te(l, r)))(i.dev_reload_url);
    const s = await G({
      config: i.pyodide,
      ...i.app.sys_path_prepend !== void 0 ? { sysPathPrepend: i.app.sys_path_prepend } : {},
      ...t.resolvers !== void 0 ? { resolvers: t.resolvers } : {},
      ...t.importPyodideModule !== void 0 ? { importPyodideModule: t.importPyodideModule } : {},
      ...o ? {
        onStage: (n) => o?.setStage(n),
        onSub: (n) => o?.setSub(n)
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
      defineCustomElement: (n, l, d, a) => I(n, l, d, a, r.customElements)
    }, o?.setStage("app_start");
    const h = JSON.stringify(i.app.module), y = JSON.stringify(i.app.attr), c = JSON.stringify(i.app.selector);
    return await s.runPythonAsync(
      `import importlib
_wc_mod = importlib.import_module(${h})
_wc_app = getattr(_wc_mod, ${y})
_wc_app.run(selector=${c})
`
    ), s;
  } catch (i) {
    const s = re(i);
    return console.error("WebComPy bootstrap failed:", i), o?.showError(s), null;
  }
}
typeof document < "u" && typeof window < "u" && document.getElementById("wc-manifest") !== null && ie();
export {
  ie as bootstrapMain,
  Q as parseWcManifest
};
