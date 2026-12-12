# Spec Delta

## ADDED Requirements

### Requirement: RemoteCustomElementPort shall enforce registry conflict checks and shadow-tree connection hooks

`RemoteCustomElementPort` SHALL track registered custom-element definitions per `WorkerAppRenderContext`, reusing compatible definitions (matching `definition_key` and `observed_attributes`) and raising `WebComPyComponentException` on incompatible redefinitions. `RemoteCustomElementPort.is_document_connected(node)` SHALL return `True` when `node` is linked through `parentNode` ancestors to the shadow document's `_head` or `_body` root, and `bind()` SHALL deliver `on_mounted` and `on_unmounted` transitions when bound wrapper nodes connect to or disconnect from the shadow document (without firing spurious unmount/remount pairs during in-tree moves), releasing callbacks cleanly on `binding.dispose()`.

#### Scenario: Hydrating and unmounting a named custom-element component in WorkerAppRenderContext
- **WHEN** a named component registering `on_mounted` and `on_unmounted` hydrates or mounts inside `WorkerAppRenderContext` and is subsequently removed by a route change or conditional branch switch
- **THEN** `on_mounted` SHALL run once when the wrapper connects (or is adopted already connected) in the shadow tree, `on_unmounted` SHALL run once when the wrapper disconnects from the shadow document, and an incompatible duplicate tag definition SHALL raise `WebComPyComponentException`
