# Design: Server RPC Request Context, Server Plugins, Authenticated Subscriptions, and CLI Secret Guard

## Context

WebComPy separates browser-bundled runtime code (`packages/webcompy`) from the Starlette-based SSR/RPC server runtime (`packages/webcompy-server`), the build/dev toolchain (`packages/webcompy-cli`), and test doubles (`packages/webcompy-testing`). Across recent worker changes (`#353`, `#357`), `WorkerServer` established a clean DI pattern for RPC handlers:

1. Contract signatures stay strictly `(params: P) -> R` (validated by `ProcedureRegistry.bind`), keeping schema modules transport-neutral and fully type-checked by pyright across client, server, and Web Worker callers.
2. Side-channel runtime capabilities and lifecycle cleanup are accessed inside handlers via `webcompy.di.inject(...)`—specifically a server-owned parent `DIScope` and an isolated per-call child `DIScope` providing `contextlib.AsyncExitStack`.

Bringing `webcompy_server.rpc` up to architectural parity—while adding server-only lifecycle plugins (`ServerPlugin`), server-side RPC middleware (`ServerRpcMiddleware`), tenant/user-isolated WebSocket `Subscription` streams, and a fail-closed CLI credential-file guard—provides every primitive required by arbitrary database connectors (PostgreSQL, MySQL, AWS Aurora, Cloudflare D1, DuckDB, Snowflake), server caches, and enterprise authentication layers without adding any third-party dependencies or polluting WASM bundles.

## Goals / Non-Goals

### Goals

- Provide transport-normalized request inspection (`RpcRequestContext`) and HTTP response header/cookie control (`RpcResponseMeta`) via DI without modifying RPC contract call signatures or pulling Starlette into `webcompy`.
- Guarantee leak-free per-request and per-stream `DIScope` + `contextlib.AsyncExitStack` lifecycles across HTTP unary, HTTP batch, HTTP SSE, WebSocket RPC, and self-site SSR fetches.
- Introduce a strictly server-side `ServerPlugin` + `ServerRpcMiddleware` architecture wired into ASGI `lifespan` and FastAPI embedding, with zero presence in browser `.whl`/`.zip` archives.
- Eliminate cross-user and cross-tenant event/replay leakage in `SubscriptionHub` via declarative `scope` (`"shared"` vs `"connection"`) and DI-aware fail-closed `partition_key` callbacks on `Subscription`.
- Prevent accidental packaging or serving of secret and credential files (`connections.toml`, `.webcompy/**`, `.env*`, private keys, `*credentials*.json`) across all CLI commands, archive builders, static directories, resources, and external worker packages.

### Non-Goals

- Binary RPC wire framing (`WCPB` v1) or binary `FetchPort`/`WebSocketPort` streaming (handled in Change 2).
- Database connector implementations, `connections.toml` schema loading, or client `use_query` caching (handled in Changes 3–4).
- Coupling `webcompy` or `webcompy_server` to a specific auth vendor, ORM, or session store.

## Architecture & Decisions

### 1. Transport-Normalized `RpcRequestContext` and `RpcResponseMeta` via DI (`webcompy.rpc._context`)

