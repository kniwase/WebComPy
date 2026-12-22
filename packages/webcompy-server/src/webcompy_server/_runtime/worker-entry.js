const m = /^([a-zA-Z][a-zA-Z0-9+.-]*):/;
function w(e) {
  return e.endsWith("/") ? e : `${e}/`;
}
function h(e) {
  const t = e.replace(/\\/g, "/"), o = t.lastIndexOf("/");
  return o <= 0 ? "/" : t.slice(0, o);
}
function g(e) {
  if (e.byteLength < 4) return !1;
  const t = new Uint8Array(e, 0, 4);
  return t[0] === 80 && t[1] === 75 && (t[2] === 3 && t[3] === 4 || t[2] === 5 && t[3] === 6);
}
function k(e, t) {
  if (e.startsWith("inline:")) {
    const n = e.slice(7), r = n.indexOf(";base64,"), s = (r >= 0 ? n.slice(0, r) : n.split(",", 1)[0] ?? "").trim().toLowerCase();
    return !!(s.endsWith(".zip") || s.endsWith(".whl") || t !== void 0 && g(t));
  }
  const o = (e.split(/[?#]/, 1)[0] ?? e).toLowerCase();
  return o.endsWith(".zip") || o.endsWith(".whl");
}
function b(e) {
  if (!e.startsWith("inline:"))
    throw new Error(`Invalid inline asset URI: '${e}'`);
  const t = e.slice(7), o = ";base64,", n = t.indexOf(o);
  let r;
  if (n >= 0)
    r = t.slice(n + o.length);
  else {
    const i = t.indexOf(",");
    r = i >= 0 ? t.slice(i + 1) : t;
  }
  const s = atob(r.trim()), d = new Uint8Array(s.length);
  for (let i = 0; i < s.length; i += 1)
    d[i] = s.charCodeAt(i);
  return d.buffer;
}
function P(e) {
  return e === "*" || e === "/*" || e === "./*" ? "." : e.endsWith("/*") ? e.slice(0, -2) || "." : e;
}
async function y(e, t) {
  const n = m.exec(e)?.[1]?.toLowerCase();
  if (n && t && Object.prototype.hasOwnProperty.call(t, n)) {
    const s = t[n];
    if (s)
      return s(e);
  }
  if (n === "inline")
    return b(e);
  const r = await fetch(e);
  if (!r.ok)
    throw new Error(`Failed to fetch asset '${e}': HTTP ${r.status}`);
  return r.arrayBuffer();
}
async function x(e) {
  const t = `${w(e)}pyodide.mjs`, o = await import(
    /* @vite-ignore */
    t
  );
  if (typeof o != "object" || o === null || !("loadPyodide" in o) || typeof o.loadPyodide != "function")
    throw new Error(`Pyodide module '${t}' does not export loadPyodide()`);
  return { loadPyodide: o.loadPyodide };
}
async function W(e, t, o) {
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
async function M(e) {
  const { config: t, resolvers: o, onStage: n, onSub: r } = e, s = e.importPyodideModule ?? x, d = Object.entries(t.files ?? {}), i = {
    indexURL: w(t.index_url)
  };
  t.lockfile_url !== void 0 && (i.lockFileURL = t.lockfile_url);
  const [c, l] = await Promise.all([
    s(t.index_url).then((a) => (n?.("runtime_download"), a.loadPyodide(i))),
    Promise.all(
      d.map(async ([a, _]) => ({
        source: a,
        dest: _,
        buffer: await y(a, o)
      }))
    )
  ]);
  for (const a of l)
    if (k(a.source, a.buffer))
      c.unpackArchive(a.buffer, "zip", {
        extractDir: P(a.dest)
      });
    else {
      const _ = h(a.dest);
      _ && c.FS.mkdirTree(_), c.FS.writeFile(a.dest, new Uint8Array(a.buffer));
    }
  const p = t.packages ?? [];
  p.length > 0 && (n?.("packages"), await W(c, p, r));
  const f = e.sysPathPrepend ?? [];
  if (f.length > 0) {
    const a = JSON.stringify(f);
    await c.runPythonAsync(
      `import sys
for _p in reversed(${a}):
    if _p not in sys.path:
        sys.path.insert(0, _p)
`
    );
  }
  return n?.("runtime_ready"), c;
}
function S(e) {
  if (typeof e != "object" || e === null) return !1;
  const t = e;
  return t.type === "wc_worker_boot" && typeof t.role == "string" && typeof t.name == "string" && typeof t.pyodide == "object" && t.pyodide !== null;
}
function A(e, t) {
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
  const r = A(o, n);
  if (t)
    try {
      t.postMessage(r);
      return;
    } catch {
    }
  e.postMessage(r);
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
function v(e) {
  const { scope: t } = e;
  let o = !1, n = null;
  t.onmessage = (s) => {
    if (o || !S(s.data))
      return;
    const d = s.ports?.[0];
    if (!d) {
      u(t, null, "boot", new Error("Missing transferred controlPort"));
      return;
    }
    o = !0, n = d;
    const i = s.data;
    globalThis.__webcompy_worker_host__ = {
      controlPort: d,
      role: i.role,
      name: i.name
    }, (async () => {
      let c = "pyodide_load";
      try {
        const l = await M({
          config: i.pyodide,
          ...i.sys_path_prepend !== void 0 ? { sysPathPrepend: i.sys_path_prepend } : {},
          ...e.importPyodideModule !== void 0 ? { importPyodideModule: e.importPyodideModule } : {},
          ...e.resolvers !== void 0 ? { resolvers: e.resolvers } : {}
        });
        if (E(l) && (c = "worker_deps", await l.runPythonAsync(
          `import os, sys
_wc_deps = os.path.abspath('./_wc_worker_deps')
if os.path.isdir(_wc_deps) and _wc_deps not in sys.path:
    sys.path.insert(0, _wc_deps)
`
        )), i.script_url) {
          c = "worker_script_fetch";
          const p = await y(i.script_url, e.resolvers), f = new TextDecoder("utf-8").decode(p);
          c = "worker_script_exec", await l.runPythonAsync(f);
        } else if (i.entrypoint) {
          c = "worker_entrypoint";
          const p = JSON.stringify(i.entrypoint);
          await l.runPythonAsync(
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
        } else i.role === "executor" && (c = "worker_executor", await l.runPythonAsync(
          `from webcompy.worker._executor_worker import executor_worker
from webcompy.worker._runtime import run_worker
run_worker(executor_worker)
`
        ));
      } catch (l) {
        u(t, n, c, l);
      }
    })();
  };
  const r = { type: "wc_worker_alive" };
  t.postMessage(r);
}
function z(e) {
  return typeof WorkerGlobalScope < "u" && e instanceof WorkerGlobalScope && "postMessage" in e && typeof e.postMessage == "function";
}
typeof self < "u" && z(self) && v({ scope: self });
