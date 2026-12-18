"""Presigned dataset download ticket helpers for object storage and DWH stages."""

from __future__ import annotations

import math
from collections.abc import Awaitable, Sequence
from datetime import UTC, datetime, timedelta
from typing import Protocol

from webcompy_data.tickets import DatasetFormat, DatasetTicket


class PresignedUrlProvider(Protocol):
    """Protocol for generating short-lived presigned dataset download URLs."""

    def create_presigned_url(
        self,
        object_key: str,
        *,
        ttl_seconds: float = 300.0,
    ) -> Awaitable[str] | str:
        """Generate a presigned download URL for ``object_key``.

        Args:
            object_key: Storage object path or stage location.
            ttl_seconds: Desired expiration lifetime in seconds.

        Returns:
            A presigned URL string (or an awaitable yielding one).

        """
        ...


def build_dataset_ticket(
    url: str,
    *,
    format: DatasetFormat,
    row_count: int | None = None,
    byte_size: int | None = None,
    ttl_seconds: float = 300.0,
    headers: Sequence[tuple[str, str]] = (),
    now: datetime | None = None,
) -> DatasetTicket:
    """Construct a :class:`~webcompy_data.DatasetTicket` with an ISO-8601 expiration timestamp.

    Args:
        url: Presigned or direct download URL.
        format: Dataset format identifier (``"arrow_ipc"``, ``"parquet"``,
            ``"csv"``, ``"jsonl"``, or ``"sqlite_db"``).
        row_count: Optional row count metadata.
        byte_size: Optional byte size metadata.
        ttl_seconds: Positive lifetime in seconds used to compute ``expires_at``.
            Defaults to ``300.0``.
        headers: Optional sequence of ``(header_name, header_value)`` pairs.
        now: Optional UTC reference timestamp for deterministic testing.

    Returns:
        A validated :class:`~webcompy_data.DatasetTicket`.

    Raises:
        ValueError: If ``ttl_seconds`` is not a finite positive number.

    """
    if isinstance(ttl_seconds, bool) or not math.isfinite(ttl_seconds) or ttl_seconds <= 0:
        raise ValueError(f"ttl_seconds must be a finite positive number, got {ttl_seconds!r}")
    ref_time = datetime.now(UTC) if now is None else now.astimezone(UTC)
    expires_at = (ref_time + timedelta(seconds=ttl_seconds)).isoformat()
    return DatasetTicket(
        url=url,
        format=format,
        row_count=row_count,
        byte_size=byte_size,
        expires_at=expires_at,
        headers=tuple(headers),
    )


__all__ = [
    "PresignedUrlProvider",
    "build_dataset_ticket",
]