- **Why DI instead of a second handler parameter**: Allowing `def get_orders(params: OrderParams, ctx: RpcRequestContext)` would complicate `_extract_signature` in `ProcedureRegistry.bind`, diverge from `WorkerServer` handlers (which have no HTTP request), and leak server concerns into contract binding. Resolving `ctx = inject(RpcRequestContext)` and `res_meta = inject(RpcResponseMeta)` uses WebComPy's existing class-key DI lookup (`di-injection`) while keeping handler signatures uniform.
- **`RpcRequestContext` contract**:
  ```python
  RpcTransportKind = Literal["http", "ws", "sse", "in_process"]

  @dataclass(frozen=True, slots=True)
  class RpcRequestContext:
      transport: RpcTransportKind
      path: str = "/_webcompy-rpc"
      headers: Mapping[str, str] = field(default_factory=dict)
      cookies: Mapping[str, str] = field(default_factory=dict)
      query_params: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
      client: tuple[str, int] | None = None
      asgi_state: Mapping[str, Any] = field(default_factory=dict)

      def header(self, name: str, default: str | None = None) -> str | None: ...
  ```
  - In `__post_init__`, `headers` keys are normalized to lowercase (joining duplicate headers per RFC 9110 with `", "`—or `"; "` for `cookie`—when constructed from raw ASGI `list[tuple[bytes, bytes]]`) and wrapped in `types.MappingProxyType` so handlers and middlewares cannot mutate shared request metadata in place. `cookies`, `query_params` (values coerced to `tuple[str, ...]`), and `asgi_state` (a read-only `MappingProxyType` view over `scope.get("state", {})` so upstream Starlette/FastAPI ASGI middlewares can pass `request.state.user` into WebComPy RPC handlers seamlessly) are likewise immutable views.
  - Helper constructor `build_rpc_request_context_from_scope(scope: Mapping[str, Any], *, transport: RpcTransportKind) -> RpcRequestContext` lives in `webcompy_server/rpc/` (using stdlib `urllib.parse.parse_qs` and `http.cookies.SimpleCookie`) so `webcompy.rpc._context` stays 100% pure stdlib with zero ASGI/Starlette assumptions.
- **`RpcResponseMeta` contract**:
  - Supports `set_header(name: str, value: str)`, `append_header(name: str, value: str)`, `set_cookie(key: str, value: str = "", *, max_age: int | None = None, expires: str | int | None = None, path: str = "/", domain: str | None = None, secure: bool = False, httponly: bool = False, samesite: Literal["lax", "strict", "none"] | None = "lax")`, and `delete_cookie(key: str, *, path: str = "/", domain: str | None = None, secure: bool = False, httponly: bool = False, samesite: Literal["lax", "strict", "none"] | None = "lax")`.
  - Protected framing headers (`content-type` and `content-length`) as well as CR/LF characters (`\r` / `\n`) in header names or values are rejected with `ValueError` in `set_header`/`append_header` so handlers cannot corrupt JSON-RPC wire framing or inject headers.
  - Transport enforcement: On `"http"` (unary and batch) and `"in_process"`, response headers and `Set-Cookie` headers are buffered in order and emitted onto `http.response.start` (even for `204 No Content` notification responses if mutated). On `"ws"` and `"sse"`, where the WebSocket upgrade has already completed or SSE headers commit before generator body execution, calling any mutator on `RpcResponseMeta` immediately raises `RpcResponseMetaError(WebComPyException)` rather than silently dropping security-critical `Set-Cookie` or `Cache-Control` directives.

### 2. Hierarchical Server RPC DI Scopes, `AsyncExitStack`, and Self-Site SSR Forwarding

- **Scope hierarchy**:
  ```
  server_scope: DIScope  (1 per ASGI app instance; populated by ServerPlugin.on_startup)
   ├── HTTP Unary Request ──► request_scope (RpcRequestContext[http], RpcResponseMeta, AsyncExitStack)
   ├── HTTP Batch Request ──► request_scope (RpcRequestContext[http], RpcResponseMeta)
   │                           └── entry_scope_i (AsyncExitStack; per-entry DI isolation)
   ├── HTTP SSE Stream    ──► stream_scope  (RpcRequestContext[sse], RpcResponseMeta[locked], AsyncExitStack)
   │                           (held open across generator iteration; closed on exhaustion/error/disconnect)
   └── WebSocket Endpoint ──► conn_scope    (RpcRequestContext[ws], RpcResponseMeta[locked])
                               ├── unary/notify call ──► call_scope (AsyncExitStack)
                               ├── batch entry_i     ──► entry_scope_i (AsyncExitStack)
                               ├── StreamCallHub     ──► stream_scope (AsyncExitStack; closed on done/error/cancel/close)
                               └── SubscriptionHub   ──► sub_check_scope (partition_key + ServerRpcMiddleware; AsyncExitStack)
  ```
- **Teardown ordering**: Mirrors `WorkerServer` (`di-injection`):
  ```python
  stack = contextlib.AsyncExitStack()
  call_scope.provide(contextlib.AsyncExitStack, stack)
  try:
      with call_scope:
          ...
  finally:
      with call_scope:
          await stack.aclose()
      call_scope.dispose()
  ```
  Note that `with call_scope:` in Python sets `_active_di_scope` via `ContextVar`. For asynchronous generators spawned as background tasks (`_run_sse_stream`, `StreamCallHub._run`), `with stream_scope:` wraps the task coroutine itself so every `anext()` turn of the async generator runs with `stream_scope` active in its `asyncio.Task` context without leaking to sibling tasks on the event loop!
