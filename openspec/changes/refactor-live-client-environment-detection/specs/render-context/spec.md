# Spec Delta: render-context

## ADDED Requirements

### Requirement: RenderContext shall bind per-context live-client execution state

`RenderContext` SHALL expose read-only `is_live_client: bool` via `_is_live_client: ClassVar[bool] = False` (`True` on `BrowserRenderContext` and live-client worker subclasses; `False` on `ServerRenderContext`). `__init__` SHALL bind the live-client `ContextVar` to `self.is_live_client` and, when `True`, register Emscripten fallbacks (`_app_instance`, `_app_di_scope`, live-client fallback). `dispose()` SHALL reset the `ContextVar` and restore surviving fallbacks in any order.

#### Scenario: BrowserRenderContext activates live-client state
- **WHEN** a `BrowserRenderContext` is instantiated
- **THEN** `ctx.is_live_client` SHALL equal `True`
- **AND** `webcompy.utils.is_live_client()` SHALL return `True` while `ctx` is active

#### Scenario: ServerRenderContext enforces non-live-client state
- **WHEN** a `ServerRenderContext` is instantiated for SSR or SSG
- **THEN** `ctx.is_live_client` SHALL equal `False`
- **AND** `webcompy.utils.is_live_client()` SHALL return `False` throughout rendering

#### Scenario: Overlapping live-client contexts restore fallbacks cleanly on out-of-order disposal
- **WHEN** two `RenderContext` instances `ctx_a` and `ctx_b` with `is_live_client == True` are created sequentially in the same process and disposed in either order
- **THEN** `is_live_client()` (outside an explicit `False` `ContextVar` scope) SHALL remain `True` while either context is still undisposed
- **AND** `is_live_client()` SHALL return `False` (when `ENVIRONMENT != "pyscript"`) once both contexts are disposed
