"""Resolve browser Web API globals across PyScript main thread and Web Workers."""

from __future__ import annotations

import re
from importlib import import_module
from types import SimpleNamespace
from typing import Any
from urllib.parse import urljoin, urlsplit

from webcompy.exception import WebComPyException

_SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")


def _normalize_worker_base(raw: Any) -> str | None:
    if not isinstance(raw, str) or not raw:
        return None
    candidate = raw[5:] if raw.startswith("blob:") else raw
    parsed = urlsplit(candidate)
    if parsed.scheme in ("http", "https", "ws", "wss") and parsed.netloc:
        return candidate
    return None


def _resolve_worker_url(
    browser: Any,
    url: str,
    *,
    base_href: str | None = None,
    websocket: bool = False,
) -> str:
    if _SCHEME_RE.match(url):
        return url
    base = _normalize_worker_base(base_href)
    if base is None:
        loc = getattr(browser, "location", None)
        if loc is not None:
            base = _normalize_worker_base(getattr(loc, "href", None))
            if base is None:
                raw_origin = getattr(loc, "origin", None)
                if isinstance(raw_origin, str) and raw_origin not in ("", "null"):
                    base = _normalize_worker_base(raw_origin.rstrip("/") + "/")
    if base is None:
        return url
    if websocket:
        if base.startswith("https://"):
            base = "wss://" + base[8:]
        elif base.startswith("http://"):
            base = "ws://" + base[7:]
    return urljoin(base, url)


class _WorkerFFIAdapter:
    """Minimal FFI adapter mirroring ``pyscript.ffi`` inside a Pyodide Web Worker."""

    def __init__(
        self,
        *,
        create_proxy: Any,
        to_js: Any,
        js_mod: Any,
        is_none_fn: Any = None,
        jsnull_val: Any = None,
    ) -> None:
        self.create_proxy = create_proxy
        self.to_js = to_js
        self._js = js_mod
        self._is_none_fn = is_none_fn
        self._jsnull = jsnull_val

    def is_none(self, obj: Any) -> bool:
        """Return whether ``obj`` represents Python ``None`` or JS ``null``/``undefined``."""
        if obj is None:
            return True
        if callable(self._is_none_fn):
            return bool(self._is_none_fn(obj))
        if self._jsnull is not None and obj is self._jsnull:
            return True
        undef = getattr(self._js, "undefined", None)
        return undef is not None and obj is undef


def _resolve_web_globals(
    port_name: str,
    *,
    environment: str,
    is_emscripten: bool,
    is_worker: bool,
    raw_browser: Any,
) -> Any:
    """Resolve browser or worker global Web APIs without requiring ``window``.

    Args:
        port_name: Name of the constructing port for error diagnostics.
        environment: Active ``ENVIRONMENT`` value (``"pyscript"`` or ``"other"``).
        is_emscripten: Whether execution runs under Emscripten/Pyodide.
        is_worker: Whether execution runs inside a PyScript Web Worker.
        raw_browser: Main-thread ``_raw_browser`` module/object when available.

    Returns:
        An object exposing native Web APIs (``fetch``, ``Headers``,
        ``AbortController``, ``TextDecoder``, ``Uint8Array``, ``WebSocket``,
        ``EventSource``, and ``pyscript.ffi``).

    Raises:
        WebComPyException: If called outside both PyScript main thread and
            PyScript Web Worker contexts.

    """
    if environment == "pyscript":
        if raw_browser is None:
            raise WebComPyException(f"{port_name} is only available in browser environment")
        return raw_browser

    if is_emscripten and is_worker:
        js_mod = import_module("js")
        pyodide_ffi = import_module("pyodide.ffi")
        is_none_fn: Any = None
        try:
            pyscript_mod = import_module("pyscript")
            ps_ffi = getattr(pyscript_mod, "ffi", None)
            is_none_fn = getattr(ps_ffi, "is_none", None)
        except Exception:
            is_none_fn = None

        ffi = _WorkerFFIAdapter(
            create_proxy=pyodide_ffi.create_proxy,
            to_js=pyodide_ffi.to_js,
            js_mod=js_mod,
            is_none_fn=is_none_fn,
            jsnull_val=getattr(pyodide_ffi, "jsnull", None),
        )
        return SimpleNamespace(
            fetch=js_mod.fetch,
            Headers=js_mod.Headers,
            AbortController=js_mod.AbortController,
            TextDecoder=js_mod.TextDecoder,
            Uint8Array=getattr(js_mod, "Uint8Array", None),
            WebSocket=getattr(js_mod, "WebSocket", None),
            EventSource=getattr(js_mod, "EventSource", None),
            location=getattr(js_mod, "location", None),
            pyscript=SimpleNamespace(ffi=ffi),
        )

    raise WebComPyException(f"{port_name} is only available in browser environment")
