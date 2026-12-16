"""Declarative query, mutation, and streaming data contracts."""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from typing import Any

from webcompy.rpc import Procedure, StreamingProcedure

INTERNAL_CONTROL_PREFIX = "__wcp_data__."
"""Reserved RPC method prefix for internal webcompy-data control procedures."""


def _validate_data_contract_name(name: str) -> None:
    if not isinstance(name, str) or not name:
        raise TypeError("Contract name must be a non-empty str")
    if name.startswith("_webcompy."):
        raise ValueError(f"Contract name {name!r} uses reserved prefix '_webcompy.'")
    if name.startswith(INTERNAL_CONTROL_PREFIX):
        raise ValueError(f"Contract name {name!r} uses reserved prefix '{INTERNAL_CONTROL_PREFIX}'")


def _validate_non_negative_seconds(value: float, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ValueError(f"{label} must be a finite non-negative number, got {value!r}")
    return float(value)


def _normalize_tags(tags: Sequence[str] | Iterable[str]) -> tuple[str, ...]:
    if isinstance(tags, (str, bytes, bytearray)):
        raise TypeError(f"tags must be a sequence of strings, not {type(tags).__name__}")
    normalized: list[str] = []
    seen: set[str] = set()
    for tag in tags:
        if not isinstance(tag, str) or not tag:
            raise TypeError(f"Tag must be a non-empty str, got {tag!r}")
        if tag not in seen:
            seen.add(tag)
            normalized.append(tag)
    return tuple(normalized)


class QueryContract[P, R]:
    """Declarative read-only query contract backed by a typed RPC :class:`Procedure`.

    Encapsulates cache freshness (``stale_time``), garbage-collection retention
    (``gc_time``), invalidation ``tags``, and optional L2 IndexedDB persistence
    (``persist``) without exposing raw SQL strings over RPC.

    Args:
        name: Unique contract/RPC method name. Cannot start with ``_webcompy.``
            or ``__wcp_data__.``.
        params_type: Dataclass type describing query parameters.
        result_type: Type describing the decoded query result.
        stale_time: Seconds a cached result remains fresh before background
            SWR revalidation. Defaults to ``0.0``.
        gc_time: Seconds an unused cached entry is retained before eviction.
            Defaults to ``300.0``.
        tags: Sequence of invalidation tag strings associated with this query.
        persist: Whether to persist results in L2 ``IndexedDBCachePersistence``
            when configured. Defaults to ``False``.

    Attributes:
        name: Contract and underlying RPC procedure name.
        params_type: Dataclass type of the query parameters.
        result_type: Result type of the query response.
        procedure: Underlying :class:`~webcompy.rpc.Procedure` instance.
        stale_time: Configured freshness duration in seconds.
        gc_time: Configured unused-entry retention duration in seconds.
        tags: Deduplicated tuple of invalidation tags.
        persist: Whether L2 IndexedDB cache persistence is enabled.

    Raises:
        TypeError: If ``name``, ``params_type``, ``result_type``, ``tags``, or
            ``persist`` has an invalid type.
        ValueError: If ``name`` uses a reserved prefix or timing values are
            negative or non-finite.

    """

    def __init__(
        self,
        name: str,
        params_type: type[P],
        result_type: type[R],
        *,
        stale_time: float = 0.0,
        gc_time: float = 300.0,
        tags: Sequence[str] = (),
        persist: bool = False,
    ) -> None:
        try:
            _validate_data_contract_name(name)
            if not isinstance(persist, bool):
                raise TypeError(f"persist must be a bool, got {persist!r}")
            self._stale_time = _validate_non_negative_seconds(stale_time, "stale_time")
            self._gc_time = _validate_non_negative_seconds(gc_time, "gc_time")
            self._tags = _normalize_tags(tags)
            self._persist = persist
            self._procedure: Procedure[P, R] = Procedure(name, params_type, result_type)
        except (TypeError, ValueError):
            raise

    @property
    def name(self) -> str:
        """Return the contract and underlying RPC method name."""
        return self._procedure.name

    @property
    def params_type(self) -> type[P]:
        """Return the dataclass type of the query parameters."""
        return self._procedure.params_type

    @property
    def result_type(self) -> type[R]:
        """Return the response type of the query."""
        return self._procedure.result_type

    @property
    def procedure(self) -> Procedure[P, R]:
        """Return the underlying :class:`~webcompy.rpc.Procedure`."""
        return self._procedure

    @property
    def stale_time(self) -> float:
        """Return the freshness window in seconds."""
        return self._stale_time

    @property
    def gc_time(self) -> float:
        """Return the unused-entry retention duration in seconds."""
        return self._gc_time

    @property
    def tags(self) -> tuple[str, ...]:
        """Return the tuple of invalidation tags."""
        return self._tags

    @property
    def persist(self) -> bool:
        """Return whether L2 IndexedDB cache persistence is enabled."""
        return self._persist

    def __repr__(self) -> str:
        return (
            f"QueryContract(name={self.name!r}, stale_time={self._stale_time!r}, "
            f"gc_time={self._gc_time!r}, tags={self._tags!r}, persist={self._persist!r})"
        )


class MutationContract[P, R]:
    """Declarative state-changing mutation contract backed by a typed RPC :class:`Procedure`.

    Declares which cache tags and :class:`QueryContract` instances should be
    invalidated automatically when the mutation succeeds.

    Args:
        name: Unique contract/RPC method name. Cannot start with ``_webcompy.``
            or ``__wcp_data__.``.
        params_type: Dataclass type describing mutation parameters.
        result_type: Type describing the decoded mutation result.
        invalidates_tags: Sequence of cache tags invalidated on success.
        invalidates_contracts: Sequence of :class:`QueryContract` instances
            invalidated on success.

    Attributes:
        name: Contract and underlying RPC procedure name.
        params_type: Dataclass type of the mutation parameters.
        result_type: Result type of the mutation response.
        procedure: Underlying :class:`~webcompy.rpc.Procedure` instance.
        invalidates_tags: Deduplicated tuple of invalidated cache tags.
        invalidates_contracts: Tuple of invalidated :class:`QueryContract`
            instances.

    Raises:
        TypeError: If ``name``, ``params_type``, ``result_type``,
            ``invalidates_tags``, or ``invalidates_contracts`` has an invalid
            type.
        ValueError: If ``name`` uses a reserved prefix.

    """

    def __init__(
        self,
        name: str,
        params_type: type[P],
        result_type: type[R],
        *,
        invalidates_tags: Sequence[str] = (),
        invalidates_contracts: Sequence[QueryContract[Any, Any]] = (),
    ) -> None:
        try:
            _validate_data_contract_name(name)
            self._invalidates_tags = _normalize_tags(invalidates_tags)
            contracts: list[QueryContract[Any, Any]] = []
            for contract in invalidates_contracts:
                if not isinstance(contract, QueryContract):
                    raise TypeError(f"invalidates_contracts entries must be QueryContract instances, got {contract!r}")
                contracts.append(contract)
            self._invalidates_contracts: tuple[QueryContract[Any, Any], ...] = tuple(contracts)
            self._procedure: Procedure[P, R] = Procedure(name, params_type, result_type)
        except (TypeError, ValueError):
            raise

    @property
    def name(self) -> str:
        """Return the contract and underlying RPC method name."""
        return self._procedure.name

    @property
    def params_type(self) -> type[P]:
        """Return the dataclass type of the mutation parameters."""
        return self._procedure.params_type

    @property
    def result_type(self) -> type[R]:
        """Return the response type of the mutation."""
        return self._procedure.result_type

    @property
    def procedure(self) -> Procedure[P, R]:
        """Return the underlying :class:`~webcompy.rpc.Procedure`."""
        return self._procedure

    @property
    def invalidates_tags(self) -> tuple[str, ...]:
        """Return the tuple of tags invalidated when this mutation succeeds."""
        return self._invalidates_tags

    @property
    def invalidates_contracts(self) -> tuple[QueryContract[Any, Any], ...]:
        """Return the tuple of query contracts invalidated on success."""
        return self._invalidates_contracts

    def __repr__(self) -> str:
        return (
            f"MutationContract(name={self.name!r}, invalidates_tags={self._invalidates_tags!r}, "
            f"invalidates_contracts={len(self._invalidates_contracts)})"
        )


class StreamingQueryContract[P, Chunk]:
    """Declarative finite-stream query contract backed by :class:`StreamingProcedure`.

    Args:
        name: Unique contract/RPC method name. Cannot start with ``_webcompy.``
            or ``__wcp_data__.``.
        params_type: Dataclass type describing stream query parameters.
        chunk_type: Type describing each streamed chunk item.
        tags: Sequence of invalidation tag strings associated with this stream.

    Attributes:
        name: Contract and underlying streaming RPC procedure name.
        params_type: Dataclass type of the query parameters.
        chunk_type: Type of each yielded chunk.
        procedure: Underlying :class:`~webcompy.rpc.StreamingProcedure`.
        tags: Deduplicated tuple of invalidation tags.

    Raises:
        TypeError: If ``name``, ``params_type``, ``chunk_type``, or ``tags``
            has an invalid type.
        ValueError: If ``name`` uses a reserved prefix.

    """

    def __init__(
        self,
        name: str,
        params_type: type[P],
        chunk_type: type[Chunk],
        *,
        tags: Sequence[str] = (),
    ) -> None:
        try:
            _validate_data_contract_name(name)
            self._tags = _normalize_tags(tags)
            self._procedure: StreamingProcedure[P, Chunk] = StreamingProcedure(name, params_type, chunk_type)
        except (TypeError, ValueError):
            raise

    @property
    def name(self) -> str:
        """Return the contract and underlying streaming RPC method name."""
        return self._procedure.name

    @property
    def params_type(self) -> type[P]:
        """Return the dataclass type of the query parameters."""
        return self._procedure.params_type

    @property
    def chunk_type(self) -> type[Chunk]:
        """Return the item type of each streamed chunk."""
        return self._procedure.result_type

    @property
    def procedure(self) -> StreamingProcedure[P, Chunk]:
        """Return the underlying :class:`~webcompy.rpc.StreamingProcedure`."""
        return self._procedure

    @property
    def tags(self) -> tuple[str, ...]:
        """Return the tuple of invalidation tags."""
        return self._tags

    def __repr__(self) -> str:
        return f"StreamingQueryContract(name={self.name!r}, tags={self._tags!r})"


__all__ = [
    "INTERNAL_CONTROL_PREFIX",
    "MutationContract",
    "QueryContract",
    "StreamingQueryContract",
]
