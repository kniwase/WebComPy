# Spec Delta

## ADDED Requirements

### Requirement: IndexedDBPort ABC and ServerIndexedDBPort shall exist in the port hierarchy

`webcompy.ports` SHALL define `StorageQuotaError(WebComPyException)` and an `IndexedDBPort` abstract base class declaring `noop: bool = False`, `async get(self, key: str) -> bytes | None`, `async put(self, key: str, value: bytes | bytearray | memoryview) -> None`, `async delete(self, key: str) -> None`, `async keys(self, prefix: str = "") -> list[str]`, `async clear(self, prefix: str = "") -> None`, and `close(self) -> None` (default no-op) without importing components or signals. `ServerIndexedDBPort` in `webcompy_server.ports` SHALL set `noop = True`, return `None` from `get`, return `[]` from `keys`, and perform no-ops on `put`, `delete`, `clear`, and `close`.

#### Scenario: ServerIndexedDBPort degrades safely during SSR
- **WHEN** `ServerIndexedDBPort()` methods `get`, `put`, `delete`, `keys`, and `clear` are awaited during SSR
- **THEN** `port.noop` SHALL be `True`, `get("k")` SHALL return `None`, `keys()` SHALL return `[]`, and mutating methods SHALL complete without error