- **Core `webcompy.rpc._dispatch` hook without server coupling**:
  - Extend `dispatch_payload` / `_process_entry` and `run_stream_call` with an optional `call_executor` / middleware hook (or scope wrapper callback) so `dispatch_payload(payload, registry)` continues to work standalone without any `DIScope` while `webcompy_server.rpc` injects per-entry child `DIScope` + `AsyncExitStack` + `ServerRpcMiddleware` execution cleanly.
- **Self-site SSR `Cookie` and `Authorization` forwarding (`ServerRenderContext` & `ServerFetchPort`)**:
  - Extend `WebComPyApp.create_render_context(..., request_headers: Mapping[str, str] | None = None)` / `ServerRenderContext` and `_asgi.py` (`send_html` / `send_hash_html`) to pass incoming `cookie` and `authorization` headers to `ServerFetchPort._clone_for_context(forwarded_headers=...)`.
  - In `ServerFetchPort.fetch()`, `forwarded_headers` are merged as defaults **only when `self.is_self_site_url(url)` is `True`** (explicit caller/middleware headers win case-insensitively), and are **never** attached to external `http://`/`https://` requests. Because `_response_cache` on the cloned `ServerFetchPort` is per-`ServerRenderContext` (1 per SSR page request), hydration `TransferFetchEntry` baking remains strictly isolated per user request.

### 3. Server-Only `ServerPlugin`, `ServerRpcMiddleware`, and Lifespan Composition (`webcompy_server._plugin`)

- **`ServerPlugin` & `ServerRpcMiddleware` contracts**:
  ```python
  @dataclass(frozen=True, slots=True)
  class ServerRpcCall:
      method: str
      params: Any
      kind: Literal["unary", "notify", "stream", "subscribe"]
      request_context: RpcRequestContext
      response_meta: RpcResponseMeta

  NextServerRpcCall: TypeAlias = Callable[[ServerRpcCall], Awaitable[Any]]

  class ServerRpcMiddleware(Protocol):
      async def __call__(self, call: ServerRpcCall, next_call: NextServerRpcCall) -> Any: ...

  class ServerPlugin:
      name: str = ""

      async def on_startup(self, scope: DIScope) -> None: ...
      async def on_shutdown(self, scope: DIScope) -> None: ...
      def get_server_rpc_middlewares(self) -> Sequence[ServerRpcMiddleware]: return ()
  ```
- **Middleware semantics across RPC operation kinds**:
  - `middlewares[0]` runs outermost (matching `FetchMiddleware` and client `RpcMiddleware` ordering).
  - Active `DIScope` during `middleware(call, next_call)` is the per-call child `DIScope`, so middleware can call `provide(CurrentUserKey, user)`, enter async resources on `inject(contextlib.AsyncExitStack)`, mutate `call.response_meta` (on `"http"`), replace `call` (`dataclasses.replace(call, params=...)`), or reject unauthorized calls by raising `RpcError(code, message, data)` (which maps directly to a JSON-RPC error response or SSE/WS error without logging an unhandled `-32603` stack trace; unhandled non-`RpcError` exceptions still sanitize to `-32603 Internal error`).
  - For `"stream"` (`StreamingProcedure`), `next_call(call)` wraps the stream item production lifecycle so `try / finally` blocks and `AsyncExitStack` callbacks inside a `ServerRpcMiddleware` stay active for the entire duration of the stream!
  - For `"subscribe"` (`Subscription`), middlewares execute around the `_webcompy.subscribe` handshake inside the subscribe child `DIScope` **before** `partition_key()` is evaluated—allowing an auth middleware to verify a token/cookie and `provide(CurrentUserKey, user)` that `partition_key()` immediately reads via `inject(CurrentUserKey)`!
