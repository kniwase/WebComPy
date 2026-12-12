"""Runtime environment detection: ``IS_EMSCRIPTEN``, ``IS_WORKER``, ``ENVIRONMENT``, and ``is_live_client``."""

import importlib.util
import platform
import sys
from contextvars import ContextVar
from typing import Final, Literal


def _is_emscripten() -> bool:
    return platform.system() == "Emscripten"


def _has_pyscript() -> bool:
    try:
        return importlib.util.find_spec("pyscript") is not None
    except ValueError:
        return sys.modules.get("pyscript") is not None
    except ImportError:
        return False


def _is_worker() -> bool:
    if not (_is_emscripten() and _has_pyscript()):
        return False
    import pyscript  # type: ignore[import-not-found]

    running_in_worker = getattr(pyscript, "RUNNING_IN_WORKER", None)
    if running_in_worker is None:
        context = getattr(pyscript, "context", None)
        running_in_worker = getattr(context, "RUNNING_IN_WORKER", False)
    return bool(running_in_worker)


def _get_environment() -> Literal["pyscript", "other"]:
    if _is_emscripten() and _has_pyscript() and not _is_worker():
        return "pyscript"
    return "other"


IS_EMSCRIPTEN: Final[bool] = _is_emscripten()
"""Whether the active Python runtime executes under Emscripten/Pyodide."""

IS_WORKER: Final[bool] = _is_worker()
"""Whether the active Python runtime executes inside a PyScript Web Worker."""

ENVIRONMENT: Final[Literal["pyscript", "other"]] = _get_environment()
"""Active runtime marker, ``"pyscript"`` on the PyScript browser main thread and ``"other"`` elsewhere."""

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
    2. ``ENVIRONMENT == "pyscript"`` on the PyScript browser main thread.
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
    if ENVIRONMENT == "pyscript":
        return True
    return _live_client_fallback
