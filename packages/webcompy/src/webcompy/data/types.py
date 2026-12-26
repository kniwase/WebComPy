"""Zero-dependency binary columnar payload wrappers for RPC and Worker transport."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ArrowTableBytes:
    """Zero-dependency container for Apache Arrow IPC stream bytes.

    Because ``data`` is a raw ``bytes`` field on a dataclass, ``WCPB`` v1 RPC
    frames and Web Worker Transferable codecs transport it without Base64
    expansion.

    Args:
        data: Raw Arrow IPC stream bytes.
        schema_hint: Optional human-readable or application-defined schema
            descriptor string.
        row_count: Optional number of rows contained in the table.

    Attributes:
        data: Raw Arrow IPC stream bytes.
        schema_hint: Optional schema descriptor string.
        row_count: Optional row count.

    """

    data: bytes
    schema_hint: str = ""
    row_count: int | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.data, bytes):
            raise TypeError(f"ArrowTableBytes.data must be bytes, got {type(self.data).__name__}")
        if not isinstance(self.schema_hint, str):
            raise TypeError(f"ArrowTableBytes.schema_hint must be str, got {type(self.schema_hint).__name__}")
        if self.row_count is not None:
            if isinstance(self.row_count, bool) or not isinstance(self.row_count, int):
                raise TypeError(f"ArrowTableBytes.row_count must be int or None, got {type(self.row_count).__name__}")
            if self.row_count < 0:
                raise ValueError(f"ArrowTableBytes.row_count must be non-negative, got {self.row_count}")

    @classmethod
    def from_pyarrow(cls, table: Any, *, schema_hint: str = "") -> ArrowTableBytes:
        """Serialize a ``pyarrow.Table`` into an :class:`ArrowTableBytes` wrapper.

        Imports ``pyarrow`` lazily so ``webcompy.data`` stays standard-library
        only when ``pyarrow`` is not installed.

        Args:
            table: A ``pyarrow.Table`` instance to serialize to Arrow IPC
                stream bytes.
            schema_hint: Optional schema descriptor override. Defaults to the
                string representation of ``table.schema`` when omitted.

        Returns:
            An :class:`ArrowTableBytes` containing the serialized IPC stream.

        Raises:
            ImportError: If ``pyarrow`` is not installed in the active runtime.

        """
        try:
            import pyarrow as pa
            import pyarrow.ipc as pa_ipc
        except ImportError as err:
            raise ImportError(
                "pyarrow is required for ArrowTableBytes.from_pyarrow(); install pyarrow to use this helper"
            ) from err

        sink = pa.BufferOutputStream()
        with pa_ipc.new_stream(sink, table.schema) as writer:
            writer.write_table(table)
        hint = schema_hint or str(table.schema)
        return cls(data=sink.getvalue().to_pybytes(), schema_hint=hint, row_count=int(table.num_rows))

    def to_pyarrow(self) -> Any:
        """Deserialize the Arrow IPC bytes into a ``pyarrow.Table``.

        Imports ``pyarrow`` lazily inside the method body.

        Returns:
            A ``pyarrow.Table`` reconstructed from ``self.data``.

        Raises:
            ImportError: If ``pyarrow`` is not installed in the active runtime.

        """
        try:
            import pyarrow as pa
            import pyarrow.ipc as pa_ipc
        except ImportError as err:
            raise ImportError(
                "pyarrow is required for ArrowTableBytes.to_pyarrow(); install pyarrow to use this helper"
            ) from err

        reader = pa_ipc.open_stream(pa.BufferReader(self.data))
        return reader.read_all()


@dataclass(frozen=True)
class ParquetBytes:
    """Zero-dependency container for Apache Parquet file bytes.

    Travels zero-Base64 over ``WCPB`` v1 RPC frames and Web Worker Transferable
    codecs.

    Args:
        data: Raw Parquet file bytes.
        row_count: Optional number of rows in the Parquet payload.
        compression: Optional compression codec label (for example,
            ``"snappy"`` or ``"zstd"``).

    Attributes:
        data: Raw Parquet file bytes.
        row_count: Optional row count.
        compression: Optional compression codec label.

    """

    data: bytes
    row_count: int | None = None
    compression: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.data, bytes):
            raise TypeError(f"ParquetBytes.data must be bytes, got {type(self.data).__name__}")
        if self.row_count is not None:
            if isinstance(self.row_count, bool) or not isinstance(self.row_count, int):
                raise TypeError(f"ParquetBytes.row_count must be int or None, got {type(self.row_count).__name__}")
            if self.row_count < 0:
                raise ValueError(f"ParquetBytes.row_count must be non-negative, got {self.row_count}")
        if not isinstance(self.compression, str):
            raise TypeError(f"ParquetBytes.compression must be str, got {type(self.compression).__name__}")


__all__ = [
    "ArrowTableBytes",
    "ParquetBytes",
]
