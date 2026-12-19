# Cloudflare D1 + Edge Offline Sync Template

Reference blueprint connecting `webcompy-data-server`'s `AsyncClientConnection` (`httpx.AsyncClient`) to a co-located Cloudflare D1 Proxy Worker while synchronizing SQLite-dialect delta batches into browser-resident `SqliteWorkerConnection`.

## Layout & Secret Isolation

- `connections.toml.example`, `server.py`, and `d1-proxy-worker/` live outside `edge_app/`.
- `edge_app/` runs `SqliteWorkerConnection` inside a Web Worker using PyScript's built-in `sqlite3` stdlib and pulls watermark delta updates via `TableSyncSpec(mode="upsert")`.
