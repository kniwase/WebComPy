# Plugin System

## Purpose

The plugin system provides a formal extension mechanism for WebComPy applications. Third-party Python packages can hook into the application lifecycle, register DI services, and declare conditional JavaScript scripts — all through a structured `WebComPyPlugin` API. This enables use cases like debug toolbars, authentication guards, analytics tracking, and custom integrations without modifying the framework core.

## Requirements

### Requirement: WebComPyPlugin shall provide a base class for framework extensions

A `WebComPyPlugin` class SHALL be provided in the `webcompy.plugin` module. Plugins SHALL extend this base class to declare lifecycle hooks, DI providers, and conditional scripts.

#### Scenario: Creating a minimal plugin
- **WHEN** a developer creates `class MyPlugin(WebComPyPlugin): pass`
- **THEN** `name` SHALL default to `""` (empty string)
- **AND** `version` SHALL default to `"0.1.0"`
- **AND** all lifecycle hooks SHALL be no-ops by default

#### Scenario: Declaring plugin scripts
- **WHEN** a plugin overrides `get_scripts()` to return `[PluginScript(attrs={"src": "..."})]`
- **THEN** the returned `PluginScript` instances SHALL be collected by `PluginManager.scripts`

#### Scenario: Declaring DI providers
- **WHEN** a plugin overrides `get_providers()` to return `{my_key: lambda: MyService()}`
- **THEN** the returned keys and factories SHALL be registered in the app's DI scope during `PluginManager.init_all()`

### Requirement: PluginManager shall manage plugin lifecycle and discovery

A `PluginManager` class SHALL be provided that discovers plugins from import paths, collects their declarations, registers DI providers, and initializes lifecycle hooks.

#### Scenario: Discovering plugins from AppConfig
- **WHEN** `AppConfig.plugins` contains `["myapp.plugins:ErudaPlugin"]`
- **AND** `PluginManager.discover(["myapp.plugins:ErudaPlugin"])` is called
- **THEN** the `myapp.plugins` module SHALL be imported
- **AND** `ErudaPlugin` SHALL be validated as a `WebComPyPlugin` subclass
- **AND** the plugin SHALL be stored in the manager's internal list

#### Scenario: Invalid plugin path format
- **WHEN** `AppConfig.plugins` contains `["invalid_path"]` (no `:` separator)
- **THEN** `PluginManager.discover()` SHALL raise `WebComPyPluginException` with a descriptive error

#### Scenario: Plugin path points to non-plugin class
- **WHEN** `AppConfig.plugins` contains `["myapp:SomeClass"]`
- **AND** `SomeClass` is not a subclass of `WebComPyPlugin`
- **THEN** `PluginManager.discover()` SHALL raise `WebComPyPluginException` with a descriptive error

#### Scenario: Initializing all plugins
- **WHEN** `PluginManager.init_all()` is called
- **THEN** providers from all discovered plugins SHALL be registered in the app's DI scope
- **AND** `on_app_init(app)` SHALL be called on each plugin instance
- **AND** plugins SHALL be initialized in declaration order

#### Scenario: Collecting plugin scripts
- **WHEN** `PluginManager.scripts` is accessed after discovery
- **THEN** all `PluginScript` instances from all plugins' `get_scripts()` SHALL be returned as a flat list

#### Scenario: Empty plugins list
- **WHEN** `AppConfig.plugins` is empty or default `[]`
- **THEN** `PluginManager.discover()` SHALL be a no-op
- **AND** `PluginManager.scripts` SHALL return an empty list
- **AND** no error SHALL be raised

### Requirement: Plugin initialization shall be integrated into the application bootstrap

`WebComPyApp` SHALL create a `PluginManager` and initialize plugins during its startup sequence, before the root component is created.

#### Scenario: Plugin initialization during app bootstrap
- **WHEN** `WebComPyApp.__init__()` is called with `config=AppConfig(plugins=[...])`
- **THEN** a `PluginManager` SHALL be created
- **AND** `PluginManager.discover()` SHALL be called with the plugin paths
- **AND** `PluginManager.init_all()` SHALL be called after DI scope setup and before `AppDocumentRoot` creation

#### Scenario: Plugin scripts in generated HTML
- **WHEN** `generate_html()` is called on an app with plugins
- **THEN** `PluginManager.scripts` SHALL be collected and routed to the pre-paint `<head>` slot (for `pre_paint=True`), `scripts_head` (for `in_head=True` and `pre_paint=False`), and `scripts_body` (for `in_head=False` and `pre_paint=False`)
- **AND** conditional scripts SHALL be rendered as wrapper `<script>` tags

#### Scenario: Pre-paint plugin scripts execute before stylesheet links
- **WHEN** a plugin returns `PluginScript(attrs={}, script="applyCustomState()", pre_paint=True)` from `get_scripts()`
- **THEN** `generate_html()` SHALL emit the plugin script in `<head>` after dynamic `<style>` elements and before `<link rel="stylesheet">` tags

### Requirement: Plugin lifecycle shall support on_app_ready hook

`WebComPyPlugin` SHALL provide an `on_app_ready(self, ctx)` hook, called from `app.run()` before the first render. This gives plugins access to the DOM mount point and browser APIs via the `RenderContext`. This is a breaking change from the original `on_app_ready(self, app)` signature (WebComPy is pre-stable software).

#### Scenario: Debug toolbar initialization
- **WHEN** a plugin defines `on_app_ready(self, ctx)`
- **AND** `app.run()` is called in the browser
- **THEN** `on_app_ready` SHALL be called with the `RenderContext` instance
- **AND** the hook SHALL have access to browser DOM APIs via `ctx.di_scope`

### Requirement: Plugin lifecycle shall support per-request initialization

`WebComPyPlugin` SHALL provide an `on_render_context_init(self, ctx)` hook, called for each `RenderContext` creation. On the server, this is called per request. In the browser, it is called once during `app.run()`.

#### Scenario: Plugin with per-request DI provider
- **WHEN** a plugin defines `on_render_context_init(self, ctx)` and calls `ctx.di_scope.provide(my_key, my_value)`
- **AND** multiple SSR requests are processed concurrently
- **THEN** each request SHALL have its own DI provider value
- **AND** values from one request SHALL NOT leak to another request

### Requirement: PluginManager and WebComPyPlugin shall be exported in the public API

`PluginManager` and `WebComPyPlugin` SHALL be exported from `webcompy.plugin` and accessible via `webcompy.app`.

#### Scenario: Importing plugin classes
- **WHEN** a developer writes `from webcompy.app import WebComPyPlugin`
- **THEN** the import SHALL succeed
- **WHEN** a developer writes `from webcompy.app import PluginManager`
- **THEN** the import SHALL succeed


### Requirement: Plugins may declare fetch and RPC middlewares

`WebComPyPlugin` SHALL expose optional `get_fetch_middlewares()` and `get_rpc_middlewares()` hooks returning lists of middlewares. `PluginManager` SHALL aggregate hook results across plugin classes in `AppConfig.plugins` declaration order and register them on the corresponding middleware registries during render-context initialization, before chain assembly. The hooks are additive sugar over the registries and SHALL NOT interfere with `get_providers`.

#### Scenario: Hook aggregation order matches declaration order

- **WHEN** `AppConfig.plugins = ["a:A", "b:B"]` and each declares one middleware
- **THEN** the registry contains A's middleware before B's middleware

#### Scenario: Default hooks are inert

- **WHEN** a plugin does not override the new hooks
- **THEN** no middleware is registered on its behalf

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
