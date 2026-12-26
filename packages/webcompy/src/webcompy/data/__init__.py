"""Pure-Python declarative data contracts, DataSource DI, SWR cache, and local SQLite sync.

LLM-friendly documentation is published at https://webcompy.net/llms.txt
(compact: https://webcompy.net/llms-small.txt, full: https://webcompy.net/llms-full.txt).
"""

from __future__ import annotations

from webcompy.data.cache import (
    CacheKey,
    ClientQueryCache,
    canonical_params_key,
    get_query_cache,
)
from webcompy.data.cache_persistence import (
    IndexedDBCachePersistence,
    get_cache_persistence,
    provide_cache_persistence,
)
from webcompy.data.contracts import (
    INTERNAL_CONTROL_PREFIX,
    MutationContract,
    QueryContract,
    StreamingQueryContract,
)
from webcompy.data.datasource import (
    DataSource,
    ServerDataSource,
    WorkerDataSource,
    inject_data_source,
    provide_data_source,
)
from webcompy.data.hooks import (
    MutationResult,
    QueryResult,
    StreamingQueryResult,
    TableSyncResult,
    use_mutation,
    use_query,
    use_streaming_query,
    use_table_sync,
)
from webcompy.data.sqlite_worker import (
    SQLITE_HEADER_MAGIC,
    DurabilityMode,
    SqliteWorkerConnection,
)
from webcompy.data.sync import (
    SYNC_META_TABLE_SQL,
    SyncEngine,
    SyncMode,
    SyncRunResult,
    TableSyncSpec,
)
from webcompy.data.tickets import DatasetFormat, DatasetTicket
from webcompy.data.types import ArrowTableBytes, ParquetBytes

__all__ = [
    "INTERNAL_CONTROL_PREFIX",
    "SQLITE_HEADER_MAGIC",
    "SYNC_META_TABLE_SQL",
    "ArrowTableBytes",
    "CacheKey",
    "ClientQueryCache",
    "DataSource",
    "DatasetFormat",
    "DatasetTicket",
    "DurabilityMode",
    "IndexedDBCachePersistence",
    "MutationContract",
    "MutationResult",
    "ParquetBytes",
    "QueryContract",
    "QueryResult",
    "ServerDataSource",
    "SqliteWorkerConnection",
    "StreamingQueryContract",
    "StreamingQueryResult",
    "SyncEngine",
    "SyncMode",
    "SyncRunResult",
    "TableSyncResult",
    "TableSyncSpec",
    "WorkerDataSource",
    "canonical_params_key",
    "get_cache_persistence",
    "get_query_cache",
    "inject_data_source",
    "provide_cache_persistence",
    "provide_data_source",
    "use_mutation",
    "use_query",
    "use_streaming_query",
    "use_table_sync",
]
