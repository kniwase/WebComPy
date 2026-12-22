"""Direct Pyodide browser proxy and shared FFI helpers (``browser`` is ``None`` off-main-thread)."""

from __future__ import annotations

import sys
from importlib import import_module
from types import ModuleType
from typing import Any

from webcompy.utils._environment import IS_BROWSER_MAIN as _IS_BROWSER_MAIN

_MISSING = object()


class _PyodideBrowserModule(ModuleType):
    def __init__(self) -> None:
        super().__init__("_webcompy_browser")
        self._js = import_module("js")
        self.__dict__["pyodide"] = import_module("pyodide")

    def __getattr__(self, name: str) -> Any:
        if name.startswith("_"):
            raise AttributeError(name)
        return getattr(self._js, name)

    def __dir__(self) -> list[str]:
        return sorted(set(self.__dict__) | set(dir(self._js)))


def to_js_object(value: Any) -> Any:
    """Convert a Python value to a JavaScript value using plain objects for dicts.

    Args:
        value: Python object, sequence, or mapping to convert via ``pyodide.ffi.to_js``.

    Returns:
        Converted JavaScript value (``Object`` for Python mappings).

    """
    js_mod = import_module("js")
    pyodide_ffi = import_module("pyodide.ffi")
    return pyodide_ffi.to_js(value, dict_converter=js_mod.Object.fromEntries)


def is_js_none(value: Any) -> bool:
    """Return whether ``value`` represents Python ``None``, JS ``null``, or JS ``undefined``.

    Args:
        value: Arbitrary Python or Pyodide JS proxy value to inspect.

    Returns:
        ``True`` if ``value`` is ``None``, ``pyodide.ffi.jsnull``, or ``js.undefined``;
        otherwise ``False``.

    """
    if value is None:
        return True
    pyodide_ffi = sys.modules.get("pyodide.ffi")
    if pyodide_ffi is not None:
        jsnull = getattr(pyodide_ffi, "jsnull", _MISSING)
        if jsnull is not _MISSING and value is jsnull:
            return True
    js_mod = sys.modules.get("js")
    if js_mod is not None:
        undef = getattr(js_mod, "undefined", _MISSING)
        if undef is not _MISSING and value is undef:
            return True
    return False


browser: _PyodideBrowserModule | None = _PyodideBrowserModule() if _IS_BROWSER_MAIN else None

__all__ = ["browser", "is_js_none", "to_js_object"]
