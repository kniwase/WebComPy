"""Pure-Python declarative data contracts, DataSource DI, SWR cache, and local SQLite sync."""

from __future__ import annotations

from webcompy_data.contracts import (
    INTERNAL_CONTROL_PREFIX,
    MutationContract,
    QueryContract,
    StreamingQueryContract,
)
from webcompy_data.datasource import (
    DataSource,
    ServerDataSource,
    WorkerDataSource,
    inject_data_source,
    provide_data_source,
)
from webcompy_data.tickets import DatasetFormat, DatasetTicket
from webcompy_data.types import ArrowTableBytes, ParquetBytes

__all__ = [
    "INTERNAL_CONTROL_PREFIX",
    "ArrowTableBytes",
    "DataSource",
    "DatasetFormat",
    "DatasetTicket",
    "MutationContract",
    "ParquetBytes",
    "QueryContract",
    "ServerDataSource",
    "StreamingQueryContract",
    "WorkerDataSource",
    "inject_data_source",
    "provide_data_source",
]
