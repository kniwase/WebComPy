"""Runtime environment detection: ``IS_EMSCRIPTEN``, ``ENVIRONMENT``, ``IS_BROWSER``, ``IS_BROWSER_MAIN``, ``IS_WORKER``, ``IS_SERVER``, and ``is_live_client``."""

import importlib
import platform
from contextvars import ContextVar
from typing import Final, Literal


def _is_emscripten() -> bool:
    return platform.system() == "Emscripten"


def _detect_environment() -> Literal["browser-main", "browser-worker", "server"]:
    if not _is_emscripten():
        return "server"
    try:
        js = importlib.import_module("js")
    except Exception:
        return "server"
    if getattr(js, "__webcompy_worker_host__", None) is not None:
        return "browser-worker"
    worker_scope = getattr(js, "WorkerGlobalScope", None)
    if worker_scope is not None:
        global_this = getattr(js, "globalThis", None)
        if global_this is not None:
            try:
                if isinstance(global_this, worker_scope):
                    return "browser-worker"
            except TypeError:
                pass
        if getattr(js, "window", None) is None:
            return "browser-worker"
    if getattr(js, "window", None) is not None and getattr(js, "document", None) is not None:
        return "browser-main"
    return "server"


IS_EMSCRIPTEN: Final[bool] = _is_emscripten()
"""Whether the active Python runtime executes under Emscripten/Pyodide."""

ENVIRONMENT: Final[Literal["browser-main", "browser-worker", "server"]] = _detect_environment()
"""Active runtime environment: ``"browser-main"``, ``"browser-worker"``, or ``"server"``."""

IS_BROWSER: Final[bool] = ENVIRONMENT in ("browser-main", "browser-worker")
"""Whether the active Python runtime runs inside a browser (main thread or Web Worker)."""

IS_BROWSER_MAIN: Final[bool] = ENVIRONMENT == "browser-main"
"""Whether the active Python runtime runs on the browser main thread with DOM access."""

IS_WORKER: Final[bool] = ENVIRONMENT == "browser-worker"
"""Whether the active Python runtime executes inside a browser Web Worker."""

IS_SERVER: Final[bool] = ENVIRONMENT == "server"
"""Whether the active Python runtime runs on a server (CPython or non-browser Emscripten)."""

_live_client_cv: ContextVar[bool | None]
if "_live_client_cv" not in globals():
    _live_client_cv = ContextVar("_webcompy_live_client", default=None)

_live_client_fallback: bool = False


def _set_live_client_fallback(value: bool) -> None:
    global _live_client_fallback
    _live_client_fallback = bool(value)


def _get_live_client_fallback() -> bool:
    return _live_client_fallback


def is_live_client() -> bool:
    """Return whether execution is inside a live interactive client context.

    Resolves live-client mode using strict precedence:

    1. An explicit ``ContextVar`` binding set by an active ``RenderContext``
       or ``TestRenderer``.
    2. ``IS_BROWSER_MAIN`` on the browser main thread.
    3. A stack-restored fallback registered by an active, undisposed
       live-client ``RenderContext`` for callbacks that drop ``ContextVar``
       bindings across the FFI boundary.

    Returns:
        ``True`` when driving a live interactive client session, ``False``
        during SSR, SSG, headless test renders, or compute Web Workers.

    """
    explicit = _live_client_cv.get()
    if explicit is not None:
        return explicit
    if IS_BROWSER_MAIN:
        return True
    return _live_client_fallback
