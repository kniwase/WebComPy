const m = /^([a-zA-Z][a-zA-Z0-9+.-]*):/;
function w(e) {
  return e.endsWith("/") ? e : `${e}/`;
}
function h(e) {
  const t = e.replace(/\\/g, "/"), o = t.lastIndexOf("/");
  return o <= 0 ? "/" : t.slice(0, o);
}
function k(e) {
  const t = (e.split(/[?#]/, 1)[0] ?? e).toLowerCase();
  return t.endsWith(".zip") || t.endsWith(".whl");
}
function g(e) {
  return e === "*" || e === "/*" || e === "./*" ? "." : e.endsWith("/*") ? e.slice(0, -2) || "." : e;
}
async function y(e, t) {
  const n = m.exec(e)?.[1]?.toLowerCase();
  if (n && t && Object.prototype.hasOwnProperty.call(t, n)) {
    const l = t[n];
    if (l)
      return l(e);
  }
  const r = await fetch(e);
  if (!r.ok)
    throw new Error(`Failed to fetch asset '${e}': HTTP ${r.status}`);
  return r.arrayBuffer();
}
async function P(e) {
  const t = `${w(e)}pyodide.mjs`, o = await import(
    /* @vite-ignore */
    t
  );
  if (typeof o != "object" || o === null || !("loadPyodide" in o) || typeof o.loadPyodide != "function")
    throw new Error(`Pyodide module '${t}' does not export loadPyodide()`);
  return { loadPyodide: o.loadPyodide };
}
async function b(e, t, o) {
  if (t.length === 0) return;
  try {
    await e.loadPackage(t);
    return;
  } catch {
  }
  const n = [];
  for (const r of t) {
    o?.(r);
    try {
      await e.loadPackage(r);
    } catch {
      n.push(r);
    }
  }
  if (n.length > 0) {
    await e.loadPackage("micropip");
    const r = e.pyimport("micropip");
    if (typeof r != "object" || r === null || !("install" in r) || typeof r.install != "function")
      throw new Error("micropip module does not provide an install() function");
    await r.install(n);
  }
}
async function x(e) {
  const { config: t, resolvers: o, onStage: n, onSub: r } = e, l = e.importPyodideModule ?? P, d = Object.entries(t.files ?? {}), i = {
    indexURL: w(t.index_url)
  };
  t.lockfile_url !== void 0 && (i.lockFileURL = t.lockfile_url);
  const [s, c] = await Promise.all([
    l(t.index_url).then((a) => (n?.("runtime_download"), a.loadPyodide(i))),
    Promise.all(
      d.map(async ([a, _]) => ({
        source: a,
        dest: _,
        buffer: await y(a, o)
      }))
    )
  ]);
  for (const a of c)
    if (k(a.source))
      s.unpackArchive(a.buffer, "zip", {
        extractDir: g(a.dest)
      });
    else {
      const _ = h(a.dest);
      _ && s.FS.mkdirTree(_), s.FS.writeFile(a.dest, new Uint8Array(a.buffer));
    }
  const p = t.packages ?? [];
  p.length > 0 && (n?.("packages"), await b(s, p, r));
  const f = e.sysPathPrepend ?? [];
  if (f.length > 0) {
    const a = JSON.stringify(f);
    await s.runPythonAsync(
      `import sys
for _p in reversed(${a}):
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
function u(e, t, o, n) {
  const r = M(o, n);
  if (t)
    try {
      t.postMessage(r);
      return;
    } catch {
    }
  e.postMessage(r);
}
function W(e) {
  if (typeof e.FS.analyzePath == "function")
    try {
      return e.FS.analyzePath("./_wc_worker_deps").exists;
    } catch {
      return !1;
    }
  return !1;
}
function E(e) {
  const { scope: t } = e;
  let o = !1, n = null;
  t.onmessage = (l) => {
    if (o || !S(l.data))
      return;
    const d = l.ports?.[0];
    if (!d) {
      u(t, null, "boot", new Error("Missing transferred controlPort"));
      return;
    }
    o = !0, n = d;
    const i = l.data;
    globalThis.__webcompy_worker_host__ = {
      controlPort: d,
      role: i.role,
      name: i.name
    }, (async () => {
      let s = "pyodide_load";
      try {
        const c = await x({
          config: i.pyodide,
          ...i.sys_path_prepend !== void 0 ? { sysPathPrepend: i.sys_path_prepend } : {},
          ...e.importPyodideModule !== void 0 ? { importPyodideModule: e.importPyodideModule } : {},
          ...e.resolvers !== void 0 ? { resolvers: e.resolvers } : {}
        });
        if (W(c) && (s = "worker_deps", await c.runPythonAsync(
          `import os, sys
_wc_deps = os.path.abspath('./_wc_worker_deps')
if os.path.isdir(_wc_deps) and _wc_deps not in sys.path:
    sys.path.insert(0, _wc_deps)
`
        )), i.script_url) {
          s = "worker_script_fetch";
          const p = await y(i.script_url, e.resolvers), f = new TextDecoder("utf-8").decode(p);
          s = "worker_script_exec", await c.runPythonAsync(f);
        } else if (i.entrypoint) {
          s = "worker_entrypoint";
          const p = JSON.stringify(i.entrypoint);
          await c.runPythonAsync(
            `import importlib
_wc_ep = ${p}
if ":" in _wc_ep:
    _wc_mod_name, _wc_attr = _wc_ep.split(":", 1)
    _wc_mod = importlib.import_module(_wc_mod_name)
    _wc_target = _wc_mod
    for _wc_part in _wc_attr.split("."):
        _wc_target = getattr(_wc_target, _wc_part)
    from webcompy.worker._definition import WebWorker
    if isinstance(_wc_target, WebWorker):
        from webcompy.worker._runtime import run_worker
        run_worker(_wc_target)
    elif callable(_wc_target):
        _wc_target()
else:
    importlib.import_module(_wc_ep)
`
          );
        } else i.role === "executor" && (s = "worker_executor", await c.runPythonAsync(
          `from webcompy.worker._executor_worker import executor_worker
from webcompy.worker._runtime import run_worker
run_worker(executor_worker)
`
        ));
      } catch (c) {
        u(t, n, s, c);
      }
    })();
  };
  const r = { type: "wc_worker_alive" };
  t.postMessage(r);
}
function v(e) {
  return typeof WorkerGlobalScope < "u" && e instanceof WorkerGlobalScope && "postMessage" in e && typeof e.postMessage == "function";
}
typeof self < "u" && v(self) && E({ scope: self });
