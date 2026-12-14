# Proposal: Server RPC Request Context, Server Plugins, Authenticated Subscriptions, and CLI Secret Guard

## Why

WebComPy's contract-based JSON-RPC layer (`webcompy.rpc` and `webcompy_server.rpc`) provides end-to-end statically typed `Procedure`, `StreamingProcedure`, and `Subscription` contracts across HTTP, Server-Sent Events (SSE), and WebSocket transports, while `WorkerServer` (`#353`) already provides hierarchical worker-lifetime and per-call `DIScope` + `contextlib.AsyncExitStack` resource management on the client worker side. However, four foundational server-side and build-security capabilities are currently missing before WebComPy applications and first-party server extensions (such as multi-database connectors for PostgreSQL, MySQL, AWS Aurora, Cloudflare D1, DuckDB, or Snowflake, as well as authentication and caching layers) can run safely in production:

1. **No request context or per-call DI scope in server RPC handlers**: Bound RPC implementations strictly accept a single `params: P` dataclass argument (`ProcedureRegistry.bind`), and `webcompy_server.rpc` currently executes handlers without an active `DIScope`, `AsyncExitStack`, or request/response metadata handle. Handlers cannot inspect incoming HTTP/WebSocket headers (`Authorization`, reverse-proxy identity headers), cookies, query parameters, client addresses, or ASGI `scope["state"]`, cannot set HTTP response headers or `Set-Cookie` headers (such as session rotation or `Cache-Control`), and cannot deterministically clean up per-request database sessions or transactions on generator cancellation or disconnect.
2. **No server-only plugin lifecycle or server-side RPC middleware**: `WebComPyPlugin` (`webcompy.plugin`) is configured on `WebComPyAppConfig.plugins` inside the core `webcompy` package and is bundled into browser `.whl`/`.zip` archives. Server-only integrations—such as async SQLAlchemy/Aurora engine pools, Cloudflare D1 HTTP clients, DuckDB/Snowflake pools, Redis/Valkey caches, and JWT/OAuth/IAM server RPC middlewares—cannot use `WebComPyPlugin` without leaking server-only imports into WASM bundles, and `webcompy_server` currently exposes no ASGI `lifespan` startup/shutdown hook or server-side RPC middleware chain.
3. **Cross-tenant data leakage risk in shared `SubscriptionHub` streams**: `SubscriptionHub` currently multiplexes live streams and bounded replay buffers strictly by `(method, params_key)`. Any two WebSocket clients subscribing with identical `params` share the exact same async generator and replay buffer regardless of their authenticated identity or tenant, making authenticated or row-level-filtered live subscriptions unsafe.
4. **Accidental credential bundling into browser wheels, static outputs, and resources**: Because WebComPy packages entire Python source directories (`app_package_path` and external `WorkerBuildConfig.package_path`), copies `static_files_dir`, and serves/embeds `resource_allow_list` into browser-accessible artifacts across `pyodide` and `micropython-worker` runtime modes, placing server credential files (`connections.toml`, `.webcompy/**`, `.env`, `.env.*`, `*.p8`, `*.pem`, `*.key`, `*.pfx`, `*.p12`, `*credentials*.json`) inside an app or worker directory would silently ship database secrets or private keys to every browser client.

Consolidating these four cohesive server-RPC and build-security foundations into a single right-sized change establishes the security and lifecycle bedrock for arbitrary database integrations while remaining 100% orthogonal to client-side Local-First browser port changes.

## What Changes

- **Transport-Normalized `RpcRequestContext` and `RpcResponseMeta` (`webcompy.rpc._context`)**:
  - Introduce immutable `RpcRequestContext` (`transport: Literal["http", "ws", "sse", "in_process"]`, `path`, lowercase-normalized `headers`, `cookies`, multi-value `query_params`, `client`, and read-only `asgi_state`) and `RpcResponseMeta` (`set_header`, `append_header`, `set_cookie`, `delete_cookie`, raising `RpcResponseMetaError` when mutated on `"ws"` or `"sse"` transports where HTTP response headers are unavailable or already committed) in `webcompy.rpc`, free of Starlette dependencies and resolvable inside server RPC handlers via `inject(RpcRequestContext)` and `inject(RpcResponseMeta)` without altering the single-`params` contract signature rule.
