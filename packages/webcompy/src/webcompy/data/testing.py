"""Layer 3 (FakeQueryClient) and Layer 4 (SqliteTestHarness) testing utilities."""

from __future__ import annotations

import inspect
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal, TypeVar

from webcompy.rpc import RpcError, RpcStream
from webcompy.rpc._errors import SERVER_ERROR
from webcompy.data.contracts import MutationContract, QueryContract, StreamingQueryContract
from webcompy.data.datasource import DataSource, WorkerDataSource
from webcompy.data.sqlite_worker import (
    _EXPORT_DB_PROC,
    _RESET_SEED_PROC,
    SqliteWorkerConnection,
    _capture_snapshot_sync,
    _ControlEmptyParams,
    _ImportDbParams,
)

if TYPE_CHECKING:
    import sqlite3

P = TypeVar("P")
R = TypeVar("R")
Chunk = TypeVar("Chunk")


@dataclass(frozen=True)
class RecordedCall:
    """Record of one contract invocation observed by :class:`FakeQueryClient`.

    Args:
        kind: Call type (``"query"``, ``"mutation"``, or ``"stream"``).
        contract_name: Name of the executed contract.
        params: Parameter dataclass instance supplied by the caller.

    Attributes:
        kind: Call type.
        contract_name: Contract name.
        params: Supplied parameter instance.

    """

    kind: Literal["query", "mutation", "stream"]
    contract_name: str
    params: Any


class FakeQueryClient(DataSource):
    """Zero-worker in-memory :class:`DataSource` fake for Layer 3 ``TestRenderer`` unit tests.

    Records every query, mutation, and streaming invocation in :attr:`calls`
    and resolves responses from registered handlers or static values without
    spawning Web Workers or ASGI servers. The module also exports this class
    under the alias ``FakeDataSource``.

    Args:
        name: Logical data source name. Defaults to ``"default"``.

    Attributes:
        name: Logical registration name.
        calls: List of :class:`RecordedCall` entries in invocation order.
        flush_count: Number of times :meth:`flush` was awaited.

    """

    def __init__(self, *, name: str = "default") -> None:
        super().__init__(name=name)
        self._query_handlers: dict[str, Any] = {}
        self._mutation_handlers: dict[str, Any] = {}
        self._stream_handlers: dict[str, Any] = {}
        self.calls: list[RecordedCall] = []
        self.flush_count: int = 0

    def on_query(
        self,
        contract: QueryContract[P, R],
        handler_or_value: R | Exception | Callable[[P], R | Awaitable[R]],
    ) -> FakeQueryClient:
        """Register a mock result, exception, or handler for ``contract``.

        Args:
            contract: Target :class:`QueryContract`.
            handler_or_value: Static result, exception instance to raise, or
                sync/async callable ``(params) -> R``.

        Returns:
            ``self`` for fluent chaining.

        """
        self._query_handlers[contract.name] = handler_or_value
        return self

    def on_mutation(
        self,
        contract: MutationContract[P, R],
        handler_or_value: R | Exception | Callable[[P], R | Awaitable[R]],
    ) -> FakeQueryClient:
        """Register a mock result, exception, or handler for ``contract``.

        Args:
            contract: Target :class:`MutationContract`.
            handler_or_value: Static result, exception instance to raise, or
                sync/async callable ``(params) -> R``.

        Returns:
            ``self`` for fluent chaining.

        """
        self._mutation_handlers[contract.name] = handler_or_value
        return self

    def on_stream(
        self,
        contract: StreamingQueryContract[P, Chunk],
        chunks_or_factory: Iterable[Chunk] | Callable[[P], Iterable[Chunk] | RpcStream[Chunk]],
    ) -> FakeQueryClient:
        """Register mock chunks or a stream factory for ``contract``.

        Args:
            contract: Target :class:`StreamingQueryContract`.
            chunks_or_factory: Static iterable of chunks or callable returning
                an iterable of chunks or an :class:`~webcompy.rpc.RpcStream`.

        Returns:
            ``self`` for fluent chaining.

        """
        self._stream_handlers[contract.name] = chunks_or_factory
        return self

    async def call_query(self, contract: QueryContract[P, R], params: P) -> R:
        """Execute a mocked query contract and record the call.

        Args:
            contract: Query contract declaration.
            params: Query parameter dataclass instance.

        Returns:
            The mocked query result.

        Raises:
            KeyError: If no handler was registered for ``contract``.

        """
        self.calls.append(RecordedCall("query", contract.name, params))
        if contract.name not in self._query_handlers:
            raise KeyError(f"FakeQueryClient has no handler for query {contract.name!r}")
        return await _invoke_mock_handler(self._query_handlers[contract.name], params)

    async def call_mutation(self, contract: MutationContract[P, R], params: P) -> R:
        """Execute a mocked mutation contract and record the call.

        Args:
            contract: Mutation contract declaration.
            params: Mutation parameter dataclass instance.

        Returns:
            The mocked mutation result.

        Raises:
            KeyError: If no handler was registered for ``contract``.

        """
        self.calls.append(RecordedCall("mutation", contract.name, params))
        if contract.name not in self._mutation_handlers:
            raise KeyError(f"FakeQueryClient has no handler for mutation {contract.name!r}")
        return await _invoke_mock_handler(self._mutation_handlers[contract.name], params)

    def stream_query(self, contract: StreamingQueryContract[P, Chunk], params: P) -> RpcStream[Chunk]:
        """Start a mocked streaming query and record the call.

        Args:
            contract: Streaming query contract declaration.
            params: Streaming query parameter dataclass instance.

        Returns:
            An :class:`~webcompy.rpc.RpcStream` delivering the mocked chunks.

        Raises:
            KeyError: If no handler was registered for ``contract``.

        """
        self.calls.append(RecordedCall("stream", contract.name, params))
        if contract.name not in self._stream_handlers:
            raise KeyError(f"FakeQueryClient has no handler for stream {contract.name!r}")
        handler = self._stream_handlers[contract.name]
        items: Any
        if callable(handler):
            produced = handler(params)
            if isinstance(produced, RpcStream):
                return produced
            items = produced
        else:
            items = handler

        stream: RpcStream[Chunk] = RpcStream()
        try:
            for item in items:
                stream._deliver(item)
            stream._finish()
        except Exception as err:
            stream._fail(RpcError(SERVER_ERROR, str(err)))
        return stream

    async def flush(self) -> None:
        """Record a flush invocation."""
        self.flush_count += 1


