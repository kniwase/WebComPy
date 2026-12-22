# Spec Delta

## ADDED Requirements

### Requirement: WebComPyPlugin shall provide a base class for framework extensions [REQ-PLUGIN-001]

- **Boundary**: `api`

`WebComPyPlugin` SHALL be subclassed to declare class-level `get_providers()` and `get_scripts()` contributions and instance hooks `on_app_init(app)`, `on_render_context_init(ctx)`, and `on_app_ready(ctx)`, with `name=""`, `version="0.1.0"`, and no-op defaults.

#### Scenario: [API] Creating a minimal plugin

- **WHEN** a developer creates `class MyPlugin(WebComPyPlugin): pass`
- **THEN** `name` SHALL default to `""` and `version` SHALL default to `"0.1.0"`
- **AND** the default providers and scripts SHALL be empty and the default hooks SHALL complete without error

#### Scenario: [API] Declaring plugin scripts

- **WHEN** a plugin class overrides `get_scripts()` to return `[PluginScript(attrs={"src": "..."})]`
- **THEN** the returned scripts SHALL be collected by `PluginManager.scripts` in plugin declaration order

#### Scenario: [API] Declaring DI providers

- **WHEN** a plugin class overrides `get_providers()` to return `{key: value}`
- **THEN** each entry SHALL be provided as a value into each new render context DI scope when that context is created
- **AND** providers SHALL NOT be registered during `PluginManager.init_all()`

### Requirement: PluginManager shall manage plugin lifecycle and discovery [REQ-PLUGIN-002]

- **Boundary**: `api`

`PluginManager.discover(paths)` SHALL import each `"module:Class"` path in order and validate a `WebComPyPlugin` subclass; `init_all()` SHALL instantiate each discovered class in declaration order and call `on_app_init(app)` on each instance.

#### Scenario: [API] Discovering plugins from WebComPyAppConfig

- **WHEN** `WebComPyAppConfig.plugins` contains `["myapp.plugins:ErudaPlugin"]` and `PluginManager.discover(["myapp.plugins:ErudaPlugin"])` is called
- **THEN** the `myapp.plugins` module SHALL be imported, `ErudaPlugin` SHALL be validated as a `WebComPyPlugin` subclass, and the class SHALL be recorded in declaration order

#### Scenario: [API] Invalid plugin path format

- **WHEN** `WebComPyAppConfig.plugins` contains `["invalid_path"]` with no `:` separator, or `["module:"]` or `[":Class"]` with an empty part
- **THEN** `PluginManager.discover()` SHALL raise `WebComPyPluginException`

#### Scenario: [API] Plugin path points to non-plugin class

- **WHEN** `WebComPyAppConfig.plugins` contains `["myapp:SomeClass"]` and `SomeClass` is not a `WebComPyPlugin` subclass
- **THEN** `PluginManager.discover()` SHALL raise `WebComPyPluginException`

#### Scenario: [API] Initializing all plugins

- **WHEN** `PluginManager.init_all()` is called after discovery
- **THEN** one instance per discovered class SHALL be created in declaration order and `on_app_init(app)` SHALL be called on each instance
- **AND** `get_providers()` entries SHALL NOT be registered by `init_all()`

#### Scenario: [API] Collecting plugin scripts

- **WHEN** `PluginManager.scripts` is accessed after discovery
- **THEN** all `PluginScript` instances from every plugin class `get_scripts()` SHALL be returned as one flat list in declaration order

#### Scenario: [API] Empty plugins list

- **WHEN** `WebComPyAppConfig.plugins` is empty or its default `[]`
- **THEN** no plugin SHALL be discovered or instantiated and `PluginManager.scripts` SHALL return `[]` without error

### Requirement: Plugin initialization shall be integrated into the application bootstrap [REQ-PLUGIN-003]

- **Boundary**: `contract`

`WebComPyApp` SHALL construct its `PluginManager` and, only when `WebComPyAppConfig.plugins` is non-empty, run discovery and `init_all()` during construction before any render context exists; per-context plugin initialization SHALL run at render-context creation.

#### Scenario: [Contract] Plugin initialization during app bootstrap

- **WHEN** `WebComPyApp` is constructed with `config=WebComPyAppConfig(plugins=[...])`
- **THEN** a `PluginManager` SHALL be created and `discover()` SHALL be called with the configured paths
- **AND** `init_all()` SHALL run during construction, before the first render context and its root component are created

