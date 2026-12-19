---
title: Deployment Templates
description: Production blueprints under templates/ for FastAPI + PostgreSQL/Aurora, Cloudflare D1 Edge + local SQLite sync, and Closed-Network Snowpark Container Services (SPCS) with CLI secret-guard verification.
---

# Deployment Templates

The repository ships three runnable starter blueprints under `templates/` demonstrating clean separation between server secrets/runtime wiring at the project root and browser-bundled WebComPy code inside the application package. Every template builds cleanly in both `runtime_mode="pyodide"` and `runtime_mode="micropython-worker"` and is verified by CI against the CLI fail-closed secret guard.

## Template comparison

| Template | Server connector | Browser / Worker pattern | Serving & runtime | Target hosting |
|---|---|---|---|---|
| `templates/fastapi-aurora-pg/` | `AsyncClientConnection` (`SQLAlchemy AsyncEngine`) | `ServerDataSource` + `use_query` / `use_mutation` | FastAPI host + `compose_server_lifespan` + `create_asgi_app` | Docker / ECS / Aurora PostgreSQL |
| `templates/cloudflare-d1-edge/` | `AsyncClientConnection` (`httpx.AsyncClient` → D1 Proxy Worker) | `ServerDataSource` + `SqliteWorkerConnection` (`TableSyncSpec`) | WebComPy ASGI + Cloudflare D1 Proxy Worker (`wrangler.toml`) | Edge Proxy / Offline-first D1 |
| `templates/closed-network-spcs/` | `DBAPIConnection(scope="request")` (`snowflake-connector-python`) | `WorkerPoolExecutor` + `ArrowTableBytes` (`WCPB` v1) | `standalone=True` prebuilt zero-CDN + strict CSP | Snowpark Container Services (SPCS) |

## 1. FastAPI + PostgreSQL / AWS Aurora (`templates/fastapi-aurora-pg/`)

```text
templates/fastapi-aurora-pg/
├── connections.toml.example     # Outside sales_app/; uses ${DATABASE_URL}
├── pyproject.toml               # sqlalchemy[asyncio], asyncpg, fastapi, webcompy-data-server
├── Dockerfile
├── compose.yaml                 # App container + postgres:16 service
├── server.py                    # FastAPI + compose_server_lifespan([data_plugin]) + host.add_route
└── sales_app/                   # Browser/SSR package only (contracts.py, app.py, webcompy_config.py)
```

- **Why `server.py` mounts WebComPy**: `server.py` builds `serving = create_asgi_app(app, build_config, mode="prod")` (with `DataServerPlugin`), attaches `lifespan=compose_server_lifespan([data_plugin])` on a FastAPI `host`, registers `create_dispatcher_app(app.rpc, plugin_runner=lifespan.runner)` via `host.add_route(app.rpc.path, ..., methods=["POST"])` (avoiding `host.mount()` trailing-slash `307` redirects on `POST /_webcompy-rpc`), mounts `serving.asgi` at `"/"`, and calls `configure_server_context(app, root_app=host)` so SSR self-site fetches dispatch in-process.
- **Secret isolation**: `DATABASE_URL` and `connections.toml` live strictly at the container root; `sales_app/` contains only `contracts.py`, UI components, and `webcompy_config.py` (with `dependencies=["webcompy-data"]`).

## 2. Cloudflare D1 + Edge Proxy (`templates/cloudflare-d1-edge/`)

```text
templates/cloudflare-d1-edge/
├── connections.toml.example     # Common options (URL/token via D1_PROXY_URL & D1_PROXY_TOKEN_FILE)
├── pyproject.toml               # httpx, webcompy-data-server
├── d1-proxy-worker/
│   ├── wrangler.toml            # D1 database binding
│   └── src/index.js             # Parameterized prepared-statement D1 proxy
├── server.py                    # WebComPy ASGI + AsyncClientConnection(httpx.AsyncClient)
└── edge_app/                    # Shared SQLite-dialect contracts + SqliteWorkerConnection sync
```