- **ASGI `lifespan` & FastAPI composition**:
  - `compose_server_lifespan(plugins: Sequence[ServerPlugin], *, scope: DIScope | None = None)` returns a Starlette-compatible `@asynccontextmanager` lifespan callable (and exposes `server_scope`).
  - Startup runs `await plugin.on_startup(server_scope)` sequentially in declaration order (`0 .. N-1`). If plugin `k` raises during `on_startup`, plugins `k-1 .. 0` that already completed `on_startup` have `await plugin.on_shutdown(server_scope)` invoked in reverse order (`BaseException` logged/chained without masking the startup failure), `server_scope.dispose()` is called, and the startup exception propagates so ASGI startup fails closed.
  - Shutdown runs `await plugin.on_shutdown(server_scope)` in reverse order (`N-1 .. 0`), catching and logging individual shutdown exceptions so remaining plugins still shut down cleanly before `server_scope.dispose()` runs.
  - Lazy/serverless fallback: When an ASGI test client (e.g., `httpx.ASGITransport` without `LifespanManager`) dispatches an RPC request before `lifespan.startup` has run, an internal `ServerPluginRunner` guarantees one-time async startup initialization under an `asyncio.Lock` if plugins are registered (and still shuts down cleanly if `lifespan.shutdown` runs), ensuring frictionless `httpx.ASGITransport` testing and SSG/prebuild rendering.
  - `webcompy_server.contrib.fastapi.create_webcompy_lifespan(*plugins: ServerPlugin, host_lifespan: Callable[[Any], AbstractAsyncContextManager[Any]] | None = None, scope: DIScope | None = None)` composes WebComPy `ServerPlugin`s with an existing user FastAPI `lifespan` context manager in a single helper.
  - Configuration touchpoints:
    - `WebComPyServerConfig.plugins: Sequence[ServerPlugin] | Callable[[], Sequence[ServerPlugin]] = ()` (for `webcompy start`, `generate`, `prebuild`).
    - `create_prebuilt_asgi_app(..., server_plugins: Sequence[ServerPlugin] = ())` (for production container/FaaS entrypoints that do not import `webcompy_cli`).
    - `create_dispatcher_app(registry, *, parent_scope=..., middlewares=...)` and `create_rpc_ws_endpoint(registry, *, parent_scope=..., middlewares=...)` (for direct route mounting).

### 4. Authenticated & Multi-Tenant `Subscription` Isolation (`SubscriptionHub`)

- **Contract surface (`webcompy.rpc._contracts.Subscription`)**:
  ```python
  class Subscription[P, E]:
      def __init__(
          self,
          name: str,
          params_type: type[P],
          event_type: type[E],
          replay_size: int = 256,
          *,
          scope: Literal["shared", "connection"] = "shared",
          partition_key: Callable[[], str | None] | None = None,
      ) -> None: ...
  ```
  - Validation at construction:
    - `scope` must be `"shared"` or `"connection"` (else `ValueError`).
    - `partition_key` must be `None` or `callable` (else `TypeError`).
    - `scope == "connection"` with `partition_key is not None` raises `ValueError("partition_key cannot be combined with scope='connection'")` to avoid contradictory configuration.
  - Because `partition_key` is a zero-argument callable (optional, defaulting to `None`), contract declarations in shared schema modules can either omit it (setting `scope="connection"` in shared schema, or binding a server-side `partition_key` wrapper / passing a pure DI-reading function `lambda: inject(AUTH_TENANT_KEY, default=None)` that imports only `webcompy.di`) without importing any server-only modules! Additionally, `ProcedureRegistry.bind(subscription_contract, impl, *, partition_key=...)` accepts an optional server-side `partition_key` override at bind time so shared client/server contract modules never even have to define the partition function if the team prefers keeping partition logic 100% in server handler modules! (If both contract and `bind(..., partition_key=...)` specify `partition_key`, `bind` overrides or raises `WebComPyException` if `scope == "connection"`.)
