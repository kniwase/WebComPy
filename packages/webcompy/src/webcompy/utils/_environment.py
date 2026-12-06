"""Runtime environment detection: ``IS_EMSCRIPTEN``, ``IS_WORKER``, and ``ENVIRONMENT`` markers."""

import importlib.util
import platform
import sys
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
