"""WebComPy framework public API re-exports.

LLM-friendly documentation is published at https://webcompy.net/llms.txt
(compact: https://webcompy.net/llms-small.txt, full: https://webcompy.net/llms-full.txt).
"""

from __future__ import annotations

import importlib as _importlib
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from . import (
        aio,
        ajax,
        app,
        components,
        css,
        data,
        di,
        elements,
        events,
        exception,
        files,
        flow,
        logging,
        reactive_view,
        realtime,
        resources,
        router,
        rpc,
        signal,
        storage,
        ui,
        utils,
        worker,
    )
    from ._version import __version__
    from .app._config import WebComPyAppConfig
    from .di import DIScope, InjectionError, InjectKey, inject, provide
    from .events import use_document_event, use_window_event
    from .files import (
        LocalFile,
        download_bytes,
        download_text,
        extract_files,
        matches_accept,
        use_blob_url,
    )
    from .realtime import (
        CloseInfo,
        ConnectionState,
        SSEvent,
        TypedWebSocketHandle,
        register_realtime_type_handler,
        use_event_source,
        use_websocket,
    )
    from .resources import load_bytes, load_text, resolve_static_asset_url
    from .rpc import RpcSubscription, RpcSubscriptionState, RpcWsClient
    from .signal import use_computed, use_reactive_dict, use_reactive_list, use_readonly_signal, use_state
    from .storage import (
        IndexedDBState,
        StorageQuotaError,
        get_indexed_db_port,
        use_indexed_db,
        use_local_storage,
        use_session_storage,
    )
    from .worker import (
        WebWorker,
        WorkerClient,
        WorkerExecutionError,
        WorkerFuture,
        WorkerPoolExecutor,
        WorkerRegistry,
        WorkerServer,
        as_completed,
        inject_worker_peer,
        run_worker,
        use_worker,
        use_worker_executor,
    )

_SUBMODULES: frozenset[str] = frozenset(
    {
        "aio",
        "ajax",
        "app",
        "components",
        "css",
        "data",
        "di",
        "elements",
        "events",
        "exception",
        "files",
        "flow",
        "logging",
        "reactive_view",
        "realtime",
        "resources",
        "router",
        "rpc",
        "signal",
        "storage",
        "ui",
        "utils",
        "worker",
    }
)

_LAZY_ATTRS: dict[str, tuple[str, str]] = {
    "CloseInfo": (".realtime", "CloseInfo"),
    "ConnectionState": (".realtime", "ConnectionState"),
    "DIScope": (".di", "DIScope"),
    "IndexedDBState": (".storage", "IndexedDBState"),
    "InjectKey": (".di", "InjectKey"),
    "InjectionError": (".di", "InjectionError"),
    "LocalFile": (".files", "LocalFile"),
    "RpcSubscription": (".rpc", "RpcSubscription"),
    "RpcSubscriptionState": (".rpc", "RpcSubscriptionState"),
    "RpcWsClient": (".rpc", "RpcWsClient"),
    "SSEvent": (".realtime", "SSEvent"),
    "StorageQuotaError": (".storage", "StorageQuotaError"),
    "TypedWebSocketHandle": (".realtime", "TypedWebSocketHandle"),
    "WebComPyAppConfig": (".app._config", "WebComPyAppConfig"),
    "WebWorker": (".worker", "WebWorker"),
    "WorkerClient": (".worker", "WorkerClient"),
    "WorkerExecutionError": (".worker", "WorkerExecutionError"),
    "WorkerFuture": (".worker", "WorkerFuture"),
    "WorkerPoolExecutor": (".worker", "WorkerPoolExecutor"),
    "WorkerRegistry": (".worker", "WorkerRegistry"),
    "WorkerServer": (".worker", "WorkerServer"),
    "__version__": ("._version", "__version__"),
    "as_completed": (".worker", "as_completed"),
    "download_bytes": (".files", "download_bytes"),
    "download_text": (".files", "download_text"),
    "extract_files": (".files", "extract_files"),
    "get_indexed_db_port": (".storage", "get_indexed_db_port"),
    "inject": (".di", "inject"),
    "inject_worker_peer": (".worker", "inject_worker_peer"),
    "load_bytes": (".resources", "load_bytes"),
    "load_text": (".resources", "load_text"),
    "matches_accept": (".files", "matches_accept"),
    "provide": (".di", "provide"),
    "register_realtime_type_handler": (".realtime", "register_realtime_type_handler"),
    "resolve_static_asset_url": (".resources", "resolve_static_asset_url"),
    "run_worker": (".worker", "run_worker"),
    "use_blob_url": (".files", "use_blob_url"),
    "use_computed": (".signal", "use_computed"),
    "use_document_event": (".events", "use_document_event"),
    "use_event_source": (".realtime", "use_event_source"),
    "use_indexed_db": (".storage", "use_indexed_db"),
    "use_local_storage": (".storage", "use_local_storage"),
    "use_reactive_dict": (".signal", "use_reactive_dict"),
    "use_reactive_list": (".signal", "use_reactive_list"),
    "use_readonly_signal": (".signal", "use_readonly_signal"),
    "use_session_storage": (".storage", "use_session_storage"),
    "use_state": (".signal", "use_state"),
    "use_websocket": (".realtime", "use_websocket"),
    "use_window_event": (".events", "use_window_event"),
    "use_worker": (".worker", "use_worker"),
    "use_worker_executor": (".worker", "use_worker_executor"),
}


def __getattr__(name: str) -> Any:
    if name in _SUBMODULES:
        mod = _importlib.import_module(f".{name}", __name__)
        globals()[name] = mod
        return mod
    if name in _LAZY_ATTRS:
        mod_name, attr_name = _LAZY_ATTRS[name]
        mod = _importlib.import_module(mod_name, __name__)
        value = getattr(mod, attr_name)
        globals()[name] = value
        return value
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))


__all__ = [
    "CloseInfo",
    "ConnectionState",
    "DIScope",
    "IndexedDBState",
    "InjectKey",
    "InjectionError",
    "LocalFile",
    "RpcSubscription",
    "RpcSubscriptionState",
    "RpcWsClient",
    "SSEvent",
    "StorageQuotaError",
    "TypedWebSocketHandle",
    "WebComPyAppConfig",
    "WebWorker",
    "WorkerClient",
    "WorkerExecutionError",
    "WorkerFuture",
    "WorkerPoolExecutor",
    "WorkerRegistry",
    "WorkerServer",
    "__version__",
    "aio",
    "ajax",
    "app",
    "as_completed",
    "components",
    "css",
    "data",
    "di",
    "download_bytes",
    "download_text",
    "elements",
    "events",
    "exception",
    "extract_files",
    "files",
    "flow",
    "get_indexed_db_port",
    "inject",
    "inject_worker_peer",
    "load_bytes",
    "load_text",
    "logging",
    "matches_accept",
    "provide",
    "reactive_view",
    "realtime",
    "register_realtime_type_handler",
    "resolve_static_asset_url",
    "resources",
    "router",
    "rpc",
    "run_worker",
    "signal",
    "storage",
    "ui",
    "use_blob_url",
    "use_computed",
    "use_document_event",
    "use_event_source",
    "use_indexed_db",
    "use_local_storage",
    "use_reactive_dict",
    "use_reactive_list",
    "use_readonly_signal",
    "use_session_storage",
    "use_state",
    "use_websocket",
    "use_window_event",
    "use_worker",
    "use_worker_executor",
    "utils",
    "worker",
]
