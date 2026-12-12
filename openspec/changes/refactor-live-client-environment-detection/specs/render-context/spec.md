# Spec Delta: render-context

## ADDED Requirements

### Requirement: RenderContext shall bind per-context live-client execution state

`RenderContext` SHALL expose a read-only `is_live_client: bool` property backed by `_is_live_client: ClassVar[bool] = False`. `BrowserRenderContext` SHALL set `_is_live_client = True`, `ServerRenderContext` SHALL keep `_is_live_client = False`, and future live-client `RenderContext` subclasses (such as worker-hosted client contexts) MAY set `_is_live_client = True`. Constructing any `RenderContext` SHALL bind the live-client `ContextVar` to `self.is_live_client`, and when `self.is_live_client` is `True`, SHALL also register the module-level Emscripten callback fallbacks (`_app_instance`, `_app_di_scope`, and live-client fallback). Disposing the `RenderContext` SHALL reset the live-client `ContextVar` and restore the previous undisposed live-client fallback in any disposal order.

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