- **Why a D1 Proxy Worker**: Calling Cloudflare's REST control-plane API per user query adds HTTP round-trip latency and exposes broad API tokens. The included `d1-proxy-worker` sits co-located on Cloudflare's edge with a scoped bearer token and executes allowlisted prepared statements against the D1 `env.DB` binding.
- **Shared SQLite dialect**: Both D1 (server) and `SqliteWorkerConnection` (browser) run SQLite 3, so `edge_app/` shares the exact schema and pulls delta updates with `TableSyncSpec(mode="upsert")` for instant local queries.

## 3. Closed-Network / Snowpark Container Services (`templates/closed-network-spcs/`)

```text
templates/closed-network-spcs/
├── connections.toml.example     # SPCS token file / keypair env config
├── pyproject.toml               # snowflake-connector-python, pyarrow, webcompy-data-server[arrow]
├── Dockerfile                   # Multi-stage `webcompy prebuild` with standalone=True (zero CDN)
├── spcs_service_spec.yaml       # SPCS ingress, secrets, and readiness probe spec
├── server.py                    # DataServerPlugin + DBAPIConnection(scope="request") Arrow WCPB
└── warehouse_app/               # standalone=True UI + zero-copy ArrowTableBytes processing
```

- **Zero external CDN (`standalone=True`)**: `warehouse_app/webcompy_config.py` sets `standalone=True` (which automatically resolves `runtime_serving="local"`, `wasm_serving="local"`, and `serve_all_deps=True`), running `python -m webcompy prebuild` inside `Dockerfile` so zero requests leave the closed SPCS network at runtime.
- **Caller's Rights & `scope="request"`**: `server.py` reads `Sf-Context-Current-User-Token` from `RpcRequestContext` inside a `scope="request"` `DBAPIConnection` factory, forbidding `cache_scope="global"` and tearing down every request connection via `AsyncExitStack`.

## Security, streaming & CSP checklist

- **Keep secrets outside `app_package_path`**: Never place `connections.toml`, `.env*`, `*.p8`, `*.pem`, `*.key`, or `*credentials*.json` inside `sales_app/`, `edge_app/`, `warehouse_app/`, or `static_files_dir`. The CLI secret guard scans source directories, static files, resource allow-lists, worker packages, and emitted `.zip`/`.whl` archives before writing output.
- **Reverse-proxy timeouts vs `DatasetTicket`**: Long-running HTTP RPC streams can hit ALB / Cloudflare / ingress idle timeouts (`60s`–`100s`). For bulk Parquet or Arrow downloads, return a short-lived `DatasetTicket` built with `build_dataset_ticket()` so the browser fetches directly from R2/S3/Snowflake stages.
- **Strict CSP in closed networks**: With `standalone=True`, all scripts, WASM, and `.zip` bundles load from same-origin `/_webcompy-*` routes (`script-src 'self' 'wasm-unsafe-eval'; worker-src 'self' blob:; connect-src 'self'`), avoiding third-party CDN domains and avoiding `'unsafe-eval'`.
- **Use `principal_resolver` on multi-tenant deployments**: Configure `DataServerPlugin(..., principal_resolver=...)` whenever `cache_scope="user"` is active so authenticated principals are partitioned cleanly and unauthenticated callers bypass caching fail-closed.

## Next steps

- Configure connectors, 3-tier precedence, and `SecretValue` rules in [Database Connections](/documents/server/database-connections).
- Review host FastAPI mounting and `create_prebuilt_asgi_app()` in [ASGI Integration](/documents/server/asgi-integration).
- Check offline `standalone=True` serving behavior in [Serving Modes](/documents/server/serving-modes).
- Try local SQLite + worker P2P analytics in [Local SQLite & Parallel Analytics](/documents/examples/local-sqlite-analytics).
- Full API: [Data Packages API](/documents/api/data-packages).
