"""Aggregate PyScript browser module exposing ``js``, ``pyscript``, and ``pyodide`` names."""

from __future__ import annotations

from importlib import import_module
from types import ModuleType
from typing import Any


class _PyScriptBrowserModule(ModuleType):
    def __init__(self) -> None:
        super().__init__("_module")
        self._js = import_module("js")
        self.__dict__["pyscript"] = import_module("pyscript")
        self.__dict__["pyodide"] = import_module("pyodide")

    def __getattr__(self, name: str) -> Any:
        if name.startswith("_"):
            raise AttributeError(name)
        return getattr(self._js, name)

    def __dir__(self) -> list[str]:
        return sorted(set(self.__dict__) | set(dir(self._js)))


browser = _PyScriptBrowserModule()
__all__ = ["browser"]
