"""Client-side JSON-RPC contracts, transports, and streaming helpers."""

from __future__ import annotations

from webcompy.di._keys import RPC_MIDDLEWARE_KEY
from webcompy.rpc._binary_codec import (
    WCPB_FRAME_MEDIA_TYPE,
    WCPB_STREAM_MEDIA_TYPE,
    WcpbDecodeError,
    decode_wcpb,
    encode_wcpb,
)
from webcompy.rpc._context import (
    RpcRequestContext,
    RpcResponseMeta,
    RpcResponseMetaError,
    RpcTransportKind,
)
from webcompy.rpc._contracts import (
    Procedure,
    RpcCall,
    RpcHttpClient,
    RpcTransport,
    StreamingProcedure,
    Subscription,
    batch,
    notify,
)
from webcompy.rpc._errors import RpcError
from webcompy.rpc._middleware import (
    RpcBatchEntry,
    RpcContext,
    RpcMiddleware,
    RpcMiddlewareRegistry,
    add_rpc_middleware,
)
from webcompy.rpc._registry import ProcedureRegistry
from webcompy.rpc._stream import RpcStream, RpcStreamState
from webcompy.rpc._ws_client import RpcSubscription, RpcSubscriptionState, RpcWsClient

__all__ = [
    "RPC_MIDDLEWARE_KEY",
    "WCPB_FRAME_MEDIA_TYPE",
    "WCPB_STREAM_MEDIA_TYPE",
    "Procedure",
    "ProcedureRegistry",
    "RpcBatchEntry",
    "RpcCall",
    "RpcContext",
    "RpcError",
    "RpcHttpClient",
    "RpcMiddleware",
    "RpcMiddlewareRegistry",
    "RpcRequestContext",
    "RpcResponseMeta",
    "RpcResponseMetaError",
    "RpcStream",
    "RpcStreamState",
    "RpcSubscription",
    "RpcSubscriptionState",
    "RpcTransport",
    "RpcTransportKind",
    "RpcWsClient",
    "StreamingProcedure",
    "Subscription",
    "WcpbDecodeError",
    "add_rpc_middleware",
    "batch",
    "decode_wcpb",
    "encode_wcpb",
    "notify",
]