#### Scenario: [Contract] Plugin scripts in generated HTML

- **WHEN** `generate_html()` runs for an app with plugins
- **THEN** each plugin script SHALL be routed by its flags: `pre_paint=True` to the pre-paint head slot, `in_head=True` with `pre_paint=False` to head scripts, and `in_head=False` with `pre_paint=False` to body scripts
- **AND** conditional scripts SHALL be rendered as wrapper `<script>` tags

#### Scenario: [Contract] Pre-paint plugin scripts execute before stylesheet links

- **WHEN** a plugin returns `PluginScript(attrs={}, script="applyCustomState()", pre_paint=True)`
- **THEN** `generate_html()` SHALL emit it in `<head>` after dynamic `<style>` elements and before `<link rel="stylesheet">` tags

### Requirement: Plugin lifecycle shall support on_app_ready hook [REQ-PLUGIN-004]

- **Boundary**: `api`

`on_app_ready(ctx)` SHALL be a no-op instance hook invoked by `PluginManager.call_on_app_ready(ctx)` on each plugin instance in declaration order from `app.run()`, after the browser render context is created and before the first render.

#### Scenario: [API] Debug toolbar initialization

- **WHEN** a plugin defines `on_app_ready(self, ctx)` and `app.run()` runs under Direct Pyodide in the browser
- **THEN** `on_app_ready` SHALL be called once per instance with the active `RenderContext`
- **AND** the hook SHALL be able to resolve browser values through `ctx.di_scope`

### Requirement: Plugin lifecycle shall support per-request initialization [REQ-PLUGIN-005]

- **Boundary**: `contract`

`on_render_context_init(ctx)` SHALL be a no-op instance hook invoked during every render-context creation — once per server request and once for the single browser session context — after ports are registered in that context and before its root component is created.

#### Scenario: [Contract] Plugin with per-request DI provider

- **WHEN** a plugin defines `on_render_context_init(self, ctx)` and provides a value with `ctx.di_scope.provide(key, value)`, and multiple server requests are processed
- **THEN** each request context SHALL resolve its own provided value
- **AND** no provided value SHALL be visible in another request context

### Requirement: PluginManager and WebComPyPlugin shall be exported in the public API [REQ-PLUGIN-006]

- **Boundary**: `api`

`PluginManager`, `WebComPyPlugin`, and `WebComPyPluginException` SHALL be importable from `webcompy.plugin`; `PluginManager` and `WebComPyPlugin` SHALL also be importable from `webcompy.app`.

#### Scenario: [API] Importing plugin classes

- **WHEN** a developer writes `from webcompy.app import WebComPyPlugin`, `from webcompy.app import PluginManager`, or `from webcompy.plugin import WebComPyPluginException`
- **THEN** each import SHALL succeed and bind the same class object as the `webcompy.plugin` export

### Requirement: Plugins may declare fetch and RPC middlewares [REQ-PLUGIN-007]

- **Boundary**: `contract`

Class-level `get_fetch_middlewares()` and `get_rpc_middlewares()` SHALL default to empty; during render-context initialization, after providers and `on_render_context_init` hooks, non-empty results SHALL be appended to the fetch and RPC middleware registries in plugin declaration order.

#### Scenario: [Contract] Hook aggregation order matches declaration order

- **WHEN** `WebComPyAppConfig.plugins = ["a:A", "b:B"]` and each plugin class declares one fetch and one RPC middleware
- **THEN** the fetch registry SHALL contain A's middleware before B's, and the RPC registry SHALL contain A's middleware before B's

#### Scenario: [Contract] Default hooks are inert

- **WHEN** a plugin does not override `get_fetch_middlewares()` or `get_rpc_middlewares()`
- **THEN** no middleware SHALL be registered for that plugin and its `get_providers()` entries SHALL still be provided per render context

### Requirement: webcompy_server SHALL provide a server-only ServerPlugin lifecycle and ASGI lifespan composition [REQ-PLUGIN-008]

- **Boundary**: `contract`

