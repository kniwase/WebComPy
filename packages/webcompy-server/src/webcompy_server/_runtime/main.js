function R(t, e, r, o, i = customElements) {
  const n = i.get(t);
  if (n !== void 0) {
    if (n.webcompyDefinitionKey === r)
      return n;
    throw new Error(`Custom element '${t}' is already defined with conflicting definition key`);
  }
  const h = [...e];
  class u extends HTMLElement {
    static observedAttributes = h;
    static webcompyDefinitionKey = r;
    dispatch(c, a, l, s) {
      const d = this.__webcompyBinding;
      if (d && typeof d.notify == "function") {
        c === 3 ? d.notify(c, a, l, s) : d.notify(c);
        return;
      }
      typeof o == "function" && (c === 3 ? o(c, a, l, s) : o(c));
    }
    connectedCallback() {
      this.dispatch(1);
    }
    disconnectedCallback() {
      this.dispatch(2);
    }
    attributeChangedCallback(c, a, l) {
      this.dispatch(3, c, a, l);
    }
  }
  return i.define(t, u), u;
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
}, W = 97;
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
    }, this.stageKeys = Object.keys(this.ceilings), this.ceiling = this.stagesEnabled ? this.ceilings.runtime_prepare ?? W : W, this.startTime = Date.now(), this.reducedMotion = typeof this.win.matchMedia == "function" && this.win.matchMedia("(prefers-reduced-motion: reduce)").matches, this.statusEl = this.queryChild("[data-wc-status]"), this.substatusEl = this.queryChild("[data-wc-substatus]"), this.barEl = this.queryChild("[data-wc-bar]"), this.timeoutEl = this.queryChild("[data-wc-timeout]"), this.reloadEl = this.queryChild("[data-wc-reload]"), this.onReloadClick = () => {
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
function $(t) {
  return t.endsWith("/") ? t : `${t}/`;
}
function z(t) {
  const e = t.replace(/\\/g, "/"), r = e.lastIndexOf("/");
  return r <= 0 ? "/" : e.slice(0, r);
}
function H(t) {
  return (t.split(/[?#]/, 1)[0] ?? t).toLowerCase().endsWith(".zip");
}
function J(t) {
  return t === "*" || t === "/*" || t === "./*" ? "." : t.endsWith("/*") ? t.slice(0, -2) || "." : t;
}
async function K(t, e) {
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
  const e = `${$(t)}pyodide.mjs`, r = await import(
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
  const { config: e, resolvers: r, onStage: o, onSub: i } = t, n = t.importPyodideModule ?? G, h = Object.entries(e.files ?? {});
  o?.("runtime_download");
  const u = {
    indexURL: $(e.index_url)
  };
  e.lockfile_url !== void 0 && (u.lockFileURL = e.lockfile_url);
  const [f, c] = await Promise.all([
    n(e.index_url).then((s) => s.loadPyodide(u)),
    Promise.all(
      h.map(async ([s, d]) => ({
        source: s,
        dest: d,
        buffer: await K(s, r)
      }))
    )
  ]);
  for (const s of c)
    if (H(s.source))
      f.unpackArchive(s.buffer, "zip", {
        extractDir: J(s.dest)
      });
    else {
      const d = z(s.dest);
      d && f.FS.mkdirTree(d), f.FS.writeFile(s.dest, new Uint8Array(s.buffer));
    }
  const a = e.packages ?? [];
  a.length > 0 && (o?.("packages"), await Z(f, a, i));
  const l = t.sysPathPrepend ?? [];
  if (l.length > 0) {
    const s = JSON.stringify(l);
    await f.runPythonAsync(
      `import sys
for _p in reversed(${s}):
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
function b(t) {
  if (Array.isArray(t))
    return t.map((e) => b(e));
  if (P(t)) {
    const e = {};
    for (const [r, o] of Object.entries(t))
      e[r] = b(o);
    return e;
  }
  return t;
}
function x(t, e) {
  const r = {};
  for (const [o, i] of Object.entries(t))
    r[o] = b(i);
  for (const [o, i] of Object.entries(e)) {
    if (i === void 0)
      continue;
    const n = r[o];
    P(n) && P(i) ? r[o] = x(n, i) : r[o] = b(i);
  }
  return r;
}
function X(...t) {
  let e = {};
  for (const r of t)
    r !== void 0 && (e = x(e, r));
  return e;
}
const Y = 3e4, Q = 12e4;
function k(t) {
  return typeof t == "object" && t !== null;
}
function ee(t, e) {
  const r = e.packages, o = e.files, i = e.lockfile_url ?? e.lockFileURL, n = e.js_modules;
  let h = t.packages;
  if (Array.isArray(r)) {
    const a = new Set(t.packages ?? []);
    for (const l of r)
      typeof l == "string" && l.length > 0 && a.add(l);
    h = Array.from(a);
  }
  let u = t.files;
  if (k(o)) {
    const a = { ...t.files ?? {} };
    for (const [l, s] of Object.entries(o))
      s === null ? delete a[l] : typeof s == "string" && (a[l] = s);
    u = a;
  }
  const f = typeof i == "string" ? i : t.lockfile_url;
  let c = t.js_modules;
  if (k(n)) {
    const a = { ...t.js_modules ?? {} };
    for (const [l, s] of Object.entries(n))
      s === null ? delete a[l] : typeof s == "string" && (a[l] = s);
    c = a;
  }
  return {
    index_url: t.index_url,
    ...f !== void 0 ? { lockfile_url: f } : {},
    ...h !== void 0 && h.length > 0 ? { packages: h } : {},
    ...u !== void 0 && Object.keys(u).length > 0 ? { files: u } : {},
    ...c !== void 0 && Object.keys(c).length > 0 ? { js_modules: c } : {}
  };
}
function j(t, e) {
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
    const h = X(r?.config, e.config), u = e.script_url ?? r?.script_url, f = e.entrypoint ?? r?.entrypoint, c = o === "pyodide" ? e.pyodide !== void 0 ? e.pyodide : this.defaultPyodide !== void 0 ? ee(this.defaultPyodide, h) : void 0 : void 0, a = o === "pyodide" ? e.sys_path_prepend ?? (e.pyodide === void 0 ? this.defaultSysPathPrepend : void 0) : void 0;
    if (o === "pyodide" && c === void 0)
      throw new Error(`No Pyodide configuration available for worker '${e.name}'`);
    const l = e.aliveTimeoutMs ?? this.defaultAliveTimeoutMs, s = e.readyTimeoutMs ?? this.defaultReadyTimeoutMs, d = this.workerFactory(n, { type: "module" }), _ = this.channelFactory(), m = _.port1, M = _.port2;
    let T = !1, v = !1;
    const A = () => {
      try {
        m.onmessage = null, m.onmessageerror = null, m.close();
      } catch {
      }
      if (!T)
        try {
          M.close();
        } catch {
        }
      try {
        d.onmessage = null, d.onerror = null, d.onmessageerror = null, d.terminate();
      } catch {
      }
    };
    try {
      await new Promise((S, D) => {
        let C = !1, L = !1, g = null, E = null;
        const O = () => {
          g !== null && (clearTimeout(g), g = null), E !== null && (clearTimeout(E), E = null);
        }, F = () => {
          d.onmessage = null, d.onerror = null, d.onmessageerror = null, m.onmessage = null, m.onmessageerror = null;
        }, w = (y) => {
          v || (v = !0, O(), F(), D(y));
        };
        d.onerror = (y) => {
          const p = y.message || "Unhandled worker error";
          w(new Error(`Worker '${e.name}' error: ${p}`));
        }, d.onmessageerror = () => {
          w(new Error(`Worker '${e.name}' message deserialization error`));
        }, m.onmessageerror = () => {
          w(new Error(`Worker '${e.name}' controlPort deserialization error`));
        }, m.onmessage = (y) => {
          const p = y.data;
          if (k(p)) {
            if (p.type === "__webcompy_ready__") {
              L || (L = !0, v = !0, O(), F(), S());
              return;
            }
            p.type === "wc_error" && w(j(e.name, p));
          }
        };
        const I = () => {
          const y = {
            type: "wc_worker_boot",
            role: i,
            name: e.name,
            ...c !== void 0 ? { pyodide: c } : {},
            ...a !== void 0 && a.length > 0 ? { sys_path_prepend: a } : {},
            ...u !== void 0 ? { script_url: u } : {},
            ...f !== void 0 ? { entrypoint: f } : {},
            ...Object.keys(h).length > 0 ? { config: h } : {}
          };
          d.postMessage(y, [M]), T = !0, typeof m.start == "function" && m.start(), E = setTimeout(() => {
            w(
              new Error(
                `Worker '${e.name}' ready handshake timed out after ${s}ms`
              )
            );
          }, s);
        };
        d.onmessage = (y) => {
          const p = y.data;
          if (k(p)) {
            if (p.type === "wc_worker_alive") {
              if (C) return;
              C = !0, g !== null && (clearTimeout(g), g = null), I();
              return;
            }
            p.type === "wc_error" && w(j(e.name, p));
          }
        }, g = setTimeout(() => {
          w(
            new Error(
              `Worker '${e.name}' alive watchdog timed out after ${l}ms`
            )
          );
        }, l);
      });
    } catch (S) {
      throw A(), S;
    }
    return {
      name: e.name,
      role: i,
      runtime: o,
      port: m,
      worker: d,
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
    })), i.pwa && (t.registerServiceWorker ?? ((s, d) => oe(s, d, r, e)))(i.pwa.sw_url, i.pwa.scope), i.dev_reload_url && (t.setupDevReload ?? ((s) => se(s, r)))(i.dev_reload_url);
    const n = await V({
      config: i.pyodide,
      ...i.app.sys_path_prepend !== void 0 ? { sysPathPrepend: i.app.sys_path_prepend } : {},
      ...t.resolvers !== void 0 ? { resolvers: t.resolvers } : {},
      ...t.importPyodideModule !== void 0 ? { importPyodideModule: t.importPyodideModule } : {},
      ...o ? {
        onStage: (l) => o?.setStage(l),
        onSub: (l) => o?.setSub(l)
      } : {}
    }), h = new te({
      ...i.workers !== void 0 ? { workersManifest: i.workers } : {},
      defaultPyodide: i.pyodide,
      ...i.app.sys_path_prepend !== void 0 ? { defaultSysPathPrepend: i.app.sys_path_prepend } : {},
      ...t.workerFactory !== void 0 ? { workerFactory: t.workerFactory } : {},
      ...t.channelFactory !== void 0 ? { channelFactory: t.channelFactory } : {}
    });
    globalThis.__webcompy_host__ = {
      workerHost: h,
      loading: o,
      resourceVersion: i.resource_version,
      defineCustomElement: (l, s, d, _) => R(l, s, d, _, r.customElements)
    }, o?.setStage("app_start");
    const u = JSON.stringify(i.app.module), f = JSON.stringify(i.app.attr), c = JSON.stringify(i.app.selector), a = ["import importlib"];
    return i.app.profile && a.push("import time", "_wc_runtime_ready = time.perf_counter()"), a.push(
      `_wc_mod = importlib.import_module(${u})`,
      `_wc_app = getattr(_wc_mod, ${f})`
    ), i.app.profile && a.push(
      'if hasattr(_wc_app, "_profile_data"):',
      '    _wc_app._profile_data["runtime_ready"] = _wc_runtime_ready'
    ), a.push(
      'if hasattr(_wc_app, "run"):',
      `    _wc_app.run(selector=${c})`,
      "elif callable(_wc_app):",
      "    _wc_app()"
    ), await n.runPythonAsync(`${a.join(`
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
