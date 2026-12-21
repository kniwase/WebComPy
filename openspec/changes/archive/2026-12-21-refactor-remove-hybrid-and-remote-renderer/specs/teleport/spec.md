# Delta Specification: teleport

## REMOVED Requirements

### Requirement: Hybrid worker hydration shall snapshot body-level Teleport targets and consume SSR blocks without disturbing host scripts
**Reason**: Hybrid `micropython-worker` Plan Beta snapshots and `WorkerAppRenderContext` are removed.
**Migration**: Standard browser `Teleport` hydration and `wc-teleport-block` consumption remain active in `BrowserRenderContext`.
