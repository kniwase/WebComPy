function U(t, e, r, s, i = customElements) {
  const o = i.get(t);
  if (o !== void 0) {
    if (o.webcompyDefinitionKey === r)
      return o;
    throw new Error(`Custom element '${t}' is already defined with conflicting definition key`);
  }
  const g = [...e];
  class h extends HTMLElement {
    static observedAttributes = g;
    static webcompyDefinitionKey = r;
    dispatch(c, d, l, a) {
      const n = this.__webcompyBinding;
      if (n && typeof n.notify == "function") {
        c === 3 ? n.notify(c, d, l, a) : n.notify(c);
        return;
      }
      typeof s == "function" && (c === 3 ? s(c, d, l, a) : s(c));
    }
    connectedCallback() {
      this.dispatch(1);
    }
    disconnectedCallback() {
      this.dispatch(2);
    }
    attributeChangedCallback(c, d, l) {
      this.dispatch(3, c, d, l);
    }
  }
  return i.define(t, h), h;
}
const q = {
  runtime_prepare: "Preparing Python runtime…",
  runtime_download: "Downloading Python runtime…",
  packages: "Installing packages…",
  runtime_ready: "Runtime ready…",
  app_start: "Starting app…"
}, B = {
  runtime_prepare: 35,
  runtime_download: 60,
  packages: 85,
  runtime_ready: 93,
  app_start: 97
}, O = 97;
class N {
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
    const r = e.manifest, s = r?.selector ?? "#webcompy-loading", i = s.startsWith("#") ? this.doc.getElementById(s.slice(1)) : this.doc.querySelector(s);
    if (this.root = i instanceof HTMLElement ? i : null, this.stagesEnabled = r?.stages ?? !0, this.timeoutSeconds = r?.timeout_seconds ?? 0, this.appSelector = e.appSelector ?? "", this.interaction = r?.interaction ?? this.root?.getAttribute("data-wc-interaction") ?? "", this.messages = {
      ...q,
      ...r?.messages ?? {}
    }, this.ceilings = {
      ...B,
      ...r?.stage_ceilings ?? {}
    }, this.stageKeys = Object.keys(this.ceilings), this.ceiling = this.stagesEnabled ? this.ceilings.runtime_prepare ?? O : O, this.startTime = Date.now(), this.reducedMotion = typeof this.win.matchMedia == "function" && this.win.matchMedia("(prefers-reduced-motion: reduce)").matches, this.statusEl = this.queryChild("[data-wc-status]"), this.substatusEl = this.queryChild("[data-wc-substatus]"), this.barEl = this.queryChild("[data-wc-bar]"), this.timeoutEl = this.queryChild("[data-wc-timeout]"), this.reloadEl = this.queryChild("[data-wc-reload]"), this.onReloadClick = () => {
      this.win.location.reload();
    }, this.onDomContentLoaded = () => {
      this.applyMountState();
    }, !this.root)
      return;
    const o = this.root.getAttribute("data-wc-fade")?.trim();
    o ? this.root.style.setProperty("--wc-fade", `${o}ms`) : r?.fade_out_ms !== void 0 && this.root.style.setProperty("--wc-fade", `${r.fade_out_ms}ms`), this.timeoutEl && (this.timeoutEl.hidden = !0), this.reloadEl && this.reloadEl.addEventListener("click", this.onReloadClick), this.doc.readyState === "loading" ? this.doc.addEventListener("DOMContentLoaded", this.onDomContentLoaded) : this.applyMountState(), typeof MutationObserver < "u" && (this.observer = new MutationObserver(() => {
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
        const o = this.ceilings[i];
        o !== void 0 && this.setBar(o);
      }
    }
    const s = this.ceilings[e];
    s !== void 0 && (this.ceiling = s), this.showSub = e === "packages", this.statusEl && (this.statusEl.textContent = this.messages[e] ?? e);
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
const z = /^([a-zA-Z][a-zA-Z0-9+.-]*):/;
function R(t) {
  return t.endsWith("/") ? t : `${t}/`;
}
function H(t) {
  const e = t.replace(/\\/g, "/"), r = e.lastIndexOf("/");
  return r <= 0 ? "/" : e.slice(0, r);
}
function K(t) {
  const e = (t.split(/[?#]/, 1)[0] ?? t).toLowerCase();
  return e.endsWith(".zip") || e.endsWith(".whl");
}
function J(t) {
  return t === "*" || t === "/*" || t === "./*" ? "." : t.endsWith("/*") ? t.slice(0, -2) || "." : t;
}
async function G(t, e) {
  const s = z.exec(t)?.[1]?.toLowerCase();
  if (s && e && Object.prototype.hasOwnProperty.call(e, s)) {
    const o = e[s];
    if (o)
      return o(t);
  }
  const i = await fetch(t);
  if (!i.ok)
    throw new Error(`Failed to fetch asset '${t}': HTTP ${i.status}`);
  return i.arrayBuffer();
}
async function Z(t) {
  const e = `${R(t)}pyodide.mjs`, r = await import(
    /* @vite-ignore */
    e
  );
  if (typeof r != "object" || r === null || !("loadPyodide" in r) || typeof r.loadPyodide != "function")
    throw new Error(`Pyodide module '${e}' does not export loadPyodide()`);
  return { loadPyodide: r.loadPyodide };
}
async function V(t, e, r) {
  if (e.length === 0) return;
  try {
    await t.loadPackage(e);
    return;
  } catch {
  }
  const s = [];
  for (const i of e) {
    r?.(i);
    try {
      await t.loadPackage(i);
    } catch {
      s.push(i);
    }
  }
  if (s.length > 0) {
    await t.loadPackage("micropip");
    const i = t.pyimport("micropip");
    if (typeof i != "object" || i === null || !("install" in i) || typeof i.install != "function")
      throw new Error("micropip module does not provide an install() function");
    await i.install(s);
  }
}
async function X(t) {
  const { config: e, resolvers: r, onStage: s, onSub: i } = t, o = t.importPyodideModule ?? Z, g = Object.entries(e.files ?? {}), h = {
    indexURL: R(e.index_url)
  };
  e.lockfile_url !== void 0 && (h.lockFileURL = e.lockfile_url);
  const [f, c] = await Promise.all([
    o(e.index_url).then((a) => (s?.("runtime_download"), a.loadPyodide(h))),
    Promise.all(
      g.map(async ([a, n]) => ({
        source: a,
        dest: n,
        buffer: await G(a, r)
      }))
    )
  ]);
  for (const a of c)
    if (K(a.source))
      f.unpackArchive(a.buffer, "zip", {
        extractDir: J(a.dest)
      });
    else {
      const n = H(a.dest);
      n && f.FS.mkdirTree(n), f.FS.writeFile(a.dest, new Uint8Array(a.buffer));
    }
  const d = e.packages ?? [];
  d.length > 0 && (s?.("packages"), await V(f, d, i));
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
  return s?.("runtime_ready"), f;
}
function M(t) {
  if (typeof t != "object" || t === null || Array.isArray(t))
    return !1;
  const e = Object.getPrototypeOf(t);
  return e === Object.prototype || e === null;
}
function S(t) {
  if (Array.isArray(t))
    return t.map((e) => S(e));
  if (M(t)) {
    const e = {};
    for (const [r, s] of Object.entries(t))
      e[r] = S(s);
    return e;
  }
  return t;
}
function $(t, e) {
  const r = {};
  for (const [s, i] of Object.entries(t))
    r[s] = S(i);
  for (const [s, i] of Object.entries(e)) {
    if (i === void 0)
      continue;
    const o = r[s];
    M(o) && M(i) ? r[s] = $(o, i) : r[s] = S(i);
  }
  return r;
}
function Y(...t) {
  let e = {};
  for (const r of t)
    r !== void 0 && (e = $(e, r));
  return e;
}
const Q = 3e4, ee = 12e4;
function P(t) {
  return typeof t == "object" && t !== null;
}
function te(t) {
  let e = t.trim();
  return e.endsWith("pyodide.mjs") && (e = e.slice(0, -11)), !e || e.endsWith("/") ? e : `${e}/`;
}
function re(t, e) {
  if (e === null)
    return null;
  if (!Array.isArray(e))
    return e;
  const r = /* @__PURE__ */ new Set();
  if (Array.isArray(t))
    for (const s of t)
      typeof s == "string" && s.length > 0 && r.add(s);
  for (const s of e)
    typeof s == "string" && s.length > 0 && r.add(s);
  return Array.from(r);
}
function ie(t, e) {
  const r = Y(t, e);
  return e !== void 0 && ("packages" in e && e.packages !== void 0 && (r.packages = re(t?.packages, e.packages)), "lockFileURL" in e && !("lockfile_url" in e) ? (delete r.lockfile_url, r.lockFileURL = e.lockFileURL) : "lockfile_url" in e && !("lockFileURL" in e) && (delete r.lockFileURL, r.lockfile_url = e.lockfile_url), "interpreter" in e && !("index_url" in e) ? (delete r.index_url, r.interpreter = e.interpreter) : "index_url" in e && !("interpreter" in e) && (delete r.interpreter, r.index_url = e.index_url)), r;
}
function j(t, e) {
  const r = e.index_url, s = e.interpreter, i = e.packages, o = e.files, g = "lockfile_url" in e || "lockFileURL" in e, h = "lockfile_url" in e ? e.lockfile_url : e.lockFileURL, f = e.js_modules, c = typeof r == "string" && r.length > 0 ? r : typeof s == "string" && s.trim().length > 0 ? te(s) : t.index_url;
  let d = t.packages;
  if (i === null)
    d = void 0;
  else if (Array.isArray(i)) {
    const p = new Set(t.packages ?? []);
    for (const u of i)
      typeof u == "string" && u.length > 0 && p.add(u);
    d = Array.from(p);
  }
  let l = t.files;
  if (o === null)
    l = void 0;
  else if (P(o)) {
    const p = { ...t.files ?? {} };
    for (const [u, w] of Object.entries(o))
      w === null ? delete p[u] : typeof w == "string" && (p[u] = w);
    l = p;
  }
  const a = g ? h === null ? void 0 : typeof h == "string" ? h : t.lockfile_url : t.lockfile_url;
  let n = t.js_modules;
  if (f === null)
    n = void 0;
  else if (P(f)) {
    const p = { ...t.js_modules ?? {} };
    for (const [u, w] of Object.entries(f))
      w === null ? delete p[u] : typeof w == "string" && (p[u] = w);
    n = p;
  }
  return {
    index_url: c,
    ...a !== void 0 ? { lockfile_url: a } : {},
    ...d !== void 0 && d.length > 0 ? { packages: d } : {},
    ...l !== void 0 && Object.keys(l).length > 0 ? { files: l } : {},
    ...n !== void 0 && Object.keys(n).length > 0 ? { js_modules: n } : {}
  };
}
function se(t, e) {
  const r = new Set(e);
  return {
    index_url: t.index_url,
    ...t.lockfile_url !== void 0 ? { lockfile_url: t.lockfile_url } : {},
    ...t.packages !== void 0 && !r.has("packages") ? { packages: t.packages } : {},
    ...t.files !== void 0 && !r.has("files") ? { files: t.files } : {},
    ...t.js_modules !== void 0 && !r.has("js_modules") ? { js_modules: t.js_modules } : {}
  };
}
function W(t, e) {
  const r = e, s = typeof r.phase == "string" && r.phase ? `[${r.phase}] ` : "", i = typeof r.error == "string" && r.error ? r.error : "Worker runtime error";
  return new Error(`Worker '${t}' ${s}${i}`);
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
    this.workersManifest = e.workersManifest, this.defaultPyodide = e.defaultPyodide, this.defaultSysPathPrepend = e.defaultSysPathPrepend, this.workerFactory = e.workerFactory ?? ((r, s) => new Worker(r, s)), this.channelFactory = e.channelFactory ?? (() => new MessageChannel()), this.defaultAliveTimeoutMs = e.defaultAliveTimeoutMs ?? Q, this.defaultReadyTimeoutMs = e.defaultReadyTimeoutMs ?? ee;
  }
  async spawn(e) {
    const r = this.workersManifest?.entries?.[e.name], s = e.runtime ?? r?.runtime ?? "pyodide", i = e.role ?? r?.role ?? "compute", o = e.entry_url ?? r?.entry_url ?? this.workersManifest?.default_entry_url;
    if (!o)
      throw new Error(`No entry_url configured for worker '${e.name}'`);
    const g = ie(r?.config, e.config), h = e.script_url ?? r?.script_url, f = e.entrypoint ?? r?.entrypoint;
    if (s === "pyodide" && i !== "executor" && !h && !f)
      throw new Error(
        `Worker '${e.name}' requires either script_url or entrypoint for Pyodide compute workers`
      );
    let c;
    if (s === "pyodide") {
      if (e.pyodide !== void 0)
        c = e.pyodide;
      else if (this.defaultPyodide !== void 0) {
        let m = this.defaultPyodide;
        r?.config !== void 0 && (m = j(m, r.config)), e.reset_fields !== void 0 && e.reset_fields.length > 0 && (m = se(m, e.reset_fields)), e.config !== void 0 && (m = j(m, e.config)), c = m;
      }
    }
    const d = s === "pyodide" ? e.sys_path_prepend ?? (e.pyodide === void 0 ? this.defaultSysPathPrepend : void 0) : void 0;
    if (s === "pyodide" && c === void 0)
      throw new Error(`No Pyodide configuration available for worker '${e.name}'`);
    const l = e.aliveTimeoutMs ?? this.defaultAliveTimeoutMs, a = e.readyTimeoutMs ?? this.defaultReadyTimeoutMs, n = this.workerFactory(o, { type: "module" }), p = this.channelFactory(), u = p.port1, w = p.port2;
    let A = !1, v = !1;
    const T = () => {
      try {
        u.onmessage = null, u.onmessageerror = null, u.close();
      } catch {
      }
      if (!A)
        try {
          w.close();
        } catch {
        }
      try {
        n.onmessage = null, n.onerror = null, n.onmessageerror = null, n.terminate();
      } catch {
      }
    };
    try {
      await new Promise((m, I) => {
        let C = !1, L = !1, k = null, b = null;
        const F = () => {
          k !== null && (clearTimeout(k), k = null), b !== null && (clearTimeout(b), b = null);
        }, x = () => {
          n.onmessage = null, n.onerror = null, n.onmessageerror = null, u.onmessage = null, u.onmessageerror = null;
        }, E = (_) => {
          v || (v = !0, F(), x(), I(_));
        };
        n.onerror = (_) => {
          const y = _.message || "Unhandled worker error";
          E(new Error(`Worker '${e.name}' error: ${y}`));
        }, n.onmessageerror = () => {
          E(new Error(`Worker '${e.name}' message deserialization error`));
        }, u.onmessageerror = () => {
          E(new Error(`Worker '${e.name}' controlPort deserialization error`));
        }, u.onmessage = (_) => {
          const y = _.data;
          if (P(y)) {
            if (y.type === "__webcompy_ready__") {
              L || (L = !0, v = !0, F(), x(), m());
              return;
            }
            y.type === "wc_error" && E(W(e.name, y));
          }
        };
        const D = () => {
          const _ = {
            type: "wc_worker_boot",
            role: i,
            name: e.name,
            ...c !== void 0 ? { pyodide: c } : {},
            ...d !== void 0 && d.length > 0 ? { sys_path_prepend: d } : {},
            ...h !== void 0 ? { script_url: h } : {},
            ...f !== void 0 ? { entrypoint: f } : {},
            ...Object.keys(g).length > 0 ? { config: g } : {}
          };
          n.postMessage(_, [w]), A = !0, typeof u.start == "function" && u.start(), b = setTimeout(() => {
            E(
              new Error(
                `Worker '${e.name}' ready handshake timed out after ${a}ms`
              )
            );
          }, a);
        };
        n.onmessage = (_) => {
          const y = _.data;
          if (P(y)) {
            if (y.type === "wc_worker_alive") {
              if (C) return;
              C = !0, k !== null && (clearTimeout(k), k = null), D();
              return;
            }
            y.type === "wc_error" && E(W(e.name, y));
          }
        }, k = setTimeout(() => {
          E(
            new Error(
              `Worker '${e.name}' alive watchdog timed out after ${l}ms`
            )
          );
        }, l);
      });
    } catch (m) {
      throw T(), m;
    }
    return {
      name: e.name,
      role: i,
      runtime: s,
      port: u,
      worker: n,
      terminate: T
    };
  }
}
function ne(t) {
  return typeof t != "object" || t === null || !("v" in t) || t.v !== 2 || !("app" in t) || typeof t.app != "object" || t.app === null || !("selector" in t.app) || typeof t.app.selector != "string" || !("module" in t.app) || typeof t.app.module != "string" || !("attr" in t.app) || typeof t.app.attr != "string" || !("pyodide" in t) || typeof t.pyodide != "object" || t.pyodide === null ? !1 : "index_url" in t.pyodide && typeof t.pyodide.index_url == "string";
}
function ae(t = document) {
  const e = t.getElementById("wc-manifest");
  if (!e || !e.textContent)
    throw new Error("Missing <script id='wc-manifest'> manifest element");
  const r = JSON.parse(e.textContent);
  if (!ne(r))
    throw new Error("Invalid WebComPy runtime manifest (expected v=2 with app and pyodide)");
  return r;
}
function le(t, e, r, s) {
  const i = r.navigator;
  if (!("serviceWorker" in i) || !i.serviceWorker) return;
  const o = () => {
    i.serviceWorker.register(t, { scope: e });
  };
  s.readyState === "complete" ? o() : r.addEventListener("load", o);
}
function de(t, e) {
  if (typeof EventSource > "u") return;
  new EventSource(t).addEventListener("error", () => {
    e.location.reload();
  });
}
function ce(t) {
  return t instanceof Error && t.message ? t.message : String(t);
}
async function ue(t = {}) {
  const e = t.doc ?? document, r = t.win ?? window;
  let s = null;
  try {
    const i = ae(e);
    i.loading && (s = new N({
      doc: e,
      win: r,
      manifest: i.loading,
      appSelector: i.app.selector
    })), i.pwa && (t.registerServiceWorker ?? ((a, n) => le(a, n, r, e)))(i.pwa.sw_url, i.pwa.scope), i.dev_reload_url && (t.setupDevReload ?? ((a) => de(a, r)))(i.dev_reload_url);
    const o = await X({
      config: i.pyodide,
      ...i.app.sys_path_prepend !== void 0 ? { sysPathPrepend: i.app.sys_path_prepend } : {},
      ...t.resolvers !== void 0 ? { resolvers: t.resolvers } : {},
      ...t.importPyodideModule !== void 0 ? { importPyodideModule: t.importPyodideModule } : {},
      ...s ? {
        onStage: (l) => s?.setStage(l),
        onSub: (l) => s?.setSub(l)
      } : {}
    }), g = new oe({
      ...i.workers !== void 0 ? { workersManifest: i.workers } : {},
      defaultPyodide: i.pyodide,
      ...i.app.sys_path_prepend !== void 0 ? { defaultSysPathPrepend: i.app.sys_path_prepend } : {},
      ...t.workerFactory !== void 0 ? { workerFactory: t.workerFactory } : {},
      ...t.channelFactory !== void 0 ? { channelFactory: t.channelFactory } : {}
    });
    globalThis.__webcompy_host__ = {
      workerHost: g,
      loading: s,
      resourceVersion: i.resource_version,
      defineCustomElement: (l, a, n, p) => U(l, a, n, p, r.customElements)
    }, s?.setStage("app_start");
    const h = JSON.stringify(i.app.module), f = JSON.stringify(i.app.attr), c = JSON.stringify(i.app.selector), d = ["import importlib"];
    return i.app.profile && d.push("import time", "_wc_runtime_ready = time.perf_counter()"), d.push(
      `_wc_mod = importlib.import_module(${h})`,
      `_wc_app = getattr(_wc_mod, ${f})`
    ), i.app.profile && d.push(
      'if hasattr(_wc_app, "_profile_data"):',
      '    _wc_app._profile_data["runtime_ready"] = _wc_runtime_ready'
    ), d.push(
      'if hasattr(_wc_app, "run"):',
      `    _wc_app.run(selector=${c})`,
      "elif callable(_wc_app):",
      "    _wc_app()"
    ), await o.runPythonAsync(`${d.join(`
`)}
`), o;
  } catch (i) {
    const o = ce(i);
    return console.error("WebComPy bootstrap failed:", i), s?.showError(o), null;
  }
}
typeof document < "u" && typeof window < "u" && document.getElementById("wc-manifest") !== null && ue();
export {
  ue as bootstrapMain,
  ae as parseWcManifest
};
