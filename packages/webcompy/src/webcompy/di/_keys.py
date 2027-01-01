"""Predefined ``InjectKey`` constants for framework and app-level DI values."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from webcompy.di._key import InjectKey

_ROUTER_KEY = InjectKey[object]("webcompy-internal-router")
RPC_REGISTRY_KEY = InjectKey[object]("webcompy-rpc-registry")
RPC_MIDDLEWARE_KEY = InjectKey[object]("webcompy-rpc-middleware")
"""Key for the per-context ``RpcMiddlewareRegistry`` consulted by HTTP RPC operations."""
_APP_KEY = InjectKey[object]("webcompy-internal-app")
_COMPONENT_STORE_KEY = InjectKey[object]("webcompy-internal-component-store")
_HEAD_PROPS_KEY = InjectKey[object]("webcompy-internal-head-props")
SUSPENSE_RESOLVING_KEY = InjectKey[bool]("webcompy-internal-suspense-resolving")
"""Key for the flag set while a ``Suspense`` boundary is resolving its async children."""
ERROR_POLICY_KEY = InjectKey[str]("webcompy-error-policy")
HYDRATION_DATA_KEY = InjectKey[dict[str, Any]]("webcompy-hydration-data")
"""Key for the pending async-result payload transferred from SSR to the hydrated client."""
HYDRATION_SIGNAL_DATA_KEY = InjectKey[dict[str, dict[str, Any]]]("webcompy-hydration-signal-data")
"""Key for the signal value payload transferred from SSR to the hydrated client."""
RESOURCE_DATA_KEY = InjectKey[dict[str, str]]("webcompy-resource-data")
"""Key for the cached app-package resource payload transferred from SSR to the hydrated client."""
STATIC_ASSET_MANIFEST_KEY = InjectKey[Mapping[str, str]]("webcompy-static-asset-manifest")
"""Key for the logical-to-hashed static CSS asset manifest exposed in SSR and browser contexts."""
_STORAGE_SYNC_REGISTRY_KEY = InjectKey[object]("webcompy-internal-storage-sync-registry")
_STORAGE_UNAVAILABLE_WARNED_KEY = InjectKey[bool]("webcompy-internal-storage-unavailable-warned")
_REALTIME_CONNECTION_REGISTRY_KEY = InjectKey[object]("webcompy-internal-realtime-connection-registry")
_REALTIME_TYPE_REGISTRY_KEY = InjectKey[object]("webcompy-internal-realtime-type-registry")
_TELEPORT_REGISTRY_KEY = InjectKey[object]("webcompy-internal-teleport-registry")
_PRE_PAINT_SIGNALS_KEY = InjectKey[dict[object, object]]("webcompy-internal-pre-paint-signals")
_CRITICAL_CSS_KEY = InjectKey[object]("webcompy-internal-critical-css")
_WORKER_CLIENT_POOL_KEY = InjectKey[object]("webcompy-internal-worker-client-pool")
_WORKER_PEER_POOL_KEY = InjectKey[object]("webcompy-internal-worker-peer-pool")
