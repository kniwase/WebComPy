"""Remote DOM protocol, transport abstractions, and worker-hosted UI ports."""

from __future__ import annotations

from webcompy.ports._remote._async_scheduler import WorkerAsyncSchedulerPort
from webcompy.ports._remote._boot import run_app_worker
from webcompy.ports._remote._cookie import RemoteCookiePort
from webcompy.ports._remote._custom_element import RemoteCustomElementPort
from webcompy.ports._remote._dom import RemoteDOMEvent, RemoteDOMNode, RemoteDOMPort
from webcompy.ports._remote._ffi import WorkerFFIPort
from webcompy.ports._remote._history import RemoteHistoryPort
from webcompy.ports._remote._host import RemoteHostPort, WorkerHostPort
from webcompy.ports._remote._media_query import RemoteMediaQueryPort
from webcompy.ports._remote._protocol import (
    EVENT_FLAG_AT_TARGET_ONLY,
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
    make_clipboard_write_message,
    make_download_message,
    make_patch_message,
    make_q_rect_message,
    make_q_style_message,
    make_raf2_message,
    make_storage_listen_message,
    op_ce_bind,
    op_ce_define,
    op_ce_unbind,
    op_cookie_set,
    op_scroll_mode,
    op_scroll_to,
    op_storage_remove,
    op_storage_set,
    parse_dom_error,
)
from webcompy.ports._remote._selector import parse_selector, resolve_all, resolve_first
from webcompy.ports._remote._storage import RemoteStoragePort
from webcompy.ports._remote._stubs import (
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
    "EVENT_FLAG_AT_TARGET_ONLY",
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
    "RemoteHostPort",
    "RemoteMediaQueryPort",
    "RemoteResourcePort",
    "RemoteStoragePort",
    "RemoteTransitionPort",
    "RemoteTransport",
    "WorkerAsyncSchedulerPort",
    "WorkerFFIPort",
    "WorkerHostPort",
    "decode_patch_jsonl",
    "encode_patch_jsonl",
    "make_clipboard_write_message",
    "make_download_message",
    "make_patch_message",
    "make_q_rect_message",
    "make_q_style_message",
    "make_raf2_message",
    "make_storage_listen_message",
    "op_ce_bind",
    "op_ce_define",
    "op_ce_unbind",
    "op_cookie_set",
    "op_scroll_mode",
    "op_scroll_to",
    "op_storage_remove",
    "op_storage_set",
    "parse_dom_error",
    "parse_selector",
    "resolve_all",
    "resolve_first",
    "run_app_worker",
]
