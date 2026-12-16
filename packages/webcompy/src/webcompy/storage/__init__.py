"""Browser storage composables for ``localStorage``, ``sessionStorage``, and IndexedDB."""

from webcompy.ports._indexed_db import StorageQuotaError
from webcompy.storage._composable import use_local_storage, use_session_storage
from webcompy.storage._indexed_db import IndexedDBState, get_indexed_db_port, use_indexed_db

__all__ = [
    "IndexedDBState",
    "StorageQuotaError",
    "get_indexed_db_port",
    "use_indexed_db",
    "use_local_storage",
    "use_session_storage",
]
