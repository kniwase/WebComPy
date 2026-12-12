# Spec Delta: app-config

## REMOVED Requirements

### Requirement: hydrate config field is effective only in the pyscript environment
**Reason**: Replaced by dynamic live-client context evaluation (`is_live_client()`) so `WebComPyApp` instances defined at module import time inside a client Web Worker (`ENVIRONMENT == "other"`) still hydrate when mounted inside a live-client `RenderContext` while remaining `False` during SSR/SSG and in compute workers.
**Migration**: No user code changes required. `WebComPyAppConfig(hydrate=...)` and `app._hydrate` retain identical behavior on the PyScript main thread and on SSR/SSG servers.

## ADDED Requirements

### Requirement: hydrate config field is effective only in live-client contexts
The `hydrate` field of `WebComPyAppConfig` SHALL be effective only when `webcompy.utils.is_live_client()` evaluates to `True` (unless explicitly overridden on `app._hydrate` in tests). `WebComPyApp._hydrate` SHALL be evaluated dynamically as `bool(self._config.hydrate and is_live_client())` rather than snapshotted once in `WebComPyApp.__init__`. When `is_live_client()` is `True`, `app._hydrate` SHALL equal `bool(self._config.hydrate)`. When `is_live_client()` is `False`, `app._hydrate` SHALL be `False` regardless of the configured value.

#### Scenario: `hydrate=True` in a live-client context
- **WHEN** `is_live_client()` is `True` (on the PyScript main thread or inside a live-client `RenderContext`) and the developer configures `WebComPyAppConfig(hydrate=True)` (or accepts the default)
- **THEN** `WebComPyApp._hydrate` SHALL be `True`
- **AND** `AppDocumentRoot._render()` SHALL call `child._hydrate_node()` and adopt prerendered DOM nodes

#### Scenario: `hydrate=True` in server environment (SSG / dev server SSR) or compute worker
- **WHEN** `is_live_client()` is `False` (during `webcompy generate`, `webcompy start` SSR, `TestRenderer`, or compute `WorkerServer`) and the developer configures `WebComPyAppConfig(hydrate=True)` (or accepts the default)
- **THEN** `WebComPyApp._hydrate` SHALL be `False`
- **AND** `AppDocumentRoot._render()` SHALL skip the `child._hydrate_node()` recursion
- **AND** all children SHALL be rendered via `for child in self._children: await child._render()`

#### Scenario: `hydrate=False` in a live-client context
- **WHEN** `is_live_client()` is `True` and the developer configures `WebComPyAppConfig(hydrate=False)`
- **THEN** `WebComPyApp._hydrate` SHALL be `False`
- **AND** `AppDocumentRoot._render()` SHALL skip the `child._hydrate_node()` recursion and render the DOM from scratch

#### Scenario: Module-level `WebComPyApp` imported before entering a worker live-client RenderContext
- **WHEN** `app = WebComPyApp(root_component=Root)` is instantiated at module import time while `ENVIRONMENT == "other"` and `is_live_client()` is `False`, and a `RenderContext` with `is_live_client == True` subsequently mounts `app`
- **THEN** `app._hydrate` SHALL evaluate to `False` outside the context and `True` inside the live-client `RenderContext` without mutating shared `WebComPyApp` state
