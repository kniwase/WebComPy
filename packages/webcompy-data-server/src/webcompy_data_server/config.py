"""TOML configuration loader, 5-tier precedence resolver, and env-var overrides."""

from __future__ import annotations

import json
import math
import os
import re
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from types import EllipsisType
from typing import TYPE_CHECKING, Any, Final, Literal, cast

from webcompy_data_server.secrets import (
    ConnectionConfigError,
    SecretValue,
    is_secret_field,
    load_secret_file,
    redact_dsn,
    secret_field_for_file_field,
)

if TYPE_CHECKING:
    from webcompy_data_server.registry import ConnectorRegistry

CONNECTIONS_FILE_ENV: Final[str] = "WEBCOMPY_CONNECTIONS_FILE"
"""Environment variable overriding the ``connections.toml`` discovery path."""

CONN_ENV_PREFIX: Final[str] = "WEBCOMPY_CONN_"
"""Environment variable prefix for per-connection overrides."""

CacheScope = Literal["global", "user", "none"]
"""Server-side query cache isolation scope."""

ConnectionScope = Literal["singleton", "request"]
"""Connection lifecycle scope managed by :class:`DataServerPlugin`."""

_VALID_CACHE_SCOPES: Final[frozenset[str]] = frozenset({"global", "user", "none"})
_VALID_CONNECTION_SCOPES: Final[frozenset[str]] = frozenset({"singleton", "request"})
_CONN_NAME_RE = re.compile(r"^[A-Za-z0-9_]+$")
_ENV_PLACEHOLDER_RE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?::-([^}]*))?\}")

_DEFAULTS_FIELDS: Final[dict[str, type[Any]]] = {
    "default_ttl": float,
    "cache_scope": str,
    "timeout_seconds": float,
    "max_retries": int,
    "strict_permissions": bool,
}

_COMMON_CONNECTION_FIELDS: Final[dict[str, type[Any]]] = {
    "type": str,
    "scope": str,
    "default_ttl": float,
    "cache_scope": str,
    "timeout_seconds": float,
    "max_retries": int,
    "strict_permissions": bool,
    "external_config_fallback": bool,
}

_BOOL_TRUE_VALUES: Final[frozenset[str]] = frozenset({"true", "1", "yes", "on"})
_BOOL_FALSE_VALUES: Final[frozenset[str]] = frozenset({"false", "0", "no", "off"})

_BUILTIN_FALLBACK_SCHEMAS: Final[dict[str, dict[str, type[Any]]]] = {
    "sql": {
        "url": str,
        "read_url": str,
        "pool_size": int,
        "max_overflow": int,
        "pool_recycle": int,
        "pool_pre_ping": bool,
        "isolation_level": str,
        "echo": bool,
        "connect_args": dict,
        "chunk_size": int,
        "password": SecretValue,
    },
    "d1": {
        "mode": str,
        "account_id": str,
        "database_id": str,
        "api_token": SecretValue,
        "api_base_url": str,
        "endpoint_url": str,
        "headers": dict,
        "retry_mutations": bool,
        "backoff_base_seconds": float,
    },
    "duckdb": {
        "path": str,
        "read_only": bool,
        "pragmas": dict,
        "max_workers": int,
        "chunk_size": int,
    },
    "snowflake": {
        "auth_mode": str,
        "account": str,
        "user": str,
        "role": str,
        "warehouse": str,
        "database": str,
        "schema": str,
        "host": str,
        "password": SecretValue,
        "token": SecretValue,
        "private_key": SecretValue,
        "private_key_passphrase": SecretValue,
        "spcs_token_file": str,
        "connection_name": str,
        "max_workers": int,
        "session_parameters": dict,
    },
}