- **Hierarchical Server RPC `DIScope` + `AsyncExitStack` & Safe Self-Site SSR Header Forwarding (`webcompy_server`)**:
  - Execute HTTP unary, HTTP batch (per-entry child scopes sharing the HTTP request's `RpcRequestContext` and `RpcResponseMeta`), HTTP SSE (`_run_sse_stream`), and WebSocket (`create_rpc_ws_endpoint`, `StreamCallHub`, `SubscriptionHub`) RPC handlers inside isolated child `DIScope`s parented to a server-lifetime `DIScope`, each providing `contextlib.AsyncExitStack` (`await stack.aclose()` before `scope.dispose()`).
  - Forward incoming SSR page request `Cookie` and `Authorization` headers through per-context `ServerFetchPort` clones strictly on self-site URLs (`is_self_site_url(url) == True`, never external origins) so authenticated SSR RPC calls observe the caller's credentials.
- **Server-Only `ServerPlugin`, `ServerRpcMiddleware`, and ASGI/FastAPI Lifespan Composition (`webcompy_server._plugin`, `webcompy_server._asgi`, `webcompy_server.contrib.fastapi`, `webcompy_cli.config`)**:
  - Add `ServerPlugin` (`name`, `on_startup(scope: DIScope)`, `on_shutdown(scope: DIScope)`, `get_server_rpc_middlewares()`), `ServerRpcCall`, `NextServerRpcCall`, `ServerRpcMiddleware`, and `compose_server_lifespan` in `webcompy_server` (plus `create_webcompy_lifespan` in `webcompy_server.contrib.fastapi`), wired into `_assemble_ssr_asgi`, `create_prebuilt_asgi_app(..., server_plugins=...)`, and `WebComPyServerConfig.plugins` with ordered startup, reverse-order shutdown, startup-failure rollback of already-started plugins, and strict exclusion from browser wheels.
- **Authenticated & Tenant-Isolated `Subscription` Streams (`webcompy.rpc._contracts`, `webcompy.rpc._registry`, `webcompy_server.rpc._subscriptions`)**:
  - Extend `Subscription` with `scope: Literal["shared", "connection"] = "shared"` and `partition_key: Callable[[], str | None] | None = None`. Key `SubscriptionHub` streams by `(method, params_key, partition_token)`, evaluate `partition_key()` inside the active subscribe `DIScope`, reject `None` or `RpcError` fail-closed without falling back to a shared bucket, isolate replay buffers and idle reaping per partition, and immediately tear down `scope="connection"` private streams on unsubscribe or socket disconnect.
- **Fail-Closed CLI Secret & Credential File Guard (`webcompy_cli._secret_guard`, `_wheel_builder`, `_build`, `_static_files`, `_output`, `_prebuild`, `_generate`, `_server`, `WebComPyBuildConfig`)**:
  - Add a fail-closed secret scanner rejecting default forbidden patterns (`connections.toml`, `.webcompy/**`, `.env`, `.env.*`, `*.p8`, `*.pem`, `*.key`, `*.pfx`, `*.p12`, `*credentials*.json`; `*.db` seed/fixture files allowed; `.venv`/`venv`/`.git`/`__pycache__`/`.webcompy_modules`/`.webcompy-build` and build output directories pruned) across `app_package_path`, `static_files_dir`, `resource_allow_list`, external `WorkerBuildConfig.package_path`, and wheel/zip payload builders in both `pyodide` and `micropython-worker` modes, with pinpoint opt-out via `WebComPyBuildConfig.allow_secret_like_files: tuple[str, ...] = ()`.
- **In-Process RPC Context Testing Helper (`webcompy_testing._rpc`)**:
  - Provide `test_rpc_context(...)` in `webcompy_testing` for browserless unit testing of RPC procedures, `ServerRpcMiddleware`, and `Subscription.partition_key` functions with deterministic `AsyncExitStack` and `DIScope` teardown.

## Capabilities

### New Capabilities

- None (cleanly extends existing RPC, DI, plugin, server-ASGI, config-separation, CLI, wheel-builder, and testing capabilities).

### Modified Capabilities

- `json-rpc`: Add `RpcRequestContext`, `RpcResponseMeta` (`RpcResponseMetaError`), HTTP response header/cookie emission on unary/batch responses, and per-request/per-entry/per-SSE-stream `DIScope` + `contextlib.AsyncExitStack` lifecycle management.
- `rpc-websocket`: Add connection-level and per-operation `DIScope` + `AsyncExitStack` lifecycles across WebSocket unary/batch/stream/subscribe calls, and partition/connection stream isolation in `SubscriptionHub`.
- `rpc-contracts`: Extend `Subscription` and `SubscriptionInfo` with `scope: Literal["shared", "connection"] = "shared"` and `partition_key: Callable[[], str | None] | None = None` while preserving single-`params` handler signatures.
- `rpc-middleware`: Add server-side `ServerRpcMiddleware`, `ServerRpcCall`, and `NextServerRpcCall` in `webcompy_server` wrapping HTTP, SSE, and WebSocket RPC execution inside the active per-call `DIScope`.
- `plugin-system`: Add server-only `ServerPlugin` and `compose_server_lifespan` / `create_webcompy_lifespan` in `webcompy_server` and `webcompy_server.contrib.fastapi`, strictly separated from browser-bundled `WebComPyPlugin`.
- `di-injection`: Define hierarchical server RPC DI scopes (`server_scope` → request/connection scope → per-call scope with `contextlib.AsyncExitStack`) mirroring worker RPC DI semantics.
- `server-fetch-asgi`: Forward incoming SSR request `Cookie` and `Authorization` headers on per-context `ServerFetchPort` clones strictly for self-site ASGI fetches.
- `config-separation`: Add `WebComPyServerConfig.plugins` and `WebComPyBuildConfig.allow_secret_like_files` strictly in `webcompy_cli.config` outside `WebComPyAppConfig`.
- `cli`: Enforce fail-closed secret/credential file scanning across `start`, `generate`, and `prebuild` (`pyodide` and `micropython-worker` modes, main app, resources, static files, and external worker packages).
- `wheel-builder`: Enforce defense-in-depth archive payload validation rejecting forbidden secret paths during `.whl` and `.zip` construction unless explicitly allow-listed.
- `testing-module`: Add `test_rpc_context` in `webcompy_testing` for unit-testing DI-injected server RPC handlers, middlewares, and subscription partition keys without an ASGI server.

## Known Issues Addressed

- **No New Globals / Multi-App Isolation (`_app_di_scope`, `_app_instance`)**: Server-lifetime providers (`ServerPlugin.on_startup`) and per-request `RpcRequestContext` / `RpcResponseMeta` / `AsyncExitStack` instances are strictly bound to per-ASGI-app `DIScope` trees activated via `ContextVar` (`with call_scope:`), introducing zero module-level global singletons and preserving full multi-app isolation in embedded FastAPI/Starlette deployments and concurrent tests.
- **Explicit Resource Disposal (`BrowserHistoryPort.__del__` anti-pattern)**: All per-call and streaming server resources (`AsyncExitStack`), connection-scoped subscriptions, and `ServerPlugin` pools unwind deterministically on call completion, client disconnect, or ASGI `lifespan.shutdown` without relying on `__del__`.
- **Unaddressed known issues**: Element-level `ReactiveList`/`ReactiveDict` granularity, MD5 component IDs, general VDOM diffing, and `BrowserHistoryPort.__del__` itself remain out of scope.

## Non-goals

- Binary RPC wire framing (`WCPB` v1) or `FetchPort`/`WebSocketPort` binary streaming extensions (delivered in Change 2, `feat-rpc-binary-transport-and-streaming`).
- Database-specific connection pools, `connections.toml` parsing, or `QueryContract`/`DataSource` abstractions (delivered in Changes 3–4, `feat-webcompy-data-client-and-sqlite` and `feat-webcompy-data-server-and-connectors`).
- Built-in authentication protocol implementations (OAuth2, OIDC, SAML, or JWT token issuance); this change provides the transport-agnostic `RpcRequestContext`, `RpcResponseMeta`, `ServerRpcMiddleware`, and `Subscription` partitioning hooks on which any auth scheme or reverse-proxy identity layer plugs in cleanly.
- Deep content entropy / regex secret scanning inside `.py` source strings (the CLI guard deterministically blocks credential and secret files by path/filename pattern fail-closed at zero external dependency cost).

## Impact

- **Prerequisite**: Builds directly on current `main` (`v0.0.18`, with PRs `#352`–`#362` merged). 100% independent of Local-First Track 2 browser port changes and executable immediately in parallel.
- `packages/webcompy`: New `rpc/_context.py`; updates to `app/_app.py`, `rpc/_contracts.py`, `rpc/_dispatch.py`, `rpc/_registry.py`, and `rpc/__init__.py`.
- `packages/webcompy-server`: New `_plugin.py`; updates to `__init__.py`, `_asgi.py`, `_context.py`, `ports/_fetch.py`, `contrib/fastapi.py`, `rpc/__init__.py`, `rpc/_dispatcher.py`, `rpc/_ws_endpoint.py`, `rpc/_streams.py`, and `rpc/_subscriptions.py`.
- `packages/webcompy-cli`: New `_secret_guard.py`; updates to `config/_build_config.py`, `config/_server_config.py`, `_wheel_builder.py`, `_static_files.py`, `_build.py`, `_output.py`, `_generate.py`, `_prebuild.py`, and `_server.py`.
- `packages/webcompy-testing`: New `_rpc.py`; updates to `__init__.py`.
- `docs_app/`, `scripts/`, `openspec/`, & `tests/`: API reference regeneration, `docs_app/llms_preamble.md` and `SPEC_INDEX.md` / review skill updates, and comprehensive CPython unit + ASGI integration tests.
