# Delta Specification: render-context-abc

## REMOVED Requirements

### Requirement: WorkerAppRenderContext shall operate as a live-client RenderContext in core
**Reason**: `WorkerAppRenderContext` (`packages/webcompy/src/webcompy/app/_worker_context.py`) exists solely for the retired `runtime_mode="micropython-worker"` architecture.
**Migration**: Use `BrowserRenderContext` for live browser rendering and `ServerRenderContext` for SSR/SSG.