@dataclass(frozen=True)
class ConnectionsDefaults:
    """Default connection settings parsed from the ``[defaults]`` TOML table.

    Args:
        default_ttl: Default query cache TTL in seconds. Defaults to ``0.0``.
        cache_scope: Default cache scope (``"global"``, ``"user"``, or ``"none"``).
        timeout_seconds: Default per-call timeout in seconds. Defaults to ``30.0``.
        max_retries: Default retry limit for transient query errors. Defaults to ``0``.
        strict_permissions: Whether overly permissive POSIX secret files fail startup.

    Attributes:
        default_ttl: Default query cache TTL in seconds.
        cache_scope: Default cache scope literal.
        timeout_seconds: Default per-call timeout in seconds.
        max_retries: Default maximum retry count.
        strict_permissions: Strict POSIX permission enforcement flag.

    """

    default_ttl: float = 0.0
    cache_scope: CacheScope = "user"
    timeout_seconds: float = 30.0
    max_retries: int = 0
    strict_permissions: bool = False

    def __post_init__(self) -> None:
        if self.cache_scope not in _VALID_CACHE_SCOPES:
            raise ConnectionConfigError(
                f"Invalid default cache_scope {self.cache_scope!r}; expected one of {sorted(_VALID_CACHE_SCOPES)}"
            )
        if isinstance(self.default_ttl, bool) or not math.isfinite(self.default_ttl) or self.default_ttl < 0:
            raise ConnectionConfigError(f"default_ttl must be a finite non-negative number, got {self.default_ttl!r}")
        if (
            isinstance(self.timeout_seconds, bool)
            or not math.isfinite(self.timeout_seconds)
            or self.timeout_seconds <= 0
        ):
            raise ConnectionConfigError(
                f"timeout_seconds must be a finite positive number, got {self.timeout_seconds!r}"
            )
        if isinstance(self.max_retries, bool) or self.max_retries < 0:
            raise ConnectionConfigError(f"max_retries must be a non-negative integer, got {self.max_retries!r}")


@dataclass(frozen=True)
class ConnectionEntryConfig:
    """Resolved, validated configuration for a single named database connection.

    Args:
        name: Logical connection name.
        type: Registered connector type identifier (for example, ``"sql"``).
        options: Resolved connector options with secrets wrapped in :class:`SecretValue`.
        source_dir: Base directory used to resolve relative paths.

    Attributes:
        name: Logical connection name.
        type: Registered connector type identifier.
        options: Resolved option mapping.
        source_dir: Base directory used to resolve relative paths.

    """

    name: str
    type: str
    options: Mapping[str, Any] = field(default_factory=dict)
    source_dir: Path = field(default_factory=Path.cwd)

    def __repr__(self) -> str:
        safe_options: dict[str, Any] = {}
        for key, value in self.options.items():
            if isinstance(value, SecretValue):
                safe_options[key] = repr(value)
            elif isinstance(value, str):
                safe_options[key] = redact_dsn(value)
            else:
                safe_options[key] = value
        return (
            f"ConnectionEntryConfig(name={self.name!r}, type={self.type!r}, "
            f"options={safe_options!r}, source_dir={str(self.source_dir)!r})"
        )


@dataclass(frozen=True)
class ConnectionsConfig:
    """Top-level resolved configuration loaded from ``connections.toml``, env, and kwargs.

    Args:
        defaults: Parsed ``[defaults]`` table values.
        connections: Mapping of connection name to :class:`ConnectionEntryConfig`.
        source_file: Resolved path to the loaded ``connections.toml``, or ``None``.

    Attributes:
        defaults: Parsed defaults section.
        connections: Mapping of connection name to resolved configuration.
        source_file: Path to the loaded TOML file, if any.

    """

    defaults: ConnectionsDefaults = field(default_factory=ConnectionsDefaults)
    connections: Mapping[str, ConnectionEntryConfig] = field(default_factory=dict)
    source_file: Path | None = None


def _validate_connection_name(name: str) -> None:
    if not name or "__" in name or not _CONN_NAME_RE.match(name):
        raise ConnectionConfigError(
            f"Invalid connection name {name!r}: names must match ^[A-Za-z0-9_]+$ and must not contain '__'"
        )