- **`SubscriptionHub` stream keying & fail-closed resolution**:
  - `self._streams: dict[tuple[str, str, str], _Stream]` keyed by `(method, params_key, partition_token)`:
    1. `info.scope == "connection"`: `partition_token = f"conn:{conn.conn_id}"`. Each WebSocket connection gets its own dedicated `_Stream` and generator instance whose `stream_scope` inherits the `sub_check_scope` populated by `ServerRpcMiddleware` (`kind="subscribe"`) (as a child of `conn_scope`, so both `inject(RpcRequestContext)` and middleware-provided values such as `inject(CurrentUserKey)` remain available inside the subscription generator body until unsubscribe or disconnect!). When the subscriber unsubscribes or `conn.close()` runs, `scope="connection"` streams are **immediately reaped and cancelled** (and their `stream_scope` / `sub_check_scope` disposed) without waiting for `_STREAM_IDLE_TIMEOUT` (60s), preventing zombie per-connection tasks.
    2. `info.scope == "shared"` and `info.partition_key is None`: `partition_token = "__shared__"`. Exact existing behavior preserved (shared stream executing in a child of `server_scope`—not tied to any single subscriber's `conn_scope` or `sub_check_scope`—256-event replay buffer, 60s idle grace period).
    3. `info.scope == "shared"` and `info.partition_key is not None`:
       - Runs inside the subscribe call's child `DIScope` (`sub_check_scope`) **after** `ServerRpcMiddleware`s execute (then disposes `sub_check_scope` once the subscribe handshake resolves; the shared partition generator itself executes in a child of `server_scope` so per-caller `sub_check_scope` providers never bleed across subscribers).
       - If `partition_key()` raises `RpcError`, the hub sends `_error_body(req_id, err.code, err.message, err.data)` and aborts without touching `_streams`.
       - If `partition_key()` returns `None` or `""` (empty string) or a non-`str`, the hub **fails closed** by sending `_error_body(req_id, SERVER_ERROR, "Subscription rejected: missing partition key")` (never pooling unauthenticated callers into a shared `"None"` stream!).
       - If `partition_key()` returns a non-empty `str` `key_val`, `partition_token = f"part:{key_val}"`. Only connections resolving to the exact same `key_val` share that `(method, params_key, f"part:{key_val}")` `_Stream` and replay buffer; rejoin with `last_cursor` validates against that partition's buffer only, and idle reaping cleans up each partition independently after `_STREAM_IDLE_TIMEOUT`.

### 5. Fail-Closed CLI Secret & Credential File Guard (`webcompy_cli._secret_guard`)

- **Threat model**: Browser wheels/zips (`/_webcompy-app-package/*.whl` and `*.zip`), copied static directories (`dist/`, `.webcompy-build/public/`), allow-listed resources (`/_webcompy-resource/*` and `--emit-python` `embedded_resources`), and external worker archives (`worker_{slug}_deps-*.zip`) are public static assets downloadable by any end user.
- **Default forbidden patterns (`DEFAULT_FORBIDDEN_SECRET_PATTERNS`)**:
  - `connections.toml` (any directory depth)
  - `.webcompy/**` (any file inside a `.webcompy/` directory)
  - `.env` and `.env.*` (any directory depth, e.g., `.env`, `.env.local`, `.env.production`)
  - `*.p8`, `*.pem`, `*.key`, `*.pfx`, `*.p12` (private keys and PKCS#8/PKCS#12 bundles, matched case-insensitively)
  - `*credentials*.json` (service account / cloud credential JSONs, matched case-insensitively)
  - Explicitly **not** forbidden: `*.db`, `*.sqlite`, `*.sqlite3` (intentionally permitted for browser-side SQLite seed fixtures and Layer 4 E2E test databases).
- **Pruned non-shipped directories**:
  - Directory traversal in `scan_directory_for_secrets()` prunes `_ALWAYS_EXCLUDED_NAMES` (`__pycache__`, `.git`, `.venv`, `venv`, `.webcompy_modules`, `.webcompy-build`, `.staging-*`) plus configured `dist` / `prebuild_dir` output prefixes inside `app_package_path`. This ensures TLS CA bundles inside virtualenvs (such as `.venv/lib/.../certifi/cacert.pem`) never trigger false positives, whereas `.webcompy/connections.toml` inside `app_package_path` is **not** pruned and immediately fails closed.
- **Coverage across every build & serving path**:
  1. `resolve_build_artifacts()` (`_build.py`): Scans `build_config.app_package_path`, `static_files_dir` (when it exists), `resource_allow_list`, and every external worker `layout.pkg_dir` from `resolve_worker_package_layouts()` across both `runtime_mode="pyodide"` and `runtime_mode="micropython-worker"`.
  2. `copy_static_files()` / `get_static_files()` (`_static_files.py` / `_output.py`) and `generate_static_site()` / `prebuild_app()` / `create_asgi_app()`: Guarantees static file copying in SSG and prebuild cannot copy a secret file even before or outside `resolve_build_artifacts()`.
  3. Defense-in-depth archive guard (`_wheel_builder.py`): `_collect_package_files()` and `_collect_multi_package_payload()` check candidate archive paths against `is_forbidden_secret_path(rel_posix, allow_patterns=...)` and raise `WebComPyException` if any forbidden file would enter an app or worker `.whl`/`.zip` archive.
- **Pinpoint opt-out (`WebComPyBuildConfig.allow_secret_like_files`)**:
  - `allow_secret_like_files: tuple[str, ...] = ()` on `WebComPyBuildConfig` (accepting POSIX relative paths or glob patterns such as `("fixtures/mock_credentials.json", ".env.example")`; coerced to `tuple[str, ...]` in `__post_init__`, rejecting `str` passed bare instead of a sequence to prevent character-by-character glob bugs!).
  - Actionable error message: Lists every offending relative path and its root (`app_package_path`, `static_files_dir`, or `worker:<name>`), instructing the developer to move server secrets outside browser-packaged directories (e.g., project root outside `app_package_path` or environment variables) or add non-secret test fixtures to `WebComPyBuildConfig.allow_secret_like_files`.

### 6. Browserless RPC Context Test Helper (`webcompy_testing._rpc`)

- `test_rpc_context(*, transport: RpcTransportKind = "in_process", path: str = "/_webcompy-rpc", headers: Mapping[str, str] | None = None, cookies: Mapping[str, str] | None = None, query_params: Mapping[str, Sequence[str] | str] | None = None, client: tuple[str, int] | None = None, asgi_state: Mapping[str, Any] | None = None, providers: Mapping[object, Any] | None = None, parent_scope: DIScope | None = None)` as both a sync and async context manager (`with test_rpc_context(...) as ctx:` / `async with test_rpc_context(...) as ctx:`):
  - Enters a child `DIScope` providing `RpcRequestContext`, `RpcResponseMeta`, `contextlib.AsyncExitStack`, and any extra `providers` (such as fake DB connections or authenticated user principals).
  - Exposes `ctx.request`, `ctx.response`, `ctx.scope`, and `ctx.exit_stack` for assertions on `ctx.response.headers` and `ctx.response.cookies`.
  - `async with` awaits `exit_stack.aclose()` before `scope.dispose()`; sync `with` runs synchronous exit callbacks and raises `RuntimeError` if async exit callbacks were registered on `AsyncExitStack` without using `async with`.

## Risks / Trade-offs

- **[Risk] `RpcError` raised inside user RPC procedures vs unhandled exceptions** → Currently `_process_entry` in `webcompy/rpc/_dispatch.py` catches `Exception` and maps everything to `INTERNAL_ERROR` (`-32603`), whereas `run_stream_call` already preserves `RpcError(code, message, data)` and sanitizes all other exceptions to `INTERNAL_ERROR`! Aligning `_process_entry` so explicit `RpcError` raised by a procedure or `ServerRpcMiddleware` (e.g., `-32001` Unauthorized / `-32003` Forbidden) preserves `err.code`, `err.message`, and `err.data`—while still sanitizing all non-`RpcError` exceptions to `-32603 Internal error`—makes unary/batch and streaming error semantics completely consistent and enables structured auth/validation errors.
- **[Risk] False positives from `.env.example` or TLS public certs inside an app directory** → Mitigated by pruning `.venv`/`venv`/build dirs automatically, reporting exact relative paths in the error message, and providing pinpoint `allow_secret_like_files=("...",)` opt-out (rejecting bare `str` mistakes at config construction).
- **[Risk] Background streaming/subscription tasks escaping request `ContextVar` scope** → Mitigated by entering `with stream_scope:` inside the spawned task coroutine body itself and running `await stack.aclose()` + `stream_scope.dispose()` inside that task's `finally:` block.
