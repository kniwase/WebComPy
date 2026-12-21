function R(t, e, r, o, i = customElements) {
  const n = i.get(t);
  if (n !== void 0) {
    if (n.webcompyDefinitionKey === r)
      return n;
    throw new Error(`Custom element '${t}' is already defined with conflicting definition key`);
  }
  const p = [...e];
  class m extends HTMLElement {
    static observedAttributes = p;
    static webcompyDefinitionKey = r;
    dispatch(d, l, c, a) {
      const s = this.__webcompyBinding;
      if (s && typeof s.notify == "function") {
        d === 3 ? s.notify(d, l, c, a) : s.notify(d);
        return;
      }
      typeof o == "function" && (d === 3 ? o(d, l, c, a) : o(d));
    }
    connectedCallback() {
      this.dispatch(1);
    }
    disconnectedCallback() {
      this.dispatch(2);
    }
    attributeChangedCallback(d, l, c) {
      this.dispatch(3, d, l, c);
    }
  }
  return i.define(t, m), m;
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
}, x = 97;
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
    }, this.stageKeys = Object.keys(this.ceilings), this.ceiling = this.stagesEnabled ? this.ceilings.runtime_prepare ?? x : x, this.startTime = Date.now(), this.reducedMotion = typeof this.win.matchMedia == "function" && this.win.matchMedia("(prefers-reduced-motion: reduce)").matches, this.statusEl = this.queryChild("[data-wc-status]"), this.substatusEl = this.queryChild("[data-wc-substatus]"), this.barEl = this.queryChild("[data-wc-bar]"), this.timeoutEl = this.queryChild("[data-wc-timeout]"), this.reloadEl = this.queryChild("[data-wc-reload]"), this.onReloadClick = () => {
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
const N = /^([a-zA-Z][a-zA-Z0-9+.-]*):/;
function j(t) {
  return t.endsWith("/") ? t : `${t}/`;
}
function z(t) {
  const e = t.replace(/\\/g, "/"), r = e.lastIndexOf("/");
  return r <= 0 ? "/" : e.slice(0, r);
}
function H(t) {
  return (t.split(/[?#]/, 1)[0] ?? t).toLowerCase().endsWith(".zip");
}
function K(t) {
  return t === "*" || t === "/*" || t === "./*" ? "." : t.endsWith("/*") ? t.slice(0, -2) || "." : t;
}
async function J(t, e) {
  const o = N.exec(t)?.[1]?.toLowerCase();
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
  const { config: e, resolvers: r, onStage: o, onSub: i } = t, n = t.importPyodideModule ?? G, p = Object.entries(e.files ?? {});
  o?.("runtime_download");
  const m = {
    indexURL: j(e.index_url)
  };
  e.lockfile_url !== void 0 && (m.lockFileURL = e.lockfile_url);
  const [f, d] = await Promise.all([
    n(e.index_url).then((a) => a.loadPyodide(m)),
    Promise.all(
      p.map(async ([a, s]) => ({
        source: a,
        dest: s,
        buffer: await J(a, r)
      }))
    )
  ]);
  for (const a of d)
    if (H(a.source))
      f.unpackArchive(a.buffer, "zip", {
        extractDir: K(a.dest)
      });
    else {
      const s = z(a.dest);
      s && f.FS.mkdirTree(s), f.FS.writeFile(a.dest, new Uint8Array(a.buffer));
    }
  const l = e.packages ?? [];
  l.length > 0 && (o?.("packages"), await Z(f, l, i));
  const c = t.sysPathPrepend ?? [];
  if (c.length > 0) {
    const a = JSON.stringify(c);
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
function P(t) {
  if (typeof t != "object" || t === null || Array.isArray(t))
    return !1;
  const e = Object.getPrototypeOf(t);
  return e === Object.prototype || e === null;
}
function k(t) {
  if (Array.isArray(t))
    return t.map((e) => k(e));
  if (P(t)) {
    const e = {};
    for (const [r, o] of Object.entries(t))
      e[r] = k(o);
    return e;
  }
  return t;
}
function $(t, e) {
  const r = {};
  for (const [o, i] of Object.entries(t))
    r[o] = k(i);
  for (const [o, i] of Object.entries(e)) {
    if (i === void 0)
      continue;
    const n = r[o];
    P(n) && P(i) ? r[o] = $(n, i) : r[o] = k(i);
  }
  return r;
}
function X(...t) {
  let e = {};
  for (const r of t)
    r !== void 0 && (e = $(e, r));
  return e;
}
const Y = 3e4, Q = 12e4;
function b(t) {
  return typeof t == "object" && t !== null;
}
function ee(t, e) {
  const r = e.index_url, o = e.packages, i = e.files, n = "lockfile_url" in e || "lockFileURL" in e, p = "lockfile_url" in e ? e.lockfile_url : e.lockFileURL, m = e.js_modules, f = typeof r == "string" && r.length > 0 ? r : t.index_url;
  let d = t.packages;
  if (Array.isArray(o)) {
    const s = new Set(t.packages ?? []);
    for (const h of o)
      typeof h == "string" && h.length > 0 && s.add(h);
    d = Array.from(s);
  }
  let l = t.files;
  if (b(i)) {
    const s = { ...t.files ?? {} };
    for (const [h, u] of Object.entries(i))
      u === null ? delete s[h] : typeof u == "string" && (s[h] = u);
    l = s;
  }
  const c = n ? p === null ? void 0 : typeof p == "string" ? p : t.lockfile_url : t.lockfile_url;
  let a = t.js_modules;
  if (b(m)) {
    const s = { ...t.js_modules ?? {} };
    for (const [h, u] of Object.entries(m))
      u === null ? delete s[h] : typeof u == "string" && (s[h] = u);
    a = s;
  }
  return {
    index_url: f,
    ...c !== void 0 ? { lockfile_url: c } : {},
    ...d !== void 0 && d.length > 0 ? { packages: d } : {},
    ...l !== void 0 && Object.keys(l).length > 0 ? { files: l } : {},
    ...a !== void 0 && Object.keys(a).length > 0 ? { js_modules: a } : {}
  };
}
function W(t, e) {
  const r = e, o = typeof r.phase == "string" && r.phase ? `[${r.phase}] ` : "", i = typeof r.error == "string" && r.error ? r.error : "Worker runtime error";
  return new Error(`Worker '${t}' ${o}${i}`);
}
class te {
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
    const r = this.workersManifest?.entries?.[e.name], o = e.runtime ?? r?.runtime ?? "pyodide", i = e.role ?? r?.role ?? "compute", n = e.entry_url ?? r?.entry_url ?? this.workersManifest?.default_entry_url;
    if (!n)
      throw new Error(`No entry_url configured for worker '${e.name}'`);
    const p = X(r?.config, e.config), m = e.script_url ?? r?.script_url, f = e.entrypoint ?? r?.entrypoint, d = o === "pyodide" ? e.pyodide !== void 0 ? e.pyodide : this.defaultPyodide !== void 0 ? ee(this.defaultPyodide, p) : void 0 : void 0, l = o === "pyodide" ? e.sys_path_prepend ?? (e.pyodide === void 0 ? this.defaultSysPathPrepend : void 0) : void 0;
    if (o === "pyodide" && d === void 0)
      throw new Error(`No Pyodide configuration available for worker '${e.name}'`);
    const c = e.aliveTimeoutMs ?? this.defaultAliveTimeoutMs, a = e.readyTimeoutMs ?? this.defaultReadyTimeoutMs, s = this.workerFactory(n, { type: "module" }), h = this.channelFactory(), u = h.port1, M = h.port2;
    let T = !1, v = !1;
    const A = () => {
      try {
        u.onmessage = null, u.onmessageerror = null, u.close();
      } catch {
      }
      if (!T)
        try {
          M.close();
        } catch {
        }
      try {
        s.onmessage = null, s.onerror = null, s.onmessageerror = null, s.terminate();
      } catch {
      }
    };
    try {
      await new Promise((S, D) => {
        let C = !1, L = !1, w = null, E = null;
        const O = () => {
          w !== null && (clearTimeout(w), w = null), E !== null && (clearTimeout(E), E = null);
        }, F = () => {
          s.onmessage = null, s.onerror = null, s.onmessageerror = null, u.onmessage = null, u.onmessageerror = null;
        }, _ = (g) => {
          v || (v = !0, O(), F(), D(g));
        };
        s.onerror = (g) => {
          const y = g.message || "Unhandled worker error";
          _(new Error(`Worker '${e.name}' error: ${y}`));
        }, s.onmessageerror = () => {
          _(new Error(`Worker '${e.name}' message deserialization error`));
        }, u.onmessageerror = () => {
          _(new Error(`Worker '${e.name}' controlPort deserialization error`));
        }, u.onmessage = (g) => {
          const y = g.data;
          if (b(y)) {
            if (y.type === "__webcompy_ready__") {
              L || (L = !0, v = !0, O(), F(), S());
              return;
            }
            y.type === "wc_error" && _(W(e.name, y));
          }
        };
        const I = () => {
          const g = {
            type: "wc_worker_boot",
            role: i,
            name: e.name,
            ...d !== void 0 ? { pyodide: d } : {},
            ...l !== void 0 && l.length > 0 ? { sys_path_prepend: l } : {},
            ...m !== void 0 ? { script_url: m } : {},
            ...f !== void 0 ? { entrypoint: f } : {},
            ...Object.keys(p).length > 0 ? { config: p } : {}
          };
          s.postMessage(g, [M]), T = !0, typeof u.start == "function" && u.start(), E = setTimeout(() => {
            _(
              new Error(
                `Worker '${e.name}' ready handshake timed out after ${a}ms`
              )
            );
          }, a);
        };
        s.onmessage = (g) => {
          const y = g.data;
          if (b(y)) {
            if (y.type === "wc_worker_alive") {
              if (C) return;
              C = !0, w !== null && (clearTimeout(w), w = null), I();
              return;
            }
            y.type === "wc_error" && _(W(e.name, y));
          }
        }, w = setTimeout(() => {
          _(
            new Error(
              `Worker '${e.name}' alive watchdog timed out after ${c}ms`
            )
          );
        }, c);
      });
    } catch (S) {
      throw A(), S;
    }
    return {
      name: e.name,
      role: i,
      runtime: o,
      port: u,
      worker: s,
      terminate: A
    };
  }
}
function re(t) {
  return typeof t != "object" || t === null || !("v" in t) || t.v !== 2 || !("app" in t) || typeof t.app != "object" || t.app === null || !("selector" in t.app) || typeof t.app.selector != "string" || !("module" in t.app) || typeof t.app.module != "string" || !("attr" in t.app) || typeof t.app.attr != "string" || !("pyodide" in t) || typeof t.pyodide != "object" || t.pyodide === null ? !1 : "index_url" in t.pyodide && typeof t.pyodide.index_url == "string";
}
function ie(t = document) {
  const e = t.getElementById("wc-manifest");
  if (!e || !e.textContent)
    throw new Error("Missing <script id='wc-manifest'> manifest element");
  const r = JSON.parse(e.textContent);
  if (!re(r))
    throw new Error("Invalid WebComPy runtime manifest (expected v=2 with app and pyodide)");
  return r;
}
function oe(t, e, r, o) {
  const i = r.navigator;
  if (!("serviceWorker" in i) || !i.serviceWorker) return;
  const n = () => {
    i.serviceWorker.register(t, { scope: e });
  };
  o.readyState === "complete" ? n() : r.addEventListener("load", n);
}
function se(t, e) {
  if (typeof EventSource > "u") return;
  new EventSource(t).addEventListener("error", () => {
    e.location.reload();
  });
}
function ne(t) {
  return t instanceof Error && t.message ? t.message : String(t);
}
async function ae(t = {}) {
  const e = t.doc ?? document, r = t.win ?? window;
  let o = null;
  try {
    const i = ie(e);
    i.loading && (o = new B({
      doc: e,
      win: r,
      manifest: i.loading,
      appSelector: i.app.selector
    })), i.pwa && (t.registerServiceWorker ?? ((a, s) => oe(a, s, r, e)))(i.pwa.sw_url, i.pwa.scope), i.dev_reload_url && (t.setupDevReload ?? ((a) => se(a, r)))(i.dev_reload_url);
    const n = await V({
      config: i.pyodide,
      ...i.app.sys_path_prepend !== void 0 ? { sysPathPrepend: i.app.sys_path_prepend } : {},
      ...t.resolvers !== void 0 ? { resolvers: t.resolvers } : {},
      ...t.importPyodideModule !== void 0 ? { importPyodideModule: t.importPyodideModule } : {},
      ...o ? {
        onStage: (c) => o?.setStage(c),
        onSub: (c) => o?.setSub(c)
      } : {}
    }), p = new te({
      ...i.workers !== void 0 ? { workersManifest: i.workers } : {},
      defaultPyodide: i.pyodide,
      ...i.app.sys_path_prepend !== void 0 ? { defaultSysPathPrepend: i.app.sys_path_prepend } : {},
      ...t.workerFactory !== void 0 ? { workerFactory: t.workerFactory } : {},
      ...t.channelFactory !== void 0 ? { channelFactory: t.channelFactory } : {}
    });
    globalThis.__webcompy_host__ = {
      workerHost: p,
      loading: o,
      resourceVersion: i.resource_version,
      defineCustomElement: (c, a, s, h) => R(c, a, s, h, r.customElements)
    }, o?.setStage("app_start");
    const m = JSON.stringify(i.app.module), f = JSON.stringify(i.app.attr), d = JSON.stringify(i.app.selector), l = ["import importlib"];
    return i.app.profile && l.push("import time", "_wc_runtime_ready = time.perf_counter()"), l.push(
      `_wc_mod = importlib.import_module(${m})`,
      `_wc_app = getattr(_wc_mod, ${f})`
    ), i.app.profile && l.push(
      'if hasattr(_wc_app, "_profile_data"):',
      '    _wc_app._profile_data["runtime_ready"] = _wc_runtime_ready'
    ), l.push(
      'if hasattr(_wc_app, "run"):',
      `    _wc_app.run(selector=${d})`,
      "elif callable(_wc_app):",
      "    _wc_app()"
    ), await n.runPythonAsync(`${l.join(`
`)}
`), n;
  } catch (i) {
    const n = ne(i);
    return console.error("WebComPy bootstrap failed:", i), o?.showError(n), null;
  }
}
typeof document < "u" && typeof window < "u" && document.getElementById("wc-manifest") !== null && ae();
export {
  ae as bootstrapMain,
  ie as parseWcManifest
};