`webcompy_server` SHALL export `ServerPlugin` (`name`, async `on_startup`/`on_shutdown`, `get_server_rpc_middlewares`) and `compose_server_lifespan` at top level, and `create_webcompy_lifespan` in its FastAPI contrib submodule, absent from browser wheels; the runner SHALL own one `server_scope`, start in order, roll back started plugins on failure, shut down in reverse, then dispose it.

#### Scenario: [Contract] ServerPlugin provisions a shared pool on startup and disposes it in reverse order on shutdown

- **WHEN** plugins `[PoolPlugin(), CachePlugin()]` are passed as `server_plugins` to the prebuilt ASGI factory or as `WebComPyServerConfig.plugins` to the CLI ASGI factory, and the ASGI lifespan enters and exits
- **THEN** `PoolPlugin.on_startup(server_scope)` SHALL run before `CachePlugin.on_startup(server_scope)` and server RPC procedures SHALL resolve values provided on `server_scope` via `inject(...)`
- **AND** on shutdown `CachePlugin.on_shutdown(server_scope)` SHALL run before `PoolPlugin.on_shutdown(server_scope)` and `server_scope` SHALL be disposed

#### Scenario: [Contract] Startup failure rolls back previously started plugins

- **WHEN** `PluginA.on_startup` succeeds and `PluginB.on_startup` raises `RuntimeError("DB unreachable")`
- **THEN** `PluginA.on_shutdown(server_scope)` SHALL be awaited and `server_scope` SHALL be disposed before `RuntimeError("DB unreachable")` propagates out of ASGI startup

#### Scenario: [Contract] Composing ServerPlugins with a host FastAPI lifespan

- **WHEN** a developer passes `lifespan=create_webcompy_lifespan(DataPlugin(), host_lifespan=my_fastapi_lifespan)` to `FastAPI(...)`
- **THEN** `DataPlugin.on_startup` SHALL execute before entering `my_fastapi_lifespan`, and `DataPlugin.on_shutdown` SHALL execute after `my_fastapi_lifespan` exits

## REMOVED Requirements

### Requirement: WebComPyPlugin shall provide a base class for framework extensions
**Reason**: Replaced by the refreshed `REQ-PLUGIN-001` with a Boundary declaration, corrected provider-registration timing, and verified current behavior.
**Migration**: See `REQ-PLUGIN-001` in ADDED Requirements above.

### Requirement: PluginManager shall manage plugin lifecycle and discovery
**Reason**: Replaced by the refreshed `REQ-PLUGIN-002` with a Boundary declaration, empty-path rejection, and providers excluded from `init_all()`.
**Migration**: See `REQ-PLUGIN-002` in ADDED Requirements above.

### Requirement: Plugin initialization shall be integrated into the application bootstrap
**Reason**: Replaced by the refreshed `REQ-PLUGIN-003` with a Boundary declaration and construction-time initialization before any render context exists.
**Migration**: See `REQ-PLUGIN-003` in ADDED Requirements above.

### Requirement: Plugin lifecycle shall support on_app_ready hook
**Reason**: Replaced by the refreshed `REQ-PLUGIN-004` with a Boundary declaration and declaration-order invocation from `app.run()`.
**Migration**: See `REQ-PLUGIN-004` in ADDED Requirements above.

### Requirement: Plugin lifecycle shall support per-request initialization
**Reason**: Replaced by the refreshed `REQ-PLUGIN-005` with a Boundary declaration and per-context invocation before root creation.
**Migration**: See `REQ-PLUGIN-005` in ADDED Requirements above.

### Requirement: PluginManager and WebComPyPlugin shall be exported in the public API
**Reason**: Replaced by the refreshed `REQ-PLUGIN-006` with a Boundary declaration, including the `WebComPyPluginException` export.
**Migration**: See `REQ-PLUGIN-006` in ADDED Requirements above.

### Requirement: Plugins may declare fetch and RPC middlewares
**Reason**: Replaced by the refreshed `REQ-PLUGIN-007` with a Boundary declaration and both registries checked in declaration order.
**Migration**: See `REQ-PLUGIN-007` in ADDED Requirements above.

### Requirement: webcompy_server SHALL provide a server-only ServerPlugin lifecycle and ASGI lifespan composition
**Reason**: Replaced by the refreshed `REQ-PLUGIN-008` with a Boundary declaration and the vague scenario wording removed.
**Migration**: See `REQ-PLUGIN-008` in ADDED Requirements above.
