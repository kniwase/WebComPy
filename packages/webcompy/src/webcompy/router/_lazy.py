"""Lazy route resolution creating component generators on demand."""

from __future__ import annotations

import importlib
from typing import Any

from webcompy.components._generator import _UNSET, ComponentGenerator
from webcompy.components._libs import generate_id
from webcompy.router._pages import WebComPyRouterException
from webcompy.utils._environment import is_live_client


class LazyComponentGenerator(ComponentGenerator):
    """A ``ComponentGenerator`` that resolves its real generator on demand.

    The underlying generator is imported lazily at ``"module:Attribute"``
    on first use, keeping the route module out of the initial bundle.
    Attribute lookups and style handling delegate to the resolved
    generator.

    Args:
        import_path: ``"module:Attribute"`` path of the generator.
        caller_file: Path of the file that declared the lazy route.

    Attributes:
        scoped_style: Compiled scoped style declarations, resolved from
            the underlying generator.

    """

    _import_path: str
    _caller_file: str
    _resolved: ComponentGenerator | None
    _resolve_error: bool

    def __init__(self, import_path: str, caller_file: str) -> None:
        self._import_path = import_path
        self._caller_file = caller_file
        self._resolved = None
        self._resolve_error = False
        attr_name = import_path.rsplit(":", 1)[-1]
        self._name = attr_name
        self._cid = generate_id(attr_name)
        self._style = {}
        self._component_def = None
        self._registered = False
        self._registered_app = None

    def _resolve(self) -> ComponentGenerator:
        if self._resolved is None:
            module_path, attr_name = self._import_path.rsplit(":", 1)
            module = importlib.import_module(module_path)
            resolved = getattr(module, attr_name)
            if not isinstance(resolved, ComponentGenerator):
                raise WebComPyRouterException(f"'{self._import_path}' is not a ComponentGenerator")
            self._resolved = resolved
            self._component_def = resolved._component_def
            self._name = resolved._name
            self._cid = resolved._id
            self._style = resolved._style
            self._registered = resolved._registered
            self._registered_app = resolved._registered_app
            self._display = resolved._display
        assert self._resolved is not None
        self._resolved._try_register()
        return self._resolved

    def _preload(self) -> None:
        try:
            self._resolve()
        except Exception:
            self._resolve_error = True
            if is_live_client():
                from webcompy.logging import warn

                warn(f"[WebComPy] Failed to preload lazy route '{self._import_path}'")

    def __call__(self, props: Any = _UNSET, /, *, slots=None, key=None, **kw_props):
        resolved = self._resolve()
        if props is _UNSET:
            return resolved(slots=slots, key=key, **kw_props)
        return resolved(props, slots=slots, key=key, **kw_props)

    def __getattr__(self, name: str):
        return getattr(self._resolve(), name)

    @property
    def scoped_style(self):
        """Scoped component style of the resolved generator.

        Returns:
            The scoped style mapping of the underlying generator.

        """
        return self._resolve().scoped_style

    @scoped_style.setter
    def scoped_style(self, value):
        self._resolve().scoped_style = value


def lazy(import_path: str, caller_file: str) -> ComponentGenerator:
    """Create a lazily-resolved component generator for a route.

    Args:
        import_path: ``"module:Attribute"`` path of the generator to
            resolve on demand.
        caller_file: Path of the file declaring the lazy route.

    Returns:
        A ``LazyComponentGenerator`` resolving ``import_path`` on first use.

    Raises:
        WebComPyRouterException: If ``import_path`` is not in the
            ``"module:Attribute"`` form, uses a relative module path, or
            ``caller_file`` is empty.

    """
    if ":" not in import_path:
        raise WebComPyRouterException(f"lazy() import_path must be 'module:Attribute' format, got: {import_path!r}")
    module_path, attr_name = import_path.rsplit(":", 1)
    if not module_path or not attr_name:
        raise WebComPyRouterException(
            f"lazy() import_path must have non-empty module and attribute, got: {import_path!r}"
        )
    if module_path.startswith("."):
        raise WebComPyRouterException(
            f"lazy() import_path does not support relative module paths, got: {import_path!r}"
        )
    if not caller_file:
        raise WebComPyRouterException("lazy() caller_file must not be empty")
    return LazyComponentGenerator(import_path, caller_file)
