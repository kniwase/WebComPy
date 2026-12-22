function z(t, e, r, n, i = customElements) {
  const s = i.get(t);
  if (s !== void 0) {
    if (s.webcompyDefinitionKey === r)
      return s;
    throw new Error(`Custom element '${t}' is already defined with conflicting definition key`);
  }
  const m = [...e];
  class l extends HTMLElement {
    static observedAttributes = m;
    static webcompyDefinitionKey = r;
    dispatch(h, d, a, o) {
      const c = this.__webcompyBinding;
      if (c && typeof c.notify == "function") {
        h === 3 ? c.notify(h, d, a, o) : c.notify(h);
        return;
      }
      typeof n == "function" && (h === 3 ? n(h, d, a, o) : n(h));
    }
    connectedCallback() {
      this.dispatch(1);
    }
    disconnectedCallback() {
      this.dispatch(2);
    }
    attributeChangedCallback(h, d, a) {
      this.dispatch(3, h, d, a);
    }
  }
  return i.define(t, l), l;
}
const N = {
  runtime_prepare: "Preparing Python runtime…",
  runtime_download: "Downloading Python runtime…",
  packages: "Installing packages…",
  runtime_ready: "Runtime ready…",
  app_start: "Starting app…"
}, H = {
  runtime_prepare: 35,
  runtime_download: 60,
  packages: 85,
  runtime_ready: 93,
  app_start: 97
}, R = 97;
class K {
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
    const r = e.manifest, n = r?.selector ?? "#webcompy-loading", i = n.startsWith("#") ? this.doc.getElementById(n.slice(1)) : this.doc.querySelector(n);
    if (this.root = i instanceof HTMLElement ? i : null, this.stagesEnabled = r?.stages ?? !0, this.timeoutSeconds = r?.timeout_seconds ?? 0, this.appSelector = e.appSelector ?? "", this.interaction = r?.interaction ?? this.root?.getAttribute("data-wc-interaction") ?? "", this.messages = {
      ...N,
      ...r?.messages ?? {}
    }, this.ceilings = {
      ...H,
      ...r?.stage_ceilings ?? {}
    }, this.stageKeys = Object.keys(this.ceilings), this.ceiling = this.stagesEnabled ? this.ceilings.runtime_prepare ?? R : R, this.startTime = Date.now(), this.reducedMotion = typeof this.win.matchMedia == "function" && this.win.matchMedia("(prefers-reduced-motion: reduce)").matches, this.statusEl = this.queryChild("[data-wc-status]"), this.substatusEl = this.queryChild("[data-wc-substatus]"), this.barEl = this.queryChild("[data-wc-bar]"), this.timeoutEl = this.queryChild("[data-wc-timeout]"), this.reloadEl = this.queryChild("[data-wc-reload]"), this.onReloadClick = () => {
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
    const n = this.ceilings[e];
    n !== void 0 && (this.ceiling = n), this.showSub = e === "packages", this.statusEl && (this.statusEl.textContent = this.messages[e] ?? e);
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
const J = /^([a-zA-Z][a-zA-Z0-9+.-]*):/;
function $(t) {
  return t.endsWith("/") ? t : `${t}/`;
}
function G(t) {
  const e = t.replace(/\\/g, "/"), r = e.lastIndexOf("/");
  return r <= 0 ? "/" : e.slice(0, r);
}
function Z(t) {
  if (t.byteLength < 4) return !1;
  const e = new Uint8Array(t, 0, 4);
  return e[0] === 80 && e[1] === 75 && (e[2] === 3 && e[3] === 4 || e[2] === 5 && e[3] === 6);
}
function V(t, e) {
  if (t.startsWith("inline:")) {
    const n = t.slice(7), i = n.indexOf(";base64,"), s = (i >= 0 ? n.slice(0, i) : n.split(",", 1)[0] ?? "").trim().toLowerCase();
    return !!(s.endsWith(".zip") || s.endsWith(".whl") || e !== void 0 && Z(e));
  }
  const r = (t.split(/[?#]/, 1)[0] ?? t).toLowerCase();
  return r.endsWith(".zip") || r.endsWith(".whl");
}
function X(t) {
  if (!t.startsWith("inline:"))
    throw new Error(`Invalid inline asset URI: '${t}'`);
  const e = t.slice(7), r = ";base64,", n = e.indexOf(r);
  let i;
  if (n >= 0)
    i = e.slice(n + r.length);
  else {
    const l = e.indexOf(",");
    i = l >= 0 ? e.slice(l + 1) : e;
  }
  const s = atob(i.trim()), m = new Uint8Array(s.length);
  for (let l = 0; l < s.length; l += 1)
    m[l] = s.charCodeAt(l);
  return m.buffer;
}
function Y(t) {
  return t === "*" || t === "/*" || t === "./*" ? "." : t.endsWith("/*") ? t.slice(0, -2) || "." : t;
}
async function Q(t, e) {
  const n = J.exec(t)?.[1]?.toLowerCase();
  if (n && e && Object.prototype.hasOwnProperty.call(e, n)) {
    const s = e[n];
    if (s)
      return s(t);
  }
  if (n === "inline")
    return X(t);
  const i = await fetch(t);
  if (!i.ok)
    throw new Error(`Failed to fetch asset '${t}': HTTP ${i.status}`);
  return i.arrayBuffer();
}
async function ee(t) {
  const e = `${$(t)}pyodide.mjs`, r = await import(
    /* @vite-ignore */
    e
  );
  if (typeof r != "object" || r === null || !("loadPyodide" in r) || typeof r.loadPyodide != "function")
    throw new Error(`Pyodide module '${e}' does not export loadPyodide()`);
  return { loadPyodide: r.loadPyodide };
}
async function te(t, e, r) {
  if (e.length === 0) return;
  try {
    await t.loadPackage(e);
    return;
  } catch {
  }
  const n = [];
  for (const i of e) {
    r?.(i);
    try {
      await t.loadPackage(i);
    } catch {
      n.push(i);
    }
  }
  if (n.length > 0) {
    await t.loadPackage("micropip");
    const i = t.pyimport("micropip");
    if (typeof i != "object" || i === null || !("install" in i) || typeof i.install != "function")
      throw new Error("micropip module does not provide an install() function");
    await i.install(n);
  }
}
async function re(t) {
  const { config: e, resolvers: r, onStage: n, onSub: i } = t, s = t.importPyodideModule ?? ee, m = Object.entries(e.files ?? {}), l = {
    indexURL: $(e.index_url)
  };
  e.lockfile_url !== void 0 && (l.lockFileURL = e.lockfile_url);
  const [f, h] = await Promise.all([
    s(e.index_url).then((o) => (n?.("runtime_download"), o.loadPyodide(l))),
    Promise.all(
      m.map(async ([o, c]) => ({
        source: o,
        dest: c,
        buffer: await Q(o, r)
      }))
    )
  ]);
  for (const o of h)
    if (V(o.source, o.buffer))
      f.unpackArchive(o.buffer, "zip", {
        extractDir: Y(o.dest)
      });
    else {
      const c = G(o.dest);
      c && f.FS.mkdirTree(c), f.FS.writeFile(o.dest, new Uint8Array(o.buffer));
    }
  const d = e.packages ?? [];
  d.length > 0 && (n?.("packages"), await te(f, d, i));
  const a = t.sysPathPrepend ?? [];
  if (a.length > 0) {
    const o = JSON.stringify(a);
    await f.runPythonAsync(
      `import sys
for _p in reversed(${o}):
    if _p not in sys.path:
        sys.path.insert(0, _p)
`
    );
  }
  return n?.("runtime_ready"), f;
}
function A(t) {
  if (typeof t != "object" || t === null || Array.isArray(t))
    return !1;
  const e = Object.getPrototypeOf(t);
  return e === Object.prototype || e === null;
}
function v(t) {
  if (Array.isArray(t))
    return t.map((e) => v(e));
  if (A(t)) {
    const e = {};
    for (const [r, n] of Object.entries(t))
      e[r] = v(n);
    return e;
  }
  return t;
}
function D(t, e) {
  const r = {};
  for (const [n, i] of Object.entries(t))
    r[n] = v(i);
  for (const [n, i] of Object.entries(e)) {
    if (i === void 0)
      continue;
    const s = r[n];
    A(s) && A(i) ? r[n] = D(s, i) : r[n] = v(i);
  }
  return r;
}
function ie(...t) {
  let e = {};
  for (const r of t)
    r !== void 0 && (e = D(e, r));
  return e;
}
const ne = 3e4, se = 12e4;
function P(t) {
  return typeof t == "object" && t !== null;
}
function oe(t) {
  let e = t.trim();
  return e.endsWith("pyodide.mjs") && (e = e.slice(0, -11)), !e || e.endsWith("/") ? e : `${e}/`;
}
function ae(t, e) {
  if (e === null)
    return null;
  if (!Array.isArray(e))
    return e;
  const r = /* @__PURE__ */ new Set();
  if (Array.isArray(t))
    for (const n of t)
      typeof n == "string" && n.length > 0 && r.add(n);
  for (const n of e)
    typeof n == "string" && n.length > 0 && r.add(n);
  return Array.from(r);
}
function le(t, e) {
  const r = ie(t, e);
  return e !== void 0 && ("packages" in e && e.packages !== void 0 && (r.packages = ae(t?.packages, e.packages)), "lockFileURL" in e && !("lockfile_url" in e) ? (delete r.lockfile_url, r.lockFileURL = e.lockFileURL) : "lockfile_url" in e && !("lockFileURL" in e) && (delete r.lockFileURL, r.lockfile_url = e.lockfile_url), "interpreter" in e && !("index_url" in e) ? (delete r.index_url, r.interpreter = e.interpreter) : "index_url" in e && !("interpreter" in e) && (delete r.interpreter, r.index_url = e.index_url)), r;
}
function I(t, e) {
  const r = e.index_url, n = e.interpreter, i = e.packages, s = e.files, m = "lockfile_url" in e || "lockFileURL" in e, l = "lockfile_url" in e ? e.lockfile_url : e.lockFileURL, f = e.js_modules, h = typeof r == "string" && r.length > 0 ? r : typeof n == "string" && n.trim().length > 0 ? oe(n) : t.index_url;
  let d = t.packages;
  if (i === null)
    d = void 0;
  else if (Array.isArray(i)) {
    const p = new Set(t.packages ?? []);
    for (const g of i)
      typeof g == "string" && g.length > 0 && p.add(g);
    d = Array.from(p);
  }
  let a = t.files;
  if (s === null)
    a = void 0;
  else if (P(s)) {
    const p = { ...t.files ?? {} };
    for (const [g, u] of Object.entries(s))
      u === null ? delete p[g] : typeof u == "string" && (p[g] = u);
    a = p;
  }
  const o = m ? l === null ? void 0 : typeof l == "string" ? l : t.lockfile_url : t.lockfile_url;
  let c = t.js_modules;
  if (f === null)
    c = void 0;
  else if (P(f)) {
    const p = { ...t.js_modules ?? {} };
    for (const [g, u] of Object.entries(f))
      u === null ? delete p[g] : typeof u == "string" && (p[g] = u);
    c = p;
  }
  return {
    index_url: h,
    ...o !== void 0 ? { lockfile_url: o } : {},
    ...d !== void 0 && d.length > 0 ? { packages: d } : {},
    ...a !== void 0 && Object.keys(a).length > 0 ? { files: a } : {},
    ...c !== void 0 && Object.keys(c).length > 0 ? { js_modules: c } : {}
  };
}
function de(t, e) {
  const r = new Set(e);
  return {
    index_url: t.index_url,
    ...t.lockfile_url !== void 0 ? { lockfile_url: t.lockfile_url } : {},
    ...t.packages !== void 0 && !r.has("packages") ? { packages: t.packages } : {},
    ...t.files !== void 0 && !r.has("files") ? { files: t.files } : {},
    ...t.js_modules !== void 0 && !r.has("js_modules") ? { js_modules: t.js_modules } : {}
  };
}
function U(t, e) {
  const r = e, n = typeof r.phase == "string" && r.phase ? `[${r.phase}] ` : "", i = typeof r.error == "string" && r.error ? r.error : "Worker runtime error";
  return new Error(`Worker '${t}' ${n}${i}`);
}
class ce {
  workersManifest;
  defaultPyodide;
  defaultSysPathPrepend;
  workerFactory;
  channelFactory;
  defaultAliveTimeoutMs;
  defaultReadyTimeoutMs;
  constructor(e = {}) {
    this.workersManifest = e.workersManifest, this.defaultPyodide = e.defaultPyodide, this.defaultSysPathPrepend = e.defaultSysPathPrepend, this.workerFactory = e.workerFactory ?? ((r, n) => new Worker(r, n)), this.channelFactory = e.channelFactory ?? (() => new MessageChannel()), this.defaultAliveTimeoutMs = e.defaultAliveTimeoutMs ?? ne, this.defaultReadyTimeoutMs = e.defaultReadyTimeoutMs ?? se;
  }
  async spawn(e) {
    const r = this.workersManifest?.entries?.[e.name], n = e.runtime ?? r?.runtime ?? "pyodide", i = e.role ?? r?.role ?? "compute", s = e.entry_url ?? r?.entry_url ?? this.workersManifest?.default_entry_url, m = this.workersManifest?.inline_entry_code;
    let l = s, f = null;
    if (!l)
      if (typeof m == "string" && m.length > 0) {
        const y = new Blob([m], { type: "text/javascript" });
        f = URL.createObjectURL(y), l = f;
      } else
        throw new Error(`No entry_url configured for worker '${e.name}'`);
    const h = le(r?.config, e.config), d = e.script_url ?? r?.script_url, a = e.entrypoint ?? r?.entrypoint;
    if (n === "pyodide" && i !== "executor" && !d && !a)
      throw new Error(
        `Worker '${e.name}' requires either script_url or entrypoint for Pyodide compute workers`
      );
    let o;
    if (n === "pyodide") {
      if (e.pyodide !== void 0)
        o = e.pyodide;
      else if (this.defaultPyodide !== void 0) {
        let y = this.defaultPyodide;
        r?.config !== void 0 && (y = I(y, r.config)), e.reset_fields !== void 0 && e.reset_fields.length > 0 && (y = de(y, e.reset_fields)), e.config !== void 0 && (y = I(y, e.config)), o = y;
      }
    }
    const c = n === "pyodide" ? e.sys_path_prepend ?? (e.pyodide === void 0 ? this.defaultSysPathPrepend : void 0) : void 0;
    if (n === "pyodide" && o === void 0)
      throw new Error(`No Pyodide configuration available for worker '${e.name}'`);
    const p = e.aliveTimeoutMs ?? this.defaultAliveTimeoutMs, g = e.readyTimeoutMs ?? this.defaultReadyTimeoutMs, u = this.workerFactory(l, { type: "module" }), L = this.channelFactory(), _ = L.port1, C = L.port2;
    let T = !1, M = !1;
    const x = () => {
      if (f !== null) {
        try {
          URL.revokeObjectURL(f);
        } catch {
        }
        f = null;
      }
      try {
        _.onmessage = null, _.onmessageerror = null, _.close();
      } catch {
      }
      if (!T)
        try {
          C.close();
        } catch {
        }
      try {
        u.onmessage = null, u.onerror = null, u.onmessageerror = null, u.terminate();
      } catch {
      }
    };
    try {
      await new Promise((y, q) => {
        let F = !1, O = !1, E = null, S = null;
        const W = () => {
          E !== null && (clearTimeout(E), E = null), S !== null && (clearTimeout(S), S = null);
        }, j = () => {
          u.onmessage = null, u.onerror = null, u.onmessageerror = null, _.onmessage = null, _.onmessageerror = null;
        }, b = (k) => {
          M || (M = !0, W(), j(), q(k));
        };
        u.onerror = (k) => {
          const w = k.message || "Unhandled worker error";
          b(new Error(`Worker '${e.name}' error: ${w}`));
        }, u.onmessageerror = () => {
          b(new Error(`Worker '${e.name}' message deserialization error`));
        }, _.onmessageerror = () => {
          b(new Error(`Worker '${e.name}' controlPort deserialization error`));
        }, _.onmessage = (k) => {
          const w = k.data;
          if (P(w)) {
            if (w.type === "__webcompy_ready__") {
              O || (O = !0, M = !0, W(), j(), y());
              return;
            }
            w.type === "wc_error" && b(U(e.name, w));
          }
        };
        const B = () => {
          const k = {
            type: "wc_worker_boot",
            role: i,
            name: e.name,
            ...o !== void 0 ? { pyodide: o } : {},
            ...c !== void 0 && c.length > 0 ? { sys_path_prepend: c } : {},
            ...d !== void 0 ? { script_url: d } : {},
            ...a !== void 0 ? { entrypoint: a } : {},
            ...Object.keys(h).length > 0 ? { config: h } : {}
          };
          u.postMessage(k, [C]), T = !0, typeof _.start == "function" && _.start(), S = setTimeout(() => {
            b(
              new Error(
                `Worker '${e.name}' ready handshake timed out after ${g}ms`
              )
            );
          }, g);
        };
        u.onmessage = (k) => {
          const w = k.data;
          if (P(w)) {
            if (w.type === "wc_worker_alive") {
              if (F) return;
              F = !0, E !== null && (clearTimeout(E), E = null), B();
              return;
            }
            w.type === "wc_error" && b(U(e.name, w));
          }
        }, E = setTimeout(() => {
          b(
            new Error(
              `Worker '${e.name}' alive watchdog timed out after ${p}ms`
            )
          );
        }, p);
      });
    } catch (y) {
      throw x(), y;
    }
    return {
      name: e.name,
      role: i,
      runtime: n,
      port: _,
      worker: u,
      terminate: x
    };
  }
}
function ue(t) {
  return typeof t != "object" || t === null || !("v" in t) || t.v !== 2 || !("app" in t) || typeof t.app != "object" || t.app === null || !("selector" in t.app) || typeof t.app.selector != "string" || !("module" in t.app) || typeof t.app.module != "string" || !("attr" in t.app) || typeof t.app.attr != "string" || !("pyodide" in t) || typeof t.pyodide != "object" || t.pyodide === null ? !1 : "index_url" in t.pyodide && typeof t.pyodide.index_url == "string";
}
function fe(t = document) {
  const e = t.getElementById("wc-manifest");
  if (!e || !e.textContent)
    throw new Error("Missing <script id='wc-manifest'> manifest element");
  const r = JSON.parse(e.textContent);
  if (!ue(r))
    throw new Error("Invalid WebComPy runtime manifest (expected v=2 with app and pyodide)");
  return r;
}
function he(t, e, r, n) {
  const i = r.navigator;
  if (!("serviceWorker" in i) || !i.serviceWorker) return;
  const s = () => {
    i.serviceWorker.register(t, { scope: e });
  };
  n.readyState === "complete" ? s() : r.addEventListener("load", s);
}
function pe(t, e) {
  if (typeof EventSource > "u") return;
  new EventSource(t).addEventListener("error", () => {
    e.location.reload();
  });
}
function me(t) {
  return t instanceof Error && t.message ? t.message : String(t);
}
async function ye(t = {}) {
  const e = t.doc ?? document, r = t.win ?? window;
  let n = null;
  try {
    const i = fe(e);
    i.loading && (n = new K({
      doc: e,
      win: r,
      manifest: i.loading,
      appSelector: i.app.selector
    })), i.pwa && (t.registerServiceWorker ?? ((o, c) => he(o, c, r, e)))(i.pwa.sw_url, i.pwa.scope), i.dev_reload_url && (t.setupDevReload ?? ((o) => pe(o, r)))(i.dev_reload_url);
    const s = await re({
      config: i.pyodide,
      ...i.app.sys_path_prepend !== void 0 ? { sysPathPrepend: i.app.sys_path_prepend } : {},
      ...t.resolvers !== void 0 ? { resolvers: t.resolvers } : {},
      ...t.importPyodideModule !== void 0 ? { importPyodideModule: t.importPyodideModule } : {},
      ...n ? {
        onStage: (a) => n?.setStage(a),
        onSub: (a) => n?.setSub(a)
      } : {}
    }), m = new ce({
      ...i.workers !== void 0 ? { workersManifest: i.workers } : {},
      defaultPyodide: i.pyodide,
      ...i.app.sys_path_prepend !== void 0 ? { defaultSysPathPrepend: i.app.sys_path_prepend } : {},
      ...t.workerFactory !== void 0 ? { workerFactory: t.workerFactory } : {},
      ...t.channelFactory !== void 0 ? { channelFactory: t.channelFactory } : {}
    });
    globalThis.__webcompy_host__ = {
      workerHost: m,
      loading: n,
      resourceVersion: i.resource_version,
      defineCustomElement: (a, o, c, p) => z(a, o, c, p, r.customElements)
    }, n?.setStage("app_start");
    const l = JSON.stringify(i.app.module), f = JSON.stringify(i.app.attr), h = JSON.stringify(i.app.selector), d = ["import importlib"];
    return i.app.profile && d.push("import time", "_wc_runtime_ready = time.perf_counter()"), d.push(
      `_wc_mod = importlib.import_module(${l})`,
      `_wc_app = getattr(_wc_mod, ${f})`
    ), i.app.profile && d.push(
      'if hasattr(_wc_app, "_profile_data"):',
      '    _wc_app._profile_data["runtime_ready"] = _wc_runtime_ready'
    ), d.push(
      'if hasattr(_wc_app, "run"):',
      `    _wc_app.run(selector=${h})`,
      "elif callable(_wc_app):",
      "    _wc_app()"
    ), await s.runPythonAsync(`${d.join(`
`)}
`), s;
  } catch (i) {
    const s = me(i);
    return console.error("WebComPy bootstrap failed:", i), n?.showError(s), null;
  }
}
typeof document < "u" && typeof window < "u" && document.getElementById("wc-manifest") !== null && ye();
export {
  ye as bootstrapMain,
  fe as parseWcManifest
};
