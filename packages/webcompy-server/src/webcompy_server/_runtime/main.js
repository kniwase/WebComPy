function H(t, e, r, n, i = customElements) {
  const s = i.get(t);
  if (s !== void 0) {
    if (s.webcompyDefinitionKey === r)
      return s;
    throw new Error(`Custom element '${t}' is already defined with conflicting definition key`);
  }
  const y = [...e];
  class l extends HTMLElement {
    static observedAttributes = y;
    static webcompyDefinitionKey = r;
    dispatch(u, d, a, o) {
      const c = this.__webcompyBinding;
      if (c && typeof c.notify == "function") {
        u === 3 ? c.notify(u, d, a, o) : c.notify(u);
        return;
      }
      typeof n == "function" && (u === 3 ? n(u, d, a, o) : n(u));
    }
    connectedCallback() {
      this.dispatch(1);
    }
    disconnectedCallback() {
      this.dispatch(2);
    }
    attributeChangedCallback(u, d, a) {
      this.dispatch(3, u, d, a);
    }
  }
  return i.define(t, l), l;
}
const K = {
  runtime_prepare: "Preparing Python runtime…",
  runtime_download: "Downloading Python runtime…",
  packages: "Installing packages…",
  runtime_ready: "Runtime ready…",
  app_start: "Starting app…"
}, J = {
  runtime_prepare: 35,
  runtime_download: 60,
  packages: 85,
  runtime_ready: 93,
  app_start: 97
}, U = 97;
class G {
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
      ...K,
      ...r?.messages ?? {}
    }, this.ceilings = {
      ...J,
      ...r?.stage_ceilings ?? {}
    }, this.stageKeys = Object.keys(this.ceilings), this.ceiling = this.stagesEnabled ? this.ceilings.runtime_prepare ?? U : U, this.startTime = Date.now(), this.reducedMotion = typeof this.win.matchMedia == "function" && this.win.matchMedia("(prefers-reduced-motion: reduce)").matches, this.statusEl = this.queryChild("[data-wc-status]"), this.substatusEl = this.queryChild("[data-wc-substatus]"), this.barEl = this.queryChild("[data-wc-bar]"), this.timeoutEl = this.queryChild("[data-wc-timeout]"), this.reloadEl = this.queryChild("[data-wc-reload]"), this.onReloadClick = () => {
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
const Z = /^([a-zA-Z][a-zA-Z0-9+.-]*):/;
function B(t) {
  return t.endsWith("/") ? t : `${t}/`;
}
function V(t) {
  const e = t.replace(/\\/g, "/"), r = e.lastIndexOf("/");
  return r <= 0 ? "/" : e.slice(0, r);
}
function X(t) {
  if (t.byteLength < 4) return !1;
  const e = new Uint8Array(t, 0, 4);
  return e[0] === 80 && e[1] === 75 && (e[2] === 3 && e[3] === 4 || e[2] === 5 && e[3] === 6);
}
function Y(t, e) {
  if (t.startsWith("inline:")) {
    const n = t.slice(7), i = n.indexOf(";base64,"), s = (i >= 0 ? n.slice(0, i) : n.split(",", 1)[0] ?? "").trim().toLowerCase();
    return !!(s.endsWith(".zip") || s.endsWith(".whl") || e !== void 0 && X(e));
  }
  const r = (t.split(/[?#]/, 1)[0] ?? t).toLowerCase();
  return r.endsWith(".zip") || r.endsWith(".whl");
}
function Q(t) {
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
  const s = atob(i.trim()), y = new Uint8Array(s.length);
  for (let l = 0; l < s.length; l += 1)
    y[l] = s.charCodeAt(l);
  return y.buffer;
}
function ee(t) {
  return t === "*" || t === "/*" || t === "./*" ? "." : t.endsWith("/*") ? t.slice(0, -2) || "." : t;
}
async function te(t, e) {
  const n = Z.exec(t)?.[1]?.toLowerCase();
  if (n && e && Object.prototype.hasOwnProperty.call(e, n)) {
    const s = e[n];
    if (s)
      return s(t);
  }
  if (n === "inline")
    return Q(t);
  const i = await fetch(t);
  if (!i.ok)
    throw new Error(`Failed to fetch asset '${t}': HTTP ${i.status}`);
  return i.arrayBuffer();
}
async function re(t) {
  const e = `${B(t)}pyodide.mjs`, r = await import(
    /* @vite-ignore */
    e
  );
  if (typeof r != "object" || r === null || !("loadPyodide" in r) || typeof r.loadPyodide != "function")
    throw new Error(`Pyodide module '${e}' does not export loadPyodide()`);
  return { loadPyodide: r.loadPyodide };
}
async function ie(t, e, r) {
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
async function ne(t) {
  const { config: e, resolvers: r, onStage: n, onSub: i } = t, s = t.importPyodideModule ?? re, y = Object.entries(e.files ?? {}), l = {
    indexURL: B(e.index_url)
  };
  e.lockfile_url !== void 0 && (l.lockFileURL = e.lockfile_url);
  const [h, u] = await Promise.all([
    s(e.index_url).then((o) => (n?.("runtime_download"), o.loadPyodide(l))),
    Promise.all(
      y.map(async ([o, c]) => ({
        source: o,
        dest: c,
        buffer: await te(o, r)
      }))
    )
  ]);
  for (const o of u)
    if (Y(o.source, o.buffer))
      h.unpackArchive(o.buffer, "zip", {
        extractDir: ee(o.dest)
      });
    else {
      const c = V(o.dest);
      c && h.FS.mkdirTree(c), h.FS.writeFile(o.dest, new Uint8Array(o.buffer));
    }
  const d = e.packages ?? [];
  d.length > 0 && (n?.("packages"), await ie(h, d, i));
  const a = t.sysPathPrepend ?? [];
  if (a.length > 0) {
    const o = JSON.stringify(a);
    await h.runPythonAsync(
      `import sys
for _p in reversed(${o}):
    if _p not in sys.path:
        sys.path.insert(0, _p)
`
    );
  }
  return n?.("runtime_ready"), h;
}
function x(t) {
  if (typeof t != "object" || t === null || Array.isArray(t))
    return !1;
  const e = Object.getPrototypeOf(t);
  return e === Object.prototype || e === null;
}
function P(t) {
  if (Array.isArray(t))
    return t.map((e) => P(e));
  if (x(t)) {
    const e = {};
    for (const [r, n] of Object.entries(t))
      e[r] = P(n);
    return e;
  }
  return t;
}
function q(t, e) {
  const r = {};
  for (const [n, i] of Object.entries(t))
    r[n] = P(i);
  for (const [n, i] of Object.entries(e)) {
    if (i === void 0)
      continue;
    const s = r[n];
    x(s) && x(i) ? r[n] = q(s, i) : r[n] = P(i);
  }
  return r;
}
function se(...t) {
  let e = {};
  for (const r of t)
    r !== void 0 && (e = q(e, r));
  return e;
}
const oe = 3e4, ae = 12e4;
function M(t) {
  return typeof t == "object" && t !== null;
}
function le(t) {
  let e = t.trim();
  return e.endsWith("pyodide.mjs") && (e = e.slice(0, -11)), !e || e.endsWith("/") ? e : `${e}/`;
}
function de(t, e) {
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
function ce(t, e) {
  const r = se(t, e);
  return e !== void 0 && ("packages" in e && e.packages !== void 0 && (r.packages = de(t?.packages, e.packages)), "lockFileURL" in e && !("lockfile_url" in e) ? (delete r.lockfile_url, r.lockFileURL = e.lockFileURL) : "lockfile_url" in e && !("lockFileURL" in e) && (delete r.lockFileURL, r.lockfile_url = e.lockfile_url), "interpreter" in e && !("index_url" in e) ? (delete r.index_url, r.interpreter = e.interpreter) : "index_url" in e && !("interpreter" in e) && (delete r.interpreter, r.index_url = e.index_url)), r;
}
function $(t, e) {
  const r = e.index_url, n = e.interpreter, i = e.packages, s = e.files, y = "lockfile_url" in e || "lockFileURL" in e, l = "lockfile_url" in e ? e.lockfile_url : e.lockFileURL, h = e.js_modules, u = typeof r == "string" && r.length > 0 ? r : typeof n == "string" && n.trim().length > 0 ? le(n) : t.index_url;
  let d = t.packages;
  if (i === null)
    d = void 0;
  else if (Array.isArray(i)) {
    const p = new Set(t.packages ?? []);
    for (const m of i)
      typeof m == "string" && m.length > 0 && p.add(m);
    d = Array.from(p);
  }
  let a = t.files;
  if (s === null)
    a = void 0;
  else if (M(s)) {
    const p = { ...t.files ?? {} };
    for (const [m, w] of Object.entries(s))
      w === null ? delete p[m] : typeof w == "string" && (p[m] = w);
    a = p;
  }
  const o = y ? l === null ? void 0 : typeof l == "string" ? l : t.lockfile_url : t.lockfile_url;
  let c = t.js_modules;
  if (h === null)
    c = void 0;
  else if (M(h)) {
    const p = { ...t.js_modules ?? {} };
    for (const [m, w] of Object.entries(h))
      w === null ? delete p[m] : typeof w == "string" && (p[m] = w);
    c = p;
  }
  return {
    index_url: u,
    ...o !== void 0 ? { lockfile_url: o } : {},
    ...d !== void 0 && d.length > 0 ? { packages: d } : {},
    ...a !== void 0 && Object.keys(a).length > 0 ? { files: a } : {},
    ...c !== void 0 && Object.keys(c).length > 0 ? { js_modules: c } : {}
  };
}
function ue(t, e) {
  const r = new Set(e);
  return {
    index_url: t.index_url,
    ...t.lockfile_url !== void 0 ? { lockfile_url: t.lockfile_url } : {},
    ...t.packages !== void 0 && !r.has("packages") ? { packages: t.packages } : {},
    ...t.files !== void 0 && !r.has("files") ? { files: t.files } : {},
    ...t.js_modules !== void 0 && !r.has("js_modules") ? { js_modules: t.js_modules } : {}
  };
}
function D(t, e) {
  const r = e, n = typeof r.phase == "string" && r.phase ? `[${r.phase}] ` : "", i = typeof r.error == "string" && r.error ? r.error : "Worker runtime error";
  return new Error(`Worker '${t}' ${n}${i}`);
}
class fe {
  workersManifest;
  defaultPyodide;
  defaultSysPathPrepend;
  workerFactory;
  channelFactory;
  defaultAliveTimeoutMs;
  defaultReadyTimeoutMs;
  constructor(e = {}) {
    this.workersManifest = e.workersManifest, this.defaultPyodide = e.defaultPyodide, this.defaultSysPathPrepend = e.defaultSysPathPrepend, this.workerFactory = e.workerFactory ?? ((r, n) => new Worker(r, n)), this.channelFactory = e.channelFactory ?? (() => new MessageChannel()), this.defaultAliveTimeoutMs = e.defaultAliveTimeoutMs ?? oe, this.defaultReadyTimeoutMs = e.defaultReadyTimeoutMs ?? ae;
  }
  async spawn(e) {
    const r = this.workersManifest?.entries?.[e.name], n = e.runtime ?? r?.runtime ?? "pyodide", i = e.role ?? r?.role ?? "compute", s = e.entry_url ?? r?.entry_url ?? this.workersManifest?.default_entry_url, y = this.workersManifest?.inline_entry_code, l = typeof y == "string" && y.length > 0 ? y : null;
    if (!s && l === null)
      throw new Error(`No entry_url configured for worker '${e.name}'`);
    const h = ce(r?.config, e.config), u = e.script_url ?? r?.script_url, d = e.entrypoint ?? r?.entrypoint;
    if (n === "pyodide" && i !== "executor" && !u && !d)
      throw new Error(
        `Worker '${e.name}' requires either script_url or entrypoint for Pyodide compute workers`
      );
    let a;
    if (n === "pyodide") {
      if (e.pyodide !== void 0)
        a = e.pyodide;
      else if (this.defaultPyodide !== void 0) {
        let f = this.defaultPyodide;
        r?.config !== void 0 && (f = $(f, r.config)), e.reset_fields !== void 0 && e.reset_fields.length > 0 && (f = ue(f, e.reset_fields)), e.config !== void 0 && (f = $(f, e.config)), a = f;
      }
    }
    const o = n === "pyodide" ? e.sys_path_prepend ?? (e.pyodide === void 0 ? this.defaultSysPathPrepend : void 0) : void 0;
    if (n === "pyodide" && a === void 0)
      throw new Error(`No Pyodide configuration available for worker '${e.name}'`);
    const c = e.aliveTimeoutMs ?? this.defaultAliveTimeoutMs, p = e.readyTimeoutMs ?? this.defaultReadyTimeoutMs;
    let m = null;
    const w = () => {
      if (m !== null) {
        try {
          URL.revokeObjectURL(m);
        } catch {
        }
        m = null;
      }
    };
    let A;
    if (s)
      A = s;
    else if (l !== null) {
      const f = new Blob([l], { type: "text/javascript" });
      m = URL.createObjectURL(f), A = m;
    } else
      throw new Error(`No entry_url configured for worker '${e.name}'`);
    let g;
    try {
      g = this.workerFactory(A, { type: "module" });
    } catch (f) {
      throw w(), f;
    }
    let C, _, L;
    try {
      C = this.channelFactory(), _ = C.port1, L = C.port2;
    } catch (f) {
      w();
      try {
        g.terminate();
      } catch {
      }
      throw f;
    }
    let F = !1, T = !1;
    const O = () => {
      w();
      try {
        _.onmessage = null, _.onmessageerror = null, _.close();
      } catch {
      }
      if (!F)
        try {
          L.close();
        } catch {
        }
      try {
        g.onmessage = null, g.onerror = null, g.onmessageerror = null, g.terminate();
      } catch {
      }
    };
    try {
      await new Promise((f, N) => {
        let W = !1, j = !1, b = null, S = null;
        const I = () => {
          b !== null && (clearTimeout(b), b = null), S !== null && (clearTimeout(S), S = null);
        }, R = () => {
          g.onmessage = null, g.onerror = null, g.onmessageerror = null, _.onmessage = null, _.onmessageerror = null;
        }, v = (E) => {
          T || (T = !0, I(), R(), N(E));
        };
        g.onerror = (E) => {
          const k = E.message || "Unhandled worker error";
          v(new Error(`Worker '${e.name}' error: ${k}`));
        }, g.onmessageerror = () => {
          v(new Error(`Worker '${e.name}' message deserialization error`));
        }, _.onmessageerror = () => {
          v(new Error(`Worker '${e.name}' controlPort deserialization error`));
        }, _.onmessage = (E) => {
          const k = E.data;
          if (M(k)) {
            if (k.type === "__webcompy_ready__") {
              j || (j = !0, T = !0, I(), R(), f());
              return;
            }
            k.type === "wc_error" && v(D(e.name, k));
          }
        };
        const z = () => {
          const E = {
            type: "wc_worker_boot",
            role: i,
            name: e.name,
            ...a !== void 0 ? { pyodide: a } : {},
            ...o !== void 0 && o.length > 0 ? { sys_path_prepend: o } : {},
            ...u !== void 0 ? { script_url: u } : {},
            ...d !== void 0 ? { entrypoint: d } : {},
            ...Object.keys(h).length > 0 ? { config: h } : {}
          };
          g.postMessage(E, [L]), F = !0, typeof _.start == "function" && _.start(), S = setTimeout(() => {
            v(
              new Error(
                `Worker '${e.name}' ready handshake timed out after ${p}ms`
              )
            );
          }, p);
        };
        g.onmessage = (E) => {
          const k = E.data;
          if (M(k)) {
            if (k.type === "wc_worker_alive") {
              if (W) return;
              W = !0, b !== null && (clearTimeout(b), b = null), z();
              return;
            }
            k.type === "wc_error" && v(D(e.name, k));
          }
        }, b = setTimeout(() => {
          v(
            new Error(
              `Worker '${e.name}' alive watchdog timed out after ${c}ms`
            )
          );
        }, c);
      });
    } catch (f) {
      throw O(), f;
    }
    return {
      name: e.name,
      role: i,
      runtime: n,
      port: _,
      worker: g,
      terminate: O
    };
  }
}
function he(t) {
  return typeof t != "object" || t === null || !("v" in t) || t.v !== 2 || !("app" in t) || typeof t.app != "object" || t.app === null || !("selector" in t.app) || typeof t.app.selector != "string" || !("module" in t.app) || typeof t.app.module != "string" || !("attr" in t.app) || typeof t.app.attr != "string" || !("pyodide" in t) || typeof t.pyodide != "object" || t.pyodide === null ? !1 : "index_url" in t.pyodide && typeof t.pyodide.index_url == "string";
}
function pe(t = document) {
  const e = t.getElementById("wc-manifest");
  if (!e || !e.textContent)
    throw new Error("Missing <script id='wc-manifest'> manifest element");
  const r = JSON.parse(e.textContent);
  if (!he(r))
    throw new Error("Invalid WebComPy runtime manifest (expected v=2 with app and pyodide)");
  return r;
}
function me(t, e, r, n) {
  const i = r.navigator;
  if (!("serviceWorker" in i) || !i.serviceWorker) return;
  const s = () => {
    i.serviceWorker.register(t, { scope: e });
  };
  n.readyState === "complete" ? s() : r.addEventListener("load", s);
}
function ye(t, e) {
  if (typeof EventSource > "u") return;
  new EventSource(t).addEventListener("error", () => {
    e.location.reload();
  });
}
function ge(t) {
  return t instanceof Error && t.message ? t.message : String(t);
}
async function we(t = {}) {
  const e = t.doc ?? document, r = t.win ?? window;
  let n = null;
  try {
    const i = pe(e);
    i.loading && (n = new G({
      doc: e,
      win: r,
      manifest: i.loading,
      appSelector: i.app.selector
    })), i.pwa && (t.registerServiceWorker ?? ((o, c) => me(o, c, r, e)))(i.pwa.sw_url, i.pwa.scope), i.dev_reload_url && (t.setupDevReload ?? ((o) => ye(o, r)))(i.dev_reload_url);
    const s = await ne({
      config: i.pyodide,
      ...i.app.sys_path_prepend !== void 0 ? { sysPathPrepend: i.app.sys_path_prepend } : {},
      ...t.resolvers !== void 0 ? { resolvers: t.resolvers } : {},
      ...t.importPyodideModule !== void 0 ? { importPyodideModule: t.importPyodideModule } : {},
      ...n ? {
        onStage: (a) => n?.setStage(a),
        onSub: (a) => n?.setSub(a)
      } : {}
    }), y = new fe({
      ...i.workers !== void 0 ? { workersManifest: i.workers } : {},
      defaultPyodide: i.pyodide,
      ...i.app.sys_path_prepend !== void 0 ? { defaultSysPathPrepend: i.app.sys_path_prepend } : {},
      ...t.workerFactory !== void 0 ? { workerFactory: t.workerFactory } : {},
      ...t.channelFactory !== void 0 ? { channelFactory: t.channelFactory } : {}
    });
    globalThis.__webcompy_host__ = {
      workerHost: y,
      loading: n,
      resourceVersion: i.resource_version,
      defineCustomElement: (a, o, c, p) => H(a, o, c, p, r.customElements)
    }, n?.setStage("app_start");
    const l = JSON.stringify(i.app.module), h = JSON.stringify(i.app.attr), u = JSON.stringify(i.app.selector), d = ["import importlib"];
    return i.app.profile && d.push("import time", "_wc_runtime_ready = time.perf_counter()"), d.push(
      `_wc_mod = importlib.import_module(${l})`,
      `_wc_app = getattr(_wc_mod, ${h})`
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
    const s = ge(i);
    return console.error("WebComPy bootstrap failed:", i), n?.showError(s), null;
  }
}
typeof document < "u" && typeof window < "u" && document.getElementById("wc-manifest") !== null && we();
export {
  we as bootstrapMain,
  pe as parseWcManifest
};
