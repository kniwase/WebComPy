function D(t, e, r, o, i = customElements) {
  const s = i.get(t);
  if (s !== void 0) {
    if (s.webcompyDefinitionKey === r)
      return s;
    throw new Error(`Custom element '${t}' is already defined with conflicting definition key`);
  }
  const m = [...e];
  class h extends HTMLElement {
    static observedAttributes = m;
    static webcompyDefinitionKey = r;
    dispatch(u, d, l, a) {
      const n = this.__webcompyBinding;
      if (n && typeof n.notify == "function") {
        u === 3 ? n.notify(u, d, l, a) : n.notify(u);
        return;
      }
      typeof o == "function" && (u === 3 ? o(u, d, l, a) : o(u));
    }
    connectedCallback() {
      this.dispatch(1);
    }
    disconnectedCallback() {
      this.dispatch(2);
    }
    attributeChangedCallback(u, d, l) {
      this.dispatch(3, u, d, l);
    }
  }
  return i.define(t, h), h;
}
const U = {
  runtime_prepare: "Preparing Python runtime…",
  runtime_download: "Downloading Python runtime…",
  packages: "Installing packages…",
  runtime_ready: "Runtime ready…",
  app_start: "Starting app…"
}, q = {
  runtime_prepare: 35,
  runtime_download: 60,
  packages: 85,
  runtime_ready: 93,
  app_start: 97
}, O = 97;
class B {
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
      ...U,
      ...r?.messages ?? {}
    }, this.ceilings = {
      ...q,
      ...r?.stage_ceilings ?? {}
    }, this.stageKeys = Object.keys(this.ceilings), this.ceiling = this.stagesEnabled ? this.ceilings.runtime_prepare ?? O : O, this.startTime = Date.now(), this.reducedMotion = typeof this.win.matchMedia == "function" && this.win.matchMedia("(prefers-reduced-motion: reduce)").matches, this.statusEl = this.queryChild("[data-wc-status]"), this.substatusEl = this.queryChild("[data-wc-substatus]"), this.barEl = this.queryChild("[data-wc-bar]"), this.timeoutEl = this.queryChild("[data-wc-timeout]"), this.reloadEl = this.queryChild("[data-wc-reload]"), this.onReloadClick = () => {
      this.win.location.reload();
    }, this.onDomContentLoaded = () => {
      this.applyMountState();
    }, !this.root)
      return;
    const s = this.root.getAttribute("data-wc-fade")?.trim();
    s ? this.root.style.setProperty("--wc-fade", `${s}ms`) : r?.fade_out_ms !== void 0 && this.root.style.setProperty("--wc-fade", `${r.fade_out_ms}ms`), this.timeoutEl && (this.timeoutEl.hidden = !0), this.reloadEl && this.reloadEl.addEventListener("click", this.onReloadClick), this.doc.readyState === "loading" ? this.doc.addEventListener("DOMContentLoaded", this.onDomContentLoaded) : this.applyMountState(), typeof MutationObserver < "u" && (this.observer = new MutationObserver(() => {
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
        const s = this.ceilings[i];
        s !== void 0 && this.setBar(s);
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
const N = /^([a-zA-Z][a-zA-Z0-9+.-]*):/;
function j(t) {
  return t.endsWith("/") ? t : `${t}/`;
}
function z(t) {
  const e = t.replace(/\\/g, "/"), r = e.lastIndexOf("/");
  return r <= 0 ? "/" : e.slice(0, r);
}
function H(t) {
  const e = (t.split(/[?#]/, 1)[0] ?? t).toLowerCase();
  return e.endsWith(".zip") || e.endsWith(".whl");
}
function K(t) {
  return t === "*" || t === "/*" || t === "./*" ? "." : t.endsWith("/*") ? t.slice(0, -2) || "." : t;
}
async function J(t, e) {
  const o = N.exec(t)?.[1]?.toLowerCase();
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
async function G(t) {
  const e = `${j(t)}pyodide.mjs`, r = await import(
    /* @vite-ignore */
    e
  );
  if (typeof r != "object" || r === null || !("loadPyodide" in r) || typeof r.loadPyodide != "function")
    throw new Error(`Pyodide module '${e}' does not export loadPyodide()`);
  return { loadPyodide: r.loadPyodide };
}
async function Z(t, e, r) {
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
async function V(t) {
  const { config: e, resolvers: r, onStage: o, onSub: i } = t, s = t.importPyodideModule ?? G, m = Object.entries(e.files ?? {}), h = {
    indexURL: j(e.index_url)
  };
  e.lockfile_url !== void 0 && (h.lockFileURL = e.lockfile_url);
  const [f, u] = await Promise.all([
    s(e.index_url).then((a) => (o?.("runtime_download"), a.loadPyodide(h))),
    Promise.all(
      m.map(async ([a, n]) => ({
        source: a,
        dest: n,
        buffer: await J(a, r)
      }))
    )
  ]);
  for (const a of u)
    if (H(a.source))
      f.unpackArchive(a.buffer, "zip", {
        extractDir: K(a.dest)
      });
    else {
      const n = z(a.dest);
      n && f.FS.mkdirTree(n), f.FS.writeFile(a.dest, new Uint8Array(a.buffer));
    }
  const d = e.packages ?? [];
  d.length > 0 && (o?.("packages"), await Z(f, d, i));
  const l = t.sysPathPrepend ?? [];
  if (l.length > 0) {
    const a = JSON.stringify(l);
    await f.runPythonAsync(
      `import sys
for _p in reversed(${a}):
    if _p not in sys.path:
        sys.path.insert(0, _p)
`
    );
  }
  return o?.("runtime_ready"), f;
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
function R(t, e) {
  const r = {};
  for (const [o, i] of Object.entries(t))
    r[o] = b(i);
  for (const [o, i] of Object.entries(e)) {
    if (i === void 0)
      continue;
    const s = r[o];
    v(s) && v(i) ? r[o] = R(s, i) : r[o] = b(i);
  }
  return r;
}
function X(...t) {
  let e = {};
  for (const r of t)
    r !== void 0 && (e = R(e, r));
  return e;
}
const Y = 3e4, Q = 12e4;
function P(t) {
  return typeof t == "object" && t !== null;
}
function ee(t) {
  let e = t.trim();
  return e.endsWith("pyodide.mjs") && (e = e.slice(0, -11)), !e || e.endsWith("/") ? e : `${e}/`;
}
function te(t, e) {
  if (e === null)
    return null;
  if (!Array.isArray(e))
    return e;
  const r = /* @__PURE__ */ new Set();
  if (Array.isArray(t))
    for (const o of t)
      typeof o == "string" && o.length > 0 && r.add(o);
  for (const o of e)
    typeof o == "string" && o.length > 0 && r.add(o);
  return Array.from(r);
}
function re(t, e) {
  const r = X(t, e);
  return e !== void 0 && ("packages" in e && e.packages !== void 0 && (r.packages = te(t?.packages, e.packages)), "lockFileURL" in e && !("lockfile_url" in e) ? (delete r.lockfile_url, r.lockFileURL = e.lockFileURL) : "lockfile_url" in e && !("lockFileURL" in e) && (delete r.lockFileURL, r.lockfile_url = e.lockfile_url), "interpreter" in e && !("index_url" in e) ? (delete r.index_url, r.interpreter = e.interpreter) : "index_url" in e && !("interpreter" in e) && (delete r.interpreter, r.index_url = e.index_url)), r;
}
function ie(t, e) {
  const r = e.index_url, o = e.interpreter, i = e.packages, s = e.files, m = "lockfile_url" in e || "lockFileURL" in e, h = "lockfile_url" in e ? e.lockfile_url : e.lockFileURL, f = e.js_modules, u = typeof r == "string" && r.length > 0 ? r : typeof o == "string" && o.trim().length > 0 ? ee(o) : t.index_url;
  let d = t.packages;
  if (i === null)
    d = void 0;
  else if (Array.isArray(i)) {
    const p = new Set(t.packages ?? []);
    for (const c of i)
      typeof c == "string" && c.length > 0 && p.add(c);
    d = Array.from(p);
  }
  let l = t.files;
  if (s === null)
    l = void 0;
  else if (P(s)) {
    const p = { ...t.files ?? {} };
    for (const [c, g] of Object.entries(s))
      g === null ? delete p[c] : typeof g == "string" && (p[c] = g);
    l = p;
  }
  const a = m ? h === null ? void 0 : typeof h == "string" ? h : t.lockfile_url : t.lockfile_url;
  let n = t.js_modules;
  if (f === null)
    n = void 0;
  else if (P(f)) {
    const p = { ...t.js_modules ?? {} };
    for (const [c, g] of Object.entries(f))
      g === null ? delete p[c] : typeof g == "string" && (p[c] = g);
    n = p;
  }
  return {
    index_url: u,
    ...a !== void 0 ? { lockfile_url: a } : {},
    ...d !== void 0 && d.length > 0 ? { packages: d } : {},
    ...l !== void 0 && Object.keys(l).length > 0 ? { files: l } : {},
    ...n !== void 0 && Object.keys(n).length > 0 ? { js_modules: n } : {}
  };
}
function W(t, e) {
  const r = e, o = typeof r.phase == "string" && r.phase ? `[${r.phase}] ` : "", i = typeof r.error == "string" && r.error ? r.error : "Worker runtime error";
  return new Error(`Worker '${t}' ${o}${i}`);
}
class oe {
  workersManifest;
  defaultPyodide;
  defaultSysPathPrepend;
  workerFactory;
  channelFactory;
  defaultAliveTimeoutMs;
  defaultReadyTimeoutMs;
  constructor(e = {}) {
    this.workersManifest = e.workersManifest, this.defaultPyodide = e.defaultPyodide, this.defaultSysPathPrepend = e.defaultSysPathPrepend, this.workerFactory = e.workerFactory ?? ((r, o) => new Worker(r, o)), this.channelFactory = e.channelFactory ?? (() => new MessageChannel()), this.defaultAliveTimeoutMs = e.defaultAliveTimeoutMs ?? Y, this.defaultReadyTimeoutMs = e.defaultReadyTimeoutMs ?? Q;
  }
  async spawn(e) {
    const r = this.workersManifest?.entries?.[e.name], o = e.runtime ?? r?.runtime ?? "pyodide", i = e.role ?? r?.role ?? "compute", s = e.entry_url ?? r?.entry_url ?? this.workersManifest?.default_entry_url;
    if (!s)
      throw new Error(`No entry_url configured for worker '${e.name}'`);
    const m = re(r?.config, e.config), h = e.script_url ?? r?.script_url, f = e.entrypoint ?? r?.entrypoint;
    if (o === "pyodide" && i !== "executor" && !h && !f)
      throw new Error(
        `Worker '${e.name}' requires either script_url or entrypoint for Pyodide compute workers`
      );
    const u = o === "pyodide" ? e.pyodide !== void 0 ? e.pyodide : this.defaultPyodide !== void 0 ? ie(this.defaultPyodide, m) : void 0 : void 0, d = o === "pyodide" ? e.sys_path_prepend ?? (e.pyodide === void 0 ? this.defaultSysPathPrepend : void 0) : void 0;
    if (o === "pyodide" && u === void 0)
      throw new Error(`No Pyodide configuration available for worker '${e.name}'`);
    const l = e.aliveTimeoutMs ?? this.defaultAliveTimeoutMs, a = e.readyTimeoutMs ?? this.defaultReadyTimeoutMs, n = this.workerFactory(s, { type: "module" }), p = this.channelFactory(), c = p.port1, g = p.port2;
    let A = !1, S = !1;
    const T = () => {
      try {
        c.onmessage = null, c.onmessageerror = null, c.close();
      } catch {
      }
      if (!A)
        try {
          g.close();
        } catch {
        }
      try {
        n.onmessage = null, n.onerror = null, n.onmessageerror = null, n.terminate();
      } catch {
      }
    };
    try {
      await new Promise((M, $) => {
        let C = !1, L = !1, _ = null, E = null;
        const F = () => {
          _ !== null && (clearTimeout(_), _ = null), E !== null && (clearTimeout(E), E = null);
        }, x = () => {
          n.onmessage = null, n.onerror = null, n.onmessageerror = null, c.onmessage = null, c.onmessageerror = null;
        }, k = (w) => {
          S || (S = !0, F(), x(), $(w));
        };
        n.onerror = (w) => {
          const y = w.message || "Unhandled worker error";
          k(new Error(`Worker '${e.name}' error: ${y}`));
        }, n.onmessageerror = () => {
          k(new Error(`Worker '${e.name}' message deserialization error`));
        }, c.onmessageerror = () => {
          k(new Error(`Worker '${e.name}' controlPort deserialization error`));
        }, c.onmessage = (w) => {
          const y = w.data;
          if (P(y)) {
            if (y.type === "__webcompy_ready__") {
              L || (L = !0, S = !0, F(), x(), M());
              return;
            }
            y.type === "wc_error" && k(W(e.name, y));
          }
        };
        const I = () => {
          const w = {
            type: "wc_worker_boot",
            role: i,
            name: e.name,
            ...u !== void 0 ? { pyodide: u } : {},
            ...d !== void 0 && d.length > 0 ? { sys_path_prepend: d } : {},
            ...h !== void 0 ? { script_url: h } : {},
            ...f !== void 0 ? { entrypoint: f } : {},
            ...Object.keys(m).length > 0 ? { config: m } : {}
          };
          n.postMessage(w, [g]), A = !0, typeof c.start == "function" && c.start(), E = setTimeout(() => {
            k(
              new Error(
                `Worker '${e.name}' ready handshake timed out after ${a}ms`
              )
            );
          }, a);
        };
        n.onmessage = (w) => {
          const y = w.data;
          if (P(y)) {
            if (y.type === "wc_worker_alive") {
              if (C) return;
              C = !0, _ !== null && (clearTimeout(_), _ = null), I();
              return;
            }
            y.type === "wc_error" && k(W(e.name, y));
          }
        }, _ = setTimeout(() => {
          k(
            new Error(
              `Worker '${e.name}' alive watchdog timed out after ${l}ms`
            )
          );
        }, l);
      });
    } catch (M) {
      throw T(), M;
    }
    return {
      name: e.name,
      role: i,
      runtime: o,
      port: c,
      worker: n,
      terminate: T
    };
  }
}
function se(t) {
  return typeof t != "object" || t === null || !("v" in t) || t.v !== 2 || !("app" in t) || typeof t.app != "object" || t.app === null || !("selector" in t.app) || typeof t.app.selector != "string" || !("module" in t.app) || typeof t.app.module != "string" || !("attr" in t.app) || typeof t.app.attr != "string" || !("pyodide" in t) || typeof t.pyodide != "object" || t.pyodide === null ? !1 : "index_url" in t.pyodide && typeof t.pyodide.index_url == "string";
}
function ne(t = document) {
  const e = t.getElementById("wc-manifest");
  if (!e || !e.textContent)
    throw new Error("Missing <script id='wc-manifest'> manifest element");
  const r = JSON.parse(e.textContent);
  if (!se(r))
    throw new Error("Invalid WebComPy runtime manifest (expected v=2 with app and pyodide)");
  return r;
}
function ae(t, e, r, o) {
  const i = r.navigator;
  if (!("serviceWorker" in i) || !i.serviceWorker) return;
  const s = () => {
    i.serviceWorker.register(t, { scope: e });
  };
  o.readyState === "complete" ? s() : r.addEventListener("load", s);
}
function le(t, e) {
  if (typeof EventSource > "u") return;
  new EventSource(t).addEventListener("error", () => {
    e.location.reload();
  });
}
function de(t) {
  return t instanceof Error && t.message ? t.message : String(t);
}
async function ce(t = {}) {
  const e = t.doc ?? document, r = t.win ?? window;
  let o = null;
  try {
    const i = ne(e);
    i.loading && (o = new B({
      doc: e,
      win: r,
      manifest: i.loading,
      appSelector: i.app.selector
    })), i.pwa && (t.registerServiceWorker ?? ((a, n) => ae(a, n, r, e)))(i.pwa.sw_url, i.pwa.scope), i.dev_reload_url && (t.setupDevReload ?? ((a) => le(a, r)))(i.dev_reload_url);
    const s = await V({
      config: i.pyodide,
      ...i.app.sys_path_prepend !== void 0 ? { sysPathPrepend: i.app.sys_path_prepend } : {},
      ...t.resolvers !== void 0 ? { resolvers: t.resolvers } : {},
      ...t.importPyodideModule !== void 0 ? { importPyodideModule: t.importPyodideModule } : {},
      ...o ? {
        onStage: (l) => o?.setStage(l),
        onSub: (l) => o?.setSub(l)
      } : {}
    }), m = new oe({
      ...i.workers !== void 0 ? { workersManifest: i.workers } : {},
      defaultPyodide: i.pyodide,
      ...i.app.sys_path_prepend !== void 0 ? { defaultSysPathPrepend: i.app.sys_path_prepend } : {},
      ...t.workerFactory !== void 0 ? { workerFactory: t.workerFactory } : {},
      ...t.channelFactory !== void 0 ? { channelFactory: t.channelFactory } : {}
    });
    globalThis.__webcompy_host__ = {
      workerHost: m,
      loading: o,
      resourceVersion: i.resource_version,
      defineCustomElement: (l, a, n, p) => D(l, a, n, p, r.customElements)
    }, o?.setStage("app_start");
    const h = JSON.stringify(i.app.module), f = JSON.stringify(i.app.attr), u = JSON.stringify(i.app.selector), d = ["import importlib"];
    return i.app.profile && d.push("import time", "_wc_runtime_ready = time.perf_counter()"), d.push(
      `_wc_mod = importlib.import_module(${h})`,
      `_wc_app = getattr(_wc_mod, ${f})`
    ), i.app.profile && d.push(
      'if hasattr(_wc_app, "_profile_data"):',
      '    _wc_app._profile_data["runtime_ready"] = _wc_runtime_ready'
    ), d.push(
      'if hasattr(_wc_app, "run"):',
      `    _wc_app.run(selector=${u})`,
      "elif callable(_wc_app):",
      "    _wc_app()"
    ), await s.runPythonAsync(`${d.join(`
`)}
`), s;
  } catch (i) {
    const s = de(i);
    return console.error("WebComPy bootstrap failed:", i), o?.showError(s), null;
  }
}
typeof document < "u" && typeof window < "u" && document.getElementById("wc-manifest") !== null && ce();
export {
  ce as bootstrapMain,
  ne as parseWcManifest
};
