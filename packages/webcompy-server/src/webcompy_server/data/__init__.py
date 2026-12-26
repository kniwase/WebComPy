"""CPython server data glue, fail-closed caching, DataServerPlugin, PEP 249 DBAPIConnection, and AsyncClientConnection.

LLM-friendly documentation is published at https://webcompy.net/llms.txt
(compact: https://webcompy.net/llms-small.txt, full: https://webcompy.net/llms-full.txt).
"""

from __future__ import annotations

from webcompy_server.data.async_client import (
    AsyncClientConnection,
    AsyncCloseFn,
    AsyncHealthcheckFn,
    AsyncOpenFn,
    AsyncRequestScopeFn,
)
from webcompy_server.data.cache import (
    GLOBAL_PRINCIPAL_KEY,
    CacheEntry,
    InMemoryServerCacheBackend,
    PrincipalResolver,
    ServerCacheBackend,
    ServerCacheKey,
    ServerCacheStore,
)
from webcompy_server.data.config import (
    CONN_ENV_PREFIX,
    CONNECTIONS_FILE_ENV,
    CacheScope,
    ConnectionEntryConfig,
    ConnectionsConfig,
    ConnectionScope,
    ConnectionsDefaults,
    load_connections_config,
)
from webcompy_server.data.connection import (
    DATA_CONNECTIONS_KEY,
    SERVER_CACHE_STORE_KEY,
    BaseConnection,
    DeclarativeBinding,
    bind_mutation,
    bind_query,
    bind_streaming_query,
    get_registry_bindings,
    get_server_cache_store,
    inject_connection,
)
from webcompy_server.data.dbapi import (
    DBAPIBorrow,
    DBAPIConnection,
    DBAPIConnectionProto,
    DBAPICursorProto,
    DBAPIFactory,
    SQLiteConnection,
)
from webcompy_server.data.plugin import DataServerPlugin
from webcompy_server.data.registry import (
    CONNECTOR_ENTRY_POINT_GROUP,
    ConnectorRegistry,
    get_default_registry,
    register_connector,
)
from webcompy_server.data.secrets import (
    ConnectionConfigError,
    SecretValue,
    SecurityWarning,
    is_secret_field,
    load_secret_file,
    redact_dsn,
    sanitize_error_message,
)
from webcompy_server.data.tickets import PresignedUrlProvider, build_dataset_ticket

__all__ = [
    "CONNECTIONS_FILE_ENV",
    "CONNECTOR_ENTRY_POINT_GROUP",
    "CONN_ENV_PREFIX",
    "DATA_CONNECTIONS_KEY",
    "GLOBAL_PRINCIPAL_KEY",
    "SERVER_CACHE_STORE_KEY",
    "AsyncClientConnection",
    "AsyncCloseFn",
    "AsyncHealthcheckFn",
    "AsyncOpenFn",
    "AsyncRequestScopeFn",
    "BaseConnection",
    "CacheEntry",
    "CacheScope",
    "ConnectionConfigError",
    "ConnectionEntryConfig",
    "ConnectionScope",
    "ConnectionsConfig",
    "ConnectionsDefaults",
    "ConnectorRegistry",
    "DBAPIBorrow",
    "DBAPIConnection",
    "DBAPIConnectionProto",
    "DBAPICursorProto",
    "DBAPIFactory",
    "DataServerPlugin",
    "DeclarativeBinding",
    "InMemoryServerCacheBackend",
    "PresignedUrlProvider",
    "PrincipalResolver",
    "SQLiteConnection",
    "SecretValue",
    "SecurityWarning",
    "ServerCacheBackend",
    "ServerCacheKey",
    "ServerCacheStore",
    "bind_mutation",
    "bind_query",
    "bind_streaming_query",
    "build_dataset_ticket",
    "get_default_registry",
    "get_registry_bindings",
    "get_server_cache_store",
    "inject_connection",
    "is_secret_field",
    "load_connections_config",
    "load_secret_file",
    "redact_dsn",
    "register_connector",
    "sanitize_error_message",
]
