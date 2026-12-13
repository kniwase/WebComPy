"""Remote DOM protocol, transport abstractions, and worker-hosted UI ports."""

from __future__ import annotations

from webcompy.ports._remote._async_scheduler import WorkerAsyncSchedulerPort
from webcompy.ports._remote._boot import run_app_worker
from webcompy.ports._remote._custom_element import RemoteCustomElementPort
from webcompy.ports._remote._dom import RemoteDOMEvent, RemoteDOMNode, RemoteDOMPort
from webcompy.ports._remote._ffi import WorkerFFIPort
from webcompy.ports._remote._history import RemoteHistoryPort
from webcompy.ports._remote._host import WorkerHostPort
from webcompy.ports._remote._protocol import (
    EVENT_FLAG_CAPTURE,
    EVENT_FLAG_PREVENT_DEFAULT,
    EVENT_FLAG_STOP_PROPAGATION,
    IMPERATIVE_METHODS,
    PROTOCOL_VERSION,
    REFLECTED_PROPS,
    RESERVED_TARGET_IDS,
    TARGET_BODY,
    TARGET_DOCUMENT,
    TARGET_HEAD,
    TARGET_WINDOW,
    VALID_OPCODES,
    RemoteDOMError,
    decode_patch_jsonl,
    encode_patch_jsonl,
    make_patch_message,
    parse_dom_error,
)
from webcompy.ports._remote._selector import parse_selector, resolve_all, resolve_first
from webcompy.ports._remote._stubs import (
    RemoteCookiePort,
    RemoteMediaQueryPort,
    RemoteResourcePort,
    RemoteTransitionPort,
)
from webcompy.ports._remote._transport import (
    InMemoryRemoteTransport,
    MessagePortRemoteTransport,
    RemoteTransport,
)
from webcompy.ports._remote._worker import BrokeredWorkerConnection, BrokeredWorkerPort

__all__ = [
    "EVENT_FLAG_CAPTURE",
    "EVENT_FLAG_PREVENT_DEFAULT",
    "EVENT_FLAG_STOP_PROPAGATION",
    "IMPERATIVE_METHODS",
    "PROTOCOL_VERSION",
    "REFLECTED_PROPS",
    "RESERVED_TARGET_IDS",
    "TARGET_BODY",
    "TARGET_DOCUMENT",
    "TARGET_HEAD",
    "TARGET_WINDOW",
    "VALID_OPCODES",
    "BrokeredWorkerConnection",
    "BrokeredWorkerPort",
    "InMemoryRemoteTransport",
    "MessagePortRemoteTransport",
    "RemoteCookiePort",
    "RemoteCustomElementPort",
    "RemoteDOMError",
    "RemoteDOMEvent",
    "RemoteDOMNode",
    "RemoteDOMPort",
    "RemoteHistoryPort",
    "RemoteMediaQueryPort",
    "RemoteResourcePort",
    "RemoteTransitionPort",
    "RemoteTransport",
    "WorkerAsyncSchedulerPort",
    "WorkerFFIPort",
    "WorkerHostPort",
    "decode_patch_jsonl",
    "encode_patch_jsonl",
    "make_patch_message",
    "parse_dom_error",
    "parse_selector",
    "resolve_all",
    "resolve_first",
    "run_app_worker",
]