def _expand_env_string(value: str, environ: Mapping[str, str], *, context: str) -> str:
    def _replace(match: re.Match[str]) -> str:
        var_name = match.group(1)
        default_val = match.group(2)
        env_val = environ.get(var_name)
        if env_val is not None and env_val != "":
            return env_val
        if default_val is not None:
            return default_val
        raise ConnectionConfigError(f"Missing required environment variable '{var_name}' referenced in {context}")

    return _ENV_PLACEHOLDER_RE.sub(_replace, value)


def _expand_env_value(value: Any, environ: Mapping[str, str], *, context: str) -> Any:
    if isinstance(value, str):
        return _expand_env_string(value, environ, context=context)
    if isinstance(value, list):
        return [_expand_env_value(item, environ, context=context) for item in value]
    if isinstance(value, Mapping):
        return {k: _expand_env_value(v, environ, context=f"{context}.{k}") for k, v in value.items()}
    return value


def _coerce_env_scalar(raw: str, expected_type: type[Any], *, context: str) -> Any:
    if expected_type is bool:
        lowered = raw.strip().lower()
        if lowered in _BOOL_TRUE_VALUES:
            return True
        if lowered in _BOOL_FALSE_VALUES:
            return False
        raise ConnectionConfigError(
            f"Invalid boolean value {raw!r} for {context}; expected one of true/1/yes/on or false/0/no/off"
        )
    if expected_type is int:
        try:
            return int(raw.strip())
        except ValueError as err:
            raise ConnectionConfigError(f"Invalid integer value {raw!r} for {context}") from err
    if expected_type is float:
        try:
            parsed = float(raw.strip())
        except ValueError as err:
            raise ConnectionConfigError(f"Invalid float value {raw!r} for {context}") from err
        if not math.isfinite(parsed):
            raise ConnectionConfigError(f"Non-finite float value {raw!r} for {context}")
        return parsed
    if expected_type is dict:
        try:
            parsed_obj = json.loads(raw)
        except json.JSONDecodeError as err:
            raise ConnectionConfigError(f"Invalid JSON object value for {context}: {err}") from err
        if not isinstance(parsed_obj, dict):
            raise ConnectionConfigError(f"Expected JSON object for {context}, got {type(parsed_obj).__name__}")
        return parsed_obj
    if expected_type is SecretValue:
        return SecretValue(raw)
    return raw


def _coerce_nested_env_value(raw: str) -> Any:
    lowered = raw.strip().lower()
    if lowered in ("true", "false"):
        return lowered == "true"
    return raw


def _coerce_typed_value(value: Any, expected_type: type[Any], *, context: str) -> Any:
    if expected_type is SecretValue:
        if isinstance(value, SecretValue):
            return value
        if isinstance(value, (str, bytes)):
            return SecretValue(value)
        raise ConnectionConfigError(f"Expected secret str/bytes for {context}, got {type(value).__name__}")
    if expected_type is bool:
        if isinstance(value, bool):
            return value
        raise ConnectionConfigError(f"Expected bool for {context}, got {type(value).__name__}")
    if expected_type is int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise ConnectionConfigError(f"Expected int for {context}, got {type(value).__name__}")
        return value
    if expected_type is float:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ConnectionConfigError(f"Expected float for {context}, got {type(value).__name__}")
        val = float(value)
        if not math.isfinite(val):
            raise ConnectionConfigError(f"Non-finite float value for {context}")
        return val
    if expected_type is dict:
        if not isinstance(value, Mapping):
            raise ConnectionConfigError(f"Expected mapping for {context}, got {type(value).__name__}")
        return dict(value)
    if expected_type is str:
        if isinstance(value, Path):
            return str(value)
        if not isinstance(value, str):
            raise ConnectionConfigError(f"Expected str for {context}, got {type(value).__name__}")
        return value
    return value


