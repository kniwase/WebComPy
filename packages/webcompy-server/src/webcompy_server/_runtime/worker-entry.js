const h = /^([a-zA-Z][a-zA-Z0-9+.-]*):/;
function w(e) {
  return e.endsWith("/") ? e : `${e}/`;
}
function g(e) {
  const t = e.replace(/\\/g, "/"), r = t.lastIndexOf("/");
  return r <= 0 ? "/" : t.slice(0, r);
}
function P(e) {
  return (e.split(/[?#]/, 1)[0] ?? e).toLowerCase().endsWith(".zip");
}
async function m(e, t) {
  const n = h.exec(e)?.[1]?.toLowerCase();
  if (n && t && Object.prototype.hasOwnProperty.call(t, n)) {
    const d = t[n];
    if (d)
      return d(e);
  }
  const o = await fetch(e);
  if (!o.ok)
    throw new Error(`Failed to fetch asset '${e}': HTTP ${o.status}`);
  return o.arrayBuffer();
}
async function k(e) {
  const t = `${w(e)}pyodide.mjs`, r = await import(
    /* @vite-ignore */
    t
  );
  if (typeof r != "object" || r === null || !("loadPyodide" in r) || typeof r.loadPyodide != "function")
    throw new Error(`Pyodide module '${t}' does not export loadPyodide()`);
  return { loadPyodide: r.loadPyodide };
}
async function b(e, t, r) {
  if (t.length === 0) return;
  try {
    await e.loadPackage(t);
    return;
  } catch {
  }
  const n = [];
  for (const o of t) {
    r?.(o);
    try {
      await e.loadPackage(o);
    } catch {
      n.push(o);
    }
  }
  if (n.length > 0) {
    await e.loadPackage("micropip");
    const o = e.pyimport("micropip");
    if (typeof o != "object" || o === null || !("install" in o) || typeof o.install != "function")
      throw new Error("micropip module does not provide an install() function");
    await o.install(n);
  }
}
async function M(e) {
  const { config: t, resolvers: r, onStage: n, onSub: o } = e, d = e.importPyodideModule ?? k, p = Object.entries(t.files ?? {});
  n?.("runtime_download");
  const [a, l] = await Promise.all([
    d(t.index_url),
    Promise.all(
      p.map(async ([i, u]) => ({
        source: i,
        dest: u,
        buffer: await m(i, r)
      }))
    )
  ]), c = {
    indexURL: w(t.index_url)
  };
  t.lockfile_url !== void 0 && (c.lockFileURL = t.lockfile_url);
  const s = await a.loadPyodide(c);
  for (const i of l)
    if (P(i.source))
      s.unpackArchive(i.buffer, "zip", { extractDir: i.dest });
    else {
      const u = g(i.dest);
      u && s.FS.mkdirTree(u), s.FS.writeFile(i.dest, new Uint8Array(i.buffer));
    }
  const f = t.packages ?? [];
  f.length > 0 && (n?.("packages"), await b(s, f, o));
  const y = e.sysPathPrepend ?? [];
  if (y.length > 0) {
    const i = JSON.stringify(y);
    await s.runPythonAsync(
      `import sys
for _p in reversed(${i}):
    if _p not in sys.path:
        sys.path.insert(0, _p)
`
    );
  }
  return n?.("runtime_ready"), s;
}
function S(e) {
  if (typeof e != "object" || e === null) return !1;
  const t = e;
  return t.type === "wc_worker_boot" && typeof t.role == "string" && typeof t.name == "string" && typeof t.pyodide == "object" && t.pyodide !== null;
}
function E(e, t) {
  return t instanceof Error ? {
    type: "wc_error",
    phase: e,
    error: t.message || String(t),
    ...t.stack !== void 0 ? { traceback: t.stack } : {}
  } : {
    type: "wc_error",
    phase: e,
    error: String(t)
  };
}
function _(e, t, r, n) {
  const o = E(r, n);
  if (t)
    try {
      t.postMessage(o);
      return;
    } catch {
    }
  e.postMessage(o);
}
function x(e) {
  if (typeof e.FS.analyzePath == "function")
    try {
      return e.FS.analyzePath("./_wc_worker_deps").exists;
    } catch {
      return !1;
    }
  return !1;
}
function v(e) {
  const { scope: t } = e;
  let r = !1, n = null;
  t.onmessage = (d) => {
    if (r || !S(d.data))
      return;
    const p = d.ports?.[0];
    if (!p) {
      _(t, null, "boot", new Error("Missing transferred controlPort"));
      return;
    }
    r = !0, n = p;
    const a = d.data;
    globalThis.__webcompy_worker_host__ = {
      controlPort: p,
      role: a.role,
      name: a.name
    }, (async () => {
      let l = "pyodide_load";
      try {
        const c = await M({
          config: a.pyodide,
          ...e.importPyodideModule !== void 0 ? { importPyodideModule: e.importPyodideModule } : {},
          ...e.resolvers !== void 0 ? { resolvers: e.resolvers } : {}
        });
        if (x(c) && (l = "worker_deps", await c.runPythonAsync(
          `import os, sys
_wc_deps = os.path.abspath('./_wc_worker_deps')
if os.path.isdir(_wc_deps) and _wc_deps not in sys.path:
    sys.path.insert(0, _wc_deps)
`
        )), a.script_url) {
          l = "worker_script_fetch";
          const s = await m(a.script_url, e.resolvers), f = new TextDecoder("utf-8").decode(s);
          l = "worker_script_exec", await c.runPythonAsync(f);
        }
        if (a.entrypoint) {
          l = "worker_entrypoint";
          const s = JSON.stringify(a.entrypoint);
          await c.runPythonAsync(
            `import importlib
_wc_ep = ${s}
if ":" in _wc_ep:
    _wc_mod_name, _wc_attr = _wc_ep.split(":", 1)
    _wc_mod = importlib.import_module(_wc_mod_name)
    _wc_fn = getattr(_wc_mod, _wc_attr)
    _wc_res = _wc_fn()
else:
    importlib.import_module(_wc_ep)
`
          );
        }
      } catch (c) {
        _(t, n, l, c);
      }
    })();
  };
  const o = { type: "wc_worker_alive" };
  t.postMessage(o);
}
function A(e) {
  return typeof WorkerGlobalScope < "u" && e instanceof WorkerGlobalScope && "postMessage" in e && typeof e.postMessage == "function";
}
typeof self < "u" && A(self) && v({ scope: self });
