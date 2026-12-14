"""Transport-normalized RPC request context and response metadata."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from http.cookies import SimpleCookie
from types import MappingProxyType
from typing import Any, Literal, TypeAlias

from webcompy.exception import WebComPyException

RpcTransportKind: TypeAlias = Literal["http", "ws", "sse", "in_process"]
"""Supported transport kinds for server RPC request contexts."""

_VALID_TRANSPORTS: frozenset[str] = frozenset({"http", "ws", "sse", "in_process"})
_LOCKED_RESPONSE_TRANSPORTS: frozenset[str] = frozenset({"ws", "sse"})
_PROTECTED_RESPONSE_HEADERS: frozenset[str] = frozenset({"content-type", "content-length"})


class RpcResponseMetaError(WebComPyException):
    """Raised when response headers or cookies are mutated on a locked transport."""


def _validate_header_name_value(name: str, value: str) -> None:
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Header name must be a non-empty string")
    if not isinstance(value, str):
        raise ValueError("Header value must be a string")
    if "\r" in name or "\n" in name:
        raise ValueError(f"Header name {name!r} must not contain CR or LF characters")
    if "\r" in value or "\n" in value:
        raise ValueError(f"Header value for {name!r} must not contain CR or LF characters")
    if name.lower() in _PROTECTED_RESPONSE_HEADERS:
        raise ValueError(f"Header {name!r} is protected and cannot be modified via RpcResponseMeta")


def _validate_cookie_part(label: str, value: str) -> None:
    if "\r" in value or "\n" in value:
        raise ValueError(f"Cookie {label} must not contain CR or LF characters")


@dataclass(frozen=True, slots=True)
class RpcRequestContext:
    """Immutable, transport-normalized request metadata for server RPC handlers.

    Resolved inside bound RPC procedures, middlewares, and subscription
    partition callbacks via ``inject(RpcRequestContext)`` without adding
    transport parameters to contract signatures.

    Args:
        transport: Transport kind (``"http"``, ``"ws"``, ``"sse"``, or
            ``"in_process"``).
        path: Request URL path. Defaults to ``"/_webcompy-rpc"``.
        headers: Request headers; normalized to lowercase keys and exposed as
            an immutable mapping.
        cookies: Parsed request cookies exposed as an immutable mapping.
        query_params: Parsed query string parameters mapping names to tuples
            of string values.
        client: Remote client ``(host, port)`` tuple when available.
        asgi_state: Read-only view of upstream ASGI ``scope["state"]`` values.

    Attributes:
        transport: Transport kind for the active RPC operation.
        path: Request URL path.
        headers: Immutable mapping of lowercase header names to values.
        cookies: Immutable mapping of cookie names to values.
        query_params: Immutable mapping of query parameter names to value
            tuples.
        client: Remote client ``(host, port)`` tuple, or ``None``.
        asgi_state: Read-only mapping of ASGI scope state entries.

    """

    transport: RpcTransportKind
    path: str = "/_webcompy-rpc"
    headers: Mapping[str, str] = field(default_factory=dict)
    cookies: Mapping[str, str] = field(default_factory=dict)
    query_params: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    client: tuple[str, int] | None = None
    asgi_state: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.transport not in _VALID_TRANSPORTS:
            raise ValueError(
                f"Invalid RPC transport {self.transport!r}; expected one of {sorted(_VALID_TRANSPORTS)}"
            )
        normalized_headers: dict[str, str] = {}
        for raw_key, raw_val in self.headers.items():
            key = str(raw_key).lower()
            val = str(raw_val)
            if key in normalized_headers:
                sep = "; " if key == "cookie" else ", "
                normalized_headers[key] = f"{normalized_headers[key]}{sep}{val}"
            else:
                normalized_headers[key] = val
        object.__setattr__(self, "headers", MappingProxyType(normalized_headers))
        object.__setattr__(self, "cookies", MappingProxyType({str(k): str(v) for k, v in self.cookies.items()}))
        normalized_query: dict[str, tuple[str, ...]] = {}
        for raw_key, raw_vals in self.query_params.items():
            key = str(raw_key)
            if isinstance(raw_vals, str):
                normalized_query[key] = (raw_vals,)
            else:
                normalized_query[key] = tuple(str(item) for item in raw_vals)
        object.__setattr__(self, "query_params", MappingProxyType(normalized_query))
        object.__setattr__(self, "asgi_state", MappingProxyType(dict(self.asgi_state)))

    def header(self, name: str, default: str | None = None) -> str | None:
        """Look up a request header case-insensitively.

        Args:
            name: Header name to look up.
            default: Value returned when the header is absent.

        Returns:
            The header value if present, otherwise ``default``.

        """
        return self.headers.get(name.lower(), default)


class RpcResponseMeta:
    """Mutable response header and cookie collector for server RPC handlers.

    Resolved via ``inject(RpcResponseMeta)``. Mutations succeed on ``"http"``
    and ``"in_process"`` transports and fail fast with
    :class:`RpcResponseMetaError` on ``"ws"`` and ``"sse"`` transports where
    HTTP response headers cannot be emitted.

    Args:
        transport: Transport kind for the active RPC operation.

    Attributes:
        transport: Transport kind associated with this metadata handle.
        is_mutable: ``True`` when response headers and cookies may be mutated.
        headers: Immutable tuple of buffered ``(name, value)`` header pairs.
        cookies: Immutable tuple of buffered ``Set-Cookie`` header values.

    """

    def __init__(self, transport: RpcTransportKind = "http") -> None:
        if transport not in _VALID_TRANSPORTS:
            raise ValueError(f"Invalid RPC transport {transport!r}; expected one of {sorted(_VALID_TRANSPORTS)}")
        self._transport: RpcTransportKind = transport
        self._headers: list[tuple[str, str]] = []
        self._cookies: list[str] = []

    @property
    def transport(self) -> RpcTransportKind:
        """Transport kind associated with this response metadata handle.

        Returns:
            The transport kind literal.

        """
        return self._transport

    @property
    def is_mutable(self) -> bool:
        """Whether this transport permits mutating HTTP response headers.

        Returns:
            ``False`` on ``"ws"`` and ``"sse"`` transports, otherwise ``True``.

        """
        return self._transport not in _LOCKED_RESPONSE_TRANSPORTS

    @property
    def headers(self) -> tuple[tuple[str, str], ...]:
        """Buffered custom response headers.

        Returns:
            Tuple of ``(name, value)`` header pairs in insertion order.

        """
        return tuple(self._headers)

    @property
    def cookies(self) -> tuple[str, ...]:
        """Buffered ``Set-Cookie`` header values.

        Returns:
            Tuple of serialized ``Set-Cookie`` header strings in insertion order.

        """
        return tuple(self._cookies)

    def _require_mutable(self) -> None:
        if not self.is_mutable:
            raise RpcResponseMetaError(
                f"Cannot mutate HTTP response headers or cookies on {self._transport!r} transport"
            )

    def set_header(self, name: str, value: str) -> None:
        """Set a response header, replacing any previous values for ``name``.

        Args:
            name: HTTP header name.
            value: HTTP header value.

        Raises:
            RpcResponseMetaError: If the active transport is ``"ws"`` or
                ``"sse"``.
            ValueError: If ``name`` is protected (``Content-Type`` or
                ``Content-Length``) or contains CR/LF characters.

        """
        self._require_mutable()
        _validate_header_name_value(name, value)
        lowered = name.lower()
        self._headers = [(k, v) for k, v in self._headers if k.lower() != lowered]
        self._headers.append((name, value))

    def append_header(self, name: str, value: str) -> None:
        """Append a response header without removing existing values for ``name``.

        Args:
            name: HTTP header name.
            value: HTTP header value.

        Raises:
            RpcResponseMetaError: If the active transport is ``"ws"`` or
                ``"sse"``.
            ValueError: If ``name`` is protected (``Content-Type`` or
                ``Content-Length``) or contains CR/LF characters.

        """
        self._require_mutable()
        _validate_header_name_value(name, value)
        self._headers.append((name, value))

    def set_cookie(
        self,
        key: str,
        value: str = "",
        *,
        max_age: int | None = None,
        expires: str | int | None = None,
        path: str = "/",
        domain: str | None = None,
        secure: bool = False,
        httponly: bool = False,
        samesite: Literal["lax", "strict", "none"] | None = "lax",
    ) -> None:
        """Append a ``Set-Cookie`` header to the response.

        Args:
            key: Cookie name.
            value: Cookie value.
            max_age: Optional lifetime in seconds.
            expires: Optional expiration timestamp or HTTP-date string.
            path: Cookie path scope. Defaults to ``"/"``.
            domain: Optional cookie domain scope.
            secure: Whether to add the ``Secure`` attribute.
            httponly: Whether to add the ``HttpOnly`` attribute.
            samesite: ``SameSite`` policy (``"lax"``, ``"strict"``,
                ``"none"``, or ``None`` to omit).

        Raises:
            RpcResponseMetaError: If the active transport is ``"ws"`` or
                ``"sse"``.
            ValueError: If any cookie field contains CR/LF characters or an
                invalid ``samesite`` value.

        """
        self._require_mutable()
        if not isinstance(key, str) or not key.strip():
            raise ValueError("Cookie key must be a non-empty string")
        _validate_cookie_part("key", key)
        _validate_cookie_part("value", value)
        _validate_cookie_part("path", path)
        if domain is not None:
            _validate_cookie_part("domain", domain)
        if isinstance(expires, str):
            _validate_cookie_part("expires", expires)
        if samesite is not None and samesite.lower() not in ("lax", "strict", "none"):
            raise ValueError(f"Invalid samesite value {samesite!r}; expected 'lax', 'strict', 'none', or None")

        cookie: SimpleCookie[str] = SimpleCookie()
        cookie[key] = value
        morsel = cookie[key]
        if max_age is not None:
            morsel["max-age"] = str(max_age)
        if expires is not None:
            morsel["expires"] = str(expires)
        if path:
            morsel["path"] = path
        if domain is not None:
            morsel["domain"] = domain
        if secure:
            morsel["secure"] = True
        if httponly:
            morsel["httponly"] = True
        if samesite is not None:
            morsel["samesite"] = samesite
        header_val = cookie.output(header="").strip()
        self._cookies.append(header_val)

    def delete_cookie(
        self,
        key: str,
        *,
        path: str = "/",
        domain: str | None = None,
        secure: bool = False,
        httponly: bool = False,
        samesite: Literal["lax", "strict", "none"] | None = "lax",
    ) -> None:
        """Append an expired ``Set-Cookie`` header to delete a cookie.

        Args:
            key: Cookie name to delete.
            path: Cookie path scope. Defaults to ``"/"``.
            domain: Optional cookie domain scope.
            secure: Whether to add the ``Secure`` attribute.
            httponly: Whether to add the ``HttpOnly`` attribute.
            samesite: ``SameSite`` policy (``"lax"``, ``"strict"``,
                ``"none"``, or ``None`` to omit).

        Raises:
            RpcResponseMetaError: If the active transport is ``"ws"`` or
                ``"sse"``.
            ValueError: If any cookie field contains CR/LF characters or an
                invalid ``samesite`` value.

        """
        self.set_cookie(
            key,
            "",
            max_age=0,
            expires="Thu, 01 Jan 1970 00:00:00 GMT",
            path=path,
            domain=domain,
            secure=secure,
            httponly=httponly,
            samesite=samesite,
        )

    def to_asgi_headers(self) -> list[tuple[bytes, bytes]]:
        """Serialize buffered headers and cookies for ASGI ``http.response.start``.

        Returns:
            List of ``(name_bytes, value_bytes)`` tuples encoded in ``latin-1``.

        """
        out: list[tuple[bytes, bytes]] = [
            (name.lower().encode("latin-1"), value.encode("latin-1")) for name, value in self._headers
        ]
        for cookie_header in self._cookies:
            out.append((b"set-cookie", cookie_header.encode("latin-1")))
        return out


__all__ = [
    "RpcRequestContext",
    "RpcResponseMeta",
    "RpcResponseMetaError",
    "RpcTransportKind",
]
