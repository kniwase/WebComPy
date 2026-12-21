const m = /^([a-zA-Z][a-zA-Z0-9+.-]*):/;
function y(e) {
  return e.endsWith("/") ? e : `${e}/`;
}
function h(e) {
  const t = e.replace(/\\/g, "/"), r = t.lastIndexOf("/");
  return r <= 0 ? "/" : t.slice(0, r);
}
function g(e) {
  return (e.split(/[?#]/, 1)[0] ?? e).toLowerCase().endsWith(".zip");
}
async function w(e, t) {
  const n = m.exec(e)?.[1]?.toLowerCase();
  if (n && t && Object.prototype.hasOwnProperty.call(t, n)) {
    const c = t[n];
    if (c)
      return c(e);
  }
  const o = await fetch(e);
  if (!o.ok)
    throw new Error(`Failed to fetch asset '${e}': HTTP ${o.status}`);
  return o.arrayBuffer();
}
async function P(e) {
  const t = `${y(e)}pyodide.mjs`, r = await import(
    /* @vite-ignore */
    t
  );
  if (typeof r != "object" || r === null || !("loadPyodide" in r) || typeof r.loadPyodide != "function")
    throw new Error(`Pyodide module '${t}' does not export loadPyodide()`);
  return { loadPyodide: r.loadPyodide };
}
async function k(e, t, r) {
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
async function b(e) {
  const { config: t, resolvers: r, onStage: n, onSub: o } = e, c = e.importPyodideModule ?? P, p = Object.entries(t.files ?? {});
  n?.("runtime_download");
  const a = {
    indexURL: y(t.index_url)
  };
  t.lockfile_url !== void 0 && (a.lockFileURL = t.lockfile_url);
  const [s, l] = await Promise.all([
    c(t.index_url).then((i) => i.loadPyodide(a)),
    Promise.all(
      p.map(async ([i, u]) => ({
        source: i,
        dest: u,
        buffer: await w(i, r)
      }))
    )
  ]);
  for (const i of l)
    if (g(i.source))
      s.unpackArchive(i.buffer, "zip", { extractDir: i.dest });
    else {
      const u = h(i.dest);
      u && s.FS.mkdirTree(u), s.FS.writeFile(i.dest, new Uint8Array(i.buffer));
    }
  const d = t.packages ?? [];
  d.length > 0 && (n?.("packages"), await k(s, d, o));
  const f = e.sysPathPrepend ?? [];
  if (f.length > 0) {
    const i = JSON.stringify(f);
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
function M(e, t) {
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
  const o = M(r, n);
  if (t)
    try {
      t.postMessage(o);
      return;
    } catch {
    }
  e.postMessage(o);
}
function E(e) {
  if (typeof e.FS.analyzePath == "function")
    try {
      return e.FS.analyzePath("./_wc_worker_deps").exists;
    } catch {
      return !1;
    }
  return !1;
}
function x(e) {
  const { scope: t } = e;
  let r = !1, n = null;
  t.onmessage = (c) => {
    if (r || !S(c.data))
      return;
    const p = c.ports?.[0];
    if (!p) {
      _(t, null, "boot", new Error("Missing transferred controlPort"));
      return;
    }
    r = !0, n = p;
    const a = c.data;
    globalThis.__webcompy_worker_host__ = {
      controlPort: p,
      role: a.role,
      name: a.name
    }, (async () => {
      let s = "pyodide_load";
      try {
        const l = await b({
          config: a.pyodide,
          ...e.importPyodideModule !== void 0 ? { importPyodideModule: e.importPyodideModule } : {},
          ...e.resolvers !== void 0 ? { resolvers: e.resolvers } : {}
        });
        if (E(l) && (s = "worker_deps", await l.runPythonAsync(
          `import os, sys
_wc_deps = os.path.abspath('./_wc_worker_deps')
if os.path.isdir(_wc_deps) and _wc_deps not in sys.path:
    sys.path.insert(0, _wc_deps)
`
        )), a.script_url) {
          s = "worker_script_fetch";
          const d = await w(a.script_url, e.resolvers), f = new TextDecoder("utf-8").decode(d);
          s = "worker_script_exec", await l.runPythonAsync(f);
        }
        if (a.entrypoint) {
          s = "worker_entrypoint";
          const d = JSON.stringify(a.entrypoint);
          await l.runPythonAsync(
            `import importlib
_wc_ep = ${d}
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
      } catch (l) {
        _(t, n, s, l);
      }
    })();
  };
  const o = { type: "wc_worker_alive" };
  t.postMessage(o);
}
function v(e) {
  return typeof WorkerGlobalScope < "u" && e instanceof WorkerGlobalScope && "postMessage" in e && typeof e.postMessage == "function";
}
typeof self < "u" && v(self) && x({ scope: self });