async def _invoke_mock_handler(handler: Any, params: Any) -> Any:
    if isinstance(handler, Exception):
        raise handler
    if callable(handler):
        res = handler(params)
        return await res if inspect.isawaitable(res) else res
    return handler


def _run_seed_tx(conn: sqlite3.Connection, seed_fn: Callable[[sqlite3.Connection], None]) -> None:
    conn.execute("BEGIN IMMEDIATE")
    try:
        seed_fn(conn)
        if conn.in_transaction:
            conn.execute("COMMIT")
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise


FakeDataSource = FakeQueryClient
"""Alias for :class:`FakeQueryClient`."""


def build_seed_bytes(
    schema_sql: str,
    seed_fn: Callable[[sqlite3.Connection], None] | None = None,
) -> bytes:
    """Pre-build a binary SQLite 3 seed image in memory for sub-millisecond test resets.

    Imports ``sqlite3`` lazily inside the function body.

    Args:
        schema_sql: SQL DDL script initializing tables and indexes.
        seed_fn: Optional callable receiving the open ``sqlite3.Connection`` to
            insert baseline fixture rows.

    Returns:
        Raw SQLite 3 database bytes suitable for :class:`SqliteTestHarness`.

    """
    import sqlite3

    conn = sqlite3.connect(":memory:", isolation_level=None)
    try:
        if schema_sql.strip():
            conn.executescript(schema_sql)
        if seed_fn is not None:
            _run_seed_tx(conn, seed_fn)
        return _capture_snapshot_sync(conn, sqlite3)
    finally:
        conn.close()


class SqliteTestHarness:
    """Layer 4 testing harness providing sub-millisecond SQLite seed resets and ``.db`` failure dumps.

    Works with either a :class:`WorkerDataSource` (communicating over internal
    ``__wcp_data__.*`` worker control procedures) or directly with a
    :class:`SqliteWorkerConnection`.

    Args:
        target: Target :class:`WorkerDataSource` or
            :class:`SqliteWorkerConnection`.
        seed_bytes: Pre-built SQLite 3 seed image produced by
            :func:`build_seed_bytes`.

    Attributes:
        seed_bytes: Immutable baseline SQLite 3 seed image.

    Raises:
        TypeError: If ``target`` is neither a :class:`WorkerDataSource` nor a
            :class:`SqliteWorkerConnection`.

    """

    def __init__(
        self,
        target: WorkerDataSource | SqliteWorkerConnection,
        seed_bytes: bytes,
    ) -> None:
        if not isinstance(target, (WorkerDataSource, SqliteWorkerConnection)):
            raise TypeError(
                f"SqliteTestHarness requires a WorkerDataSource or SqliteWorkerConnection, got {type(target).__name__}"
            )
        self._target = target
        self.seed_bytes = bytes(seed_bytes)

    @staticmethod
    def build_seed_bytes(
        schema_sql: str,
        seed_fn: Callable[[sqlite3.Connection], None] | None = None,
    ) -> bytes:
        """Build a binary SQLite 3 seed image from ``schema_sql`` and optional ``seed_fn``.

        Args:
            schema_sql: SQL DDL script initializing tables and indexes.
            seed_fn: Optional fixture seeder receiving the open connection.

        Returns:
            Raw SQLite 3 database bytes.

        """
        return build_seed_bytes(schema_sql, seed_fn)

    async def reset(self, *, persist: bool = False) -> None:
        """Reset the live SQLite worker state to :attr:`seed_bytes` via ``deserialize()``.

        Args:
            persist: Whether to also overwrite the persisted ``IndexedDBPort``
                snapshot. Defaults to ``False``.

        """
        if isinstance(self._target, SqliteWorkerConnection):
            await self._target.reset_seed(self.seed_bytes, persist=persist)
            return
        client = self._target._resolve_client()
        await _RESET_SEED_PROC(client, _ImportDbParams(data=self.seed_bytes, persist=persist))

    async def export_bytes(self) -> bytes:
        """Export the live SQLite database bytes from the target worker or connection.

        Returns:
            Raw SQLite 3 ``.db`` bytes.

        """
        if isinstance(self._target, SqliteWorkerConnection):
            return await self._target.export_bytes()
        client = self._target._resolve_client()
        res = await _EXPORT_DB_PROC(client, _ControlEmptyParams())
        return res.data

    async def dump_to(self, path: str | Path) -> Path:
        """Write the current live SQLite database image to ``path`` for offline inspection.

        Args:
            path: Destination filesystem path for the ``.db`` dump file.

        Returns:
            Resolved :class:`~pathlib.Path` of the written ``.db`` file.

        """
        dest = Path(path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        data = await self.export_bytes()
        dest.write_bytes(data)
        return dest.resolve()


__all__ = [
    "FakeDataSource",
    "FakeQueryClient",
    "RecordedCall",
    "SqliteTestHarness",
    "build_seed_bytes",
]
