# Proposal: Consolidate Data Packages into Core and Server

## Why

WebComPy currently distributes six lockstep workspace packages (`webcompy`, `webcompy-server`, `webcompy-cli`, `webcompy-testing`, `webcompy-data`, `webcompy-data-server`). Measured at v0.0.21, `webcompy-data` adds only 43.9 KB zipped with zero external dependencies, and `webcompy-data-server` adds only 42.6 KB zipped with `pyarrow` already isolated as an optional extra. Maintaining two extra PyPI distributions increases release friction, dependency-pin surface, and import indirection (`webcompy_data` vs `webcompy.data`) for upcoming `webcompy.ui` data-centric components (`DataTable`, `Stat`, `Figure`) that integrate directly with `QueryResult`.

Consolidating `webcompy-data` into `webcompy.data` and `webcompy-data-server` into `webcompy_server.data` reduces the workspace to four cohesive packages (`webcompy`, `webcompy-server`, `webcompy-cli`, `webcompy-testing`) while keeping Pyodide worker payloads lean by pruning unused `webcompy.ui` modules from worker `.zip` archives.

## What Changes

- **Absorb `webcompy-data` into `webcompy.data`**: Move client data contracts, `DataSource` DI, `ClientQueryCache`, reactive hooks, columnar wrappers, `DatasetTicket`, worker data source, IndexedDB persistence, and test doubles under `webcompy.data` (lazy PEP 562 submodule of `webcompy` with zero external dependencies and lazy `sqlite3` import).
- **Absorb `webcompy-data-server` into `webcompy_server.data`**: Move `connections.toml` loader, `SecretValue`, `ConnectorRegistry`, `ServerCacheStore`, `DataServerPlugin`, `BaseConnection`, `build_dataset_ticket`, connectors, and test doubles under `webcompy_server.data`, relocating the optional `arrow = ["pyarrow>=17.0"]` extra to `webcompy-server` (and re-exposing `webcompy[arrow]`).
- **Retire standalone data packages**: Remove `packages/webcompy-data` and `packages/webcompy-data-server` from workspace configuration, lockstep release scripts, CI matrices, and wheel distribution metadata. No backward-compatibility shims for `webcompy_data` or `webcompy_data_server` are retained.
- **Worker `.zip` UI pruning**: Update dependency packaging so worker archives exclude `webcompy.ui` subpackage modules when the worker's AST imports do not reference `webcompy.ui`, saving ~112.8 KB zipped per non-UI worker.

## Behavior Boundaries Affected

- `api`: Public import paths move from `webcompy_data.*` to `webcompy.data.*` and from `webcompy_data_server.*` to `webcompy_server.data.*`; `webcompy.data` resolves lazily via PEP 562 on `webcompy`; `webcompy[arrow]` and `webcompy-server[arrow]` replace `webcompy-data-server[arrow]`.
- `contract`: Workspace topology narrows from 6 to 4 published distributions; lockstep release scripts and dependency resolver server-only checks target the 4-package set; worker `.zip` bundles omit `webcompy.ui` when unused.

## Non-goals

- Changing `webcompy.data` query semantics, cache eviction policies, or connector protocols.
- Splitting `webcompy.ui` out of `webcompy` into a separate package.
- Retaining deprecated alias packages `webcompy-data` or `webcompy-data-server` on PyPI.