def _discover_toml_path(
    file_path: str | Path | EllipsisType | None,
    *,
    base_dir: Path,
    environ: Mapping[str, str],
) -> Path | None:
    if file_path is None:
        return None
    if not isinstance(file_path, EllipsisType):
        explicit = Path(file_path)
        if not explicit.is_absolute():
            explicit = base_dir / explicit
        if not explicit.is_file():
            raise ConnectionConfigError(f"Connections configuration file not found: {explicit}")
        return explicit.resolve()

    if CONNECTIONS_FILE_ENV in environ:
        env_path = environ[CONNECTIONS_FILE_ENV]
        if env_path == "":
            return None
        candidate = Path(env_path)
        if not candidate.is_absolute():
            candidate = base_dir / candidate
        if not candidate.is_file():
            raise ConnectionConfigError(
                f"Connections file specified by {CONNECTIONS_FILE_ENV} does not exist: {candidate}"
            )
        return candidate.resolve()

    for rel in ("connections.toml", ".webcompy/connections.toml"):
        candidate = base_dir / rel
        if candidate.is_file():
            return candidate.resolve()
    return None


def _parse_env_overrides(environ: Mapping[str, str]) -> dict[str, dict[str, Any]]:
    overrides: dict[str, dict[str, Any]] = {}
    for env_key, env_val in sorted(environ.items()):
        if not env_key.startswith(CONN_ENV_PREFIX):
            continue
        remainder = env_key[len(CONN_ENV_PREFIX) :]
        parts = remainder.split("__")
        if len(parts) < 2 or any(not p for p in parts):
            raise ConnectionConfigError(
                f"Malformed connection override environment variable {env_key!r}; "
                "expected WEBCOMPY_CONN_<NAME>__<FIELD>[__<SUBFIELD>]"
            )
        conn_name = parts[0].lower()
        _validate_connection_name(conn_name)
        field_name = parts[1].lower()
        entry = overrides.setdefault(conn_name, {})
        if len(parts) == 2:
            entry[field_name] = env_val
        elif len(parts) == 3:
            sub_name = parts[2].lower()
            existing = entry.get(field_name)
            if existing is None:
                entry[field_name] = {sub_name: env_val}
            elif isinstance(existing, dict):
                existing[sub_name] = env_val
            else:
                raise ConnectionConfigError(
                    f"Conflicting scalar and nested environment overrides for connection {conn_name!r} field {field_name!r}"
                )
        else:
            raise ConnectionConfigError(
                f"Unsupported nesting depth in environment variable {env_key!r}; at most one subfield level is supported"
            )
    return overrides


def _check_tier_secret_file_conflicts(tier_data: Mapping[str, Any], *, conn_name: str, tier_label: str) -> None:
    for key in tier_data:
        base = secret_field_for_file_field(key)
        if base is not None and base in tier_data:
            raise ConnectionConfigError(
                f"Connection {conn_name!r} specifies both {base!r} and {key!r} at the same {tier_label} tier"
            )


def _merge_tier(
    merged: dict[str, Any],
    sources: dict[str, str],
    tier_data: Mapping[str, Any],
    *,
    tier_label: str,
) -> None:
    for key, value in tier_data.items():
        base = secret_field_for_file_field(key)
        if base is not None and base in merged:
            merged.pop(base, None)
            sources.pop(base, None)
        elif is_secret_field(key):
            file_companion = f"{key}_file"
            if file_companion in merged:
                merged.pop(file_companion, None)
                sources.pop(file_companion, None)

        if isinstance(value, Mapping) and isinstance(merged.get(key), Mapping):
            combined = dict(merged[key])
            combined.update(value)
            merged[key] = combined
            sources[key] = tier_label
        else:
            merged[key] = value
            sources[key] = tier_label


