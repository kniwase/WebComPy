"""Presigned dataset download ticket descriptors."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

DatasetFormat = Literal["arrow_ipc", "parquet", "csv", "jsonl", "sqlite_db"]
"""Supported external dataset payload formats for :class:`DatasetTicket`."""

_VALID_FORMATS = frozenset({"arrow_ipc", "parquet", "csv", "jsonl", "sqlite_db"})


@dataclass(frozen=True)
class DatasetTicket:
    """Descriptor for a short-lived presigned dataset download URL.

    Models direct object-storage or stage downloads (for example, S3, R2, GCS,
    or Snowflake stages) so large extracts bypass RPC proxy idle timeouts and
    download directly via ``FetchPort``.

    Args:
        url: Presigned or direct download URL.
        format: Payload format identifier (``"arrow_ipc"``, ``"parquet"``,
            ``"csv"``, ``"jsonl"``, or ``"sqlite_db"``).
        row_count: Optional number of rows in the dataset.
        byte_size: Optional expected payload size in bytes.
        expires_at: Optional ISO-8601 expiration timestamp string.
        headers: Optional tuple of ``(header_name, header_value)`` pairs to
            attach to the download request.

    Attributes:
        url: Presigned or direct download URL.
        format: Payload format identifier.
        row_count: Optional row count.
        byte_size: Optional payload byte size.
        expires_at: Optional ISO-8601 expiration timestamp string.
        headers: Tuple of ``(name, value)`` HTTP header pairs.

    """

    url: str
    format: DatasetFormat
    row_count: int | None = None
    byte_size: int | None = None
    expires_at: str | None = None
    headers: tuple[tuple[str, str], ...] = field(default=(), repr=False)

    def __post_init__(self) -> None:
        if not isinstance(self.url, str) or not self.url:
            raise ValueError("DatasetTicket.url must be a non-empty str")
        if self.format not in _VALID_FORMATS:
            raise ValueError(
                f"Unsupported DatasetTicket.format {self.format!r}; expected one of {sorted(_VALID_FORMATS)}"
            )
        if self.row_count is not None:
            if isinstance(self.row_count, bool) or not isinstance(self.row_count, int):
                raise TypeError(f"DatasetTicket.row_count must be int or None, got {type(self.row_count).__name__}")
            if self.row_count < 0:
                raise ValueError(f"DatasetTicket.row_count must be non-negative, got {self.row_count}")
        if self.byte_size is not None:
            if isinstance(self.byte_size, bool) or not isinstance(self.byte_size, int):
                raise TypeError(f"DatasetTicket.byte_size must be int or None, got {type(self.byte_size).__name__}")
            if self.byte_size < 0:
                raise ValueError(f"DatasetTicket.byte_size must be non-negative, got {self.byte_size}")
        if self.expires_at is not None and not isinstance(self.expires_at, str):
            raise TypeError(f"DatasetTicket.expires_at must be str or None, got {type(self.expires_at).__name__}")
        if isinstance(self.headers, (str, bytes, bytearray)) or not hasattr(self.headers, "__iter__"):
            raise TypeError("DatasetTicket.headers must be a sequence of (str, str) pairs")
        normalized_headers: list[tuple[str, str]] = []
        for entry in self.headers:
            if not isinstance(entry, (tuple, list)) or len(entry) != 2:
                raise TypeError(f"Each DatasetTicket.headers entry must be a (str, str) pair, got {entry!r}")
            k, v = entry
            if not isinstance(k, str) or not isinstance(v, str):
                raise TypeError("DatasetTicket.headers keys and values must be str")
            normalized_headers.append((k, v))
        object.__setattr__(self, "headers", tuple(normalized_headers))


__all__ = [
    "DatasetFormat",
    "DatasetTicket",
]
