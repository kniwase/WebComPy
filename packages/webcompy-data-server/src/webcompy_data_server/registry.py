"""Lazy connector registry with ``importlib.metadata.entry_points`` plugin discovery."""

from __future__ import annotations

import importlib
import importlib.metadata
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Final

from webcompy_data_server.secrets import ConnectionConfigError

if TYPE_CHECKING:
    from webcompy_data_server.connection import BaseConnection

CONNECTOR_ENTRY_POINT_GROUP: Final[str] = "webcompy_data.connectors"
"""Python packaging entry-point group name for third-party database connectors."""

_BUILTIN_CONNECTOR_PATHS: Final[dict[str, str]] = {
    "sql": "webcompy_data_server.connectors.sql:SQLConnection",
    "d1": "webcompy_data_server.connectors.d1:D1Connection",
    "duckdb": "webcompy_data_server.connectors.duckdb:DuckDBConnection",
    "snowflake": "webcompy_data_server.connectors.snowflake:SnowflakeConnection",
}


def _load_dotted_class(spec: str) -> type[BaseConnection[Any]]:
    if ":" not in spec:
        raise ConnectionConfigError(f"Invalid connector target {spec!r}; expected 'module.path:ClassName' format")
    module_path, attr_name = spec.split(":", 1)
    module = importlib.import_module(module_path)
    cls = getattr(module, attr_name, None)
    if cls is None or not isinstance(cls, type):
        raise ConnectionConfigError(f"Connector target {spec!r} did not resolve to a class")
    return cls


class ConnectorRegistry:
    """Registry mapping connector type names to :class:`BaseConnection` subclasses.

    Built-in connectors (``"sql"``, ``"d1"``, ``"duckdb"``, ``"snowflake"``) are
    registered by lazy dotted import path so importing ``webcompy_data_server``
    does not load optional third-party database drivers. Third-party connectors
    are discovered lazily via ``importlib.metadata.entry_points`` under the
    ``webcompy_data.connectors`` group or registered programmatically.

    Args:
        connectors: Optional initial mapping of connector type name to class or
            dotted ``"module:Class"`` path.
        include_builtins: Whether to pre-populate lazy built-in connector paths.
            Defaults to ``True``.
        discover_entry_points: Whether to inspect
            ``importlib.metadata.entry_points(group="webcompy_data.connectors")``
            when a connector type is not registered locally. Defaults to ``True``.

    """

    def __init__(
        self,
        connectors: Mapping[str, type[BaseConnection[Any]] | str] | None = None,
        *,
        include_builtins: bool = True,
        discover_entry_points: bool = True,
    ) -> None:
        self._targets: dict[str, type[BaseConnection[Any]] | str] = {}
        self._discover_entry_points = discover_entry_points
        if include_builtins:
            self._targets.update(_BUILTIN_CONNECTOR_PATHS)
        if connectors:
            for type_name, target in connectors.items():
                self.register(type_name, target)

    def register(self, type_name: str, connector_cls: type[BaseConnection[Any]] | str) -> None:
        """Register a connector class or lazy dotted path under ``type_name``.

        Args:
            type_name: Logical connector type identifier (for example,
                ``"clickhouse"``).
            connector_cls: :class:`BaseConnection` subclass or dotted
                ``"module:Class"`` string.

        Raises:
            ConnectionConfigError: If ``type_name`` is empty or ``connector_cls``
                is neither a class nor a non-empty dotted path string.

        """
        normalized = type_name.strip().lower()
        if not normalized:
            raise ConnectionConfigError("Connector type name must be a non-empty string")
        if isinstance(connector_cls, str):
            if ":" not in connector_cls:
                raise ConnectionConfigError(
                    f"Lazy connector target for {normalized!r} must use 'module:Class' format, got {connector_cls!r}"
                )
            self._targets[normalized] = connector_cls
            return
        if not isinstance(connector_cls, type):
            raise ConnectionConfigError(
                f"Connector for {normalized!r} must be a BaseConnection subclass or dotted path, "
                f"got {type(connector_cls).__name__}"
            )
        self._targets[normalized] = connector_cls

    def resolve(self, type_name: str) -> type[BaseConnection[Any]]:
        """Resolve ``type_name`` to its :class:`BaseConnection` subclass.

        Args:
            type_name: Connector type identifier to resolve.

        Returns:
            The resolved :class:`BaseConnection` subclass.

        Raises:
            ConnectionConfigError: If no connector is registered or discovered
                for ``type_name``.

        """
        normalized = type_name.strip().lower()
        target = self._targets.get(normalized)
        if target is not None:
            if isinstance(target, str):
                resolved = _load_dotted_class(target)
                self._targets[normalized] = resolved
                return resolved
            return target

        if self._discover_entry_points:
            eps = importlib.metadata.entry_points(group=CONNECTOR_ENTRY_POINT_GROUP)
            for ep in eps:
                if ep.name.strip().lower() == normalized:
                    loaded = ep.load()
                    if not isinstance(loaded, type):
                        raise ConnectionConfigError(
                            f"Entry point {ep.name!r} in group {CONNECTOR_ENTRY_POINT_GROUP!r} did not load a class"
                        )
                    self._targets[normalized] = loaded
                    return loaded

        raise ConnectionConfigError(
            f"Unknown connector type {type_name!r}; register it with register_connector() "
            f"or expose an entry point under '{CONNECTOR_ENTRY_POINT_GROUP}'"
        )

    def create(self, name: str, type_name: str, **options: Any) -> BaseConnection[Any]:
        """Instantiate a connector registered under ``type_name``.

        Args:
            name: Logical connection name.
            type_name: Connector type identifier.
            **options: Keyword arguments forwarded to the connector constructor.

        Returns:
            An initialized :class:`BaseConnection` instance.

        """
        cls = self.resolve(type_name)
        return cls(name=name, **options)

    def available_types(self) -> tuple[str, ...]:
        """Return sorted known connector type names including entry points.

        Returns:
            Sorted tuple of registered and discovered connector type names.

        """
        names = set(self._targets)
        if self._discover_entry_points:
            for ep in importlib.metadata.entry_points(group=CONNECTOR_ENTRY_POINT_GROUP):
                names.add(ep.name.strip().lower())
        return tuple(sorted(names))

    def copy(self) -> ConnectorRegistry:
        """Create an isolated shallow copy of this registry.

        Returns:
            A new :class:`ConnectorRegistry` with the same target mappings.

        """
        clone = ConnectorRegistry(include_builtins=False, discover_entry_points=self._discover_entry_points)
        clone._targets.update(self._targets)
        return clone


_DEFAULT_REGISTRY = ConnectorRegistry()


def get_default_registry() -> ConnectorRegistry:
    """Return the process default :class:`ConnectorRegistry`.

    Returns:
        The default :class:`ConnectorRegistry` instance containing built-in
        lazy paths and programmatic registrations.

    """
    return _DEFAULT_REGISTRY


def register_connector(type_name: str, connector_cls: type[BaseConnection[Any]] | str) -> None:
    """Register a custom connector class on the default :class:`ConnectorRegistry`.

    Args:
        type_name: Logical connector type identifier (for example,
            ``"clickhouse"``).
        connector_cls: :class:`BaseConnection` subclass or dotted
            ``"module:Class"`` path.

    """
    _DEFAULT_REGISTRY.register(type_name, connector_cls)


__all__ = [
    "CONNECTOR_ENTRY_POINT_GROUP",
    "ConnectorRegistry",
    "get_default_registry",
    "register_connector",
]