def _resolve_schema_for_type(
    conn_type: str,
    *,
    registry: ConnectorRegistry | None,
    schemas: Mapping[str, Mapping[str, type[Any]]] | None,
) -> dict[str, type[Any]]:
    if schemas is not None and conn_type in schemas:
        return dict(schemas[conn_type])
    if registry is not None:
        cls = registry.resolve(conn_type)
        cls_schema = getattr(cls, "config_schema", None)
        if isinstance(cls_schema, Mapping):
            return dict(cls_schema)
    if conn_type in _BUILTIN_FALLBACK_SCHEMAS:
        return dict(_BUILTIN_FALLBACK_SCHEMAS[conn_type])
    from webcompy_data_server.registry import get_default_registry

    default_registry = get_default_registry()
    cls = default_registry.resolve(conn_type)
    cls_schema = getattr(cls, "config_schema", None)
    if isinstance(cls_schema, Mapping):
        return dict(cls_schema)
    return {}


def _is_relative_path_field(field_name: str) -> bool:
    return field_name == "path" or field_name.endswith("_file")


def _resolve_relative_path(raw: str, *, anchor_dir: Path) -> str:
    if raw == ":memory:" or raw.startswith("file:"):
        return raw
    path = Path(raw)
    if path.is_absolute():
        return str(path)
    return str((anchor_dir / path).resolve())


