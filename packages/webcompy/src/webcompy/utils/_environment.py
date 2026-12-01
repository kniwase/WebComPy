"""Runtime environment detection: ``IS_EMSCRIPTEN`` and ``ENVIRONMENT`` markers."""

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


def _get_environment() -> Literal["pyscript", "other"]:
    if _is_emscripten() and _has_pyscript():
        return "pyscript"
    return "other"


IS_EMSCRIPTEN: Final[bool] = _is_emscripten()
"""Whether the active Python runtime executes under Emscripten/Pyodide."""

ENVIRONMENT: Final[Literal["pyscript", "other"]] = _get_environment()
"""Active runtime marker, ``"pyscript"`` in the PyScript browser runtime and ``"other"`` elsewhere."""
