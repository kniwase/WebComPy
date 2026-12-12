# Spec Delta

## ADDED Requirements

### Requirement: WorkerAppRenderContext shall operate as a live-client RenderContext in core

`webcompy.app` SHALL provide `WorkerAppRenderContext(RenderContext)` in the core package with `is_live_client == True`. `WorkerAppRenderContext` SHALL bind a `RemoteTransport` and initial `boot_app` snapshot/location metadata, load SSR hydration state from `#__webcompy_data__` (or `boot_app` `hydration_data`), reject `render_html()` with `WebComPyException`, dispatch inbound `ev`, `popstate`, and `dom_err` control messages to its provisioned remote ports, and detach transport listeners and dispose any materialized `_WORKER_CLIENT_POOL_KEY` sessions on `dispose()`.

#### Scenario: WorkerAppRenderContext runs WebComPyApp in live-client mode and cleans up on dispose
- **WHEN** `WorkerAppRenderContext` is created for a `WebComPyApp` over a `RemoteTransport`
- **THEN** `ctx.is_live_client` and `is_live_client()` inside the context SHALL be `True`, calling `ctx.render_html()` SHALL raise `WebComPyException`, and calling `ctx.dispose()` SHALL detach the transport control listener, dispose active worker pool leases, and restore `is_live_client()` fallback state