def load_connections_config(
    *,
    file_path: str | Path | EllipsisType | None = ...,
    base_dir: str | Path | None = None,
    load_env: bool = True,
    environ: Mapping[str, str] | None = None,
    overrides: Mapping[str, Mapping[str, Any]] | None = None,
    registry: ConnectorRegistry | None = None,
    schemas: Mapping[str, Mapping[str, type[Any]]] | None = None,
) -> ConnectionsConfig:
    """Load and validate connection configurations using 5-tier precedence.

    Discovery order when ``file_path`` is omitted (``...``):

    1. ``WEBCOMPY_CONNECTIONS_FILE`` environment variable (empty string disables
       file loading; nonexistent explicit path raises
       :class:`ConnectionConfigError`).
    2. ``./connections.toml`` relative to ``base_dir``.
    3. ``./.webcompy/connections.toml`` relative to ``base_dir``.

    Passing ``file_path=None`` disables file discovery completely.

    Precedence order from highest to lowest:

    1. Explicit Python keyword overrides (``overrides``).
    2. ``WEBCOMPY_CONN_<NAME>__<FIELD>[__<SUBFIELD>]`` environment variables
       (when ``load_env=True``).
    3. ``[connections.<name>]`` merged over ``[defaults]`` in ``connections.toml``.
    4. Opt-in external connector configuration (``external_config_fallback=True``).
    5. Connector schema defaults.

    Args:
        file_path: Explicit TOML file path, ``None`` to disable file loading, or
            ``...`` to auto-discover.
        base_dir: Base directory for file discovery and env-relative paths.
            Defaults to :meth:`Path.cwd`.
        load_env: Whether to read ``WEBCOMPY_CONNECTIONS_FILE`` and
            ``WEBCOMPY_CONN_*`` environment variables. Defaults to ``True``.
        environ: Optional environment mapping overriding ``os.environ``.
        overrides: Optional mapping of connection name to explicit Python
            keyword overrides (tier 1).
        registry: Optional :class:`ConnectorRegistry` used to resolve connector
            schemas.
        schemas: Optional explicit mapping of connector type name to allowed
            field-type mapping.

    Returns:
        A validated :class:`ConnectionsConfig` instance.

    Raises:
        ConnectionConfigError: If TOML parsing fails, an unknown key or invalid
            connection name is encountered, a required ``${ENV}`` variable is
            unset, a type coercion fails, or a ``*_file`` secret check fails.

    """
    if environ is not None:
        env_map: Mapping[str, str] = environ
    elif load_env:
        env_map = os.environ
    else:
        env_map = {}
    resolved_base_dir = Path(base_dir).resolve() if base_dir is not None else Path.cwd().resolve()

    effective_env_for_discovery = env_map if load_env else {}
    toml_path = _discover_toml_path(file_path, base_dir=resolved_base_dir, environ=effective_env_for_discovery)

    raw_defaults: dict[str, Any] = {}
    raw_toml_connections: dict[str, dict[str, Any]] = {}
    if toml_path is not None:
        try:
            parsed = tomllib.loads(toml_path.read_text(encoding="utf-8"))
        except (OSError, tomllib.TOMLDecodeError) as err:
            raise ConnectionConfigError(f"Failed to parse connections file '{toml_path}': {err}") from err

        allowed_top_keys = {"defaults", "connections"}
        unknown_top = sorted(set(parsed.keys()) - allowed_top_keys)
        if unknown_top:
            raise ConnectionConfigError(f"Unknown top-level section(s) in '{toml_path}': {', '.join(unknown_top)}")

        defaults_table = parsed.get("defaults", {})
        if not isinstance(defaults_table, dict):
            raise ConnectionConfigError(f"[defaults] in '{toml_path}' must be a TOML table")
        for key, raw_val in defaults_table.items():
            if key not in _DEFAULTS_FIELDS:
                raise ConnectionConfigError(f"Unknown key {key!r} in [defaults] of '{toml_path}'")
            expanded = _expand_env_value(raw_val, env_map, context=f"defaults.{key}")
            raw_defaults[key] = _coerce_typed_value(expanded, _DEFAULTS_FIELDS[key], context=f"defaults.{key}")

        conns_table = parsed.get("connections", {})
        if not isinstance(conns_table, dict):
            raise ConnectionConfigError(f"[connections] in '{toml_path}' must be a TOML table")
        for conn_name, entry_table in conns_table.items():
            _validate_connection_name(conn_name)
            if not isinstance(entry_table, dict):
                raise ConnectionConfigError(f"[connections.{conn_name}] in '{toml_path}' must be a TOML table")
            expanded_entry = {
                k: _expand_env_value(v, env_map, context=f"connections.{conn_name}.{k}") for k, v in entry_table.items()
            }
            _check_tier_secret_file_conflicts(expanded_entry, conn_name=conn_name, tier_label="connections.toml")
            raw_toml_connections[conn_name] = expanded_entry

    defaults = ConnectionsDefaults(
        default_ttl=cast("float", raw_defaults.get("default_ttl", 0.0)),
        cache_scope=cast("CacheScope", raw_defaults.get("cache_scope", "user")),
        timeout_seconds=cast("float", raw_defaults.get("timeout_seconds", 30.0)),
        max_retries=cast("int", raw_defaults.get("max_retries", 0)),
        strict_permissions=cast("bool", raw_defaults.get("strict_permissions", False)),
    )

    env_overrides = _parse_env_overrides(env_map) if load_env else {}
    for conn_name, env_fields in env_overrides.items():
        _check_tier_secret_file_conflicts(env_fields, conn_name=conn_name, tier_label="environment")

    kwarg_overrides: dict[str, dict[str, Any]] = {}
    if overrides:
        for conn_name, kw_fields in overrides.items():
            _validate_connection_name(conn_name)
            kw_dict = dict(kw_fields)
            _check_tier_secret_file_conflicts(kw_dict, conn_name=conn_name, tier_label="kwargs")
            kwarg_overrides[conn_name] = kw_dict

    all_names = sorted(set(raw_toml_connections) | set(env_overrides) | set(kwarg_overrides))
    toml_anchor_dir = toml_path.parent if toml_path is not None else resolved_base_dir
    resolved_connections: dict[str, ConnectionEntryConfig] = {}

    for conn_name in all_names:
        merged: dict[str, Any] = {
            "default_ttl": defaults.default_ttl,
            "cache_scope": defaults.cache_scope,
            "timeout_seconds": defaults.timeout_seconds,
            "max_retries": defaults.max_retries,
            "strict_permissions": defaults.strict_permissions,
        }
        sources: dict[str, str] = dict.fromkeys(merged, "defaults")

        if conn_name in raw_toml_connections:
            _merge_tier(merged, sources, raw_toml_connections[conn_name], tier_label="toml")
        if conn_name in env_overrides:
            _merge_tier(merged, sources, env_overrides[conn_name], tier_label="env")
        if conn_name in kwarg_overrides:
            _merge_tier(merged, sources, kwarg_overrides[conn_name], tier_label="kwargs")

        conn_type = merged.get("type")
        if not isinstance(conn_type, str) or not conn_type.strip():
            raise ConnectionConfigError(f"Connection {conn_name!r} is missing required 'type' field")
        conn_type = conn_type.strip()

        connector_schema = _resolve_schema_for_type(conn_type, registry=registry, schemas=schemas)
        allowed_fields: dict[str, type[Any]] = dict(_COMMON_CONNECTION_FIELDS)
        allowed_fields.update(connector_schema)

        for key in list(allowed_fields):
            if is_secret_field(key):
                allowed_fields.setdefault(f"{key}_file", str)

        for key in merged:
            if key not in allowed_fields:
                raise ConnectionConfigError(
                    f"Unknown configuration key {key!r} for connection {conn_name!r} (type={conn_type!r})"
                )

        typed_options: dict[str, Any] = {}
        for key, value in merged.items():
            if key == "type":
                continue
            expected_type = allowed_fields[key]
            source_tier = sources.get(key, "defaults")
            context = f"connections.{conn_name}.{key}"

            if source_tier == "env":
                if isinstance(value, dict):
                    if expected_type is not dict:
                        raise ConnectionConfigError(
                            f"Nested environment override is not valid for non-mapping field {context}"
                        )
                    coerced_dict: dict[str, Any] = {}
                    for sub_k, sub_v in value.items():
                        coerced_dict[sub_k] = _coerce_nested_env_value(sub_v) if isinstance(sub_v, str) else sub_v
                    coerced_val: Any = coerced_dict
                else:
                    coerced_val = _coerce_env_scalar(str(value), expected_type, context=context)
            else:
                coerced_val = _coerce_typed_value(value, expected_type, context=context)

            if _is_relative_path_field(key) and isinstance(coerced_val, str):
                anchor = toml_anchor_dir if source_tier == "toml" else resolved_base_dir
                coerced_val = _resolve_relative_path(coerced_val, anchor_dir=anchor)

            if is_secret_field(key) and not isinstance(coerced_val, SecretValue) and coerced_val is not None:
                coerced_val = SecretValue(coerced_val)

            typed_options[key] = coerced_val

        strict_perms = bool(typed_options.get("strict_permissions", defaults.strict_permissions))
        for key in list(typed_options):
            base_secret = secret_field_for_file_field(key)
            if base_secret is None:
                continue
            secret_path = typed_options.pop(key)
            preserve_nl = base_secret == "private_key"
            typed_options[base_secret] = load_secret_file(
                secret_path,
                strict_permissions=strict_perms,
                preserve_newlines=preserve_nl,
            )

        scope_val = typed_options.get("scope")
        if scope_val is not None and scope_val not in _VALID_CONNECTION_SCOPES:
            raise ConnectionConfigError(
                f"Invalid scope {scope_val!r} for connection {conn_name!r}; expected 'singleton' or 'request'"
            )
        cache_scope_val = typed_options.get("cache_scope")
        if cache_scope_val is not None and cache_scope_val not in _VALID_CACHE_SCOPES:
            raise ConnectionConfigError(
                f"Invalid cache_scope {cache_scope_val!r} for connection {conn_name!r}; "
                f"expected one of {sorted(_VALID_CACHE_SCOPES)}"
            )

        resolved_connections[conn_name] = ConnectionEntryConfig(
            name=conn_name,
            type=conn_type,
            options=typed_options,
            source_dir=toml_anchor_dir if conn_name in raw_toml_connections else resolved_base_dir,
        )

    return ConnectionsConfig(
        defaults=defaults,
        connections=resolved_connections,
        source_file=toml_path,
    )


__all__ = [
    "CONNECTIONS_FILE_ENV",
    "CONN_ENV_PREFIX",
    "CacheScope",
    "ConnectionEntryConfig",
    "ConnectionScope",
    "ConnectionsConfig",
    "ConnectionsDefaults",
    "load_connections_config",
]
