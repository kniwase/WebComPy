# Spec Delta: app-lifecycle

## MODIFIED Requirements

### Requirement: app._hydrate shall remain environment-guarded as defense-in-depth

`WebComPyApp._hydrate` SHALL evaluate `bool(self._config.hydrate and is_live_client())` dynamically (supporting explicit boolean override assignment for unit tests). This guard remains in place as a defense-in-depth measure: `AsyncSchedulerPort` provides the primary structural guarantee (task completion before disposal), and the `is_live_client()` guard ensures hydration-related scheduling is never attempted during SSR, SSG, headless `TestRenderer` runs, or compute `WorkerServer` execution even if the port's drain is bypassed.

#### Scenario: Hydration disabled on server
- **WHEN** a `WebComPyApp` renders outside a live-client context (`is_live_client() == False`) with `WebComPyAppConfig(hydrate=True)`
- **THEN** `app._hydrate` SHALL be `False`
- **AND** `AppDocumentRoot._render()` SHALL skip the `_hydrate_node()` recursion
- **AND** all children SHALL be rendered via the `await child._render()` path

#### Scenario: Hydration enabled inside a live-client RenderContext
- **WHEN** the same `WebComPyApp` renders inside a `RenderContext` where `is_live_client()` is `True` with `WebComPyAppConfig(hydrate=True)`
- **THEN** `app._hydrate` SHALL evaluate to `True`
- **AND** `AppDocumentRoot._render()` SHALL execute the `_hydrate_node()` adoption pass before `await child._render()`
