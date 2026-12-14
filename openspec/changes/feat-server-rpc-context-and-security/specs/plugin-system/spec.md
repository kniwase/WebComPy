## ADDED Requirements

### Requirement: webcompy_server SHALL provide a server-only ServerPlugin lifecycle and ASGI lifespan composition

`webcompy_server` SHALL export `ServerPlugin` (`name`, `on_startup`, `on_shutdown`, `get_server_rpc_middlewares`) and `compose_server_lifespan` (plus `create_webcompy_lifespan` in `contrib.fastapi`), excluded from browser wheels. ASGI apps SHALL own a `server_scope: DIScope`, run `on_startup` in order, wire `ServerRpcMiddleware`s onto HTTP/WS RPC endpoints, roll back started plugins on startup failure, and shut down in reverse order before `server_scope.dispose()`.

#### Scenario: ServerPlugin provisions a shared pool on startup and disposes it in reverse order on shutdown

- **WHEN** plugins `[PoolPlugin(), CachePlugin()]` are passed to `create_prebuilt_asgi_app` (or `WebComPyServerConfig.plugins`) and the ASGI `lifespan` enters and exits
- **THEN** `PoolPlugin.on_startup(server_scope)` SHALL run before `CachePlugin.on_startup(server_scope)`
- **AND** server RPC procedures SHALL resolve values provided on `server_scope` via `inject(...)`
- **AND** on shutdown `CachePlugin.on_shutdown(server_scope)` SHALL run before `PoolPlugin.on_shutdown(server_scope)` and `server_scope` SHALL be disposed

#### Scenario: Startup failure rolls back previously started plugins cleanly

- **WHEN** `PluginA.on_startup` succeeds and `PluginB.on_startup` raises `RuntimeError("DB unreachable")`
- **THEN** `PluginA.on_shutdown(server_scope)` SHALL be awaited and `server_scope.dispose()` SHALL execute before `RuntimeError("DB unreachable")` propagates out of ASGI startup

#### Scenario: Composing ServerPlugins with a host FastAPI lifespan

- **WHEN** a developer passes `lifespan=create_webcompy_lifespan(DataPlugin(), host_lifespan=my_fastapi_lifespan)` to `FastAPI(...)`
- **THEN** `DataPlugin.on_startup` SHALL execute before entering `my_fastapi_lifespan`, and `DataPlugin.on_shutdown` SHALL execute after `my_fastapi_lifespan` exits
